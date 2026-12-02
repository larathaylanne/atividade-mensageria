# Atividade individual 2 · Mensageria

**Infraestrutura de Software · ADS · CESAR School · 2026.2**
**Aluna:** Lara Thaylanne Ho da Silva

Fila compatível com o Amazon SQS, um produtor e dois consumidores, gerando a guia de transporte de cada requisição do **Rota Vital**.

**Caminho escolhido: A — ElasticMQ local em Docker** (sem conta AWS, mesma API do SQS; para usar o SQS de verdade bastaria tirar o `endpoint_url` e as chaves falsas do código).

- 🎥 **Vídeo (até 3 min):** https://youtu.be/d4ro-lzhG8w
- 📁 **Evidências:** pasta [`evidencias/`](evidencias/)

---

## Estrutura

```
.
├── produtor.py            # publica 20 pedidos válidos + 1 inválido
├── consumidor.py          # recebe, processa e só depois apaga a mensagem
├── requirements.txt       # boto3
├── docker-compose.yml     # alternativa ao docker run (sobe o ElasticMQ)
├── scripts/
│   ├── criar_fila.sh      # cria a fila "guias" com VisibilityTimeout=15
│   ├── criar_fila_dlq.sh  # (opcional) cria DLQ com maxReceiveCount=3
│   └── ver_fila.sh        # mostra mensagens visíveis / em processamento
└── evidencias/            # prints dos comandos e saídas
```

## Como rodar

### Jeito rápido (Windows): dois cliques no `RODAR_TUDO.bat`

O script [`scripts/rodar_tudo.ps1`](scripts/rodar_tudo.ps1) faz tudo e salva as evidências em `evidencias/`:

1. confere Python, Java e AWS CLI (instala o Java pelo `winget` se faltar) e instala o `boto3`;
2. baixa o ElasticMQ (`.jar`) e sobe a fila em outra janela;
3. cria a fila `guias` com `VisibilityTimeout=15` pela AWS CLI;
4. **teste 1:** abre 1 consumidor, roda o produtor e espera 65 s para a mensagem inválida voltar várias vezes;
5. reinicia a fila limpa e espera um Enter (para começar a gravar o vídeo);
6. **teste 2:** abre 2 consumidores, roda o produtor e conta quantas guias cada um gerou.

Os prints da tela e os logs (`.txt`) de cada etapa vão para `evidencias/`.

### Passo a passo manual

Pré-requisitos: AWS CLI v2, Python 3.12+ e **Docker ou Java 17+** (o ElasticMQ roda nos dois jeitos). No Windows, usar Git Bash ou WSL.

```bash
# 0) dependências
pip install -r requirements.txt

# 1) terminal 1 — sobe o ElasticMQ e deixa rodando (escolha UM)
docker run --rm -p 9324:9324 softwaremill/elasticmq-native
#   ou, sem Docker, com o jar baixado de github.com/softwaremill/elasticmq/releases:
java -jar elasticmq-server-1.7.1.jar

# 2) terminal 2 — cria a fila "guias" com visibility timeout de 15 s
./scripts/criar_fila.sh
```

### Teste 1 — um consumidor

```bash
# terminal 2
python consumidor.py
# terminal 3
python produtor.py
```

Esperado: as 20 guias (`G-R-001` … `G-R-020`) são geradas e apagadas da fila; a mensagem inválida dá erro e **reaparece a cada ~15 s** com `ApproximateReceiveCount` subindo (1, 2, 3…).

### Teste 2 — dois consumidores

Parar tudo (Ctrl+C) e reiniciar o ElasticMQ (Docker ou jar) para começar com a fila limpa; depois rodar `./scripts/criar_fila.sh` de novo.

```bash
# terminal 2 e terminal 3
python consumidor.py      # cada um mostra o seu PID
# terminal 4
python produtor.py
```

Esperado: as mensagens se dividem entre os dois PIDs e a ordem global não é garantida.

### Opcional — fila de mensagens mortas (DLQ)

```bash
./scripts/criar_fila_dlq.sh
FILA=guias-com-dlq python consumidor.py
FILA=guias-com-dlq python produtor.py
# depois de 3 tentativas a mensagem inválida some da fila principal e vai para a DLQ:
./scripts/ver_fila.sh guias-dlq      # ApproximateNumberOfMessages = 1
```

### Rodando no Amazon SQS (Caminho B)

Trocar a criação do cliente por `boto3.client("sqs", region_name="<região da fila>")`, com as credenciais configuradas pelo `aws configure` (nunca no código).

---

## O que observei

### Teste 1 (um consumidor)
As 20 guias foram geradas e confirmadas. A mensagem `{"hospital": "H-Recife"}` falhou com `mensagem sem requisicaoId` e voltou de 15 em 15 segundos, com o `ApproximateReceiveCount` subindo a cada volta (ver `evidencias/03-um-consumidor.png` e `.txt`).

### Teste 2 (dois consumidores)
O trabalho se dividiu meio a meio: o Consumidor B (PID 5740) gerou 10 guias e o Consumidor A gerou as outras 10 (contagem em `evidencias/resumo-dois-consumidores.txt`). A ordem `R-001 → R-020` **não** foi mantida no total: cada consumidor puxa um lote de até 10 mensagens por vez, então as guias saíram intercaladas entre os dois terminais (o B, por exemplo, gerou G-R-016, G-R-018 e G-R-020). A mensagem inválida continuou voltando a cada 15 s, ora num consumidor, ora no outro: no log do B o `ApproximateReceiveCount` aparece pulando (2, 4, 6…) porque as tentativas do meio foram recebidas pelo A (ver `evidencias/04-dois-consumidores.png` e os logs `04-consumidor-A.txt` / `04-consumidor-B.txt`).

---

## Respostas

**1. Por que o consumidor só apaga a mensagem depois de processar? O que aconteceria se apagasse antes?**

Porque o `delete_message` é a confirmação de que o trabalho foi feito. Enquanto o consumidor não apaga, a fila só esconde a mensagem por um tempo; se o processamento der erro ou o consumidor cair no meio, ela volta e outro consumidor pode tentar de novo. Se apagasse antes de processar e desse erro (como na mensagem sem `requisicaoId`, ou se o processo morresse), a mensagem sumiria para sempre: no Rota Vital, uma requisição ficaria sem guia de transporte e ninguém saberia.

**2. Com dois consumidores, como as mensagens se dividiram? A ordem foi mantida? O que a documentação do SQS diz sobre ordem nas filas padrão?**

As mensagens se dividiram entre os dois processos (cada um pegando lotes de até 10), 10 para cada um, sem que eu precisasse configurar nada: a própria fila distribui o trabalho para quem pedir. A ordem não foi mantida no total, as guias apareceram intercaladas entre os terminais. A documentação do SQS diz que a fila padrão faz *best-effort ordering*: ela tenta manter a ordem, mas pode entregar fora da ordem de envio. Quem precisa de ordem garantida deve usar uma fila FIFO.

**3. A fila padrão garante entrega pelo menos uma vez, e a mesma mensagem pode chegar duas vezes. O que isso exige do consumidor? Como vocês o tornariam idempotente?**

O consumidor tem que ser idempotente: processar a mesma mensagem duas vezes precisa dar o mesmo resultado que processar uma vez (não pode gerar duas guias para a mesma requisição). Eu usaria o `requisicaoId` como chave: antes de gerar a guia, verificar num banco se a guia `G-<requisicaoId>` já existe; se existir, só apaga a mensagem e segue. Melhor ainda é gravar com uma restrição de unicidade (ex.: `INSERT ... ON CONFLICT DO NOTHING` ou um `PutItem` condicional no DynamoDB), assim nem dois consumidores ao mesmo tempo conseguem duplicar.

**4. Expliquem o visibility timeout com o que viram na mensagem inválida. Para que serve uma DLQ?**

Quando o consumidor recebe uma mensagem, ela não sai da fila: fica invisível para os outros pelo visibility timeout (15 s aqui). A mensagem inválida dava erro, o consumidor não apagava, e depois de 15 s ela ficava visível de novo e era recebida outra vez, com o `ApproximateReceiveCount` aumentando a cada volta. Como ela nunca vai dar certo, ficaria nesse ciclo para sempre, gastando processamento. A DLQ (fila de mensagens mortas) serve para isso: depois de N tentativas (`maxReceiveCount`, 3 no meu script opcional), a fila move a mensagem para a DLQ, a fila principal fica limpa e alguém pode analisar o erro depois.

**5. No Rota Vital, qual a diferença entre o hospital chamar a emissão de guia diretamente (síncrono) e passar por uma fila (assíncrono)? O que se ganha e o que se perde?**

No síncrono, o hospital chama o serviço de guias e fica esperando a resposta; se o serviço estiver lento ou fora do ar, o pedido do hospital falha na hora. Com a fila, o hospital só publica o pedido e segue; o serviço de guias processa quando puder. **Ganha-se:** desacoplamento (um lado pode cair sem derrubar o outro), absorção de picos (os pedidos esperam na fila), escala fácil (é só subir mais consumidores, como no teste 2) e retentativa automática. **Perde-se:** a resposta imediata (o hospital não recebe a guia na mesma chamada e precisa de outro jeito de saber que ficou pronta, como consulta ou notificação), a ordem garantida, e ganha-se complexidade: tratar duplicatas, configurar DLQ e monitorar a fila.

---

## Evidências

| Arquivo | O que mostra |
|---|---|
| `evidencias/01-elasticmq-e-fila-criada.png` | ElasticMQ no ar e a fila criada |
| `evidencias/02-fila-criada.txt` | saída do `create-queue` e `VisibilityTimeout = 15` |
| `evidencias/03-produtor.txt` | as 21 mensagens enviadas (20 válidas + 1 inválida) |
| `evidencias/03-um-consumidor.png` / `.txt` | 20 guias geradas + inválida voltando a cada 15 s com `ApproximateReceiveCount` subindo |
| `evidencias/04-dois-consumidores.png` | os dois consumidores (PIDs diferentes) dividindo as mensagens |
| `evidencias/04-consumidor-A.txt` / `04-consumidor-B.txt` | log de cada consumidor no teste 2 |
| `evidencias/resumo-dois-consumidores.txt` | quantas guias cada consumidor gerou |

## Uso de IA

- **Ferramenta:** Claude (Anthropic).
- **Finalidade:** ajudar a organizar o repositório (scripts de criação da fila e da DLQ, script `rodar_tudo` que automatiza os testes e salva as evidências, pequenas melhorias no código do enunciado como horário e PID nos logs) e revisar a redação do README e das respostas.
- **Como validei:** rodei tudo no meu computador seguindo este README, conferi nos prints que as 20 guias foram geradas, que a mensagem inválida voltou a cada 15 s com `ApproximateReceiveCount` subindo e que os dois consumidores dividiram o trabalho; confirmei as afirmações sobre ordem, visibility timeout e DLQ na documentação do Amazon SQS e revisei as respostas com as minhas palavras.

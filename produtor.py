"""Produtor: publica 20 pedidos válidos e 1 inválido (sem requisicaoId) na fila."""
import json
import os

import boto3

FILA = os.getenv("FILA", "guias")
ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:9324")

sqs = boto3.client(
    "sqs", endpoint_url=ENDPOINT, region_name="us-east-1",
    aws_access_key_id="x", aws_secret_access_key="x")
url = sqs.get_queue_url(QueueName=FILA)["QueueUrl"]

for i in range(1, 21):
    pedido = {"requisicaoId": f"R-{i:03d}", "hospital": "H-Recife"}
    sqs.send_message(QueueUrl=url, MessageBody=json.dumps(pedido))
    print("enviado", pedido)

# mensagem inválida: não tem requisicaoId, o consumidor vai falhar nela
sqs.send_message(QueueUrl=url, MessageBody=json.dumps({"hospital": "H-Recife"}))
print("enviado (inválido)", {"hospital": "H-Recife"})
print("21 mensagens enviadas para", FILA)

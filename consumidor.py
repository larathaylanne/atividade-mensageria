"""Consumidor: recebe, processa e SÓ DEPOIS apaga (confirma) a mensagem.

Se o processamento falhar, a mensagem não é apagada e volta a ficar
visível na fila quando o visibility timeout (15 s) acabar.
"""
import json
import os
import time

import boto3

FILA = os.getenv("FILA", "guias")
ENDPOINT = os.getenv("SQS_ENDPOINT", "http://localhost:9324")

sqs = boto3.client(
    "sqs", endpoint_url=ENDPOINT, region_name="us-east-1",
    aws_access_key_id="x", aws_secret_access_key="x")
url = sqs.get_queue_url(QueueName=FILA)["QueueUrl"]

PID = os.getpid()
processadas = 0


def agora():
    return time.strftime("%H:%M:%S")


def processar(pedido):
    if "requisicaoId" not in pedido:
        raise ValueError("mensagem sem requisicaoId")
    print(agora(), PID, "guia G-" + pedido["requisicaoId"], pedido.get("hospital"))


print(agora(), f"consumidor PID {PID} ouvindo a fila '{FILA}'")
while True:
    resp = sqs.receive_message(
        QueueUrl=url, MaxNumberOfMessages=10, WaitTimeSeconds=10,
        MessageSystemAttributeNames=["ApproximateReceiveCount"])
    for m in resp.get("Messages", []):
        try:
            processar(json.loads(m["Body"]))
            # confirmação: só apaga depois de processar com sucesso
            sqs.delete_message(QueueUrl=url, ReceiptHandle=m["ReceiptHandle"])
            processadas += 1
            print(f"   ({PID} já confirmou {processadas})")
        except Exception as e:
            print(agora(), PID, "falhou; volta para a fila:", e, m.get("Attributes"))

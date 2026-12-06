# Adding Cache, Message Broker, and Worker to Verify a Multi-Service Flow

> **Chapter:** Integrated Exercises  
> **Module:** DEVOPS_DOCKER_COMPOSE — Use Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; practice building reproducible development or integration-test stacks, handling dependencies, secrets, persistent data, and runtime failures.

An initial API can process every request directly inside the HTTP process. When tasks become slow (generating reports, processing images, sending notifications, or heavy computation), users have to wait, requests easily time out, and scaling the API alone does not necessarily resolve the bottleneck. One way to separate responsibilities is: the API **accepts and enqueues work**, a **message broker** holds pending messages, a **worker** consumes jobs in a separate process/container, and a **cache** stores short-lived status and results for fast client lookup.

However, adding Redis, RabbitMQ, and a worker introduces new concerns: per-service readiness, internal DNS, credentials, resource limits, acknowledgements, retries, data loss on cache restart, startup ordering, and tracing a single job across multiple containers. Having four containers in `running` state **does not prove** the multi-service pipeline works correctly.

This lesson is a **self-contained integrated exercise**. You will create the illustrative files directly from the content below, build **one shared application image** for both the API and worker, deploy Redis as a cache and RabbitMQ as a broker, submit an HTTP job, and trace it from the queue to the worker and into Redis. Subsequent drills intentionally stop **only the lab's worker** to observe queued messages, scale workers, restart the cache to understand ephemeral data, and observe how the system recovers.

> **Safety boundary:** This is an educational stack on an **approved local Docker daemon / Docker Desktop**, using **hardcoded dummy lab credentials**, no real data, no host publishing for Redis/RabbitMQ, and no system-wide volume deletion commands. Do not deploy this configuration as-is to the Internet or production. The experimental sections are written as commands for learners; during lesson authoring, they **were not executed**.

## 1. Objectives and Deliverables

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct roles of the **API**, **message broker**, **worker**, and **cache**, and trace which direction data flows.
2. Write a Compose setup with four services communicating over service DNS without hardcoding container IPs.
3. Use healthchecks and `depends_on: condition: service_healthy` to reduce startup race conditions without confusing that mechanism with runtime self-healing.
4. Build a single Python application image reused across two commands (API and worker), while Redis and RabbitMQ use separate images.
5. Supply environment variables, AMQP/Redis connections, and restrict host port publishing to loopback only.
6. Declare a **durable queue**, publish **persistent messages**, and enable publisher confirms; distinguish these mechanisms from "exactly-once" guarantees.
7. Process messages with **manual ACK after writing results**, and explain when messages are requeued.
8. Submit jobs via `POST /jobs`, obtain a job ID, poll `GET /jobs/{id}`, and verify worker logs, Redis, and RabbitMQ.
9. Stop the worker, observe queue backlog accumulation, restart the worker, and scale multiple workers on the same Docker Engine.
10. Restart Redis and explain why lost cache state can cause 404 responses even for already-processed jobs.
11. Diagnose port, queue, DNS, auth, persistence, memory, startup, and consumer issues using Compose/Engine commands.
12. Propose production improvements: durable idempotency, dead-letter queues, outbox, secret managers, monitoring, retention, HA, and graceful shutdown.

### 1.2. Lab Deliverables

Learners complete the exercise when they can present evidence for:

| Evidence | Expected |
|---|---|
| `docker compose config --quiet` | Configuration has no schema/interpolation errors detected by Compose |
| `docker compose ps -a` | `api`, `worker`, `cache`, `broker` are running or healthy as designed |
| `GET /ready` | API can connect to both Redis and RabbitMQ at check time |
| `POST /jobs` | Returns HTTP 202 and a job ID |
| `GET /jobs/{id}` | Status transitions from queued/processing to done while worker is active |
| Worker logs | Contains completion record for the **exact ID**, without printing sensitive content |
| Redis | Contains hash `job:<id>` and a TTL for the result |
| RabbitMQ | Queue exists; message counts change appropriately when stopping/starting the worker |
| Stop-worker drill | API can enqueue jobs, work waits in queue; once worker returns, jobs are processed |
| Cache-restart drill | Demonstrates ephemeral status loss and the need for a durable source of truth in production |
| Cleanup | Stops/removes only the lab Compose project without affecting other stacks' volumes |

### 1.3. Prerequisites

You need Docker Engine or Docker Desktop running **Linux containers**, Docker Compose V2, permission to pull images from registries, and a terminal. Verify:

```bash
docker compose version
docker version
docker context show
docker info --format 'Name={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
```

Proceed only when the Docker context is a **local/approved test** daemon, `OSType=linux`, the machine has sufficient resources for RabbitMQ, Redis, API, and worker, and loopback port `18094` is free. Docker Desktop runs Linux containers inside a VM/backend, so budget RAM/disk in the **daemon backend**, not just on the macOS/Windows host. If the port is occupied, change the demo port in Compose and update all URLs in the verification steps.

Bash examples work on Linux/macOS/WSL. Windows PowerShell alternatives are included in the hands-on sections; Bash `curl`/ID-extraction commands are not native PowerShell syntax.

## 2. Architecture: A Job Flowing Through Four Services

### 2.1. Standard Flow Diagram

```text
CLIENT on Docker host (outside containers)
     |
     | POST http://127.0.0.1:18094/jobs
     v
 +------------------+
 | API              |-----------------------+
 | :8000 internal   |                       |
 | /jobs, /ready    |                       |
 +------------------+                       |
     |         |                            |
     |         | Redis SET/HGETALL          | AMQP publish persistent
     |         v                            v
     |   +----------------+         +----------------------+
     |   | CACHE: Redis   |         | BROKER: RabbitMQ     |
     |   | cache:6379     |         | broker:5672          |
     |   | job state+TTL  |         | durable "work_items" |
     |   +----------------+         +----------------------+
     |         ^                            |
     |         | result/state               | delivery
     |         |                            v
     |         |                    +----------------------+
     |         +--------------------| WORKER               |
     |                              | consume -> transform |
     |                              | Redis write -> ACK   |
     |                              +----------------------+
     |
     +--- GET /jobs/<id> -> reads status from Redis

NETWORK: all services share a private Compose network.
HOST PORT: only API is published on 127.0.0.1:18094.
VOLUME: RabbitMQ uses a lab named volume; Redis cache has no persistence.
```

**Note:** A worker does not need `ports` to receive messages. It initiates an **outbound connection to the broker** via service DNS `broker:5672`. RabbitMQ delivers messages over the existing AMQP connection; there are no inbound HTTP requests from clients to the worker.

### 2.2. Separating Responsibilities and Data Lifecycles

| Component | Responsibility | Should NOT Be Assigned |
|---|---|---|
| **API** | Validate HTTP requests, generate job IDs, publish work, look up status | Run heavy jobs directly inside the HTTP thread |
| **RabbitMQ** | Buffer, route messages to consumers, manage ACK/requeue | Act as a business result database or query cache |
| **Worker** | Consume, execute business tasks, write results, and ACK | Hold critical job state only in process RAM |
| **Redis cache** | Fast lookup of status/results by key with TTL | Serve as the sole durable source of truth for the system |
| **Docker Compose** | Declare and run topology, networks, healthchecks, volumes | Guarantee exactly-once delivery, distributed transactions, or cluster HA |

In the example, the worker only **converts text to uppercase** so results are deterministic and safe. Replacing this with real business logic in production requires considering side effects, timeouts, retries, idempotency, and data security.

### 2.3. Job State as a Small State Machine

```text
API receives valid payload
          |
          v
       queued --------(worker picks up)------> processing
          |                                       |
          |                                       v
          |                                      done
          |
          +-- broker error / publish uncertain
                 -> HTTP 503 (temporary queued record may exist)

Redis TTL expires or cache restarts -> key disappears -> GET may return 404.
```

**Important:** In a distributed system, observed states do not always follow the diagram step-by-step. The worker can finish very quickly, so a client's first poll might immediately see `done` without observing `queued` or `processing`. HTTP 202 confirms the API **received a publisher confirm from the broker**, not that the work has completed or will remain stored forever.

## 3. Technical Decisions for a Reproducible Lab

### 3.1. Using Docker Service DNS Instead of Static IPs

The app will be configured with:

```dotenv
REDIS_HOST=cache
REDIS_PORT=6379
AMQP_URL=amqp://flow_lab:flow-lab-only@broker:5672/%2F
QUEUE_NAME=work_items
JOB_TTL_SECONDS=600
```

These are **sample lab values**, not a file to create: Compose passes `environment` directly to the API/worker. `cache` and `broker` are service names on the Compose network. `/%2F` in the AMQP URL represents the default virtual host `/` in URL encoding; the username/password are **dummy local-only values**.

Do not use `localhost:6379` inside the API container to reach Redis: `localhost` inside the API points to **the API container itself**, not Redis. Likewise, internal RabbitMQ is `broker:5672`, while host port 18094 belongs exclusively to the HTTP API.

### 3.2. Images and Code

The lab uses:

- `python:3.12-slim` as the base of **a single application image** for both API and worker.
- `pika==1.3.2` as the AMQP client.
- `redis==5.2.1` as the Redis client.
- `redis:7-alpine` as the cache.
- `rabbitmq:4-management-alpine` as the broker; the management UI is **not published to the host**.

Tags and library versions are **pinned for illustrative stability** to avoid unexpected API code changes across runs, though registry tags can still shift. Before real use, update according to your organization's support/security policy, verify available tags/platforms, and pin image digests in tested releases. This lesson does not claim these versions are free of CVEs at deployment time.

### 3.3. Broker Durability vs. Cache Durability

The lab uses RabbitMQ `durable=True` queues, `delivery_mode=2` persistent messages, publisher confirms, and named volume `broker_data`. Together these reduce certain classes of message loss across graceful broker/container restarts; they **do not provide HA, protect against all disk/host failures, or guarantee exactly-once processing**.

Redis runs **without RDB/AOF** so learners see that a cache holds ephemeral data. Scenario: a job has already been ACKed from the queue and its result exists only in Redis; if Redis restarts, the HTTP API no longer knows that result. Production requires a **database / source of truth** or an appropriate recovery/reconciliation mechanism—never treat a RabbitMQ durable queue as a historical archive of completed jobs.

### 3.4. Credentials and Port Publishing Scope

The example sets **static, non-secret, dummy** RabbitMQ credentials so all files can be copied and run directly. These values appear in the Compose model, container environment/inspect metadata, and potentially in build/test logs if misprinted.

- Use only on an **isolated** learning Docker daemon.
- Do not publish host ports `5672`, `15672` (RabbitMQ), or `6379` (Redis).
- Publish only the HTTP API on `127.0.0.1:18094:8000`, without authentication, strictly for local lab use.
- Never place real credentials into `.env`, Dockerfiles, build args, or Git.
- Production must use a policy-compliant secret manager / Compose secrets, ACLs/permissions, dedicated broker vhosts, TLS, and proper network segmentation.

**A service without `ports` is still reachable by other services on the same network.** A Compose network is not a complete firewall or multi-tenant security boundary; Docker socket access and host privileges still require separate governance.

## 4. Lab Directory Structure

Create the directory:

```text
compose-cache-broker-worker-lab/
  compose.yaml
  Dockerfile
  requirements.txt
  .dockerignore
  api.py
  worker.py
```

On Bash/WSL/macOS:

```bash
mkdir -p compose-cache-broker-worker-lab
cd compose-cache-broker-worker-lab
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-cache-broker-worker-lab
Set-Location compose-cache-broker-worker-lab
```

All code and configuration in the six files below are provided **in full** to create with an editor. No external database source or extra script outside the directory is needed. Use a dedicated lab directory to avoid affecting another project's Dockerfile/Compose files.

## 5. Creating `requirements.txt`, `Dockerfile`, and `.dockerignore`

### 5.1. File `requirements.txt`

```text
pika==1.3.2
redis==5.2.1
```

RabbitMQ is accessed over AMQP with Pika; Redis is accessed using `redis-py`. Flask/FastAPI are unnecessary for this lab because Python's standard library suffices for a small HTTP API, keeping focus on **networking, queues, and caching**.

### 5.2. File `Dockerfile`

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api.py worker.py /app/

USER 65534:65534
EXPOSE 8000
```

The Dockerfile has no default `CMD` because Compose assigns different `command` values for the API and worker. Both run **the same code filesystem and dependencies** built once; only the entry command differs. Images built from tested Dockerfiles should be released by digest in real CI/staging/production workflows.

**Never bake passwords** into a Dockerfile or build-time `ARG`/`ENV`. Dummy lab credentials are injected at runtime in Compose solely to illustrate the workflow.

### 5.3. File `.dockerignore`

```gitignore
.git/
.env
.env.*
__pycache__/
*.pyc
.venv/
secrets/
*.log
```

The goal is to keep temporary workspace files, secret files, and logs out of the build context. A production Dockerfile also requires base image digest pinning, SBOMs, vulnerability scanning, and provenance verification—not just `.dockerignore`.

## 6. Writing `api.py`: Accepting Jobs and Looking Up Results

### 6.1. API Contract

| Endpoint | Input | Result |
|---|---|---|
| `GET /health` | None | HTTP 200 if the HTTP process is serving requests |
| `GET /ready` | None | HTTP 200 if Redis and RabbitMQ are currently reachable; 503 on dependency error |
| `POST /jobs` | JSON `{"text":"xin chao"}` | HTTP 202 and `id` once publish is confirmed |
| `GET /jobs/{id}` | Job UUID | HTTP 200 with status/result from Redis; 404 if missing or TTL expired |

In real apps, `/health` and `/ready` must be designed carefully to avoid restart loops when a dependency is slow. This lab uses `/health` for the Docker healthcheck and `/ready` for learners to explicitly verify **dependency readiness**. Neither endpoint has authentication because it serves only the local lab loopback.

### 6.2. Complete `api.py` File

```python
import json
import logging
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pika
import redis


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

AMQP_URL = os.environ["AMQP_URL"]
QUEUE = os.environ.get("QUEUE_NAME", "work_items")
TTL = int(os.environ.get("JOB_TTL_SECONDS", "600"))
CACHE = redis.Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)


def broker_channel():
    params = pika.URLParameters(AMQP_URL)
    params.socket_timeout = 3
    params.blocked_connection_timeout = 3
    params.connection_attempts = 1
    conn = pika.BlockingConnection(params)
    channel = conn.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    return conn, channel


def reply(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            reply(self, 200, {"alive": True})
            return

        if self.path == "/ready":
            conn = None
            try:
                CACHE.ping()
                conn, _ = broker_channel()
                reply(self, 200, {"ready": True})
            except Exception as exc:
                logging.warning("readiness_failed error_type=%s", type(exc).__name__)
                reply(self, 503, {"ready": False})
            finally:
                if conn is not None and conn.is_open:
                    conn.close()
            return

        if self.path.startswith("/jobs/"):
            raw_id = self.path[len("/jobs/"):]
            try:
                job_id = str(uuid.UUID(raw_id))
                if raw_id != job_id:
                    raise ValueError("noncanonical UUID")
            except ValueError:
                reply(self, 400, {"error": "invalid_job_id"})
                return

            try:
                record = CACHE.hgetall("job:" + job_id)
            except redis.RedisError as exc:
                logging.warning("cache_get_failed error_type=%s", type(exc).__name__)
                reply(self, 503, {"error": "cache_unavailable"})
                return

            if not record:
                reply(self, 404, {"error": "not_found_or_expired", "id": job_id})
                return

            reply(self, 200, {"id": job_id, **record})
            return

        reply(self, 404, {"error": "unknown_endpoint"})

    def do_POST(self):
        if self.path != "/jobs":
            reply(self, 404, {"error": "unknown_endpoint"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                raise ValueError("content length out of range")
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(request, dict):
                raise ValueError("object required")
            text = request.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 160:
                raise ValueError("text length must be 1..160")
            text = text.strip()
        except (ValueError, UnicodeError, json.JSONDecodeError):
            reply(self, 400, {"error": "invalid_request"})
            return

        job_id = str(uuid.uuid4())
        key = "job:" + job_id

        try:
            pipe = CACHE.pipeline(transaction=True)
            pipe.hset(key, mapping={"state": "queued", "result": ""})
            pipe.expire(key, TTL)
            pipe.execute()
        except redis.RedisError as exc:
            logging.warning("cache_write_failed error_type=%s", type(exc).__name__)
            reply(self, 503, {"error": "cache_unavailable"})
            return

        message = json.dumps({"id": job_id, "text": text}).encode("utf-8")
        conn = None
        try:
            conn, channel = broker_channel()
            channel.confirm_delivery()
            confirmed = channel.basic_publish(
                exchange="",
                routing_key=QUEUE,
                body=message,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=job_id,
                ),
                mandatory=True,
            )
            if not confirmed:
                raise RuntimeError("publish was not confirmed")
        except Exception as exc:
            logging.warning(
                "publish_not_confirmed id=%s error_type=%s",
                job_id,
                type(exc).__name__,
            )
            # Do not assert whether the broker received or missed the message.
            reply(self, 503, {"error": "publish_not_confirmed", "id": job_id})
            return
        finally:
            if conn is not None and conn.is_open:
                conn.close()

        logging.info("job_accepted id=%s", job_id)
        reply(
            self,
            202,
            {"id": job_id, "state": "queued", "status_url": "/jobs/" + job_id},
        )


if __name__ == "__main__":
    logging.info("api_listening host=0.0.0.0 port=8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 6.3. Explaining Key API Design Decisions

**First: do not execute job content as code.** The API accepts only a non-empty string up to 160 characters and serializes it into JSON; no shell commands, file paths, or client-submitted code execution. A 2048-byte payload cap prevents oversized request bodies in the lab, though this is **not a production-hardened web server**.

**Second: generate the job ID before publishing.** The same `id` is stored under Redis key `job:<uuid>`, placed inside the AMQP message, and written to logs, enabling cross-service tracing. Real logs require correlation IDs/tracing and policies forbidding sensitive data output.

**Third: publish persistently to a durable queue with publisher confirms enabled.** Publisher confirms tell the API that the broker ACKed the publish on that AMQP connection; they do not guarantee the worker has processed it, a database has committed, or the message survives every failure mode.

**Fourth: publish confirmation failure is an ambiguous state.** If the API loses its connection right after the broker accepts the message but before the confirm returns, HTTP 503 `publish_not_confirmed` **does not prove the job will definitely not run**. Blindly retrying POST on the client can create duplicate jobs. The lab retains the ID in the error response for investigation; production needs **idempotency keys**, transactional outbox, or a durable confirmation protocol.

**Fifth: Redis state has a TTL.** If a job takes longer than 600 seconds or Redis is wiped/restarted, the key can vanish. This is a **cache demo**, not a reliable job database. Furthermore, writing to Redis and publishing to RabbitMQ are **two independent systems** with no atomic transaction spanning them; real systems need reconciliation or an outbox design.

## 7. Writing `worker.py`: Processing and ACKing After Saving Results

### 7.1. Processing Contract

The worker will:

1. Connect to RabbitMQ and ensure queue `work_items` is declared with `durable=True`, matching the API.
2. Register `basic_consume` with `auto_ack=False` and `prefetch_count=1`.
3. Receive JSON messages containing `id` and `text`.
4. Write state `processing` to Redis; perform the uppercase transformation.
5. Write `done` and `result` using a Redis pipeline transaction and refresh the TTL.
6. **ACK RabbitMQ only after the result write succeeds.**
7. On transient Redis failure, NACK/requeue and retry with a delay to avoid a tight spin loop.
8. If a message is malformed, reject without requeue so it does not loop forever **in the lab**; production must define a dead-letter policy.

### 7.2. Complete `worker.py` File

```python
import json
import logging
import os
import time
import uuid

import pika
import redis


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

AMQP_URL = os.environ["AMQP_URL"]
QUEUE = os.environ.get("QUEUE_NAME", "work_items")
TTL = int(os.environ.get("JOB_TTL_SECONDS", "600"))
CACHE = redis.Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)


def connect_broker():
    params = pika.URLParameters(AMQP_URL)
    params.socket_timeout = 3
    params.blocked_connection_timeout = 3
    params.connection_attempts = 1
    conn = pika.BlockingConnection(params)
    channel = conn.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.basic_qos(prefetch_count=1)
    return conn, channel


def on_message(channel, delivery, properties, body):
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("message must be object")

        raw_id = event["id"]
        text = event["text"]
        if not isinstance(raw_id, str) or not isinstance(text, str):
            raise ValueError("invalid message fields")
        if not 1 <= len(text) <= 160:
            raise ValueError("invalid text length")

        job_id = str(uuid.UUID(raw_id))
        key = "job:" + job_id

        # Best-effort duplicate detection within cache TTL, NOT exactly-once.
        if CACHE.hget(key, "state") == "done":
            logging.info("already_done id=%s", job_id)
            channel.basic_ack(delivery_tag=delivery.delivery_tag)
            return

        CACHE.hset(key, mapping={"state": "processing", "result": ""})
        CACHE.expire(key, TTL)

        time.sleep(1)
        result = text.upper()

        pipe = CACHE.pipeline(transaction=True)
        pipe.hset(key, mapping={"state": "done", "result": result})
        pipe.expire(key, TTL)
        pipe.execute()

        # ACK only after Redis confirms the result write.
        channel.basic_ack(delivery_tag=delivery.delivery_tag)
        logging.info("job_done id=%s", job_id)

    except (ValueError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        logging.warning("invalid_message error_type=%s", type(exc).__name__)
        # Lab has no DLQ: reject and drop malformed messages from the queue.
        channel.basic_reject(delivery_tag=delivery.delivery_tag, requeue=False)

    except Exception as exc:
        logging.warning("job_retry error_type=%s", type(exc).__name__)
        time.sleep(2)
        # If channel closed, the broker automatically requeues unacked messages on connection loss.
        if channel.is_open:
            channel.basic_nack(delivery_tag=delivery.delivery_tag, requeue=True)


def main():
    while True:
        conn = None
        try:
            conn, channel = connect_broker()
            channel.basic_consume(
                queue=QUEUE,
                on_message_callback=on_message,
                auto_ack=False,
            )
            logging.info("worker_ready queue=%s", QUEUE)
            channel.start_consuming()
        except KeyboardInterrupt:
            logging.info("worker_interrupted")
            break
        except Exception as exc:
            logging.warning("broker_reconnect error_type=%s", type(exc).__name__)
            time.sleep(3)
        finally:
            if conn is not None and conn.is_open:
                conn.close()


if __name__ == "__main__":
    main()
```

### 7.3. Why Does the "Write Result → ACK" Order Matter?

```text
Worker receives message
         |
         v
   Write state "processing"
         |
         v
   Process work
         |
         v
   Write state/result "done" to Redis
         |
         +-- FAILURE: not yet ACKed -> NACK/requeue
         |
         v
   RabbitMQ ACK
         |
         v
   Message removed from queue
```

If you ACK **before writing the result** and Redis fails, the message may already be removed from the queue while the result is never saved. Conversely, **writing before ACKing** reduces lost-result risk, though a window remains if the worker writes successfully and crashes before ACKing: RabbitMQ will redeliver and the worker may reprocess. Combined with appropriate conditions, this model approximates **at-least-once**, **not exactly-once processing**.

In the lab, the worker checks `state=done` to skip some redeliveries. This is strictly **best-effort** because Redis is a TTL-bound cache that can reset or evict keys, not durable idempotency. For real side effects (payments, sending emails, creating orders), duplicate prevention must be enforced in the target database/transaction or business layer.

### 7.4. Why Do Consumers Need Reconnect and Retry?

`depends_on: condition: service_healthy` only reduces risk during **startup**. RabbitMQ can restart later, the cache can briefly drop connections, or the network can blip. Hence the worker has a reconnect loop and NACK/requeue on transient failures.

Even so, this retry loop is **not production-grade**: it lacks exponential backoff with jitter, a DLQ, cause-based retry caps, backlog metrics, structured shutdown, or job timeouts/cancellation. It serves as a safe lab to observe delivery and ACK semantics.

## 8. Complete `compose.yaml`: Four Services and One Internal Network

### 8.1. File Contents

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    mem_limit: 128m
    restart: unless-stopped

  broker:
    image: rabbitmq:4-management-alpine
    environment:
      RABBITMQ_DEFAULT_USER: "flow_lab"
      RABBITMQ_DEFAULT_PASS: "flow-lab-only"
    networks:
      - app_net
    volumes:
      - broker_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 10s
      retries: 12
      start_period: 30s
    mem_limit: 512m
    restart: unless-stopped

  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-flow-app:lab
    command: ["python", "-u", "api.py"]
    environment:
      REDIS_HOST: "cache"
      REDIS_PORT: "6379"
      AMQP_URL: "amqp://flow_lab:flow-lab-only@broker:5672/%2F"
      QUEUE_NAME: "work_items"
      JOB_TTL_SECONDS: "600"
    networks:
      - app_net
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    ports:
      - "127.0.0.1:18094:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    read_only: true
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    restart: unless-stopped

  worker:
    image: compose-flow-app:lab
    command: ["python", "-u", "worker.py"]
    environment:
      REDIS_HOST: "cache"
      REDIS_PORT: "6379"
      AMQP_URL: "amqp://flow_lab:flow-lab-only@broker:5672/%2F"
      QUEUE_NAME: "work_items"
      JOB_TTL_SECONDS: "600"
    networks:
      - app_net
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    read_only: true
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    restart: unless-stopped

networks:
  app_net: {}

volumes:
  broker_data: {}
```

### 8.2. Reading Key Fields Accurately

| Field | Meaning in the Lab | What NOT to Infer |
|---|---|---|
| `services.api.build` and `image` | Builds the Python image **once** and assigns a local tag | Local tag is immutable or production-verified |
| `worker.image` | Worker reuses **the exact image built for the API** | Automatically rebuilds worker if the image does not exist |
| `depends_on ... service_healthy` | During Compose startup, waits for cache/broker healthchecks to pass | Auto-reconnects or self-heals dependencies forever |
| `rabbitmq-diagnostics -q ping` | Broker process / Erlang node responds to probe | AMQP auth or queue publishing always succeeds |
| `redis-cli ping` | Redis is ready to answer PONG to probe | Cache has persistence and will not lose data |
| `broker_data` | Retains RabbitMQ runtime state when recreating on the same volume backend | Multi-host quorum/replication or absolute durability |
| `app_net` | Internal DNS between services | Firewall blocking all egress or tenant isolation |
| `ports` on API | HTTP from Docker host to API on loopback | Redis/RabbitMQ are also published to host |
| `read_only`, `user`, `cap_drop` | Reduces privileges of app containers as supported by runtime | Unexploitable or lacking any writable mounts |
| `mem_limit` | Hard memory cap enforced by Docker Engine/cgroup where supported | Physical RAM reserved per service |
| `restart: unless-stopped` | Restart policy on container exit per Docker rules | Recovers when entire host dies, or auto-restarts solely on `unhealthy` |

The RabbitMQ image uses `RABBITMQ_DEFAULT_USER`/`PASS` during initial setup when the data directory is unconfigured. Reusing a volume from an earlier run and changing only env vars **does not necessarily update broker user/password**. The lab uses a **dedicated Compose project `flow-lab-002`** to reduce collisions.

### 8.3. Compose Resource Diagram

```text
Compose project: flow-lab-002
  network: flow-lab-002_app_net
     api -------> broker (5672 internal)
      |              ^
      +-> cache      |
            ^        |
            |        |
           worker ---+

  volume: flow-lab-002_broker_data -> /var/lib/rabbitmq
  published: 127.0.0.1:18094 -> api:8000 only
  application image: compose-flow-app:lab -> api and worker
```

Actual network/volume names can vary if the Compose model, `-p`, or project naming changes; the diagram shows standard naming. Never rely on auto-generated container names as hostnames; the application uses **service DNS** `cache` and `broker`.

## 9. Building the App and Validating Config Before Running

### 9.1. Preflight

Inside `compose-cache-broker-worker-lab`:

```bash
docker context show
docker compose version
docker compose -p flow-lab-002 -f compose.yaml config --quiet
docker compose -p flow-lab-002 -f compose.yaml config --services
docker compose -p flow-lab-002 -f compose.yaml config --images
```

Expect services `api`, `worker`, `cache`, `broker`. If `config` reports errors, fix YAML/inputs before running. If the Docker context points to an unauthorized production/remote daemon, **stop**—do not create containers just to "try it out".

`docker compose config --quiet` only validates the model; it does not prove the host has enough RAM, registry pulls succeed, or RabbitMQ will become ready—those proofs must be gathered in later steps.

### 9.2. Build **One** Application Image

```bash
docker compose -p flow-lab-002 -f compose.yaml build api
docker image inspect --format '{{.Id}}' compose-flow-app:lab
```

The Dockerfile packages both `api.py` and `worker.py`. Therefore you only need to build service `api` to create local image `compose-flow-app:lab`; service `worker` references that same image.

**Do not run `docker compose build api worker` just to "cover all services".** The worker has no `build` section of its own. In later steps, `up --no-build` prevents accidentally rebuilding the application image. Missing Redis/RabbitMQ images will still be pulled from the registry.

### 9.3. Inspecting Image and Host Resources Before Start

```bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  compose-flow-app:lab

docker info --format 'daemon_cpus={{.NCPU}} daemon_memory_bytes={{.MemTotal}}'
```

Do not force `platform: linux/amd64` on ARM64 when official images offer native builds. On laptops with limited backend RAM, the broker may take longer to start; increasing Docker Desktop's resource budget should only be done with permission and without disrupting other workloads.

## 10. Starting the Stack and Verifying Healthchecks

### 10.1. Start Without Rebuilding the App

```bash
docker compose -p flow-lab-002 -f compose.yaml up -d --no-build
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

`--no-build` **does not prevent pulling** Redis/RabbitMQ images if missing. On a clean machine without `compose-flow-app:lab`, it will fail reporting the missing image rather than building automatically. Because the lab uses a local tag instead of a digest-pinned registry artifact, this command is **not a complete production deployment workflow**.

Wait for `cache` and `broker` to reach `healthy`, `api` to reach `healthy`, and `worker` to be running with readiness logs. If a status remains `starting`, wait and recheck rather than immediately running `down -v` or deleting volumes.

### 10.2. Reading Status and Logs Without Printing Secrets

```bash
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=50 api worker
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=40 cache broker
```

Expect `api_listening` and `worker_ready queue=work_items` once components are up. In production, avoid printing full environments, AMQP URLs with passwords, or customer job payloads to CI logs.

### 10.3. Distinguishing `/health` and `/ready`

**Bash/Linux/macOS/WSL:**

```bash
curl -fsS http://127.0.0.1:18094/health
curl -fsS http://127.0.0.1:18094/ready
```

**Windows PowerShell:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18094/health"
Invoke-RestMethod -Uri "http://127.0.0.1:18094/ready"
```

Expected respectively:

```json
{"alive": true}
```

and:

```json
{"ready": true}
```

`/health` only proves the API process is serving HTTP. `/ready` tests Redis ping and a RabbitMQ connection. Even `/ready` passing **does not prove the entire job workflow works**; that proof comes from POSTing jobs and verifying worker, Redis, and queue behavior below.

### 10.4. Inspecting Runtime: Which Container Publishes a Port?

**Bash:**

```bash
api_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q api)"
test -n "$api_id"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$api_id"
docker inspect --format '{{json .State.Health}}' "$api_id"
```

Expect only the API to have the loopback host mapping 18094. Neither Redis nor the broker has `ports` in the Compose model. Other containers on `app_net` still reach them via service DNS—which is the intended design.

**PowerShell:**

```powershell
$apiId = docker compose -p flow-lab-002 -f compose.yaml ps -q api
docker inspect --format '{{json .HostConfig.PortBindings}}' $apiId
docker inspect --format '{{json .State.Health}}' $apiId
```

## 11. Submitting a Job over HTTP and Tracking Results

### 11.1. Submitting the First Job from Bash

```bash
curl -fsS -X POST 'http://127.0.0.1:18094/jobs' \
  -H 'Content-Type: application/json' \
  --data '{"text":"docker compose multi service"}'
```

Expect an **HTTP 202** response with JSON similar to:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "state": "queued",
  "status_url": "/jobs/00000000-0000-4000-8000-000000000001"
}
```

The ID above is **illustrative**; use the real UUID returned by your command. To view HTTP status alongside the response:

```bash
curl -i -X POST 'http://127.0.0.1:18094/jobs' \
  -H 'Content-Type: application/json' \
  --data '{"text":"flow with status"}'
```

### 11.2. Submitting the Same Job from Windows PowerShell

```powershell
$job = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18094/jobs" -ContentType "application/json" -Body '{"text":"docker compose multi service"}'
$job
$job.id
```

PowerShell `Invoke-RestMethod` parses JSON into an object, making `$job.id` easy to access. Do not paste PowerShell syntax into a Bash terminal.

### 11.3. Polling a Job in Bash

Copy the real UUID into a variable:

```bash
JOB_ID='paste-real-uuid-from-POST'
curl -fsS "http://127.0.0.1:18094/jobs/$JOB_ID"
```

`paste-real-uuid-from-POST` is a placeholder; replace it with your actual 36-character hyphenated UUID. You can poll a few times 1–2 seconds apart. Once the worker finishes, expected output:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "state": "done",
  "result": "DOCKER COMPOSE MULTI SERVICE"
}
```

If the very first GET right after submission already returns `done`, that is normal because the worker is fast. If it shows `queued`/`processing`, wait longer and check logs if it persists.

### 11.4. Polling in PowerShell

```powershell
Invoke-RestMethod -Uri ("http://127.0.0.1:18094/jobs/" + $job.id)
```

If the response is 404, distinguish between a mistyped job ID, expired TTL, Redis restart/eviction, or the API pointing at the wrong environment. **HTTP 404 alone does not prove RabbitMQ never received or ran the job**.

### 11.5. Checking Worker Logs by ID

```bash
docker compose -p flow-lab-002 -f compose.yaml logs \
  --no-color --tail=80 worker
```

Expect a line `job_done id=<actual UUID>`. The goal is to confirm the consumer processed that specific message. Logs do not need to print raw `text`; the ID suffices to correlate across the API and cache.

### 11.6. Reading Cache Data Safely in the Lab

Using the received UUID:

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T cache \
  redis-cli HGETALL "job:$JOB_ID"

docker compose -p flow-lab-002 -f compose.yaml exec -T cache \
  redis-cli TTL "job:$JOB_ID"
```

Expect `HGETALL` to show `state`, `done`, `result`, and the uppercase text; `TTL` is remaining seconds, typically `<= 600`. Redis `TTL=-2` means the key no longer exists; `TTL=-1` means the key exists without an expiration. In this lab, the worker refreshes TTL when writing the result, so expect a positive TTL before expiry.

In PowerShell, replace `"job:$JOB_ID"` with `("job:" + $job.id)`. Use these simple read commands only on **demo Redis instances containing no real data**; for systems holding credentials/PII, obey access policies and never dump raw cache values into public logs.

## 12. Verifying RabbitMQ: Queues, Messages, and ACKs

### 12.1. Inspecting Queues Inside the Broker Container

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Expect queue `work_items` to appear. When the worker finishes and no messages remain, `messages_ready` and `messages_unacknowledged` are typically 0. `consumers` is at least 1 while the worker is connected/subscribed; if not, check worker logs and credentials.

**Interpreting metrics accurately:**

| Metric | What It Shows | What It Does NOT Prove |
|---|---|---|
| `messages_ready` | Messages waiting to be delivered to a consumer | Total number of jobs ever run |
| `messages_unacknowledged` | Messages delivered to a consumer awaiting ACK | Whether the job is succeeding |
| `consumers` | Active consumer subscriptions | That all workers are processing business logic properly |
| Durable queue | Queue definition is marked durable | All forms of data loss are eliminated |
| Persistent message | Publisher set delivery mode 2 | Exactly-once processing or durable result storage |

The RabbitMQ CLI can take a moment to contact the Erlang node, and output formatting varies slightly by version. If `rabbitmqctl` reports a permission or Erlang cookie error, verify the image/user/daemon permissions rather than enabling `privileged` or deleting volumes.

### 12.2. Where Does ACK Fit in the Architecture?

```text
RabbitMQ queue
  ready -> delivered/unacked -> ACK -> removed
                              |
                              +-- NACK(requeue=True) -> ready (or redelivered)
                              |
                              +-- connection lost -> unacked messages requeued
```

A broker-level ACK **does not mean a business database transaction has committed**. The lab worker ACKs after writing to Redis; however, Redis is only a cache, so ACKed results can still disappear after a Redis restart. That is why this exercise verifies the queue, worker, and cache together—**not just** one component.

## 13. Drill A: Stopping the Worker to Create a Controlled Backlog

### 13.1. Stop Only One Service in the Lab Project

**Safety condition:** This is a practice Docker daemon, not a production worker. Perform this after the first job has reached `done`:

```bash
docker compose -p flow-lab-002 -f compose.yaml stop worker
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

`restart: unless-stopped` does not automatically restart a container after a **manual stop**; this is an important Docker distinction compared to a process crash. The API, broker, and cache keep serving.

### 13.2. Submit Two Jobs While the Worker Is Stopped

```bash
curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"message one"}'

curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"message two"}'
```

Record both real IDs. Even with no consumers, the API can still publish as long as the broker and cache are healthy. While the worker is stopped:

- Redis keeps `state=queued` for both IDs.
- RabbitMQ `messages_ready` increases (assuming no external consumers outside the lab).
- `messages_unacknowledged` stays 0 because no messages are delivered to a worker.
- The API's HTTP `/ready` **still returns true**: the API can enqueue work, yet the overall system **is not completing jobs**.

This demonstrates that **API readiness differs from end-to-end business readiness**. Production systems often need backlog/queue-age SLOs, alerts, and status APIs reflecting processing progress.

### 13.3. Inspecting the Backlog

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Expect `work_items` to show at least two ready messages if you just submitted two jobs and no other consumer is active. Do not assume each job corresponds to a permanently frozen count if workers are started/scaled or other consumers exist.

### 13.4. Start the Worker and Watch the Queue Drain

```bash
docker compose -p flow-lab-002 -f compose.yaml start worker
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=50 worker
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Once the worker finishes, both IDs should transition to `done` in Redis and the queue drops back to 0 ready/unacked. Since the transformation is `text.upper()`, expected results are `MESSAGE ONE` and `MESSAGE TWO`.

**TTL note:** if jobs wait longer than 600 seconds, the `queued` Redis hashes can expire before the worker runs. The worker can still consume the message and write the completed hash, but polling status **while waiting** becomes unreliable. This is an intentional limitation of the demo architecture; production needs persistent job records.

## 14. Drill B: Scaling Workers Without Duplicating HTTP Ports

### 14.1. Scale to Two Replicas

With the broker/cache healthy and the image already built:

```bash
docker compose -p flow-lab-002 -f compose.yaml \
  up -d --no-build --scale worker=2

docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=60 worker
```

Expect **two worker containers** while still having only one API service publishing `127.0.0.1:18094`. Workers declare no `ports` and no fixed `container_name`, so multiple replicas can consume `work_items` using RabbitMQ's competing consumers pattern.

### 14.2. Submit a Short Batch of Jobs

In Bash:

```bash
for text in alpha bravo charlie delta echo foxtrot; do
  curl -fsS -X POST http://127.0.0.1:18094/jobs \
    -H 'Content-Type: application/json' \
    --data "{\"text\":\"$text\"}"
  printf '\n'
done
```

This example uses safe fixed strings rather than arbitrary shell input. In PowerShell, send equivalent requests with `Invoke-RestMethod` and JSON strings instead of copying the Bash `for ...; do` loop.

Inspect:

```bash
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=100 worker
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

You should see `worker_ready` from both replicas and `job_done` distributed across them. However, schedulers/brokers do not guarantee an exact 50/50 split; with very fast jobs or one worker connecting earlier, distribution can be skewed.

### 14.3. What Does `prefetch_count=1` Do?

`basic_qos(prefetch_count=1)` limits the number of unacknowledged messages the broker may deliver to **each consumer** under its QoS semantics. This prevents one worker from hoarding many unfinished jobs, though it does not guarantee strict fairness or optimal throughput.

If workers perform CPU-intensive tasks, two replicas on the **same Docker daemon** can increase concurrency while host capacity permits. They **do not** create multi-host high availability: if the broker dies or the host loses power, both consumers are affected.

### 14.4. Scale Back Down to One Replica

```bash
docker compose -p flow-lab-002 -f compose.yaml \
  up -d --no-build --scale worker=1
```

Perform this only after the demo jobs have finished. With real workloads, scaling down mid-flight can trigger redeliveries and duplicate side effects; graceful shutdown, in-flight draining, and business-layer idempotency are required.

## 15. Drill C: Restarting Redis to See Cache Limitations

### 15.1. Read the Status of a `done` Job

Pick a recently completed job and verify it one last time:

```bash
JOB_ID='paste-done-uuid'
curl -fsS "http://127.0.0.1:18094/jobs/$JOB_ID"
```

Wait until the job is genuinely `done` so you do not conflate cache reset with an in-flight job. In the lab, Redis runs with `--save "" --appendonly no`, so **there is no persistence across process restarts**.

### 15.2. Restart **Only the Lab Cache**

```bash
docker compose -p flow-lab-002 -f compose.yaml restart cache
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

When Redis restarts, in-memory data disappears. The API's Redis client can reconnect through its pool; briefly during restart, `GET /jobs/{id}` may return 503, and once the cache is ready again it returns 404:

```bash
curl -i "http://127.0.0.1:18094/jobs/$JOB_ID"
curl -fsS http://127.0.0.1:18094/ready
```

Expected after Redis recovers: `/ready` returns true again, but `GET` for the old ID returns `not_found_or_expired`. Because RabbitMQ already ACKed the job when the worker finished, the message **is no longer in the queue** to regenerate the result. This highlights the core distinction between a **cache** and a **source of truth**.

### 15.3. Does the Pipeline Still Work After Cache Loss?

```bash
curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"new after redis restart"}'
```

Once Redis/RabbitMQ are ready and the worker is connected, the new job should complete normally. How the API and worker recover sockets depends on the client library and specific error; if they do not recover, read logs rather than assuming `depends_on` restarts dependent services.

**Never run this drill against a production cache**, as restarting can drop state, spike database load, or disrupt other services.

## 16. Drill D (Optional): Temporarily Stopping and Recovering the Broker

### 16.1. Drill Objective

Try this **only in the lab** when no important jobs remain. Stop RabbitMQ to observe:

- API `/health` may still return 200 because the HTTP process is alive.
- API `/ready` switches to 503 because the AMQP connection fails.
- `POST /jobs` returns 503 `publish_not_confirmed` instead of silently dropping requests.
- The worker detects disconnection and logs back in once the broker recovers.

### 16.2. Controlled Execution

```bash
docker compose -p flow-lab-002 -f compose.yaml stop broker

curl -i http://127.0.0.1:18094/ready

docker compose -p flow-lab-002 -f compose.yaml start broker
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=80 worker broker
```

Wait until the broker is healthy before POSTing a new job. Never use `docker compose down -v` or delete volumes to "recover" the broker. `stop broker` here affects only a single service within the lab's Compose project, not every RabbitMQ instance on the host.

### 16.3. How Far Do Durable Messages Go?

Across an orderly broker restart, durable queues and persistent messages accepted by the broker under its contract can survive when using the same volume. However:

- They do not guarantee durability against all disk failures or volume corruption.
- They do not keep a single-node RabbitMQ continuously available when its container/host dies.
- They do not prevent consumers from receiving duplicate messages after reconnect.
- They do not preserve Redis job results if Redis also restarts.
- They do not replace backups, quorum queues/HA architecture, and recovery verification.

**Do not crash the host or `kill -9` the broker** just to "prove" theory. Understand the semantics via controlled stop/start steps in the lab and official documentation.

## 17. Verifying Image, Network, Volumes, and Resource Limits

### 17.1. Do the API and Worker Share the Same Image ID?

In Bash:

```bash
api_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q api)"
worker_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q worker)"

test -n "$api_id" && test -n "$worker_id"

docker inspect --format '{{.Image}}' "$api_id"
docker inspect --format '{{.Image}}' "$worker_id"
docker image inspect --format '{{.Id}}' compose-flow-app:lab
```

With the worker scaled to **1 replica** on the same Docker Engine and without overwriting the local tag, all three image IDs should match. If the worker is scaled to multiple replicas, `ps -q worker` prints multiple IDs; inspect each container individually rather than passing all IDs as one argument.

Having the **same local image ID** in the lab does not replace registry digests, signatures, and provenance in production. With multi-platform images, AMD64 and ARM64 hosts can have different local image IDs even under the same release index digest.

### 17.2. Verifying Service DNS and Internal Networking

The API/worker send traffic to `cache:6379` and `broker:5672`. You can verify DNS resolution read-only from inside an application container:

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T api \
  python -c "import socket; print('cache', socket.gethostbyname('cache')); print('broker', socket.gethostbyname('broker'))"
```

Printed IPs can change across recreations; applications must **continue using service names** and client reconnect logic rather than saving static container IPs in configuration.

Never publish Redis/RabbitMQ to `0.0.0.0` to solve internal connectivity issues. Most failures stem from hostnames, env vars, credentials, or unready dependencies—not missing host ports.

### 17.3. Checking Memory Limits and Root Filesystem

```bash
docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} memory_bytes={{.HostConfig.Memory}}' \
  "$api_id"

docker stats --no-stream
```

On supported Engine/Linux cgroups, `mem_limit: 128m` maps to roughly `134217728 bytes`; if missing or different, check the CLI/Engine version, `HostConfig`, and kernel rather than treating `config --quiet` as proof of enforcement. `docker stats` is a point-in-time sample, not proof of sustained performance.

### 17.4. Verifying Named Volume Ownership by Project

```bash
docker volume ls --filter label=com.docker.compose.project=flow-lab-002
docker network ls --filter label=com.docker.compose.project=flow-lab-002
```

Expect the RabbitMQ volume and `app_net` network to carry labels matching the project. **List only** to verify ownership; do not run prune or delete data.

## 18. Troubleshooting Matrix: Where to Start When Jobs Do Not Reach `done`?

| Symptom | Primary Hypothesis | Command / Observation | Remediation |
|---|---|---|---|
| `config --quiet` fails | Invalid YAML/schema/interpolated path | `docker compose config` | Fix model before starting |
| `api` fails to build | Base image/registry or pip/requirements issue | `docker compose build api` output | Check network, image, dependency versions |
| Broker unhealthy | RabbitMQ still starting, cookie/volume, memory pressure | `logs broker` and health | Wait for startup, inspect volume/RAM; do not delete data |
| Redis unhealthy | Redis not started or bad command | `logs cache`, `redis-cli ping` | Check config and runtime |
| API returns 503 `/ready` | Dependency down, bad auth, or wrong network | API logs, broker/cache health | Fix connectivity; do not open host ports |
| API healthy yet POST 503 | Broker failed to confirm publish | `publish_not_confirmed` and broker logs | Check AMQP; do not retry blindly |
| POST 202, GET stays `queued` | Worker down/disconnected, queue backlog | `ps worker`, `list_queues`, worker logs | Start/reconnect worker, check backlog |
| GET stays `processing` | Worker error, Redis error, unacked message | Unacked queue count, worker logs | Fix retry/timeout; guard against double processing |
| GET 404 immediately | Wrong UUID, TTL expired, cache lost | Redis `HGETALL`/`TTL` | Verify ID and log/broker history |
| `work_items` does not exist | API/worker could not declare queue | Logs, RabbitMQ CLI | Check credentials, AMQP URL, queue args |
| `consumers=0` | Worker not connected/subscribed | Worker logs, `ps` | Investigate auth/reconnect |
| `messages_ready` climbing | Consumers falling behind or stopped | Queue depth/age, worker health | Add measured capacity, inspect bottlenecks |
| `messages_unacknowledged` climbing | Worker slow or failing to ACK | Worker logs, prefetch, metrics | Inspect runtime, timeouts, idempotency |
| Worker logs `invalid_message` | Payload schema mismatch | Logs and publisher schema | Validation, versioning, DLQ; lab rejects |
| Duplicate `job_done` | Redelivery or retry | Job ID + delivery logs | Durable business-layer idempotency |
| API port conflict | Host 18094 occupied | `ps -a`, port bindings | Choose a free loopback port |
| Worker scaling fails | Fixed `container_name`/host port or low resources | `ps`, Compose errors | Remove ports/`container_name` from worker |
| Cache restart loses history | Redis configured as ephemeral | Redis TTL/keys, GET 404 | Production needs durable job DB |
| Broker restart still loses queue | Reset/corrupt volume or wrong durable/persistent config | Broker logs, queue state | Review storage/retention/backups |
| Container exits 137 | Possibly OOM or external SIGKILL | `docker inspect` `State.OOMKilled`, host logs | Confirm OOM before raising limits |
| API/worker running stale code | Stale build/tag or old container | Image ID / runtime inspect | Rebuild/promote the right tested image |
| Docker Desktop runs slowly | VM memory/disk or file sharing | `docker info`, stats, Desktop resource budget | Adjust with governance and measurement |

### 18.1. Tracing a Single Job

```text
What did POST /jobs return?
  |
  +-- 400: validate payload
  |
  +-- 503: check Redis/RabbitMQ, ambiguous publisher confirmation
  |
  +-- 202 + UUID
          |
          v
      GET /jobs/<id>
          |
          +-- queued/processing -> inspect worker and queue
          |
          +-- done -> correlate worker log + Redis TTL + queue ACK
          |
          +-- 404 -> cache expired/restarted or wrong UUID
          |
          +-- 503 -> Redis unavailable
```

Never conclude a job was "lost" just because the API cannot find its Redis key. RabbitMQ may still hold a pending/unacked message; conversely, the message may have been ACKed while the cache lost the result. Correlate the **job ID** across all three evidence sources and identify which store is durable by design.

## 19. Guarantees the Lab Does **Not** Provide

### 19.1. Publisher Confirms and ACKs Do Not Form a Cross-System Transaction

Suppose the API executes:

```text
Redis HSET job:123 = queued -> OK
RabbitMQ publish -> fails before confirm
```

Redis may still say `queued` even though the broker never received the message. Or the broker **did receive it** while the API never received the confirm. Both outcomes require idempotency/compensation design; `try/except` alone does not merge them into an atomic transaction.

### 19.2. "At Least Once" Means Tolerating Duplicates

Suppose the worker writes `done` to Redis successfully, then drops its broker connection right before `basic_ack`. The broker can redeliver that message. If the worker triggers a non-idempotent external side effect, that side effect could happen a second time.

Production systems should record job-ID completion **durably** inside a database with unique constraints/transactions, or call target APIs supporting idempotency keys. TTL-bound Redis state is only illustrative and can be lost.

### 19.3. A Cache Cannot Be the Final Source of Results

In the lab, Redis `done` is the **only** place storing results after ACK. After a restart, the result vanishes; it is not in RabbitMQ either because the message was ACKed. Real systems typically look like:

```text
Database source of truth: jobs(id, status, result_ref, version...)
       |
       +-- Outbox event in the same transaction
                |
                v
           RabbitMQ broker
                |
                v
            Worker -> DB commit + idempotency
                |
                v
          Redis cache/read model (rebuildable from DB)
```

This is an **architectural extension diagram**, not runnable lab files/commands. You must design transaction boundaries, message schemas, outbox relays, event reconciliation, and partial-commit handling separately.

### 19.4. Persistent Queues Do Not Equal High Availability

The lab has only **one broker container, one Docker daemon, and one named volume**. If the host loses power or the disk fails, the API, worker, Redis, and RabbitMQ are all affected. Meeting RTO/RPO and node-failure tolerance requires broker replication/quorum queues, resilient storage, backups, HA, and proper platform orchestration; `docker compose up --scale worker=3` alone does not create separate failure domains.

### 19.5. Redis Is a Cache Here, Though It Supports Other Modes

Redis supports persistence, replication, and other modes beyond this lab. This lesson **intentionally disables persistence** to illustrate cache volatility. Do not assume "Redis always loses data on restart" in every architecture; actual behavior depends on configuration, workload, and recovery design.

## 20. Security and Operations Checklist for Production

### 20.1. Moving Secrets and Config Away from Demo Strings

| Area | Lab | Production Considerations |
|---|---|---|
| RabbitMQ user/password | Hardcoded dummy values in YAML | Secret manager, AMQP TLS, dedicated vhost/user, least privilege |
| Redis auth | Unauthenticated, demo internal network only | Redis ACLs/TLS/network isolation matching threat model |
| API auth | None, loopback host bind only | Authentication/authorization, rate limiting, WAF/gateway as needed |
| Queue/payload | Non-sensitive text | Schema/versioning, PII classification, encryption, log redaction |
| Images | Demo tags and pinned pip | Digests/SBOM/scanning/signatures/provenance, patch policy |
| Logs | Logs job ID | Structured logs/traces, retention, access controls |
| Storage | Single broker named volume, ephemeral cache | Backup/restore, RPO/RTO, queue durability, durable job DB |
| Worker retry | Fixed backoff and NACK | Backoff+jitter, retry caps, DLQ, poison-message handling |
| Scaling | `--scale worker=2` on one host | Capacity planning, queue-depth autoscaling, failure domains |
| Shutdown | Docker default termination | SIGTERM/drain, in-flight ACK, job timeouts/leases |

**Never deploy** `rabbitmq:4-management-alpine` with dummy admin credentials on a public host thinking "not publishing the UI is enough". Production requires broker permissions, network policies, secrets, image updates, and proper monitoring.

### 20.2. Meaningful Functional Healthchecks

Redis `redis-cli ping` only proves the server answers Redis ping; RabbitMQ `rabbitmq-diagnostics -q ping` mainly checks node responsiveness. API `/health` only checks the process; `/ready` checks Redis/RabbitMQ connectivity. A real system also needs:

- **Queue age:** how long has the oldest waiting job been queued?
- **Backlog:** publish rate vs. consume rate?
- **Consumer count:** are enough healthy workers attached?
- **Error/retry rate:** are poison messages or infinite retries occurring?
- **End-to-end latency:** time from POST 202 to `done`.
- **Business success rate:** results match real data and invariants.

Never turn a healthcheck probe into a heavy operation causing continuous writes or side effects.

### 20.3. Memory and Resource Isolation

Redis, RabbitMQ, and Python have distinct resource usage patterns. Increasing `mem_limit` will not speed up throughput if disk, DB, or network is the bottleneck; scaling worker replicas is not free in RAM/CPU and can slow the broker with excess connections. Measure `docker stats`, queue metrics, and host/VM capacity, and confirm real OOM events before tuning limits.

On Docker Desktop for Windows/macOS, Docker Engine runs inside a Linux VM whose total resources may be capped below the laptop's physical RAM. Do not force OOM crashes just to verify limits.

### 20.4. Never Troubleshoot with Destructive Commands

For stacks with a broker volume:

- `docker compose down` normally **preserves** named volumes.
- `docker compose down --volumes` can **delete the project's broker data**; omit it from the standard cleanup steps of this lab.
- `docker system prune -a --volumes` is daemon-wide and can affect other projects; **do not use it**.
- Resetting the Docker Desktop backend can wipe Docker-managed data; always back up before real incident recovery.

## 21. Integrated Exercise Acceptance Checklist

Check each item only after **observing direct evidence**, not merely after copying code:

- [ ] I understand the four distinct responsibilities of the API, Redis cache, RabbitMQ broker, and worker.
- [ ] All six lab files exist; no production secrets or real data are needed.
- [ ] `docker compose config --quiet` passes and `config --services` lists four services.
- [ ] I know which Docker context runs the lab and that host port 18094 is reachable from that Docker host.
- [ ] I built **one application image** shared by API and worker.
- [ ] API/worker use service DNS `cache` and `broker`, not hardcoded IPs.
- [ ] Redis/RabbitMQ are not published to the host; only the API is on `127.0.0.1`.
- [ ] Broker/Redis healthchecks pass and worker logs show `worker_ready`.
- [ ] I can distinguish `GET /health` and `GET /ready`.
- [ ] `POST /jobs` returns 202 + ID when publisher confirm succeeds.
- [ ] `GET /jobs/{id}` eventually shows `state=done` with uppercase result.
- [ ] I correlated the same ID in worker logs and the Redis hash.
- [ ] I checked RabbitMQ queues, `messages_ready`, `messages_unacknowledged`, and `consumers`.
- [ ] Stopping the worker builds a backlog while the API continues accepting jobs.
- [ ] Starting the worker processes queued messages, ACKing only after Redis writes.
- [ ] Scaled workers to two replicas without host port conflicts.
- [ ] I understand how `prefetch_count=1` and `auto_ack=False` control delivery.
- [ ] Restarting Redis showed that ACKed results vanish when cache persistence is off.
- [ ] I can explain why publisher confirms still leave ambiguity on connection drop.
- [ ] I can explain why at-least-once delivery requires durable idempotency.
- [ ] I know durable queues and a broker named volume do not equal HA.
- [ ] I have a design idea to add a durable job DB, outbox, DLQ, and retry metrics for production.
- [ ] I will not reuse demo secrets or an unauthenticated API in production.
- [ ] I did not delete named volumes or run daemon-wide prune during cleanup.

### 21.1. Suggested Grading Rubric

| Criterion | Points | Acceptable Evidence |
|---|---:|---|
| Compose topology + DNS + network | 20 | Four services running, only API publishes host port, config passes |
| API → broker → worker → Redis | 25 | POST job ID appears in worker logs and GET `done` returns expected result |
| Healthchecks and dependency behavior | 15 | `ps`/`ready` outputs and explanation of `depends_on` limits |
| Queue reliability semantics | 15 | Understands manual ACK, confirms, backlog, and limits of exactly-once |
| Safe failure drills | 15 | Worker stop/start, cache restart, and accurate interpretation of outcomes |
| Security, resources, and cleanup | 10 | Broker/cache not public, no real secrets, project-scoped cleanup |
| **Total** | **100** | **Evaluated on observed evidence and reasoning, not line count** |

If a step fails due to architecture, registry, or host network limitations, record an **evidence-backed blocker** instead of enabling privileged/host networking or recklessly deleting volumes.

## 22. Extension Exercises After Passing the Core Lab

### 22.1. Add a One-Shot Test

Design an `integration-test` service running Python/curl, enabled only under profile `test`, waiting for `api` healthy, submitting a job, and polling with a bounded timeout. The test service must return a **non-zero exit code** on failure; in CI, use `--exit-code-from`/`--abort-on-container-exit` as supported to fail the pipeline.

**Criteria:** Do not swallow exit codes, do not rely on old job IDs, clean up the project even on test failure, and do not poll forever.

### 22.2. Add a Dead-Letter Queue for Invalid Payloads

Because the current worker calls `basic_reject(requeue=False)`, malformed messages are dropped when no DLX/DLQ is configured. Design queue arguments/policies with a dead-letter exchange, retention, and properly authorized poison-message inspection.

**Criteria:** An invalid message does not trigger infinite worker retries; its payload is retained/monitored per policy without leaking PII. If testing raw invalid publishes, do so strictly against an isolated lab RabbitMQ instance.

### 22.3. Add a Durable Job Database

Add PostgreSQL or a managed database as the authoritative store for `job_id`, `state`, and `result`; demote Redis to a cache refreshable from the DB. When API/worker record transitions, use transactions/idempotency keys and consider a transactional outbox to solve dual writes between the database and broker.

**Criteria:** Restarting Redis does not cause the API to "forget" completed jobs; DB backup/restore is verified. Never bind-mount live PostgreSQL data into a workspace and hot-copy it for backup.

### 22.4. Measure the Queue Instead of Just Counting Containers

Submit 20 jobs with short strings and measure throughput and latency with `worker=1` vs. `worker=2`, keeping request rates low on a lab machine. Observe `messages_ready`/`unacknowledged`, Docker CPU/RAM, and completion time.

**Criteria:** Report measured figures without claiming exact 2x speedup; analyze broker, Redis, Python worker, and host resource budgets.

### 22.5. Standardize Config Across Dev/Test/Staging

Move non-sensitive parameters into `--env-file` and reviewed Compose overrides; pass secrets separately without committing passwords. Use `docker compose config --quiet` and filter inspected fields rather than printing entire resolved environments containing secrets.

**Criteria:** The same tested image digest deploys across different environment configs without arbitrarily rebuilding the app in staging/prod.

## 23. Cleaning Up Resources After Practice

### 23.1. Verify the Right Project Before Cleanup

```bash
docker context show
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml config --quiet
```

Confirm you are in the **lab directory**, targeting the right Docker context, and that `flow-lab-002` is genuinely the project you created. If further inspection is needed, capture logs/IDs before stopping.

### 23.2. Stop/Remove Containers and Network While Keeping the Broker Volume

```bash
docker compose -p flow-lab-002 -f compose.yaml down
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker volume ls --filter label=com.docker.compose.project=flow-lab-002
```

Normal `down` removes the project's containers and network, **without removing named volume** `broker_data` or cached images. On the next start with the same project name, the broker can read saved state from that volume; tests requiring a clean slate must be intentionally designed and approved rather than auto-deleting volumes.

If you later wish to free the lab volume, confirm that the volume **contains only dummy data from this exercise** and follow a deletion procedure that verifies name and ownership; this lesson **does not provide an automatic volume-deletion command**.

### 23.3. Do Not Confuse Cleanup with Resetting Data Sources

The Redis cache here was configured without persistence and thus lost state on restart; RabbitMQ uses its own volume and follows a different lifecycle. No single `down` command gives them **identical storage semantics**. In real systems, container lifecycles, data retention, backup/restore, schemas, and secret rotation are distinct processes.

## 24. References and Conclusion

- [Docker Compose — Overview](https://docs.docker.com/compose/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Startup order and dependencies](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Healthchecks and restart in the service model](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine — Storage volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/)
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/)
- [Pika — BlockingConnection adapter](https://pika.readthedocs.io/en/stable/modules/adapters/blocking.html)
- [redis-py — Client documentation](https://redis.readthedocs.io/en/stable/)

**Conclusion:** A multi-container system is only proven when you can trace **a single job end to end: HTTP API accepts the request → RabbitMQ stores and delivers the message → worker processes and ACKs → Redis stores state/result → API reads back the result**. `docker compose ps`, healthchecks, and `depends_on` are starting points, not substitutes for cross-service business testing. RabbitMQ durable/persistent messages, publisher confirms, and manual ACKs control delivery steps; they **do not guarantee exactly-once processing or act as a results database**. A TTL-bound Redis cache is useful for fast lookups, yet a non-persistent cache can lose ACKed results. For critical systems, add a durable data store, idempotency, outbox/DLQ, secret management, metrics, backups, graceful shutdown, and safe recovery drills.

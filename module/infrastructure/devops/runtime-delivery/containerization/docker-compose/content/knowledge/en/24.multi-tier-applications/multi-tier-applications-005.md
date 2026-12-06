# Passing Connection Configuration Between an Application and a Cache or Message Broker

> **Chapter:** Multi-tier Applications  
> **Module:** DEVOPS_DOCKER_COMPOSE — Declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-test stacks, handling dependencies, secrets, persistent data, and runtime incidents.

In a multi-tier application, the API rarely works alone. It may read/write a Redis **cache** to offload database queries and exchange events through a RabbitMQ **message broker** for asynchronous processing. When moving from running everything locally on a laptop to Docker Compose, a very common mistake is leaving the application configured to connect to `localhost:6379` or `localhost:5672`. Inside the API container, `localhost` is **the API container itself**, not Redis, RabbitMQ, or the host machine.

The fix goes beyond swapping a host string. The application needs a **connection configuration contract** covering hostname, internal port, protocol, authentication credentials, virtual host/database, timeouts, retries, and network scope. Compose supplies DNS by **service name** on shared networks; `environment`, `env_file`, and config/secret sources pass required values into containers. Yet Compose **does not invent credentials, rewrite application connection logic, or guarantee dependencies stay healthy after startup**.

This lesson guides you in designing that contract and practicing with three containers: a **Python HTTP app**, **Redis cache**, and **RabbitMQ broker**. The app exposes endpoints to verify liveness and readiness and runs a real Redis read/write plus a real RabbitMQ publish/consume cycle. All lab credentials are **dummy values for learning only** and must never be used in production.

## 1. Learning Objectives and Setup

After this lesson, you will be able to:

1. Distinguish **service hosts/ports inside Compose networks** from host/ports published to the development machine.
2. Pass `CACHE_HOST`, `CACHE_PORT`, `BROKER_HOST`, `BROKER_PORT`, `BROKER_USER`, `BROKER_PASSWORD`, and `BROKER_VHOST` into an app via Compose.
3. Understand the relationship between `.env` for **Compose config interpolation**, `environment` for **container runtime variables**, and `env_file`.
4. Connect to Redis using its client protocol and to RabbitMQ via **AMQP**, without confusing it with the management UI port.
5. Distinguish a running container, a healthy service, an open TCP port, valid authentication, and an actual successful cache/publish/consume operation.
6. Configure `depends_on: condition: service_healthy` for startup while still implementing timeouts/retries for runtime dependency failures.
7. Separate non-sensitive config (host/port) from credentials; avoid turning environment variables, `.env` files, or connection URLs into a "secret vault".
8. Diagnose DNS failures, `localhost` mistakes, wrong ports, wrong user/vhost, missing networks, queue permissions, stale volumes, and dropped connections.
9. Recognize when cache data may be lost and when messages require durability, acks, retries, and idempotency.

**Setup:** Docker Engine or Docker Desktop, Docker Compose V2, an editor, and a terminal. The example uses `python:3.12-slim`, `redis:7-alpine`, and `rabbitmq:4-management-alpine`; on first run you need to pull images and install Python packages during build:

```bash
docker compose version
docker version
```

The lab runs in a dedicated directory with public ports only for the API, bound on host loopback. If the machine cannot reach registries to pull packages/images, resolve registry connectivity or use an approved internal mirror; that is not a Compose service DNS issue.

## 2. Architecture Overview: How the Three Tiers Communicate

```text
Browser / curl on host
        |
        | http://127.0.0.1:18080
        | host port -> container port 8080
        v
 +-------------------------+
 | app (Python HTTP)       |
 | - CACHE_HOST=cache      |
 | - BROKER_HOST=broker    |
 | - /live, /ready, /demo  |
 +-------------------------+
        |              |
        | Redis TCP    | AMQP TCP
        | cache:6379   | broker:5672
        v              v
 +-------------+    +----------------------+
 | cache       |    | broker               |
 | Redis       |    | RabbitMQ             |
 | in-memory   |    | exchanges / queues   |
 +-------------+    +----------------------+
        ^              ^
        |              |
        +--------------+
       Compose network: backend

Do not publish 6379 or 5672 to the host for internal app communication.
```

**Role breakdown:**

| Component | Purpose | Protocol/endpoint in lab | Data state |
|---|---|---|---|
| `app` | Receives HTTP, reads cache, publishes/consumes events | Listens on `0.0.0.0:8080` inside container | Stores no critical state in writable layer |
| `cache` | Fast reads; tolerates cache rebuilds on loss | Redis protocol at `cache:6379` | Lab **disables persistence** to show cache is ephemeral |
| `broker` | Receives/routes messages for consumers | AMQP 0-9-1 at `broker:5672` | Lab uses a named volume for broker state; test messages are transient |
| Host | Calls demo API | `127.0.0.1:18080` | Does not connect directly to cache/broker |

In real systems, brokers may serve many publishers and consumers, while caches have eviction, TTLs, and distinct data policies. They serve different roles: **Redis is not automatically an acknowledged queue like RabbitMQ**, and RabbitMQ should not blindly replace a lookup cache.

## 3. The Golden Rule: Use Service Names, Never `localhost`

### 3.1. Compose Service-Name DNS

When containers join the same Compose network, they resolve **service** names to current container IPs. With:

```yaml
services:
  app:
    networks: [backend]

  cache:
    networks: [backend]

  broker:
    networks: [backend]

networks:
  backend: {}
```

the application inside `app` can connect to:

```text
Redis:     cache:6379
RabbitMQ:  broker:5672
```

Service names exist within the matching network scope; do **not** assume they resolve from arbitrary containers elsewhere on Docker Engine, from the host machine, or over the Internet.

### 3.2. Five Easily Confused Values

| Value | Meaning | Use from inside `app` container? |
|---|---|---|
| `localhost:6379` | Port 6379 **inside the `app` container itself** | **No**, unless Redis runs in the same network namespace |
| `cache:6379` | Redis service on the shared Compose network | **Yes**, in the lab |
| `127.0.0.1:18080` | HTTP API port published on the **host** | **No**, not a Redis/RabbitMQ address |
| `broker:5672` | AMQP port inside the RabbitMQ container | **Yes**, in the lab |
| `broker:15672` | RabbitMQ HTTP Management Plugin port (if enabled) | **No**, not the client AMQP port |

In Compose, `ports: "127.0.0.1:18080:8080"` maps **host 18080 → container 8080**. `app` talks to `cache` and `broker` over their **container ports**, not host ports. Neither Redis nor RabbitMQ needs `ports` when only services on the same network use them.

### 3.3. Avoid Depending on Container IPs

Container IPs can change whenever `docker compose up` recreates services. For example, **never** hardcode:

```text
CACHE_HOST=172.19.0.3
BROKER_HOST=172.19.0.4
```

Use `CACHE_HOST=cache` and `BROKER_HOST=broker`. Clients still need to handle **closed stale TCP connections** and re-resolve DNS on reconnect; service-name DNS does not mean a connection lives forever.

### 3.4. Network Scope Matters More Than `container_name`

Service discovery does not require `container_name`. If `app` is only on `frontend` while `cache` is only on `backend`, they cannot talk just because they belong to the same Compose project. Place them on an appropriate shared network, or design an authorized proxy/gateway.

Attaching networks limits reachable paths, but **does not replace** authentication, TLS, least privilege, or Docker daemon hardening.

## 4. Connection Configuration Contract: What Must the App Receive?

Never hardcode addresses or credentials inside application source code. Define a clear contract:

| Variable in app | Dev example | Role |
|---|---|---|
| `CACHE_HOST` | `cache` | Redis service hostname on the network |
| `CACHE_PORT` | `6379` | Redis port **inside the container** |
| `CACHE_DB` (if used) | `0` | Logical Redis database when supported |
| `CACHE_TTL_SECONDS` | `60` | Cache expiration duration for business keys |
| `BROKER_HOST` | `broker` | RabbitMQ hostname |
| `BROKER_PORT` | `5672` | Lab's non-TLS AMQP 0-9-1 port |
| `BROKER_USER` | `lab` | RabbitMQ client identity |
| `BROKER_PASSWORD` | **Dummy** string | Credential for AMQP auth; sensitive in production |
| `BROKER_VHOST` | `/` | RabbitMQ virtual host, a logical namespace of queues/exchanges |
| `CONNECT_TIMEOUT_SECONDS` | `3` | Connection timeout limit |

Real setups may also include TLS, CA bundles, Redis ACL username/password, retry limits, heartbeats, connection pool sizes, and exchange/queue names. Not every service needs a single combined connection URL; separate fields are easier to configure, validate, and keep free of encoding bugs in this lab.

### 4.1. Non-Sensitive Configuration Differs from Secrets

Hostname `broker`, port `5672`, and vhost `/` are **configuration**, appropriate for `environment`. Passwords, tokens, and private keys are **secrets**; production should supply them via a secrets manager or proper secret injection with access controls and rotation.

In the lab, dummy strings illustrate how values are passed. Never assume putting a password into `.env`, `environment`, or a URI encrypts it.

### 4.2. When to Use Connection URIs

A Redis client can accept:

```text
redis://cache:6379/0
```

An AMQP client typically uses a URI like:

```text
amqp://USER:PASSWORD@broker:5672/%2F
```

`%2F` is the percent-encoded form of **vhost `/` ** in an AMQP URI. If usernames or passwords contain special characters like `@`, `:`, `/`, `%`, or `?`, each component must be properly URL-encoded. Never build URIs via naive string concatenation, and **never print URIs containing passwords into logs**.

The lab app passes discrete fields to client libraries to avoid encoding mistakes and prevent exposing sensitive URIs during debugging. With TLS, schemes and ports change (e.g. `amqps` typically uses 5671, Redis TLS varies by config), and certificate verification must be enabled—simply changing the scheme does not make it secure.

## 5. `.env`, `environment`, `env_file`, and Compose Interpolation

### 5.1. `.env` Does Not Automatically Populate Container Environments

Compose reads `.env` to **interpolate `${VAR}` expressions inside `compose.yaml`**. Simply placing a variable in `.env` does **not** inject it into every container's environment.

For example:

```dotenv
BROKER_DEMO_USER=lab
BROKER_DEMO_PASSWORD=lab-training-only-not-a-secret
```

And:

```yaml
services:
  app:
    image: example/app:demo
    environment:
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER}"
      BROKER_PASSWORD: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD}"
```

**`environment` itself** declares `BROKER_USER` and `BROKER_PASSWORD` inside the container; `.env` supplies the values Compose renders into them. `example/app:demo` is illustrative only and not used to run the lab.

`${VAR:?message}` makes Compose fail fast if a required variable is missing or empty, which is much better than silently connecting with a blank password. In real deployments, replace dummy passwords with an approved secret management mechanism.

### 5.2. `env_file` Is Another Injection Path

```yaml
services:
  app:
    image: example/app:demo
    env_file:
      - ./app.dev.env
```

`env_file` loads variables from a file into the **service container's** environment. By contrast, `--env-file` on the CLI primarily selects an env file for **Compose config interpolation** during that command. A project may use both; know **which layer provides which values**.

If the same key appears in both `env_file` and a service's `environment`, `environment` takes precedence per Compose rules. Precedence also involves shell environment, env files, interpolated values, and image `ENV`; in critical projects, verify with a safe check instead of guessing.

### 5.3. Do Not Leak Passwords While Debugging

`docker compose config` prints the interpolated model, which may reveal credentials. `docker inspect` and container environments can expose sensitive values too. Never paste raw output into public tickets or CI artifacts.

In the lab, validate the model using:

```bash
docker compose config --quiet
docker compose config --services
```

When verifying that the app received the right host/port, **print only non-secret keys**:

```bash
docker compose exec -T app python -c "import os; print(os.environ['CACHE_HOST']); print(os.environ['CACHE_PORT']); print(os.environ['BROKER_HOST']); print(os.environ['BROKER_PORT'])"
```

Never run unfiltered `print(os.environ)` or `env` when a container holds real credentials.

## 6. Redis Cache and RabbitMQ Broker Have Different Semantics

### 6.1. A Cache Is Not the Source of Truth

A cache usually stores data that can be rebuilt from a database or another service. Patterns like **cache-aside** work as: read cache; on miss, read source data; write cache with a TTL; return result. If Redis loses data, database load may increase, but business records should not vanish **just because the cache is empty**.

```text
GET data K
    |
    v
Check Redis cache
    |
    +-- Hit  --> return fast
    |
    +-- Miss --> read database / source of truth
                       |
                       +-- set cache K with TTL
                       +-- return result
```

Do not assume everything in Redis is disposable cache: Redis also offers data structures, streams, and persistence. **In this lab**, we intentionally disable Redis persistence to underscore that the demo cache is **non-durable**.

### 6.2. A Broker Delivers Messages, Not Just Key Lookups

RabbitMQ provides exchanges, queues, bindings, publishers, consumers, and message acknowledgements. In a typical workflow:

```text
Publisher (app)
    |
    | basic_publish
    v
Exchange / routing key
    |
    v
Queue
    |
    | delivery
    v
Consumer (worker)
    |
    +-- Success          --> ack
    +-- Transient error  --> retry/nack/requeue per policy
    +-- Permanent error  --> dead-letter/quarantine per policy
```

There is no automatic exactly-once guarantee just because RabbitMQ runs in Compose. Consumers need idempotency, transaction boundaries, safe acking, duplicate handling, publisher confirms, and dead-letter policies when high reliability is required.

### 6.3. Ports and Protocols Must Match the Client

| Service | Common port | Purpose |
|---|---|---|
| Redis | `6379/TCP` | Redis protocol (non-TLS default in lab) |
| RabbitMQ | `5672/TCP` | Non-TLS AMQP in lab |
| RabbitMQ | `5671/TCP` | AMQP over TLS **if a TLS listener is configured** |
| RabbitMQ Management | `15672/TCP` | HTTP management UI/API when plugin is enabled |

The Pika client uses `BROKER_PORT=5672`. Trying to speak AMQP to `15672` (the HTTP UI) fails even when hostname `broker` is right.

## 7. Readiness: Do Not Confuse Listener, Authentication, and Business Operations

### 7.1. Four Check Layers

| Layer | Check | Limitation |
|---|---|---|
| Container state | `docker compose ps -a` shows `running` | Process may not be ready for connections yet |
| Dependency health | `redis-cli ping`; `rabbitmq-diagnostics -q ping` | Redis answers PING and RabbitMQ Erlang node answers; **does not prove** app AMQP credentials/vhost work |
| App connectivity | App itself calls `Redis.ping()`, opens AMQP connection/channel with app identity | Catches hostname, TCP, auth, vhost, and client/permission errors |
| Functional smoke test | App `SET/GET` Redis; publishes then consumes message on demo queue | Proves the specific data path **at the moment tested** |

A server-level healthcheck cannot verify every workload or application permission on its own. Specifically, `rabbitmq-diagnostics -q ping` confirms the RabbitMQ node responds, **not** that a client in another container can open AMQP 5672 with its own user/vhost.

### 7.2. Using `depends_on` to Reduce Startup Races

```yaml
services:
  app:
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
```

Compose waits for both dependencies to pass healthchecks before starting `app` in the startup graph. Yet `service_healthy` only guarantees **what the healthcheck checks**. If app credentials are wrong or the broker changes state after `app` starts, `depends_on` will not fix errors or reconnect.

### 7.3. Client Timeouts and Retries

When RabbitMQ restarts:

- Existing connections/sockets may close.
- Consumers may need to reopen channels and re-subscribe.
- Publishers may need **controlled** retries and handling for uncertain publish outcomes.
- Use backoff and jitter when many clients reconnect to avoid a "thundering herd".

When Redis is unavailable, clients should set proper `socket_connect_timeout` and `socket_timeout`; the app must define a **fallback** or unready state instead of hanging requests forever.

**Never** let an infinite retry loop mask invalid passwords or vhosts. Separate transient errors (network blips, listener booting) from permanent configuration errors (bad credentials, missing permissions, wrong vhost name).

## 8. Lab: Python App Connecting to Real Redis and RabbitMQ

The lab has three services: `cache`, `broker`, and `app`. `app` listens over HTTP and exposes:

| Endpoint | Purpose | Side effects |
|---|---|---|
| `GET /live` | Confirms the HTTP process responds | Does not depend on cache/broker |
| `GET /ready` | Connects to Redis and opens a RabbitMQ connection/channel | Read-only / sends no test message |
| `POST /demo` | Writes/reads a Redis key and publishes/consumes a RabbitMQ message via a temporary queue | Has demo side effects; do not use as healthcheck |

Start by running **only this lab project** without modifying stacks serving real data. The app uses a dedicated lab RabbitMQ user rather than the default `guest`, since RabbitMQ `guest` is normally restricted to broker localhost connections.

### 8.1. Directory Structure

```text
compose-cache-broker-lab/
  compose.yaml
  .env
  .dockerignore
  Dockerfile
  requirements.txt
  app.py
```

Create the directory and place these exact six files inside. The code blocks below are the **contents of each file**, not auto-generation commands. The password in `.env` is a dummy string safe to display in this lesson.

### 8.2. `.env` — Demo Values, Not a Secret Vault

```dotenv
BROKER_DEMO_USER=lab
BROKER_DEMO_PASSWORD=lab-training-only-not-a-real-secret
```

These values create the RabbitMQ user **during demo broker initialization** and are passed to the app environment via Compose `environment`. In real projects, never commit `.env` files containing secrets; consider providing a `.env.example` with variable names and safe placeholders.

### 8.3. `requirements.txt`

```text
redis==5.2.1
pika==1.3.2
```

`redis` is the Python Redis client; `pika` is the AMQP 0-9-1 client for RabbitMQ. Pinning versions in the lab reduces unexpected changes. Production projects also need dependency update workflows, compatibility tests, and vulnerability audits. Image/package downloads must work during build.

### 8.4. App `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8080
CMD ["python", "app.py"]
```

The app image **contains no Redis or RabbitMQ hosts, ports, or passwords**. Those values are supplied at container creation, allowing the same image to run in different environments with different configurations.

### 8.5. `.dockerignore`

```gitignore
.git/
.env
.env.*
secrets/
__pycache__/
*.pyc
.venv/
```

This reduces the risk of copying secrets or extraneous context into the image if the Dockerfile changes later. It **does not** encrypt values passed into containers and does not replace a secret manager.

### 8.6. `app.py` — Real Client, No Hardcoded Endpoints

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pika
import redis


CACHE_HOST = os.environ["CACHE_HOST"]
CACHE_PORT = int(os.environ["CACHE_PORT"])
BROKER_HOST = os.environ["BROKER_HOST"]
BROKER_PORT = int(os.environ["BROKER_PORT"])
BROKER_USER = os.environ["BROKER_USER"]
BROKER_PASSWORD = os.environ["BROKER_PASSWORD"]
BROKER_VHOST = os.environ.get("BROKER_VHOST", "/")


def cache_client():
    return redis.Redis(
        host=CACHE_HOST,
        port=CACHE_PORT,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )


def broker_connection():
    credentials = pika.PlainCredentials(BROKER_USER, BROKER_PASSWORD)
    params = pika.ConnectionParameters(
        host=BROKER_HOST,
        port=BROKER_PORT,
        virtual_host=BROKER_VHOST,
        credentials=credentials,
        socket_timeout=3,
        blocked_connection_timeout=3,
        connection_attempts=3,
        retry_delay=1,
        heartbeat=30,
    )
    return pika.BlockingConnection(params)


def check_dependencies():
    # Redis PING: verify app connects to Redis with current config.
    cache_client().ping()

    # RabbitMQ: verify auth, vhost, and opening an AMQP channel.
    conn = broker_connection()
    try:
        conn.channel()
    finally:
        if conn.is_open:
            conn.close()


def run_demo():
    cache = cache_client()
    cache.set("lab:cache-probe", "cache-ok", ex=60)
    value = cache.get("lab:cache-probe")
    if value != "cache-ok":
        raise RuntimeError("unexpected cache value")

    conn = broker_connection()
    try:
        channel = conn.channel()
        # Random exclusive queue: deleted when this connection closes.
        name = channel.queue_declare(
            queue="", exclusive=True, auto_delete=True
        ).method.queue

        channel.basic_publish(
            exchange="",
            routing_key=name,
            body=b"broker-ok",
        )
        method, _, body = channel.basic_get(queue=name, auto_ack=False)
        if method is None:
            raise RuntimeError("no message in demo queue")
        channel.basic_ack(delivery_tag=method.delivery_tag)
        if body != b"broker-ok":
            raise RuntimeError("unexpected broker message")
    finally:
        if conn.is_open:
            conn.close()

    return {"cache": value, "broker": "broker-ok"}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"status": "alive"})
            return
        if self.path != "/ready":
            self.respond(404, {"error": "not_found"})
            return
        try:
            check_dependencies()
        except Exception as exc:
            # Log exception type only; never print URIs or credentials.
            print("readiness_failed:", type(exc).__name__, flush=True)
            self.respond(503, {"status": "dependencies_unavailable"})
        else:
            self.respond(200, {"status": "ready"})

    def do_POST(self):
        if self.path != "/demo":
            self.respond(404, {"error": "not_found"})
            return
        try:
            result = run_demo()
        except Exception as exc:
            print("demo_failed:", type(exc).__name__, flush=True)
            self.respond(503, {"status": "demo_failed"})
        else:
            self.respond(200, result)


if __name__ == "__main__":
    print(
        f"APP_STARTED cache={CACHE_HOST}:{CACHE_PORT} "
        f"broker={BROKER_HOST}:{BROKER_PORT}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Why does the app use two checks?** `GET /ready` verifies connections without writing demo data; `POST /demo` sets a TTL key in Redis and publishes/consumes on a temporary RabbitMQ queue, then acks. The code avoids printing passwords and returns JSON responses free of credentials.

**Demo code limitations:** Opening a `BlockingConnection` per request keeps the example readable, **not** a high-throughput connection pool design; `/demo` lacks publisher confirms, durable queues, dead-lettering, business idempotency, or distributed transactions. Production requires connection management, publisher confirms, explicit error handling, and backpressure.

### 8.7. Complete `compose.yaml`

```yaml
name: compose-cache-broker-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    networks:
      - backend

  broker:
    image: rabbitmq:4-management-alpine
    environment:
      RABBITMQ_DEFAULT_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER in .env}"
      RABBITMQ_DEFAULT_PASS: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD in .env}"
    volumes:
      - broker_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 5s
      retries: 24
      start_period: 15s
    networks:
      - backend

  app:
    build:
      context: .
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER in .env}"
      BROKER_PASSWORD: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD in .env}"
      BROKER_VHOST: "/"
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).read()"
      interval: 10s
      timeout: 4s
      retries: 3
      start_period: 5s
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  broker_data: {}
```

**Reading the Compose design:**

- `app`, `cache`, and `broker` share the `backend` network, so `app` connects by service hostname.
- Redis and RabbitMQ have no `ports`: `app` talks to them over the internal network, and the host does not need ports 6379/5672.
- Only `app` publishes HTTP `18080` on host loopback. If `18080` is busy, swap **18080** for a free port and adjust `curl` URLs accordingly.
- `cache` disables RDB snapshots and AOF in this lab. Redis data in this lesson **is not meant to survive** recreate/restart.
- `broker_data` is a **named volume** illustrating that broker state differs from cache. However, the demo code uses a **temporary/exclusive queue**, so merely seeing the volume exist does not prove message durability.
- Both dependencies have healthchecks to order startup; the app's healthcheck probes `/live` for the HTTP process. Calling `/ready` reflects cache/broker connectivity at query time.
- `RABBITMQ_DEFAULT_USER` and `RABBITMQ_DEFAULT_PASS` initialize the user when the broker volume is fresh; once RabbitMQ data already exists on the volume, editing those environment variables **must not be assumed to change an existing user's password**.

### 8.8. Validating Config and Starting Up

From the directory containing the six files:

```bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps -a
```

Expect three services: `app`, `cache`, `broker`. RabbitMQ may boot slower than Redis as it starts the Erlang node/plugins and listeners. Compose waits for `cache` and `broker` to become healthy before starting `app`, though `rabbitmq-diagnostics ping` does not verify app AMQP user/vhost directly; `app` still needs to test connecting.

Check logs without exposing credentials:

```bash
docker compose logs --no-color --tail=60 cache broker app
```

Expect `app` to log the **non-sensitive** host and port values:

```text
APP_STARTED cache=cache:6379 broker=broker:5672
```

Do not treat this log line as proof both dependencies authenticated successfully: it only confirms the app received those host/port values.

### 8.9. Verifying HTTP Liveness and Readiness

From Bash, WSL, macOS, or a terminal with `curl`:

```bash
curl -fsS http://127.0.0.1:18080/live
curl -fsS http://127.0.0.1:18080/ready
```

Expected:

```json
{"status":"alive"}
```

and when both dependencies accept the app's credentials:

```json
{"status":"ready"}
```

On PowerShell, you can use:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:18080/live"
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:18080/ready"
```

If `/live` returns 200 while `/ready` returns 503, the HTTP process is running, yet **at least one dependency connection failed** at check time. Do not blindly restart `app` first; inspect Redis/RabbitMQ logs and related config.

### 8.10. Running the Simulated Operation Across Both Tiers

```bash
curl -fsS -X POST http://127.0.0.1:18080/demo
```

On PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18080/demo"
```

On success, JSON resembles:

```json
{"cache":"cache-ok","broker":"broker-ok"}
```

This proves:

1. The Python app resolved and connected to `cache:6379`.
2. The app wrote `lab:cache-probe` with a 60-second TTL and read it back.
3. The app authenticated to RabbitMQ `broker:5672` using `BROKER_USER`, `BROKER_PASSWORD`, and `BROKER_VHOST`.
4. The app declared a temporary queue, published a message, fetched it with `basic_get`, called `basic_ack`, and closed the connection.

Do not treat this as a test of message durability, exactly-once delivery, or millions of requests per second. It verifies **connection configuration and basic protocol operations**.

### 8.11. Verifying Directly from Dependency Containers

From the lab directory:

```bash
docker compose exec -T cache redis-cli ping
docker compose exec -T broker rabbitmq-diagnostics -q ping
```

Expect Redis to print `PONG` and RabbitMQ diagnostics to succeed. These run **inside the dependency containers themselves**; they do not replace `GET /ready`, because `app` could still have the wrong user/vhost or be blocked by network scope.

To inspect which hosts/ports `app` actually received, print only non-sensitive variables:

```bash
docker compose exec -T app python -c "import os; print('cache='+os.environ['CACHE_HOST']+':'+os.environ['CACHE_PORT']); print('broker='+os.environ['BROKER_HOST']+':'+os.environ['BROKER_PORT'])"
```

To verify service DNS from `app`, you can use standard Python:

```bash
docker compose exec -T app python -c "import socket; print(socket.getaddrinfo('cache',6379)[0][4]); print(socket.getaddrinfo('broker',5672)[0][4])"
```

Printed IPs are only transient runtime observations. **Never copy IPs** into `compose.yaml` or connection strings.

## 9. Deliberate Fault Injection: App Running While a Dependency Disappears

This experiment clarifies the difference between liveness, readiness, and connection continuity. Never run these stop commands against a project serving real users.

### 9.1. Stopping the Redis Cache

```bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Expected:

- `/live` still returns HTTP 200 because the app process is running.
- `/ready` returns HTTP 503 because the app cannot reach Redis `cache:6379`.
- `/demo` also returns 503 because the cache operation cannot finish.

In Windows PowerShell, `Invoke-WebRequest` can inspect the HTTP status, though some PowerShell versions throw an exception on 503. That is an **intentional failure result**, not a bug in the example.

### 9.2. Starting Redis Back Up

```bash
docker compose start cache
docker compose ps -a cache
curl -i http://127.0.0.1:18080/ready
```

Retry `/ready` only after Redis is accepting connections. Expect the app to recover **without recreating the app container** because each request opens a fresh Redis/AMQP client. Applications using long-lived connection pools must implement proper reconnect and dead-connection eviction.

The cached test value may be gone after Redis restarts because the lab **disabled persistence**. Running `POST /demo` again repopulates the key. Never make cache data the sole source of truth for critical business state.

### 9.3. Stopping RabbitMQ

```bash
docker compose stop broker
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

`/live` still returns 200, while `/ready` returns 503 because the AMQP connection cannot open. The request may take slightly longer due to the client's short retry (`connection_attempts=3`). This demonstrates why timeouts, bounded retries, and HTTP request budgets matter.

Recover:

```bash
docker compose start broker
docker compose ps -a broker
curl -i http://127.0.0.1:18080/ready
```

Do not test connecting before RabbitMQ is actually ready, and remember diagnostics `ping` does not test app credentials/vhost directly. If readiness stays broken, inspect app/broker logs.

### 9.4. Why You Shouldn't Auto-Restart the App Whenever DB/Cache/Broker Changes State

`depends_on.condition: service_healthy` mainly orders **initial startup**. It does not maintain a permanent "liveness pact" between `app` and its dependencies. If Redis drops at runtime, the app must return appropriate errors/fallbacks and retry connecting. If RabbitMQ restarts, publishers and consumers must recreate connections/channels and handle unconfirmed messages.

The app's Compose restart policy **does not trigger just because Redis or RabbitMQ healthchecks turn unhealthy**. Application-level reconnection and error handling remain essential.

## 10. Data, Message Delivery, and Durability Semantics Differ

### 10.1. Cache: TTL and Rebuildability

Redis `SET` in the lab uses `ex=60`. After 60 seconds, the key expires even while Redis runs. That is normal cache behavior. For production caches:

- Design TTLs, invalidation, and eviction policies around business needs.
- Distinguish "cache miss" from "cache unavailable".
- Protect against cache stampedes when many requests miss simultaneously.
- Evaluate Redis persistence if Redis also stores **non-rebuildable** data—at which point its role is no longer pure caching.
- Set memory limits and monitor hit/miss ratios, latency, and connection errors.

`--save "" --appendonly no` in the lab solely demonstrates **Redis without snapshots/AOF**; never copy these flags onto a Redis instance holding important data.

### 10.2. Broker: Queue and Message Durability Are Separate Contracts

The lab mounts `broker_data:/var/lib/rabbitmq`, yet the queue in `/demo` is **exclusive and auto-deleted with the connection**, not a durable queue. Using a named volume **does not turn transient messages into persistent ones**.

Building reliable flows requires combining several mechanisms:

| Mechanism | Question it addresses | Notes |
|---|---|---|
| Durable queue / quorum queue as appropriate | Does the queue definition survive broker restarts? | Choose queue type/durability per RabbitMQ version |
| Persistent message | Is the message persisted per broker policy? | Works with a suitable queue; not an absolute guarantee alone |
| Publisher confirms | Did the broker confirm receipt/responsibility for the publish? | Reduces "false success" publishes |
| Consumer manual ack | Did the consumer finish processing the message? | Ack **after** safe processing; avoid loss/duplication |
| Retry / dead-letter | How are failing messages handled? | Bounded retries, delays, and clear visibility |
| Idempotency | If redelivered, will business writes duplicate? | Mandatory to address under at-least-once delivery |
| Backups / cluster topology | How do we recover if broker/host/volume fails? | Local volumes do not replace HA or backups |

Real RabbitMQ publishers/consumers must select exchanges, queues, routing keys, permissions, versions, and consumer concurrency carefully. Never let `GET /ready` publish test messages into a **production queue** and create junk business data.

### 10.3. Never Use `docker compose down -v` to "Reset Credentials"

In the lab:

```bash
docker compose down
```

preserves the `broker_data` named volume by default. If you change `BROKER_DEMO_PASSWORD` in `.env` and run `up` against the same volume, **do not assume the RabbitMQ user in the existing data store changed passwords**. In real systems, use RabbitMQ/identity provider credential rotation workflows, distribute the new secret to clients, verify, and revoke the old credential.

The command:

```bash
# WARNING: can delete the project's broker named volume.
docker compose down --volumes
```

should only be used when **intentionally wiping an isolated lab** and confirming no needed data exists. It is not a production secret-rotation strategy.

## 11. Designing Safer Credentials for Production

### 11.1. Where Should Each Value Live?

| Data type | Common appropriate channel | Avoid |
|---|---|---|
| Service hostname, internal port, vhost name | Controlled `environment`/config files | Hardcoded IPs/container IDs |
| TTL, retry limit, timeout | Validated `environment`/config | Infinite/unbounded values |
| Redis ACL user, RabbitMQ username | Role-scoped config; some orgs treat usernames as sensitive | Unnecessary sharing |
| Passwords/tokens/private keys | Secret manager, runtime secret mount, proper identity | Committing to Git, Dockerfile `ARG`/`ENV`, logs |
| CA certificates/trust bundles | File/config/secret per sensitivity and trust policy | Disabling TLS verification "just to make it work" |

In local Docker Compose, `secrets` are typically mounted as files under `/run/secrets/...`. **The app must be written to read that file** (or use `*_FILE` variables when an image/client genuinely supports them).

### 11.2. Illustrating File-Based Password Injection for the App

Example switching to file-based secret injection:

```yaml
services:
  app:
    build: .
    environment:
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: lab
      BROKER_VHOST: "/"
      BROKER_PASSWORD_FILE: /run/secrets/broker_password
    secrets:
      - broker_password

secrets:
  broker_password:
    file: ./secrets/broker_password.txt
```

In the Python app, read it as:

```python
from pathlib import Path
import os

password_path = os.environ["BROKER_PASSWORD_FILE"]
broker_password = Path(password_path).read_text(encoding="utf-8").rstrip("\r\n")
```

This is an **alternative illustration** to plaintext environment variables in the lab; do not paste this fragment into the lab while dropping RabbitMQ's own user setup. The broker must also receive/manage the matching valid credential via methods **actually supported by the image and secret system**. Never assume every official image supports `*_FILE`.

Local Compose secrets control **which services mount which file**; they **do not provide encryption at rest, rotation, IAM, or centralized auditing** like a managed secret manager. Host/CI source files still need protection.

### 11.3. Do Not Use the Default `guest` Account Across Containers

RabbitMQ ships with a default `guest` account in many dev setups, typically restricted to connections from the broker's localhost. The app runs in **another container**, so do not configure `guest/guest` and call it production-ready. The lab creates `lab` specifically to avoid this restriction; production requires dedicated roles, vhosts, least-privilege configure/write/read permissions, and rotation.

### 11.4. TLS Is Part of the Connection Contract

When brokers or caches sit across trust boundaries, enable TLS:

- Verify **hostname/server certificate** using an appropriate CA.
- Configure the client library's TLS context properly (Pika or `redis-py`).
- Never log connection URLs containing passwords; never disable certificate verification.
- Distinguish `amqp`/`amqps` and `redis`/`rediss` along with the ports/listeners actually enabled.
- Account for certificate rotation and reconnects; a client holding an open connection will not switch to a renewed certificate automatically.

An isolated Compose network shrinks the connection surface, but does not encrypt traffic in transit or stop a compromised service.

## 12. Inspecting Each Configuration Layer When Troubleshooting

### 12.1. Recommended Diagnostic Sequence

```text
App cannot connect to cache/broker?
   |
   +-- (1) Are the app's env vars right?
   |      CACHE_HOST=cache / BROKER_HOST=broker
   |      port 6379 / 5672, user, vhost, TLS?
   |
   +-- (2) Are services created and running?
   |      docker compose ps -a
   |
   +-- (3) Do app and dependencies share a network?
   |      docker inspect Mounts/Networks (select needed fields)
   |
   +-- (4) Does DNS resolve from the app container?
   |      socket.getaddrinfo("cache", 6379)
   |
   +-- (5) Are dependency listeners/health working?
   |      redis-cli ping / rabbitmq-diagnostics ping
   |
   +-- (6) Can the app client authenticate?
   |      Redis.ping / Pika BlockingConnection + channel
   |
   +-- (7) Do functional commands have permissions and succeed?
          Redis SET/GET, RabbitMQ queue/publish/consume
```

### 12.2. Symptom and Cause Table

| Symptom | Common cause | Resolution |
|---|---|---|
| `Name or service not known` for `cache` | Wrong service hostname, app not on shared network, wrong Compose project | Check `services`/`networks` and DNS from app container |
| `Connection refused` to `localhost:6379` | `localhost` refers to the app container | Use `CACHE_HOST=cache` on shared network |
| Cannot connect to RabbitMQ on port 15672 | Confused HTTP management UI with AMQP | Use `broker:5672` for Pika client in lab |
| Cannot ping `cache` by name from host | Compose DNS is scoped to container networks | Test from app container or publish port only when truly needed |
| `cache` healthy yet app errors | Wrong endpoint/port, ACL/TLS, or network from app | Check app config, Redis client, and network; server health isn't enough |
| `broker` healthy yet `/ready` returns 503 | Wrong user/vhost/permission or AMQP listener not ready | Inspect redacted app/broker logs; verify auth/vhost/listener |
| RabbitMQ reports `ACCESS_REFUSED` | Invalid credential/vhost/permissions; `guest` blocked remotely | Provision dedicated user, vhost, and proper permissions |
| Changed password in `.env` and connection fails | RabbitMQ credentials on existing volume weren't updated by bootstrap vars | Rotate user/password via broker mechanism |
| `docker compose config` looks right yet app lacks env | Variable only in `.env`, not wired into `environment`/`env_file` | Check env contract and app env-reading code |
| App hangs when dependency stops | Client lacks connect/read timeouts or loops forever | Set timeouts and bounded retries |
| App started fine, then fails after broker restart | Old connection/channel closed | Reconnect, recreate channel/consumer, handle uncertain publishes/acks |
| Redis key disappears after restart | Lab disabled persistence or TTL expired | Distinguish cache miss from source-data loss |
| Broker has a volume yet test messages vanish | Queue is exclusive/transient, delivery mode not durable | Configure durability on queues/messages per broker policy |
| CI job reads another job's data | Shared project name, external volume/network/backend | Isolate project/volume/credentials per environment |
| Host port 18080 already in use | Another process holds the port | Change host port, keep container port 8080 |
| App container `running` yet HTTP unusable | App hasn't opened listener or failed readiness | Check `/live`, `/ready`, logs, and startup timing |
| `BROKER_PASSWORD` leaked in logs | Printed env/URI or enabled verbose debug | Redact, rotate any real credentials, and fix logging |

### 12.3. Inspection Commands Without Printing Passwords

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=80 app cache broker
docker compose ps -q app
```

To inspect the `app` container's networks, replace `CONTAINER_ID` with the ID retrieved above:

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
```

Select specific fields instead of dumping full environment variables or `docker inspect`, as config output can expose secrets. To test ports from `app` without netcat, use Python:

```bash
docker compose exec -T app python -c "import socket; s=socket.create_connection(('cache',6379),3); print('cache TCP reachable'); s.close()"
docker compose exec -T app python -c "import socket; s=socket.create_connection(('broker',5672),3); print('broker TCP reachable'); s.close()"
```

**A passing TCP check does not prove** Redis ACLs, RabbitMQ AMQP authentication, virtual hosts, or publish permissions work. Call `/ready` and `/demo` to verify protocol/application behavior.

## 13. Development, Integration Testing, and Release Workflows

### 13.1. Local Development

```text
1. Prepare Compose file + .env with DEMO values
2. docker compose config --quiet
3. docker compose up -d --build
4. docker compose ps -a
5. GET /live; GET /ready; POST /demo
6. Edit app -> rebuild image/app as needed
7. Inspect logs and HTTP statuses without printing passwords
8. docker compose down (preserving volumes if needed)
```

Do not force cache/broker to publish ports to the host just so containerized apps can reach them. If host GUI debugging is needed, bind localhost carefully with appropriate auth/CSRF/TLS and disable it when finished.

### 13.2. CI / Integration Tests

CI needs a reproducible stack where each job isolates data and project names. Workflow:

1. Check out the target commit, build/pull the app image, and use tested dependency image versions.
2. Supply dummy/test credentials or CI secrets per policy; never use production users/passwords.
3. Start the stack with `docker compose up -d --build` and wait for readiness.
4. Test `GET /ready` and end-to-end operations (publish/consume, cache hit/miss) with clear test exit codes.
5. Simulate dependency restarts in an isolated test environment to verify reconnection and duplicate handling.
6. Collect redacted logs/artifacts; clean up containers, networks, and **test volumes** per policy.

Never treat `docker compose up -d` succeeding as a passing connectivity test. It only confirms containers were created/started, not that the app succeeded in Redis/RabbitMQ operations.

### 13.3. Production

Production must address what the lab omits:

- Redis: ACL/TLS as needed, eviction/memory policies, persistence where required, HA or managed cache, cache-miss and latency monitoring.
- RabbitMQ: least-privilege users/vhosts/permissions, TLS, appropriate durable queues, publisher confirms, consumer acks, retry/dead-lettering, monitoring, HA/topology.
- App: pooling/reconnection, error budgets, idempotency, circuit breakers, distinct liveness/readiness, graceful shutdown, and resource limits.
- Secrets: secret manager or secure runtime mount mechanism, rotation, revocation, and auditing.
- Releases: image versions/digests, backups/restores (for stateful data), rollbacks, alerting, and compatibility tests.

Compose fits many dev/test setups and smaller deployments, yet **does not automatically provide** distributed broker failover, high availability, or distributed system security/durability coordination.

## 14. Advanced Misconfiguration Traps

### 14.1. Using Redis for Cache and RabbitMQ for Bus, Yet Reusing the Same URL

Redis and RabbitMQ speak different protocols. The Redis client expects a Redis endpoint, while Pika expects an AMQP connection. Both using TCP does not make `redis://` and `amqp://` interchangeable. Keep client libraries and connection variables separate per protocol.

### 14.2. App Takes One `BROKER_URL`, but Vhost Is `/`

In AMQP URIs, the `/` vhost must be encoded properly (e.g. `%2F`). Naively concatenating strings when passwords contain special characters confuses URI parsers about host vs. path. Use a standard URL builder/encoder or separate host/port/user/password/vhost fields like the lab.

### 14.3. App Runs on the Host While Cache/Broker Run in Compose

When **the app genuinely runs on the host machine**, Compose hostnames `cache` and `broker` are not resolved by host DNS. You need a different connection option: restricted port publishing, SSH tunnels, a dev proxy, or running the app inside the Compose network. If publishing:

```yaml
services:
  cache:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:16379:6379"
```

this maps **host 16379 → Redis container 6379**. It adds neither Redis authentication nor TLS and should not be copied blindly onto real data. Once the app runs back **inside** Compose, use `cache:6379`, not `localhost:16379`.

### 14.4. Config Collisions Across Multiple Compose Projects

Within one project, DNS name `cache` resolves on that project's network. With two separate projects, each may have its own Redis service named `cache`. Do not assume `cache` always points to the instance you intended when a container joins multiple networks or a shared external network. Define network aliases, project names, and ownership explicitly.

### 14.5. Turning On Infinite Retries at DB/Cache/Broker Startup

Infinite retries can hang startup or jobs indefinitely instead of surfacing permanent config errors. Use healthchecks for initial readiness, bounded timeouts and backoff in the client, and then report observable errors/unready status. Retry only **idempotent/safe** operations; never re-send messages or payments without knowing whether the previous attempt succeeded unless you have an idempotency strategy.

### 14.6. Putting Heavy Connection Checks Inside Healthchecks

Healthchecks run very frequently; creating queues/messages or writing database rows on every probe adds load and unwanted side effects. The lab assigns `/live` to the Docker healthcheck, `/ready` for on-demand connectivity checks, and `/demo` for side-effecting operations. In production, size probes to their exact purpose and real load limits.

## 15. Handover Checklist for a Multi-Tier Stack

- [ ] App, cache, and broker share an appropriately scoped **Compose network**; no reliance on hardcoded container IPs.
- [ ] Inside `app`, `localhost` is never misused to reach `cache` or `broker` in other containers.
- [ ] Internal **service ports** `6379`/`5672` are used instead of host published ports or RabbitMQ UI `15672`.
- [ ] I can distinguish service DNS hostnames, hostnames on the host machine, and daemon/container network scopes.
- [ ] Host/port/vhost/timeout/TTL variables are clearly configured and validated at startup.
- [ ] I understand `.env` handles Compose interpolation, whereas `environment`/`env_file` configure container runtime envs.
- [ ] Real passwords/tokens are never committed in Compose YAML, Dockerfiles, public `.env` files, or printed in logs.
- [ ] App and broker receive compatible least-privilege credentials/roles/vhosts/permissions with a rotation plan.
- [ ] Redis client has timeouts and handles cache misses / cache unavailability gracefully.
- [ ] RabbitMQ client has timeouts/reconnection, channel recovery, and publisher confirms/acks/idempotency matching business needs.
- [ ] Dependencies have suitable healthchecks, and `app` uses `depends_on.condition: service_healthy` where needed.
- [ ] I understand Docker health status does not verify app AMQP permissions; protocol/app readiness is tested separately.
- [ ] I distinguish `GET /live`, `GET /ready`, and functional smoke tests with side effects.
- [ ] Healthchecks never publish messages or write ongoing data.
- [ ] I know demo Redis has no persistence and RabbitMQ's volume does not make non-durable demo queues persistent.
- [ ] I never delete the broker volume to rotate passwords; I use a valid rotation process.
- [ ] Stateful services have proper backups/restores/HA; named volumes do not replace them.
- [ ] CI runs with isolated project names, secrets, and test data; logs are redacted.
- [ ] I have tested stopping/starting dependencies and observed readiness transitions without endless restarts.
- [ ] I have a runbook checking logs, DNS, TCP, authentication, vhost, permissions, and functional commands in order.

**Self-Check Questions**

1. Why is `CACHE_HOST=localhost` wrong when Redis runs in `cache` and the app runs in a separate container?
2. In Compose, what do the host port and container port mean in `ports: "127.0.0.1:18080:8080"`?
3. From the `app` container, should you connect to RabbitMQ at `broker:5672` or `broker:15672`? Why?
4. When `app` and Redis belong to the same Compose project but sit on non-overlapping networks, will `cache` resolve automatically?
5. Why does putting `BROKER_DEMO_PASSWORD` in `.env` not automatically create `BROKER_PASSWORD` inside the `app` container?
6. How does a service's `env_file` differ from the CLI's `--env-file`?
7. Does `rabbitmq-diagnostics -q ping` succeeding prove Pika can connect with the right user and vhost?
8. Why doesn't `depends_on.condition: service_healthy` replace application reconnection logic after a broker restart?
9. Why can `GET /live` return 200 while `GET /ready` returns 503?
10. Why can messages in the lab's `exclusive` queue vanish even though RabbitMQ uses a named volume?
11. If you change the password in `.env` while keeping an existing RabbitMQ volume, what extra step is needed besides `up`?
12. If the app runs directly on the host machine instead of inside a container, is `cache` still a reliable address?
13. Why do URIs with vhost `/` and special characters in passwords often break when concatenated manually?
14. Why should you avoid publishing Redis/RabbitMQ ports to the host when services only communicate internally?
15. Which layers must you inspect to separate DNS, TCP, authentication, and message permission errors?

## Official References

- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Compose Specification — Services: environment](https://docs.docker.com/reference/compose-file/services/#environment)
- [Compose Specification — Services: env_file](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Compose Specification — Services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Redis — Connect to Redis](https://redis.io/docs/latest/develop/clients/redis-py/connect/)
- [Redis — EXPIRE and key expiration](https://redis.io/docs/latest/commands/expire/)
- [RabbitMQ — Networking, listeners and ports](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — URI Specification](https://www.rabbitmq.com/docs/uri-spec)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Pika — BlockingConnection examples](https://pika.readthedocs.io/en/stable/examples.html)

**Key takeaway:** Applications in Compose should connect via **service names and internal ports**, such as `cache:6379` and `broker:5672`, never `localhost` to reach other containers. **`environment`/`env_file` inject configuration into the app**, while `.env` typically drives Compose interpolation; real credentials require a protected secret channel. **Healthchecks + `depends_on` assist startup, and never replace authentication, business checks, or runtime reconnection.** Caches, brokers, and apps have distinct data/durability semantics; verify each layer via DNS, TCP, client protocols, readiness, and controlled smoke tests.

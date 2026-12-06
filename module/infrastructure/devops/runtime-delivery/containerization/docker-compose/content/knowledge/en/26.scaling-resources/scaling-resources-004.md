# Designing a Load-Balancing Entry Point Instead of Assuming Compose Provides Every Mechanism

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Scaling and Resources  
> **Lesson:** Designing a load-balancing entry point instead of assuming Compose provides every mechanism

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **increasing replicas via `docker compose up --scale`**, **address discovery via Docker DNS**, and **true HTTP/TCP load balancing**.
2. Explain why a service `api` with three containers does not give external host clients **a stable entry point, health-aware routing, retries, failover, or autoscaling**.
3. Design a **host → Nginx reverse proxy → multiple API replicas → PostgreSQL** flow, keeping a single published port on the proxy and no fixed ports on individual API replicas.
4. Use Docker DNS to resolve service names on a shared network; understand the limits of DNS caching, TTL, IP changes on recreate, and why DNS cannot serve as an automatic health orchestrator.
5. Configure an Nginx upstream with dynamic DNS updates, passive failure handling, and bounded retries; understand the difference between Compose probes and load balancer health checks.
6. Verify that multiple API replicas actually serve requests using **instance IDs** rather than concluding from a single `curl` or `docker compose ps` alone.
7. Simulate stopping one replica, observe requests during the DNS convergence window, restore the replica count, and assess disruption risks.
8. Identify architectural limits: in-RAM sessions, non-idempotent writes, database connection pools, proxy single point of failure, graceful shutdown, and resource management needs.
9. Build a dev/test stack with networks, named volumes, secrets, healthchecks, and a profile-gated one-off smoke test; isolate CI runs and clean up resources safely.
10. Choose the right level of solution: when Compose + proxy suffices for dev/testing, and when dedicated load balancers, service discovery, and orchestrators are needed in production.

## 1. A service with multiple containers is not yet a load-balanced system

Consider the command:

~~~bash
docker compose up -d --scale api=3
~~~

This command can create **three containers of the `api` service** in a Compose project. However, it **does not automatically answer** these questions:

- Which **stable address and port** do host clients call?
- Who selects an API replica for each HTTP request?
- If one replica is running yet returning HTTP 500/503, who detects it and stops sending new requests to it?
- When a replica is recreated and changes IP, who updates the upstream list?
- If a POST request commits to the database but the response is lost, will retrying create duplicate data?
- How do you stop a replica so it finishes in-flight requests before being killed?
- If the proxy or the entire Docker host dies, who takes over traffic?
- If CPU saturates, who decides to scale replicas up/down and enforce resource limits?

`--scale` primarily addresses **the desired container count at the time the Compose command is applied**. It is not a contract for all routing, failover, and autoscaling requirements.

### 1.1. Three-tier diagram

~~~mermaid
flowchart LR
    HOST["Host / client"] -->|"127.0.0.1:8088"| LB["proxy<br/>Nginx LB"]
    LB -->|"api:8000 via app_net"| A1["api replica 1"]
    LB -->|"api:8000 via app_net"| A2["api replica 2"]
    LB -->|"api:8000 via app_net"| A3["api replica 3"]
    A1 -->|"db:5432"| DB["PostgreSQL"]
    A2 -->|"db:5432"| DB
    A3 -->|"db:5432"| DB
    V[("pg_data named volume")] --- DB
    S["db_password secret"] --> DB
~~~

In this lab:

- **Nginx proxy** is the single entry point published to the host.
- **API** is scaled; each replica runs the same image, environment, and networks, with no fixed host port.
- **PostgreSQL** is a stateful service and **must not be scaled by letting multiple PostgreSQL processes write to one data directory**.
- Docker DNS provides the `api` service name on the network, while Nginx performs request routing according to its upstream configuration.
- `app_net` and `data_net` separate gateway/API traffic from the data tier; the database uses a named volume and a secret.

**Core message:** Compose deploys containers as declared. If you want a **load-balancing entry point**, you must design and verify it rather than inferring it from multiple containers sharing a service name.

## 2. Separating four layers: replica, discovery, balancer, and orchestration

| Layer | Tool/mechanism in lab | What it provides | What it does not guarantee |
| --- | --- | --- | --- |
| **Replica count** | `docker compose up --scale api=3` | Creates/runs three containers for the service | Request distribution or automatic CPU-based scaling |
| **Service discovery** | Docker embedded DNS on a user-defined network | Resolves `api` to current endpoint addresses per Engine/network | End-to-end active health checks, retries, or proper traffic shaping |
| **Load balancing** | Nginx reverse proxy and upstream pool | One host entry point, per-request backend selection, bounded retries | High availability of the proxy itself, data consistency policies |
| **Orchestration/HA** | Outside the scope of single-host local Compose | Multi-host scheduling, desired-state reconciliation, rollouts, failure recovery depending on platform | Not automatically present just from using Compose YAML |

Some client libraries receive multiple A records from DNS and pick/rotate addresses; that is **client and DNS resolver behavior**, not a load-balancing entry point with unified policies.

### 2.1. What does Docker DNS help with?

When multiple `api` containers attach to `app_net`, Docker can return the corresponding address records when a peer queries `api`.

However:

- Clients may **cache** DNS longer than desired or hold onto old connections.
- Not all client resolvers iterate over every address in a DNS response.
- Service-name DNS does not automatically remove backends that are `unhealthy` by business readiness.
- When a container changes IP after recreate, connections and discovery must refresh.
- How resolvers handle multiple records/TTLs varies across libraries, versions, and runtimes.

Therefore, "Docker DNS returns multiple IPs" cannot be used as sufficient proof of **accurate, stable, monitored load balancing**.

### 2.2. What does a load balancer add?

A well-designed reverse proxy or load balancer can provide:

- A single endpoint for clients.
- Upstream selection strategies such as round-robin or least connections depending on product capabilities.
- Bounded retries when upstream connections fail; which conditions are safe to retry must be explicit.
- Timeouts, request/connection limits, buffering, or backpressure as needed.
- TLS termination and hostname/path routing if configured.
- Logs/metrics showing which upstream was chosen, latency, and error rates.
- Pool update mechanisms when replicas are added, removed, or change addresses.

**Not every load balancer includes all of these features out of the box.** Check configuration, edition, and software version—especially for active health checking, service discovery, and session stickiness.

## 3. What `--scale` does and which configurations block scaling

### 3.1. Scaling a declared service

Example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    networks:
      - app_net

networks:
  app_net: {}
~~~

Run:

~~~bash
docker compose up -d --scale api=3
docker compose ps -a api
docker compose ps -q api
~~~

Expect three API containers of the same service, each with its own ID and internal IP. Container names typically get a Compose-managed replica suffix; **never use dynamic container names as long-lived application hostnames**.

### 3.2. Anti-pattern: fixed `container_name`

~~~yaml
services:
  api:
    image: python:3.12-alpine
    container_name: my-api
~~~

`container_name` enforces one unique container name. It is **incompatible with scaling a service to multiple containers** under Compose rules; a single fixed name cannot apply to three replicas.

For services that need scaling, **omit `container_name`**. Use the `api` service name and labels/project namespace to locate containers.

### 3.3. Anti-pattern: fixed published host port on every API

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:8000:8000"
~~~

When scaling to three replicas on the same Docker Engine, they **cannot simultaneously bind the same host IP:port**. Depending on the operation, Compose/Engine reports a port allocation conflict.

The lab's proper approach:

~~~yaml
services:
  api:
    expose:
      - "8000"
    networks:
      - app_net
~~~

and publish only on `proxy`:

~~~yaml
services:
  proxy:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

`expose` is only metadata about the container port; **it performs no load balancing and is not a firewall**. The API can receive traffic from peers on `app_net` as long as the process listens on the right interface, even without `expose`.

### 3.4. Can dynamic host ports be used per replica?

There are ways to publish dynamic/distinct ports per container, but clients would have to discover multiple host ports or another component would have to aggregate them. That is not the stable single endpoint web applications typically expect.

Hence for API replicas on a single host, the clean pattern is **publishing ports only on the proxy**, keeping APIs on an internal network.

### 3.5. `deploy.replicas`, `scale`, and orchestrators

Compose has declarations for replica counts and deploy models, but **do not equate** `deploy.replicas` or `--scale` in local Compose with full Swarm/Kubernetes features such as routing mesh, rolling rollouts, multi-host scheduling, autoscaling, and desired-state healing.

In this lab we use **explicit `--scale api=3`** so the replica count is easy to inspect. In real environments, verify the exact resource/replica semantics supported by your tool.

## 4. HTTP distribution must consider state and request types

### 4.1. Common algorithms

| Strategy | Idea | Points to verify |
| --- | --- | --- |
| Round-robin | Cycles through eligible upstreams | Does not always mean even split when connection pooling/weights vary |
| Least connections | Prefers upstream with fewest active connections | Suitable for long-lived requests and uneven resource levels? |
| Weighted routing | Assigns ratios/priority by weight | Strong/weak backends, canary, pool changes |
| Consistent hashing/sticky | Attempts to route a key/client to the same backend | Session coupling, backend removal, uneven distribution |
| Random | Selects randomly per LB config | Needs sufficient sample size to measure distribution |

In the lab, Nginx upstream defaults to round-robin across the backends it actually knows and considers usable. Docker Compose **does not automatically assign HTTP weights** to API replicas.

### 4.2. Retries are not free

Suppose a client sends:

~~~text
POST /orders
~~~

API A already committed the order to PostgreSQL, but the response was lost due to a connection reset. If the proxy retries the POST to API B without an idempotency key, the order can be recorded **twice**.

Therefore:

- Retrying GET/HEAD or idempotent operations can make sense on transient connection failures.
- Never retry side-effecting requests by default without proper idempotency and transaction semantics.
- Nginx has specific rules regarding retrying requests already sent, non-idempotent methods, and timeouts; check them explicitly rather than assuming `proxy_next_upstream` is safe for every POST.
- Regardless of whether the proxy retries, applications must handle client retries caused by network timeouts.

### 4.3. Application healthchecks and LB healthchecks differ

Keep three signals distinct:

1. **Docker healthcheck:** runs a command inside the container; can mark it `unhealthy`.
2. **Load balancer health/failure detection:** decides whether to send requests to an upstream, using active probes or passive failures depending on the product.
3. **Business readiness:** endpoints/transactions ready for business traffic and dependencies; may go deeper than what the LB checks.

A container can be `running (unhealthy)` while still having its DNS address registered on the network. **Open-source Nginx in the lab configuration uses passive failure handling and does not read Docker Engine's `State.Health.Status`.**

Never assume that merely setting `healthcheck.retries: 3` teaches Nginx to eject an API container from its upstream pool.

## 5. Entry-point design: Nginx and DNS-based pool updates

### 5.1. An upstream must learn new addresses

An overly simplistic configuration:

~~~nginx
upstream api_pool {
    server api:8000;
}
~~~

can cause Nginx to resolve `api` only at startup/reload depending on configuration and version. If only one IP existed then, or an API container is recreated with a new IP, the proxy may keep sending traffic to a dead address.

### 5.2. Configuring an upstream with dynamic resolution

The lab uses `nginx:1.28-alpine` and an upstream with these directives:

~~~nginx
upstream api_pool {
    zone api_pool 64k;
    resolver 127.0.0.11 valid=5s ipv6=off;
    server api:8000 resolve max_fails=2 fail_timeout=5s;
}
~~~

Meaning:

- `127.0.0.11` is the embedded DNS resolver that Docker Engine normally provides to containers on user-defined networks.
- `server api:8000 resolve` instructs Nginx to update backend addresses via DNS as needed using Nginx's upstream DNS resolution feature.
- `zone` creates the shared-memory zone required for dynamically changing upstream lists.
- `valid=5s` in the lab requests a short DNS cache lifetime; **it does not guarantee every request immediately notices a vanished replica**.
- `max_fails`/`fail_timeout` implement **passive** backend failure tracking; this is not active health probing in every Nginx edition.
- Upstream `resolve` in Nginx OSS requires a **sufficiently recent version** (1.27.3+). On older images/editions, `nginx -t` may report it unsupported; do not copy this config to an old Nginx build expecting it to run.

Nginx can receive multiple A records for `api` and use the pool accordingly. **Verify results at runtime:** Docker DNS, Nginx config, logs, and instance IDs; do not treat one sample of responses as proof of perfectly uniform distribution.

### 5.3. What if DNS/proxy lacks what you need?

You can choose a reverse proxy or service discovery mechanism better suited to your requirements (properly configured Nginx, HAProxy, Traefik, or an external ingress/LB platform). Each option has different discovery, health, retry, and TLS mechanics.

Do not drop in an image labeled "proxy" assuming it automatically knows which services to balance. **You need an explicit configuration and failover tests.**

## 6. Networks and data in a multi-replica architecture

We select three networks:

~~~yaml
networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true
~~~

Membership:

| Service | `edge` | `app_net` | `data_net` | Published port |
| --- | :---: | :---: | :---: | --- |
| `proxy` | ✓ | ✓ | — | Only `127.0.0.1:8088:80` |
| `api` (each replica) | — | ✓ | ✓ | None |
| `db` | — | — | ✓ | None |
| `smoke` (test profile) | ✓ | — | — | None |

The proxy receives HTTP over the host port and forwards requests to `api:8000` on `app_net`. Each API replica reaches `db:5432` on `data_net`.

### 6.1. Why is the proxy not on the data network?

The gateway only needs the API, not direct PostgreSQL access. If the proxy is compromised, keeping it off `data_net` removes a direct path to the DB.

This is **topology segmentation**, not a replacement for authentication, firewalls, or DB permissions. Any container attached to `data_net` can still attempt to connect to PostgreSQL if the listener/auth permits it.

### 6.2. Connecting the API to two networks does not turn it into an automatic IP router

The API intentionally acts as an **application-layer** bridge: receiving HTTP on the app side and issuing TCP requests to the DB on the data side. Attaching a container to two Docker networks does not mean it forwards arbitrary IP packets between them by default.

However, a compromised API can abuse its legitimate DB connectivity. You still need least-privilege DB roles, input validation, parameterized SQL, secrets, and monitoring.

### 6.3. The DB named volume is not replicated by scaling

~~~yaml
volumes:
  pg_data: {}
~~~

With PostgreSQL 17, for example:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

keeps the cluster across recreates when the same volume is reattached. **Do not run `--scale db=3` to create three PostgreSQL writers sharing that volume**: this is neither replication nor HA, and multiple server processes writing to the same data directory can corrupt data or be rejected by lock checks.

For PostgreSQL HA/replication, use database-specific mechanisms, backup/restore, failover, consistency controls, and appropriate operators/tools; do not extrapolate from API replica configuration.

## 7. Lab: three API replicas behind one Nginx gateway

The lab uses:

- `db`: PostgreSQL 17, secret file, named volume, healthcheck.
- `api`: Python HTTP server returning an **instance ID** (container hostname), with `/live` and `/ready`, no published host port.
- `proxy`: Nginx 1.28 Alpine, one loopback host port, dynamic DNS upstream to `api:8000`.
- `smoke`: one-off test client under the `test` profile, recording response counts per instance and returning an exit code for CI.

This lab targets **Docker Engine Linux containers** or Docker Desktop using Linux containers with the Docker Compose plugin. Do not copy signal/network syntax directly to Windows containers without checking support.

### 7.1. Directory layout

~~~text
compose-load-balance-lab/
├── compose.yaml
├── .gitignore
├── proxy/
│   └── nginx.conf
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Bash/Zsh:

~~~bash
mkdir -p compose-load-balance-lab/proxy compose-load-balance-lab/api
mkdir -p compose-load-balance-lab/tests compose-load-balance-lab/secrets
cd compose-load-balance-lab
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-load-balance-lab\proxy | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\tests | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\secrets | Out-Null
Set-Location compose-load-balance-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-demo-password-change-me",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore` file:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

The password file is for local practice only. Never commit real credentials, never print secrets to logs/Compose config, and never mount the Docker socket into debug tools.

### 7.2. API Dockerfile

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

All three API replicas use the same image. Docker assigns each container a distinct hostname, sufficient to demonstrate **which request reached which container**. Real systems may use a more stable instance ID/trace ID for telemetry, though container hostnames should never be treated as business identities.

### 7.3. Python API returning instance ID

`api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INSTANCE = os.getenv("INSTANCE_ID") or socket.gethostname()
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            status = 200
            payload = {"service": "api", "live": True, "instance": INSTANCE}
        elif path == "/ready":
            ready = db_tcp_reachable()
            status = 200 if ready else 503
            payload = {
                "service": "api",
                "ready": ready,
                "instance": INSTANCE,
                "dbTcpReachable": ready,
            }
        elif path == "/":
            status = 200
            payload = {"service": "api", "instance": INSTANCE}
        else:
            status = 404
            payload = {"error": "not found", "instance": INSTANCE}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API instance={INSTANCE} listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Key points:

- Each replica returns its own `instance` based on the container hostname.
- `/ready` tests TCP connectivity to `db:5432`. This is a **basic lab readiness check**, not PostgreSQL authentication or an SQL transaction test.
- The API binds `0.0.0.0:8000` **inside the container** so the proxy on the same network can connect; binding only `127.0.0.1` would cause proxy failures.
- The API holds no user sessions or caches in RAM, fitting stateless scaling.
- The API does not need the DB secret in this lab because it only checks TCP; real SQL apps must provision credentials to each replica with least privilege.

### 7.4. Nginx load balancer configuration

`proxy/nginx.conf`:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    log_format upstream_log
        '$remote_addr "$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time';

    access_log /var/log/nginx/access.log upstream_log;

    upstream api_pool {
        zone api_pool 64k;
        resolver 127.0.0.11 valid=5s ipv6=off;
        server api:8000 resolve max_fails=2 fail_timeout=5s;
    }

    server {
        listen 80;
        server_name _;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "proxy-ok\n";
        }

        location / {
            proxy_pass http://api_pool;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 2s;
            proxy_send_timeout 8s;
            proxy_read_timeout 8s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            # Lab-only header to observe the chosen upstream address.
            add_header X-Upstream-Addr $upstream_addr always;
        }
    }
}
~~~

**Design rationale:**

- `upstream api_pool` defines **the actual backend selection point**.
- `resolver ...` and `resolve` let the proxy update addresses via Docker DNS instead of pinning a single initially resolved IP forever.
- `zone` supports sharing pool updates across Nginx worker processes.
- `max_fails`/`fail_timeout` perform passive failure handling; this is **not** active application-level probing of every replica.
- `proxy_next_upstream_tries 2` and bounded timeouts prevent endless retry loops on configured errors/responses.
- `/healthz` only confirms **the proxy itself is running**, not that upstream APIs are ready. That is why the smoke test also calls `/ready` through the proxy.
- `X-Upstream-Addr` is helpful in the lab but can leak internal IP topology; **remove this header in production** unless explicitly needed.

**Nginx requirement:** version 1.28 supports upstream `server ... resolve` in Nginx OSS. When switching images, always run `nginx -t` and verify the release/version. Do not confuse this syntax with older Nginx configurations that resolve upstream hostnames only once.

### 7.5. Smoke test from a container on the edge network only

`tests/smoke.py`:

~~~python
import collections
import json
import sys
import urllib.request

BASE = "http://proxy"
seen = collections.Counter()

try:
    with urllib.request.urlopen(BASE + "/healthz", timeout=5) as response:
        if response.status != 200:
            raise AssertionError("proxy is not healthy")

    with urllib.request.urlopen(BASE + "/ready", timeout=5) as response:
        document = json.loads(response.read().decode("utf-8"))
        if response.status != 200 or document.get("ready") is not True:
            raise AssertionError("upstream API is not ready")

    for _ in range(30):
        with urllib.request.urlopen(BASE + "/", timeout=5) as response:
            document = json.loads(response.read().decode("utf-8"))
            if response.status != 200 or document.get("service") != "api":
                raise AssertionError("unexpected HTTP response")
            instance = document.get("instance")
            if not instance:
                raise AssertionError("missing instance identity")
            seen[instance] += 1

except Exception as exc:
    print(f"FAIL smoke: {type(exc).__name__}: {exc}", file=sys.stderr)
    sys.exit(1)

print(f"PASS 30 HTTP requests, observed {len(seen)} instance(s)")
for instance, count in sorted(seen.items()):
    print(f"  {instance}: {count}")

if len(seen) < 2:
    print(
        "WARN: one instance seen; inspect DNS/upstream and retry the observation",
        file=sys.stderr,
    )
~~~

A smoke test should **fail** when endpoints do not respond, statuses are wrong, or payloads are invalid. However, sampling just 30 requests **is not a statistically rigorous fairness proof**, so seeing only one instance logs a `WARN` for investigation rather than automatically concluding the upstream mechanism is broken.

If you want CI to assert load balancing more thoroughly, use controlled tests checking actual replica counts, proxy instrumentation, and appropriate criteria/timeouts rather than relying on small-sample luck.

### 7.6. Complete Compose file

`compose.yaml`:

~~~yaml
name: compose_lb_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-lb-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    expose:
      - "8000"
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  proxy:
    image: nginx:1.28-alpine
    restart: unless-stopped
    ports:
      - "127.0.0.1:${LB_PORT:-8088}:80"
    volumes:
      - type: bind
        source: ./proxy/nginx.conf
        target: /etc/nginx/nginx.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/healthz"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    command: ["python", "/tests/smoke.py"]
    volumes:
      - type: bind
        source: ./tests/smoke.py
        target: /tests/smoke.py
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
    depends_on:
      proxy:
        condition: service_healthy

networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.7. Why can the `api` service scale in this file?

- **No `container_name`.** Compose is allowed to create multiple containers for the service.
- **No `ports` on `api`.** Replicas do not compete for the same host port.
- **`expose: ["8000"]`** documents the container port, though actual connectivity is governed by the listener and network.
- **Shared `app_net`** for the proxy and all API replicas. Nginx uses `api:8000` without hard-coding IPs.
- **Shared `data_net`** for all API replicas and PostgreSQL. Each replica opens DB connections independently as needed.
- **No critical per-replica writable state** in the API image. The code answers HTTP requests without storing sessions.
- **DB stays one replica** with its own named volume/secret; the database is not "scaled alongside the API" by sharing a volume.
- **The `test` profile** is not launched by default `up -d`. The smoke job returns an exit code for pipelines when invoked with `run --rm`.

### 7.8. How far do healthcheck and recovery go?

- `db.healthcheck` reflects the PostgreSQL listener, not full SQL auth/schema verification.
- `api.healthcheck` uses `/ready` and DB TCP reachability, not Nginx status.
- `proxy.healthcheck` only verifies Nginx answers `/healthz` itself.
- `depends_on` enforces startup order/conditions; **it does not provide a global reconciliation loop** for the system if the DB, proxy, or API fails later.
- `restart: unless-stopped` can restart **the same container** when its process exits under Engine rules; it does not create replacement replicas to restore a missing count after arbitrary stops/removals.
- Nginx passive failure detection differs from Docker health state; end-to-end HTTP testing remains necessary.

## 8. Running the lab: create three API replicas with only one host port

### 8.1. Validate configuration and Nginx

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

`docker compose config` shows the resolved model, `LB_PORT` interpolation, and network/volume/healthcheck fields; it **does not run containers** and does not verify that the mounted Nginx config is valid.

Build the API:

~~~bash
docker compose build api
~~~

### 8.2. Scale and wait for readiness

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose ps -a
docker compose ps -q api
~~~

`--wait`/`--wait-timeout` require a supporting Compose plugin. With an older plugin, run:

~~~bash
docker compose up -d --scale api=3
docker compose ps -a
docker compose logs --timestamps --tail=100 db api proxy
~~~

and poll `/ready` with a deadline and inspect health state rather than guessing with a blind `sleep`.

**What to verify:**

- Three API containers are created.
- Only the proxy has a published host port, 8088 by default.
- PostgreSQL is healthy; API replicas pass healthchecks; Nginx is running.
- No `smoke` container exists when the `test` profile is not enabled.

### 8.3. Verify Nginx actually loaded the configuration

~~~bash
docker compose exec proxy nginx -t
docker compose logs --timestamps --tail=80 proxy
~~~

If Nginx reports that the `resolve` directive is invalid, check the image/Nginx version and syntax; do not blame Docker Compose scaling.

Inspect DNS from inside the proxy if the image has suitable tools:

~~~bash
docker compose exec proxy sh -c 'nslookup api'
~~~

Depending on the Docker Engine resolver and timing, DNS may return multiple IP addresses. Note the output and cross-check IPs against the API containers; **never put these dynamic IPs into static upstream configs**.

### 8.4. Access through the stable entry point

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Sample output:

~~~json
{"service": "api", "instance": "a13e4f4d2c8b"}
~~~

Subsequent calls may return different `instance` values. If `LB_PORT` is not 8088, substitute the actual host port. Do not call `127.0.0.1:8000` from the host because the API has no published port.

### 8.5. Run a smoke job on the network

~~~bash
docker compose --profile test run --rm --no-deps smoke
~~~

`--no-deps` is used here only because the core stack was already started and awaited; if proxy/API/DB are not running, it will not start dependencies automatically to make the test pass.

Example output:

~~~text
PASS 30 HTTP requests, observed 3 instance(s)
  0da67b14429a: 9
  5b78ca88c361: 11
  e3c921bc749f: 10
~~~

**This is only an illustration of distribution**, not an executed output. Per-instance request counts can vary with DNS/caching/routing and real load. The main goal is confirming **which backends answered** and proving the test received valid responses.

### 8.6. Measure distribution from the host (without jq)

Bash/Zsh:

~~~bash
for i in $(seq 1 24); do
  curl -fsS http://127.0.0.1:8088/
  printf '\n'
done
~~~

PowerShell:

~~~powershell
1..24 | ForEach-Object {
    (Invoke-RestMethod http://127.0.0.1:8088/).instance
} | Group-Object | Sort-Object Name | Format-Table Count, Name
~~~

In Bash, each JSON response contains `instance`, which you can inspect visually or parse with a JSON tool depending on your environment. Do not require every replica to receive **exactly 8/24** requests.

### 8.7. Inspect logs and metrics

~~~bash
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 proxy
docker stats --no-stream
~~~

Nginx `access_log` in the lab prints `upstream=IP:port` and `status`. For requests that fail and get retried, `$upstream_addr`/`$upstream_status` can list multiple upstream entries; that is valuable evidence to inspect rather than looking only at the final HTTP status.

`docker stats --no-stream` is a resource snapshot, not a full throughput/p95/p99 measurement. To benchmark whether scaling helps, use controlled load tools, adequate warm-up, system metrics, and equivalent conditions.

## 9. Testing changes in replica count

### 9.1. Scale up from three to four

~~~bash
docker compose up -d --scale api=4
docker compose ps -a api
docker compose logs --timestamps --tail=50 proxy
~~~

Use the smoke test or multiple HTTP requests to observe the new instance. Nginx needs time to refresh DNS per configuration; there is no guarantee that **requests immediately after `up`** will hit the new replica.

### 9.2. Scale down to two

~~~bash
docker compose up -d --scale api=2
docker compose ps -a api
~~~

Compose stops/removes containers exceeding the desired count; during this transition, the application and load balancer must **tolerate active connections being removed from the pool**.

A production HTTP service should implement graceful shutdown: stop accepting new work, drain in-flight requests, and exit within an appropriate `stop_grace_period`. The minimal Python lab **does not implement full signal handling/draining**, so do not use it as proof of zero-downtime rollouts.

### 9.3. Restore three replicas

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose --profile test run --rm --no-deps smoke
~~~

Always record both the requested replica count and the actual count, since `docker compose ps -a` can include stopped containers.

### 9.4. Do not scale PostgreSQL like a stateless API

~~~bash
# DO NOT run on the lab's shared PostgreSQL named volume:
docker compose up -d --scale db=3
~~~

Three PostgreSQL processes sharing one `pg_data` do not form a replicated database cluster. That is an anti-pattern risking data corruption.

To increase database capacity, consider query/index tuning, connection pooling, read replicas, partitioning, vertical resources, or dedicated database HA architectures depending on the workload.

## 10. Simulating loss of one API replica and observing failover

Test this only on a dedicated lab project, never on an application serving real traffic.

### 10.1. Identify the container to stop

~~~bash
docker compose ps -q api
~~~

In Bash:

~~~bash
CID="$(docker compose ps -q api | head -n 1)"
printf "chosen=%s\n" "$CID"
~~~

PowerShell:

~~~powershell
$cid = @(docker compose ps -q api)[0]
Write-Output "chosen=$cid"
~~~

**Make sure the ID is non-empty and belongs to an API container of the right project/Engine.** Never use a container ID from another project.

### 10.2. Stop exactly one container, not the whole service

Bash:

~~~bash
docker stop -t 10 "$CID"
~~~

PowerShell:

~~~powershell
docker stop -t 10 $cid
~~~

We use `docker stop <container-id>` to stop **one specific replica**. The command:

~~~bash
docker compose stop api
~~~

would stop **all replicas of the `api` service**, which does not test "losing a single replica."

### 10.3. Observe during the convergence window

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=80 proxy
~~~

Send multiple requests through Nginx again:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/
done
~~~

Expect traffic to continue being served by the remaining running API replicas once DNS/proxy converges.

**It is not guaranteed that every request returns 200 throughout the moment the replica goes down.** Connections may reset, 502/504 errors may appear, or in-flight requests may break before Nginx detects the upstream is gone. Disruption depends on timeouts, DNS, retry policy, load, and how the application shuts down.

### 10.4. Verify Docker health and Nginx failure detection are two separate layers

If one API container is marked `unhealthy` while still **running**, Docker DNS does not necessarily remove that endpoint immediately based on health status. Nginx passive failure handling relies only on upstream errors it observes; **it does not read Docker health logs**.

For true active health-aware routing, integrate health mechanisms from a load balancer, service registry, or orchestration platform and test specific failure modes.

### 10.5. Restore the replica count

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose ps -a api
docker compose --profile test run --rm --no-deps smoke
~~~

This command explicitly brings the stack back to **three API replicas**. Do not assume local Compose continuously spawns a replacement container the moment a replica stops, the way a full desired-state controller with a scheduler would.

## 11. A single proxy can also be a single point of failure

In the lab there is only **one Nginx proxy**:

~~~text
Client → proxy → 3 API replicas
~~~

If the proxy container, Docker host, network ingress, or host port binding fails, **all three API replicas may still be healthy while external host clients cannot reach the service**.

### 11.1. Three API replicas alone do not give you HA

An HA architecture must consider at minimum:

- Multiple ingress/load-balancer points or a provider-managed HA LB service.
- Health/failure detection and traffic shifting when an ingress node is lost.
- Host/availability-zone failure domains, not just container process failures.
- Environment-appropriate DNS/VIP/anycast/service routing.
- Deployments, rollbacks, restarts/draining, and observability.
- Separate database availability, durability, backups, and failover.

Local Compose on a single Docker Engine works well for dev/test labs and small services, but **it does not turn a single host into a multi-host HA platform**.

### 11.2. A stable entry point does not mean Internet-ready

The lab uses:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

This publishes only on host loopback for local development. For public traffic, you must separately design DNS, TLS certificates, firewalls, trusted reverse proxy headers, authentication/rate limiting, and access controls.

Do not change it to `0.0.0.0:80:80` and treat that as a complete production checklist.

## 12. Stateless APIs and shared data: prerequisites before scaling

### 12.1. Why does statelessness matter?

If API A stores a user's shopping cart/session only in container A's RAM, the next request routed by Nginx to API B may **not see that state**.

How to handle it:

- Store sessions/state in a database or appropriate shared state store.
- Use properly signed stateless tokens/sessions if compatible with your security model.
- Use idempotency keys and transactions for critical writes.
- Do not store important uploads in the container's writable layer; use object storage/volumes designed safely.
- If sticky sessions are required, treat them as a **limited option**, not a substitute for durable state design.

### 12.2. Sticky sessions have limits

LBs may support cookie/client-key stickiness depending on the tool. However:

- If a backend dies, sessions pinned to it lose continuity.
- Recreating replicas or scaling down can force clients onto different backends.
- Uneven load distribution can occur if a few users consume heavy resources.
- They do not solve data consistency or cache invalidation requirements.

In the lab, for simplicity, the API returns an ID and holds no sessions. Do not add stickiness when your goal is to **observe request distribution**.

### 12.3. Every API replica can open DB connections

If each API instance has a max pool of 15 connections, scaling from two to four can raise the connection budget from ~30 to ~60, excluding workers and maintenance tools. PostgreSQL has connection limits and per-connection memory/resource overhead.

When sizing scale:

- Set total connection budgets consistent with `max_connections` and DB capacity.
- Consider dedicated connection pooling such as PgBouncer with proper architecture.
- Measure CPU, disk IOPS, network, locks, and slow queries.
- Avoid adding API replicas when the real bottleneck is a slow query or database lock.
- Measure and bound upstream concurrency.

**Horizontal scaling can increase load on dependencies**, so measure the entire request path, not just API CPU.

## 13. Resources: scaling does not make CPU and RAM infinite

### 13.1. Replica count multiplies cost

If one API replica uses around 120 MiB RAM in a particular workload, four replicas may require roughly 480 MiB for those processes alone—excluding the proxy, DB, cache, page cache, and Engine overhead. This is an **arithmetic example**, not a benchmark of the lab's Python image.

Measure before and after:

~~~bash
docker stats --no-stream
docker compose ps -a
~~~

`docker stats --no-stream` is a brief snapshot; it is insufficient to conclude p95/p99 latency, throughput, or memory leaks. You need time-series metrics under comparable load.

### 13.2. Service-level resource limits

An illustrative configuration might use:

~~~yaml
services:
  api:
    cpus: 0.50
    mem_limit: 256m
~~~

Depending on Docker Engine/Compose versions, `cpus` and `mem_limit` apply the corresponding resource constraints in supported environments. **Do not add these numbers blindly**: if set too low, the app may be throttled or OOM-killed, making the system slower even with more replicas.

For `deploy.resources`, verify the semantics enforced in local Compose versus your actual orchestrator. Having YAML fields present does not guarantee every runtime enforces them identically.

### 13.3. Scale the right bottleneck

| Signal | How to analyze | Can scaling the API help? |
| --- | --- | --- |
| API CPU saturated, independent requests | Measure CPU/throughput before and after | Potentially, if the host has spare CPU |
| API RAM grows per session, OOM | Memory profiling, limits, session handling | Can spread OOM across replicas if root cause is unfixed |
| Slow DB queries | Slow queries, locks, indexes, I/O | Usually **cannot** be fixed by scaling the API |
| Upstream SaaS rate-limited | 429 responses, retry budgets, quotas | Often worsens if concurrency increases |
| Nginx proxy saturated | LB metrics, `worker_connections`, CPU | Need to design/scale ingress, not just API |
| Host NIC/disk/CPU exhausted | Host metrics and container stats | Adding replicas on the same host creates no new hardware |
| One replica dies | Check logs, health, signals, and routing | Other replicas can continue if LB handles it properly |

### 13.4. Backpressure and concurrency

Even with three replicas, you may need rate limits, queue depth caps, timeouts, and circuit breakers to prevent upstream request pileups. A system "with a load balancer" but no **load shedding/limits** can still collapse from an overloaded database or external service.

Never configure unbounded retries across client, proxy, and application simultaneously: stacked retry layers can amplify downstream call volume dramatically during an outage.

## 14. Graceful shutdown, draining, and replacing replicas

### 14.1. When scaling down or deploying a new image

An API container may be processing a long request. Compose sends a stop signal, usually `SIGTERM` by default/config, then waits up to `stop_grace_period` before forcing termination.

Example:

~~~yaml
services:
  api:
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

This configuration **does not write a shutdown handler for you**. The application must catch the signal, stop accepting new requests, wait for in-flight requests, and close connections before the deadline.

### 14.2. The load balancer must stop picking the old backend

A low-disruption deployment plan typically includes:

1. Register/start the new replica.
2. Wait until startup/readiness is genuinely achieved.
3. Add the new replica to the upstream pool.
4. Mark the old replica as no longer receiving new traffic.
5. Drain in-flight requests/connections on the old replica.
6. Stop/recreate the old replica with a deadline.
7. Monitor errors and latency, and roll back if needed.

Local Compose can create/recreate containers on command, but **it does not provide a full rolling-update controller with traffic draining across all these steps**. Nginx and deployment steps must be coordinated explicitly.

### 14.3. WebSockets, streaming, and long polling

A short HTTP request differs from a WebSocket/stream connection lasting minutes. When removing a replica:

- Open connections may break and clients must reconnect.
- Proxies may need protocol-specific headers/timeouts.
- Session routing and auth must remain valid after reconnect.
- Data must not live solely in one container's memory.

The short JSON/HTTP lab does not validate these requirements; do not treat smoke test passes as a zero-downtime WebSocket guarantee.

## 15. CI and testing: verifying an LB takes more than one request

### 15.1. What should be checked automatically

1. `docker compose config --quiet` succeeds and the image builds.
2. `docker compose ps -q api` shows **the exact desired container count** during the test.
3. Each replica has a working healthcheck with no restart loop.
4. Proxy starts and `nginx -t` passes.
5. HTTP through **the proxy entry point** returns the expected status/payload.
6. Repeated requests observe serving backend identities; proxy logs record upstreams.
7. After losing one replica, the system keeps serving within expectations per failure/timeout policies.
8. No fixed host ports on API replicas; DB is not published.
9. Network memberships and secret mounts are accurate.
10. Cleanup removes only the owned project/test resources.

### 15.2. Running in an isolated CI project

Assuming the runner provides a lab secret file/equivalent and a unique job name:

~~~bash
docker compose -p lb_ci_42 config --quiet
docker compose -p lb_ci_42 build api
docker compose -p lb_ci_42 up -d --scale api=3 --wait --wait-timeout 120
docker compose -p lb_ci_42 exec proxy nginx -t
docker compose -p lb_ci_42 --profile test run --rm --no-deps smoke
docker compose -p lb_ci_42 down
~~~

These commands are **illustrative in order**. A real pipeline must fail fast on non-zero exits, collect `ps/logs/inspect` on failure, and run cleanup in a `finally`/`always` block.

If multiple jobs share a Docker Engine, changing `-p` alone does not isolate host ports. The lab file publishes fixed port 8088, so parallel CI jobs may need to:

- Assign a distinct `LB_PORT` per job.
- Use a CI override file **without publishing host ports**, running `smoke` internally on the Docker network.
- Use dedicated runners/Engines per job.

A CI test service does not need a host port because it calls `http://proxy` on `edge`.

### 15.3. CI should not judge fairness solely on 30 requests

DNS/caching, request concurrency, keepalive, backend state, and LB algorithms all influence distribution patterns. A test asserting "30 requests must split 10/10/10" is prone to being **flaky** even when the LB works properly.

More reliable checks are:

- Verify three actual replicas exist.
- Verify DNS/resolver/proxy config supports address updates.
- Verify a request flow through the proxy returns valid status/payloads.
- Observe instance IDs/upstream logs under controlled load.
- Test failure handling against defined deadlines and allowed errors.
- Run separate load tests of sufficient duration and sample size to assess fairness/latency.

### 15.4. Measuring the right operational metrics

| Metric | Why it matters |
| --- | --- |
| Throughput (requests/s) | Measures useful processing capacity, not just replica count |
| Latency p50/p95/p99 | Captures tail latency; avoids judging by averages alone |
| 5xx and upstream retries | Detects failing backends or excessive proxy retries |
| Active connections and queue depth | Pinpoints saturation at proxy, API, or DB |
| Container CPU/RAM/OOM | Separates resource bottlenecks from logic bugs |
| DB connections/locks/query duration | Identifies shared bottlenecks when scaling the API |
| Service replica count over time | Detects lost replicas, recreates, and unintended scaling |
| Readiness/health transitions | Flags unready backends |
| Deployment/recreate timeline | Correlates errors with image, config, and stop events |

Do not run heavy load benchmarks on shared infrastructure or DBs containing real data without safe load limits and authorization.

## 16. Troubleshooting: why does it still fail after scaling?

| Symptom | Possible cause | Evidence/remediation |
| --- | --- | --- |
| `--scale api=3` errors | `container_name` present or replica config conflict | Remove `container_name`; inspect `docker compose config` |
| Only one API replica running | Scale command targeted wrong project, image crashes, or resource shortage | `ps -a api`, logs, `ExitCode`/health |
| Port already allocated | API replicas publish the same fixed host port | Publish host port only on the proxy |
| Host cannot reach API directly on `:8000` | API only has a container port, no `ports` | Call through proxy `:8088` or an in-network client |
| Proxy returns 502 after scaling | Nginx upstream hasn't seen new IPs, backend unready, stale DNS | `nginx -t`, logs, DNS/resolver, readiness |
| Proxy always returns the same instance | Nginx resolved only one IP or pool/requests aren't spreading | `nslookup api`, Nginx config/logs, inspect samples |
| API `unhealthy` yet still receives traffic | LB doesn't read Docker health state; passive failure detection differs | Health logs, upstream status, add active checks if needed |
| Stopping one replica causes occasional 502s | DNS convergence, connection resets, missing retries/timeouts/draining | Timeline of Nginx logs and container states |
| Nginx `nginx -t` reports unknown parameter `resolve` | Nginx version/edition does not support dynamic upstream `resolve` | Use a sufficiently recent image or change discovery mechanism |
| Nginx is healthy while all APIs are down | `/healthz` only checks the proxy process | Check `/ready` through the proxy and upstream logs |
| API returns 503 when DB stops | API readiness depends on DB TCP | DB logs, `pg_isready`, connection handling |
| Scaling API does not increase throughput | DB, proxy, host CPU/network, or upstream is the bottleneck | End-to-end metrics, controlled load test |
| PostgreSQL reports too many connections | Each replica opens additional connection pools | Limit pool/concurrency, check DB capacity |
| User sessions "disappear" between requests | Sessions stored in per-replica RAM | Shared session store or suitable tokens |
| POST processed twice after retry | Non-idempotent side effects | Idempotency keys/transactions/retry conditions |
| Image change makes some replicas return different payloads | Out-of-sync rolling/recreate or mutable image tags | Image digests, deployment version headers |
| API replica CPU high while DB is idle | App logic or uneven load/sticky routing | Per-replica metrics, queues, algorithm |
| Stopping one replica drops all traffic | Stopped the entire service or proxy knew only one backend | Check `stop` command and upstream membership |
| DB looks "empty" after changing project name | Named volume renamed per project | `docker volume ls/inspect`, `.Mounts` |
| CI jobs collide on port 8088 | `-p` does not isolate host ports | Dynamic `LB_PORT`, no-publish CI override |
| Risk of exposing upstream IPs to clients | `X-Upstream-Addr` enabled on public ingress | Lab use only; remove in production |

### 16.1. Evidence-based investigation path

~~~text
1. docker context show / docker compose config
                         │
                         ▼
2. docker compose ps -a api proxy db
                         │
                         ▼
3. Verify replica count, ExitCode, health state
                         │
                         ▼
4. docker network inspect / Docker DNS "api"
                         │
                         ▼
5. nginx -t, upstream logs, and requests via proxy
                         │
                         ▼
6. Distinguish connection errors, timeouts, HTTP statuses, auth
                         │
                         ▼
7. Measure CPU/RAM, DB pools, and request latency
                         │
                         ▼
8. Fix root cause; verify scale/failure/recovery
~~~

Do not blindly increase `proxy_next_upstream_tries`, `healthcheck.retries`, or API replica counts before knowing which layer failed. Overlapping retries can add even more load to an already overloaded system.

### 16.2. Inspect commands when needed

~~~bash
docker compose ps -q api
docker compose logs --timestamps --tail=150 api proxy db
docker network ls --filter "label=com.docker.compose.project=compose_lb_lab"
docker volume ls --filter "label=com.docker.compose.project=compose_lb_lab"
~~~

After obtaining a container ID from the output:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect API_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker container inspect API_CONTAINER_ID --format '{{json .NetworkSettings.Networks}}'
~~~

With multiple API replicas, inspect **each ID individually**. One healthy instance does not prove all three are ready. When a container is recreated, the new ID may show `RestartCount=0`; that is not the full deployment history.

## 17. When is Compose + Nginx enough, and when do you need another platform?

| Scenario | Suitable solution | Reason |
| --- | --- | --- |
| Dev/test on a single machine | Compose + one proxy and `--scale` | Simple, request routing is observable |
| Demo of basic HTTP distribution and failover | Compose + Nginx DNS upstream | Teaches discovery, health limits, retries |
| Small service on a single managed host | Compose + LB/proxy and monitoring | Viable if single-host/HA limits are accepted and runbooks exist |
| Multi-host, rolling updates, self-healing | Orchestrator with scheduling/health/reconciliation | Local Compose alone does not cover all of these |
| Need ingress HA, TLS/edge WAF/traffic policy | Managed or HA-deployed load balancer/ingress | Avoids a single proxy becoming a single point of failure |
| Need metric-driven autoscaling | Controller/platform with autoscaling policies | Manual `--scale` does not measure CPU/latency to decide automatically |
| Database HA/replication | Dedicated PostgreSQL/DB tooling | API scaling does not create DB replication |
| Long-running stateful jobs, message processing | Worker/queue architecture, idempotency, draining | Cannot rely on an HTTP LB to guarantee job semantics |

### 17.1. Choose based on requirements, not tool popularity

A team only running integration tests in CI may not need Kubernetes. Conversely, a service requiring continuous multi-zone/multi-host availability is hard to satisfy with one `compose.yaml` and one proxy on the same machine.

Decide based on SLOs, recovery time, operational budget, traffic, security requirements, and team capability.

### 17.2. Do not confuse configuration syntax with runtime capability

A YAML file with `services`, `deploy`, `healthcheck`, `scale`, or `networks` is a **desired-state description**; it does not confirm the platform enforces active health routing, autoscaling, rollout orchestration, or HA. Always test on the exact Engine/orchestrator/Compose version in use.

## 18. Checklist before calling a stack "load-balanced"

| Question | Required evidence |
| --- | --- |
| Which service is scaled? | Stateless `api`, exact replica count |
| Was fixed `container_name` removed? | Yes |
| Does `api` have any fixed host port? | No, container port only |
| Where is the stable HTTP entry point? | `proxy` publishes the appropriate host port |
| Does the proxy use a real upstream pool? | `nginx -t`, `upstream api_pool` |
| Is DNS updated when IPs change? | `resolve`/resolver and recreate tests |
| Do replicas share a network with the proxy? | `app_net` membership |
| How does the API reach the data tier? | `data_net`, `db:5432` |
| Was the DB scaled by mistake? | Only one PostgreSQL writer on the volume |
| Are Docker health and LB health separated? | Distinction between readiness and passive LB failures |
| Is the Nginx health endpoint too shallow? | Includes end-to-end `/ready` tests |
| Are retries bounded in time/attempts? | Timeouts and idempotency policies |
| Are sessions kept in per-replica RAM? | No, or explicit shared state/stickiness design |
| Is there graceful draining on scale-down? | Signal handler, stop grace, traffic draining plan |
| Does losing one replica keep serving? | Fault-injection test with logs/metrics |
| What if the proxy/host fails? | Corresponding SLO/HA plan |
| Were end-to-end bottlenecks measured? | p95/p99, 5xx, DB connections, CPU/RAM |
| Are resource limits sensible? | Measured, no unexpected OOM/throttling |
| Are secrets scoped to least privilege? | DB password not leaked to proxy/tests |
| Is PostgreSQL data persistent? | Volume at correct path, separate backup/restore |
| Is CI isolated by project with no port clashes? | `-p` + dynamic/unpublished ports |
| Are diagnostic artifacts collected on failure? | `ps`, logs, health, upstream metrics |
| Are local Compose boundaries understood? | No promises of autoscaling or multi-host HA unless implemented |

## 19. Self-check questions and hands-on exercises

**Exercise 1 — Distinguish three mechanisms.** Explain the difference between `--scale api=3`, Docker DNS service name `api`, and Nginx upstream. Which mechanism decides the backend for each HTTP request in the lab?

**Exercise 2 — Host port collision.** Why does declaring `ports: ["127.0.0.1:8000:8000"]` directly on the API fail when scaling to three replicas on one host? Propose a stable entry point.

**Exercise 3 — `container_name`.** A service has `container_name: api-prod` and `--scale api=4`. What is the problem? How should Compose manage container names instead?

**Exercise 4 — DNS does not equal LB.** Suppose Docker DNS returns three A records. Why might an HTTP client still send most requests to one replica? Name at least three non-DNS factors affecting distribution.

**Exercise 5 — Nginx dynamic discovery.** State the roles of `zone`, `resolver 127.0.0.11`, and `server api:8000 resolve`. Why must you run `nginx -t` and check the Nginx version?

**Exercise 6 — Two-tier healthchecks.** An API container becomes `unhealthy` while still running. Does Nginx automatically read `State.Health.Status` to remove the upstream? Distinguish active vs. passive LB checks.

**Exercise 7 — Initial lab.** Create the files from Section 7 and run `up -d --scale api=3 --wait`. Record the three container IDs, network memberships, and the single published host port.

**Exercise 8 — Observe distribution.** Call the proxy 24–30 times, record distinct `instance` values, and inspect Nginx upstream logs. Why should short tests not demand an exact 10/10/10 split?

**Exercise 9 — Smoke job.** Run `docker compose --profile test run --rm --no-deps smoke`. Why must the test verify HTTP status/payloads and return an exit code rather than just printing "ready"?

**Exercise 10 — Scale up/down.** Scale to four, down to two, and restore three replicas. Watch Nginx update its pool and explain why a request arriving right as a backend stops may fail.

**Exercise 11 — Stop one replica.** How does `docker compose stop api` differ from `docker stop <API_CONTAINER_ID>`? In the single-replica-loss lab, which command tests failover without stopping the entire service?

**Exercise 12 — Single point of failure.** If all three API replicas are healthy while the Nginx proxy dies, can host clients still connect via `127.0.0.1:8088`? What additional components are needed for HA?

**Exercise 13 — Sessions.** An app keeps shopping carts in an API container's RAM variable. What happens when the next request is routed to a different replica? Propose a shared state or proper session strategy.

**Exercise 14 — Retrying POST.** API A may have committed an order before the connection reset. Why does a proxy retry to API B risk duplicate data? How would you design an idempotency key?

**Exercise 15 — PostgreSQL.** Why must you not scale `db` sharing `pg_data:/var/lib/postgresql/data` to three replicas? Distinguish HTTP replicas from database replication.

**Exercise 16 — Resource budget.** Each API replica has a 15-connection pool. If scaling from two to four replicas, how does the max connection budget change? What should be monitored on PostgreSQL?

**Exercise 17 — Network separation.** Why does the proxy only need `edge` and `app_net`, while the API needs `app_net` and `data_net`? Why does `internal: true` not replace auth/firewalls?

**Exercise 18 — Graceful drain.** When scaling down an API replica handling a long request, is `stop_grace_period` enough to guarantee zero downtime? What application signal handlers and traffic draining are needed?

**Exercise 19 — CI parallelism.** Two jobs have different `-p` names yet both publish `127.0.0.1:8088` on one Engine. Why do they still conflict? Design an in-network test needing no host port.

**Exercise 20 — Diagnostics.** After scaling to three, you see only one instance responding and Nginx occasionally returning 502. Lay out an investigation sequence from `config`, replica count, `nginx -t`, DNS, Nginx logs, health, and networks to upstream retries. State clearly what you must know before increasing retry counts.

**Exercise 21 — Architectural decision.** Compare the requirements of a CI stack on one laptop against an Internet service with high SLOs, multi-host failover, and autoscaling. What can Compose + proxy handle, and what requires additional architecture/platforms?

**Completion criteria:** You can spin up multiple API replicas **without host port conflicts**, design an Nginx gateway with an upstream and DNS refresh, observe instance IDs across requests, stop/restore a single replica, understand the limits of healthchecks/retries/local Compose, and evaluate resources/DB/sessions before scaling.

## Conclusion

**Increasing container counts with Docker Compose does not automatically give you a load-balanced system.** `--scale` creates replicas; Docker DNS supports discovering service endpoints; a reverse proxy like Nginx is what actively routes HTTP across an upstream pool under configured timeout and retry policies. Reliable operation requires observing DNS updates, readiness, passive/active health checks, graceful draining, and behavior when replicas vanish. APIs should be stateless, avoid fixed published ports, omit `container_name` when scaling, and account for total resources and DB connection pools; stateful PostgreSQL needs its own volumes, secrets, backups, and HA mechanisms. For dev/test and CI, Compose + a proxy entry point is an effective learning and testing model, but **it does not automatically provide autoscaling, zero-downtime rollouts, multi-host failover, or HA for the proxy itself**. Rely on evidence from container IDs, upstream logs, HTTP responses, health, and metrics to confirm whether a solution truly meets target load and availability requirements.

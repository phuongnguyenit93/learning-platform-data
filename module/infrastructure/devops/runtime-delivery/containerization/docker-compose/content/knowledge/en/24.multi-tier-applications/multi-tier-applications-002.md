# Separating Networks for Public and Internal Services in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Multi-tier Applications  
> **Lesson:** Separating Networks for Public and Internal Services

## Learning Objectives

After this lesson, you will be able to:

1. Design a multi-tier Docker Compose stack following the **client → reverse proxy → API → database** flow, with each service attached only to the networks it needs.
2. Distinguish **ports published via `ports`**, **application ports listening inside containers**, **`expose`**, and **reachability between containers on the same network**.
3. Declare `edge`, `app_net`, and `data_net` networks; know when to set `internal: true` and understand its limits.
4. Explain that Docker DNS is scoped per network, why a container only on `edge` does not automatically resolve `db`, and why a multi-homed container can reach services on each of its attached networks.
5. Distinguish **topology separation** from **firewalls, network policies, authentication, TLS, and authorization**; avoid assuming an internal network is automatically an absolute security boundary.
6. Stand up a working lab with an Nginx reverse proxy, Python HTTP API, PostgreSQL, a secret, a named volume, healthchecks, and probe services placed on separate networks.
7. Verify **allowed** and **disallowed** paths using Docker DNS, HTTP, TCP, `docker compose config`, and `docker network inspect`.
8. Investigate common failures: host port closed, service name failing to resolve, API connecting to DB on the wrong network, binding `127.0.0.1` inside a container, misconfigured healthchecks, or a service attached to too many networks.
9. Apply the design to dev/test/CI: isolated project names, one-off probes, not publishing the database to the host, keeping data in volumes, and cleaning up safely.

## 1. The Problem: Not Every Container Should See Every Tier

A simple Compose application sometimes leaves all services on the same default network:

~~~yaml
services:
  gateway:
    image: nginx:1.27-alpine

  api:
    image: python:3.12-alpine

  db:
    image: postgres:17-alpine
~~~

When no networks are specified, Compose places services on a **default project network**. Gateway, API, and database are then peers on the same network. A gateway container has a direct TCP path to the database if the DB is listening and no other policy blocks it.

That may not break a tiny lab, but it **fails to express a multi-tier architecture**: the component facing user requests does not need a direct connection to the data plane.

### Goals of Separation

- The reverse proxy receives HTTP from users.
- The API receives requests from the reverse proxy and talks to the database.
- The database communicates only with data-tier services as designed.
- Testing/diagnostic tools attach only to the network being inspected.
- The host publishes only truly needed ports; PostgreSQL has no host port in the default configuration.

For the `DEVOPS_DOCKER_COMPOSE` module, declarations of **services, networks, volumes, environment variables, secrets, and healthchecks** must fit together into a stack that can be rebuilt and diagnosed—not merely separated on paper.

### Proposed Three-Tier Model

~~~mermaid
flowchart LR
    USER["Client / host"] -->|"HTTP to published port"| PROXY["proxy<br/>Nginx"]
    PROXY -->|"HTTP: api:8000"| API["api<br/>Python"]
    API -->|"TCP: db:5432"| DB["db<br/>PostgreSQL"]
    PGDATA[("pg_data<br/>named volume")] --- DB
    SECRET["db_password<br/>Compose secret"] --> DB
~~~

Connection paths are designed around **actual application needs**, not simply because two containers run on the same host.

## 2. Separating Three Commonly Confused Concepts: Listener, Network, and Host Port

### 2.1. The Application Must Listen on the Right Interface Inside the Container

The API inside a container usually needs to listen on:

~~~python
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Here, `0.0.0.0` means **all IPv4 interfaces inside the container's network namespace**, not a command to publish port 8000 to the host.

If the application only binds:

~~~python
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
~~~

it only accepts connections on **that container's own loopback**. A reverse proxy in another container will not be able to reach it via the API's Docker network IP, even when both share a network.

### 2.2. Networks Determine Which Peers Have a Direct Connection Path

Compose networks are managed by Docker Engine. Services sharing a user-defined network can use Docker DNS to reach one another by **service name/alias**, for example:

~~~text
proxy → api:8000
api   → db:5432
~~~

A service not attached to the network containing the DB generally **does not receive a `db` service record from Docker DNS within its network scope**.

This limits direct reachability, though it is **not equivalent** to a deny-by-default per-service-pair firewall policy within a network.

### 2.3. `ports` Publishes Ports to the Host

For example:

~~~yaml
services:
  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Reading left to right:

| Part | Meaning |
| --- | --- |
| `127.0.0.1` | Host IP requested to bind for the published port |
| `8088` | Port on the host |
| `80` | Port inside the `proxy` container |

On a local machine, the user opens `http://127.0.0.1:8088` without needing to know the `edge` network name or container IPs.

This is how the lab simulates the **application's public entry point** while restricting the published port to host loopback. In production, if Internet clients are expected, you must design TLS, ingress/reverse proxy, firewalls, authentication, and an explicit publishing strategy—never blindly swap the host IP to `0.0.0.0`.

### 2.4. `expose` Neither Grants Nor Denies Access

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` documents the port intended to be open for inter-container connections. It **does not publish the port to the host**, nor is it an **ACL/firewall** restricting which containers can connect.

If the API listens on `0.0.0.0:8000` and two containers share a network, the other container can usually connect even without `expose`.

### Quick Comparison Table

| Feature | Question it answers | Replaces a firewall? |
| --- | --- | --- |
| App binds `0.0.0.0` / `127.0.0.1` | Which interface **inside the container** accepts connections? | No |
| `networks` | Which network group(s) does the container join? | Not a granular per-service policy |
| `ports` | Which port is published from the container to the host? | No; can create a new access path |
| `expose` | Metadata about ports the container intends to use | No |
| `internal: true` | Configures a network to restrict external connectivity per Engine rules | Not an absolute security boundary |
| App auth/TLS | Who may use the API/DB and how is data protected? | Adds protection at the application/protocol layer |

## 3. Three Networks for Three Zones: `edge`, `app_net`, `data_net`

We will use:

~~~yaml
networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true
~~~

### 3.1. `edge`: Where the Gateway Receives Host Connections

The `proxy` service connects to `edge` and `app_net`. `edge` is an ordinary user-defined Docker network—it **does not automatically mean public Internet** just because of its name.

It handles networking for the gateway container and can also host an edge probe in the lab. Host clients reach the gateway because of `ports` on `proxy`.

### 3.2. `app_net`: The Link Between `proxy` and `api`

~~~yaml
services:
  proxy:
    networks:
      - edge
      - app_net

  api:
    networks:
      - app_net
      - data_net
~~~

`proxy` and `api` share `app_net`, so `proxy` calls `http://api:8000`. The database is not on `app_net`, so `proxy` has no direct DNS/service path from `app_net` to `db`.

### 3.3. `data_net`: The Link Between `api` and PostgreSQL

~~~yaml
services:
  api:
    networks:
      - app_net
      - data_net

  db:
    networks:
      - data_net
~~~

`api` and `db` share `data_net`. `api` calls `db:5432`. `proxy` is **not** on `data_net`, so it neither needs nor should call the database directly.

### 3.4. Network Attachment Matrix

| Service | `edge` | `app_net` | `data_net` |
| --- | :---: | :---: | :---: |
| `proxy` | ✓ | ✓ | — |
| `api` | — | ✓ | ✓ |
| `db` | — | — | ✓ |
| `edge-probe` *(probe profile)* | ✓ | — | — |
| `app-probe` *(probe profile)* | — | ✓ | — |
| `data-probe` *(probe profile)* | — | — | ✓ |

Each production service joins **only the networks it needs**. Probe services are kept in an optional profile and do not start during a default `docker compose up -d`.

### 3.5. Connectivity Paths Are Not Unidirectional

Standard Docker bridge networks are **peer-to-peer networks among attached containers**; they do not automatically enforce a rule like "proxy may call API, but API may not call proxy back."

For example:

- `proxy` and `api` are both on `app_net` → topologically, both have a direct path to each other if a listener is open and no other policy blocks it.
- `api` and `db` are both on `data_net` → `db` has a TCP path to `api` if `api` listens on the corresponding interface; that **does not mean** `db` is authorized to call a protected API endpoint once the application enforces auth.
- `edge-probe` is not on `app_net` → it does not get the `api` Docker DNS alias within the edge probe's network scope.

**Network separation shrinks the set of peers directly visible to one another; it does not enforce call direction or business permissions.**

## 4. What `internal: true` Is and What It Is Not

### 4.1. Purpose

~~~yaml
networks:
  data_net:
    internal: true
~~~

When supported by Docker Engine and the network driver, `internal: true` creates a network isolated from external connectivity according to Engine/driver semantics. This is helpful when DB and data services only need internal communication.

In the lab:

- `app_net` and `data_net` are set to `internal: true`.
- `api` attaches only to **internal** networks, so it is designed with no direct Internet egress path.
- `db` is only on `data_net` and needs neither host ports nor external egress.
- `proxy` has `edge` (a standard network) to handle ingress from the host, and `app_net` to reach the API.

### 4.2. You Cannot Conclude "Any Container on an Internal Network Cannot Reach the Internet"

A container can be attached to **multiple networks**. If it joins internal `data_net` and also joins another network with egress, container traffic can leave via **that other network**.

In the lab, `proxy` belongs to both `edge` and `app_net`. Saying "proxy is on an internal network so it cannot reach outside" is inaccurate: `proxy` also has `edge`.

By contrast, `db` only has internal `data_net`, so it is not designed for Internet egress. If a DB ever needs external data, design a dedicated pipeline rather than opening the network indiscriminately.

### 4.3. There Is No Automatic Firewall Between Services on the Same Internal Network

Suppose `api` and `db` are both on `data_net`. Even though `data_net` has `internal: true`, a third peer attached to that network can still attempt to connect to the DB port.

Therefore:

- Do not place untrusted services on `data_net`.
- PostgreSQL still needs passwords, roles, and an appropriate `pg_hba.conf` policy.
- The API still needs authentication/authorization, plus TLS as required by your threat model.
- Stronger isolation may require firewall rules, egress policies, deployment platform network policies, host separation, or dedicated infrastructure.

### 4.4. Do Not Confuse Networks with Storage or Secrets Mechanisms

`internal: true` does not persist data across recreates, does not make a password "safe" if someone can read the secret, and does not stop a compromised app from exfiltrating data through another service it can reach.

A component spanning two networks can act as an **application-layer gateway**. In the lab, the API intentionally serves as a business bridge between front-facing HTTP and the backend database. That is the right architecture, provided the API strictly validates inputs and data.

## 5. Multi-Homed Containers: Connected, Not an Automatic Router

To let `proxy` forward HTTP to `api`, `proxy` needs a path to `api`. To let `api` use PostgreSQL, `api` needs a path to `db`.

~~~mermaid
flowchart TD
    HOST["Host / client"] -->|"127.0.0.1:8088"| G["proxy"]
    subgraph E["edge network"]
      G
      EP["edge-probe"]
    end
    subgraph APP["app_net (internal)"]
      AP["app-probe"]
      API["api"]
    end
    subgraph DATA["data_net (internal)"]
      DP["data-probe"]
      DB["db"]
    end
    G -->|"HTTP over app_net"| API
    API -->|"TCP over data_net"| DB
~~~

The diagram illustrates multi-network attachment; `proxy` and `api` are placed in their primary zone by role, not because they only belong to one network.

### 5.1. The Right Mechanism

- `proxy` uses an **HTTP reverse proxy** to receive requests on port 80 and initiate new requests to `api:8000`.
- `api` uses a **TCP client/driver** to open new connections to `db:5432`.
- These are application-layer decisions.

### 5.2. What You Must Not Assume

Simply attaching `api` to two networks **does not turn it into an IP router** forwarding arbitrary packets between `app_net` and `data_net`. Do not expect an edge probe to ping the database straight through the API container just because the API is multi-homed.

Conversely, **if the API application itself exposes an arbitrary proxy endpoint or has an SSRF vulnerability**, it can reach resources on `data_net` on behalf of front-facing requests. Network topology does not block application logic flaws.

### 5.3. Avoid Widening Networks to "Make DNS Errors Go Away"

If Nginx cannot reach `db` and someone suggests:

~~~yaml
services:
  proxy:
    networks:
      - edge
      - app_net
      - data_net
~~~

that is usually **solving the wrong problem**. A gateway does not need direct database access. Investigate why the gateway was trying to call the DB and fix the service graph/application routes instead of putting every tier on one network to avoid debugging.

## 6. DNS in Compose: Service Names Are Scoped to Networks

On user-defined networks, Docker provides embedded DNS for services/containers with matching aliases. `api` resolves from `proxy` because both share `app_net`. `db` resolves from `api` because both share `data_net`.

### 6.1. Which Hostnames Are Valid?

| Source container | Desired target | Hostname / port | Expected by topology |
| --- | --- | --- | --- |
| `proxy` | `api` | `api:8000` | Reachable via `app_net` |
| `api` | `db` | `db:5432` | Reachable via `data_net` |
| `edge-probe` | `proxy` | `proxy:80` | Reachable via `edge` |
| `edge-probe` | `api` | `api:8000` | No direct service-DNS path via `edge` |
| `edge-probe` | `db` | `db:5432` | No direct service-DNS path |
| `app-probe` | `api` | `api:8000` | Reachable |
| `app-probe` | `db` | `db:5432` | No direct service-DNS path |
| `data-probe` | `db` | `db:5432` | Reachable |
| `data-probe` | `api` | `api:8000` | **Reachable**, because `api` is also on `data_net` |
| `data-probe` | `proxy` | `proxy:80` | No direct service-DNS path |

**Easy-to-miss detail:** `data-probe` reaching `api` is the expected consequence of `api` being multi-homed. Do not write tests assuming the API "only listens on the frontend side" if it binds `0.0.0.0` across both networks.

### 6.2. `localhost` Means Different Things in Each Container

Inside `api`:

~~~text
127.0.0.1:8000 → the api container's own API
127.0.0.1:5432 → NOT the PostgreSQL db container
db:5432        → PostgreSQL over the Docker network
~~~

Inside `proxy`:

~~~text
127.0.0.1:80   → Nginx inside the proxy container
api:8000       → Python API container over app_net
~~~

On the **host**:

~~~text
127.0.0.1:8088 → proxy's published port
~~~

Never use host port `8088` for `proxy → api`. Two containers on a shared network must use **container port 8000**, not the host published port.

### 6.3. Interpret DNS Failures Carefully

When a service name does not exist on the networks a container has joined, Docker DNS normally provides no internal record for it. However, a short hostname may also be forwarded to an external resolver, search domain, or special DNS infrastructure depending on the environment.

Therefore:

- A failed lookup of `db` from the edge probe is useful evidence of network scope in the lab.
- But if the name happens to resolve to some other address, **do not conclude Docker bridged the two networks**.
- Cross-check with `docker network inspect`, IPs/aliases, and test TCP/HTTP to the **actual service** with its characteristic response.
- Never rely on a failing DNS lookup as your sole security policy.

## 7. Hands-on: Nginx → Python API → PostgreSQL Stack

The lab runs on Docker Engine with Linux containers or Docker Desktop Linux containers and the Compose plugin. By design:

- Only `proxy` publishes a host port, bound to loopback for the local lab.
- `api` has no `ports` and only accepts HTTP directly from peers on shared networks.
- `db` does not publish port 5432 to the host.
- `app_net` and `data_net` have `internal: true`.
- `db` has a named volume, secret, and healthcheck; `api` has a healthcheck testing TCP reachability to `db`.
- Three probes are placed in the `probe` profile, run one at a time to observe DNS/HTTP/TCP per network.

### 7.1. Directory Structure

~~~text
multi-tier-network-lab/
├── compose.yaml
├── .gitignore
├── nginx/
│   └── default.conf
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Create the directories in Bash/Zsh:

~~~bash
mkdir -p multi-tier-network-lab/{nginx,api,secrets}
cd multi-tier-network-lab
printf '%s' 'local-lab-password-only' > secrets/db_password.txt
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force multi-tier-network-lab\nginx | Out-Null
New-Item -ItemType Directory -Force multi-tier-network-lab\api | Out-Null
New-Item -ItemType Directory -Force multi-tier-network-lab\secrets | Out-Null
Set-Location multi-tier-network-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

The `.gitignore` file:

~~~gitignore
secrets/
.env
~~~

The password is for lab use only. Do not commit real secrets, and do not put passwords in Dockerfiles, command lines, or logs. Real environments require an appropriate secret store, permissions, and rotation.

### 7.2. `api/Dockerfile`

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

`EXPOSE 8000` does not publish the port to the host. Python runs under a numeric non-root user; the app only reads code and writes no business data to the container writable layer.

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

### 7.3. `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable() -> bool:
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            status = 200
            payload = {"service": "api", "live": True}
        elif self.path == "/ready":
            db_ok = db_tcp_reachable()
            status = 200 if db_ok else 503
            payload = {
                "service": "api",
                "ready": db_ok,
                "dbTcpReachable": db_ok,
            }
        elif self.path == "/":
            status = 200
            payload = {
                "service": "api",
                "tiers": ["edge", "app_net", "data_net"],
            }
        else:
            status = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API listening at 0.0.0.0:8000; DB host={DB_HOST}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

In the code:

- `/live` returns 200 if the HTTP server process is responding.
- `/ready` tests **TCP to `db:5432`**. It illustrates the app → data path, without proving PostgreSQL authentication or SQL query success.
- `/` returns JSON identifying the API, useful for confirming Nginx is proxying to the right service.
- The API binds `0.0.0.0` **inside the container**.
- No DB password is stored in the API image or env vars because the lab only checks TCP reachability. A real SQL application needs managed credentials and an appropriate driver.

### 7.4. `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS; re-resolves when the API container is recreated.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $api_backend "api:8000";
        proxy_pass http://$api_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Key points:

- Nginx listens on port **80 inside the `proxy` container**.
- `api:8000` is the service name and container port on `app_net`.
- `resolver 127.0.0.11` uses Docker Engine's embedded DNS in user-defined networks. Using a variable in `proxy_pass` lets Nginx dynamically re-resolve the upstream name instead of sticking to the IP resolved at Nginx startup.
- `$api_backend`, `$host`, and `$proxy_add_x_forwarded_for` here are **Nginx configuration variables**. They live inside a **bind-mounted file**, not Compose variables in YAML.
- The file is mounted read-only; the proxy container does not need to modify its config from within.

The `valid=5s` value is an illustrative short DNS cache setting for a test environment. For production, verify timeouts, keepalive, upstream retries, TLS, and reload behavior according to your specific Nginx/image/traffic characteristics.

### 7.5. Complete `compose.yaml`

~~~yaml
name: multi_tier_net_lab

services:
  db:
    image: postgres:17-alpine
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
    image: multi-tier-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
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
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
      - app_net
    depends_on:
      api:
        condition: service_healthy

  edge-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - edge

  app-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - app_net

  data-probe:
    profiles: ["probe"]
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - data_net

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

### 7.6. Reading the Configuration by Tier

| Service | Role | Networks | Host port | Data/secret |
| --- | --- | --- | --- | --- |
| `proxy` | HTTP Ingress | `edge` + `app_net` | `127.0.0.1:8088:80` | Read-only Nginx file bind |
| `api` | Business/API tier | `app_net` + `data_net` | **None** | Receives no DB secret in TCP demo |
| `db` | Data tier | `data_net` only | **None** | `pg_data` + `db_password` |
| `edge-probe` | Probe next to proxy | `edge` only | None | None |
| `app-probe` | Probe next to API | `app_net` only | None | None |
| `data-probe` | Probe next to DB | `data_net` only | None | None |

The probes belong to the `probe` profile, so they do not run during a normal `docker compose up -d`. When invoking `run --rm` on a probe, Compose creates a one-off container and removes it upon completion; project networks are reused.

### 7.7. Four Security Decisions in the File

1. **Only the gateway has `ports`**. Neither API nor database publishes ports directly to the host.
2. **The database is not attached to `edge` or `app_net`**. This reduces the set of peers with a direct network path to PostgreSQL.
3. **The API joins only the networks it actually uses**. It needs app and data, not edge.
4. **The DB secret is granted only to `db`**. Probes and proxy do not mount the secret; any tool needing real SQL access must have its own least-privilege credential mechanism.

This is only **baseline security by design**. Deploying a real Internet-facing application also requires TLS, auth, hardening, firewall/ingress policies, secret lifecycle management, logging, and backups.

## 8. Starting the Lab and Inspecting the Compose Model

### 8.1. Checking the Environment

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

`config --quiet` confirms YAML and references are processed by Compose. `config` shows the final rendered model after interpolation, such as `WEB_PORT`.

**Do not print full configurations into public CI logs** if a real project contains sensitive environment values. In this lab the secret is file-backed, yet safe habits still apply when moving to real environments.

### 8.2. Building the API and Starting the Core Stack

~~~bash
docker compose build api
docker compose up -d
docker compose ps
~~~

The three main services are `db`, `api`, and `proxy`. The `probe` profile is not enabled, so probes are not started by `up -d`.

Use logs to observe startup and readiness:

~~~bash
docker compose logs --timestamps --tail=50 db
docker compose logs --timestamps --tail=50 api
docker compose logs --timestamps --tail=50 proxy
~~~

Wait for `db` and `api` to become healthy. On Compose plugins that support it:

~~~bash
docker compose up -d --wait
~~~

If your plugin does not support `--wait`, use `ps` and a polling loop with a deadline. Do not treat `up -d` returning successfully as proof that the DB/API are ready.

### 8.3. Calling the API from the Host Through the Gateway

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

Example response from `/`:

~~~json
{"service": "api", "tiers": ["edge", "app_net", "data_net"]}
~~~

Illustrative response from `/ready` when DB accepts TCP:

~~~json
{"service": "api", "ready": true, "dbTcpReachable": true}
~~~

If `WEB_PORT` was overridden in the shell or `.env`, use the corresponding host port. Do not use `localhost:8000` on the host because the API has no `ports`.

### 8.4. Is the API Directly Visible from the Host?

In the lab, the API publishes no port. Running:

~~~bash
curl -i http://127.0.0.1:8000/
~~~

**is not expected** to reach the API via Docker Compose, unless another application on the host happens to listen on port 8000 or you configured a separate access path. If you unexpectedly get HTTP 200, do not assume the API is exposed: inspect the actual host process/port and the Compose model.

The only path intentionally published by the lab is `127.0.0.1:8088 → proxy:80`.

## 9. Verifying DNS and TCP from the Three Network Zones

The following commands assume the core stack is running and healthy. We **do not start the entire probe profile with `up -d`**; instead, we run each probe one at a time via:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe ...
~~~

Depending on the CLI, naming a profiled service directly can activate that service without enabling the entire profile; however, passing `--profile probe` explicitly makes the runbook easier to read.

`--no-deps` is appropriate here because `proxy`/`api`/`db` are already running and do not need dependencies auto-started during investigation. `--rm` cleans up the probe container on exit.

### 9.1. Edge Probe → Proxy: Succeeds

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy:80/live', timeout=5).read().decode())"
~~~

Expected JSON from the API through Nginx:

~~~json
{"service": "api", "live": true}
~~~

This proves the chain:

~~~text
edge-probe → proxy:80 → api:8000
~~~

The edge probe **does not need** to be on `app_net` or `data_net`; `proxy` explicitly acts as the HTTP intermediary by design.

### 9.2. Edge Probe → API/DB Directly: No Docker Service Path

Try resolving `api`:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import socket; print(socket.gethostbyname('api'))"
~~~

Try resolving `db`:

~~~bash
docker compose --profile probe run --rm --no-deps edge-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

In a normal lab environment, both checks **fail DNS resolution** because `edge-probe` is only on `edge`, and neither `api` nor `db` is attached to that network.

**Errors here are the expected outcome of negative tests**, not a reason to run `docker compose down`. If short names `api`/`db` unexpectedly resolve via external DNS, verify the IP, `docker network inspect`, and HTTP/TCP reachability to the real service before drawing conclusions.

### 9.3. App Probe → API: Succeeds

~~~bash
docker compose --profile probe run --rm --no-deps app-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/ready', timeout=5).read().decode())"
~~~

Expected:

~~~json
{"service": "api", "ready": true, "dbTcpReachable": true}
~~~

`app-probe` only needs `app_net` to call the API. Having the API check the DB internally does not give `app-probe` direct DB access.

### 9.4. App Probe → DB Directly: Not Attached to Data Network

~~~bash
docker compose --profile probe run --rm --no-deps app-probe python -c "import socket; print(socket.gethostbyname('db'))"
~~~

Normally this command fails DNS resolution per service scope. Do not "fix" it by adding `data_net` to `app-probe` if the probe's purpose is to prove the application tier **has no direct DB path**.

If you need to run real SQL integration tests, design **a test client with appropriate data privileges** placed on `data_net`, rather than opening up all of `app_net`.

### 9.5. Data Probe → DB: Succeeds at TCP Layer

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import socket; s=socket.create_connection(('db', 5432), timeout=3); print('DB TCP OK'); s.close()"
~~~

Expected:

~~~text
DB TCP OK
~~~

This only proves the TCP port is open, **not PostgreSQL login**. Verify SQL inside the DB container with:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT current_database(), current_user;"
~~~

The lab relies on how the official PostgreSQL 17 image configures local socket authentication upon default initialization. If your environment customizes auth, supply credentials through an approved method.

### 9.6. Data Probe → API: Also Has a Connection Path!

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live', timeout=5).read().decode())"
~~~

Even though the network is named `data_net`, the probe can reach the API because **`api` also joins `data_net`** and listens on `0.0.0.0:8000`.

This is an especially important test:

> **Network segmentation is based on membership, not inherently unidirectional data flow.**

If policy requires that the DB cannot initiate calls to the API, simply using three Compose networks like this example **is not enough**. You need firewall/network policies or application-level authentication, and must verify actual traffic direction.

### 9.7. Data Probe → Proxy: No Docker Service Path

~~~bash
docker compose --profile probe run --rm --no-deps data-probe python -c "import socket; print(socket.gethostbyname('proxy'))"
~~~

In a normal lab environment, looking up `proxy` fails within `data_net`'s scope. These two services share no network.

### 9.8. Recorded Results Table

| Single-network source | `proxy:80` | `api:8000` | `db:5432` |
| --- | --- | --- | --- |
| `edge-probe` | **Allowed** | Not direct | Not direct |
| `app-probe` | **Allowed** | **Allowed** | Not direct |
| `data-probe` | Not direct | **Allowed** | **Allowed** |

`app-probe` can call `proxy` because `proxy` is also on `app_net` and Nginx listens on the container interface. Security tests should not assume "the app probe cannot see the gateway at all", because that is not the declared network membership.

This table describes reachability based on topology and lab listeners—not a claim that **every** endpoint permits all HTTP methods or SQL queries. In real systems, application access permissions must be enforced separately.

## 10. Verifying Networks in Docker Engine Instead of Guessing IPs

### 10.1. Viewing Networks by Project

~~~bash
docker network ls --filter "label=com.docker.compose.project=multi_tier_net_lab"
~~~

With project name `multi_tier_net_lab`, actual network names will typically look like:

~~~text
multi_tier_net_lab_edge
multi_tier_net_lab_app_net
multi_tier_net_lab_data_net
~~~

Do not rely blindly on prefixes: if `-p`, `COMPOSE_PROJECT_NAME`, or `networks.<key>.name` changes, actual names can differ. Always read exact names from `docker network ls` output.

### 10.2. Inspecting Each Network

~~~bash
docker network inspect multi_tier_net_lab_edge
docker network inspect multi_tier_net_lab_app_net
docker network inspect multi_tier_net_lab_data_net
~~~

Observe:

- `Driver`, typically `bridge` on local Docker Engine.
- `Internal`, expected `true` for `app_net` and `data_net`, `false` for `edge`.
- `Containers`, the list of containers attached to the network at inspection time.
- `Labels`, which may include Compose project/network metadata.
- `IPAM` and allocated subnets/IPs; **do not hard-code these dynamic IPs** in application configs.

If probes were invoked with `run --rm` and exited, they will no longer appear in the network's container list when you inspect. That is expected behavior; if you want to observe a running probe, launch it differently in the lab and clean it up afterward.

### 10.3. Inspecting a Container's Network Attachments

Get IDs:

~~~bash
docker compose ps -q proxy
docker compose ps -q api
docker compose ps -q db
~~~

Replace `API_CID` with the API container ID:

~~~bash
docker container inspect API_CID --format '{{json .NetworkSettings.Networks}}'
~~~

Expected: `api` has **two networks** (`app_net` and `data_net`), `proxy` has `edge` and `app_net`, and `db` has only `data_net`.

Use **service names and Docker DNS** instead of grabbing IPs from `inspect` for application calls: after `up --force-recreate`, container IPs can change.

### 10.4. Multi-Layer Verification Diagram

~~~text
docker compose config
        │
        ▼
Declared service networks + ports
        │
        ▼
docker network inspect → Internal / Containers
        │
        ▼
docker container inspect → NetworkSettings.Networks
        │
        ▼
DNS lookup from each probe
        │
        ▼
HTTP/TCP to exact service name and container port
        │
        ▼
Auth/SQL and business integration tests if needed
~~~

Do not rely solely on `docker compose config --quiet` to conclude policies are enforced: it only validates the model and performs no runtime network checks.

## 11. Healthchecks, `depends_on`, and Network Failures

### 11.1. Choosing Healthchecks Based on Serving Conditions

In the lab:

- `db.healthcheck` runs `pg_isready -h 127.0.0.1` to check whether PostgreSQL is accepting connections according to that utility.
- `api.healthcheck` requests `/ready` via **the API container's own loopback**; that endpoint tests TCP to `db:5432`.
- `proxy` uses `depends_on.api.condition: service_healthy` to wait for the API to be healthy at startup.

This improves reproducibility on `up` in the lab, but keep in mind:

- `pg_isready` does not prove the API's password is correct or that tables/schemas are ready.
- The demo `/ready` only checks TCP, not an actual SQL transaction.
- `depends_on` does not guarantee services stay ready forever after startup.
- An `unhealthy` healthcheck **does not automatically make Docker Engine restart the container**.
- A restart loop usually involves the process exiting and a restart policy, not the healthcheck alone.

### 11.2. Simulating a Temporary DB Outage

In an isolated lab, once the stack is running:

~~~bash
docker compose stop db
docker compose ps -a
~~~

Call the API through the proxy again:

~~~bash
curl -i http://127.0.0.1:8088/live
curl -i http://127.0.0.1:8088/ready
~~~

Expected while DB is stopped:

- `/live` stays 200 if the API process is alive.
- `/ready` returns 503 because TCP to the DB fails.
- The API may transition to `unhealthy` according to its healthcheck; Nginx may stay running and proxy the application's response.
- You do not need to restart the API to observe that the DB is unreachable.

Recover:

~~~bash
docker compose start db
docker compose ps
curl -i http://127.0.0.1:8088/ready
~~~

Once PostgreSQL is ready again, the API can return 200. If you changed `WEB_PORT`, use the corresponding port.

### 11.3. When the API Cannot Reach the DB: Check the Right Layer

1. Is `db` actually running and healthy?
2. Is `api` attached to the same `data_net` as `db`?
3. Is `api` using hostname `db` and port **5432**, rather than `localhost`?
4. Is PostgreSQL listening on the appropriate container interface?
5. Are credentials/`pg_hba.conf` right (if it reached authentication)?
6. Are there custom firewall/network policies on the Engine/host?
7. Are there logs or metrics at the time the network changed?

Never "fix" every error by attaching the DB to `edge` or publishing `5432:5432`.

## 12. Network Separation Is Different from Authentication and Firewalls

### 12.1. Simple Threat Model

| Risk to mitigate | How lab network topology helps | What else is needed |
| --- | --- | --- |
| Host user connects directly to DB | DB publishes no host port | Host/firewall policy, DB auth, access governance |
| Compromised proxy tries to call DB | Proxy is not on `data_net` with DB | Runtime privilege limits, image updates, auth, egress policy |
| Compromised API | API already has a path to DB; segmentation does not stop API from reaching DB | Least-privilege DB role, input validation, monitoring, encryption |
| Rogue container on `data_net` | **Not prevented by network name** | Restrict network membership, auth, workload-based policies |
| Eavesdropping/data theft at application layer | Network membership does not encrypt traffic | TLS/mTLS where needed, secret storage, encryption at rest |
| Data loss after recreate | Networking is unrelated to persistence | Named volume on the right path, backup/restore |
| DDoS or request overload | Gateway is the entry point, but does not rate-limit by itself | Rate limits, load balancing, WAF/IDS where appropriate |
| Arbitrary outbound HTTP via API | API spans two tiers | SSRF protections, outbound allowlists, service permissions |

### 12.2. Be Careful When Publishing Docker Ports

Docker Engine may configure NAT and firewall rules to publish ports. On some setups, traffic to Docker published ports can bypass host firewall rules in ways operators do not expect.

Therefore:

- Inspect actual host ports via `docker compose ps` and binding info.
- Review the firewall/NAT policies of Docker Engine and the deployment environment.
- With Engines using iptables, mechanisms such as the `DOCKER-USER` chain may be relevant for filtering traffic by design, though you must understand evaluation order and post-NAT addresses/ports—never copy a rule blindly.
- In local dev, `127.0.0.1:8088:80` reduces exposure compared to binding all interfaces, though you still need to account for Engine/version differences and host/LAN access paths.

If you need a strong security boundary, use firewalls/routing, policies, private subnets, and verify actual reachability—**not just naming a network `private`**.

### 12.3. `internal` Is Not a "One-Way Street"

Docker Compose networks in this lab do not enforce "frontend → backend allowed, backend → frontend blocked." Within a shared network, peers can attempt connections according to network rules.

To control **direction and identity** at fine granularity, use mechanisms suited to your runtime platform: host firewalls, orchestrator policies, service meshes, application authorization, or network appliances. Do not assume `internal: true` replaces all of those.

### 12.4. Do Not Grant Too Many Networks to Debug Tools

A convenient debug tool attached to all three networks can see the entire stack and weakens segmentation. In the lab, probes are **intentionally split across three services**, each on a single network.

In production, diagnostic tools need bounded lifetimes, least privilege, and access controls over who can run them. The `probe` profile is not RBAC: anyone with Docker/Compose privileges can run or alter the topology if permitted.

## 13. Architectural Variants and Tradeoffs

### 13.1. Two Networks Instead of Three

Smaller pattern:

~~~yaml
services:
  proxy:
    networks: [frontend]
  api:
    networks: [frontend, backend]
  db:
    networks: [backend]

networks:
  frontend: {}
  backend:
    internal: true
~~~

This is also a common design: `proxy` shares `frontend` with `api`, and `api` shares `backend` with `db`. If you only have one gateway and no separate group of edge peers, two networks may suffice.

The three-network lab emphasizes the boundary between **edge**, **app**, and **data**. Do not create extra networks just for the sake of having more; each boundary should have a clear reason regarding peer membership and traffic paths.

### 13.2. API Needing to Call External Internet Services

In the lab, `api` only belongs to two internal networks. If the app must call an OAuth provider, payment API, or external SaaS service, you need an explicit egress path.

One option is attaching `api` to a network with controlled egress or using an egress proxy. If you do that, **do not claim the API has no Internet path just because it is still on `data_net` with `internal: true`**: that other network provides egress.

Combine allowlists, TLS, timeouts, DNS, secret handling, and logging for outbound requests.

### 13.3. Multiple API/Worker Services Sharing a Tier

~~~yaml
services:
  api:
    networks: [app_net, data_net]

  worker:
    networks: [data_net]

  proxy:
    networks: [edge, app_net]
~~~

This can make sense if `worker` genuinely needs direct DB access. But if `worker` only consumes jobs from a queue, you can separate a queue network instead of attaching every service to the data network unnecessarily.

### 13.4. External Networks Shared Across Multiple Compose Projects

Another project can attach to a pre-existing `external: true` network. This is helpful when sharing an ingress network across projects, though it changes the scope of peers that can reach one another.

If you create a network shared by a gateway and multiple projects, review:

- Who has permission to attach containers to the network?
- Could service aliases/hostnames collide?
- Could an internal service accidentally be attached to the shared network?
- Do you need reverse proxy, TLS, and auth in front of each project?
- Who owns creating and deleting the external network?

**Do not externalize the DB's `data_net` just to quickly fix a DNS issue**, as that expands the set of containers with access to the data plane.

### 13.5. Network ≠ Volume ≠ Project

| Concept | Purpose | What it does NOT provide automatically |
| --- | --- | --- |
| Compose project name | Resource management namespace (services/networks/volumes) | Not an absolute security boundary |
| User-defined network | Connectivity scope and DNS among container members | Not RBAC/authorization |
| Named volume | Data persistence across recreates when reattached properly | Not backups or encryption |
| Secret mount | Provides sensitive data to services that need it | Does not manage rotation/auth by default |
| Healthcheck | Checks readiness/health signals | Does not replace integration tests |
| Profiles | Selectively enables optional services by purpose | Not a firewall or permission boundary |

## 14. PostgreSQL Data and Networking Must Be Reviewed Together

For a DB, a secure network without durable data is still a broken stack. The lab declares:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net

volumes:
  pg_data: {}
~~~

### 14.1. Recreating the DB Must Not Delete Data

After writing a test row:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "CREATE TABLE IF NOT EXISTS net_lab_marker (id integer PRIMARY KEY, note text NOT NULL);"
docker compose exec -T db psql -U app -d appdb -c "INSERT INTO net_lab_marker (id, note) VALUES (1, 'before-recreate') ON CONFLICT (id) DO UPDATE SET note=EXCLUDED.note;"
~~~

Save the ID:

~~~bash
docker compose ps -q db
~~~

Recreate:

~~~bash
docker compose up -d --force-recreate db
docker compose ps
~~~

Wait for DB healthy and read back:

~~~bash
docker compose exec -T db psql -U app -d appdb -c "SELECT id, note FROM net_lab_marker;"
~~~

When the same named volume is reattached to the proper PostgreSQL 17 data directory, the marker remains intact.

### 14.2. Inspecting Mounts and Networks After Recreate

~~~bash
docker compose ps -q db
~~~

Replace `DB_CID` with the actual ID:

~~~bash
docker container inspect DB_CID --format '{{json .Mounts}}'
docker container inspect DB_CID --format '{{json .NetworkSettings.Networks}}'
~~~

Expected:

- `.Mounts` shows named volume `pg_data` at `/var/lib/postgresql/data`.
- `.NetworkSettings.Networks` shows only `data_net` for `db`.
- `api` still has `app_net` and `data_net`.

Persistence and network segmentation evidence should be checked **in parallel** during integration tests so a Compose change does not inadvertently break the other requirement.

### 14.3. `down` and `down -v` Have Completely Different Effects

~~~bash
docker compose down
~~~

By default stops/removes Compose-managed containers and networks while **preserving named volumes**. A subsequent `up` with the same project/volume name reattaches the data.

~~~bash
docker compose down -v
~~~

Requests deletion of Compose-scoped volumes and can destroy data. **Do not run if you want to keep the PostgreSQL database.** If resetting a disposable lab, confirm the right project/Engine and that no needed data remains.

## 15. Common Issues and Investigation Paths

| Symptom | Possible cause | Recommended check |
| --- | --- | --- |
| Host cannot reach `127.0.0.1:8088` | Proxy not running, host port occupied, different `WEB_PORT` | `docker compose ps`, `config`, proxy logs |
| Nginx returns 502/504 | API not ready, wrong upstream name/port, DNS error, API IP changed | Proxy/api logs, test `api:8000` from `app-probe` |
| Proxy unexpectedly reaches `db` | Proxy was attached to `data_net` or another app/DNS path exists | `.NetworkSettings.Networks`, routing, Docker DNS |
| API `ready=false` while `live=true` | API running, DB/TCP unreachable | Check DB health, app→data membership, DB listener |
| API fails to resolve `db` | Not sharing `data_net`, wrong service name | `docker compose config`, `docker network inspect` |
| API fails calling `localhost:5432` | `localhost` is the API container, not DB | Use `DB_HOST=db` and container port |
| `app-probe` cannot find `db` | `app-probe` lacks `data_net` by design | This is an expected negative test |
| `data-probe` reaches `api` | `api` is a member of `data_net` and binds all interfaces | Expected result; blocking requires another policy |
| DB accessed by unexpected service | Unexpected service on `data_net` or external policy opening path | Inspect network membership, auth, firewall |
| No Internet egress from API | API attached only to internal networks | Design controlled egress when business logic needs it |
| Nginx fails to reach upstream after API recreate | Reverse proxy DNS caching/resolution | Check resolver/reload and service DNS |
| Host port exposed more broadly than intended | `ports` bound all interfaces or firewall/NAT rules | Review host bindings and policies |
| DB marked `unhealthy` | PostgreSQL not ready, bad probe/PGDATA/secret/permissions | `logs db`, `.State.Health.Log`, SQL |
| Project name changed, DB looks "empty" | New named volume created with new project prefix | `docker volume ls/inspect`, `.Mounts` |
| DB lost after cleanup | `down -v` or volume removal used | Restore backup, review cleanup script |
| Two CI jobs collide on port 8088 | Same Engine and static host published port | Use unique project and avoid host ports when possible |
| DNS works but HTTP 403 | App-level authorization or proxy rule | Read app logs; do not blame the network |
| HTTP connects but DB auth fails | Network is fine, credentials/role are wrong | SQL client, secret, DB auth logs |

### Recommended Diagnostic Chain

~~~text
1. Identify source → target pair and expected port
                      │
                      ▼
2. docker compose config: service networks, ports, internal
                      │
                      ▼
3. docker compose ps -a + logs: are services running?
                      │
                      ▼
4. docker network inspect: actual members, Internal, aliases
                      │
                      ▼
5. docker container inspect: NetworkSettings.Networks
                      │
                      ▼
6. DNS lookup from the exact source container
                      │
                      ▼
7. TCP/HTTP to the exact hostname and container port
                      │
                      ▼
8. Authentication, SQL/application semantics, and health
                      │
                      ▼
9. Fix the right layer and retest—do not put everything on one network
~~~

This distinguishes **network attachment errors**, **listener/port errors**, **application errors**, and **database errors** instead of randomly editing YAML in multiple places and obscuring the root cause.

## 16. CI: Verifying Topology as a Contract

An integration test pipeline can verify not only that the API returns 200, but also that **services are not attached to the wrong networks**.

### 16.1. What to Fix in CI

- Docker context/Engine and Compose plugin version.
- Unique project name per job.
- Tested image tags/digests.
- `compose.yaml` and `-f` file ordering if CI overrides exist.
- Interpolated variables like `WEB_PORT`; avoid static host ports on shared runners.
- Secret files provided to the DB and runner file permissions.
- Readiness checks with timeouts, plus logs/inspect on failure.
- Cleanup policies that do not delete another job's volumes.

### 16.2. Test Procedure

1. Start the CI project with a dedicated name, e.g. `-p net_ci_42`.
2. Run `config --quiet`, then `up -d --wait` if the CLI supports it.
3. Run `edge-probe`: succeeds reaching `proxy`; no direct path to `db` within network scope.
4. Run `app-probe`: succeeds calling `api`; no direct service path to `db`.
5. Run `data-probe`: succeeds TCP to `db` and HTTP to `api`; no direct service path to `proxy`.
6. Run SQL integration tests or query markers if the application holds state.
7. On failure, save redacted output from `ps`, `logs`, and network/container `inspect`.
8. Tear down the project in CI's `finally`/`always` step.

### 16.3. Example Commands with Dedicated Project Name

~~~bash
docker compose -p net_ci_42 config --quiet
docker compose -p net_ci_42 up -d --build --wait
docker compose -p net_ci_42 --profile probe run --rm --no-deps edge-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy/live',timeout=5).status)"
docker compose -p net_ci_42 --profile probe run --rm --no-deps data-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); s.close(); print('DB TCP OK')"
docker compose -p net_ci_42 down
~~~

This is a pattern for runners whose Compose plugin supports `--wait`. Real CI also needs negative tests, exit code tracking, deadlines, and guaranteed cleanup on failure. The trailing commands are **not** a complete CI script if the runner aborts as soon as one command exits non-zero.

### 16.4. Host Ports Are a Shared Engine Resource

Even if two jobs use different `-p` names, if both declare:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

they still compete for port 8088 on the same host. Options:

- Pass a distinct `WEB_PORT` per job.
- Use a CI Compose override that publishes no host port and runs client tests inside the network.
- Use an isolated runner/Engine per job.

**Project names do not isolate host TCP ports.**

## 17. Network Separation Review Checklist

| Question | Pass criteria |
| --- | --- |
| Is there a client → proxy → API → DB diagram? | Call paths match each tier's role |
| Which service is the sole public entry? | Only the gateway/ingress that truly needs a host port |
| Does `proxy` need the data network? | **No** in this design |
| Does `api` need the edge network? | **No**, `proxy` serves as the HTTP bridge |
| Is `db` on edge or app networks? | **No**, data network only |
| Do `api` and `db` share a network? | Yes, `data_net` |
| Do `proxy` and `api` share a network? | Yes, `app_net` |
| Where is `internal: true` set? | Based on actual egress and isolation needs, not guesswork |
| Are multi-homed containers understood? | Aware `api` spans two networks and `data_net` peers can call `api` |
| Are untrusted services kept out of `data_net`? | Avoid extra attachments |
| Do API/DB accidentally publish host ports? | No |
| Is host loopback binding right for local dev? | Yes, without mistaking it for complete security |
| Is Docker service DNS used instead of hardcoded IPs? | `api`, `db` rather than container IPs |
| Does the API listen on the right container interface? | `0.0.0.0:8000` |
| Were DNS/TCP tested from each zone? | Positive and negative tests across all three probes per model |
| Are secrets scoped to the right services? | `db_password` only on `db` in this lab |
| Is the DB data mount on the right target? | `pg_data:/var/lib/postgresql/data` for PostgreSQL 17 |
| Do healthchecks test the right conditions? | `pg_isready`, API ready, SQL tests if needed |
| Are backups/restores planned beyond volumes? | Planned when data is important |
| Does CI isolate projects/ports/secrets? | Yes, with scoped cleanup |
| Need deeper traffic-direction control? | Use firewalls/policies/auth, not just `internal` |

## 18. Self-Check Questions and Exercises

**Exercise 1 — Topology.** Given `proxy`, `api`, and `db`, sketch the three zones `edge`, `app_net`, and `data_net`. Which zones should each service join to support client → proxy → API → DB without unnecessary connections?

**Exercise 2 — `ports` vs `expose`.** Explain why `expose: ["5432"]` neither publishes PostgreSQL to the host nor acts as a firewall between containers on `data_net`. In the lab, which service uses `ports` and why?

**Exercise 3 — Bind interface.** The API listens only on `127.0.0.1:8000` inside its container. Can Nginx on `app_net` connect to `api:8000`? What must be fixed?

**Exercise 4 — DNS.** Why can `edge-probe` call `proxy`, yet does not resolve `db` via Docker service DNS? Why is a failed short-name lookup not absolute security proof?

**Exercise 5 — Multi-homed API.** `api` joins both `app_net` and `data_net`. Can `data-probe` call `api:8000`? What does this demonstrate about traffic direction on user-defined bridge networks?

**Exercise 6 — Internal network.** Does `data_net.internal: true` block all egress from a container that is also attached to another network? Give a counterexample.

**Exercise 7 — Lab.** Create the files from Section 7, run `docker compose config --quiet` and `up -d`. Test `127.0.0.1:8088` on the host, then explain why `127.0.0.1:8000` is not a published API port in the sample configuration.

**Exercise 8 — Positive probes.** Use `edge-probe` to call `proxy/live`, `app-probe` to call `api:8000/ready`, and `data-probe` to open TCP to `db:5432`. Identify the network and container port for each test.

**Exercise 9 — Negative probes.** Try resolving `db` from edge/app probes and `proxy` from `data-probe`. If a DNS lookup unexpectedly succeeds, what checks must you run before concluding the two networks are bridged?

**Exercise 10 — Network inspect.** Use `docker network inspect` and `docker container inspect .NetworkSettings.Networks` to record memberships for proxy/API/DB. Why shouldn't container IPs be hardcoded into Nginx or the API?

**Exercise 11 — Over-networked service.** A teammate adds `data_net` to `proxy` to "debug the DB." Why does this weaken separation? Propose how to test the DB separately using an appropriately authorized probe.

**Exercise 12 — 502 error.** Nginx returns 502 after recreating the API. Distinguish among API not ready, wrong upstream port, and DNS caching. Which part does the lab's Nginx config address?

**Exercise 13 — Dependency outage.** Stop PostgreSQL in the lab and observe `/live` and `/ready`. Why can the API stay alive even when readiness fails? Does `depends_on` reconnect the DB for the API?

**Exercise 14 — Persistence.** Write a SQL marker, recreate the DB, inspect the volume, and query again. Why are network segmentation and volume persistence independent checks?

**Exercise 15 — Security.** If the API is exploited and has access to `db:5432`, does keeping the DB off `edge` suffice to protect data? List DB role, auth, input validation, and monitoring controls.

**Exercise 16 — External network.** A team wants multiple Compose projects to share an external `data_net`. Analyze the impact on membership, DNS, and the set of peers able to reach the DB; when should this design be rejected?

**Exercise 17 — CI.** Design a test pipeline with a dedicated project name, verifying DNS/HTTP/TCP per tier, timeouts, logs, and cleanup. Why can different projects still collide on host port 8088?

**Exercise 18 — Choosing tier count.** When are two networks (`frontend/backend`) sufficient, and when do three networks (`edge/app/data`) express boundaries better? Which security controls remain necessary regardless of network count?

**Completion criteria:** You can diagram a three-tier topology, declare `networks` with minimal membership, identify who gets host `ports`, prove positive and negative DNS/HTTP/TCP paths with probes, inspect actual network membership, and never confuse `internal: true` with firewalls or authorization.

## Conclusion

In a multi-tier Docker Compose application, **networks should reflect actual communication paths**: the gateway receives HTTP from the host, the API handles business logic, and the database sits solely on the data zone. With `edge` → `app_net` → `data_net`, `proxy` joins edge/app, `api` joins app/data, `db` joins data only, and only `proxy` publishes a host port. `internal: true` helps isolate networks according to Engine mechanics, but **does not replace firewalls, TLS, auth, or fine-grained peer policies**. Multi-homed containers can communicate over every network they join, so never assume unidirectional traffic. The reliable way to verify is to **read the Compose model, inspect membership, and test DNS/HTTP/TCP from each network**, then check secrets, healthchecks, SQL, and named volumes. Doing so makes multi-container dev or CI stacks reproducible, clear in their boundaries, and straightforward to troubleshoot.

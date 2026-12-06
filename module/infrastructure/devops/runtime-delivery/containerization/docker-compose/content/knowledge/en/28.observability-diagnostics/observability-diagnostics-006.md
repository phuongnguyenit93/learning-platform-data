# Troubleshooting Port Conflicts, Wrong Bind Addresses, and DNS Resolution Failures in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Observability and Diagnostics  
> **Lesson:** Troubleshooting Port Conflicts, Wrong Bind Addresses, and DNS Resolution Failures

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish three failure classes often lumped together as "cannot connect": **host port already in use**, **process binding the wrong interface inside the container**, and **Docker DNS failing to resolve a service name**.
2. Read `ports: "127.0.0.1:8088:80"` accurately, distinguish **host IP/host port** from **container IP/container port**, and understand why `expose` does not publish ports.
3. Identify who holds a host port using `docker compose ps`, `docker ps`, `docker compose port`, and host listener tools on Linux, macOS, or Windows.
4. Explain why an app binding `127.0.0.1` **inside a container** can pass internal healthchecks yet still return `Connection refused` to another container; know when to bind `0.0.0.0`.
5. Use Docker service names like `api` and `db` on a **shared network**, avoiding misusing `localhost`, host published ports, or dynamic container IPs.
6. Inspect the Compose model, network membership, health status, and logs in **evidence order** before editing configurations.
7. Stand up a stack with an Nginx gateway, Python API, PostgreSQL, named volume, secret, healthchecks, and probe containers attached only to their designated networks.
8. **Intentionally reproduce and fix** three failures: another service occupying port 8088, the API binding loopback inside its container, and the API using a wrong database hostname.
9. Distinguish `running`, `healthy`, DNS lookup, TCP connect, HTTP response, and SQL readiness; understand why one passing signal does not replace the others.
10. Build runbooks and smoke tests with bounded timeouts, proper exit codes, and secret-free diagnostic output for both developer laptops and CI.

## 1. Mental Model: Which Layers Does a Connection Cross?

When a user calls:

~~~text
http://127.0.0.1:8088/ready
~~~

in the Docker Compose lab, the request traverses several layers:

~~~mermaid
flowchart LR
  H["HTTP client on host"] -->|"127.0.0.1:8088"| P["Published port<br/>Docker Engine"]
  P -->|"proxy:80"| N["Nginx proxy"]
  N -->|"Docker DNS: api<br/>TCP api:8000"| A["Python API"]
  A -->|"Docker DNS: db<br/>TCP db:5432"| D["PostgreSQL"]
~~~

A failure at the start of the path can have its **root cause at any layer**. For example:

- Host cannot connect to `127.0.0.1:8088`: proxy may not be running, port is not published, wrong Docker context, or wrong host IP.
- Host receives **HTTP 502** from Nginx: the host port **is working**, yet the proxy cannot reach the configured upstream API.
- Nginx logs `Connection refused` when dialing the API address: the API may be binding only `127.0.0.1` inside its container.
- API returns **HTTP 503 `/ready`**: the API is alive but cannot open a TCP connection to the DB.
- API logs `Name or service not known`/`gaierror`: most likely hostname `db` does not resolve on the current network or the name has a typo.

### First Rule of Diagnostics

> **Measure from the caller's exact vantage point, check one layer at a time, and preserve evidence before changing anything.**

Do not edit `ports`, `networks`, `healthcheck`, and `depends_on` all at once just because you see "connection failed." Change one variable at a time so you know which fix actually resolved the issue.

## 2. The Most Frequently Confused Names and Ports

Typical configuration:

~~~yaml
services:
  proxy:
    ports:
      - "127.0.0.1:8088:80"

  api:
    expose:
      - "8000"

  db:
    expose:
      - "5432"
~~~

Three distinct addressing layers:

| Call Path | Who Initiates? | Appropriate Address | Notes |
| --- | --- | --- | --- |
| Host → gateway | Browser/curl on the Docker Desktop machine or Engine host | `127.0.0.1:8088` | Depends on host binding and Docker context |
| Proxy → API | Nginx container | `api:8000` | Uses Docker DNS and **container port** |
| API → DB | API container | `db:5432` | No need to publish DB to the host |
| API → itself | Process inside the API container | `127.0.0.1:8000` | This is **the API container's loopback** |
| Host → API directly | Process on the host | Absent in sample config | API declares no `ports` |
| DB → host `localhost` | Process inside the DB container | `127.0.0.1` is the DB container | Not the developer's machine |

### 2.1. Structure of `ports`

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

Read as:

~~~text
<HOST_IP>:<HOST_PORT>:<CONTAINER_PORT>
    127.0.0.1 : 8088 : 80
~~~

Docker Engine is instructed to publish port 80 of the proxy container on port 8088 of the host loopback IP. This is separate from Nginx listening on port 80 **inside the container**.

### 2.2. `expose` Is Neither a Firewall nor Port Publishing

~~~yaml
expose:
  - "8000"
~~~

`expose` primarily documents which port a service intends to offer to peers on the network. It does not open a host port, nor does it block containers on the same network from connecting whenever the app is listening.

A service can be reached by peers on the same Docker network even without `expose`, provided the listener and network/application policies allow it.

### 2.3. Host Loopback and Container Loopback Are Two Different Spaces

Compare:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

with Python:

~~~python
ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
~~~

In YAML, `127.0.0.1` is the **host binding of the published port**; in Python, `127.0.0.1` is the **interface the app listens on inside the API container**. They are not interchangeable.

## 3. Diagnosing Failure 1: Host Port Already in Use

### 3.1. Symptoms

When running:

~~~bash
docker compose up -d
~~~

Docker Engine may return an error similar to:

~~~text
Ports are not available: exposing port TCP 127.0.0.1:8088 ...
bind: address already in use
~~~

or:

~~~text
port is already allocated
~~~

Exact wording varies by Docker Engine/Desktop, OS, and version. The core meaning: **another listener/published port cannot bind the same endpoint that is already held**.

### 3.2. Port Collisions Happen on the Host, Not Inside Containers

Two containers can both listen on **container port 80** because each container has its own network namespace. On the same Docker Engine/host, however, two services cannot simultaneously publish **the same host IP, host port, and protocol** in conflict.

Example:

~~~yaml
services:
  frontend_a:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"

  frontend_b:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Trying to start both on the same host puts them in contention for `127.0.0.1:8088/TCP`. Fixes include publishing **only one gateway**, or assigning distinct host ports to independent environments.

### 3.3. Check via Docker First

~~~bash
docker context show
docker compose ps -a
docker ps --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'
~~~

Investigate:

- Is another container already publishing `8088`?
- Is a second Compose stack running on the same Engine?
- Is an old leftover service from an earlier run outside the current project?
- Is the CLI targeting the right Docker context/daemon?

If the current project's proxy is **already running**, inspect its actual binding:

~~~bash
docker compose port proxy 80
docker compose ps proxy
~~~

`docker compose port proxy 80` queries the published host endpoint for **container port 80**. If `proxy` has not been created or publishes no port, the command errors or returns nothing.

### 3.4. Do Not Check Only Host Processes

Docker Engine may implement port publishing using NAT/firewall rules or a userland proxy depending on platform and configuration. Consequently, host listener tools such as `ss`/`lsof`/`Get-NetTCPConnection` **are not the sole proof** of all Docker published ports.

Cross-check both:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose config
~~~

against the host listener checks in Section 15.

### 3.5. Choosing the Right Fix

| Cause | Sensible Fix | What to Avoid |
| --- | --- | --- |
| Another Compose project has a proxy using 8088 | Use another host port or stop **only that project** if permitted | Reckless `docker system prune -a` |
| A native host app uses 8088 | Pick another port for proxy or coordinate with the app owner | Killing unverified PIDs |
| An override file publishes the same port | `docker compose -f ... config`, fix the final model | Editing only the first file without checking merge |
| Stale `WEB_PORT` in shell/`.env` | Inspect interpolation and set the variable properly | Assuming the default is always 8088 |
| Two CI jobs with different projects share one host port | Omit host publishing in CI or allocate unique ports | Thinking `-p` isolates host TCP ports |
| Need multiple HTTP backends | Publish one reverse proxy and use container DNS | Publishing every replica on a fixed host port |

### 3.6. Changing the Host Port Without Changing the Container Port

In the lab:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8088}:80"
~~~

Bash/Zsh:

~~~bash
export WEB_PORT=18088
docker compose config --quiet
docker compose up -d --force-recreate proxy
curl -fsS http://127.0.0.1:18088/healthz
~~~

PowerShell:

~~~powershell
$env:WEB_PORT = "18088"
docker compose config --quiet
docker compose up -d --force-recreate proxy
Invoke-RestMethod http://127.0.0.1:18088/healthz
~~~

Nginx **still listens on port 80 inside the container**. Only the host port moved from 8088 to 18088.

After the lab, unset the variable if you do not want it affecting other commands.

Bash/Zsh:

~~~bash
unset WEB_PORT
~~~

PowerShell:

~~~powershell
Remove-Item Env:WEB_PORT -ErrorAction SilentlyContinue
~~~

Remember: if a port in `.env` or a CI variable source differs, verify the final model value with `docker compose config`.

## 4. Diagnosing Failure 2: Application Binding the Wrong Address

### 4.1. Two Completely Different Ways Python Binds

~~~python
# Listens only on loopback inside the API container.
ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
~~~

~~~python
# Listens on all IPv4 interfaces of the API container.
ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
~~~

A `proxy` container on the same Docker network reaches `api:8000` via the **API container's network address**, not via the API container's `127.0.0.1`.

When the API binds only loopback:

- `docker compose exec api ... http://127.0.0.1:8000/...` can **succeed**.
- A Docker healthcheck running inside the API container and calling `127.0.0.1:8000` can also report **healthy**.
- Yet `proxy → api:8000` gets **Connection refused**.
- Nginx may return 502 even while Compose reports the API healthy.

This is a vital lesson: **where a healthcheck runs determines what it actually proves**.

### 4.2. Recognizing It from Probe Results

| Probe | Result When API Binds Loopback Only | Hint |
| --- | --- | --- |
| From API itself: `127.0.0.1:8000/live` | Can return 200 | Server is running on loopback |
| From proxy/`front-probe`: `api:8000/live` | Connection refused/timeout | Not listening on the proper network interface |
| `docker compose ps api` | May show running/healthy | Not enough to conclude peers can reach it |
| `docker network inspect` | API still has network membership | Right network is insufficient if listener is wrong |
| Nginx logs | Upstream connect failed/502 | Failure on the proxy → API hop |

### 4.3. Fixing at the Right Layer

For a service that must accept requests from other containers, bind the appropriate container interface—typically:

~~~python
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
ThreadingHTTPServer((BIND_HOST, 8000), Handler).serve_forever()
~~~

`0.0.0.0` **does not automatically publish the API to the host**. Only published ports, drivers, and network policies control access from outside the container. Binding a specific container IP is possible, but container IPs can change on recreate and are unsuitable for hardcoding in a Compose lab.

### 4.4. Do Not "Fix" It by Publishing the API to the Host

If proxy cannot reach the API due to loopback binding, adding:

~~~yaml
ports:
  - "8000:8000"
~~~

does not fix the core issue. Docker still needs traffic routed to the proper container interface, and you also accidentally expose an unnecessary host port.

Instead, **fix the bind address in the application**, keep proxy/API on the same network, and test connectivity from the proxy itself or a probe on that shared network.

## 5. Diagnosing Failure 3: Docker Service Name Fails to Resolve

### 5.1. Service Name Is a Hostname Within the Appropriate Network Scope

~~~yaml
services:
  api:
    networks:
      - frontend
      - backend

  db:
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
~~~

API and DB share network `backend`, so API uses:

~~~text
DB_HOST=db
DB_PORT=5432
~~~

Do not use:

~~~text
DB_HOST=localhost
~~~

because `localhost` inside the API container refers to the API container itself, **not** the PostgreSQL container.

### 5.2. Docker DNS Differs from Host DNS

On user-defined networks, Docker Engine provides embedded DNS for containers, typically via `127.0.0.11` inside the container. It resolves service names and aliases for **the networks that container is attached to**.

Therefore:

- A process on the host does not automatically resolve `db` just because a Compose service is named `db`.
- A container attached only to `frontend` does not resolve service `db` attached only to `backend`.
- Containers in another network or project may not see service `api` unless sharing an appropriate network.
- Switching Docker context or Compose project name can point you at an **entirely different environment**.
- With `network_mode: host`/`none`, assumptions about user-defined Compose networks and service DNS must be re-evaluated.

### 5.3. DNS Verification Order

1. Check the **actual service names** with `docker compose config --services`.
2. Check whether caller and target share a **common network** via `docker compose config`.
3. Verify containers are actually attached to that network via `docker network inspect` and `docker inspect .NetworkSettings.Networks`.
4. From the **failing container**, query the resolver (`socket.getaddrinfo`, `getent hosts`, or `nslookup` if present in the image).
5. If DNS returns an IP, test TCP to the exact **container port**, then HTTP/SQL at the protocol layer.
6. If TCP succeeds yet HTTP returns 401/503 or SQL authentication fails, **stop blaming DNS**.
7. If DNS lookup returns an unexpected IP, inspect search domains, external DNS, and aliases; a short name might be resolved outside Docker scope.

### 5.4. Hardcoding Container IPs Is a Brittle Shortcut

A container's IP can change upon recreation. Do not hardcode:

~~~text
DB_HOST=172.20.0.5
~~~

to bypass DNS errors unless you explicitly designed static IP allocation with clear justification and testing. For normal Compose applications, prefer service name `db` and verify network membership.

### 5.5. Successful DNS Does Not Prove the Application Can Serve

~~~text
getaddrinfo("db") succeeds
        │
        ▼
TCP to db:5432 succeeds?
        │
        ▼
PostgreSQL accepts authentication?
        │
        ▼
SQL query/migration/schema valid?
~~~

Similarly for HTTP:

~~~text
getaddrinfo("api") succeeds
        │
        ▼
TCP to api:8000 succeeds?
        │
        ▼
GET /ready returns 200?
        │
        ▼
Business response/payload valid?
~~~

`Name or service not known`, `Connection refused`, `Connection timed out`, HTTP 502/503, and SQL `password authentication failed` belong to **different failure layers**.

## 6. Symptom Triage Table Before Touching YAML

| Symptom | First Suspect Layer | Immediate Question to Test |
| --- | --- | --- |
| `port is already allocated` on `up` | Host port publishing | Who already holds host IP:port? |
| Browser cannot open `127.0.0.1:8088` | Host endpoint/proxy | What do `docker compose port proxy 80` and `ps` report? |
| `curl 127.0.0.1:8088/healthz` 200, `/ready` 502 | Proxy → API | What upstream error do proxy logs show? |
| From API `localhost:8000` 200, from probe `api:8000` refused | API bind interface | Is app binding `127.0.0.1` or `0.0.0.0`? |
| `getaddrinfo("db")` fails from API | DNS/network/name | Does `DB_HOST` match service name? Shared `backend` network? |
| DNS `db` works yet TCP `db:5432` refused | Listener/readiness | Is DB initializing, dead, or listening on another port? |
| DB TCP works yet SQL query fails | Auth/schema | Password, role, database, migrations? |
| API healthy yet Nginx returns 502 | Overly local healthcheck or proxy issue | Can a probe on frontend reach `api:8000`? |
| Port 8088 works from host yet fails from other machines | Host loopback bind/firewall | Is it published only on `127.0.0.1`? |
| Compose runs on remote context, laptop `localhost` has nothing | Docker Engine/host location | Which host owns the published port? |
| Container name changed after recreate and app lost connection | Hardcoded IP/name | Does app use service name and reconnect? |
| Error appeared after `-f compose.override.yaml` | Merge/interpolation | Did the final model alter `ports` or `networks`? |

**Short workflow:** start from **where the request originates**, verify the **exact destination**, then test DNS → TCP → HTTP/SQL in order. If `up` itself fails on port binding, resolve the host port conflict before debugging API DNS.

## 7. Available Diagnostic Tools and Each Command's Role

### 7.1. Validate Configuration Before Startup

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config
~~~

`docker compose config` shows the model after Compose evaluates interpolation and file merges. It answers questions such as:

- Did the host port interpolate to 8088 or 18088?
- Did an override change `api`'s `BIND_HOST` or `DB_HOST`?
- Do `api` and `db` actually share a network?
- Did any service unintentionally publish a port?

**Limitation:** `config` does not run the app, nor does it prove image commands work, runtime networking functions, or DB is ready.

### 7.2. View Status, Logs, and Health

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 proxy api db
docker compose logs --follow --tail=30 api
~~~

Exit `logs --follow` with Ctrl+C once enough evidence is gathered. Timestamps correlate the startup sequence: DB initialization, API readiness, and proxy handling requests.

Retrieve exact IDs:

~~~bash
docker compose ps -q proxy
docker compose ps -q api
docker compose ps -q db
~~~

Then inspect using real IDs:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect API_CONTAINER_ID --format '{{json .NetworkSettings.Networks}}'
docker container inspect PROXY_CONTAINER_ID --format '{{json .NetworkSettings.Ports}}'
docker container inspect PROXY_CONTAINER_ID --format '{{json .HostConfig.PortBindings}}'
~~~

**Do not run literal `API_CONTAINER_ID`/`PROXY_CONTAINER_ID`**: replace them with IDs from `docker compose ps -q`.

### 7.3. Inspect Networks Without Guessing Names

~~~bash
docker network ls --filter "label=com.docker.compose.project=compose_diagnostics_lab"
~~~

Actual names are usually `compose_diagnostics_lab_frontend` and `compose_diagnostics_lab_backend` with the lab's project name. However, if `-p`, `COMPOSE_PROJECT_NAME`, or `networks.<key>.name` is used, names differ; **take names from real output**:

~~~bash
docker network inspect compose_diagnostics_lab_frontend
docker network inspect compose_diagnostics_lab_backend
~~~

Observe `Containers`, `Internal`, `Driver`, `IPAM`, and labels; Docker Desktop and remote Engines handle host paths differently.

### 7.4. Probe Tools Must Exist Inside the Image

Never assume minimal images include `curl`, `nslookup`, `ss`, or `netstat`. This lab uses a `python:3.12-alpine` container and **the Python standard library**:

~~~python
import socket
print(socket.getaddrinfo("api", 8000, type=socket.SOCK_STREAM))
~~~

~~~python
import socket
with socket.create_connection(("api", 8000), timeout=3):
    print("TCP OK")
~~~

~~~python
import urllib.request
print(urllib.request.urlopen("http://api:8000/live", timeout=3).status)
~~~

This lets you run probes from **the exact Docker network** without installing debug toolchains into production API/DB images.

## 8. Docker Compose Lab: Gateway, API, and PostgreSQL

The lab defines six services:

| Service | Network | Host Port | Role |
| --- | --- | --- | --- |
| `proxy` | `frontend` | `127.0.0.1:8088:80` by default | Nginx gateway and HTTP `/healthz` |
| `api` | `frontend` + `backend` | None | Python API, `/live`, `/ready`, `/` |
| `db` | `backend` only | None | PostgreSQL with volume, secret, and healthcheck |
| `front-probe` | `frontend` only | None | Checks DNS/TCP/HTTP on proxy/API side |
| `back-probe` | `backend` only | None | Checks DNS/TCP on API/DB side |
| `port-holder` | `frontend` | Intentionally uses 8088 like proxy | Reproduces host port conflict when invoked explicitly |

The two probes belong to profile `diag` and `port-holder` belongs to profile `incident`, so they **are not started by default `docker compose up -d`**.

### 8.1. Directory Structure

~~~text
compose-diagnostics-lab/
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

Bash/Zsh:

~~~bash
mkdir -p compose-diagnostics-lab/nginx compose-diagnostics-lab/api compose-diagnostics-lab/secrets
cd compose-diagnostics-lab
printf '%s' 'local-diagnostics-lab-only' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-diagnostics-lab\nginx | Out-Null
New-Item -ItemType Directory -Force compose-diagnostics-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-diagnostics-lab\secrets | Out-Null
Set-Location compose-diagnostics-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-diagnostics-lab-only",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore`:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

The password is for the local lab only; never commit real secrets or print sensitive environments into logs. The secret file must exist before Compose initializes `db`.

### 8.2. API Dockerfile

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

`EXPOSE 8000` is container port metadata and **does not publish a host port**. The API does not mount the DB secret because the lab demonstrates TCP readiness only; a real SQL app requires an appropriately scoped role credential and separate secret.

### 8.3. API Code Allowing Configurable Bind Address and DB Hostname to Inject Faults

`api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
INSTANCE = socket.gethostname()


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True, "reachable"
    except socket.gaierror:
        return False, "dns_lookup_failed"
    except ConnectionRefusedError:
        return False, "connection_refused"
    except TimeoutError:
        return False, "timeout"
    except OSError:
        return False, "connection_failed"


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"service": "api", "live": True, "instance": INSTANCE})
            return

        if self.path == "/ready":
            ok, reason = db_tcp_ready()
            self.respond(
                200 if ok else 503,
                {
                    "service": "api",
                    "ready": ok,
                    "dbStatus": reason,
                    "instance": INSTANCE,
                },
            )
            return

        if self.path == "/":
            self.respond(200, {"service": "api", "instance": INSTANCE})
            return

        self.respond(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting; bind={BIND_HOST}:8000; DB host={DB_HOST}",
        flush=True,
    )
    ThreadingHTTPServer((BIND_HOST, 8000), Handler).serve_forever()
~~~

Here:

- `BIND_HOST` controls which interface the HTTP server listens on **inside the API container**.
- `DB_HOST` controls which DB hostname the API attempts to connect to.
- `/ready` returns JSON `dbStatus` with basic categorized errors to distinguish DNS vs. TCP. **Never print passwords, connection strings, or sensitive data.**
- `/ready` only attempts TCP to PostgreSQL; it does not guarantee SQL login, permissions, or schema.
- `/live` can stay 200 even when DB is unreachable.
- `instance` helps tell when a container was recreated.

This is a minimal API for diagnostic learning, not a framework for production authentication or SQL.

### 8.4. Nginx Config Using Docker DNS

`nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /healthz {
        default_type text/plain;
        return 200 "proxy-ok\n";
    }

    location / {
        set $api_upstream "api:8000";
        proxy_pass http://$api_upstream;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Notes:

- `/healthz` confirms **Nginx is accepting HTTP**, not that API or DB is ready.
- `api:8000` is the service name and container port on network `frontend`.
- `resolver 127.0.0.11` uses Docker embedded DNS on user-defined networks. Placing the upstream hostname in a `proxy_pass` variable makes Nginx resolve it via the resolver at request time per Nginx behavior; cache TTL is kept short in the lab.
- `$api_upstream`, `$host`, and `$proxy_add_x_forwarded_for` are **Nginx variables inside the mounted file**, not Compose YAML interpolation variables.
- `nginx -t` checks syntax, not whether upstream is ready to handle requests.

### 8.5. Complete `compose.yaml`

~~~yaml
name: compose_diagnostics_lab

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
      - backend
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
    image: diagnostics-api:dev
    environment:
      BIND_HOST: "0.0.0.0"
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    expose:
      - "8000"
    networks:
      - frontend
      - backend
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
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  front-probe:
    profiles: ["diag"]
    image: python:3.12-alpine
    command: ["python", "-c", "print('run a diagnostic command')"]
    networks:
      - frontend

  back-probe:
    profiles: ["diag"]
    image: python:3.12-alpine
    command: ["python", "-c", "print('run a diagnostic command')"]
    networks:
      - backend

  port-holder:
    profiles: ["incident"]
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
    networks:
      - frontend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.6. Reading the Model by Role

| Component | What Was Chosen? | Do Not Confuse With |
| --- | --- | --- |
| `proxy.ports` | Publishes 8088 on host loopback | Not the API's bind address |
| `proxy.networks` | `frontend` only | Proxy needs no `backend` DB access |
| `api.networks` | `frontend` + `backend` | API can call peers on both networks |
| `api.expose` | Metadata `8000` | Does not publish a host port |
| `api.BIND_HOST` | Binds `0.0.0.0` inside container | Does not make host see `8000` |
| `api.DB_HOST` | Docker DNS name `db` | Not `localhost` |
| `db.networks` | `backend` only | `front-probe` has no direct path to DB |
| `db.volumes` | Named volume `pg_data` | Not a port/DNS workaround |
| `db.secrets` | Password file for PostgreSQL | Never log credentials |
| `front-probe` / `back-probe` | Per-network probes | Do not run by default |
| `port-holder` | Deliberately contends for 8088 when invoked | Do not run alongside core outside incident lab |

`backend.internal: true` helps isolate the network per Docker Engine/driver capabilities, yet **it is not a per-service firewall between containers on `backend`**. The dual-homed API can bridge at the application layer; it is not automatically an IP router.

## 9. Start the Standard Lab and Establish a Baseline

### 9.1. Check the Environment

Make sure your terminal is inside `compose-diagnostics-lab`. Clear any leftover `COMPOSE_PROFILES` from prior sessions:

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
unset WEB_PORT
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
Remove-Item Env:WEB_PORT -ErrorAction SilentlyContinue
~~~

If port 8088 on the host is already occupied by another process, pick a free port and set `WEB_PORT` **before** running; never stop unrelated services just to finish the lab.

Check:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config
~~~

### 9.2. Build API and Start/Wait

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90
docker compose ps -a
~~~

`--wait` and `--wait-timeout` require a supporting Docker Compose plugin. Otherwise, run `docker compose up -d` and poll `ps`/health in a bounded loop.

Expected core services:

- `db` healthy after `initdb`.
- `api` healthy as `/ready` TCP check to DB succeeds.
- `proxy` healthy via `/healthz`.
- None of `front-probe`, `back-probe`, or `port-holder` started by default `up -d`.

### 9.3. Test HTTP from Host

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/healthz
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/healthz
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

`/ready` response when DB TCP is reachable:

~~~json
{
  "service": "api",
  "ready": true,
  "dbStatus": "reachable",
  "instance": "<container-hostname>"
}
~~~

`instance` varies per container. Host port 8088 terminates on `proxy`; the API actually listens on port 8000 inside the Docker network.

### 9.4. Record the Baseline State

~~~bash
docker compose port proxy 80
docker compose ps -a
docker compose logs --timestamps --tail=60 proxy api db
~~~

Record **non-sensitive** baseline info: Docker context, Compose version, host port, container IDs, health state, and network memberships. This serves as your reference before injecting faults.

## 10. Fault Lab A — Another Service Occupies Port 8088

**Precondition:** Standard stack is running and `proxy` publishes `127.0.0.1:8088:80`. If `WEB_PORT` was changed, the lab uses that interpolated port rather than 8088.

### 10.1. Intentionally Start a Competing Service on the Host Port

~~~bash
docker compose --profile incident up -d port-holder
~~~

`port-holder` is another Nginx container with the **same published port configuration as `proxy`**. Docker Engine normally refuses to start it because the host endpoint is already occupied.

Expect an error like:

~~~text
bind: address already in use
~~~

or:

~~~text
port is already allocated
~~~

This port error **has nothing to do with PostgreSQL, Docker DNS, or the Python API code**.

### 10.2. Check Who Owns the Endpoint

~~~bash
docker compose ps -a
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose port proxy 80
docker compose --profile incident ps -a port-holder
~~~

Compare:

- The existing `proxy` keeps running and serving on port 8088.
- `port-holder` may be in `created`/`exited` state or failed creation.
- Both containers could happily use container port 80 internally; **the collision is on host port 8088**.

### 10.3. Clean Up Only the Offending Service, Not the Whole Project

~~~bash
docker compose --profile incident rm -sf port-holder
docker compose ps -a
~~~

`rm -sf` targets **only the `port-holder` service in the lab project** and force-stops/removes it if present. Never use `down -v` or daemon-wide pruning to resolve a port conflict, as that could impact the PostgreSQL named volume or unrelated containers.

### 10.4. Verify

~~~bash
docker compose port proxy 80
curl -fsS http://127.0.0.1:8088/healthz
~~~

If the lab used a custom `WEB_PORT`, update the URL accordingly.

**Lesson:** When the Engine reports a bind conflict, identify the **host IP:port** and the container/process holding it. Never claim "Docker networking broke" before resolving the collision source.

## 11. Fault Lab B — API Binds `127.0.0.1` Inside the Container

This failure is deceptive because the API **can stay healthy** even though Nginx cannot reach it.

### 11.1. Create Override File `compose.bad-bind.yaml`

~~~yaml
services:
  api:
    environment:
      BIND_HOST: "127.0.0.1"
~~~

This override changes only `environment.BIND_HOST` on `api`. Via Compose merging, `DB_HOST`/`DB_PORT` and network/healthcheck from the base file remain intact.

### 11.2. Recreate Only `api` with the Faulty Config

~~~bash
docker compose -f compose.yaml -f compose.bad-bind.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-bind.yaml \
  up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-bind.yaml ps -a
~~~

PowerShell does not use `\` line continuations. Run on one line:

~~~powershell
docker compose -f compose.yaml -f compose.bad-bind.yaml up -d --force-recreate api
~~~

Read logs:

~~~bash
docker compose logs --timestamps --tail=60 api proxy
~~~

You will see the API log `bind=127.0.0.1:8000` per the demo code.

### 11.3. Probe from Inside the API Itself: Still Returns 200

~~~bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live',timeout=2).status)"
~~~

The API healthcheck also uses container loopback `127.0.0.1:8000/ready`, so as long as DB is healthy, API continues reporting **healthy**.

### 11.4. Probe from `front-probe`: Testing the Peer Network Path

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live',timeout=3).status)"
~~~

When the API binds only loopback, connections from `front-probe` to the API's Docker network IP **fail**, typically with `Connection refused`.

This is an **intentional negative test**; a non-zero exit code here is the expected lesson outcome, not a reason to delete volumes.

### 11.5. Probe from Host Through Nginx

~~~bash
curl -i http://127.0.0.1:8088/live
docker compose logs --timestamps --tail=70 proxy
~~~

Nginx returns HTTP 502 and logs an upstream connection error. Proxy's own `/healthz` still returns 200 because it **does not call the API**.

### 11.6. Analyzing the Four Signals

| Signal | Observed | Conclusion |
| --- | --- | --- |
| API process running | Yes | PID 1 is alive |
| API local healthcheck | Healthy | Loopback API works and DB TCP is reachable |
| `front-probe` calling `api:8000` | Refused | Listener is not open on the Docker network interface |
| Host through proxy `/live` | 502 | Gateway cannot connect to upstream |

This explains why **probing from the same network as real clients** matters far more than trusting `docker compose ps` alone.

### 11.7. Restore the Working Configuration

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live',timeout=3).status)"
curl -fsS http://127.0.0.1:8088/live
~~~

Once `BIND_HOST=0.0.0.0` is restored, the frontend probe succeeds again. If it still fails, inspect the Nginx resolver, app logs, and actual network membership rather than blindly increasing retries.

## 12. Fault Lab C — API Cannot Resolve the PostgreSQL Hostname

### 12.1. Create `compose.bad-dns.yaml`

~~~yaml
services:
  api:
    environment:
      DB_HOST: database_typo
~~~

In the base Compose file, the real service is `db`. In this faulty override, the API tries to reach `database_typo:5432`.

### 12.2. Recreate API with the Wrong Hostname

~~~bash
docker compose -f compose.yaml -f compose.bad-dns.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-dns.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-dns.yaml ps -a
~~~

The API process still runs and `/live` returns 200. However, `/ready` performs a DNS lookup for `database_typo`, fails, and returns HTTP 503 with `dbStatus="dns_lookup_failed"`.

After repeated healthcheck cycles, API transitions to `unhealthy`. This is an **application configuration / Docker DNS name** error, not a host port issue.

### 12.3. Observe the Difference Between `live` and `ready` in the API

~~~bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live',timeout=2).status)"
~~~

`/live` returns 200.

To see the HTTP 503 body without confusing it with a Python client exception, run:

~~~bash
docker compose exec -T api python -c "import urllib.request,urllib.error; url='http://127.0.0.1:8000/ready'; exec('try:\\n r=urllib.request.urlopen(url,timeout=2); print(r.status,r.read().decode())\\nexcept urllib.error.HTTPError as e:\\n print(e.code,e.read().decode())')"
~~~

If OS shell/Python escaping makes that one-liner awkward, simply call from the host:

~~~bash
curl -i http://127.0.0.1:8088/ready
~~~

as long as Nginx is running and can reach the API. HTTP 503 from the API carries `dbStatus="dns_lookup_failed"`, distinct from HTTP 502 when Nginx cannot reach the API at all.

### 12.4. Test DNS from API Using the Python Standard Library

~~~bash
docker compose exec -T api python -c "import os,socket; h=os.environ['DB_HOST']; print('host=',h); print(socket.getaddrinfo(h,5432,type=socket.SOCK_STREAM))"
~~~

Expect `socket.gaierror` for the typo name.

To test the **right** name:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

Expect the DB's Docker network IP address. This separates a **wrong `DB_HOST` variable** from **missing network membership**.

### 12.5. Compare Two Probes on Two Different Networks

A probe on `backend` has network visibility to DB:

~~~bash
docker compose --profile diag run --rm --no-deps back-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('BACKEND DB TCP OK'); s.close()"
~~~

A probe only on `frontend` **has no direct Docker service path to DB**:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

In the normal lab, the last lookup fails DNS. Because short names can occasionally be resolved by external resolvers, check network membership and returned IPs if results look surprising. Never treat a negative DNS lookup as a **security boundary**.

### 12.6. Restore the Right Name

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
curl -fsS http://127.0.0.1:8088/ready
~~~

Expect `ready=true`, `dbStatus="reachable"`. Never attach `backend` to `proxy` or publish DB `5432:5432` just to work around a `DB_HOST` typo.

### 12.7. What If the DB Truly Isn't Healthy Yet?

A different failure manifests as `connection_refused` or `timeout` when `db` resolves yet the database has not opened its listener.

Check:

~~~bash
docker compose ps -a db
docker compose logs --timestamps --tail=120 db
~~~

If database initialization is still underway, wait per a bounded healthcheck deadline. If logs show secret, data-directory, or SQL init failures, fix the root cause instead of renaming services or increasing timeouts indefinitely.

## 13. Other DNS Failures Caused by Network Membership or Project Scope

### 13.1. Not Sharing a Network Is a Common Cause

If a service attaches only to `frontend` and `db` attaches only to `backend`, `db` is outside internal Docker DNS scope for the frontend service in this Compose topology.

The solution is **not** attaching every service to every network. Ask:

- Does that service genuinely need to query the DB directly?
- If yes, add **only that service** to `backend` with least-privilege credentials.
- If no, keep it calling the API/gateway as designed.
- For testing, launch a temporary test client on `backend` instead of opening a DB host port.

### 13.2. Wrong Compose Project and Docker Context

Two separate projects can have services sharing the names `api` and `db` yet live on **separate default networks**. Running:

~~~bash
docker compose -p alpha up -d
docker compose -p beta up -d
~~~

does not let containers in `alpha` resolve `beta`'s services by DNS. Cross-project communication requires an explicit external/shared network with clear ownership, aliases, routing, and security.

When troubleshooting:

~~~bash
docker context show
docker compose ls
docker network ls
~~~

Verify the right project and Engine before blaming Docker DNS. Whenever `-p` is used, pass the **exact same `-p`** to `ps`/`logs`/`run`/`down` during investigation.

### 13.3. The Host Does Not Automatically Resolve Service Names

On the host, running:

~~~bash
curl http://api:8000/live
~~~

should not be expected to work merely because Compose created service `api`. Docker service DNS primarily serves **containers on user-defined networks**.

To test from the host in the lab, hit **proxy's published port**:

~~~bash
curl http://127.0.0.1:8088/live
~~~

To test the API directly by service name, use `front-probe` or another container on the `frontend` network.

### 13.4. `network_mode: host` and Docker Compose Service DNS

When a container uses host networking, network namespaces, port publishing, and service DNS behave differently than on user-defined Compose networks. Do not mix:

~~~yaml
network_mode: host
ports:
  - "8088:80"
~~~

expecting both to behave like a standard bridge network simultaneously.

Use host networking only with an explicit requirement and verified OS/Engine support; for multi-service Compose labs, **user-defined networks + service names** are cleaner and far more reproducible.

### 13.5. DNS Caching and Recreation

When the API or DB container is recreated, its IP can change. A proxy or app caching IPs too long continues dialing the stale endpoint after DNS updates.

Never hardcode IPs. If a long-lived service caches DNS, check TTL settings, reconnect logic, connection pooling, and upstream re-resolution in the client or proxy.

## 14. Why Can the Same Symptom Have Multiple Causes?

### 14.1. HTTP 502 Is Not Only Caused by DNS

Nginx can return 502 when:

- The upstream hostname fails DNS resolution at request time.
- The API has an IP yet no listener is open.
- The upstream closes the connection abruptly.
- The upstream returns malformed HTTP or closes before sending headers.
- The worker/API crashed or was OOM-killed.
- The proxy points to the wrong endpoint or port.

Read **timestamped Nginx error logs** before picking a fix.

### 14.2. Connection Refused Differs from Timeout

| Error | Usually Suggests | Do Not Jump to Concluding |
| --- | --- | --- |
| `Connection refused` | Target may be reachable yet nothing listens on IP:port, or actively rejected | "DNS is broken" |
| `Connection timed out` | Packets/route/firewall/target failed to answer in time, or service hung | "App isn't running" |
| `Name or service not known` | Resolver found no hostname in the active DNS scope | "Port is occupied" |
| HTTP 401/403 | App/proxy actively returned HTTP auth denial | "No TCP connectivity" |
| HTTP 502 | Gateway hit an error dialing/reading upstream | "Host port isn't published" |
| HTTP 503 | App/proxy reports service unavailable | "DNS is definitely down" |
| SQL authentication failed | DB received the request yet credentials/role failed | "Network is broken" |

This table offers **investigative hints**, not absolute laws; firewalls can send rejects, proxies can remap error codes, and client libraries phrase errors differently.

### 14.3. `healthy` Does Not Replace Checking from the Caller's Side

Docker healthchecks execute **inside the inspected service's container**. If the API healthcheck hits loopback, it does not test Nginx → API. If the proxy healthcheck only hits internal `/healthz`, it does not test API or DB.

To verify end-to-end:

~~~text
Host → proxy published port → API HTTP /ready → DB TCP
~~~

and to isolate networks:

~~~text
front-probe → api:8000
back-probe  → db:5432
~~~

Combining layers prevents false positives.

## 15. Host Tools for Linux, macOS, and Windows

These commands inspect **host port 8088**. They do not replace Docker port metadata, since Docker may use NAT or forwarding mechanisms that do not show up as standard host listener processes.

### 15.1. Linux

~~~bash
ss -ltnp '( sport = :8088 )'
~~~

If `ss` lacks permissions to show processes:

~~~bash
sudo ss -ltnp | grep ':8088'
~~~

Use `sudo` only when authorized and needed to identify PID/process. Even when `ss` shows no obvious process, still run:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
~~~

### 15.2. macOS

~~~bash
lsof -nP -iTCP:8088 -sTCP:LISTEN
~~~

On Docker Desktop, published ports may be managed by Desktop VM forwarding. The host process name shows only part of the path; also inspect `docker compose port proxy 80` and the Docker Desktop context.

### 15.3. Windows PowerShell

~~~powershell
Get-NetTCPConnection -LocalPort 8088 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

With an actual PID:

~~~powershell
Get-Process -Id 12345
~~~

`12345` is an example; **replace it with `OwningProcess` from real output**. You can also run:

~~~powershell
netstat -ano | findstr ":8088"
~~~

Note that Windows listening processes and Docker Desktop port forwarding can involve separate components; never kill an unfamiliar PID before identifying its owner.

### 15.4. `localhost`, IPv4, and IPv6

On some OSes/resolvers, `localhost` prefers `::1` (IPv6), whereas Compose publishes only on `127.0.0.1` (IPv4).

To avoid ambiguity during diagnostics, specify the IP explicitly:

~~~bash
curl -4 -v http://127.0.0.1:8088/healthz
~~~

When IPv6 is actually required, design host bindings and network/IP families accordingly. Never conclude an app is broken merely because `curl http://localhost:8088` chose IPv6 while the listener bound IPv4 only.

### 15.5. Remote Docker Context

If `docker context show` points to a remote Engine:

- `ports: "127.0.0.1:8088:80"` binds **on the Engine's host**, not on the loopback of the laptop running the CLI.
- Calling `http://127.0.0.1:8088` on your laptop will not see the service.
- Use an authorized remote-access method (such as controlled network access or an authorized tunnel/forward) rather than switching binds to every interface.
- Ensure secret sources and bind mounts reside on filesystems accessible to the Docker daemon per its runtime mechanism.

## 16. Logging, Health, and Incident Evidence

### 16.1. Minimal Evidence Collection

For an incident, record:

~~~text
Start time and failure time (with timezone)
Docker context and Compose plugin version
Compose project name, -f file list, and active profiles
Source container / destination hostname / destination port
Actual host binding and container/network memberships
Container status / ExitCode / health status
Timestamped proxy/API/DB logs
DNS / TCP / HTTP probe commands and exact results
Last change made, and outcome after rollback/fix
~~~

Never log secret values, raw auth headers, password connection strings, or full environment dumps.

### 16.2. Using Logs by Service and Time

~~~bash
docker compose logs --timestamps --tail=120 proxy api db
docker compose logs --timestamps --since 5m proxy api db
~~~

To follow live:

~~~bash
docker compose logs --follow --tail=40 proxy api
~~~

Once the error appears, stop following with Ctrl+C and compare request timestamps. An `"API started"` line does not prove Nginx successfully connected.

### 16.3. Health State Has Its Own Lifecycle

~~~bash
docker compose ps -q api
~~~

After obtaining the container ID:

~~~bash
docker inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker inspect API_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

- `State.Health.Log` keeps only recent probe results, not full history.
- `RestartCount` applies to the **current container**; recreating replaces the ID and does not reflect prior container generations.
- `unhealthy` does not automatically cause the Engine to restart the container.
- `ExitCode=137` alone does not prove OOM; verify `OOMKilled`, metrics, and Engine events when needed.

### 16.4. Bounding Log Growth in Lab/CI

Configure logging drivers and rotation when supported by the runtime, e.g.:

~~~yaml
services:
  api:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
~~~

This is an **optional example**, not a snippet to copy into every Compose file. Logging drivers vary in options and semantics; check Engine settings and infrastructure logging policies. Never ship logs containing credentials to a central store without redaction and access controls.

## 17. Safely Reproducing Failures in CI

### 17.1. CI Must Test the Real Network Path, Not Just `up -d`

Basic workflow:

1. Pick a Docker context and a Compose project name **unique per job**.
2. Provision the secret file on the runner per policy.
3. Validate `docker compose config --quiet` with the exact files/overrides.
4. Build and run `up -d --wait --wait-timeout ...` for a healthy baseline.
5. Run **`front-probe`** calling API via service DNS.
6. Run **`back-probe`** checking DB TCP; optionally add a SQL auth check.
7. Send HTTP through the proxy from a client container or a dedicated host port.
8. Trigger the fault in an isolated test job; record stdout/stderr and exit codes.
9. Collect logs and inspect metadata on failure without leaking secrets.
10. Clean up the exact project, avoiding `down -v` if volumes hold data to preserve.

### 17.2. Avoiding Host Port Conflicts Across CI Jobs

Even when every job passes a distinct `-p`, two jobs publishing `127.0.0.1:8088` on one Docker Engine will collide.

A CI override file can **remove host publishing** from `proxy` using version-supported Compose tags, or define a dedicated CI model without `ports`. Never assume `-p` isolates the host TCP namespace.

For simple labs, assign a unique host port per job:

~~~bash
export WEB_PORT=18088
docker compose -p diagnostics_ci_42 up -d --wait --wait-timeout 90
~~~

On multi-job runners, port 18088 must also be allocated **collision-free in practice**; nothing guarantees it is always free.

Alternatively, have a test client on `frontend` call `http://proxy:80` directly, **needing no host port at all**. This is usually the cleanest approach to isolate integration CI runs.

### 17.3. End-to-End Tests from Probe Containers

Once the standard stack is running:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy:80/ready',timeout=5).status)"
~~~

Check the API directly:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/ready',timeout=5).status)"
~~~

Check DB TCP:

~~~bash
docker compose --profile diag run --rm --no-deps back-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); s.close(); print('DB TCP OK')"
~~~

Each command exits non-zero on exception, which pipelines can treat as a test failure. Never append `|| true` to a test assertion and report the pipeline green.

### 17.4. Waiting on the Right Condition with a Deadline

~~~bash
docker compose up -d --wait --wait-timeout 90
~~~

`--wait` checks service running/healthy status per healthchecks; **it does not verify requests from client networks**. Thus an end-to-end check from `front-probe` is still necessary to catch loopback-bind bugs.

If the CLI lacks `--wait`, poll with an explicit deadline:

~~~bash
deadline=$((SECONDS + 60))
until docker compose --profile diag run --rm --no-deps front-probe \
  python -c "import urllib.request; urllib.request.urlopen('http://proxy/ready',timeout=3)" \
  >/dev/null 2>&1
do
  if (( SECONDS >= deadline )); then
    docker compose ps -a
    docker compose logs --timestamps --tail=80 proxy api db
    echo "ERROR: end-to-end readiness deadline exceeded" >&2
    exit 1
  fi
  sleep 2
done
echo "PASS: end-to-end ready"
~~~

This uses Bash syntax with `SECONDS`. Running `docker compose run --rm` repeatedly creates and removes probe containers, adding overhead; large CI suites can use a longer-lived probe or hit an endpoint from a running container while keeping strict deadlines and exit codes.

### 17.5. Cleanup Without Accidentally Wiping the DB

~~~bash
docker compose down
~~~

Removes project-managed containers and networks by default while **preserving named volumes**. By contrast:

~~~bash
docker compose down -v
~~~

can delete the PostgreSQL named volume. Use it only for fresh/ephemeral CI projects with verified ownership. Never use it to troubleshoot DNS or occupied-port errors.

In real pipelines, place diagnostics + cleanup inside `finally`/`always`/trap blocks so they still execute when a smoke test exits non-zero.

## 18. Security: Proper Diagnostics Never Mean Widening Access

### 18.1. Do Not "Fix" It with `ports: ["5432:5432"]`

The database is meant to be called by the API on the `backend` Docker network, needing no host port. When the API fails to resolve `db`, fix the name or network as designed. Publishing 5432 to the host opens another attack surface without fixing container-to-container DNS.

### 18.2. `127.0.0.1` on the Host Helps, Yet Does Not Replace Authentication

Loopback host publishing can reduce exposure to external networks depending on Engine/network setup. Still:

- Other processes on the same host can connect.
- Different Docker Engines/network modes have routing/NAT behaviors that must be verified.
- A tunnel, proxy, or port forward can still route traffic to that port.
- Sensitive endpoints still require application authentication and appropriate host/network policies.

### 18.3. Do Not Attach All Services to One Network Just to Silence Errors

If `proxy` cannot resolve `db` because by design `proxy` **never talks to the database**, adding `backend` to `proxy` grants unnecessary connectivity.

Instead, verify the dependency graph:

~~~text
Client → proxy → API → DB
~~~

Only API needs `backend`, and DB lives only on `backend`. Segmentation narrows the set of peers able to connect directly, though it **does not replace per-service firewalls** or SQL privileges.

### 18.4. Never Debug with Unnecessary High Privileges

Never use `privileged: true`, mount the Docker socket, or run `chmod -R 777` to solve a hostname or port error. Those broaden privileges far beyond the problem under investigation.

If a minimal container lacks tools, use a **temporary probe container** on the target network. Do not bloat production images with debug binaries.

### 18.5. Avoid Leaking Sensitive Data in Logs

When collecting incident data, filter out:

- Database passwords, API tokens, connection strings.
- HTTP Authorization/Cookie headers.
- Full `docker inspect` output that may expose environments or host mount paths.
- SQL queries containing personal data.
- Private host filesystem paths when sharing outside the operations team.

Record **probe status/results**, not secret values.

## 19. One-Page Runbooks for the Three Failure Groups

### 19.1. If `docker compose up` Reports Port Occupied

~~~text
A1. Record exact host IP:port/protocol from the error message.
A2. docker context show + docker compose config.
A3. docker ps --format to locate Docker published ports.
A4. Run ss/lsof/Get-NetTCPConnection to check host processes.
A5. Identify owner; change WEB_PORT or stop only the conflicting process/project.
A6. docker compose up -d --force-recreate proxy.
A7. docker compose port proxy 80 + HTTP /healthz from host.
~~~

Never run `down -v`, `prune`, or kill unverified PIDs.

### 19.2. If Nginx Returns 502 While API Is Healthy

~~~text
B1. curl /healthz on proxy and /live through proxy.
B2. Read timestamped Nginx error logs.
B3. From API: does localhost:8000/live work?
B4. From front-probe: does api:8000/live work?
B5. docker inspect NetworkSettings.Networks on proxy and API.
B6. Check API's actual BIND_HOST/listener.
B7. If app binds loopback, fix to appropriate container interface.
B8. Recreate API; retest from front-probe and through proxy.
~~~

A passing loopback healthcheck **does not rule out** a bad bind address.

### 19.3. If API Cannot Resolve DB Name

~~~text
C1. Read exact DNS error and live DB_HOST value.
C2. docker compose config --services; is db spelled right?
C3. Inspect frontend/backend network membership.
C4. From API: socket.getaddrinfo(DB_HOST,5432).
C5. Test socket.getaddrinfo('db',5432).
C6. From back-probe: TCP db:5432.
C7. If DNS works yet TCP fails: inspect DB health/listener.
C8. If TCP works yet SQL fails: inspect credentials/schema.
C9. Fix name/network properly, recreate, and verify /ready.
~~~

### 19.4. Final Evidence Matrix

| Check | Port Occupied | API Loopback Bind | Wrong DB Hostname |
| --- | --- | --- | --- |
| Engine starts `port-holder` next to `proxy` | **Bind conflict reported** | Unrelated | Unrelated |
| Host `proxy/healthz` | Old proxy may stay 200 | 200 | 200 |
| API local `/live` | Can be 200 | **200** | **200** |
| `front-probe` calling `api:8000/live` | Can be 200 | **Fail** | 200 |
| API DNS `db` | Can work | Works | Real name `db` can still resolve |
| API DNS `database_typo` | Unrelated | Unrelated | **Fail** |
| API `/ready` | Usually 200 if core healthy | Can be 200 | **503** |
| Proxy `/ready` | Working proxy can return 200 | Usually 502 | Usually 503 |
| Fix direction | Host port owner/mapping | API bind/listener | `DB_HOST`/network/DNS |

These are **expected lab outcomes**, not a guarantee every real-world incident matches verbatim. Always pull live runtime logs and `inspect` output to confirm.

## 20. Pre-Deployment Stack Review Checklist

| Question | Passing Evidence |
| --- | --- |
| Are Docker context and Compose project right? | `docker context show`, project name |
| Are `-f` files and interpolation right? | `docker compose config` |
| Does the gateway have the right published host port? | `docker compose port proxy 80` |
| Is the host port free? | `docker ps` + host listeners |
| Only the gateway published, no accidental DB publishing? | `ports` on intended service only |
| Does API bind the right container interface? | `BIND_HOST=0.0.0.0` or proper interface |
| Do both local healthcheck and peer probe pass? | `/live` on API + `front-probe` HTTP |
| Does proxy actually call API by service name? | Nginx config and logs |
| Does API call DB by service name? | `DB_HOST=db`, `DB_PORT=5432` |
| Do API and DB share a network? | Live `backend` membership |
| Is proxy free of unnecessary DB network access? | Absent from `backend` |
| Does Docker DNS resolve from the right caller? | `socket.getaddrinfo` |
| Does TCP to container port actually succeed? | `socket.create_connection` |
| Does healthcheck reflect appropriate readiness? | `/ready`, `pg_isready` |
| Is SQL auth tested if using a real DB? | SQL client/test role and assertions |
| Are secrets kept out of logs? | Redaction and log access controls |
| Does named volume mount the right data directory? | `.Mounts` and PGDATA/PG 17 |
| Does CI enforce deadlines and fail exit codes? | `--wait-timeout` and smoke tests |
| Does CI use isolated project names/ports? | No collisions on shared Engine |
| Does cleanup avoid deleting needed data? | Clear ownership, avoid `down -v` |
| Is there a per-layer runbook? | Port → bind/listener → DNS/TCP/HTTP/SQL |
| Are checks re-run after changing a single variable? | Before/after logs/probes |

## 21. Self-Check Questions and Practice Exercises

**Exercise 1 — Reading host ports.** Explain `127.0.0.1:8088:80` precisely: which parts refer to the host vs. container? If you change the host port to 18088, must you change Nginx `listen 80`?

**Exercise 2 — `expose` vs. `ports`.** API declares `expose: ["8000"]` with no `ports`. Can a host client automatically reach `localhost:8000`? Can `front-probe` on the same network reach `api:8000`?

**Exercise 3 — Port conflict.** Two services try to bind `127.0.0.1:8088/TCP`. Why does Docker Engine prevent both from publishing? Write a command sequence to identify the owner before choosing a fix.

**Exercise 4 — Parallel CI.** Two Compose projects have different `-p` names yet both use port 8088. Why does project isolation not isolate that conflict? Propose a way to run HTTP tests without host ports.

**Exercise 5 — Loopback bind.** API binds `127.0.0.1:8000` **inside the container**. Why can the API's local healthcheck pass while Nginx calling `api:8000` is refused? Show how to verify from both vantage points.

**Exercise 6 — Binding all interfaces.** Does `0.0.0.0:8000` inside the API container mean the API is published to the Internet? What actually governs host ports and network access?

**Exercise 7 — Docker DNS.** Why does API call PostgreSQL at `db:5432` instead of `localhost:5432`? Why doesn't the host automatically resolve `db`?

**Exercise 8 — Network membership.** Proxy is only on `frontend`, API is on `frontend` + `backend`, and DB is only on `backend`. Draw the peer reachability matrix. Does proxy need `backend` to serve HTTP?

**Exercise 9 — Baseline lab.** Create the files from Section 8, start core services, and record `docker compose ps -a`, `docker compose port proxy 80`, and HTTP responses for `/healthz`, `/live`, and `/ready`.

**Exercise 10 — Reproducing `port-holder`.** While proxy is running, launch `port-holder` under the `incident` profile. Record the Engine error, explain the collision source, and remove only that service without deleting `pg_data`.

**Exercise 11 — Reproducing bad bind.** Add `compose.bad-bind.yaml`, recreate API, and compare API local `/live`, `front-probe` `api:8000/live`, and host via proxy. Explain why `healthy` is not enough.

**Exercise 12 — Restoring bad bind.** Write the commands to return to the base Compose file, recreate API, and retest from `front-probe`. Why wouldn't editing `ports` fix the root cause?

**Exercise 13 — Reproducing bad DNS.** Set `DB_HOST=database_typo` and observe `/live` returning 200 while `/ready` returns 503. Use `socket.getaddrinfo` from API to contrast the typo with real `db`.

**Exercise 14 — DNS vs. TCP.** If `getaddrinfo('db')` succeeds yet `socket.create_connection(('db',5432))` fails, what causes would you investigate next?

**Exercise 15 — HTTP status codes.** Distinguish HTTP 502 when proxy cannot reach API from HTTP 503 from API when DB is unavailable. Which logs clearly show the difference?

**Exercise 16 — Linux/macOS/Windows.** Write the `ss`, `lsof`, and `Get-NetTCPConnection` commands to inspect host port 8088. Why must you also check Docker port metadata?

**Exercise 17 — Remote context.** If Docker Engine runs on a remote host, are `127.0.0.1:8088` in Compose and `localhost` on your laptop the same host? Suggest a controlled way to connect.

**Exercise 18 — IPv6.** Why does `curl localhost:8088` sometimes behave differently from `curl 127.0.0.1:8088`? How do you test IPv4 explicitly?

**Exercise 19 — Network segmentation.** Should `front-probe` be attached to `backend` just to check the DB? When should you use a separate `back-probe` instead of expanding an existing service's networks?

**Exercise 20 — Health and logs.** Use `docker inspect .State.Health` and `docker compose logs --timestamps` to distinguish a restart loop, a failing healthcheck, and a network-only failure. Why does `ExitCode=137` not automatically prove OOM?

**Exercise 21 — Protecting data.** Why is `docker compose down -v` not a fix for occupied ports or DNS failures? How do PostgreSQL named volumes differ from host ports and networks?

**Exercise 22 — Runbook.** Write a one-page runbook starting with `docker context show`, `config`, `ps -a`, `logs`, `port`, network inspect, and DNS/TCP/HTTP/SQL probes, stopping as soon as the root cause is identified.

**Exercise 23 — Reducing false positives in CI.** Design bounded-deadline smoke tests from `front-probe` and `back-probe` that exit non-zero on failure, collect scrubbed logs, and clean up by project name. Why can waiting on `docker compose up --wait` alone still miss a bad bind?

**Completion criteria:** You must be able to explain **host port vs. container port**, **host loopback vs. container loopback**, **how service DNS names apply only within matching networks**, and prove each incident with at least two independent runtime observations before fixing. After remediation, real-client tests must pass without opening a DB host port, disabling network segmentation, or deleting named volumes.

## Conclusion

When a Docker Compose stack fails to connect, never lump every error under "Docker networking is broken." **Port conflicts** occur in host publishing; **wrong bind addresses** occur on the interface a process listens on **inside its container**; and **name resolution failures** occur in hostname settings, network membership, or resolvers. All three can look similar from the outside yet demand different evidence and fixes. Reliable diagnostics inspect `docker compose config`, `ps`, `logs`, `port`, and `inspect`, then run DNS/TCP/HTTP probes **from the actual caller's position**, rather than trusting a `healthy` badge alone. Using an API, reverse proxy, PostgreSQL, secrets, named volumes, and temporary probe containers, teams can reproduce, isolate, and resolve faults without loosening network boundaries or losing data. This is a foundational skill for operating multi-container dev and CI stacks reproducibly, observably, and safely.

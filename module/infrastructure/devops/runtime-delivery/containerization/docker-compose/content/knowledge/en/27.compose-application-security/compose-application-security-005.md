# Limiting Published Ports and Isolating Service Groups with Networks

In the **Compose Application Security** chapter, a Docker Compose system often runs multiple services, yet **not every service needs a port reachable from outside the Docker host**. Users may need access to a frontend or reverse proxy, while APIs, PostgreSQL, Redis, and workers only need internal communication along designed paths. If every service declares `ports`, or every container joins a single network, connectivity can unintentionally expand far beyond actual requirements.

Two core principles of this lesson:

1. **Limit ports published to the host:** publish only endpoints genuinely needed by external users or systems. On developer machines, prefer binding `127.0.0.1` instead of all interfaces; when exposing over a network, plan separately for firewalls, TLS, authentication, and ingress gateways.
2. **Isolate service groups using Docker networks:** the frontend only needs to reach the API, the API needs to reach the database, and the frontend does not need direct access to the database. Declare network membership along minimal communication paths rather than attaching every service to every network.

This lesson places these principles within **DEVOPS_DOCKER_COMPOSE**: declaring and running multi-container stacks with services, networks, volumes, environment variables, secrets, and healthchecks; creating reproducible development or integration testing environments. You will build an **Nginx frontend → Python API → PostgreSQL** lab alongside probes testing permitted and denied connections, then compare the Compose model with actual runtime state.

**Important limitation:** network separation inside a single Docker Engine **is not an absolute security boundary**. Anyone with Docker admin privileges, privileged host processes, a container holding the Docker socket, kernel exploits, or a compromised business API can bypass many assumptions about "internal networks." Effective security requires multiple layers: networks, ports, identity, authorization, secrets, container configuration, and host policy.

## 1. Start from Required Communication Flows, Not a Port List

Suppose a system has three tiers:

- **Frontend/reverse proxy:** accepts HTTP requests from browsers and forwards `/api/*` to the API.
- **API:** processes requests, accesses the database, and returns responses.
- **Database:** stores persistent data; only the API and authorized administrative tools should connect.
- **Test probes:** attached only to a specific network during testing to verify intended paths.

We want these flows:

~~~text
Browser / host tools
              |
       127.0.0.1:8080
              |
           frontend
              |
       app_net: api:8000
              |
             api
              |
       data_net: db:5432
              |
              db
         named volume
~~~

We **do not want** these default paths:

- Browsers accessing PostgreSQL directly via host port 5432.
- Browsers calling Docker hostnames `db` or `api` as if they were public DNS.
- Nginx connecting directly to `db:5432` when business logic does not require it.
- A utility container on `app_net` alone seeing the database on `data_net`.
- Unrelated services receiving extra secrets or read access to database data directories.
- The database relying on exposing a port on `0.0.0.0` just so an API on the same network can connect.

~~~mermaid
flowchart LR
    B["Browser / host<br/>127.0.0.1:8080"]
    subgraph APP["app_net: frontend + api"]
        F["frontend: nginx :80"]
        A["api: Python :8000"]
    end
    subgraph DATA["data_net: internal<br/>api + db"]
        D["db: PostgreSQL :5432"]
        V[("db_data named volume")]
    end
    B -->|"Only frontend publishes host port"| F
    F -->|"http://api:8000"| A
    A -->|"db:5432"| D
    D --> V
    X["probe_app<br/>app_net only"] --> F
    X --> A
    X -.->|"No data_net membership"| D
~~~

A least-access design starts with a **communication needs matrix**:

| Source | Target | Target Port | Needed? | How to Grant Path |
| --- | --- | --- | --- | --- |
| Browser on lab host | Frontend | Host `8080` → container `80` | Yes | Publish **only frontend**, bind host loopback. |
| Frontend | API | Container `8000` | Yes | Shared `app_net`, service DNS `api`. |
| API | PostgreSQL | Container `5432` | Yes | Shared `data_net`, service DNS `db`. |
| Frontend | PostgreSQL | `5432` | No | Do not attach frontend to `data_net`. |
| Browser on host | API directly | Container `8000` | No in lab | Omit `api.ports`. |
| Browser on host | PostgreSQL directly | Container `5432` | No in lab | Omit `db.ports`. |
| App-tier test probe | API | `8000` | Yes during test | Attach `probe_app` only to `app_net`. |
| Data-tier test probe | DB TCP | `5432` | Yes during test | Intentionally attach `probe_data` to `data_net`. |

**Network membership reduces direct connection paths**, yet by itself does not authenticate API users or restrict SQL queries once a client is on `data_net`. Those belong to subsequent protection layers.

## 2. Three Easily Confused Port Concepts: Listening, Expose, and Publish

To secure a service, first separate three concepts:

| Concept | Example | Meaning | Creates Host Port? |
| --- | --- | --- | --- |
| **Application listening** | Python binds `0.0.0.0:8000` inside container | Process opens a socket inside the container's network namespace. | No. |
| **Compose `expose`** | `expose: ["8000"]` | Declares/documents ports intended for inter-service use; not an ACL blocking other ports. | No. |
| **Compose `ports`** | `"127.0.0.1:8080:80"` | Instructs Docker to publish container port `80` via host `127.0.0.1:8080`. | Yes. |
| **Dockerfile `EXPOSE`** | `EXPOSE 8000` | Metadata describing ports the image uses; does not publish automatically in Compose. | Not automatically. |

Internal API example:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    expose:
      - "8000"
    networks:
      - app_net
~~~

Other containers **attached to `app_net`** can call `api:8000` if the API process is listening. Declaring or omitting `expose` **does not turn a Docker network into a per-port firewall**.

Frontend example with host entry point:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
    networks:
      - app_net
~~~

This instructs Docker to publish **host loopback port 8080** to **port 80 inside the Nginx container**. It **does not** make Nginx listen on 8080, nor does it change the API's port 8000 to 8080.

### Why Doesn't the API Need `ports` for Nginx to Reach It?

Because `frontend` and `api` share `app_net`, Docker provides direct connectivity between the two containers. Nginx uses:

~~~nginx
proxy_pass http://api:8000/;
~~~

This is **container-to-container** traffic. There is no detour through a host port and no need to publish the API across all host interfaces. This also avoids host port collisions when multiple Compose projects run concurrently.

### `expose` Does Not Mean "Only Permitted Ports Are Reachable"

A container on the same user-defined Docker network can generally connect to **any port a peer listens on** per network/host policy, not only those listed in `expose`. Thus:

~~~yaml
expose:
  - "8000"
~~~

**is not equivalent** to a rule permitting TCP 8000 and denying TCP 9000. If an app in the same container accidentally listens on a debug port 9000 on container interfaces, eligible peers can still reach it depending on actual policy. Protect at the application layer rather than treating `expose` as an enforcement mechanism.

## 3. Host Bind Address Determines Initial Publish Scope

The following two configurations **are not identical**:

~~~yaml
services:
  frontend:
    ports:
      - "127.0.0.1:8080:80"
~~~

~~~yaml
services:
  frontend:
    ports:
      - "8080:80"
~~~

Normally, a mapping without a host IP can be published by Docker across host interfaces per daemon/network defaults (potentially including IPv4 and IPv6). This makes the service reachable from outside the host if routing, firewalls, and platform policy allow.

In contrast, `127.0.0.1:8080:80` binds to IPv4 loopback on the host, which is suitable when **only browsers/tools on that exact host** need access.

### Reading Short Syntax

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

| Part | Role |
| --- | --- |
| `127.0.0.1` | Host bind address, not container IP. |
| `8080` | Published port on the Docker host. |
| `80` | Target port inside the frontend container. |
| `tcp` | Default protocol in the example; write explicitly when needed. |

Long form is easier to review:

~~~yaml
ports:
  - target: 80
    published: "8080"
    host_ip: "127.0.0.1"
    protocol: tcp
~~~

**Quote port numbers** in Compose YAML when using short syntax; this prevents unwanted scalar parsing (e.g., sexagesimal interpretation) and keeps formatting clear.

### Common Access Scopes

| Publishing Style | Intent | Warning |
| --- | --- | --- |
| `127.0.0.1:8080:80` | Use on dev host | Not directly exposed to other LAN hosts; still requires auth for sensitive data. |
| `0.0.0.0:8080:80` | Listen on all suitable IPv4 interfaces | Widens access surface; requires firewall, identity, TLS, and live verification. |
| `8080:80` | Let Docker/daemon pick host bind defaults | Not safely loopback by default; inspect runtime bindings. |
| `[::1]:8080:80` | Use IPv6 loopback if Engine/network supports | Not equivalent to IPv4 loopback; verify IPv6 and daemon behavior. |
| No `ports` | Service needs only container network | Containers on the same network can still connect; Docker/host admins retain privileges. |

**Version and platform warning:** published port behavior involves Docker Engine, bridge drivers, IPv6, host firewalls, Docker Desktop/VMs, and runtime versions. Some older Docker Engine versions had edge cases allowing L2-adjacent hosts to reach loopback-published ports under certain conditions. When handling important data, **never rely on loopback binding as your sole auth mechanism**; keep Engine updated, test from the right network vantage point, and add firewalls/authorization.

### Distinguishing `127.0.0.1` on the Host vs. Inside a Container

- A browser running on the **lab Docker host** can reach `http://127.0.0.1:8080` if the port is published on that host.
- Nginx inside a container must **listen on 80** and call the API at `api:8000`, never `localhost:8080`.
- The API inside a container calls the DB at `db:5432`, never `localhost:5432` to reach PostgreSQL in another container.
- A browser on a **phone or second computer** calling `127.0.0.1` reaches **itself**, not the Docker host.

If Docker Engine runs on a remote machine, `127.0.0.1` in `ports` is loopback on the **host machine where Engine publishes ports**, not necessarily the laptop where you type `docker compose`. Understand your Docker context and platform networking before concluding where an endpoint appears.

## 4. How Docker Compose Creates and Uses Networks

By default, a Compose project creates a default project network joined by any service that omits `networks`. This is convenient for small labs, yet **can exceed the minimal access requirements** of a multi-tier application.

Example with everything on one network:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine

  api:
    image: python:3.12-alpine

  db:
    image: postgres:16-alpine
~~~

When all three share the default network, `frontend` has a direct network path to `db` if the DB listens and policy permits—even though the frontend has no business needing that access.

To segment tiers:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    networks:
      - app_net

  api:
    image: python:3.12-alpine
    networks:
      - app_net
      - data_net

  db:
    image: postgres:16-alpine
    networks:
      - data_net

networks:
  app_net: {}
  data_net:
    internal: true
~~~

When applied on the corresponding Docker Engine bridge networks:

- `frontend` and `api` share **`app_net`**; frontend can resolve hostname `api`.
- `api` and `db` share **`data_net`**; API can resolve hostname `db`.
- `frontend` **does not join `data_net`**, so it has no direct connection to DB across that network under the intended topology.
- `api` is a **dual-homed** container: present on both networks to act as the tier between frontend and data.
- `data_net.internal: true` requests a network **isolated from external connectivity** as supported by Docker Engine/network driver; limitations are covered next.

### Service-Name DNS Is Network-Scoped

The names `api` and `db` are not public DNS. Docker provides name resolution for containers attached to the relevant network. Containers outside Docker cannot resolve `db` automatically; a container attached only to `app_net` also will not have Docker register `db` from `data_net`.

When encountering DNS errors, never add `ports` to the DB to "fix resolution." `ports` publishes to the host, whereas the real issue may be **mismatched networks** or a wrong service name.

Never hard-code container IPs such as `172.20.0.5`: IPs can change when Compose recreates containers, project/network names change, or Engine restarts. Use service names for a more stable connection contract.

## 5. `internal: true` Is Useful, But Has Limits

You can declare:

~~~yaml
networks:
  data_net:
    internal: true
~~~

This tells Docker to create an **internal** network where supported by the driver and Engine, aiming to restrict ingress/egress outside that network. For a database needing access only from the API on a private network, this is a helpful configuration layer.

Avoid overstating what it does:

1. **It is not a firewall between two containers on the same network.** If `worker` and `db` share `data_net`, `worker` still has a direct path to DB unless another network/app control blocks it.
2. **It does not protect against someone with Docker host admin privileges.** Anyone controlling Docker Engine can inspect, exec, connect other containers to the network, or alter configuration.
3. **Multi-homed containers can still reach outward via another network.** In the lab, `api` joins both `app_net` and `data_net`. `internal: true` on `data_net` **does not mean the API cannot make outbound connections via other paths**.
4. **It does not replace authentication and database authorization.** An authorized peer reaching TCP 5432 must still use valid user/password credentials and SQL grants.
5. **It does not replace host or cloud firewall/ingress policies.** Different drivers, rootless mode, Docker Desktop, and network modes have distinct semantics; verify on your target runtime.
6. **It does not stop data leaks through a valid API lacking access controls.** The frontend does not need direct SQL access for a buggy API to return sensitive data.

Therefore, describe `internal: true` as **one part of defense-in-depth**, not an "absolute safe zone."

### `network_mode: host` and Special Privileges Break Assumptions

A service declaring `network_mode: host` runs under a different networking model than user-defined Compose bridge networks. It cannot be treated as isolated across `app_net`/`data_net` like the diagram above; port publishing and service DNS also behave differently. If your problem requires traffic segmentation, **do not pick host networking just to make a request "connect."**

Similarly, enabling `privileged: true`, mounting `/var/run/docker.sock`, adding `cap_add: NET_ADMIN`, or running containers over-privileged can severely weaken isolation. This lab **needs none** of those privileges.

## 6. Lab Design: Nginx, API, PostgreSQL, and Two Probe Positions

The lab contains:

- `frontend`: Nginx serving a static page and proxying `/api/*` to `api:8000`. **The only service with `ports`**; bound to host `127.0.0.1`.
- `api`: Python HTTP server on container port `8000`; checks TCP connectivity to PostgreSQL and returns illustrative JSON. Attached to `app_net` and `data_net`.
- `db`: PostgreSQL on `data_net`, with healthcheck, **named volume** for PGDATA, and **secret** for password. Publishes no host port.
- `probe_app`: One-off Python tool on `app_net` verifying it can see the API while **not being a member of `data_net`**.
- `probe_data`: One-off Python tool on `data_net` verifying TCP to PostgreSQL when intentionally granted membership.
- `app_net` and `data_net` are two separate networks; `data_net` declares `internal: true`.

**Functional scope:** The API tests only **TCP reachability** to DB, without performing SQL login with credentials. This suffices to demonstrate network segmentation and port limits, yet **is not a SQL permission test**. In real systems, the API needs a DB driver, credentials, and separate auth/query tests.

### 6.1. Directory Structure

Create on your development machine:

~~~text
compose-security-net-lab/
├── compose.yaml
├── .env
├── frontend/
│   ├── index.html
│   └── nginx.conf
├── api/
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Before running, create all three subdirectories (`frontend`, `api`, `secrets`) and the listed source files. `db_password.txt` holds a **dedicated, strong, non-empty test password**—never reuse a production secret. If this is in a Git repository, add `secrets/` to ignore rules and never include passwords in code, screenshots, or logs.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

`WEB_PORT` serves only **Compose interpolation** for the host port. `.env` does not automatically inject all variables into container environments and is not a secure secret store.

### 6.2. Python API `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "security-lab-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = database_tcp_reachable()
            self.respond(200 if ready else 503, {
                "status": "ok" if ready else "db_unreachable"
            })
            return

        if path == "/info":
            self.respond(200, {
                "api": API_NAME,
                "api_port": 8000,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": database_tcp_reachable(),
            })
            return

        self.respond(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

The API intentionally listens on `0.0.0.0:8000` **inside the container** to receive requests from Nginx over `app_net`. This **does not** mean the Docker host publishes port 8000. Only `frontend.ports` in Compose creates a host mapping in the lab.

`DB_HOST=db` and `DB_PORT=5432` let the API connect to the database over **`data_net`**. Being able to open TCP does not confirm PostgreSQL username/password, schema, or query permissions; this lesson does not grant a DB secret to the API since the demo needs no SQL login.

### 6.3. Nginx Reverse Proxy `frontend/nginx.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
        proxy_pass http://api:8000/;
    }
}
~~~

Nginx calls `api:8000` using Docker DNS on `app_net`. Combining `location /api/` with `proxy_pass http://api:8000/;` (with the trailing slash after the port) forwards a browser request `GET /api/info` to backend path **`/info`**. Omitting the trailing slash after hostname/port without understanding rewrite semantics can cause the API to receive `/api/info` and return 404.

**Nginx is only on `app_net`, not `data_net`.** If someone mistakenly wrote `proxy_pass http://db:5432/;`, it would both mismatch protocols and violate topology; never "fix" it by adding the frontend to every network for convenience.

### 6.4. Web Page `frontend/index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose network security lab</title>
</head>
<body>
  <h1>Frontend: publish only one port</h1>
  <p>Browser calls the API using the relative path <code>/api/info</code>.</p>
  <pre id="result">Connecting...</pre>

  <script>
    async function load() {
      const output = document.getElementById("result");
      try {
        const response = await fetch("/api/info");
        const json = await response.json();
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        output.textContent = JSON.stringify(json, null, 2);
      } catch (error) {
        output.textContent = "Request failed: " + error.message;
      }
    }
    load();
  </script>
</body>
</html>
~~~

Do not use `fetch("http://api:8000/info")` in browser JavaScript: hostname `api` belongs to container Docker DNS, not DNS used by ordinary browsers. With `fetch("/api/info")`, the browser sends the request to the **same origin** where the page was loaded; in the lab, that is Nginx's host published port.

Using a same-origin proxy avoids needing a separate public API port just so JavaScript can call the backend. However, **same-origin does not replace authentication/authorization or CSRF protection**. All real business endpoints must verify identity and permissions.

## 7. Complete Compose YAML: Publishing Only Frontend

Contents of `compose.yaml`:

~~~yaml
name: security-net-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /opt/app
    command: ["python", "-u", "/opt/app/app.py"]
    environment:
      API_NAME: "security-lab-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/app.py:/opt/app/app.py:ro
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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    stop_grace_period: 15s

  frontend:
    image: nginx:1.27-alpine
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe_app:
    image: python:3.12-alpine
    profiles:
      - tools
    command: ["python", "-c", "print('probe_app ready')"]
    networks:
      - app_net
    restart: "no"

  probe_data:
    image: python:3.12-alpine
    profiles:
      - tools
    command: ["python", "-c", "print('probe_data ready')"]
    networks:
      - data_net
    restart: "no"

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Practical note:** these images/tags are illustrative examples. In environments with supply-chain requirements, verify image provenance, security updates, and pin digests/versions per policy; never treat an `alpine` tag or omitting published ports as enough to secure a production system.

### Per-Service Review Table

| Service | Has `ports`? | Networks | Secret / Volume | Reason |
| --- | --- | --- | --- | --- |
| `frontend` | **Yes**, host loopback → 80 | `app_net` | Read-only static/config binds | Entry point for host browser. |
| `api` | **No** | `app_net`, `data_net` | Read-only source code | Receives from frontend and reaches DB. |
| `db` | **No** | `data_net` only | `db_password` and `db_data` | Stores data; no requirement for direct host access. |
| `probe_app` | No | `app_net` only | No DB secret | Acts as a client on the application network. |
| `probe_data` | No | `data_net` only | No DB secret | Tests database TCP when intentionally granted membership. |

### Two Key Points About `secrets` and `volumes`

**Secret file**: top-level `secrets.db_password.file` points to the source file path in the Compose environment; service `db` receives the secret at default target `/run/secrets/db_password`. The PostgreSQL image supports `POSTGRES_PASSWORD_FILE` to read the password file during initialization. Services not declaring `secrets: - db_password` **are not mounted that secret file** under this lab configuration.

**Named volume**: `db_data:/var/lib/postgresql/data` retains database data across `stop`, `start`, and regular `down`. **Never run `docker compose down --volumes` to fix network/port errors**, as it can wipe needed data. Once PostgreSQL has initialized an existing volume, changing the password file does not automatically change the SQL password of the existing role.

### Scope of `data_net.internal: true`

`db` joins only `data_net`, while `api` joins both networks. When using an internal network on a supported Docker Engine, the database accepts internal connections per topology and the API can reach it. However, `api` still has another network path through `app_net`, so **do not assume the whole application is completely cut off from the Internet**. Verify real egress, host policy, and platform behavior before drawing security conclusions.

## 8. Preflight: Verify Source Files and Model Before `up`

In the `compose-security-net-lab` directory:

~~~bash
test -f ./api/app.py
test -f ./frontend/nginx.conf
test -f ./frontend/index.html
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile tools config -q
docker compose --profile tools config
~~~

In an interactive shell, a failing `test` command **does not automatically stop** you from typing the next command. In CI, use shell scripts with proper exit checks / `set -e`; do not start the stack if files or secrets are missing.

Specifically verify in `config` output:

- Only `services.frontend.ports` publishes a host port; neither `services.api.ports` nor `services.db.ports` exists.
- `frontend`'s `host_ip` normalizes to `127.0.0.1`.
- `api.networks` includes both `app_net` and `data_net`.
- `frontend.networks` includes only `app_net`.
- `db.networks` includes only `data_net`.
- `networks.data_net.internal` is `true`.
- `db.secrets` includes `db_password`, while frontend and probes receive no secret grants.
- `db.volumes` contains the named volume for PGDATA, not a shared host source.

`docker compose config -q` checks syntax and the resolved model, yet **does not prove network isolation is enforced by the Engine**. After `up`, inspect runtime containers, port bindings, and network memberships.

### Bind Mount Paths and File Permissions

With `./api/app.py:/opt/app/app.py:ro`, Python running as UID `10001` must be able to read the host file across the bind mount. If file mode/ACL forbids reading, the API may fail to start. Fix with minimal read permissions rather than defaulting to root or `chmod -R 777`.

Docker Desktop shares host files via a Linux VM, while a remote Engine reads sources from a filesystem accessible to the daemon. If a file seems missing, inspect Docker context and resolved source paths in `docker compose config`.

## 9. Starting Up and Verifying the Single Public Port

~~~bash
docker compose up -d --wait db api frontend
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
docker compose logs --tail=60 frontend
~~~

With a Compose CLI supporting `--wait`, the command waits for services to become running/healthy; otherwise run `docker compose up -d db api frontend` and monitor `ps`/`logs`.

If all sources are valid, the logical sequence is:

1. Database initializes if PGDATA is empty; PostgreSQL healthcheck reports ready via `pg_isready`.
2. API starts, checks TCP `db:5432`, and its healthcheck returns 200.
3. Nginx starts after API is healthy and loads `proxy_pass http://api:8000/`.
4. The host has **one configured port mapping** belonging to `frontend`: `127.0.0.1:8080` to Nginx container port 80.

Run:

~~~bash
docker compose ps
docker compose port frontend 80
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/health
~~~

With `WEB_PORT=8080`, `/api/info` should return JSON like:

~~~json
{
  "api": "security-lab-api",
  "api_port": 8000,
  "db_host": "db",
  "db_port": 5432,
  "db_tcp_reachable": true
}
~~~

In a browser, open `http://127.0.0.1:8080/`. Page JavaScript calls `/api/info` over the **same origin**; Nginx proxies internally to `api:8000/info`. The browser does not resolve hostname `api`, and the API needs no published host port.

**Do not treat `curl http://127.0.0.1:8000` succeeding or failing as sole evidence.** If another program on the host listens on port 8000, that request might hit a **completely different service**. Always cross-check the Compose model and host port bindings of the exact project containers.

## 10. Runtime Inspection: Published Ports and Network Membership

### 10.1. `docker compose ps` and `docker inspect`

~~~bash
docker compose ps -a
docker compose ps -q frontend
docker compose ps -q api
docker compose ps -q db
~~~

Capture each real container ID, then run:

~~~bash
docker container inspect <FRONTEND_CONTAINER_ID>
docker container inspect <API_CONTAINER_ID>
docker container inspect <DB_CONTAINER_ID>
~~~

Locate these key sections:

| Where to Look | Typical Field | Purpose of Check |
| --- | --- | --- |
| Frontend inspect | `HostConfig.PortBindings` / `NetworkSettings.Ports` | Confirms loopback host binding on the right port. |
| API inspect | `HostConfig.PortBindings` | Confirms no API port is published on the host. |
| DB inspect | `HostConfig.PortBindings` | Confirms PostgreSQL is not published on the host. |
| Every container inspect | `NetworkSettings.Networks` | Confirms container joins the expected `app_net`/`data_net`. |
| DB inspect | `Mounts` | Confirms PGDATA named volume and secret/mount per implementation. |
| Every container inspect | `Config.Env` | Check non-sensitive vars only; avoid exposing secrets. |

`<..._CONTAINER_ID>` is a placeholder; do not run literally. Container images may declare `ExposedPorts` metadata, such as PostgreSQL `5432/tcp`. **`ExposedPorts` does not mean host `PortBindings` exist.** Distinguish "container advertises/exposes" from "Docker published host port."

### 10.2. Inspecting Compose-Created Networks

With project name `security-net-lab`, Compose-created networks usually contain the project name:

~~~bash
docker network ls --filter "label=com.docker.compose.project=security-net-lab"
docker network inspect security-net-lab_app_net
docker network inspect security-net-lab_data_net
~~~

Runtime names may differ if an operator specified `-p`, set a network `name:`, or used an external network. Always **read actual names from `docker network ls`** before inspecting.

In the output, verify:

- `app_net` includes `frontend` and `api` (plus `probe_app` while running).
- `data_net` includes `api` and `db` (plus `probe_data` while running).
- `frontend` has no endpoint on `data_net`.
- Network `data_net` has `Internal` enabled as supported by the Engine.
- Container IPs can change and **must not be hard-coded** into proxies or application configs.

If a container appears on an unexpected network, check the final Compose files, `network_mode`, `-f` overrides, profiles, and any manual `docker network connect` operations.

## 11. Permitted Test: Proxying to API on `app_net`

Nginx runs inside the frontend container without a separate host port for the API. To demonstrate app-to-app traffic:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import socket; print(socket.getaddrinfo('api',8000,type=socket.SOCK_STREAM)[0][4])"
~~~

This runs Python in `probe_app` attached to `app_net`. Docker DNS resolves `api` to its current address on that network. Print the IP for observation only; **never use it as permanent configuration**.

Make a real HTTP request from the probe:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/info', timeout=3).read().decode())"
~~~

Expect JSON from the API. This request **does not** pass through any published host port or Nginx; it travels directly across the Docker network.

An additional test from `frontend`:

~~~bash
docker compose exec frontend nginx -t
docker compose exec frontend wget -qO- http://api:8000/info
~~~

If your Nginx image tag includes `wget`, the second command prints JSON. If the tool is absent, use `probe_app`; **do not install extra packages into the frontend container** just to debug.

### Why Doesn't Nginx Need the PostgreSQL Secret?

Nginx only needs the API's host and port. Even though it forwards HTTP requests to the API, it does not need the database password and does not sit on `data_net`. When an API genuinely executes SQL, only the API/worker receives corresponding credentials with minimal SQL privileges per business needs. Never grant secrets to the frontend just because it is "part of the same app."

## 12. Denied Test: Probe on App Network Has No Path to Data Network

Run from `probe_app`:

~~~bash
docker compose --profile tools run --rm --no-deps probe_app \
  python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

**Expected on a standard Docker network:** the probe belongs only to `app_net`, so Docker DNS on that network **has no `db` endpoint**; Python raises a hostname resolution error or fails to find the target endpoint. This is an **intentionally failing test**.

Key points:

- If external DNS happens to resolve an unrelated name `db`, output may not be a simple NXDOMAIN. Always corroborate with **`docker network inspect`** to verify exact network membership.
- This test does not prove every packet from the probe to every database IP is impossible regardless of privileges/host firewalls. It verifies service resolution/reachability per the configured Compose topology.
- Never take a DNS failure alone as proof that DB data is fully protected. PostgreSQL still requires auth, SQL grants, backups, and proper network/host policies.

### Proving a Peer Granted the Right Network Can Reach DB

Run the probe **attached to `data_net`**:

~~~bash
docker compose --profile tools run --rm --no-deps probe_data \
  python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('DB TCP connected'); s.close()"
~~~

Expected output:

~~~text
DB TCP connected
~~~

This proves **joining `data_net` provides a TCP path to DB**. However, `probe_data` lacks the secret, so **there is no proof the probe can log in and execute SQL**. TCP reachability and authentication are two separate layers.

**Security lesson:** never attach a container to a DB network without need. Once attached, it can probe the DB socket and sibling services on that network; SQL privileges and secrets form the next defensive layer.

## 13. Misconfigured Variants to Observe Exposure Changes

Experiments in this section are strictly for a **disposable dedicated lab**, never applied verbatim to stacks holding real data.

### 13.1. Wrong: Publishing PostgreSQL on All Interfaces So "API Sees DB"

Configuration not to add when only the API needs DB:

~~~yaml
services:
  db:
    ports:
      - "5432:5432"
~~~

If the Engine allows it, Docker may open host port 5432 more broadly than expected under default bindings. This is **unnecessary** for the API: the API uses `db:5432` on `data_net`.

Risks:

- The DB port may become reachable from the host/LAN or wider networks if routing/firewalls allow.
- Operators might overlook authentication/TLS or PostgreSQL config before the service is discovered.
- Host port 5432 can collide with another running PostgreSQL instance.
- Copying the Compose file to CI or teammates' machines can yield different host networking scope.
- You end up having to harden an exposed DB port that never needed external access in the first place.

If local development needs `psql` from the host, a narrower option is a **dev-only override**:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

Then host clients call `127.0.0.1:5433`, while the API on `data_net` keeps using `db:5432`. This is not required in the core lab. Still verify Docker version, host firewall, and DB privileges; localhost binding is not an authentication mechanism.

### 13.2. Wrong: Attaching Frontend to the Data Network

This configuration widens membership:

~~~yaml
services:
  frontend:
    networks:
      - app_net
      - data_net
~~~

If applied, frontend gains a direct network path to `db`, needlessly breaking tier isolation. Whether Nginx calls DB still depends on its process/config, yet **TCP reachability** has been unnecessarily expanded.

The proper fix is not merely adding `expose` on DB. **Remove `data_net` from `frontend`** and leave the API as the tier accessing the database. Maintain DB and API auth because network segmentation does not check business permissions.

### 13.3. Wrong: Using `localhost` Instead of Service DNS

Nginx proxy example:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
}
~~~

Inside the Nginx container, `127.0.0.1` points to **Nginx itself**, not the API. Browsers may receive `502 Bad Gateway` when Nginx finds no upstream. Never "fix" this by publishing the API on the host just so Nginx loops out via the host; on a shared network, use `http://api:8000/`.

### 13.4. Wrong: Believing `expose` Blocks All Other Ports

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

This creates no rule denying traffic to other ports. If an app/debug service inside the container listens on container interfaces, peers on the same network can still reach it per actual network policy. To shrink the attack surface, **disable unneeded debug listeners**, enforce auth, segment networks by need, and verify host/environment firewall policies.

### 13.5. Wrong: Adding `network_mode: host` to Avoid DNS Errors

`network_mode: host` changes container networking topology to host mode, invalidating many assumptions about Compose service networking and `ports`. It is not a fix for `api`/`db` service DNS. Verify which service belongs to which network, check names/ports, and use host networking only for an explicitly reviewed technical requirement.

## 14. Network Segmentation Does Not Replace Application Security

Network design reduces **direct TCP paths**, yet understands nothing about **users, tenants, or data permissions**. Combine layers:

| Layer | Example Controls | What Compose Networks Do Not Solve |
| --- | --- | --- |
| Ingress | Publish only frontend, reverse proxy, TLS, firewall | Public routes with unprotected sensitive endpoints. |
| API identity | Sessions/tokens, authentication, authorization | Who may read, write, or delete business resources. |
| Database identity | Per-app DB user, password/secrets, restricted SQL grants | Over-privileged queries or SQL injection from an authenticated API. |
| Container runtime | Non-root, read-only mounts, dropped capabilities, no Docker socket | Exploiting a container process with excessive runtime privileges. |
| Secrets | Scoped per service, avoid plaintext env/logs | Reading secrets once that service is compromised. |
| Data persistence | Named volumes, backups, migrations, transactions | Data loss from app bugs or `down --volumes`. |
| Observability | Network/HTTP logs, alerting, access audits | Detecting malicious requests passing through valid ingress. |
| Host/platform | Engine updates, firewalls, isolation, policies, Docker API access | Host administrative privileges or kernel/container escapes. |

An application with clean network topology can still leak data if the API returns secrets in `GET /info`. Conversely, an API with solid auth still should not expose PostgreSQL ports across all interfaces without need. That is why **defense-in-depth** matters.

### Avoid Sharing the Docker Socket with Ordinary Services

A mount like:

~~~yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
~~~

can grant a container process control over the Docker Engine per socket permissions, including inspecting/modifying sibling containers or accessing sensitive resources. **Never mount the socket** into Nginx/APIs/workers just to list containers or alter networks at runtime. When administrative automation is required, isolate and govern it as a privileged system.

## 15. Multi-File Compose Networks and Unintended Leftover Configs

In practice, projects often combine `compose.yaml` with `compose.dev.yaml` or `compose.prod.yaml`. Docker Compose **merges field by field**, rather than replacing whole service definitions from earlier files.

Suppose the base file contains:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

and the prod file writes only:

~~~yaml
services:
  db:
    networks:
      - data_net
~~~

**You cannot assume host port 5433 disappeared** just because prod omitted `ports`. The base port mapping can remain in the merged model. Likewise, inherited network memberships can leave a service attached to broader networks than intended.

Therefore verify using the **exact deployment file set**:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config -q
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

`compose.prod.yaml` above is an **architectural example**, not a file to create for the core lab. On supported Compose versions, `!reset` and `!override` can explicitly clear or replace fields—e.g. `ports: !reset []` or `ports: !override [...]`. **`!override` requires a supporting Docker Compose version (from 2.24.4 per the corresponding implementation specification)** and must be verified on your actual CLI.

A pattern less reliant on custom tags is **putting all debug ports and dev bind mounts into a separate dev override**, keeping the minimal base free of unneeded host publishes. Production then omits the dev override, avoiding having to "delete" settings never declared in the base.

### Never Validate One File Set and Deploy Another

If you review with:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml config
~~~

but deploy with:

~~~bash
docker compose up -d
~~~

you may produce a different model than what you just checked. Standardize commands in CI scripts and use identical file order, project name, profiles, and env sources across `config`, `up`, `ps`, `inspect`, and `down`.

## 16. Distinguishing DNS, Port, and Network Segmentation Errors

When a connection fails, first determine **where the client runs** and **which layer was reached**.

| Symptom | Likely Misconfigured Layer | Diagnostic Steps |
| --- | --- | --- |
| Browser cannot open `127.0.0.1:8080` | Frontend down, host port unbound, or port changed | `docker compose ps`, `port frontend 80`, Nginx logs. |
| Browser on another machine cannot reach host loopback | `127.0.0.1` refers to the local device | Identify host/route; never open `0.0.0.0` blindly without protection. |
| Browser calling `http://api:8000` gets DNS error | Browser is not on Docker DNS | Call `/api/info` via Nginx/public endpoint. |
| Nginx returns `502 Bad Gateway` | API down, wrong upstream, DNS cache, or network | Check `api:8000` from frontend/probe. |
| `GET /api/info` returns 404 while probe `/info` returns 200 | Nginx path rewrite mismatch | Check trailing slash in `proxy_pass`. |
| Probe on `app_net` cannot resolve `db` | Not on data network, by design | Check membership; **do not fix** if app probe needs no DB. |
| Probe on `data_net` cannot connect to `db:5432` | DB down, TCP/listen/network error | `ps`, `logs db`, healthcheck, `network inspect`. |
| DB healthy yet API returns DB error | DB accepts TCP only, wrong API config, or transient error | Check `DB_HOST`/`DB_PORT` and test from API. |
| DB image inspect shows `5432/tcp` and assumed public | Confusing `ExposedPorts` with `PortBindings` | Inspect `HostConfig.PortBindings` and `NetworkSettings.Ports`. |
| Removed `db.ports` in override yet host port remains | Port inherited across Compose merge | Run `config` with exact `-f` set, fix file structure. |
| Edited `ports` yet runtime unchanged | Only ran `restart` on stale container | Run `up -d` to apply/recreate, then inspect. |
| Container fails resolving service name after recreate | Stale DNS/upstream cache or network change | Inspect runtime networks; reload proxy if needed. |
| `data_net.internal` yet API reaches Internet | API also joins `app_net` | Audit all networks, routes, policies; never infer from one flag. |
| Container reaches DB even without secret | TCP reachability differs from DB authentication | Test SQL grants separately; restrict network membership. |
| Host port already allocated | Another process/project holds the port | Change `WEB_PORT`, keep loopback, check actual ports. |
| DB loses data after "network reset" | Ran `down --volumes` or changed named volume | Inspect volumes/backups; never wipe data to fix DNS. |

### Ordered Diagnostic Commands

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=80 frontend
docker compose logs --tail=80 api
docker compose logs --tail=80 db
docker compose port frontend 80
docker network ls --filter "label=com.docker.compose.project=security-net-lab"
docker stats --no-stream
~~~

`docker stats` reveals whether CPU/memory pressure makes services unhealthy or time out, though it does not verify network policy. When needed, inspect `NetworkSettings.Networks` and `HostConfig.PortBindings` using real container IDs.

### Auth Failures Are Not Network Failures

If PostgreSQL rejects a real API password even though `db:5432` TCP succeeds, **that is not proof of broken Docker DNS**. Inspect secret targets, SQL users, password rotation, and DB grants. Publishing extra ports or adding extra networks will not fix an authentication failure.

## 17. Operating When Containers Are Recreated or Config Changes

Different changes follow different lifecycles:

| Change | Typical Apply Command | What to Verify |
| --- | --- | --- |
| Edit bind-mounted `frontend/index.html` | Reload browser | Browser calls `/api/info` properly. |
| Edit bind-mounted `frontend/nginx.conf` | `nginx -t` then reload Nginx, or restart appropriately | Upstream `api:8000` and path rewrites work. |
| Edit bind-mounted `api/app.py` | Restart/recreate API process (lab lacks hot reload) | Updated API serves `/info` and healthcheck. |
| Change `WEB_PORT` | `docker compose up -d frontend` | New host binding applied by Engine. |
| Remove `db.ports` | `docker compose up -d db` to apply; verify recreate | No DB port binding remains on the project container. |
| Change service `networks` | `docker compose up -d <service>` | Runtime membership matches design. |
| Rotate DB password on existing volume | SQL + secrets rotation workflow | Never assume editing the file alters an existing role's password. |
| Toggle network `internal` mode | Assess connectivity impact and apply per Compose support | Runtime network shows `Internal` and dependencies still pass. |

**Do not assume `docker compose restart` applies all YAML changes**: restart typically restarts existing containers, whereas `ports`/`networks`/environment changes must be applied by Compose via create/recreate. Always verify IDs and inspect after `up`.

### Nginx May Cache Upstream IP When API Container Changes

When Nginx reads `proxy_pass http://api:8000/;`, hostname resolution timing depends on Nginx config and lifecycle. If `api` is recreated and gets a different IP, Nginx may retain the old IP until reloaded or configured with dynamic DNS resolution.

Test in the lab:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -i http://127.0.0.1:8080/api/info
~~~

If you get 502 while `api` is healthy, check:

~~~bash
docker compose logs --tail=80 frontend
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
curl -i http://127.0.0.1:8080/api/info
~~~

This tests DNS/proxy resilience—**it does not mean the API should publish a host port across recreates**. In production, design proxy discovery, drain periods, healthchecks, and rolling deployments properly.

## 18. Cleaning Up the Lab Without Losing Data

After finishing:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=security-net-lab"
~~~

Regular `down` stops and removes project containers and networks, yet **preserves named volume `db_data`**. Subsequent startups reuse the existing PostgreSQL data directory.

Conversely:

~~~bash
docker compose down --volumes
~~~

can delete named volumes and erase PostgreSQL data. **Never use this command as a way to "close a risky port" or "clean up networks"**; it does not address configuration causes and risks data loss.

If you genuinely want to rebuild the lab from scratch, do so only after confirming the project and volume are purely for practice and hold no data worth keeping. In real systems, require backups, migrations, and change-control procedures before deleting storage.

## 19. Compose Security Checklist Before CI/Deploy

A checklist for pull request reviews or pipelines:

~~~text
[ ] Listed all truly required inbound flows: who -> which service -> which port.
[ ] Only required edge/ingress services publish ports to the host.
[ ] Host IP for every port is explicit; no accidental wildcards.
[ ] PostgreSQL/Redis/queue/debug ports are not published unless required.
[ ] expose and Dockerfile EXPOSE are not treated as firewalls.
[ ] App and data services belong to proper user-defined networks.
[ ] Frontend does not join the database network unless business logic requires it.
[ ] Evaluated internal: true and its limits for multi-network services.
[ ] No network_mode: host, privileged, or Docker socket outside approved exceptions.
[ ] Only required services receive secrets and sensitive volumes.
[ ] Services enforce authentication and authorization at app/database layers.
[ ] Host firewall, TLS, and IP routing match the deployment environment.
[ ] Healthchecks and end-to-end tests cover public routes through the proxy.
[ ] Negative test verified: services lacking membership cannot reach data endpoints.
[ ] Ran config with exact deployment -f/profile/project/env inputs.
[ ] Verified PortBindings/NetworkSettings on actual containers and networks.
[ ] Have plans for secret rotation, service recreate, proxy reload, and crash recovery.
[ ] Cleanup does not delete named volumes containing protected data.
~~~

An automated CI policy can parse the **final Compose model as JSON** (where CLI-supported) and check against allowlists/denylists: which services may declare `ports`, allowed host ports, acceptable `host_ip`, valid network memberships, and which services may receive secrets. **Never merely grep raw files**, because interpolation and multi-file merges can produce a final model quite different from raw YAML.

### Still Verify on the Target Runtime

A pipeline can check configuration, yet the target runner/Engine governs actual bridge creation, port bindings, IPv6, and `internal` behavior. On Docker Desktop, the Linux VM path differs from a direct Linux host; rootless and remote Engines have their own constraints. Therefore:

~~~text
Review YAML -> docker compose config -> test deploy -> inspect bindings
-> test allowed flows -> test denied flows -> review logs -> real deploy
~~~

That workflow catches unintended exposure expansions before release.

## 20. Practice Exercises

**Exercise 1 — Access matrix.** Given `frontend`, `api`, and `db`, draw a table showing who needs to talk to whom and on which target port. Why doesn't `frontend` usually need direct TCP access to PostgreSQL?

**Exercise 2 — Distinguishing ports.** Explain the differences between an app binding `0.0.0.0:8000` inside a container, `expose: ["8000"]`, Dockerfile `EXPOSE 8000`, and `ports: ["127.0.0.1:8080:80"]`. Which creates a host binding?

**Exercise 3 — Building the lab.** Create `compose.yaml`, Nginx config, HTML, Python API, and the secret file. Run `docker compose config -q`, `up -d --wait`, open `http://127.0.0.1:8080/`, and record the browser's request URL for `/api/info`.

**Exercise 4 — Auditing published ports.** Use `docker compose ps`, `port frontend 80`, and `docker inspect` to confirm only `frontend` publishes a host port. Why is `ExposedPorts` in the DB image insufficient to conclude the DB is public?

**Exercise 5 — Reading network membership.** Use `docker network ls` and `docker network inspect` to record containers attached to `app_net` and `data_net`. Which service is dual-homed and why?

**Exercise 6 — Testing an authorized client.** Run `probe_app` calling `http://api:8000/info`. Does the request use a host port or a container port? Does it pass through Nginx?

**Exercise 7 — Testing a client outside the data network.** Use `probe_app` to resolve `db`. What is expected? Why corroborate with network membership rather than relying solely on a DNS failure?

**Exercise 8 — Intentionally granting data membership.** Use `probe_data` to open TCP `db:5432`. Why does TCP success not prove the probe can log into SQL without credentials?

**Exercise 9 — `internal: true`.** Explain the benefit of `data_net.internal: true` and three key limitations. Is an API attached to both networks guaranteed to have all outbound traffic blocked?

**Exercise 10 — Fixing a `localhost` bug.** Replace `proxy_pass http://api:8000/;` in Nginx with `http://127.0.0.1:8000/;`. What error might the browser see? Why is the proper fix returning to service DNS without publishing an API port?

**Exercise 11 — Reverse proxy path rewrite.** Compare `proxy_pass http://api:8000/;` with `proxy_pass http://api:8000;` inside `location /api/`. Predict the backend path when the browser requests `/api/info` and why one variant can return 404.

**Exercise 12 — Host loopback vs. LAN.** Why is `127.0.0.1:8080:80` suitable for local host dev while `8080:80` can broaden access? If LAN users need access, what additional protections must be evaluated?

**Exercise 13 — Removing an unneeded DB port.** A teammate adds `5432:5432` to PostgreSQL just because the API failed to connect. How would you check Docker DNS, `DB_HOST`, internal ports, networks, and DB logs before even considering publishing?

**Exercise 14 — Preventing "port leaks" across merges.** A base dev file has `db.ports`, while prod edits only `networks`. Why can't you assume the host port disappeared? Use `docker compose -f ... -f ... config` to check the final model and propose a minimal base + dev/prod overrides.

**Exercise 15 — Least privilege.** Why wasn't `frontend` granted `db_password` in the lab? If the API later executes SQL, what secret, SQL user, and auth principles should be added?

**Exercise 16 — Privileged containers.** Explain the risks of `privileged: true`, `network_mode: host`, and mounting `/var/run/docker.sock` in a network-segmented architecture. Why does network segmentation lose trustworthiness when a container holds host/Engine admin power?

**Exercise 17 — Recreate and DNS cache.** After `docker compose up -d --force-recreate api`, a probe reaches `api:8000` yet Nginx returns 502. How do you check logs, verify upstreams, and reload Nginx to restore routing without opening an API host port?

**Exercise 18 — Data deletion for the wrong reason.** Someone suggests `docker compose down --volumes` to "reset a network error." Outline the risk to PostgreSQL and a safer procedure for changing networks/ports.

**Exercise 19 — CI network policy.** Write an automated checklist for the stack: only `frontend` has `ports`, DB is on `data_net` only, `frontend` lacks `data_net`, API has both networks, `data_net.internal=true`, secret is granted only to DB, and the integration route `/api/info` works.

**Exercise 20 — Production readiness review.** Suppose the app moves from local Docker Compose to public exposure. How would you adjust ingress, public DNS/TLS, firewalls, authentication, private DB connectivity, secrets, and observability without exposing every service?

**Mastery criteria:** you distinguish application listen ports, `expose`, and `ports`; understand host loopback vs. wildcard bindings; configure isolated app and data networks with a dual-homed service; verify network-scoped service DNS; apply `internal: true` knowing its limits; demonstrate permitted and denied flows; and recognize that network segmentation **does not replace** auth, secrets, host security, or persistent data protection.

## Key Takeaways

**Port restriction and network isolation must derive from the application's minimal access matrix.** In a multi-tier Compose stack, usually only the frontend/reverse proxy needs publishing; Nginx calls `api:8000` and the API calls `db:5432` using **service names and internal ports**, avoiding host ports for API/database services. Bind `127.0.0.1` when access is needed only from the dev host, and carefully control wildcard/IPv6/remote bindings in deployment. Separate `app_net` for frontend–API and `data_net` for API–DB; `internal: true` adds isolation yet is not an absolute firewall, especially for multi-homed services. Always verify `docker compose config`, `docker inspect`, network memberships, and connectivity tests from appropriate vantage points; and continue enforcing API identity/authorization, DB secrets/SQL grants, and controlled volume backups.

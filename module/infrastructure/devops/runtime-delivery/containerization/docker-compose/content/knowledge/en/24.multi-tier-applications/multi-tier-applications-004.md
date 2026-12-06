# Placing a Reverse Proxy to Route and Serve Multiple Components with Docker Compose

## Learning Objectives

A multi-tier application rarely has only a single HTTP process. Users need a UI page, browsers call an API, the system has a reporting service, and the API needs a database for persistence. If every component publishes its own host port—UI on `localhost:3000`, API on `localhost:8000`, reports on `localhost:9000`—managing URLs, CORS, firewalls, and deployments quickly becomes difficult.

A **reverse proxy** sits in front of HTTP services. Clients call one unified entry address, such as `http://127.0.0.1:8080`, and the reverse proxy decides whether to serve static files or forward the request to a specific backend. In Docker Compose, the reverse proxy is typically an Nginx, Caddy, or Traefik service using **Docker DNS service names** to reach upstreams on a shared network.

In the **Multi-tier Applications** chapter of the Docker Compose module, this lesson helps you:

1. Describe the role of a reverse proxy in a multi-tier architecture: browser → gateway → backend → database.
2. Design a **single HTTP entry point** for static pages `/`, the API `/api/`, and the reporting service `/reports/`.
3. Write an Nginx configuration with `location`, `proxy_pass`, `try_files`, forwarded headers, timeouts, and trailing `/` URL handling.
4. Explain why upstream hostnames are **Compose service names**, not `localhost` or fixed container IP addresses.
5. Organize networks so Nginx only sees the HTTP backends it needs while MariaDB sits solely on the data network; avoid publishing the DB to the host.
6. Combine Docker Compose `services`, `networks`, `volumes`, `secrets`, `environment`, `healthcheck`, and `depends_on` in a reproducible lab.
7. Verify end-to-end via browser/`curl`, smoke tests, `nginx -t`, `docker compose config`, `ps`, and `logs`.
8. Diagnose `404`, `502 Bad Gateway`, `503`, wrong base path, wrong port, DNS errors, recreated upstreams, CORS, DB data, and permission errors.
9. Identify responsibilities a **reverse proxy does not solve on its own**: user authentication, SQL authorization, TLS encryption, data persistence, business retries, and Docker daemon security.

> Practice scope: Docker Compose v2, Linux containers, Nginx, Python, and MariaDB. The lab is configured for HTTP on **dev-machine loopback**; it is not a production setup with full TLS, authentication, rate limiting, and observability. Images use illustrative tags; before real deployments, verify versions, apply controlled updates, and consider pinning digests.

## 1. What Is a Reverse Proxy and Why Do Multi-Tier Apps Need It?

A **forward proxy** typically represents the client side when reaching external services. A **reverse proxy** represents the server side: clients call the gateway, and the gateway serves content directly or forwards requests to an appropriate upstream. Users never need to know the individual addresses or ports of backend processes.

### Without a Reverse Proxy

~~~text
Browser ── http://localhost:3000 ──> Frontend
   ├───── http://localhost:8000 ──> API
   └───── http://localhost:9000 ──> Reports
                                      API ──> Database
~~~

Common drawbacks:

- The browser must know multiple hosts/ports, making mismatches between dev, CI, and staging likely.
- When the frontend runs on a different origin from the API, the browser enforces CORS policies.
- Multiple services publish unnecessary host ports.
- It is harder to centralize TLS, logging, request limits, or path/hostname-based routing.
- An internal service that never needs direct host access may be published by mistake.

### With a Reverse Proxy

~~~mermaid
flowchart LR
    Browser["Browser / curl"]
    Host["127.0.0.1:8080<br/>published host port"]
    Gateway["gateway:80<br/>Nginx"]
    Static["Static site<br/>/usr/share/nginx/html"]
    API["api:8000<br/>Python API"]
    Reports["reports:9000<br/>Python Reports"]
    DB["db:3306<br/>MariaDB + volume"]

    Browser --> Host --> Gateway
    Gateway -->|"/"| Static
    Gateway -->|"/api/*"| API
    Gateway -->|"/reports/*"| Reports
    Reports -->|"internal HTTP"| API
    API -->|"SQL, data network"| DB
~~~

In this model, a client calls:

| URL seen by client | How Nginx handles it | Actual target |
|---|---|---|
| `GET /` | Serves static file | `site/index.html` mounted into Nginx. |
| `GET /api/orders` | Reverse-proxies to API | `GET http://api:8000/orders`. |
| `POST /api/orders` | Forwards HTTP method/body | `POST http://api:8000/orders`. |
| `GET /reports/summary` | Reverse-proxies to Reports | `GET http://reports:9000/summary`. |
| `GET /assets/logo.svg` | Serves static file if present | `site/assets/logo.svg`; 404 if missing. |

**One entry point does not mean one container does everything.** Nginx acts as the HTTP entry point; the API application handles business logic; Reports aggregates summaries; the database manages data and transactions.

## 2. Routing Rules: Path, Upstream, and Service Name

In Docker Compose, a service name is a logical address provided by Docker DNS within a **shared network**. If Nginx and the API both connect to `app_net`, Nginx can call `http://api:8000`. `8000` is the port **inside the API container**, not host port 8080.

### Do Not Use the Gateway's `localhost` to Find the API

Wrong configuration:

~~~nginx
location /api/ {
    proxy_pass http://localhost:8000/;
}
~~~

Here `localhost` refers to the **gateway container running Nginx**, not the API container. If nothing inside Nginx listens on port 8000, requests receive `502 Bad Gateway`.

Correct configuration in principle:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Requirements: the `api` service must exist, listen on `0.0.0.0:8000` inside its container, and **share the appropriate network** with `gateway`.

### Do Not Rely on Fixed Container IPs

A container's IP can change when recreated. Compose lets services find each other by logical name on the shared network. Instead of writing an IP like `172.20.0.5` in the Nginx config, use the hostname `api`.

However, **Docker DNS may update the IP while the Nginx process continues holding the upstream address resolved when loading its config**. Thus service-name DNS avoids hardcoding IPs in config files, yet you still need a strategy for Nginx to re-resolve or reload when an upstream is recreated. We will examine this specifically near the end of the lesson.

## 3. Trailing `/` in `location` and `proxy_pass` Determines the Backend URL

This is a common source of bugs when reverse-proxying an API under an `/api/` prefix.

### Case Used in the Lab

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

With this syntax, Nginx replaces the matched `/api/` prefix with the `/` in `proxy_pass`:

~~~text
Client:  GET /api/orders
                     │
                     ▼
Backend: GET /orders
~~~

Because the lab backend **defines the `/orders` route**, this is the desired behavior.

### Case Missing the Trailing `/` After the Upstream

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

When `proxy_pass` has no URI/path attached, Nginx normally forwards the original request URI without stripping the prefix. With `GET /api/orders`, the backend receives `/api/orders` and returns `404` if its code only handles `/orders`.

| Nginx declaration | Client URL | Path upstream typically receives |
|---|---|---|
| `location /api/` + `proxy_pass http://api:8000/;` | `/api/orders` | `/orders` |
| `location /api/` + `proxy_pass http://api:8000;` | `/api/orders` | `/api/orders` |
| `location /reports/` + `proxy_pass http://reports:9000/;` | `/reports/summary` | `/summary` |

Actual Nginx behavior also depends on rewrites, regex locations, or variables inside `proxy_pass`. Do not apply this table blindly to more complex configurations. Whenever changing routes, test real requests and inspect upstream logs.

### Handling Exact `/api` or `/reports` Requests

`location /api/` explicitly matches a prefix ending with a slash. To avoid ambiguity, the lab includes exact redirects:

~~~nginx
location = /api {
    return 308 /api/;
}

location = /reports {
    return 308 /reports/;
}
~~~

`308` preserves the HTTP method/body better than redirects that some clients convert from POST to GET. Even so, API clients should still use the **canonical path** rather than relying on redirects to fix requests.

## 4. Network Diagram and Tier Privilege Boundaries

The lab stack has two networks:

~~~mermaid
flowchart TB
    Client["Host/browser<br/>127.0.0.1:8080"]
    subgraph AppNet["app_net — internal HTTP network"]
      Gateway["gateway<br/>Nginx :80"]
      API["api<br/>Python :8000"]
      Reports["reports<br/>Python :9000"]
      Smoke["smoke<br/>tests profile"]
    end
    subgraph DataNet["data_net — internal: true"]
      APIDB["api<br/>same service"]
      DB["db<br/>MariaDB :3306"]
    end

    Client -->|"ports only on gateway"| Gateway
    Gateway --> API
    Gateway --> Reports
    Smoke --> Gateway
    Reports --> API
    API --- APIDB
    APIDB --> DB
~~~

**`api` is a single container connected to two networks**, even though the diagram draws two nodes for clarity. Nginx and Reports connect only to `app_net`; the database connects only to `data_net` and publishes no host port. Reports must call the API for aggregated data and has no reason to receive SQL passwords.

Boundaries to keep clear:

- **`ports`**: publishes a container port to a host address. Only `gateway` uses `ports` in the lab.
- **`networks`**: lets services share communication paths and internal DNS. Does not grant application-level permissions or security certification.
- **`internal: true`**: restricts external connectivity from `data_net` via Docker's mechanism, but is **not an all-powerful firewall** or defense against anyone with Docker administrative access.
- **`secrets`**: provides SQL credentials to `api`/`db`; Nginx and Reports **do not receive** database secrets.
- **`volumes`**: persists MariaDB data; distinct from secret provisioning and not a substitute for backups.
- **`healthcheck` and `depends_on`**: coordinate readiness at startup; they do not guarantee connections or queries succeed indefinitely afterward.

### Why Not Publish the DB Port?

Browsers have no need to talk to MariaDB. The API connects via `db:3306` on `data_net`. Adding `ports: ["3306:3306"]` to the DB just to make Nginx work solves the wrong problem, increases attack surface, and invites host port conflicts.

If an administrator needs DB access in another environment, design a dedicated administrative path with SQL authentication, least privilege, network policies, and auditing—never leave a public port open by default.

## 5. Complete Lab: Nginx + Static Site + API + Reports + MariaDB

This lab serves multiple components through a **single HTTP gateway**:

- An HTML page served by Nginx from the `site` directory.
- A Python API providing `GET /orders`, `POST /orders`, `GET /healthz` and running real queries against MariaDB.
- Python Reports calling the API via `http://api:8000/orders` to summarize order counts by status.
- MariaDB initializing tables and seed data in a **fresh volume**.
- A `smoke` job in profile `tests` calling the **gateway** and verifying real end-to-end paths.
- Secrets provided to `api` and `db` as needed; no passwords placed in YAML.

You do not need Python or MariaDB installed on the host to run the containers; you need Docker Engine/Compose, image pull access, and a tool to create files.

### 5.1. Project Structure

~~~text
multi-tier-proxy-lab/
├── compose.yaml
├── .env
├── .gitignore
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── reports/
│   └── app.py
├── db/
│   └── init/
│       └── 01-seed.sql
└── secrets/
    ├── db_password.txt
    └── db_root_password.txt
~~~

### 5.2. Preparing Secret Files

Bash example on Linux/macOS/WSL using OpenSSL:

~~~bash
mkdir -p nginx site api reports db/init secrets
umask 077
openssl rand -hex 24 > secrets/db_password.txt
openssl rand -hex 24 > secrets/db_root_password.txt
~~~

On Windows/PowerShell, create two UTF-8 files containing separate random values with an appropriate secret tool and set ACLs so unauthorized users cannot read them. Never deploy fixed demo passwords to the Internet.

Create `.gitignore`:

~~~gitignore
secrets/
.env.local
__pycache__/
*.pyc
~~~

And `.env` containing only non-sensitive values:

~~~dotenv
WEB_PORT=8080
~~~

`.gitignore` does not encrypt files and does not revoke passwords that were previously committed. For real projects, control secret sources/CI, rotate credentials, and audit via dedicated processes.

## 6. Nginx Gateway Configuration

### 6.1. `nginx/default.conf`

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Avoid ambiguity between /api and /api/.
    location = /api {
        return 308 /api/;
    }

    # Client /api/orders becomes /orders at the Python API.
    location /api/ {
        proxy_pass http://api:8000/;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }

    location = /reports {
        return 308 /reports/;
    }

    # /reports/summary becomes /summary at Reports.
    location /reports/ {
        proxy_pass http://reports:9000/;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 15s;
    }

    # Missing asset files must return 404, not HTML by mistake.
    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    # Homepage and fallback for client-side frontend routes.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Key design choices:

- `root` and `try_files` allow Nginx to **serve static files directly** without needing a frontend development server.
- `/api/` and `/reports/` have separate prefix blocks so API requests do not fall through to HTML fallback.
- `proxy_pass http://api:8000/;` and `proxy_pass http://reports:9000/;` use internal Compose hostnames and rewrite paths to match the backends.
- `proxy_set_header Host` and `X-Forwarded-*` pass request origin metadata. Backends must configure **which proxies are trusted** before using those headers for client IPs, HTTPS detection, or authorization.
- `proxy_connect_timeout` bounds upstream connection setup; `proxy_read_timeout` bounds the wait between successive reads from the response per Nginx semantics. They are not a single total timeout for an entire HTTP request.
- `/assets/` returns `404` when a file is missing rather than serving `index.html` with the wrong `Content-Type` and meaning.

Because this is a local lab, Nginx listens on HTTP port 80 **inside** the container; the Compose port mapping binds the host port to `127.0.0.1`. Production normally requires TLS, safely managed certificates, HTTP→HTTPS redirects, and proxy configuration behind any cloud load balancer.

### 6.2. `site/index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose multi-tier</title>
  <style>
    body { font: 16px/1.5 system-ui, sans-serif; max-width: 780px;
           margin: 2rem auto; padding: 0 1rem; }
    pre { padding: 1rem; background: #f3f4f6; white-space: pre-wrap; }
    button { padding: .55rem 1rem; }
  </style>
</head>
<body>
  <h1>Compose multi-tier</h1>
  <p>A single Nginx entry point for static pages, API, and reports.</p>
  <button id="refresh" type="button">Reload data</button>
  <h2>Orders via /api/orders</h2>
  <pre id="orders">Loading...</pre>
  <h2>Report via /reports/summary</h2>
  <pre id="summary">Loading...</pre>

  <script>
    async function getJson(path) {
      const response = await fetch(path);
      if (!response.ok) {
        throw new Error(path + " returned HTTP " + response.status);
      }
      return await response.json();
    }

    async function refresh() {
      for (const [path, elementId] of [
        ["/api/orders", "orders"],
        ["/reports/summary", "summary"]
      ]) {
        const element = document.getElementById(elementId);
        try {
          const data = await getJson(path);
          element.textContent = JSON.stringify(data, null, 2);
        } catch (error) {
          element.textContent = "Error: " + error.message;
        }
      }
    }

    document.getElementById("refresh").addEventListener("click", refresh);
    refresh();
  </script>
</body>
</html>
~~~

Here, JavaScript calls **paths relative to the current origin**: `/api/orders` and `/reports/summary`. Because the browser also loads `/` from the same scheme/host/port, the lab needs no custom CORS rules for these two endpoints.

The code uses `textContent` to render JSON rather than injecting backend strings via `innerHTML`. This reduces XSS risk in a simple example, though it **does not make an unauthenticated application secure**.

## 7. Python API Running Real MariaDB Queries

### 7.1. `api/requirements.txt`

~~~text
PyMySQL==1.1.1
~~~

`PyMySQL` is a Python driver for MariaDB/MySQL. Pinning one package keeps the lab predictable, though it is not a full lockfile with hashes or pinned base-image digests for bit-for-bit production reproducibility.

### 7.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

We `COPY` requirements before source code so build caching preserves the dependency installation layer if only `app.py` changes. `EXPOSE` is image port metadata and **does not publish** the port to the host.

### 7.3. `api/app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json
import os

import pymysql
from pymysql.cursors import DictCursor

DB_PASSWORD = Path(
    os.environ["DB_PASSWORD_FILE"]
).read_text(encoding="utf-8").strip()


def open_db():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ["DB_USER"],
        password=DB_PASSWORD,
        database=os.environ["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=3,
        read_timeout=5,
        write_timeout=5,
    )


def list_orders():
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, item, status FROM orders ORDER BY id"
            )
            return cursor.fetchall()
    finally:
        conn.close()


def check_db():
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            # Verify the demo schema as well, not just the DB TCP port.
            cursor.execute("SELECT COUNT(*) AS total FROM orders")
            return cursor.fetchone()["total"]
    finally:
        conn.close()


def add_order(item):
    conn = open_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO orders (item, status) VALUES (%s, %s)",
                (item, "pending"),
            )
            return cursor.lastrowid
    finally:
        conn.close()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/healthz":
                check_db()
                self.respond(200, {"status": "ready"})
            elif path == "/orders":
                self.respond(200, {"orders": list_orders()})
            else:
                self.respond(404, {"error": "not found"})
        except (pymysql.MySQLError, OSError) as exc:
            print("DB read failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "database unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/orders":
            self.respond(404, {"error": "not found"})
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048:
                self.respond(400, {"error": "invalid body size"})
                return

            data = json.loads(self.rfile.read(size))
            item = data.get("item") if isinstance(data, dict) else None
            if not isinstance(item, str) or not 1 <= len(item) <= 80:
                self.respond(400, {"error": "invalid item"})
                return

            new_id = add_order(item)
            self.respond(
                201, {"id": new_id, "item": item, "status": "pending"}
            )
        except (ValueError, UnicodeDecodeError):
            self.respond(400, {"error": "invalid JSON or length"})
        except (pymysql.MySQLError, OSError) as exc:
            print("DB write failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "database unavailable"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Explanation:**

- The API listens on `0.0.0.0:8000` so Nginx in another container can reach it. If the API only binds `127.0.0.1:8000` inside its own container, the gateway cannot connect over the Compose network.
- `DB_HOST=db` is the MariaDB service name on `data_net`. The API connects via Docker DNS—no host port or fixed container IP.
- `DB_PASSWORD_FILE` holds only the **mounted secret path**, not the plaintext password. The API reads the file explicitly; Compose does not automatically convert `_FILE` into credential contents for every app.
- `GET /healthz` executes `SELECT COUNT(*) FROM orders`. Thus the API healthcheck only passes when the DB accepts connections with the right user and the demo table exists. The DB's own healthcheck only measures readiness per MariaDB's script; API readiness checks the API's own conditions.
- `INSERT` uses SQL `%s` placeholders with separate parameters instead of concatenating untrusted `item` values directly into SQL.
- `POST /orders` intentionally **has no authentication** in the lab. Use locally with demo data only; write endpoints in production need auth/authorization, request limits, input validation, logging, and CSRF protections appropriate to the architecture.
- Each request opens and closes a connection for simplicity; production should use connection pooling, a production server framework, graceful shutdown, transactions, and proper observability.
- The secret is read once at process startup; rotating credentials requires updating the DB and restarting/reloading consumers in a controlled sequence, not just editing the secret file.

## 8. Reports Service Calls the API Only, Never SQL

The Reports service illustrates another tier: it generates summaries from the **API's internal HTTP contract**, rather than getting direct MariaDB access.

### 8.1. `reports/app.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from urllib.parse import urlsplit
import json
import os

API_BASE = os.environ.get("API_BASE", "http://api:8000").rstrip("/")


def summarize():
    with urlopen(API_BASE + "/orders", timeout=4) as response:
        data = json.load(response)

    orders = data["orders"]
    counts = {}
    for order in orders:
        status = order["status"]
        counts[status] = counts.get(status, 0) + 1

    return {"total": len(orders), "by_status": counts}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.respond(200, {"status": "running"})
            return

        if path != "/summary":
            self.respond(404, {"error": "not found"})
            return

        try:
            self.respond(200, summarize())
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print("Report upstream failure:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "API unavailable"})

    def log_message(self, fmt, *args):
        print("reports:", fmt % args, flush=True)


if __name__ == "__main__":
    print("Reports listening on 0.0.0.0:9000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
~~~

Reports receives `API_BASE=http://api:8000` from runtime environment variables. It **does not need** `DB_HOST`, `db_password`, or `data_net`.

Distinguish the two checks:

- Reports' `GET /healthz` only proves the **Reports HTTP process is serving** (shallow liveness), not whether the API is reachable.
- `GET /summary` calls the API to aggregate orders. If API/DB fails, Reports may remain healthy while `/summary` returns 503. Our smoke test verifies the **gateway → Reports → API → DB** path instead of trusting health status alone.

## 9. MariaDB Seed and Persistent Data

### 9.1. `db/init/01-seed.sql`

~~~sql
CREATE DATABASE IF NOT EXISTS app;
USE app;

CREATE TABLE IF NOT EXISTS orders (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    item VARCHAR(80) NOT NULL,
    status VARCHAR(24) NOT NULL
);

INSERT INTO orders (item, status) VALUES
    ('Notebook', 'pending'),
    ('Keyboard', 'done');
~~~

The official MariaDB Docker image processes files in `/docker-entrypoint-initdb.d/` when **initializing a fresh datadir per its entrypoint behavior**. Key points:

- The script initializes the table and demo rows on an empty volume.
- Once the DB volume **already holds data from a prior run**, editing `01-seed.sql` or restarting the container **will not re-run the seed script**.
- Never rely on seed scripts as a production database migration mechanism. Use dedicated migration tools and schema versioning/rollback procedures.
- `docker compose down -v` removes the volume and causes the DB to re-initialize from scratch on the next `up`, but **that deletes data** and must only be done on confirmed disposable labs.

DB data lives at `/var/lib/mysql` in a named volume. The SQL seed file sits on the host and is mounted read-only into the DB container; it is not where ongoing transactional data is stored.

## 10. Complete `compose.yaml`

~~~yaml
name: multi-tier-proxy-lab

services:
  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site:/usr/share/nginx/html:ro
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
      reports:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: multi-tier-proxy-api:local
    environment:
      DB_HOST: db
      DB_PORT: "3306"
      DB_NAME: app
      DB_USER: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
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
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 8
      start_period: 10s

  reports:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-u", "/srv/app.py"]
    environment:
      API_BASE: http://api:8000
    volumes:
      - ./reports/app.py:/srv/app.py:ro
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/healthz', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
      - ./db/init/01-seed.sql:/docker-entrypoint-initdb.d/01-seed.sql:ro
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - app_net
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        from urllib.request import urlopen

        with urlopen("http://gateway/", timeout=5) as response:
            assert b"Compose multi-tier" in response.read()

        with urlopen("http://gateway/api/orders", timeout=5) as response:
            orders = json.load(response)["orders"]
            assert any(order["item"] == "Notebook" for order in orders)

        with urlopen("http://gateway/reports/summary", timeout=5) as response:
            report = json.load(response)
            assert report["total"] >= 2
            assert "by_status" in report

        print("smoke passed")

networks:
  app_net:
  data_net:
    internal: true

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

### Reading the Configuration by Responsibility

| Component | Networks | Has host `ports`? | Secret grants | Data/health |
|---|---|---|---|---|
| `gateway` | `app_net` | Yes, `127.0.0.1:8080 → :80` | None | Static files + read-only config mount; healthcheck GET `/`. |
| `api` | `app_net` and `data_net` | No | `db_password` | SQL against DB; healthcheck queries `orders` table. |
| `reports` | `app_net` | No | None | Calls API HTTP; separate HTTP process healthcheck. |
| `db` | `data_net` (internal) | No | `db_password` and `db_root_password` | Named volume `db_data`; MariaDB healthcheck. |
| `smoke` | `app_net` | No | None | On-demand job testing gateway, API, and Reports. |

**API, Reports, and DB need no `ports`.** Containers on the same network reach **container ports** directly. `EXPOSE` or `expose` is also unnecessary for services to communicate over user-defined networks; they mainly document ports and do not publish host ports.

### Dependency Order

~~~mermaid
flowchart TD
    DB["db<br/>MariaDB healthy"]
    API["api<br/>SELECT orders healthy"]
    Reports["reports<br/>HTTP process healthy"]
    Gateway["gateway<br/>Nginx healthy"]
    Smoke["smoke<br/>one-shot test"]
    DB -->|"service_healthy"| API
    API -->|"service_healthy"| Reports
    API -->|"service_healthy"| Gateway
    Reports -->|"service_healthy"| Gateway
    Gateway -->|"service_healthy"| Smoke
~~~

`depends_on` orders **startup**, and does not automatically fix connections if containers are recreated or a dependency crashes later. Real application code needs retries/reconnection, and the gateway needs a way to refresh upstream DNS when endpoints change.

## 11. Bringing Up the Stack and Verifying Each Tier

### 11.1. Pre-Run Checks

From `multi-tier-proxy-lab`:

~~~bash
docker compose version
docker compose config --quiet
docker compose config
docker compose config --services
~~~

In the rendered output, confirm:

- Host port mapping exists only on `gateway`.
- `api` is on both `app_net` and `data_net`; `db` is only on `data_net`.
- `db_password` is granted only to `api` and `db`; root password only to `db`.
- `proxy_pass` **is not part of `docker compose config`** because it lives in the mounted Nginx file; check that separately with `nginx -t` once the container runs.
- `WEB_PORT` interpolates properly from `.env`/shell.

Note that `config` displays interpolated environment/args for the project; never send output containing credentials to public logs in real systems.

### 11.2. Starting Up

~~~bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=100 db api reports gateway
~~~

With a fresh MariaDB volume, database initialization and seeding take some time. Rely on healthchecks and logs instead of blindly running `sleep 30`.

Expected progression:

1. Compose creates networks, volume, and dependent containers.
2. MariaDB initializes its datadir, `app` account, database, and runs `01-seed.sql` because the volume is empty.
3. `api` starts once `db` is healthy; the API healthcheck queries the `orders` table.
4. `reports` starts once `api` is healthy; Reports' healthcheck verifies its HTTP process.
5. Nginx `gateway` starts once `api`/`reports` meet their conditions; Nginx loads its config and resolves upstreams over `app_net`.
6. `smoke` has not started because it belongs to profile `tests`.

`docker compose up -d` succeeding does not prove the entire browser flow works; run the HTTP checks below.

### 11.3. Checking the Loaded Nginx Config

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -T
~~~

`nginx -t` validates syntax/loadability; `nginx -T` prints the effective configuration, useful when suspecting a config file wasn't mounted properly. Neither **replaces real HTTP requests**. In production, `nginx -T` output may contain endpoint details, paths, or even secrets if misconfigured; redact before sharing.

If Nginx fails to start because of a config error, `exec` cannot run; inspect:

~~~bash
docker compose ps -a
docker compose logs --tail=100 gateway
~~~

Fix `nginx/default.conf` on the host and bring `gateway` back up with the appropriate Compose command. Never edit files inside the container expecting changes to survive recreation.

### 11.4. Testing the Single Entry Point from the Host

With `WEB_PORT=8080`:

~~~bash
docker compose port gateway 80

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary
~~~

Expected:

- `GET /` returns HTTP 200 with HTML containing `Compose multi-tier`.
- `GET /api/orders` returns JSON containing the two seeded orders `Notebook` and `Keyboard`.
- `GET /reports/summary` returns JSON with `total: 2` and `pending`/`done` counts if the volume started empty before seeding.
- Host ports 8000, 9000, or 3306 do not need to be reachable; those are internal container ports.

If `WEB_PORT` was changed, e.g. 8081, check `docker compose port gateway 80` and update the host URL accordingly. Do not change Nginx's upstream URL to `api:8081`; the backend still listens on `8000` inside the Compose network.

### 11.5. Testing `POST` Through the Proxy and Data Persistence

Send a demo order through the **gateway**, not directly to the API:

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  -d '{"item":"Pen"}' \
  http://127.0.0.1:8080/api/orders
~~~

Expected HTTP `201` with a JSON body containing a new `id` and `status: pending`.

Then:

~~~bash
curl -fsS http://127.0.0.1:8080/api/orders
curl -fsS http://127.0.0.1:8080/reports/summary
~~~

`/api/orders` now includes `Pen`, and `/reports/summary` increases `total` accordingly. This proves multiple tiers worked together:

~~~text
POST /api/orders (host)
  → Nginx gateway /api/ strips prefix
  → API /orders
  → SQL INSERT MariaDB
  → named volume db_data

GET /reports/summary (host)
  → Nginx gateway /reports/ strips prefix
  → Reports /summary
  → Reports HTTP GET api:8000/orders
  → API SQL SELECT MariaDB
  → Reports aggregates JSON
~~~

**This is a deeper business test than the gateway healthcheck.** The gateway can report healthy because `GET /` serves HTML even if API/DB have stopped working.

### 11.6. Running the Smoke Test on the Internal Network

~~~bash
docker compose --profile tests run --rm -T smoke
~~~

Expected:

~~~text
smoke passed
~~~

The `smoke` job calls the gateway via hostname `gateway` on `app_net`, testing HTML, API, and Reports. `depends_on.gateway: service_healthy` orders startup, while the **assertions** inside the job determine pass/fail.

You can also run the job directly:

~~~bash
docker compose run --rm -T smoke
~~~

On Compose versions supporting targeting a profiled service by name, `smoke` can run even without enabling the profile flag. Profiles are a service-selection tool, not a security access control.

## 12. Inspecting Internal Flows and Catching Network/Port Mistakes

When a request from host to gateway fails, pinpoint **which tier failed**.

### 12.1. Gateway Calling API and Reports via Internal DNS

With an Nginx Alpine image that has BusyBox `wget`:

~~~bash
docker compose exec -T gateway \
  wget -q -O - http://api:8000/healthz

docker compose exec -T gateway \
  wget -q -O - http://reports:9000/summary
~~~

If the gateway reaches internal upstreams fine yet host `curl :8080` fails, inspect port mappings, Nginx `location`, `proxy_pass`, response headers, or host firewalls.

If the gateway cannot reach `api:8000`, inspect:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api gateway
~~~

Verify both services share `app_net` and the API is listening on `0.0.0.0:8000` without crashing.

### 12.2. API Calling Database over `data_net`

Run DNS/TCP checks from `api`:

~~~bash
docker compose exec -T api python -c \
  "import socket; print(socket.gethostbyname('db'))"

docker compose exec -T api python -c \
  "import socket; s=socket.create_connection(('db',3306), timeout=3); print('db TCP reachable'); s.close()"
~~~

These two checks only prove DNS and TCP reachability. In this lab, the API's `GET /healthz` runs an **actual `SELECT`** using the `app` credentials, verifying database and table readiness as well.

### 12.3. Reports Should Not Need Direct SQL Access

Reports sits on `app_net` with `API_BASE=http://api:8000`. It does not join `data_net`, receives no DB password, and never calls `db:3306`. If Reports starts asking for the DB root password just to count orders, that is a sign of poor tier boundary separation.

**Yet do not treat the network as the sole authorization layer.** Reports can call the API, so in real products the API must still enforce authentication/authorization on sensitive endpoints. Network separation reduces direct paths; it does not replace application security.

## 13. Verifying Data Durability and Understanding Seed Limits

Run:

~~~bash
docker compose down
docker compose up -d --build
curl -fsS http://127.0.0.1:8080/api/orders
~~~

By default, `down` stops and removes project containers and networks while **preserving named volume `db_data`**. The previously inserted `Pen` order must still exist if the volume is intact and the SQL insert committed.

If only the two initial seed orders appear and `Pen` is gone, investigate:

- Was the volume deleted by `down -v`, `prune`, or another admin action?
- Did the project name or volume name change between runs?
- Is MariaDB mounted at the right path `db_data:/var/lib/mysql`?
- Are you connected to the wrong database or Docker context?
- Did the earlier `POST` request actually return 201 and commit SQL?

**Never** run `docker compose down -v` just to "make seed SQL run again" when data needs to be kept. Production requires backups, restore testing, migrations, and retention policies.

## 14. A Reverse Proxy Does Not Automatically Solve Readiness or Post-Startup Upstream Failures

### 14.1. Gateway Healthcheck Can Stay Healthy When the API Fails

The lab's gateway healthcheck hits `http://127.0.0.1/`—Nginx serving the HTML file. If the API or MariaDB fails after the gateway has started:

- `GET /` can still return 200.
- `GET /api/orders` can return 502 if Nginx cannot connect to the API, or 503 if the API reports a DB error.
- `GET /reports/summary` can return 503 because Reports cannot reach the API.
- `docker compose ps` can still report `gateway` as healthy.

This is **intentional per-tier health separation**, not necessarily a broken healthcheck. To verify the whole application path works, run smoke/integration tests against the gateway.

### 14.2. `depends_on: service_healthy` Only Orders Startup

`depends_on` does not keep DB and API healthy forever. If MariaDB restarts, the API must handle errors/retries, real apps need connection pools that reconnect, and Reports must handle HTTP 503 gracefully.

Similarly, recreating a backend means Nginx needs updated upstream address information when configured with static service hostnames.

### 14.3. Changing IPs After Recreating an Upstream

Nginx configured with:

~~~nginx
proxy_pass http://api:8000/;
~~~

normally resolves the hostname when loading configuration. If `api` is recreated and receives a new container IP, Docker DNS updates to the new IP, but Nginx workers may still hold the previously resolved IP. Symptom: `api` is healthy and other services resolve `api` properly, yet the gateway returns 502 until Nginx reloads.

In the **lab**, validate and reload Nginx:

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -s reload
~~~

Or perform a controlled gateway restart:

~~~bash
docker compose restart gateway
~~~

This is a lab observation/recovery step, **not a zero-downtime production strategy**. For backends that frequently scale or recreate, consider configuring Nginx with dynamic DNS resolution via Docker's `127.0.0.11` resolver according to your Nginx version and `proxy_pass` semantics, or use a reverse proxy/service discovery solution built for dynamic endpoints. Be sure to test **path-rewriting behavior** when switching `proxy_pass` to use variables—never copy a resolver snippet and assume `/api/` prefix stripping behaves identically.

## 15. Distinguishing HTTP Error Codes by Tier

| Observed result | Possible error source | Investigation path |
|---|---|---|
| Host cannot connect to `127.0.0.1:8080` | Gateway not running, wrong/conflicting port, publish/bind failure. | `docker compose ps -a`, `port gateway 80`, `logs gateway`. |
| `GET /` returns 200 while `/api/orders` returns 502 | Nginx cannot reach upstream API or wrong name/IP/port. | `nginx -t`, `proxy_pass`, networks, Nginx error logs, API state. |
| `/api/orders` returns 404 | Wrong prefix/trailing slash; backend lacks route; Nginx misrouted. | Check Nginx `location /api/` and `proxy_pass`; test internal HTTP directly. |
| `/api/orders` returns 503 JSON `database unavailable` | API got the request, but SQL/database/credentials failed. | `logs api db`, SQL healthcheck, DB secrets, `data_net`. |
| `/reports/summary` returns 503 JSON `API unavailable` | Reports could not fetch API data or API errored. | `logs reports api`, `API_BASE`, request `api:8000/orders`. |
| `/reports/summary` returns 502 | Nginx cannot connect to Reports. | `reports` state, hostname, port 9000, `app_net`. |
| `GET /assets/missing.js` returns 404 | Static file missing in `site/assets`. | Bind mount, file path, `try_files`. |
| Browser receives HTML on an API URL | `/api/` route missed; fell back to `index.html` or wrong proxy rewrite. | Check URL, `location`, `nginx -T`, and Content-Type. |
| API receives request but `POST` returns 400 | Invalid JSON body, missing `item`, or failed validation. | Request `Content-Type`, body, API logs; do not weaken validation blindly. |
| Page shows stale data after `POST` | Browser cache/UI not refreshed, hit wrong stack, or different DB state. | Refresh frontend, `curl` gateway directly, check project/context, volume, and logs. |
| All services healthy yet smoke fails | Healthchecks do not test full flow or business assertion failed. | Inspect smoke exit code, logs, and actual responses. |

**An HTTP code shows which tier surfaced the failure, not necessarily the root cause.** For example, 502 can come from a dead upstream, wrong port, or Nginx caching an old IP; combine multiple sources of evidence.

## 16. Headers, HTTPS, Authentication, and CORS

### 16.1. Forwarded Headers Are Not an Absolute Source of Truth

Common headers:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Meaning:

- `Host`: tells the upstream which hostname the client requested at the gateway.
- `X-Real-IP`: client IP as observed by the proxy.
- `X-Forwarded-For`: chain of proxy/client IPs, which may include values sent earlier by the client.
- `X-Forwarded-Proto`: HTTP/HTTPS scheme received by the gateway.

Applications **must never** blindly trust `X-Forwarded-For` or `X-Forwarded-Proto` from every incoming request. Define trusted proxies, control routing paths, and block direct bypass access if those headers inform security decisions.

### 16.2. HTTPS in Real Environments

The lab publishes HTTP at `127.0.0.1:8080`. Public domains generally require:

- TLS certificates from a trusted authority, renewal automation, and secure private key storage.
- An HTTPS listener on the gateway or a trusted load balancer in front of it.
- HTTP → HTTPS redirects, HSTS where appropriate, and secure cookie flags.
- Up-to-date TLS protocol/cipher policies.
- Ensuring backends know the original scheme when generating absolute URLs/redirects.

Never embed private keys directly in YAML or commit them to Git. If the gateway terminates TLS, supply only the TLS certificate/key secret to the gateway; that **does not mean the gateway also needs the DB root password**.

### 16.3. Same Origin Reduces CORS Needs, Not Authorization Needs

In the lab, frontend `/`, API `/api/`, and Reports `/reports/` share the **same browser origin**. Most `fetch` calls therefore avoid cross-origin port splits.

However:

- CORS is a browser-enforced mechanism, **not user authentication**.
- The API must still verify identity and permissions for sensitive reads/writes.
- With cookie-based authentication, proper CSRF protection is still needed; same-origin alone does not eliminate all CSRF/XSS risks.
- If public APIs use versioning or different base paths, test URLs and redirects through the gateway—not just internal upstreams.

### 16.4. Proxy Timeouts, Body Sizes, and Streaming

Do not treat `proxy_read_timeout 15s` as a universal default. Large uploads, streaming, long polling, or WebSockets require explicit policies for:

- `client_max_body_size` and application payload limits.
- `proxy_read_timeout`, `proxy_send_timeout`, and `proxy_connect_timeout`.
- Response buffering/request streaming as needed.
- `Upgrade` and `Connection` headers for WebSockets.
- Rate limiting, request ID logging, and client-disconnect handling.

This lesson uses short HTTP GET/POST calls only. Do not assume this configuration is ready for WebSockets or large file uploads.

## 17. Static Frontend Served by Nginx vs. Proxying a Frontend Server

Two frontend architectures are common.

### A. Frontend Built into Static Files

~~~text
Browser → Nginx → index.html, JS, CSS, assets
             ├→ /api/ → API
             └→ /reports/ → Reports
~~~

In the lab, Nginx mounts `./site` read-only. For built React/Vue/Svelte apps, copy `dist` assets into an Nginx image via a Dockerfile rather than bind-mounting host paths in production.

Pros: fewer processes, straightforward static caching, no frontend dev server needed at runtime. Cons: requires rebuilding the frontend on UI edits (outside dedicated dev workflows).

### B. Frontend as a Separate HTTP Service

~~~text
Browser → gateway Nginx
             ├→ /        → frontend:3000
             ├→ /api/    → api:8000
             └→ /reports/→ reports:9000
~~~

For server-side rendering (SSR) or a frontend dev server, Nginx can `proxy_pass` to `frontend`. `frontend` then also belongs on the shared network, has its own healthcheck/readiness, and does not need to publish host ports.

**Never** add `ports: 3000:3000` to `frontend` just so `gateway` can call it. The Compose network lets Nginx reach container port `3000` via `frontend:3000`.

The lab uses option A to minimize dependencies while still demonstrating multiple tiers: static site, API, Reports, and MariaDB.

## 18. Deploying, Rebuilding, Reloading, and Data Persistence

### 18.1. Editing Nginx Config

After editing `nginx/default.conf` on the host:

~~~bash
docker compose exec -T gateway nginx -t
docker compose exec -T gateway nginx -s reload
~~~

Because the file is bind-mounted, Nginx can see changes on disk. However, **Nginx does not automatically reload when the file changes**: you must run reload/restart or design an explicit reload mechanism. Run `nginx -t` first so a syntax error is not loaded into new workers.

If the container is crashing and `exec` cannot run, fix the source file on the host, then bring it back up with Compose and check logs.

### 18.2. Editing Python API Code

API source is `COPY`ed into the image by `api/Dockerfile`. Changing `api/app.py` on the host **does not update the running container automatically**. Run:

~~~bash
docker compose up -d --build api
~~~

Compose rebuilds and updates the service based on image/config changes. If `api` is recreated, watch for Nginx upstream DNS caching as noted earlier. For rapid local dev, you can add a separate override using bind mounts + auto-reload/Compose Watch, while keeping production HTTP/path/secret behavior consistent and never shipping debug servers to production.

### 18.3. Editing Seed SQL

Once the DB volume is initialized, editing `db/init/01-seed.sql` and running `restart db` **is not a migration**. You need a separate schema/data migration workflow. The init script runs per entrypoint rules only when creating a fresh database on an empty volume.

### 18.4. Stopping the Stack and Handling Named Volumes

~~~bash
docker compose down
~~~

This removes project containers and networks; named volume `db_data` is normally preserved.

~~~bash
docker compose down -v
~~~

Passing `-v` deletes `db_data`, causing **loss of order data**. Use only in disposable labs after an explicit decision to wipe data. Never copy this cleanup flag into production runbooks.

## 19. CI Workflow for Testing a Multi-Tier Flow

Simply running `docker compose up -d` and declaring integration tests passed is insufficient. Run a smoke job **through the gateway** to exercise the client-like path.

Bash example:

~~~bash
#!/usr/bin/env bash
set -u

rc=0

docker compose config -q || rc=$?

if [ "$rc" -eq 0 ]; then
  docker compose up -d --build || rc=$?
fi

if [ "$rc" -eq 0 ]; then
  docker compose --profile tests run --rm -T smoke || rc=$?
fi

if [ "$rc" -ne 0 ]; then
  docker compose ps -a
  docker compose logs --no-color --tail=120 db api reports gateway
fi

# Clean up containers/networks only; do not delete DB data by default.
docker compose --profile tests down || true
exit "$rc"
~~~

Purpose:

- `config -q` catches Compose YAML and relationship errors.
- `up -d --build` builds the API image and starts the stack following healthchecks.
- `smoke` hits Nginx, API, Reports, and real DB data; the test returns non-zero if assertions fail.
- `rc` preserves startup/test exit codes so log collection and cleanup do not mask failures.
- When running parallel CI jobs, use unique project names, distinct host ports, or omit host port publishing in a CI override if smoke runs internally.
- Ensure secrets are securely injected by the runner—never use static passwords or commit secrets.
- Every test job needs isolated seed/state; never reuse a production external volume or shared DB to "save time".

**Warning:** `docker compose config -q` can pass even with broken Nginx config because Nginx config is a separate mounted file. A thorough pipeline should also run `nginx -t` inside a suitable container and test HTTP through the gateway as shown here.

## 20. Diagnosing Along the Request Flow

When errors occur, trace from **outside inward** rather than restarting every container.

~~~mermaid
flowchart TD
    A["curl http://127.0.0.1:8080/api/orders"] --> B{"Host connects to gateway?"}
    B -->|No| C["Check ports, gateway state,<br/>host bind, and Docker context"]
    B -->|Yes| D{"Gateway routes prefix right?"}
    D -->|No, 404/HTML| E["Check location, proxy_pass,<br/>trailing slash, nginx -T"]
    D -->|Yes| F{"Gateway reaches upstream?"}
    F -->|No, 502| G["Check hostname, app_net,<br/>upstream port, and stale DNS"]
    F -->|Yes| H{"API returns 200/201?"}
    H -->|No, 503| I["Check DB health, secrets,<br/>data_net, schema, logs"]
    H -->|Yes| J["Verify JSON, DB state,<br/>Reports, and smoke test"]
    J --> K{"Business logic passes?"}
    K -->|No| L["Check logic/seed/transaction<br/>and actual queries"]
    K -->|Yes| M["Record pass within<br/>test scope"]
~~~

### Quick Command Set

~~~bash
docker compose config -q
docker compose ps -a
docker compose logs --tail=80 gateway api reports db

docker compose port gateway 80

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary

docker compose exec -T gateway nginx -t
docker compose exec -T gateway \
  wget -q -O - http://api:8000/healthz

docker compose --profile tests run --rm -T smoke
~~~

Each step answers a specific question; never change `ports`, hand the DB password to the gateway, or disable healthchecks just to silence a 502 without knowing the root cause.

## 21. Design Mistakes to Avoid When Adding a Reverse Proxy

### Mistake 1 — Thinking `expose` or `ports` Is Required for Services to Communicate

If Nginx and API share a user-defined network, Nginx can reach `api:8000` as long as the API listens properly, even with no `ports` or `expose` on the API. `ports` is mainly for direct **host** access.

### Mistake 2 — Using `localhost` for an Upstream in Another Container

`127.0.0.1` inside the Nginx container does not point to the API. Use `api:8000` and verify a shared network. In the lab, `127.0.0.1` only appears intentionally for browser → host binding or healthchecks **inside the same container**.

### Mistake 3 — Letting SPA Fallback Swallow Broken API Routes

Without a dedicated `location /api/`, API requests can fall through to `try_files ... /index.html` and return HTTP 200 HTML. Clients expecting JSON fail to parse. Tests must check `Content-Type`/body, not just HTTP status.

### Mistake 4 — Putting Every Service on the DB Network and Sharing All Secrets

Reports only needs the API, and `gateway` only needs HTTP upstreams. Giving the DB root password or direct DB network attachment to the gateway unnecessarily expands blast radius.

### Mistake 5 — Assuming the Proxy Creates Authentication Automatically

A reverse proxy can host authentication, TLS, and rate limiting if configured, yet **`proxy_pass` does not authenticate users by default**. Write endpoints in the lab omit auth strictly for local demo use; never ship them as-is to production.

### Mistake 6 — Using `depends_on` Instead of Retries and Long-Term Operations

Backends can drop connections or the DB can restart after startup. `depends_on.condition: service_healthy` does not rebuild connection pools, ensure the gateway detects new IPs, or prevent business logic failures.

### Mistake 7 — Deleting the DB Volume to Fix a Routing Bug

A `404` or `502` is usually a route/port/upstream issue, not corrupt MariaDB data. Never treat `docker compose down -v` as a "reset everything trick" and lose data.

### Mistake 8 — Caching Sensitive APIs Like Static Assets

`expires 1h` can be fine for versioned static assets. Never apply that same policy blindly to `/api/orders` or `/reports/summary` containing mutable or access-controlled user data.

## 22. Practice Exercises

### Exercise A — Design a Routing Table

Starting from the lab, add an HTTP service `notifications` listening on container port 9100. Design the `/notifications/` route in Nginx, specify which network the service should join, and decide whether `9100` needs to be published to the host.

**Pass criteria:** Proper `proxy_pass` matching backend path, service hostname, and network; no host port published just so the gateway can reach the service.

### Exercise B — Fix a Trailing `/` Bug

A backend defines `GET /orders`, yet the gateway uses:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Explain why a client calling `/api/orders` can receive 404. Fix the configuration so the backend receives `/orders` and describe how to verify via HTTP/logs.

**Sample solution:**

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

Then run `nginx -t` and test `GET /api/orders`—do not stop at seeing Nginx start up.

### Exercise C — Verify the Single Entry Point

Run the lab and capture results:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/orders
curl -i http://127.0.0.1:8080/reports/summary
~~~

**Pass criteria:** Identify which three components serve the responses and prove no separate host ports are needed for API or Reports.

### Exercise D — Analyze Database Privileges

Why is `api` attached to both `app_net` and `data_net`, `reports` only to `app_net`, and `db` only to `data_net`? Give at least three reasons the gateway does not need the DB root password.

**Pass criteria:** Distinguish network reachability, secret file grants, and SQL authentication; avoid treating `internal: true` as total security.

### Exercise E — Prove Data Durability

`POST` a new order through `/api/orders`, confirm Reports aggregates it, run `docker compose down` (without `-v`), then `up -d` and verify the order persists.

**Pass criteria:** Understand that data is persisted by MariaDB on a named volume, not by Nginx or profiles.

### Exercise F — Fix 502 After API Recreate

Suppose `docker compose up -d --build api` recreates the API container with a new IP, and Nginx returns 502 even though the API is healthy. Propose the DNS/container-state verification steps and reload Nginx as a lab recovery method. For larger systems, name an appropriate dynamic discovery strategy.

**Pass criteria:** Avoid hardcoding container IPs and do not claim a manual reload is a long-term solution for dynamic scaling.

### Exercise G — Design a Meaningful Smoke Test

Extend the smoke test to `POST /api/orders` with a unique item, check that `GET` returns the new order, and verify Reports `total` increments. Design how to prevent tests from polluting environments with real data.

**Pass criteria:** Clear end-to-end assertions, isolated test data, never overwriting/deleting production volumes.

### Exercise H — Distinguish 502, 503, and 404

Given three outputs:

~~~text
GET /api/orders → 502 HTML from Nginx
GET /api/orders → 503 JSON {"error":"database unavailable"}
GET /api/orders → 404 JSON {"error":"not found"}
~~~

Explain what each tells you—and what it does not tell you—about the root cause. Define the sequence of `config`, `ps`, `nginx -t`, `logs`, internal requests, and DB queries to investigate.

### Exercise I — Add HTTPS and Authentication per Environment

Design how to promote the lab to staging/production: domain, TLS/cert rotation, HTTP→HTTPS, cookies/CSRF, API auth, trusted proxy headers, rate limiting, observability, and DBA privileges. Specify which secret files the gateway needs and which it **does not** need.

**Pass criteria:** Never rely on `proxy_pass` for authentication or put private keys/plaintext DB passwords into Compose YAML.

### Exercise J — Choose Between Static Frontend and Frontend Service

Compare Nginx serving static `site/index.html` with Nginx proxying to `frontend:3000`. Establish selection criteria: SSR, build artifacts, dev loop, caching, healthchecks, port exposure, and CI needs.

### Exercise K — Fix a False-Positive Pipeline

A pipeline only runs:

~~~bash
docker compose up -d --build
echo "All tiers passed"
~~~

Rewrite it to run `config -q`, start the stack, validate `nginx -t`, run smoke tests through the gateway, collect logs on failure, preserve the exit code, and clean up safely.

**Pass criteria:** Never report PASS merely because containers started, and never delete volumes holding data that must be kept.

## 23. Review Questions

1. Does a reverse proxy represent the client side or the server side? How does it differ from a forward proxy?
2. In the lab, why does the browser only need to know one origin, `127.0.0.1:8080`?
3. Why is `proxy_pass http://localhost:8000/;` wrong when Nginx and the API run in separate containers?
4. Which `/` characters in `location` and `proxy_pass` make Nginx rewrite `/api/orders` to `/orders`?
5. Why should you use the service name `api` instead of a fixed container IP?
6. How can Nginx still need a reload after the API is recreated even though Docker DNS already updated?
7. Why do Nginx and Reports not need `data_net` or the DB password?
8. How do `ports`, `networks`, `secrets`, and `volumes` differ in responsibility?
9. Does `internal: true` prevent someone with Docker daemon access from reaching the DB?
10. Does a healthy `GET /` on the gateway guarantee `GET /reports/summary` passes?
11. Why is `depends_on: condition: service_healthy` only part of multi-tier readiness?
12. When the backend returns 503 JSON, why might the root cause be in the DB while Nginx is working fine?
13. How does a 502 error differ from a 404 when diagnosing routing?
14. Why can SPA fallback cause API requests to receive unexpected HTTP 200 HTML?
15. Once a DB volume already holds data, does editing `01-seed.sql` and restarting apply new seed rows?
16. Why is `down -v` dangerous when your only goal is fixing Nginx config?
17. When serving frontend and API on the same origin, are authentication and authorization still needed?
18. Why can't you blindly trust every incoming `X-Forwarded-For` header as the real client IP?
19. When should you serve static frontend files directly, and when should you proxy to a separate frontend server?
20. What endpoints or checks must CI call to prove the proxy is serving **multiple tiers**, not merely returning an HTML page?

**Key takeaway:** **A reverse proxy provides a single entry point and handles HTTP routing; Docker Compose organizes networks, services, secrets, volumes, and lifecycles behind it.** An Nginx gateway can serve static pages at `/`, route `/api/` to the API, and `/reports/` to the reporting service while keeping the database on an internal data network. Use service names instead of hardcoded IPs, check trailing slashes in `proxy_pass`, avoid publishing backend ports unnecessarily, and **verify correctness with requests from the gateway down to real data**. A reverse proxy does not replace TLS, authentication, SQL authorization, backups, business readiness, or safe handling of upstream changes.

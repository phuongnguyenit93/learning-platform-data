# Distinguishing Browser-Facing API Addresses from Inter-Container Addresses

In the **Multi-tier Applications** chapter, Docker Compose typically manages a stack of **frontend**, **API/backend**, and **database**. From the frontend running in a browser, users may call the API via a path like `/api/info` or an address like `https://app.example.test/api/info`. Inside the Docker network, however, a reverse proxy or backend service may reach the same API using the hostname **`api`** and port **`8000`**. These two call paths belong to **two different network spaces and two different name-resolution contexts**.

A classic mistake during application development is writing this in browser-executed JavaScript:

~~~javascript
fetch("http://api:8000/info")
~~~

The Compose author knows they defined an `api` service and assumes this hostname is universally reachable. In reality, that JavaScript runs inside the **browser on the user's machine**; the browser does not automatically join the Docker network and typically **cannot resolve the internal hostname `api`**. Conversely, if the frontend container calls `http://localhost:8000`, `localhost` points to **the frontend container itself**, not to the API in another container.

This lesson shows how to identify **who the client is, where it runs, and which hostname/port makes sense at that location**, and then set up a reverse proxy so the browser accesses the API on the **same origin** as the web page. You will build a Docker Compose lab with an Nginx frontend, Python API, PostgreSQL, scoped networks, a named volume, a secret, and healthchecks, then test valid and invalid addresses from the browser, host, and containers.

## 1. Three Paths That Cannot Share a Single URL Everywhere

The same application may need three distinct addresses:

| Request origin | Example address | Who understands this address? |
| --- | --- | --- |
| **Browser** opening the site on the host running Docker | `http://127.0.0.1:8080/` | Browser reaching host port `8080` published by Compose. |
| **Browser** calling the API via reverse proxy on the same site | `/api/info` → `http://127.0.0.1:8080/api/info` | Browser hitting the **same origin**; the proxy routes to the right API. |
| **Nginx/frontend container** calling the API on a Compose network | `http://api:8000/info` | Docker DNS resolves `api` for containers sharing a network with the API service. |
| **API container** calling PostgreSQL | `db:5432` | Docker DNS resolves `db` on the data network shared by API and DB. |
| **App running directly on the host** calling a separately published API | E.g. `http://127.0.0.1:8081/info` | Valid only if the API publishes host port `8081`. |
| **User on another device** opening the site | E.g. `https://app.example.com/` | External DNS/TLS/routing; never hard-code the Docker host's `127.0.0.1` blindly. |

**Key distinction:** the hostname `api` belongs to DNS provided by Docker within the container network scope; `app.example.com` or `127.0.0.1:8080` is an endpoint the **browser** must be able to reach from the user's machine.

### Path Diagram

~~~mermaid
flowchart LR
    subgraph User["User's machine"]
        B["Browser<br/>GET /api/info"]
    end
    subgraph Host["Docker host: publish 127.0.0.1:8080"]
        P["Host port 8080"]
    end
    subgraph Engine["Docker Compose"]
        subgraph FE["backend network"]
            N["frontend: Nginx :80<br/>proxy /api/"]
            A["api: Python :8000"]
        end
        subgraph DATA["data network"]
            D["db: PostgreSQL :5432"]
            V[("Named volume db_data")]
        end
    end
    B -->|"http://127.0.0.1:8080/api/info"| P
    P --> N
    N -->|"http://api:8000/info<br/>Docker DNS"| A
    A -->|"db:5432"| D
    D --- V
~~~

In the diagram, `frontend` **does not connect directly to the database**. `api` joins both the proxy-facing network and the data network; `db` joins only the data network. This separates access tiers, though it does not replace authentication or production network policies.

## 2. `localhost` Always Depends on Where the Program Runs

`localhost` or `127.0.0.1` generally refers to the **loopback interface of the network environment executing the program**. Ask "whose `localhost`?" before using it.

- **Browser on a laptop** calling `http://localhost:8080`: that is the **laptop's** loopback. If Docker Engine/Desktop publishes `frontend` on the laptop and that port is available, the request reaches `frontend`.
- **Frontend container** calling `http://localhost:8000`: that is loopback **inside the frontend container**. It does not point to the API container.
- **API container** calling `http://localhost:8000`: that is the API itself if the process listens on port `8000`.
- **API container** calling PostgreSQL at `localhost:5432`: usually wrong when the database runs in a **separate `db` container**.
- **Browser on a phone** calling `http://127.0.0.1:8080`: that is the **phone's** loopback, not the laptop running Docker.

| Expression | Browser on Docker host | Nginx container | API container |
| --- | --- | --- | --- |
| `localhost` | Host/device running the browser | Nginx container itself | API container itself |
| `api` | Typically **unresolved** by browser DNS | Resolves if sharing a Docker network with API | API service name on the matching Compose network |
| `db` | Typically **unresolved** from browser | Unresolved if Nginx is not on the DB network | Resolves if API and DB share the data network |
| `127.0.0.1:8080` | Host published port (when Docker is on the same host) | Nginx container loopback, not host port | API container loopback, not host port |

**Exceptions can exist** if an operator configures custom DNS, host networking, proxies, or special routing. Still, those are not portable default behaviors to rely on when designing a Compose stack.

### Do Not Copy Backend Configuration URLs into Browser JavaScript

A variable like `API_URL=http://api:8000` can be completely valid for a **server-side** process inside a Docker network, yet wrong for **client-side** JavaScript executed by a browser. Reusing the same variable name `API_URL` for both frontend build time and browser runtime also causes confusion.

Use explicit context-specific names, such as:

~~~text
INTERNAL_API_URL=http://api:8000
PUBLIC_API_BASE=/api
~~~

The first is for reverse proxies or server-side clients inside the Docker network; the second is for browser JavaScript. These are **naming conventions**, not magic Docker variables; your application/proxy must be written to use them properly.

## 3. Service Names Are Resolved by Docker DNS Within Network Scope

In Compose:

~~~yaml
services:
  frontend:
    image: nginx:1.27-alpine
    networks:
      - backend

  api:
    image: python:3.12-alpine
    networks:
      - backend

networks:
  backend: {}
~~~

`frontend` can reach `api` because both services share `backend`. Normally, you do not need container IPs or fixed `container_name` values. Docker Engine manages DNS and endpoint addresses on this network.

Points to remember:

1. **The service name `api`** is the logical hostname resolved by containers on the same network.
2. **Port `8000`** is the port **the API listens on inside its container**. Docker DNS does not know which port an application uses; clients must still specify the right port/protocol.
3. If a container is recreated and its IP changes, the service hostname remains a far more reliable connection contract than hardcoding `172.x.x.x`.
4. If two services share no network, the service name may fail to resolve from the caller.
5. If a frontend reverse proxy caches a previously resolved IP, recreating the API may require **proxy re-resolution/reload** depending on configuration. Do not assume DNS updates automatically refresh every active connection or proxy cache.

### `expose` Differs from `ports`

~~~yaml
services:
  api:
    expose:
      - "8000"
~~~

`expose` documents ports intended for other containers; it **does not publish ports to the host** and is not a firewall permitting or blocking traffic. On a user-defined network, an eligible container can call a listening port on a peer if routing and policies allow it, even when `expose` is omitted. Never treat `expose` as proof that an API is locked down to authorized callers.

By contrast:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

`ports` maps **host loopback `8081` → API container `8000`**. This gives the API an extra entry path from the host; it is not required for the frontend container to call `api:8000`. When browsers or tools outside Compose do not need direct access, omitting `ports` on the API keeps the design simpler with a smaller attack surface.

## 4. Two Strategies for Browser Access to the API

### Strategy A — Browser Calls a Directly Published API

Suppose the frontend is published at:

~~~text
http://127.0.0.1:8080
~~~

and the API is published separately at:

~~~text
http://127.0.0.1:8081
~~~

Browser JavaScript could write:

~~~javascript
fetch("http://127.0.0.1:8081/info");
~~~

This **can establish TCP** when the host publishes the API, but the request is **cross-origin** because port `8081` differs from `8080`. The browser enforces CORS policy; the API must return valid CORS headers for the frontend origin, and some requests trigger `OPTIONS` preflight checks. Otherwise, you will hit CORS errors even on the same machine.

Furthermore, when users open the frontend from **another machine**, `127.0.0.1:8081` points to **the user's machine**, not the Docker host. Moving to a public domain requires configuring a public API URL, TLS, firewall rules, authentication, and CORS matching the domain/port/scheme.

**Choose this approach deliberately**, such as when frontend and backend are served from two independent public domains.

### Strategy B — Browser Calls a Relative Path Through a Reverse Proxy

Frontend and API are served under the **same public origin**:

~~~text
Browser page:           http://127.0.0.1:8080/
Browser API:            http://127.0.0.1:8080/api/info
Internal reverse proxy: http://api:8000/info
~~~

JavaScript:

~~~javascript
fetch("/api/info");
~~~

Nginx inside the `frontend` container receives the request at `/api/info` and **proxies it to the API service** via Docker DNS. The browser never needs to know the `api` hostname, container IPs, Docker networks, or internal API port. Moreover, because the browser request goes to the same scheme/host/port as the web page, it is a **same-origin request**, requiring no CORS configuration just to call this API.

| Criterion | Browser calls public API directly | Browser calls `/api` via same-origin proxy |
| --- | --- | --- |
| URL in JavaScript | Usually needs a public host and port/domain | Can use a relative path `/api/info` |
| Docker hostname `api` | Cannot be used directly in default browsers | Used internally by Nginx/containers only |
| CORS | Needed if frontend and API have different origins | Usually not needed for same-origin requests |
| Publish API to host | Needed if API is served independently | Not needed; publish only frontend/proxy |
| TLS in production | Must be configured for both frontend and public API | Can terminate TLS at edge/reverse proxy |
| Routing rules | Browser hits API endpoints directly | Proxy must configure path rewriting and headers accurately |
| Monitoring points | Both public frontend and public API | Public frontend/proxy, backend routes, and API |

The lab uses **Strategy B** because it fits a dev/integration-testing Compose stack with frontend, API, and database.

## 5. Understand Origin and CORS Before Changing Configuration

To a browser, an **origin** is defined by the tuple **(scheme, hostname, port)**. Therefore:

| Page URL | API URL | Same-origin? |
| --- | --- | --- |
| `http://127.0.0.1:8080/` | `http://127.0.0.1:8080/api/info` | Yes. |
| `http://127.0.0.1:8080/` | `http://127.0.0.1:8081/info` | No: different port. |
| `http://localhost:8080/` | `http://127.0.0.1:8080/api/info` | No: different hostname, even if same machine. |
| `https://app.example.com/` | `http://app.example.com/api/info` | No: different scheme, plus mixed-content blocking. |
| `https://app.example.com/` | `https://api.example.com/info` | No: different hostname. |
| `https://app.example.com/` | `https://app.example.com/api/info` | Yes. |

**CORS is not Docker networking.** CORS is a browser mechanism deciding whether a web page may read a cross-origin response. `curl` from the host or from a container does not enforce CORS like a browser does, so:

- `curl` succeeding while the browser reports CORS **does not prove Docker DNS is broken**.
- A browser reporting `ERR_NAME_NOT_RESOLVED` on `http://api:8000` is a **hostname unknown to the browser** issue, happening before CORS even applies.
- A browser reporting `Failed to fetch` is a generic message; check **Network/Console** in DevTools to distinguish DNS, connection, CORS, TLS, and HTTP status failures.
- Setting `mode: "no-cors"` does not make a cross-origin JSON response readable by JavaScript; the response becomes opaque.
- For cross-origin requests carrying cookies/credentials, never configure an unconditional wildcard origin; enforce explicit allowed origins and credentials policies per security requirements.

Using a same-origin reverse proxy simplifies frontend routing, but **does not replace backend authentication, authorization, CSRF protection, or access control**.

## 6. Lab: Nginx Frontend + Python API + PostgreSQL

We deploy three tiers:

1. **`frontend`:** Nginx serves `index.html` and handles `/api/*` from the browser. Only this service publishes host port `8080`; Nginx calls the API at `http://api:8000`.
2. **`api`:** Python HTTP API running on container port `8000`, not published to the host; `api` sits on both `backend` and `data` networks. The `/info` endpoint confirms the API was reached on the expected path and whether TCP to PostgreSQL succeeds.
3. **`db`:** PostgreSQL 16, only on the `data` network, using a secret password and a named data volume.
4. **`probe`:** A curl container run on demand via Compose profile `tools`, demonstrating a client **inside the Docker network** calling `api:8000` directly.

The primary focus is **tier-to-tier addressing and routing**. The API only opens a TCP socket to the DB to verify reachability—it **runs no SQL and does not prove PostgreSQL authentication**. In a real application, the API needs a database driver, least-privilege credentials, migrations, and query tests.

### 6.1. Project Structure

Create the lab directory:

~~~text
browser-api-compose-lab/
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

Prepare these directories/files **before starting** so bind mounts do not target missing paths. The secret file must come from a secure source or be generated specifically for this lab with a strong one-line test password; **never reuse production passwords, commit secrets to Git, or print secret contents during debugging**.

`.env`:

~~~dotenv
WEB_PORT=8080
~~~

`WEB_PORT` is a variable for **Compose host-port interpolation**, and is not automatically injected into all containers' environments.

### 6.2. Nginx File `frontend/nginx.conf`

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

        proxy_pass http://api:8000/;
    }
}
~~~

This Nginx file is mounted in place of the image's default server configuration. Key points:

- `listen 80` is **Nginx's port inside the container**. The frontend host port is published by Compose (default `8080`).
- `location /` serves the static website. `try_files ... /index.html` provides basic frontend route fallback.
- `location /api/` matches browser requests like `/api/info`.
- **`proxy_pass http://api:8000/;` has a trailing `/`**. With `location /api/`, Nginx replaces the `/api/` prefix with `/` when forwarding, so the backend receives **`/info`**.
- `api` is the Docker DNS hostname resolved by the **frontend container** over the `backend` network; the browser never sees this name.
- `X-Forwarded-For` and `X-Forwarded-Proto` forward proxy metadata. If an app uses forwarded headers to build URLs or identify client IPs, configure a trusted proxy list; never trust arbitrary client-supplied headers.

### Mind the Trailing Slash in `proxy_pass`

Two similar-looking Nginx configurations forward requests to different paths:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

For `GET /api/info`, the backend receives `GET /info`.

Whereas:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

Without a URI `/` after host:port, Nginx normally forwards the original request URI without stripping the prefix. For `GET /api/info`, the backend may receive `/api/info` and return `404` if its code only defines `/info`. The lab uses **the trailing-slash variant**; when designing production proxies, test URL rewriting, query strings, and framework router prefixes together.

### 6.3. Web Page `frontend/index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Browser API URL vs Docker service URL</title>
</head>
<body>
  <h1>Frontend served via Nginx</h1>
  <p>The browser calls the relative path <code>/api/info</code>.</p>
  <pre id="output">Calling API...</pre>

  <script>
    async function loadInfo() {
      const output = document.getElementById("output");
      try {
        const response = await fetch("/api/info");
        const data = await response.json();
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        output.textContent = JSON.stringify(data, null, 2);
      } catch (error) {
        output.textContent = "API request failed: " + error.message;
      }
    }
    loadInfo();
  </script>
</body>
</html>
~~~

The crucial detail is **`fetch("/api/info")`**:

- The browser takes the origin of the currently open page, e.g. `http://127.0.0.1:8080`.
- The actual browser request is `GET http://127.0.0.1:8080/api/info`.
- Nginx proxies internally to `http://api:8000/info`.
- JavaScript needs no knowledge of Docker networks and **never calls the `api` hostname directly**.

**Do not open `index.html` directly via a `file://` URL and expect the reverse proxy to work.** Open the page through Nginx at `http://127.0.0.1:8080/`; only then does the relative path `/api/info` hit the configured server/proxy.

### 6.4. Python API `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
API_NAME = os.environ.get("API_NAME", "compose-api")


def database_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = database_tcp_reachable()
            self.send_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if route == "/info":
            self.send_json(
                200,
                {
                    "api_name": API_NAME,
                    "request_path": route,
                    "db_host": DB_HOST,
                    "db_port": DB_PORT,
                    "database_tcp_reachable": database_tcp_reachable(),
                },
            )
            return

        self.send_json(404, {"error": "not_found", "request_path": route})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

Because the API executes inside a container, `DB_HOST=db` resolves via Docker DNS on the **`data` network** shared by `api` and PostgreSQL.

The API binds `0.0.0.0:8000` **inside the container** to accept connections from Nginx and the healthcheck. That **does not publish host port `8000`**. Only `ports` (or another operator-chosen network mechanism) creates an access path from outside the Docker network.

`database_tcp_reachable=true` only proves the API opened a TCP socket to `db:5432`; it does not prove SQL account login works, the schema matches, or query permissions exist. This lesson intentionally separates **network reachability** from **database authentication and business logic**.

### 6.5. Three-Tier Compose YAML

`compose.yaml`:

~~~yaml
name: browser-api-lab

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
      - data
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /opt/app
    command: ["python", "-u", "/opt/app/app.py"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      API_NAME: "compose-api"
    volumes:
      - ./api/app.py:/opt/app/app.py:ro
    networks:
      - backend
      - data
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

  frontend:
    image: nginx:1.27-alpine
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/conf.d/default.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    networks:
      - edge
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    profiles:
      - tools
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy

networks:
  edge: {}
  backend: {}
  data: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Before running**, ensure the bind-mount source files `api/app.py`, `frontend/nginx.conf`, `frontend/index.html`, and the secret exist. `api` runs non-root; `app.py` on the host needs read permissions compatible with the container process's UID.

### Service Network Map

| Service | Networks joined | Targets it needs to reach | Host port published |
| --- | --- | --- | --- |
| `frontend` | `edge`, `backend` | Calls `api:8000` over `backend` | `127.0.0.1:8080 → 80` (or other `WEB_PORT`) |
| `api` | `backend`, `data` | Receives from frontend; calls `db:5432` over `data` | **None** |
| `db` | `data` | Receives from API; writes named volume `db_data` | **None** |
| `probe` (`tools` profile) | `backend` | Calls `api:8000` for testing | **None** |

In this lab, `edge` is a Compose network named to represent the frontend boundary; it **does not** represent the Internet or add security policies on its own. Browser ingress actually enters through **`ports` on `frontend`**. Networks are only part of an isolation model; production also needs authentication, firewalls, and host policies.

**Do not put all three services onto every network just to fix a DNS error.** If `frontend` were added to `data`, it could reach the database directly over the Docker network, even though the architecture expects `frontend` to speak only to `api`.

### 6.6. Why Does Only the Database Receive the Secret?

The lab provides `db_password` to `db` so PostgreSQL can initialize. The API only tests TCP reachability, so it **does not need to read the password**. This follows **least privilege** intentionally.

For a production API running SQL queries, it needs its own database credentials, so grant the secret **only to the service that needs it**, never embed passwords in browser JavaScript, and never expose DB credentials in `/info` responses. Database credentials belong strictly server-side.

### 6.7. Environment Variables and Service DNS

`DB_HOST=db` and `DB_PORT=5432` are runtime variables for the API, not the browser frontend. Nginx uses `proxy_pass http://api:8000/` in its config file; JavaScript uses `/api/info`. The three values serve distinct contexts:

~~~text
Browser API base:       /api
Nginx upstream API:     http://api:8000
API database endpoint:  db:5432
~~~

Do not turn `http://api:8000` into `window.API_URL` in HTML or a JavaScript bundle just because Nginx can reach it.

## 7. Preflight and Running the Lab

### 7.1. Checking Source Files and the Compose Model

Inside `browser-api-compose-lab`:

~~~bash
test -f ./frontend/index.html
test -f ./frontend/nginx.conf
test -f ./api/app.py
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

In an interactive shell, `test` only returns a non-zero exit code on failure; in CI, use scripts that fail on errors or `set -e` and **do not proceed with `up` if files are missing**. `docker compose config` validates syntax and `WEB_PORT` interpolation, though it does not prove Nginx can proxy to the API, that the API can read mounted files, or that PostgreSQL is ready.

On Windows PowerShell, you can use `Test-Path -PathType Leaf` and check the secret's `Length`, or prepare files with an editor. On Docker Desktop, mounts pass through VM file sharing; on a remote Docker Engine, bind-mount source paths must exist in the daemon's environment. Do not assume identical host filesystem paths across all platforms.

### 7.2. Starting the Stack

~~~bash
docker compose up -d --wait
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 api
docker compose logs --tail=50 frontend
~~~

On Compose versions supporting `--wait`, the command waits for services to become running/healthy per healthchecks; on older CLIs, run `docker compose up -d` and monitor `ps`/`logs`. The `probe` service belongs to profile `tools` and **does not start by default**.

Expected sequence:

1. PostgreSQL initializes the data directory if the named volume is empty, reads the secret password, and becomes healthy.
2. API starts after DB is healthy, opens container port `8000`, and its healthcheck probes `/health`.
3. Nginx frontend starts after API is healthy, loads the proxy config, and serves the page on container port `80`.
4. Docker publishes **only** the frontend port per `WEB_PORT` on the host's `127.0.0.1`.

Note: `depends_on` orders startup; it **does not** provide continuous retries for database/API outages after the stack is running. Real applications and reverse proxies still need proper timeouts, retry/backoff, readiness, and recovery.

### 7.3. Checking Nginx Config at Runtime

~~~bash
docker compose exec frontend nginx -t
~~~

Nginx needs valid configuration and must be able to resolve the `api` hostname at startup. If config syntax is invalid, `frontend` may fail to start; if upstream `api` does not resolve when Nginx loads its config, Nginx may also error. Therefore, do not run only `docker compose config` and assume Nginx is guaranteed valid.

## 8. Observing the Browser API URL and Docker API URL Side by Side

### 8.1. From the Browser: Use Only the Public Frontend URL

Open:

~~~text
http://127.0.0.1:8080/
~~~

The page displays JSON from `/api/info`. In the browser's DevTools **Network** tab, inspect the request:

~~~text
Request URL: http://127.0.0.1:8080/api/info
Status:      200
Origin:      http://127.0.0.1:8080
~~~

The status and origin above are **the expected results when the lab works**; DevTools may not display an explicit `Origin` request header for every same-origin GET. You can still confirm the origin from the page URL and request URL.

The API JSON looks like:

~~~json
{
  "api_name": "compose-api",
  "request_path": "/info",
  "db_host": "db",
  "db_port": 5432,
  "database_tcp_reachable": true
}
~~~

`request_path: "/info"` shows Nginx **stripped the `/api/` prefix** before forwarding. If the backend reports `request_path: "/api/info"` or returns `404`, check the trailing slash in `proxy_pass`.

From the host you can also test:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/health
docker compose port frontend 80
~~~

These commands hit the **host published port**; Docker forwards to Nginx, which then calls the API.

### 8.2. From the Probe Container: Use the Docker Service Hostname

~~~bash
docker compose --profile tools run --rm probe -fsS http://api:8000/info
~~~

This creates a utility container on the `backend` network, where `api` is resolved by Docker DNS. Because `probe` uses the curl image, this direct test **bypasses Nginx `/api/`**. The API's own endpoint path is `/info`, not `/api/info`.

You can check the same path from inside the `frontend` container:

~~~bash
docker compose exec frontend wget -qO- http://api:8000/info
~~~

If the Nginx image includes BusyBox `wget` supporting those flags, it prints the JSON from the API. If an image lacks the tool, use `probe` instead of installing extra packages into a runtime container.

**Conclusion:** a browser request to `127.0.0.1:8080/api/info` and a container request to `api:8000/info` return the same final data, yet are **routed through different layers**. This is the core takeaway of the lesson.

### 8.3. From the API Container: Use `db:5432`

~~~bash
docker compose exec api sh -c 'id; ls -ln /opt/app/app.py'
docker compose exec api python -c "import socket; print(socket.getaddrinfo('db', 5432, type=socket.SOCK_STREAM)[0][4])"
docker compose exec api python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('db TCP connected'); s.close()"
~~~

The first command verifies runtime user/file permissions; the next two test DNS and TCP from the **API container** to the DB. The returned IP address can change across network/container recreations; never hardcode that IP in configs.

With the lab's network design, `frontend` is not on `data`, so `frontend` should not address `db:5432` directly. The API acts as the intermediary layer controlling data access.

## 9. Testing Broken Addresses to See Where Failures Happen

These are deliberate experiments in an **isolated lab**, not configurations to use in a real application.

### Mistake 1 — Browser Calls `http://api:8000/info`

Temporarily change the line in HTML:

~~~javascript
const response = await fetch("http://api:8000/info");
~~~

After saving and reloading the page, on a typical dev machine the browser will fail to resolve `api` or route to it. The API container may still be healthy and Nginx may proxy fine, yet **the browser request no longer goes through Nginx**.

Fix:

~~~javascript
const response = await fetch("/api/info");
~~~

If an internal hostname works in a browser because a company maintains custom DNS, results may differ. Still, that is not a portable Docker Compose contract, and raises public routing and TLS/CORS issues.

### Mistake 2 — Nginx Calls `localhost:8000`

Temporarily edit `nginx.conf`:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:8000/;
}
~~~

Nginx will try to connect to **the Nginx container's loopback** on port `8000`. The API runs in the `api` container, so Nginx gets `Connection refused` and the browser sees **502 Bad Gateway**. This wrong address **cannot be fixed by changing the host published port**.

Restore:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

After editing Nginx config, you must **reload/restart or recreate** Nginx to apply the changes; modifying a bind-mounted file does not make Nginx reload automatically. In the lab:

~~~bash
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
~~~

Run `nginx -t` before reloading to avoid applying a file with syntax errors. If `frontend` failed to start due to bad config, fix the file on the host and run `docker compose up -d frontend` or `restart frontend` depending on its state.

### Mistake 3 — Browser Calls `localhost:8000` Because the API Listens on 8000

JavaScript:

~~~javascript
fetch("http://localhost:8000/info");
~~~

In the lab, `api` declares **no `ports`**, so this project publishes no host port `8000`. The browser hits **host** loopback port `8000`, typically failing to connect unless some unrelated service happens to listen there—in which case you risk hitting the **wrong service**.

Do not work around this by publishing the API externally just for the browser; with a same-origin proxy, `fetch("/api/info")` is sufficient.

### Mistake 4 — Nginx Proxies the Right Hostname but Wrong Path

Suppose you remove the trailing `/` from `proxy_pass`:

~~~nginx
location /api/ {
    proxy_pass http://api:8000;
}
~~~

The `/api/info` path is preserved when forwarded to the API. The lab API only handles `/info`, so it returns **404**. Thus, hostname `api` and port `8000` are right, but **routing** is wrong. Do not blame DNS or healthchecks simply because the browser reports an error from the API.

### Mistake 5 — Swapping Host Port and Container Port

The lab declares:

~~~yaml
ports:
  - "127.0.0.1:8080:80"
~~~

for `frontend`. That does **not** make Nginx `listen 8080`; Nginx still listens on **port 80 inside its container**. And the API still listens on **8000 inside the API container**. Nginx must call `api:8000`, not `api:8080` or `api:80` just because the browser uses `8080`.

Chain to remember:

~~~text
Browser 127.0.0.1:8080
        ↓ host publishing
frontend (Nginx) :80
        ↓ Docker DNS / backend network
api :8000
        ↓ Docker DNS / data network
db :5432
~~~

## 10. When Frontend and API Must Use Two Separate Origins

Some systems intentionally deploy the frontend at `https://app.example.com` and the API at `https://api.example.com`. In that case, the browser can fetch the separate public API URL, provided these requirements are met:

- **Public DNS** for `api.example.com` resolves from user devices.
- **Valid TLS** for the API, avoiding mixed content when the frontend uses HTTPS.
- **CORS** allows only trusted frontend origins per policy; with credentials/cookies, configure `Access-Control-Allow-Credentials` and explicit allowed origins.
- **Authentication/authorization** on the API—never treat CORS as a firewall; non-browser tools can still send requests.
- **Cookie domain, `SameSite`, CSRF**, and security headers must be addressed if sessions rely on cookies.
- **API base URL configured for the browser environment**. Runtime environment variables on a frontend container do not automatically rewrite values baked into JavaScript by a bundler at build time.

Example JavaScript using a public API base:

~~~javascript
const PUBLIC_API_BASE = "https://api.example.com";
const response = await fetch(PUBLIC_API_BASE + "/info");
~~~

This is a different architecture from the same-origin lab and does not imply the browser can reach the Docker hostname `api`. For multi-environment deployments, use explicit versioning/config and test with the exact URL users open.

### Does CORS Fix Docker DNS Errors?

**No.** When a browser cannot resolve `api`, the server never receives the request to return CORS headers. Adding `Access-Control-Allow-Origin: *` on the API container will not help the browser resolve a hostname that only exists inside a Docker network. Fix the **public/browser endpoint** first, then evaluate CORS if requests truly cross two origins.

## 11. IP, DNS, and Reverse Proxy Lifecycle When Containers Are Recreated

Using service names instead of IPs reduces coupling to container IDs and network addresses. Still, reverse proxies have an important caveat:

- Nginx may resolve the `api` hostname when loading config or starting up and cache the resolved address.
- When the `api` container is recreated, Docker may assign a new IP; an Nginx instance holding the old IP can start returning 502 even though Docker DNS already holds the updated record.
- In a small lab, you can check `docker compose logs frontend` and reload/restart Nginx once the API is healthy.
- In production, design **upstream DNS re-resolution**, discovery/load-balancing mechanisms, or platform ingress suited to your Nginx version and deployment topology rather than relying on manual proxy restarts forever.

Lab scenario example:

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -i http://127.0.0.1:8080/api/info
~~~

If `api` is healthy yet Nginx returns 502, check upstream DNS/cache/reload:

~~~bash
docker compose logs --tail=80 frontend
docker compose exec frontend nginx -t
docker compose exec frontend nginx -s reload
curl -i http://127.0.0.1:8080/api/info
~~~

`--force-recreate` is used here to **simulate replacing a container**, not as a routine step every time you use the stack. It can interrupt in-flight requests. Do not run it in production without a drain, zero-downtime deployment, and rollback plan.

### `depends_on` Does Not Make Frontend Auto-Recover Every Upstream Failure

`depends_on: condition: service_healthy` controls **startup** order; it does not make Nginx continuously refresh the API's address after every recreate, nor does it retry client requests safely. The lab's frontend healthcheck only probes the static homepage; Nginx can report healthy while `/api/info` fails. Therefore, you need **end-to-end tests hitting the same URL the browser uses**.

## 12. Testing from Three Locations to Pinpoint Faults

A test inside the API container does not prove browser routing works. Maintain at least three observation points:

| Test location | Example command/URL | What it proves |
| --- | --- | --- |
| **Browser/host** | `curl -i http://127.0.0.1:8080/api/info` | Host port → Nginx → API rewrite/upstream. |
| **Frontend/probe container** | `curl http://api:8000/info` | Docker DNS `api` and internal port `8000`. |
| **API container** | TCP to `db:5432` | API has a DNS/network path to the database. |

What these three checks do **not** prove yet:

- Whether the PostgreSQL user/role can actually log in.
- Whether the API can run SQL queries against the expected schema.
- Whether backend authentication/authorization protects sensitive endpoints.
- Whether TLS and public DNS are right when deployed to a real environment.
- Whether healthchecks cover all critical business operations.

### A Baseline Diagnostic Sequence

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 frontend
docker compose logs --tail=100 api
docker compose logs --tail=100 db
docker compose exec frontend nginx -t
docker compose port frontend 80
docker compose --profile tools run --rm probe -fsS http://api:8000/info
curl -i http://127.0.0.1:8080/api/info
~~~

If `probe → api:8000/info` succeeds while browser/proxy returns 502, suspect **Nginx upstream settings, DNS caching, frontend networking, proxy config, or frontend state**. If `probe` also fails, check the API process, `backend` network, and port 8000. If the API reports the DB unreachable, inspect the `data` network, PostgreSQL readiness, hostname `db`, and credentials if SQL is in use.

## 13. When Should You Publish the API Port to the Host?

In some dev workflows, a developer wants to call the API directly from Insomnia/Postman or a service **running on the host**, bypassing Nginx. You can add a host binding in a dev configuration:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

This is an **optional variant**, not part of the main lab `compose.yaml`. When applied, the API has two entry points:

~~~text
From Nginx container:     http://api:8000/info
From host tools:          http://127.0.0.1:8081/info
From same-origin browser: /api/info via frontend :8080
~~~

If the browser calls `http://127.0.0.1:8081/info` directly from a page at `http://127.0.0.1:8080`, the request becomes **cross-origin** due to the differing port. Nothing is wrong with the Docker port mapping, but the API needs an appropriate CORS policy for browser JavaScript to read the response.

**Never publish the DB port just to fix frontend-to-API calls.** Frontend Nginx only needs to reach the API; the database should only accept authorized clients on the data network.

For remote hosts or testing from a phone on the LAN, `127.0.0.1` host binding does not accept connections from other devices normally. Remote access requires choosing an appropriate host/gateway address and enforcing TLS, firewalls, identity, and network controls—never casually switch sensitive services to `0.0.0.0`.

## 14. Validating Configuration After Source, Port, or Network Changes

Not every change is applied by the same command:

| Change | Action needed in lab | Why |
| --- | --- | --- |
| Edit bind-mounted `frontend/index.html` | Reload browser page; verify saved file | Browser must fetch the new HTML/JS. |
| Edit bind-mounted `frontend/nginx.conf` | `nginx -t` then `nginx -s reload` or restart `frontend` | Nginx does not automatically reload config files on change. |
| Edit bind-mounted `api/app.py` | Restart/recreate API process/container | The lab Python server has no auto-reloader. |
| Change `WEB_PORT` in `.env` | `docker compose up -d frontend` | Host port mappings belong to container config; a plain restart does not update them. |
| Change `api.environment`/`networks` | `docker compose up -d api` and verify recreate | New network/ENV settings must be applied to the runtime container. |
| Point `proxy_pass` to another backend | Validate/reload Nginx; verify shared network | Upstream hostname/path belong to proxy context. |
| Change PostgreSQL image | Follow an upgrade/backup/data-migration plan | Named volumes do not safely migrate automatically when changing images. |
| Change password file for an initialized DB | Controlled credential rotation | `POSTGRES_PASSWORD_FILE` does not change existing role passwords. |

**Do not run `docker compose down --volumes` to fix routing/DNS/CORS issues.** That can wipe the database and does not change the root cause of a frontend bug. Preserve named volumes and read the right service logs before intervening.

## 15. Common Failures and Choosing the Right Layer to Fix

| Symptom | Likely failure layer | Where to inspect |
| --- | --- | --- |
| Browser reports `ERR_NAME_NOT_RESOLVED` for `http://api:8000` | Browser lacks Docker DNS | Switch to `/api/info` or a real public API URL; do not rename services randomly. |
| `curl` in `probe` reaches `api:8000` but browser fails on `api` | Clients run in different DNS spaces | Expected behavior; not a Docker network bug. |
| Browser gets 502 calling `/api/info` | Nginx cannot reach upstream or holds stale IP | Check `frontend` logs, `nginx -t`, DNS, API state, and reload proxy. |
| Browser gets 404 on `/api/info`, `probe` works on `/info` | Wrong `proxy_pass` path rewriting | Check trailing slash and actual path received by API. |
| Browser gets 404 on `/info` at host port 8080 | Request hits Nginx static route, missing `/api/` | Use `/api/info` per frontend setup. |
| Browser hits CORS on port 8081 while `curl` returns 200 | Frontend/API have different origins | Use same-origin proxy or configure server CORS for the right origin. |
| Browser opens `file://index.html` and `fetch("/api/info")` fails | No lab HTTP origin/proxy | Open the page at `http://127.0.0.1:8080/`. |
| Browser on phone cannot reach `127.0.0.1:8080` | Phone's loopback, not Docker host | Use a routable host address published under proper security policy. |
| Frontend healthy yet `/api/info` returns 502 | Healthcheck only verifies static homepage | Add end-to-end checks and inspect upstream. |
| API healthy yet JSON reports DB unreachable | Issue with `data` network, DB readiness, or DNS | Check `DB_HOST=db`, `DB_PORT=5432`, DB logs. |
| API uses `DB_HOST=localhost` and cannot reach DB | API's loopback instead of DB container | Change to `DB_HOST=db` and verify shared network. |
| Nginx fails calling `api:8080` | Confused host port 8080 with API internal port 8000 | Use `api:8000` from containers. |
| Nginx fails startup with "host not found in upstream" | API not ready/wrong DNS/no shared network | Check `depends_on`, networks, service names, runtime state. |
| API recreated, Nginx keeps returning 502 | Cached upstream IP/old connections | Reload Nginx or implement dynamic DNS refresh. |
| `nginx.conf` edited but routing unchanged | Nginx has not reloaded config | Run `nginx -t` then `nginx -s reload`. |
| `app.py` edited yet API returns old data | Python process not restarted | Restart/recreate API (or use a suitable dev reloader). |
| Browser loads site but API calls fail under HTTPS | Mixed content, TLS, or wrong proxy/public URL | Use same-origin HTTPS or a valid HTTPS public API. |
| PostgreSQL data disappears after cleanup | Named volume deleted/switched | Check project/volume, avoid unintended `down --volumes`. |
| `ports` looks right yet host fails to bind | Host port already in use by another process | Pick a free port, update `WEB_PORT`, and apply Compose. |

### Distinguishing Errors by HTTP Status

- **502 Bad Gateway:** proxy failed to get a valid response from upstream; check Nginx → API.
- **503 Service Unavailable:** backend or proxy explicitly reports unavailability; check health/dependencies.
- **404 Not Found:** request reached an HTTP server, but route/path may be wrong; check `/api/` rewrite.
- **200 OK with wrong data:** HTTP succeeded; inspect which service answered, code/container version, and business logic.
- **Browser network error with no HTTP status:** DNS, connection, TLS, or browser/CORS policy blocked the call before the app received a response.

Do not apply the same fix to every error; pinpoint **which layer the request reached before failing**.

## 16. Real-World Deployment: Keep Docker Hostnames Out of Browser Bundles

In dev, `http://127.0.0.1:8080/api/info` works nicely. In staging/production, the browser may open `https://portal.example.com`, where `fetch("/api/info")` automatically uses that origin without hard-coding hosts/ports per environment.

That is the strength of a **relative API path**:

~~~javascript
const response = await fetch("/api/info");
~~~

However, it only works when **every environment's edge reverse proxy exposes `/api/`**. If production hosts frontend and API on different domains without a same-origin proxy, the app must use a valid **public API base URL** and handle CORS/TLS/credentials accordingly.

### Build-Time vs. Runtime Considerations

For frontends built with Vite/React/Next or similar tools, variables like `VITE_API_URL` or `NEXT_PUBLIC_API_URL` can be **baked into the JS bundle at build time**, depending on the framework. Changing environment variables on the **Nginx container serving static files** after build does not rewrite URLs embedded inside the JS bundle. Runtime configuration requires an explicit mechanism such as a JS/JSON config file rendered at startup or a shared relative path.

Never use `http://api:8000` as a public build-time URL just because the CI build job runs inside a Docker network where that hostname resolves. The final bundle runs in **users' browsers**, where DNS and routing are completely different.

### Security and Trust Boundaries

- Only the edge/frontend service should publish ports as required; API/DB can remain internal-only.
- The API must still enforce authentication and authorization on every endpoint; an internal network does not guarantee every caller is trusted.
- Never place DB passwords/tokens in browser code, HTML, API responses, or client-exposed environments.
- Under HTTPS, configure TLS termination, forwarded headers, and secure cookies properly at the edge.
- Behind a proxy, prevent clients from spoofing `X-Forwarded-*` by configuring trusted proxies and validating headers appropriately.
- Configure timeouts, request body limits, upload safeguards, rate limits, and controlled logging.
- Evaluate CSRF if using cookie/session auth; a same-origin proxy does not eliminate all CSRF/XSS risks.
- `backend`/`data` networks isolate reachability, but do not replace firewalls, secret stores, and application permissions.

## 17. Practice Exercises and Self-Assessment

**Exercise 1 — Identify where the client runs.** From the diagram, write the three exact addresses for browser → Nginx, Nginx → API, and API → PostgreSQL. Explain why a single `localhost` string cannot work for all three hops.

**Exercise 2 — Build the stack.** Create `compose.yaml`, `nginx.conf`, `index.html`, `app.py`, and the secret source. Run `docker compose config -q`, `up -d --wait`, open the page in a browser, and capture (or note) the actual URL of the `/api/info` request in DevTools.

**Exercise 3 — Compare two API URLs.** Run `curl http://127.0.0.1:8080/api/info` from the host and `docker compose --profile tools run --rm probe -fsS http://api:8000/info`. Which networks/services does each request traverse? Why do their paths differ while their responses match?

**Exercise 4 — Docker hostname in the browser.** Change the HTML fetch to `http://api:8000/info`. Predict the error and explain why adding CORS does not create browser DNS resolution. Restore `fetch("/api/info")` afterward.

**Exercise 5 — `localhost` in the reverse proxy.** Change the upstream to `http://127.0.0.1:8000/`, validate/reload Nginx, and observe the failure. Why can the browser get 502 even though the API container is healthy? Restore `api:8000`.

**Exercise 6 — Prefix rewriting.** Compare `proxy_pass http://api:8000/;` with `proxy_pass http://api:8000;` inside `location /api/`. Which path does the backend receive when the browser calls `/api/info`? Why can one configuration return 404?

**Exercise 7 — CORS.** Suppose you publish the API on `127.0.0.1:8081` while the browser is on `127.0.0.1:8080`. Why are they different origins even on the same host? When does the browser send a preflight, and why does `curl` not prove CORS is configured correctly?

**Exercise 8 — Host port vs. container port.** Keep Nginx listening on container port `80`, and change `WEB_PORT=8085`. Which URL does the browser use? Does Nginx need to change `proxy_pass http://api:8000/`? Why?

**Exercise 9 — Network segmentation.** `frontend` joins only `backend`, `api` joins `backend` and `data`, and `db` joins only `data`. Which services can resolve `db`? Why shouldn't `db` be added to the frontend network unnecessarily?

**Exercise 10 — Healthchecks are not enough.** Suppose Nginx is healthy by serving the static index, yet `/api/info` returns 502. Write three checks across the host, probe, and API to determine whether the fault is in the proxy, API, or database.

**Exercise 11 — Recreating the API container.** Run `docker compose up -d --force-recreate api` in the lab and check the browser URL. If 502 appears while `probe` reaches `api:8000`, which check involves Nginx upstream IP/DNS caching? How do you reload safely?

**Exercise 12 — Browser on another device.** A laptop runs Docker and publishes `127.0.0.1:8080:80`. Is `http://127.0.0.1:8080` right for a phone on the same Wi-Fi? What changes are required to allow controlled LAN access?

**Exercise 13 — Frontend builds.** An SPA is built with `PUBLIC_API_URL=http://api:8000` inside CI. Why can the build succeed while users' browsers fail to reach the API? Propose a relative path or valid public URL/runtime config.

**Exercise 14 — Database secret.** `db` uses `POSTGRES_PASSWORD_FILE` and a named volume; why should the browser never know the password? Why isn't the demo API given the secret even though it opens TCP to `db`? In a real SQL API, how would you supply credentials?

**Exercise 15 — Wrong route with valid data.** `GET /api/info` returns 404 while `GET /info` from `probe` returns 200. Explain the difference between a routing error and a networking error. Which Nginx configuration should you check?

**Exercise 16 — Operational checklist.** Design a multi-tier deployment checklist covering: valid public origin, `/api` routing, upstream service DNS/port, network membership, TLS/CORS, auth, secret scope, health/end-to-end checks, data volumes, and reload/recreate handling when API IPs change.

**Pass criteria:** You can explain that **browsers use public/same-origin addresses** while **containers use service DNS/internal ports**; distinguish `localhost` in each location; write a reverse proxy with proper path rewriting; understand that CORS does not solve Docker hostname resolution; verify from browser, proxy, and API; and design networks, secrets, volumes, and healthchecks appropriately for a multi-tier application.

## Key Takeaways

**There is no single API URL that fits every context.** A browser running on the user's machine must call a **URL that machine can resolve and route to**, typically `/api/...` on the website's own origin or a valid public API domain. Inside a container, Nginx/reverse proxy can call **`http://api:8000`** using Docker DNS and a shared network, while the API container calls **`db:5432`** to reach the database. `localhost` always depends on where the process executes, and host published ports do not change a service's internal container port. Test browser requests, proxy upstreams, and container-to-container connections; keep API/DB unpublished unless needed, protect secrets and persistent data, and never treat CORS or healthchecks as fixes for a misconfigured network path.

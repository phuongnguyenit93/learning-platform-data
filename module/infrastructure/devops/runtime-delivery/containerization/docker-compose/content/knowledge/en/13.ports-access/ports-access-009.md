# Placing a Reverse Proxy in Front of Multiple Services When One Entry Point Is Needed

When a Docker Compose application has multiple services—such as `web` serving the UI, `api` providing data, and `db` for storage—the simplest approach early on is often publishing each service to its own host port: `web` on `8080`, `api` on `8081`, database on `5432`. That is easy to experiment with, yet it exposes many ports, forces clients to track multiple addresses, and can accidentally make internal services reachable from outside.

A **reverse proxy** in front of the services funnels client requests through **a single entry point**, then forwards each request to the right backend by path or hostname. In Compose, the proxy and backends normally communicate using **service names and container ports** over an internal network; only the proxy needs to declare `ports` for host access. This lesson belongs to the **Ports and Access** chapter of the **DEVOPS_DOCKER_COMPOSE** module, aimed at building reproducible multi-container development/integration-testing stacks while controlling ports, networks, environment variables, healthchecks, secrets, and persistent data.

## 1. When Do You Need a Reverse Proxy?

Consider an application with:

- `web`: user interface, listening on port `8000` inside its container.
- `api`: business logic service, also listening on port `8000` in its own container.
- `db`: database serving backend services only, needing no direct external client access.

Without a proxy, a client on the host machine might have to call two addresses:

```text
http://127.0.0.1:8080  →  web:8000
http://127.0.0.1:8081  →  api:8000
```

With a reverse proxy, the client only needs a single origin:

```text
                     Access from browser/host
                              │
                    127.0.0.1:8088
                              │
                              ▼
                     proxy (Nginx :80)
                       │          │
             /web/* ───┘          └─── /api/*
               │                         │
               ▼                         ▼
          web:8000                   api:8000
               └────── internal network ─┘

            db:5432 (not published to host)
```

Concrete benefits:

1. **One address for clients:** `http://127.0.0.1:8088/web/` and `http://127.0.0.1:8088/api/` share the same host/port, reducing port sprawl in dev/test environments.
2. **Fewer published ports:** only `proxy` declares `ports`; `web`, `api`, and `db` still communicate on the Compose network without opening ports to the host.
3. **Centralized entry point:** the proxy can terminate TLS, dispatch by hostname/path, enforce request limits, or add observability when configured properly.
4. **Decouples internal topology from public addresses:** backends can be recreated and change IPs while the proxy connects by service name over the network. Still, **not every proxy automatically tracks DNS changes or performs smart load balancing**, so check how your chosen proxy behaves.

A reverse proxy is not mandatory for every application. If you only have a single HTTP service without routing, centralized TLS, or multiple backends, publishing one host port directly may be simpler. A proxy also introduces an extra service and layer to monitor for healthchecks, logs, security, and configuration.

## 2. Distinguishing Client, Proxy, Backend, and Ports

Before writing YAML, clarify four address types:

| Caller | Target | Valid example | Key note |
| --- | --- | --- | --- |
| Browser on host | Reverse proxy | `http://127.0.0.1:8088/web/` | Uses the **host port** published by `proxy`'s `ports`. |
| Container `proxy` | Backend `web` | `http://web:8000/` | Uses **service name and container port** on the shared network. |
| Container `proxy` | Backend `api` | `http://api:8000/` | Does not use host port `8088` to call backends. |
| Container `api` | Database `db` | `db:5432` | Database needs no published port to be called by same-network services. |
| Browser on another machine | Proxy on host | `https://domain.example/...` when deployed | Requires proper DNS, listener, firewall, and TLS; `127.0.0.1` on the client machine does not point to the server. |

**Compose port publishing syntax:**

```yaml
ports:
  - "127.0.0.1:8088:80"
```

This is `host_ip:published_port:target_port`: Docker accepts connections on loopback `127.0.0.1`, host port `8088`, and forwards them to port `80` of the `proxy` container. This fits a lab on **the machine running Docker itself**, not users on the Internet.

Conversely:

```yaml
ports:
  - "8088:80"
```

When host IP is omitted, Docker normally publishes on **all interfaces** of the host for that protocol, depending on daemon and platform config. This can open access from other machines. If the target is local only, specify `127.0.0.1`; if deploying publicly, actively configure firewalls, HTTPS, authentication, and network scope. Some Docker Engine/network models have specific security nuances, so verify in practice rather than treating one `ports` line as an absolute firewall.

### Why Do Backends Not Need `ports`?

On a user-defined Docker network, containers can communicate via the IP and port a process listens on. Declaring `expose: ["8000"]` documents an internal port, **does not publish a port to the host**, and is not a firewall rule. Even without `expose`, the proxy can connect to `web:8000` when services and networks are configured properly.

A backend must listen on an interface reachable from the container network, normally `0.0.0.0:8000`. If a backend binds only `127.0.0.1:8000` **inside its own container**, requests from the proxy in another container will normally be refused even when DNS resolves cleanly.

## 3. Routing Patterns Through a Single Entry Point

| Method | Example | Best suited when | Things to watch |
| --- | --- | --- | --- |
| Path-based | `/web/` → `web`; `/api/` → `api` | Wanting a single origin/port, especially labs and monorepo apps | Backends must handle preserved paths or prefixes stripped by the proxy. |
| Host-based | `app.example.com` → `web`; `api.example.com` → `api` | Separating domains/subdomains behind one 80/443 ingress | DNS, TLS certificates, `Host` header, and cookies/CORS must align. |
| Protocol/port or other layers | TCP/TLS routing for non-HTTP services | Advanced gateway requirements | Not every Nginx HTTP proxy setup handles TCP/UDP/gRPC/WebSocket automatically; use the appropriate proxy mechanism. |

The lab below uses **path-based HTTP**. Other reverse proxies like Traefik or Caddy can serve the same role, though their syntax and backend discovery mechanisms differ from Nginx. Never assume a proxy automatically reads Docker labels or renews HTTPS unless that feature is actually configured.

### A Trailing `/` in `proxy_pass` Can Change the Path

In Nginx, these two configurations are not equivalent:

```nginx
location /api/ {
    proxy_pass http://api:8000/;
}
```

`proxy_pass` includes the URI `/` after the upstream address. In this standard prefix location form, Nginx replaces the matched `/api/` prefix with `/`: a request `/api/orders` arrives at the backend as `/orders`.

```nginx
location /api/ {
    proxy_pass http://api:8000;
}
```

Without a trailing URI on `proxy_pass`, Nginx normally preserves the original request URI in simple cases: `/api/orders` is forwarded as `/api/orders`. Mixing these up is a common cause of HTTP `404` even when DNS and TCP work fine. Behavior is also affected by `rewrite`, regex locations, or variables in `proxy_pass`; inspect the live config and what path the backend receives.

## 4. Lab: Nginx in Front of Two Compose Backends

This lab runs completely on Docker Engine/Docker Desktop with Docker Compose V2. No private registry account, real secrets, or database are required; on first run it may pull `nginx:stable-alpine` and `python:3.12-alpine`. We use simple Python HTTP servers for the two backends so responses are easy to spot—**do not treat them as production applications or real business APIs**.

In a dedicated practice directory, create this layout:

```text
reverse-proxy-lab/
├── compose.yaml
└── nginx/
    └── default.conf
```

### Step 1 — Create `compose.yaml`

```yaml
name: reverse-proxy-lab

services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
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
      web:
        condition: service_healthy
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/health || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10

  web:
    image: python:3.12-alpine
    command:
      - sh
      - -c
      - "mkdir -p /srv && echo WEB_BACKEND > /srv/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /srv"
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: python:3.12-alpine
    command:
      - sh
      - -c
      - "mkdir -p /srv && echo API_BACKEND > /srv/index.html && exec python -m http.server 8000 --bind 0.0.0.0 --directory /srv"
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  edge: {}
  app_net:
    internal: true
```

Breakdown of each part:

- `proxy` is the **only service publishing a host port**, `127.0.0.1:8088`. Neither `web` nor `api` has `ports`, so backends are not published directly via lab Docker port mappings.
- `proxy` joins both `edge` and `app_net`. The backends join only `app_net`; this is the shared network the proxy uses to resolve `web` and `api`.
- `app_net.internal: true` restricts outbound external connections from the internal network per Docker's mechanism, fitting a lab where backends need no egress. In real projects, account for services needing to call external APIs, download dependencies, or reach registries.
- Each backend's `healthcheck` uses Python's standard library without needing `curl` installed. `depends_on.condition: service_healthy` tells Compose to wait for healthy backends before starting the proxy on stack startup.
- `nginx/default.conf` is mounted read-only; `create_host_path: false` catches a missing config file early rather than silently creating a **directory** where a config file belongs. Support for this option depends on Compose CLI version.
- `name: reverse-proxy-lab` sets the default project name for the lab; `-p` on the CLI, if passed, takes higher priority. Avoid colliding project names on a daemon running other stacks.

### Step 2 — Create `nginx/default.conf`

```nginx
server {
    listen 80;
    server_name _;

    location = /health {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location = / {
        return 302 /web/;
    }

    location /web/ {
        proxy_pass http://web:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /api/ {
        proxy_pass http://api:8000/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

This is **Nginx syntax**, not YAML; `$host`, `$remote_addr`, `$proxy_add_x_forwarded_for`, and `$scheme` are Nginx variables. Do not apply Docker Compose's `$$` escape syntax to them, because `default.conf` is **bind-mounted directly** and is not interpolated by Compose.

Both `proxy_pass` lines end with `/`. Therefore `GET /web/` forwards to `GET /` on `web:8000`, and `GET /api/` forwards to `GET /` on `api:8000`. The two Python HTTP servers return distinct payloads, making it easy to tell which backend answered. The `/health` endpoint returns `200` directly from the proxy, confirming Nginx is listening; it **does not automatically prove `web` and `api` are healthy at all times**. Backend readiness is checked independently.

### Step 3 — Validate Configuration and Start the Stack

From inside `reverse-proxy-lab`:

```bash
docker context show
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
```

Expect `proxy`, `web`, and `api` to run; their healthchecks will report healthy once startup finishes. If errors occur, inspect:

```bash
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=50 proxy
docker compose -f compose.yaml logs --tail=50 web
docker compose -f compose.yaml logs --tail=50 api
```

`config --quiet` checks only the Compose model; it **does not** validate Nginx syntax inside bind-mounted files. Once the proxy is running, validate the active Nginx configuration with:

```bash
docker compose -f compose.yaml exec -T proxy nginx -t
```

If `nginx -t` fails, check the config file mount, upstream names, and braces in the Nginx file. If the proxy failed to start, read `logs proxy` instead of trying to `exec` into a stopped container.

### Step 4 — Test the Single Entry Point from the Host

On a machine with `curl`:

```bash
curl -i http://127.0.0.1:8088/health
curl -i http://127.0.0.1:8088/web/
curl -i http://127.0.0.1:8088/api/
```

Expected:

| URL on host | Typical HTTP status | Distinguishable body |
| --- | --- | --- |
| `/health` | `200` | `ok` — served by proxy |
| `/web/` | `200` | `WEB_BACKEND` — returned by `web` service |
| `/api/` | `200` | `API_BACKEND` — returned by `api` service |
| `/` | `302` | Redirect to `/web/` |

You can also open `http://127.0.0.1:8088/web/` and `http://127.0.0.1:8088/api/` in a browser on the machine running Docker. On Windows PowerShell, `curl` may be an alias depending on version; use `curl.exe` when Unix-like CLI behavior is needed, or test via browser.

### Step 5 — Prove Backends Use Only the Internal Network

From inside the `proxy` container, test connecting directly to both services:

```bash
docker compose -f compose.yaml exec -T proxy wget -q -O - http://web:8000/
docker compose -f compose.yaml exec -T proxy wget -q -O - http://api:8000/
```

Expect `WEB_BACKEND` and `API_BACKEND`. `web` and `api` are resolved by Docker DNS on `app_net`; they are **not** public DNS names and do not resolve from the host by default.

Verify port mappings:

```bash
docker compose -f compose.yaml ps
docker compose -f compose.yaml port proxy 80
docker network ls --filter label=com.docker.compose.project=reverse-proxy-lab
```

Expect `proxy` to show a binding like `127.0.0.1:8088->80/tcp`. `web` and `api` may show internal ports (e.g., `8000/tcp`) in some tools, yet **no host-published mapping** exists for them. Do not mistake seeing a port number in `docker compose ps` for proof that the port is published to the host.

### Step 6 — Update Configuration and Clean Up the Lab

If you edit `nginx/default.conf` while Nginx is running, the bind-mounted file updates on the host, yet Nginx workers **do not automatically apply all config edits**. Validate syntax and reload:

```bash
docker compose -f compose.yaml exec -T proxy nginx -t
docker compose -f compose.yaml exec -T proxy nginx -s reload
```

This reloads the **Nginx config**, not `docker compose restart`. If you edit `ports`, `networks`, or mount definitions in `compose.yaml`, run `docker compose up -d` so Compose updates/recreates containers with the new settings. Changing service environment variables also typically requires recreation, not merely a restart.

Clean up this exact lab project:

```bash
docker compose -f compose.yaml down
```

This lab declares no named volumes. In real projects with databases, omit `--volumes` when tearing down a proxy so you do not delete project-managed volumes. `nginx/default.conf` on the host stays intact after `down` under your management.

## 5. When the Proxy Fails: Inspect Hop by Hop

A reverse proxy improves observability yet creates two distinct connection hops:

```text
Client → published host port → Nginx listener
                                 │
                                 ▼
                           Docker DNS
                                 │
                                 ▼
                     Backend IP:container port
                                 │
                                 ▼
                      Application and dependencies
```

### Hop A — Can the Client Reach the Proxy?

Check `docker compose ps` and `logs proxy`, then test `curl -i http://127.0.0.1:8088/health` on the **host**. On connection refused, verify the proxy is running, listening on port `80`, and `ports` bound cleanly. If the host port is taken by another application, `docker compose up` normally fails on bind/publish; pick another free **host port** instead of arbitrarily changing `target_port` inside the container.

Connecting to `127.0.0.1` from another machine calls **that machine's own** loopback, not the Docker server. To publish for an internal network or the Internet, intentionally adjust host bindings, DNS/firewalls, and TLS; never use a lab configuration as a public production-ready setup.

### Hop B — Can the Proxy Resolve the Service Name?

If Nginx logs errors like `host not found in upstream "api"`, the proxy usually could not resolve `api` during startup/reload. Confirm `api` exists, shares a network with `proxy`, matches the service name in config, and has no network setting like `network_mode` altering DNS behavior.

In the lab:

```bash
docker compose -f compose.yaml exec -T proxy cat /etc/resolv.conf
docker compose -f compose.yaml exec -T proxy nslookup api
docker network inspect reverse-proxy-lab_app_net
```

`nslookup` is normally available via BusyBox in Alpine images, though minimal images lacking it can be paired with a diagnostic container on the same network. Many Docker user-defined networks provide embedded DNS at `127.0.0.11`. That is the container's internal DNS address, **not the backend**.

### Hop C — Proxy Finds the Backend Yet Fails to Connect?

The proxy can return `502 Bad Gateway` when it cannot connect to the upstream or receives an invalid reply, or `504 Gateway Timeout` when the upstream does not reply in time. Diagnose:

1. Read `docker compose logs proxy` to see which IP/port Nginx is calling.
2. From inside `proxy`, test `wget -q -O - http://api:8000/` or an equivalent HTTP/TCP tool.
3. Check `docker compose ps api` and `logs api`; is the backend listening on `0.0.0.0:8000`?
4. Check healthchecks/readiness, resource limits, and dependent services.
5. If a backend was recreated and changed IPs, check the proxy's DNS caching/re-resolution behavior.

**Important:** Nginx in the lab uses `proxy_pass http://api:8000/;` where the upstream hostname is typically resolved at config load time. After container `api` or `web` is recreated and gets a new IP, Nginx may keep holding the stale IP. In the lab, once the backend is ready, verify and run `nginx -t`/`nginx -s reload` so Nginx re-resolves the name; do not treat this manual step as an automatic production solution. When automatic recovery across recreations/scaling is required, configure dynamic DNS resolution as supported by your proxy version or use a supported gateway/service discovery mechanism, and test failover.

### Hop D — Proxy Connects Yet Returns `404`, `401`, or `500`?

This is usually the **application layer**, not DNS. For `404`, check `location` rules and whether `/api/` prefix stripping/preservation matches expectations. For `401` or `403`, inspect auth, cookies, secrets, and policies. For `500`, inspect backend logs, databases, environment variables, and file/volume permissions. For WebSockets or streaming, also check HTTP headers, timeouts, and buffering; do not assume every app works with just two `location`/`proxy_pass` lines.

## 6. Headers, Base URLs, Cookies, and WebSockets

A reverse proxy can alter how an application sees request URLs. For example, browsers speak HTTPS to the proxy while the proxy connects over HTTP to the backend. If the backend constructs absolute URLs or redirects without being proxy-aware, it might redirect to `http://api:8000`—an address unusable from a browser.

Important headers typically include:

| Header | Meaning | Warning |
| --- | --- | --- |
| `Host` | Hostname requested by client | Backends may use it for routing or URL generation; validate properly. |
| `X-Real-IP` | Client address reported by proxy | Do not trust it if the app accepts direct requests from untrusted clients. |
| `X-Forwarded-For` | Chain of addresses across proxies | Clients can spoof initial values; configure trusted proxies and parse chains safely. |
| `X-Forwarded-Proto` | Original scheme (HTTP/HTTPS) per proxy | Useful for redirects and secure cookies; config must reflect actual TLS termination. |
| `X-Forwarded-Host` | Original host when forwarding through multiple hops | Use only if the application enforces a proper trusted-proxy policy. |

In the lab, Nginx forwards several of these headers for illustration. **A proxy does not automatically make headers trustworthy**: if clients can reach backends directly or proxy chains are uncontrolled, configure trusted proxy lists in your framework. Never use unvalidated `X-Forwarded-For` as the sole basis for authorization decisions.

For web apps using WebSockets, Nginx normally needs to forward HTTP upgrade headers:

```nginx
location /socket/ {
    proxy_pass http://web:8000/;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 60s;
}
```

This is an example configuration **for a WebSocket-enabled backend**, not applicable to the lab's Python HTTP server. In real systems, handle `Connection` conditionally based on `Upgrade` and review timeouts, connection limits, and WebSocket auth; the snippet above covers only core headers. For gRPC or HTTP/2, use a compatible proxy mechanism rather than a generic HTTP/1.1 block.

### Subpath Routing Requires Checking Cookies and Asset Paths

An app designed for `/` may emit HTML referencing assets at `/static/main.js`. If placed behind a reverse proxy under `/web/`, browsers will request `/static/main.js` on the same host, **not** automatically rewrite it to `/web/static/main.js`. Similarly, cookie `Path` and `Location` redirects may need adjustment to work under the new prefix. In production, configure the app to understand a base path/public URL or use separate hostnames to avoid fragile rewriting.

## 7. HTTPS/TLS and Limits of a Public Entry Point

A setup serving real users normally requires HTTPS instead of HTTP. The reverse proxy can **terminate TLS** on port `443` and connect to backends over a private network. Typical flow:

```text
Internet/client
     │ HTTPS :443
     ▼
Nginx/Caddy/Traefik (TLS termination)
     │ Internal HTTP or HTTPS per policy
     ├──► web
     └──► api
```

Using HTTPS safely requires coordinating:

1. Domain DNS pointing to the right server and firewall rules allowing the required ports.
2. Valid TLS certificates for the domain, secure private key storage, renewal policies, and reloads without leaking keys.
3. Proxy listener on `443`/HTTPS and HTTP→HTTPS redirects where appropriate; verify TLS versions/ciphers per security policy.
4. Backend configuration recognizing the right scheme/host via trusted proxies; enable secure cookies and corresponding app defenses.
5. Protection of admin routes, request rate limiting, logging/monitoring, and network access controls.

A **partial** Nginx server block example once certificates are properly prepared:

```nginx
listen 443 ssl;
ssl_certificate     /etc/nginx/certs/fullchain.pem;
ssl_certificate_key /etc/nginx/certs/privkey.pem;
```

These lines **cannot simply be dropped into the HTTP lab and expected to work** without mounting/provisioning certificates into the container, publishing port `443`, having a valid hostname, and handling HTTP→HTTPS. Never commit private keys or passwords into Compose files; use proper secret provisioning with least-privilege read permissions and avoid printing secrets in logs or debug output.

A reverse proxy is a **centralized entry point**, not a device that guarantees security on its own. Using a proxy does not replace API authentication/authorization, network/firewall policies, secret management, or persistent data backups. If the proxy becomes a single point of failure, production systems need corresponding high availability and health-aware load balancing.

## 8. Impact on Network Isolation, Data, and Service Lifecycle

A Compose design with a proxy should maintain minimal exposure:

| Resource/Mechanism | Recommendation | Why |
| --- | --- | --- |
| Reverse proxy `ports` | Publish only required ports and host IPs | Limits external entry points. |
| HTTP backend `ports` | Do not publish if accessed only through proxy | Reduces risk of direct access bypassing gateway TLS/auth/routing. |
| Database/cache | Attach only to appropriate networks; do not publish outside controlled dev needs | Prevents accidentally exposing data services. |
| Separate networks | Proxy joins edge and backend; internal services join only needed networks | Separates client traffic from inter-container traffic. |
| `depends_on` and healthcheck | Use to improve startup order and observe readiness | Does not replace retries, circuit breakers, or production monitoring. |
| Environment variables | Backends know internal hostnames/ports, base path, and trusted proxies per env | Avoids hardcoded IPs or mistakenly using host-published ports. |
| Secrets/certificates | Provision via secret store or protected mounts; never commit | Proxy may hold TLS private keys; backends keep their own app secrets. |
| Named volumes | Separate long-lived data from container writable layers | Recreating proxy/backends must not lose databases, uploads, or cert state. |

When service `api` is recreated, its network IP may change while the DNS service name remains the right identifier. Still, a given proxy may need to re-resolve upstreams as noted above. When `proxy` is recreated, backends on the network keep their data if volumes are managed properly; omitting a volume on the lab proxy does not mean all real reverse proxies are stateless (certificates, caches, or configs may need persistence).

**Never run `docker compose down --volumes` just to fix a routing or Nginx error.** That command can delete project-managed volumes if declared, impacting databases or uploads. Back up and verify scope before deleting storage resources.

## 9. Common Errors and How to Handle Them

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| `bind: address already in use` on `up` | Host port `8088` is already used by another process | Check `up` logs and listening host processes; pick a free host port instead of adding ports to backends. |
| Host cannot reach `127.0.0.1:8088` | Proxy not running/publishing properly, or using another Docker context | `docker compose ps`, `port proxy 80`, `logs proxy`, `docker context show`. |
| Nginx fails to start with `host not found in upstream` | Wrong service name, backend lacks endpoint, or no shared network | Check `networks`, `depends_on`, `docker network inspect`, and DNS from proxy. |
| Proxy healthcheck healthy yet `/api/` returns `502` | `/health` checks only the proxy, not upstreams | Check `logs proxy`, test `wget http://api:8000/` from proxy, inspect API. |
| Proxy returns `502` after backend recreation | Proxy holds stale upstream IP without DNS re-resolution | Check Nginx logs; reload once backend is ready or configure dynamic discovery. |
| `/api/` returns `404` while direct backend call works | Wrong `proxy_pass` prefix strip/keep rule or app expects another base path | Compare request URI reaching backend with Nginx `location` config. |
| CSS/JS or redirects break under `/web/` | App generates root-relative `/` URLs or wrong cookie path | Configure base URL/base path, redirects, cookies; consider host-based routing. |
| CORS errors despite using proxy | Browser still calls a different origin (host/port/protocol) or backend emits unexpected URLs | Check browser Network tab, actual URLs, `Host`/forwarded headers. |
| Reachable from host but not from another machine | Proxy binds only `127.0.0.1` | Expected lab design; public exposure requires intentional address, DNS, firewall, and TLS setup. |
| Backend sees proxy IP instead of client IP | Reverse proxy opens a new TCP connection to backend | Check `X-Forwarded-For`/`X-Real-IP` and trusted proxies; do not weaken security checks. |
| WebSocket disconnects or fails to upgrade | Missing `Upgrade`/`Connection` headers or insufficient timeout | Check WebSocket config and backend protocol support. |
| Edited `default.conf` yet routes do not change | Nginx not reloaded or wrong mounted file edited | Run `nginx -t`, `nginx -s reload`, verify the mounted file path. |
| Backend published directly to host unexpectedly | `ports` present on service or in a Compose override file | Inspect effective `docker compose config`, `docker compose ps`, and firewalls. |

Fix **at the right layer with minimal changes**: client → host binding → proxy DNS → upstream TCP → route path → application. Never reflexively open `0.0.0.0:5432` or turn off firewalls to fix an HTTP `404`.

## 10. Reverse Proxy Review Checklist Before CI or Shared Environments

1. **Confirm the need:** do you truly need multiple services behind one address, or just one published service? Choose path-based vs. host-based based on how apps handle URLs/cookies.
2. **Lock down the port model:** proxy publishes approved port(s); backends listen on container ports and open no unneeded host ports.
3. **Design networks:** attach proxy and backends to a shared upstream network; keep databases off client-facing networks unless required. Evaluate external/internal networks and egress needs.
4. **Test routing:** test `/web/`, `/api/`, nonexistent endpoints, redirects, assets, cookies, and headers; verify prefix stripping/preservation.
5. **Test lifecycle:** backends healthy before proxy routes, app retries enabled; test backend recreation to catch stale upstream DNS. Do not mistake `depends_on` for a continuous load balancer.
6. **Review security:** `ports` scope, TLS certificates, trusted forwarded headers, auth, secret mounts, network permissions, and logging; never expose admin/debug endpoints.
7. **Review resources:** healthchecks reflect meaningful targets; memory/CPU/timeouts match load; proxy and backend logs cleanly separate 502/504/404.
8. **Verify reproducibility:** Compose declarations, proxy config files, and image versions live in source control; pin tags/digests as required; no manual container edits after `up`.
9. **Preserve data during deploys:** recreating proxy/backends must not delete named volumes holding databases, uploads, or cert state; maintain backups and rollback plans.
10. **Clean up within scope:** tear down test projects with `docker compose down`; never prune globally or delete active volumes.

A minimal smoke test sequence after deploying the lab:

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml ps
curl -fsS http://127.0.0.1:8088/health
curl -fsS http://127.0.0.1:8088/web/
curl -fsS http://127.0.0.1:8088/api/
```

In CI, if the runner does not sit on the Docker host or does not support loopback binding like the lab, choose a test strategy matching your actual network instead of assuming `127.0.0.1`. With example Python/Nginx images and Docker Desktop, results depend on the daemon running and images being pullable; `config --quiet` does not replace live HTTP testing.

## 11. Self-Check Questions

**Question 1:** Services `web` and `api` both listen on port `8000` inside their containers. Do they conflict? **No, when in separate network namespaces/containers.** Conflicts arise when they attempt to publish the same **host IP/protocol/port**; using a proxy to route to both services on their respective container ports is valid.

**Question 2:** Proxy and API share a network, and API declares no `ports`. Can Nginx call `http://api:8000`? **Yes, when the API listens on the right interface/port and the network allows it.** `ports` is only for publishing from container to host; it is not required for internal traffic on a shared network.

**Question 3:** In Nginx, `location /api/ { proxy_pass http://api:8000/; }` is configured. When a client requests `/api/items`, what path does the backend receive? **Normally `/items`** in this simple prefix location case, because `/api/` is replaced by `/`. If the backend expects `/api/items`, adjust the URI forwarding rule.

**Question 4:** `/health` on the proxy returns `200`, yet `/api/` returns `502`. Can we conclude the whole stack is healthy? **No.** The proxy listener is up, yet the upstream may not be ready, cannot resolve, refuses connection, or returns an invalid reply; inspect proxy logs and test directly from the proxy to the API.

**Question 5:** After recreating a backend, the proxy occasionally returns `502` even though service name `api` is still valid. Why? **The proxy may be holding a stale IP** due to how Nginx resolves upstreams at config load time. Check logs, reload per the lab steps, or configure dynamic service discovery/DNS suited to your deployment environment.

**Question 6:** To allow external users, should you change `127.0.0.1:8088:80` to `8088:80` and consider security handled? **No.** Widening host binding is only one step; DNS, firewalls, HTTPS, access controls, secret management, and operational policies are still required.

**Conclusion:** A reverse proxy lets multiple Compose services share **one entry point** without publishing every backend to the host. The sound design has clients call the proxy via a host port, the proxy call backends via **service names and container ports**, scoped networks/publishing, readiness checks, and TLS/auth when exposed publicly. Routing configs must be tested at both proxy and backend layers, especially when changing paths, recreating containers, or scaling replicas.

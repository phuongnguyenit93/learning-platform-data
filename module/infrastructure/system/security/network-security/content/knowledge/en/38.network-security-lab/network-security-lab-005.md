# Placing a Reverse Proxy in Front of a Sample Service

In this practical project of the **SECURITY_NETWORK_SECURITY** module, we build a small HTTP service and place an **NGINX reverse proxy** in front of it. Users connect only to the proxy; the backend does not publish any port directly on the lab host. From this architecture, learners practice request routing, header forwarding, access source control, rate limiting, logging, upstream error handling, and preparing the foundation for TLS/WAF.

This lesson belongs to the **Network Security Lab Project** chapter. Though small, it demonstrates core network security principles: **segmentation and attack-surface reduction**, boundary traffic protection, accurately identifying client sources behind a proxy, and observing and verifying configurations rather than merely seeing that “the website loads”.

> **Safety scope:** generate test load only against `127.0.0.1` in the lab or systems you are authorized to test. Never expose unencrypted HTTP sample configurations to the Internet. All ports, IPs, and service names below are strictly for a simulated environment.

## 1. Objectives and Expected Outcomes

After completing this lab, learners can:

1. Distinguish **reverse proxy**, forward proxy, API gateway, load balancer, and backend service.
2. Diagram the client → proxy → backend path and explain why backends must not be exposed to public networks.
3. Run two containers with Docker Compose, allowing only NGINX to publish a port on host **loopback**.
4. Write `proxy_pass` configurations forwarding `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, and request IDs.
5. Verify the proxy does not trust IP headers self-declared by external clients.
6. Apply request rate limits, body size limits, and timeouts at the appropriate enforcement point.
7. Observe access/error logs, backend faults, HTTP 429/502, and behavioral changes when editing configurations.
8. Distinguish proxy availability from backend availability, and know how to roll back safely.
9. Describe how to upgrade the lab to HTTPS/TLS, protect the origin, and deploy to production.
10. Write an evidenced PASS/FAIL report instead of merely concluding “it works”.

### Expected Outputs

Upon completing the lab:

- `http://127.0.0.1:8080/health` responds from the backend **through NGINX**.
- `http://127.0.0.1:8080/api/info` returns JSON to inspect forwarded metadata.
- The host **does not** publish backend TCP 8000; only the proxy has published port `127.0.0.1:8080`.
- A short burst of requests exceeding the threshold can be throttled with **HTTP 429**.
- When the backend stops, the proxy returns an upstream error (typically **502**) rather than silently “still succeeding”.
- Results can be cross-checked via `docker compose ps`, `docker compose logs`, and HTTP responses.

## 2. Background: Where Does a Reverse Proxy Sit?

### 2.1. Distinguishing Commonly Confused Components

| Component | Whom Does It Represent? | Typical Responsibilities |
|---|---|---|
| **Reverse proxy** | Represents server-side services | Accepts client requests, selects backends, forwards, terminates TLS, enforces limits and logging |
| **Forward proxy** | Represents clients accessing external resources | Egress policy, web filtering, caching, Internet access control |
| **Load balancer** | Distributes traffic across one or more backends | Load distribution, health checking, zone failover; may also act as reverse proxy |
| **API gateway** | Front door for APIs | API routing, authentication, rate limits, quotas, observability; usually includes reverse proxy |
| **WAF** | HTTP/HTTPS protection layer | Inspects application traffic patterns, blocks exploit-like requests per policy |
| **Backend service** | Executes business logic | Processes requests, enforces data authorization, builds responses |

One product can perform multiple roles. NGINX can act as reverse proxy and load balancer; an API gateway can integrate WAF and auth. **A pure reverse proxy is not automatically a WAF**, nor does it replace backend authorization checks.

### 2.2. Lab Architecture

```mermaid
flowchart LR
    C["Client on host<br/>127.0.0.1"] -->|"HTTP :8080"| P["NGINX reverse proxy<br/>proxy container"]
    P -->|"HTTP backend:8000<br/>isolated app_net"| B["Python HTTP service<br/>backend container"]
    P -.-> L["Proxy access/error logs"]
    B -.-> A["Application logs"]
    X["Other hosts / Internet"] -. "No lab public port" .-> C
```

**Actual path in the lab:**

```text
curl on host
     |
     | TCP 127.0.0.1:8080
     v
NGINX container (proxy)
     |
     | Docker DNS: backend -> container IP
     | TCP 8000 on app_net network
     v
Python HTTP service (backend)
     |
     | JSON/HTTP response
     v
NGINX -> client
```

There are **two Docker networks**:

- `edge_net`: proxy attaches on the request-receiving side; host port binds only `127.0.0.1`.
- `app_net`: proxy and backend both attach; declared `internal: true` so this network has no ordinary external egress.

The backend attaches only to `app_net` and **has no `ports` section**. This reduces direct exposure via published host ports. It does **not** mean a Docker bridge is an absolute security boundary against someone with Docker/host admin rights or another container authorized on the same network. Production requires network policies, host hardening, Docker privilege management, and service identity controls.

### 2.3. Why Use HTTP Initially?

The first goal is clearly seeing routing and source control. The lab uses HTTP **only on loopback and an internal container network** so certificate errors do not mix with proxy errors. At the end of the lesson is an HTTPS/TLS extension. Over untrusted networks, proper TLS must be used, and the proxy ↔ backend link must also be protected if it crosses a trust boundary.

## 3. Environment Setup and Test Scope

Minimum requirements:

- Running Docker Engine or Docker Desktop supporting `docker compose`.
- Terminal and `curl`. On Windows PowerShell, use `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.
- Ability to create a dedicated practice directory on your personal machine.
- Port `127.0.0.1:8080` is free.
- Permission to run containers on the lab machine. Never execute on production servers without approval.

Example directory structure **created by the learner**:

```text
reverse-proxy-lab/
├── compose.yaml
├── app/
│   └── app.py
└── nginx/
    └── default.conf
```

This guide describes the contents of three **illustrative lab** files and does not require editing other source files of the learning platform. Commands run inside the `reverse-proxy-lab` directory prepared by the learner.

### 3.1. Stop Conditions

Stop testing if any of the following occur:

- The lab port is already used by another critical service.
- Containers degrade host resources or traffic sources go out of control.
- Uncertainty about whether a test endpoint is within authorized scope.
- Temptation to bind `0.0.0.0` or forward WAN ports “for easy testing” without TLS and access controls.

**No flooding or external network scanning is needed for this lesson.** All tests below are small HTTP requests or edits to your dedicated lab containers.

## 4. Writing the Sample Backend Service

Create `app/app.py` using Python's standard library; no external framework or database is needed.

```python
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health", "/api/info"):
            self.send_error(404, "Route not found")
            return

        result = {
            "status": "ok",
            "path": self.path,
            # Backend TCP peer address is usually the proxy container.
            "peer_ip_at_backend": self.client_address[0],
            # These fields are FOR OBSERVATION ONLY, never for authorization.
            "forwarded_for": self.headers.get("X-Forwarded-For"),
            "forwarded_proto": self.headers.get("X-Forwarded-Proto"),
            "request_id": self.headers.get("X-Request-ID"),
        }
        body = json.dumps(result, ensure_ascii=False).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("Demo backend listening on :8000", flush=True)
    server.serve_forever()
```

**Design explanation:**

- `ThreadingHTTPServer` handles small connections for observation. This is a **demo server**, not a production-ready Python platform.
- Backend binds `0.0.0.0:8000` **inside the container** so the proxy container can connect. Binding inside the container does not publish the port on the host.
- `/health` verifies service responsiveness; `/api/info` returns only simple metadata.
- `peer_ip_at_backend` is the TCP peer address seen by the backend; typically the proxy's internal IP.
- `forwarded_for` is a proxy-forwarded header, not an address verified by the backend's kernel.
- Accepts no POST or data mutations; tests need no accounts or secrets.
- Never writes passwords, authorization headers, cookies, or tokens into responses or logs.

**Trust boundary:** the application must never use `X-Forwarded-For` as the basis for administrative privileges. In production, verify traffic arrives only via trusted proxies, configure client IP extraction accurately along the proxy chain, and enforce independent authorization.

## 5. Writing the NGINX Reverse Proxy Config

Create `nginx/default.conf`:

```nginx
# This file is included by the NGINX image inside the http {} context.
# Test rate limit: 5 requests/s per IP, with burst of 10.
limit_req_zone $binary_remote_addr zone=lab_per_ip:10m rate=5r/s;

server {
    listen 8080;
    server_name localhost;

    # Only reduces version disclosure; does not replace patching.
    server_tokens off;

    # Limit request body size to prevent oversized payloads.
    client_max_body_size 16k;

    # Container image access logs may redirect to stdout.
    access_log /var/log/nginx/access.log;
    error_log /var/log/nginx/error.log warn;

    location / {
        # Protect resources with a short burst in the lab.
        limit_req zone=lab_per_ip burst=10 nodelay;
        limit_req_status 429;

        # Forward requests to the service on app_net.
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Preserve request Host and add controlled proxy headers.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;

        # Since this is the direct edge proxy, overwrite untrusted XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;

        # Prevent holding workers / hanging connections too long in lab.
        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy "no-referrer" always;
    }
}
```

### 5.1. Key Directives

| Directive | Function | Common Mistake |
|---|---|---|
| `listen 8080` | NGINX accepts HTTP on the container's internal port | Confusing with host bind, or thinking HTTPS is on |
| `proxy_pass http://backend:8000` | Forwards requests to Docker DNS service `backend` | Backend not on same network, or wrong DNS name |
| `proxy_set_header Host $host` | Passes Host to backend | Allowing arbitrary Host headers if app builds trusted URLs from Host |
| `X-Forwarded-For $remote_addr` | Records client source at the direct lab proxy | Blindly appending Internet-supplied XFF headers |
| `X-Forwarded-Proto $scheme` | Reports client-facing scheme seen at proxy | If TLS terminates at an upstream proxy, a proper trust chain is needed |
| `X-Request-ID $request_id` | Generates ID for event correlation | Failing to pass/log ID consistently across services |
| `proxy_*_timeout` | Limits upstream communication wait times | Timeouts too short break valid operations |
| `client_max_body_size 16k` | Rejects request bodies exceeding the limit | Breaking valid uploads if copied blindly to production |
| `limit_req` | Throttles requests by source address | Multiple users behind shared NAT hit the same bucket |

**Important:** `limit_req_zone` must reside in NGINX's `http` context. `default.conf` is included under `http` in the standard NGINX image, so placing it at the top of this file is valid. Do not paste the whole block above inside another `server` block.

### 5.2. Client IP Headers and Spoofing

A client can send:

```http
GET /api/info HTTP/1.1
Host: localhost
X-Forwarded-For: 203.0.113.88
```

If the proxy merely appends or trusts this header without verifying the sender, the backend can log the wrong IP or make decisions on spoofed data. In this lab, `proxy_set_header X-Forwarded-For $remote_addr;` **overwrites** any client-supplied XFF value.

In production behind a **trusted CDN or load balancer**, `$remote_addr` may be the CDN/LB IP rather than the end client. You must then configure a **trusted proxies** model, scoped `real_ip_header` / `set_real_ip_from`, and rules blocking direct origin access, rather than copying the lab config verbatim. IP headers never replace identity authentication.

### 5.3. An Important Lab Limitation

Because the client side uses HTTP, `X-Forwarded-Proto` is `http`. A proxy does not create TLS merely by adding headers or naming a file `default.conf`. HTTPS/TLS must be configured and tested separately.

## 6. Writing Docker Compose with an Isolated Backend Network

Create `compose.yaml`:

```yaml
services:
  backend:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/app.py"]
    working_dir: /app
    volumes:
      - ./app/app.py:/app/app.py:ro
    expose:
      - "8000"
    networks:
      - app_net
    # Restrict privileges of the demo service.
    user: "65534:65534"
    read_only: true
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    # DO NOT use 'ports' for backend.

  proxy:
    image: nginx:stable-alpine
    depends_on:
      - backend
    ports:
      # Publish ONLY on the lab host's loopback.
      - "127.0.0.1:8080:8080"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - edge_net
      - app_net

networks:
  edge_net: {}
  app_net:
    internal: true
```

### 6.1. Why Does the Backend Omit `ports`?

In Docker Compose:

- `ports: ["127.0.0.1:8080:8080"]` on the proxy creates a **published** port on the host.
- `expose: ["8000"]` on the backend is metadata documenting an internal port; it **does not** create host port forwarding. Containers with network reachability and permissions can still connect to listening ports even without `expose`.
- Only the proxy joins `edge_net`; the backend joins only `app_net`.
- `internal: true` restricts routing out of `app_net`, yet does not replace access control over the Docker daemon and host.
- `depends_on` as written above ensures **start order**, not backend readiness to serve HTTP; while the service is initializing, the proxy may temporarily return 502.

**An anti-pattern to avoid:**

```yaml
backend:
  ports:
    - "0.0.0.0:8000:8000"
```

That config exposes the backend on every IPv4 interface of the host, letting clients bypass NGINX. It is an example **excluded from the main Compose file**. If you swap `ports` back to `expose` while leaving another publish path open on the host/Kubernetes/Ingress, the backend remains directly reachable via that path.

### 6.2. Notes on Images and Operating System

The tags `python:3.12-alpine` and `nginx:stable-alpine` are lab references whose patches change over time. In production pipelines, pin versions/digests, scan for vulnerabilities, test updates, and comply with supply-chain policies. `user`, `read_only`, and `cap_drop` reduce privileges on the demo backend, though other applications may require adjustments to run under them.

## 7. Starting and Verifying the Configuration

Run these commands inside `reverse-proxy-lab`:

```bash
# Validate syntax and merged Compose configuration.
docker compose config

# Create and start both services.
docker compose up -d

# Inspect containers and published ports.
docker compose ps

# Validate NGINX syntax inside the container.
docker compose exec proxy nginx -t

# View recent startup logs.
docker compose logs --tail=30 proxy backend
```

Expected results:

- Both `proxy` and `backend` services are running.
- `docker compose ps` shows a host published port only for `proxy` (`127.0.0.1:8080`), with **no** published TCP 8000 for `backend`.
- `nginx -t` reports valid syntax.
- Backend logs show it listening on `:8000`.

### 7.1. Send a Request from the Host Through the Proxy

```bash
curl -i http://127.0.0.1:8080/health
```

Example JSON response (actual IPs/IDs will vary):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"status":"ok","path":"/health",
 "peer_ip_at_backend":"<internal_proxy_ip>",
 "forwarded_for":"<client_ip_seen_by_proxy>",
 "forwarded_proto":"http",
 "request_id":"<request_id>"}
```

**Signs the proxy is working:** a request to host port 8080 is forwarded to the backend, returning Python JSON; proxy logs record the request and backend logs record the hit. `peer_ip_at_backend` is usually the proxy's IP on the Docker network, not the host's `127.0.0.1`.

### 7.2. Send a Request to a Non-Existent Route

```bash
curl -i http://127.0.0.1:8080/khong-ton-tai
```

The backend is expected to return HTTP **404**; NGINX forwards that status. This test distinguishes application routing errors from proxy errors. Not every 404 is generated by NGINX itself.

### 7.3. Verify the Backend Is Not Published on the Host

```bash
# On the host, NO lab service is expected on this port.
curl --connect-timeout 2 -i http://127.0.0.1:8000/health

# Read published ports from Compose (backend has no published port).
docker compose ps

# Inside the backend container, localhost:8000 is still reachable.
docker compose exec backend python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health').status)"
```

Expected: the host cannot reach the backend at `127.0.0.1:8000` **unless another unrelated service uses that port**; inside the container, localhost:8000 returns 200. A rigorous conclusion relies on **zero published host ports** plus the network topology, not just a single connection error.

**Never open the backend port to the Internet to “verify more easily”**: that defeats the lab's origin-protection objective.

## 8. Testing Client IP Header Spoofing

This is a safe test using a single request to the loopback proxy:

```bash
curl -sS \
  -H "X-Forwarded-For: 203.0.113.88" \
  http://127.0.0.1:8080/api/info
```

In the returned JSON, `forwarded_for` **must not be** `203.0.113.88` simply because the client declared it. NGINX overwrote it with `$remote_addr` observed at the proxy.

Explanation:

1. The client connects to NGINX from the source address provided by Docker/host networking.
2. NGINX receives the client-sent `X-Forwarded-For` header yet **does not pass that value through verbatim**.
3. NGINX sets a new header with the source observed at the edge.
4. The backend receives only the NGINX-supplied header; it still requires its own authn/authz if holding real data.

**Note:** this proves only the header policy of a single lab proxy. Behind a CDN/LB, verify the **entire trusted proxy chain** rather than keeping this lab rule blindly, or real client IPs will be lost.

## 9. Testing Rate Limits and Request Size Limits

### 9.1. Per-IP Rate Limit

NGINX is configured with:

```nginx
limit_req_zone $binary_remote_addr zone=lab_per_ip:10m rate=5r/s;
limit_req zone=lab_per_ip burst=10 nodelay;
limit_req_status 429;
```

A client can send requests in bursts within the burst allowance, then gets throttled once tokens run out. To test safely in the lab, send at most 20 small requests:

```bash
# Linux/macOS or bash terminal; run ONLY against lab loopback.
for i in $(seq 1 20); do
  curl -sS -o /dev/null -w "%{http_code}\n" \
    http://127.0.0.1:8080/api/info
done
```

Output may include **200** and **429**. If the test machine runs slowly, more requests may succeed as tokens replenish mid-loop. Seeing no 429 in one burst **does not** prove the limiter is broken; verify config, actual request rate, and logs.

**Do not turn the test into an infinite flood.** The goal is verifying 429 at low load in your own environment, not DDoS stress testing.

### 9.2. Request Body Limit

NGINX sets:

```nginx
client_max_body_size 16k;
```

A request with a body exceeding the limit receives **413 Request Entity Too Large** before reaching the backend. The lab backend does not support POST and returns 501 for undefined methods; therefore distinguish **413 from gateway body limit** from **501 from backend unsupported POST**. To test, generate a dummy payload over 16 KiB locally and send it to loopback, using no real data.

**Limitation:** 16 KiB makes sense for a GET demo API yet could break valid uploads in production. Size limits must match each endpoint, threat model, and business need.

### 9.3. When Not to Rate-Limit by IP?

Many users can share one public IP behind NAT or VPN. If 30 people share a gateway, a `5r/s` limiter on `$binary_remote_addr` can block legitimate users together. Production APIs often also limit by tenant, user, API key, or route, with authentication and controlled global caps.

## 10. Observing Logs and Diagnosing Proxy Errors

Commands to read logs:

```bash
docker compose logs --tail=100 proxy
docker compose logs --tail=100 backend

# Follow logs while testing in another terminal.
docker compose logs -f proxy backend
```

In another terminal, send a couple of requests:

```bash
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/khong-ton-tai
```

Observations:

- Proxy access logs show method, URL, HTTP status, and the client source seen by the proxy.
- Backend logs show which requests the proxy actually forwarded.
- Requests returning 429 at the proxy **will have no** corresponding handler entry on the backend if rejected before `proxy_pass`.
- `X-Request-ID` in the lab is forwarded to the backend and echoed in JSON; however, NGINX's default access log **may not record request IDs**. To correlate by ID in logs, configure a custom log format.

### 10.1. Adding Correlation IDs to Access Logs

You can add this at the **top of `nginx/default.conf`, before `server`**, then update the `access_log` line inside `server`:

```nginx
log_format lab_json escape=json
  '{"time":"$time_iso8601",'
  '"remote_addr":"$remote_addr",'
  '"request_id":"$request_id",'
  '"method":"$request_method",'
  '"uri":"$request_uri",'
  '"status":$status,'
  '"request_time":$request_time,'
  '"upstream_status":"$upstream_status",'
  '"upstream_response_time":"$upstream_response_time"}';

# Inside server {}, replace the old access_log line with:
access_log /var/log/nginx/access.log lab_json;
```

**Context caution:** `log_format` is only valid in `http`, whereas `access_log` can sit in `server` or `location`. Do not paste a second `access_log` without realizing logs will be written twice.

With this, proxy logs include `request_id` and `upstream_status` to tell whether 200/404 came from upstream or 429 came from the proxy. Any logs containing URLs/query strings must be reviewed so sensitive info is not accidentally recorded; production needs redaction rules and access-controlled storage.

### 10.2. Distinguishing Errors by Location

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot connect to `127.0.0.1:8080` | Proxy stopped, port bind error, Docker down | `docker compose ps`, logs, host ports |
| HTTP 404 | Backend route missing or different NGINX config | Compare proxy access and backend logs |
| HTTP 429 | Key/source rate limit triggered | NGINX config, `limit_req` logs, actual request rate |
| HTTP 413 | Request body too large | `client_max_body_size`, endpoint, and payload |
| HTTP 502 | Cannot connect or invalid upstream response | Backend logs, DNS resolution, network, proxy error log |
| HTTP 504 | Upstream timeout at proxy | Timeouts, backend response time, connectivity |
| Via proxy OK, direct backend fails | Matches lab's origin-restriction goal | `docker compose ps` and network topology |
| Backend sees proxy IP as source | Normal TCP behavior behind reverse proxy | Proxy-set forwarded headers, never used for authz |

Exact status codes can vary by NGINX version, timeout settings, and upstream state. Always read the **error log** and correlate timestamps rather than guessing from HTTP status alone.

## 11. Testing a Backend Outage Scenario

To observe behavior when upstream fails, stop only the backend **in this lab**:

```bash
docker compose stop backend

# Proxy is still up while backend is temporarily absent.
curl -i --max-time 5 http://127.0.0.1:8080/health

docker compose logs --tail=30 proxy

# Restart backend.
docker compose start backend

# Verify recovery.
curl -i --max-time 5 http://127.0.0.1:8080/health
```

**Expected:** when the backend is unreachable, NGINX typically returns **502 Bad Gateway**; once the backend recovers and upstream connectivity stabilizes, requests succeed again. If you hit 429 from exhausting the test bucket, wait briefly and send a single request so you do not confuse the limiter with upstream failure.

**Critical operational detail:** static NGINX `proxy_pass http://backend:8000` may resolve the backend's DNS only when loading configuration. If you **recreate** the backend and its container IP changes, the proxy may keep using the old IP until reloaded/restarted, depending on upstream configuration. In the lab, verify:

```bash
docker compose exec proxy nginx -t
docker compose exec proxy nginx -s reload
```

In production, use an appropriate service discovery/resolution and health-checking strategy rather than assuming DNS names re-resolve on every request.

### 11.1. What If Backend Is Not Ready Immediately on Compose Start?

`depends_on` does not automatically wait for the Python backend's HTTP health. If the first request gets 502 and subsequent requests succeed, it may be a startup race. Add a healthcheck and healthy dependency in Compose if supported, or design safe client retries. Never make NGINX return a fake “always 200” to mask backend failures.

## 12. Configuration Changes and Rollback

When updating `nginx/default.conf`:

1. Keep a backup/version of the running configuration.
2. Edit the exact directive and document its purpose.
3. Validate syntax before reloading.
4. Reload and re-run the test suite.
5. If errors occur, restore the previous config, run `nginx -t`, and reload.
6. Record logs and post-rollback verification results.

```bash
# Test configuration after editing the bind-mounted file.
docker compose exec proxy nginx -t

# Reload ONLY if configuration is valid.
docker compose exec proxy nginx -s reload

# Test primary path.
curl -i http://127.0.0.1:8080/health
```

If a bad config keeps the proxy container from starting, fix the file on the host and run `docker compose up -d` to recreate the service cleanly. In the lab, use source control or file backups for rollback; never wipe entire production device configurations.

**When tearing down the lab:**

```bash
docker compose down
```

This stops and removes the containers/networks Compose created for the project, while **not deleting** the three host files you authored. There is no need for `down -v` because the lab declares no named data volumes; always check scope before passing volume-deletion flags on other projects.

## 13. Optional Extension: Adding HTTPS/TLS at the Reverse Proxy

The base lab is solely for loopback HTTP. In real operations, TLS protects data between client and reverse proxy; the backend hop also needs protection if it crosses a trust boundary or compliance requires it.

### 13.1. Generate a **Self-Signed Certificate Strictly for Localhost**

On a machine with OpenSSL, inside `reverse-proxy-lab`, generate lab cert files (never for Internet use):

```bash
openssl req -x509 -newkey rsa:2048 -nodes -days 2 \
  -keyout nginx/localhost.key \
  -out nginx/localhost.crt \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost"
```

OpenSSL versions or shells may vary in syntax; if `-addext` is unavailable, use a certificate config with an equivalent SAN. `localhost.key` is a **private key**—never commit it to Git, never share it, and restrict read permissions.

### 13.2. Add Proxy Port and Volume Mappings

In `compose.yaml`, under the `proxy` service:

```yaml
ports:
  - "127.0.0.1:8080:8080"
  - "127.0.0.1:8443:8443"
volumes:
  - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
  - ./nginx/localhost.crt:/etc/nginx/certs/localhost.crt:ro
  - ./nginx/localhost.key:/etc/nginx/certs/localhost.key:ro
```

This **replaces** the existing `ports` and `volumes` keys under `proxy`; do not paste duplicate YAML keys at the same indentation level.

### 13.3. Add an HTTPS Server Block to the NGINX File

Keep `limit_req_zone` at the top of the file and add a **second `server` block**:

```nginx
server {
    listen 8443 ssl;
    server_name localhost;
    server_tokens off;

    ssl_certificate /etc/nginx/certs/localhost.crt;
    ssl_certificate_key /etc/nginx/certs/localhost.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    client_max_body_size 16k;

    location / {
        limit_req zone=lab_per_ip burst=10 nodelay;
        limit_req_status 429;

        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        add_header X-Content-Type-Options "nosniff" always;
    }
}
```

Apply and test:

```bash
docker compose up -d
docker compose exec proxy nginx -t

# -k is ONLY for testing self-signed certs in the lab.
curl -k -i https://localhost:8443/health
```

Over HTTPS, `forwarded_proto` is expected to be `https`. Flag `-k` skips certificate verification and **must never be used in production**. In production, use trusted certificates, real domain names, certificate chain verification, and policy-compliant TLS settings; enable HSTS only after confirming HTTPS works reliably across relevant hostnames.

**Note:** HTTPS on client → NGINX **does not** automatically encrypt the NGINX → backend leg; the lab config still uses `http://backend:8000`. If containers sit across different trust boundaries or policy mandates internal encryption, use TLS/mTLS and backend authentication per architecture.

### 13.4. Never Move Self-Signed Certificates Directly to Production

Self-signed certs are only for learning mechanics. Real deployments also require:

- Private key storage in a proper secret store, access controls, and rotation.
- Certificates with exact domain SANs, validity windows, chains, and renewal workflows.
- Restricted TLS versions/ciphers, verified before enabling HSTS.
- Clear classification of where TLS terminates and when to re-encrypt upstream.
- Real client IP extraction via trusted proxies behind CDN/load balancers.
- Origin protection, authn/authz, identity-aware rate limits, and audit.

## 14. Hardening Closer to Production Systems

A reverse proxy centralizes certain controls, yet you must understand the **limits of that layer itself**.

| Area | What the Lab Has | Production Requirements to Add |
|---|---|---|
| **Exposure surface** | Proxy published on loopback; backend unpublished | Firewalls/SGs, private networking, prevent origin bypass via alternate IPs/ingresses |
| **TLS** | Loopback HTTP; optional self-signed HTTPS | Trusted certificates, TLS policy, key rotation, mTLS where required |
| **Authn/authz** | No accounts since it is a demo API | OIDC/OAuth2/mTLS/PAM as needed; backend still enforces authorization |
| **Client IP** | Overwrites XFF at single-hop edge | Trusted proxy chain, Real-IP config, prevent client spoofing |
| **Rate limit** | Per-IP for mechanics learning | Per-IP + user/tenant/route, global caps, NAT fairness |
| **WAF/DDoS** | No real WAF; basic NGINX limit_req | WAF, bot protection, upstream DDoS mitigation per threat model |
| **Observability** | Access/error logs and request ID | Structured logging, metrics, distributed tracing, SIEM, alerts |
| **High availability** | One NGINX and one backend | Multi-replica, load balancing, health checks, failover, capacity |
| **DNS/service discovery** | Simple Docker DNS | Dynamic discovery, proper resolver, bounded retries, circuit breakers |
| **Image/container** | Docker tags, reduced-privilege backend | Version/digest pinning, image scanning, patching, secret management, runtime isolation |
| **Headers & app defense** | No-sniff and referrer policy | CSP/HSTS/X-Frame-Options as applicable, Host validation, method restrictions |
| **Operational policy** | Test, reload, and cleanup commands | IaC, code review, canary, change approval, rollback, and runbooks |

### 14.1. Origin Bypass Is a Critical Architectural Flaw

If the backend still has a publicly exposed port on `:8000`, clients can call it directly, **bypassing** rate limits, logs, and authentication policies on NGINX. Always test both the path **through the proxy** and any direct path **to the origin**.

The lab's isolated backend network illustrates reducing exposure. In cloud or Kubernetes, add security groups/NSGs/NetworkPolicies/ingress routing and inspect public IPs, private endpoints, peering, and IPv6. Never assume “the backend has no public domain name” means it cannot be reached directly.

### 14.2. Availability and Single Points of Failure

A single proxy can become a single point of failure. If the backend runs while the proxy stops, users still lose access. If the proxy runs while the backend stops, clients typically see 502. Designing HA requires:

- Multiple proxies or edge services with failover.
- Backend readiness/health checks.
- Appropriate timeouts and retries **only for safe/idempotent operations when explicitly designed**.
- Tracking CPU, memory, connections, queues, p95/p99 latency, 429/502/504, and valid request rates.
- Evaluating infrastructure dependencies like DNS, certificates, service discovery, and upstream networking.

### 14.3. Logs and Sensitive Data

Never let NGINX log raw tokens, cookies, personal data, or sensitive query strings indiscriminately. When using structured logging, define required fields, filtering/redaction, read permissions, retention, and UTC sync. Request IDs must propagate properly across services without replacing authentication.

## 15. Test Matrix and Acceptance Criteria

| ID | Scenario | How to Observe | Expected |
|---|---|---|---|
| T01 | Proxy and backend start | `docker compose ps` / logs | Both services running, no config errors |
| T02 | GET `/health` via proxy | `curl -i 127.0.0.1:8080/health` | HTTP 200, backend JSON |
| T03 | Non-existent route | `curl /khong-ton-tai` | HTTP 404 from backend |
| T04 | Backend unpublished | Compose port check and host probe | No host mapping for backend TCP 8000 |
| T05 | Spoofed XFF header | Send `X-Forwarded-For: 203.0.113.88` | Backend does not receive client's spoofed value verbatim |
| T06 | Small controlled rate limit | Up to 20 lab requests | Throttling observed; 429 may appear |
| T07 | Request body over limit | Send dummy payload >16 KiB | NGINX returns 413 before backend |
| T08 | Backend stopped | `docker compose stop backend` | Proxy returns upstream error, not fake 200 |
| T09 | Backend recovered | `docker compose start backend` | Valid requests return 200 once upstream stabilizes |
| T10 | Valid NGINX config | `nginx -t` | Syntax OK, reload does not break traffic |
| T11 | Request observability | Proxy/backend logs, request ID | Matching records found |
| T12 | Optional HTTPS (if done) | `curl -k https://localhost:8443/health` | TLS active, `forwarded_proto=https` |
| T13 | Direct origin access blocked | Omit `ports` on backend | No published port bypassing NGINX |
| T14 | Rollback and cleanup | `docker compose down`, inspect runtime | Project containers and networks stopped/removed |

**PASS/FAIL note:** every case needs corresponding evidence; never mark PASS from a single response alone. For instance, T04 requires checking Compose published ports; a host timeout could have another cause. T06 requires recording actual request rate if proving the limiter.

## 16. Incident Scenarios for Troubleshooting Practice

### Scenario A — Proxy Returns 502 Immediately After Start

**Observation:** `docker compose ps` shows NGINX running; `/health` returns 502.

**Hypotheses to check:**

1. Backend is not yet ready because `depends_on` controls only start order.
2. `proxy_pass` points to the wrong `backend:8000` or backend is not attached to `app_net`.
3. Application is not listening on `0.0.0.0:8000` inside the container.
4. NGINX holds a stale container IP after recreating the backend.
5. Host/container networking changed or backend hit a runtime error.

**Procedure:** inspect `docker compose ps` and proxy/backend logs; curl localhost from inside the backend; check `nginx -t` and Compose networks. If it was purely a startup race, verify after backend readiness. Never “fix” it by publishing the backend to the Internet.

### Scenario B — All Users Receive 429

**Observation:** after placing NGINX behind a load balancer, many users hit the 5 RPS limit simultaneously.

**Possible explanation:** `$remote_addr` at NGINX is the **load balancer IP**, forcing all clients to share one `lab_per_ip` bucket. The lab config fits only when NGINX is the direct edge. Design a trusted proxy chain and limit by identity/tenant as appropriate, without blindly trusting Internet `X-Forwarded-For`.

### Scenario C — Proxy Has HTTPS Enabled Yet Backend Still Sees `http`

**Observation:** `forwarded_proto` from HTTPS requests still reports `http`.

**Possibilities:** requests hit the HTTP server block rather than the TLS block, `proxy_set_header` is in the wrong `location`, a second proxy sits ahead of NGINX and `$scheme` reflects the hop **to NGINX**, or the app reads a header overwritten by another tier. Trace the actual path, Host/port, access logs, and per-hop policy.

### Scenario D — Updated Backend Image Yet Proxy Still Hits Old IP

**Observation:** backend was recreated, yet NGINX still returns 502 even though Docker DNS updated the service name.

**Handling:** compare DNS/networking and when NGINX resolved the name; reload NGINX as practiced in the lab. In dynamic systems, use proper service discovery and upstream/resolver configuration suited to your NGINX version or ingress controller instead of manual restarts.

### Scenario E — Reverse Proxy Exists Yet Scanner Still Sees Backend Port

**Observation:** an authorized check discovers the backend port is publicly reachable.

**Possible causes:** leftover `ports` in Compose, another LoadBalancer/Ingress publishing directly, overly open firewall/cloud SG, or an unexpected IPv6 route. You must **eliminate the origin bypass path** and retest from the proper vantage point, not merely alter HTTP banners.

## 17. Practice Report Template

Fill in the fields after running the lab. Values marked `<...>` are placeholders to complete, **not pre-measured results**.

```yaml
lab_id: "NETWORK-SECURITY-LAB-005"
topic: "Placing a reverse proxy in front of a sample service"
environment:
  platform: "<Docker Engine/Desktop + version>"
  compose_project: "<directory/project name>"
  ingress: "http://127.0.0.1:8080"
  backend: "backend:8000"
architecture:
  exposed_services:
    - "proxy TCP 8080 on host loopback"
  backend_published_port: false
  app_network_internal: true
test_results:
  t01_compose_start: "<PASS/FAIL/NOT_TESTED>"
  t02_health_through_proxy: "<PASS/FAIL/NOT_TESTED>"
  t03_backend_404: "<PASS/FAIL/NOT_TESTED>"
  t04_backend_not_published: "<PASS/FAIL/NOT_TESTED>"
  t05_xff_spoof_protection: "<PASS/FAIL/NOT_TESTED>"
  t06_rate_limit: "<PASS/FAIL/NOT_TESTED>"
  t07_body_limit: "<PASS/FAIL/NOT_TESTED>"
  t08_upstream_failure: "<PASS/FAIL/NOT_TESTED>"
  t09_recovery: "<PASS/FAIL/NOT_TESTED>"
  t12_optional_tls: "<PASS/FAIL/NOT_TESTED>"
evidence:
  compose_ps: "<output/screenshot or ref>"
  nginx_config_test: "<nginx -t output>"
  http_responses: "<codes/responses/correlation-id>"
  proxy_logs: "<log ref>"
  backend_logs: "<log ref>"
limitations:
  - "HTTP used only on loopback and internal container network"
  - "High load, DDoS, and production HA not tested"
  - "Demo backend has no authorization or database"
security_findings: []
rollback:
  plan: "Revert config, nginx -t, reload; docker compose down on lab cleanup"
decision: "<PASS/FAIL/INCONCLUSIVE>"
```

**INCONCLUSIVE** is appropriate when evidence is insufficient: e.g., IPv6 could not be tested, 429 logs were missing, origin paths were unverified, or Docker issues prevented stable proxy execution. Clearly state limitations rather than claiming complete security.

## 18. Extension Exercises

### Exercise 1 — Prove a Reverse Proxy Is Not a WAF

Explain why NGINX accepting and forwarding requests cleanly does not prove the backend is protected from application flaws. Distinguish the roles of WAF, rate limiting, input validation, and authorization.

*Hint:* a reverse proxy manages traffic paths and enforces certain policies; a WAF applies request-inspection rules; the backend must still enforce per-resource/per-user authorization. No layer fully replaces another.

### Exercise 2 — Two Backends Behind the Proxy

Extend the lab with a second backend (private network only), configure an NGINX `upstream` with two servers, and include each backend's ID in the JSON. Verify routing, health/failover, and logs; do not publish backend ports to the host.

*Requirement:* describe the difference between simple round-robin and active health checks; do not assume NGINX OSS has every commercial feature. Measure p95 when each backend has different latency.

### Exercise 3 — Cloud Origin Protection

Suppose the proxy sits on a public VM and the backend sits on a private VM. Propose inbound security groups for proxy and backend, routes, DNS, identity/service authorization, TLS, and logging. Describe how to verify the backend has no public reachability via secondary IPs, other load balancers, or IPv6.

### Exercise 4 — Trusted Proxy Chain

Place a simulated CDN/load balancer in front of NGINX. Describe:

1. Which `$remote_addr` does NGINX see?
2. Who is allowed to generate a trusted `X-Forwarded-For` header?
3. Why is an overly broad `set_real_ip_from` risky?
4. When rate-limiting by IP, how are users behind shared NAT affected?
5. Besides IP, what rate-limit keys should exist?

### Exercise 5 — Handling 502 Without Exposing the Backend

The backend temporarily fails right after deployment. Write a runbook covering log inspection, private connectivity checks, internal DNS, NGINX config, rollback, communications plan, and retry criteria. Explain why publishing the backend port to the WAN is not an acceptable fix.

### Exercise 6 — Adding Management Policies

If the demo service were replaced with an API modifying router configurations, what additional control layers would be needed? Build a source–destination–port matrix, MFA/VPN/bastion, mTLS/OIDC, fine-grained authorization, audit logs, secret protection, rate limits, and privilege revocation plan.

## 19. Self-Check Questions

1. How does a reverse proxy differ from a forward proxy?
2. Does `expose` prevent other containers from connecting to the backend? Why or why not?
3. Why should the backend not have `ports: 0.0.0.0:8000:8000` in this architecture?
4. Where does NGINX resolve `backend` into an IP address?
5. Why is client-supplied `X-Forwarded-For` untrustworthy?
6. When is `$remote_addr` the IP of an upstream proxy rather than the end user?
7. At which layer do HTTP 404, 413, 429, and 502 differ in this lab?
8. Why does `depends_on` not guarantee the backend is ready to serve requests?
9. Why does reverse proxy protection not replace backend authorization?
10. What are the limitations of IP-based rate limiting when VPNs/NAT exist?
11. Does HTTPS at the proxy guarantee the proxy–backend hop is also encrypted?
12. When the backend stops, why should the proxy not keep returning fake 200 responses?
13. Why must you test direct origin paths after deploying a proxy?
14. Is a timed-out connection test sufficient proof that a firewall blocked it?
15. Which log fields should be saved to correlate a request across proxy and backend?
16. What changes are needed to turn a single-proxy/single-backend lab into an HA, observable architecture?

**Summary:** placing a reverse proxy in front of a sample service is more than configuring `proxy_pass`. A proper lab proves **clients must pass through the proxy**, the backend is not directly exposed, forwarded headers are generated at a trusted boundary, limits and timeouts take effect, logs suffice for investigation, TLS protects hops requiring protection, and recovery plans exist when upstream fails. These principles form the foundation for deploying WAFs, API gateways, Zero Trust access, and practical network defense layers.

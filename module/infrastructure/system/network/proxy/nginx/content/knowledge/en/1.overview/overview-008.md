# Prerequisites and Learning Path from Basic Configuration to Operations

## 1. What Problems Do You Learn Nginx to Solve?

**Nginx** (pronounced roughly like "engine-x") typically sits at the front door of web applications. It can serve static files, receive HTTP/HTTPS requests and forward them to backend applications (**reverse proxy**), distribute traffic across multiple backends, maintain WebSocket/gRPC connections, cache responses, and enforce edge protection policies before requests reach the application.

In the **NETWORK_PROXY_NGINX** module, learners progress from a simple `server` block to systems with **virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting**. The goal is to understand which components a request traverses, pick the right Nginx directives, and prove the configuration works through practical testing.

Typical flow:

```text
Browser / client app
       |
       | DNS -> TCP -> TLS (when using HTTPS) -> HTTP
       v
Nginx :80 / :443
       |-- virtual host (server_name)
       |-- location selection
       |-- blocking/limiting, caching, logging
       |
       +----> static files
       |
       +----> upstream (backend A / backend B / ...)
```

**Distinguishing roles:** A web server can return content itself; a reverse proxy receives requests on behalf of backends and forwards them to backends. Nginx can perform both roles simultaneously across different `server` or `location` blocks.

## 2. Required Prerequisites

You do not need prior experience operating large-scale systems. However, you should understand the concepts below before starting; each item includes a self-check.

| Knowledge area | What to understand | Self-check |
| --- | --- | --- |
| Linux and CLI | Absolute paths, file read permissions, processes, services, `sudo`, text editors | Locate config files, read logs, run `systemctl status nginx` on systemd systems |
| Networking basics | IP, port, DNS, localhost, TCP, client/server, firewall | Explain why `127.0.0.1:3000` accepts connections only on the local machine |
| HTTP | Method, URL, path, query string, headers, 2xx/3xx/4xx/5xx status codes | Use `curl -i` to inspect status and headers |
| Web and backend | Static HTML files, APIs, `/health` paths, backend listening on a port | Run or prepare an HTTP application returning `200 OK` |
| TLS/HTTPS | Certificates, domain names, CAs, private keys, handshake, HTTP vs. HTTPS | Explain a hostname-mismatch certificate error |
| Config and testing | Config blocks, `;` semicolons, syntax check before reload | Distinguish `nginx -t`, reload, and restart |

You should have **a Linux host/VM/container**, Nginx installed, `curl`, permission to edit configuration in a lab environment, and **one or two test HTTP backends** (e.g., running on ports 3000 and 3001). A dedicated machine or lab environment prevents impacting user-facing services. Docker is a convenient option, though not mandatory.

Before each lab, clarify three things: **which port Nginx listens on**, **which address the backend listens on**, and **which hostname/path the client will send**.

## 3. Configuration Model to Grasp First

Nginx organizes configuration by **context**. A directive valid in one context may be invalid in another.

| Context / component | Common role and placement |
| --- | --- |
| `events { ... }` | Connection-processing settings at the main config level |
| `http { ... }` | Holds HTTP config, `server`, `upstream`, cache zones, log formats… |
| `server { ... }` | A virtual host, selected by address/port and matching `Host`/SNI |
| `location ... { ... }` | Handles requests based on normalized URI and location selection rules |
| `upstream group_name { ... }` | Defines a pool of backend servers for `proxy_pass` to use |
| `stream { ... }` | Proxies TCP/UDP at the transport layer; distinct from HTTP proxying in `http` |

In many installations, `/etc/nginx/nginx.conf` contains `http { include /etc/nginx/conf.d/*.conf; }`. In that case, files in `conf.d` are **already inside the `http` context**: write `server` or `upstream` directly inside them, without wrapping another `http { ... }`. Distributions may use `sites-available`/`sites-enabled` or another layout; inspect the live configuration with `nginx -T` before choosing a path.

Easily confused concept pairs:

- **`listen` and `server_name`:** `listen` selects the socket where Nginx accepts connections; `server_name` helps choose the virtual host on that socket. DNS must point the hostname to the right IP, yet DNS does not create a virtual host.
- **`root` and `alias`:** `root` appends the URI to the root directory; `alias` replaces the URI prefix matched by `location` with a directory path. A trailing `/` on paths can affect mapping.
- **`proxy_pass` with and without a URI part:** Inside `location /api/`, `proxy_pass http://app;` usually keeps the URI `/api/users`; whereas `proxy_pass http://app/;` replaces the `/api/` prefix with `/`, so the backend receives `/users`. Test with real URIs, especially when rewrites are involved.
- **Reload and restart:** Reload after valid syntax validation lets Nginx swap configurations gracefully; restart stops and starts the service, which can disrupt existing connections.
- **Reverse proxy and forward proxy:** A reverse proxy protects/represents servers behind it; a forward proxy serves clients reaching external targets.

When multiple `location` blocks exist, Nginx prioritizes exact match `=`; then evaluates the longest prefix and regular expressions per precedence rules, where `^~` can stop regex evaluation. Never assume `location` blocks are evaluated strictly top to bottom.

## 4. Learning Path with Acceptance Milestones

| Stage | Study and practice | Acceptance evidence |
| --- | --- | --- |
| 0. Setup | Install Nginx, learn config/log paths, `curl`, ports, and permissions | `nginx -t` succeeds; know where to read access/error logs |
| 1. Basic web server | `listen`, `server`, `return`, `root`, `index`, `try_files` | Returns `200` for static pages and `404` for missing paths |
| 2. HTTP routing | Virtual hosts, `server_name`, `location`, `root`/`alias`, redirects | Two hostnames or two paths receive distinct results |
| 3. Reverse proxy | `proxy_pass`, forwarded headers, URIs, timeouts, and backend error codes | Request reaches backend via Nginx; backend sees expected path/headers |
| 4. Load balancing | `upstream`, round robin, `least_conn`, passive failure | Multiple instances receive requests; know what happens when one fails |
| 5. HTTPS | Certificates, private keys, TLS termination, HTTP → HTTPS redirect | `curl` verifies hostname and certificate chain |
| 6. Advanced features | Selective caching, WebSocket upgrade, gRPC proxying | Observe cache hit/miss; test real WebSocket or gRPC connections |
| 7. Edge protection | Allow/deny, request limits, connection/timeout limits, trusting front proxies | Excessive requests are limited; real IP follows trust chain |
| 8. Observability and troubleshooting | Access/error logs, upstream timing, `curl -v`, `openssl`, reload/rollback | Diagnose 403/404/502/504 scenarios with evidence |
| 9. Capstone | Integrate config with backends, HTTPS, logs, fault testing | Have config, test commands, outputs, and rollback steps |

This sequence is intentional: learn **selecting the right virtual host and location** before proxying, and learn **the flow from Nginx to upstream** before tuning caching or rate limiting.

## 5. Foundational Practice: From First Response to Static Pages

### 5.1. Surveying the Environment

On your practice host, run:

```bash
nginx -v
sudo nginx -t
sudo nginx -T
curl --version
```

`nginx -t` validates syntax and several resources Nginx must open; `nginx -T` also prints the merged configuration from all `include`s. `nginx -T` output may contain sensitive data from configuration files, so do not post it verbatim on forums or external logging systems.

Create a separate `server` config file in a directory actually included by `http`. For example:

```nginx
server {
    listen 8080;
    server_name localhost;
    default_type text/plain;

    location = /health {
        return 200 "nginx ready\n";
    }
}
```

Test and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
curl -i http://127.0.0.1:8080/health
```

On non-systemd systems, you can use `sudo nginx -s reload` if Nginx is already running and PID permissions allow. Make sure you edit the file Nginx actually loads; a file placed in the wrong directory may have valid syntax yet never be used.

**Pass** when the response shows `200 OK` and body `nginx ready`. On `connection refused`, check service/port; if content comes from another server, inspect socket and host matching.

### 5.2. Serving Static Files

Assume `/srv/www/site/index.html` exists and the Nginx worker user has read permission on the file and execute/traverse permission on parent directories. You can use a separate server:

```nginx
server {
    listen 8081;
    server_name site.example.test;
    root /srv/www/site;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Test the virtual host without configuring DNS:

```bash
curl -i -H "Host: site.example.test" http://127.0.0.1:8081/
curl -i -H "Host: site.example.test" http://127.0.0.1:8081/not-found
```

Nonexistent paths must return `404`. For SPAs, falling back to `/index.html` is sometimes needed; do that only for SPA routes, because falling back for all URLs can make APIs or missing files wrongly return `200`.

### 5.3. Virtual Hosts, Locations, and Path Mapping

Create another `server` on the same `listen` with a different `server_name`, then send different `Host` values to observe virtual-host selection. Clearly distinguish `location = /health`, `location /assets/`, and `location ~ \.php$` when analyzing routing precedence.

If you use:

```nginx
location /images/ {
    alias /srv/shared-images/;
}
```

then URI `/images/logo.png` maps to `/srv/shared-images/logo.png`. Avoid casually replacing `alias` with `root` because the resolved path will differ. Always test both with and without a trailing `/` on the URI.

## 6. Practicing Reverse Proxy and Load Balancing

Prepare an HTTP backend listening on `127.0.0.1:3000`, with a `/health` endpoint returning at least a hostname/instance ID so you can distinguish instances when scaling to multiple backends.

The example below belongs in the **`http` context** (e.g., placed in a file included inside `http`):

```nginx
upstream app_backend {
    server 127.0.0.1:3000;
}

server {
    listen 8082;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

Test:

```bash
curl -i -H "Host: app.example.test" http://127.0.0.1:8082/health
```

Answer for yourself: which path, `Host`, and `X-Forwarded-Proto` did the backend see? `proxy_pass` forwards the request over HTTP to the backend; Nginx remains the endpoint the client connects to.

To practice load balancing, start another instance on port 3001 and update the upstream to:

```nginx
upstream app_backend {
    server 127.0.0.1:3000 max_fails=3 fail_timeout=10s;
    server 127.0.0.1:3001 max_fails=3 fail_timeout=10s;
}
```

By default, Nginx distributes using **weighted round robin** (when no weights are set, backends rotate in turn). You can place `least_conn;` at the top of `upstream` to prefer the backend with fewer active connections; the right choice should reflect real workload patterns. `max_fails`/`fail_timeout` are part of **passive** failure checking, not equivalent to continuous active health checks. When stopping one backend, observe both timeouts and the possibility that an in-flight request still fails.

**Mandatory check question:** When a backend returns `404`, does Nginx automatically generate `502`? No: `404` from the backend is normally passed back to the client; `502` typically occurs when Nginx cannot receive a valid response from the upstream. Distinguish the origin of error codes via access/error logs.

## 7. Moving from HTTP to HTTPS

TLS termination at Nginx lets clients speak HTTPS to Nginx, while Nginx-to-backend connections can use HTTP on a controlled internal network or HTTPS when end-to-end encryption is required. Before configuring, you need a **real hostname**, a matching certificate and private key, and clarity on who handles certificate issuance/renewal.

A baseline configuration once certificates are issued and file paths are accurate:

```nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /path/to/fullchain.pem;
    ssl_certificate_key /path/to/privatekey.pem;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}

server {
    listen 80;
    server_name app.example.com;
    return 301 https://$host$request_uri;
}
```

These `server` blocks use the `upstream app_backend` defined earlier and are templates only; **`/path/to/...` paths must be replaced with real files**. When using ACME HTTP-01, you may need a dedicated challenge path before turning on full redirection.

Verify with `curl -Iv https://app.example.com/` and `openssl s_client -connect app.example.com:443 -servername app.example.com`. TLS connection errors differ from backend HTTP errors: check DNS, port, SNI, expiry, and CA chain before blaming the proxy. Never use `curl -k` as proof of a valid certificate; in labs you may use `--cacert` to trust a test CA. Protect the private key with least-privilege permissions; only enable HSTS once all required hostnames serve HTTPS stably.

## 8. Advanced Topics and Common Pitfalls

### 8.1. Controlled Caching

Nginx caching helps when many clients request the same shareable content. Configuration typically defines a storage zone in `http`:

```nginx
proxy_cache_path /var/cache/nginx levels=1:2
                 keys_zone=public_assets:10m max_size=1g
                 inactive=30m use_temp_path=off;
```

And in the `location` serving cacheable resources:

```nginx
location /assets/ {
    proxy_pass http://app_backend;
    proxy_cache public_assets;
    proxy_cache_valid 200 10m;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

The cache directory must exist or be created appropriately by Nginx with write permissions. Verify `MISS` followed by `HIT` via `X-Cache-Status`, while inspecting cache keys, `Cache-Control`, cookies, authorization headers, and invalidation rules. **Only cache public data safe to share**; per-user session responses, personal information, or data needing immediate consistency must be evaluated separately.

### 8.2. WebSocket and gRPC

WebSocket starts with an HTTP Upgrade; in many Nginx setups, hop-by-hop headers must be explicitly forwarded to the backend:

```nginx
# Placed in the http context
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Placed inside the WebSocket location
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
proxy_pass http://app_backend;
proxy_read_timeout 1h;
```

The last lines are **directives to insert inside a `location`**, not a complete server config. Test the `101 Switching Protocols` handshake, bidirectional data, and connection closure on timeout. `proxy_read_timeout` is the wait between successive reads from the upstream, not by default a total session duration cap.

gRPC uses HTTP/2 and is proxied with `grpc_pass`, such as `grpc_pass grpc://grpc_backend;` inside a matching `location` after defining `upstream grpc_backend`. Check HTTP/2 support, gRPC status codes, timeouts, and TLS on both sides. **Do not substitute `proxy_pass` for `grpc_pass` out of habit**, because they are two different proxy types.

### 8.3. Rate Limiting, Access Control, and IP Trust

Define a limit zone in `http`:

```nginx
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
```

Apply in a `location` that has `proxy_pass` to a backend:

```nginx
limit_req zone=api_per_ip burst=20 nodelay;
```

Send requests above the threshold and observe status codes and logs; by default Nginx typically returns `503` for requests rejected by `limit_req`, which can be changed with `limit_req_status` (e.g., 429). `allow`/`deny` is useful for admin routes, yet does not replace application authentication and authorization.

If a CDN or load balancer sits in front of Nginx, `$remote_addr` initially may be that proxy's address. Use `set_real_ip_from` only with **genuinely trusted** proxy ranges and configure `real_ip_header` to match the architecture; never treat client-supplied `X-Forwarded-For` as trusted identity.

## 9. Operations, Diagnostics, and Recovery

A safe configuration change follows a steady rhythm: **record the running version → make small edit → `nginx -t` → reload → test live flow → read logs**. If errors occur, restore the previous config file, validate, and reload again. Recognize that a successful `reload` does not guarantee backends or TLS work properly; only live requests confirm that.

Signals to observe include request counts and HTTP status codes, total latency `$request_time`, upstream latency `$upstream_response_time`, selected backend `$upstream_addr`, plus timeout and 5xx rates. When defining `log_format`, place it in the `http` context; ensure logs do not inadvertently record tokens, sensitive cookies, or personal data.

| Symptom | First investigation direction |
| --- | --- |
| Cannot connect to Nginx | Is Nginx running, `listen`ing on the right port/IP, or blocked by firewall/port mapping? |
| `404 Not Found` | Right `Host`/`server_name` and `location`? How did `proxy_pass` alter the URI? Does the static file exist? |
| `403 Forbidden` | File/directory permissions, `deny`, missing index when autoindex is off, system security policy |
| `502 Bad Gateway` | Backend dead/wrong port, socket/refused, protocol error, upstream closed connection, upstream TLS error |
| `504 Gateway Timeout` | Backend connect or response too slow; check `proxy_connect_timeout`, `proxy_read_timeout`, and app processing time |
| Redirect loop / wrong scheme | `X-Forwarded-Proto` header, backend redirect logic, HTTP↔HTTPS across multiple proxies |
| WebSocket drops prematurely | Upgrade headers, timeouts, heartbeats, intermediate proxies |
| Wrong cached data | Cache key, TTL, cookies/auth, variations by host/query/header |
| TLS errors | Hostname/SNI, certificate and chain, expiry, port 443, client trust store |

Baseline diagnostic commands:

```bash
sudo nginx -t
curl -v -H "Host: app.example.test" http://127.0.0.1:8082/health
curl -i http://127.0.0.1:3000/health
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Log paths, access permissions, and service names vary by installation. When comparing direct `curl` against the backend with `curl` through Nginx, keep the same URI and required headers to isolate faults. Only increase timeouts after identifying why the upstream is slow; large timeouts can mask hung backends and hold resources longer.

## 10. End-of-Path Capstone Project

Build a small system with a static site `site.example.test`, an API `app.example.test`, two backends returning an instance ID, and Nginx as the entry point. You can use `.test` hostnames with a hosts file and lab ports; for real HTTPS, use appropriate domains and certificates.

Acceptance requirements:

1. **Routing:** Both virtual hosts reach their intended targets; `/health` returns 200, nonexistent routes return appropriate errors.
2. **Reverse proxy:** The API receives the expected path and headers; test both `proxy_pass` preserving and replacing the URI prefix.
3. **Load balancing:** Requests alternate across the two backends; stop one backend, observe errors/recovery time, and describe the limits of passive failure detection.
4. **HTTPS:** Clients validate the certificate and hostname; HTTP redirects appropriately; requests reaching the app know the original scheme.
5. **Advanced:** Choose one public endpoint to cache and observe hit/miss; test a WebSocket or gRPC endpoint if the backend supports it.
6. **Access control:** Admin routes have an access policy; API routes have rate limiting and a deterministic status code when exceeded.
7. **Operations:** Save validated configs, `curl`/test commands and outputs, useful log samples, a simulated 502/504 failure case, and a rollback procedure.

**Learning deliverables** should include: a request-flow diagram from client to Nginx/backend; annotated config files noting contexts; reproducible test commands; a table of expected vs. actual results; and a diagnostic log for an intentionally induced failure. With this evidence, learners not only remember Nginx directives but can explain and operate the path of a web request.

## 11. How to Continue Self-Study After Completion

Once these milestones are met, expand according to practical needs: HTTP/2 and HTTP/3 on your running Nginx version, per-workload timeout policies, upstream TLS and backend authentication, monitoring/log aggregation, configuration as code, and release pipelines with automated testing. Before using a new directive, always cross-check **Nginx version, compiled modules, and allowed contexts**.

Consult syntax directly from official documentation: [NGINX Documentation](https://nginx.org/en/docs/), especially [HTTP Core](https://nginx.org/en/docs/http/ngx_http_core_module.html), [HTTP Proxy](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [HTTP Upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html), and the [Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html).

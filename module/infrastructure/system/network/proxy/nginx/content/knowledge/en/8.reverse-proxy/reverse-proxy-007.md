# Configuring the Host Header Sent to the Application and Its Impact on Upstream Virtual Hosts

## 1. Context and Objectives

Nginx acting as a **reverse proxy** creates two HTTP hops that can carry **two different Host values**:

1. **Client → Nginx:** the browser accesses `shop.example.test`, and Nginx selects the public virtual host.
2. **Nginx → backend:** Nginx connects to `10.0.0.11:9000` or `upstream app_pool` and sends a new HTTP request; the Host of this request is determined by proxy configuration.

If the backend operates multiple virtual hosts sharing an IP:port, the Host sent by Nginx can determine which website/tenant is selected. Misconfiguration typically manifests as 404, redirects to an internal domain, or responses from the default site despite connecting to the right backend.

This lesson belongs to the **Reverse proxy** chapter of the **NETWORK_PROXY_NGINX** module. Learners apply this knowledge when working with web servers, virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while connecting it to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of applications.

After this lesson, learners will be able to:

- Distinguish the Host sent by the client from the Host received by the upstream; predict which virtual host is selected at each tier.
- Distinguish `$host`, `$http_host`, `$proxy_host`, and `$server_name`.
- Choose between sending the public Host, a fixed backend Host, or keeping the default.
- Understand why HTTP Host, TLS SNI, and the backend HTTPS certificate name must be designed together.
- Inspect actually received headers, detect `proxy_set_header` inheritance mistakes, and evaluate impacts on redirects, caching, tenants, and security.

## 2. Two Virtual Host Selections for a Single Request

A request arrives at the frontend:

~~~http
GET /products/42 HTTP/1.1
Host: shop.example.test
~~~

Nginx configuration:

~~~nginx
upstream app_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name shop.example.test;

    location / {
        proxy_pass http://app_pool;
    }
}
~~~

Processing tree:

~~~text
Client
Host: shop.example.test
       │
       ▼
Nginx public :80
server_name shop.example.test
       │
       │ proxy_pass http://app_pool
       │ Which Host is sent upstream?
       ▼
10.0.0.11:9000 or 10.0.0.12:9000
       │
       ├─ Host: app.internal.test    → main app
       ├─ Host: admin.internal.test  → admin app
       └─ Other Host                 → default virtual host
~~~

**The hostname used to select `server` on the public Nginx is not automatically reused as the Host of the upstream request.** If the backend only accepts `app.internal.test`, requests containing `Host: app_pool` or `Host: shop.example.test` may fall into the backend's default site.

The TCP connection address and the Host value are two separate elements. Nginx can connect to `10.0.0.11:9000` yet send `Host: app.internal.test`. The backend uses IP/port to accept the connection and may use Host to select the virtual host.

### 2.1. Default Host of Nginx Proxy

When not overridden, the HTTP proxy module uses defaults equivalent to:

~~~nginx
proxy_set_header Host $proxy_host;
proxy_set_header Connection close;
~~~

`$proxy_host` is the name and port from the target declared in `proxy_pass`. With `proxy_pass http://app_pool;`, the default Host name is `app_pool`; Nginx **does not automatically replace it with the IP of the selected member**.

| Step | Value in Example |
|---|---|
| Host sent by client | `shop.example.test` |
| Public Nginx virtual host | `shop.example.test` |
| Actual backend selected | `10.0.0.11:9000` |
| Default proxy Host | `app_pool` |
| Virtual host expected by backend | `app.internal.test` |

Thus, changing `proxy_pass` from a hostname to an upstream group name can change Host **even when backend IPs stay identical**.

### 2.2. HTTP/2 and gRPC

In HTTP/1.1, Host is a mandatory header field in standard requests. HTTP/2 carries authority information (typically via the `:authority` pseudo-header). Nginx processes requests according to the respective protocol and module; architecturally, the key point remains: **the service name received by the backend may differ from the service name accessed by the client**. For gRPC, use `grpc_pass` and `grpc_set_header` under the gRPC module rather than mechanically copying `proxy_set_header`.

## 3. Variables `$host`, `$http_host`, `$proxy_host`, and `$server_name`

| Variable | Meaning | Points to Note |
|---|---|---|
| `$http_host` | Value of the Host header received from the request | May contain a port, may be empty if no Host header; reflects client-supplied input |
| `$host` | Hostname determined by Nginx in order: request line, Host header, then selected server name | Has fallback; typically omits the port unlike `$http_host` |
| `$proxy_host` | Name/port of the target specified in `proxy_pass` | May be a backend hostname or an upstream group name |
| `$server_name` | Primary name of the selected Nginx virtual host | Not necessarily a virtual host name that the backend serves |

Example request:

~~~http
GET /items HTTP/1.1
Host: shop.example.test:8080
~~~

If Nginx processes `server_name shop.example.test;` and `proxy_pass http://app_pool;`, the variables typically hold:

~~~text
$http_host   = shop.example.test:8080
$host        = shop.example.test
$server_name = shop.example.test
$proxy_host  = app_pool
~~~

If `proxy_pass http://127.0.0.1:9000;`, then `$proxy_host` represents `127.0.0.1:9000`. `$host` and `$server_name` often happen to match on simple sites, yet they serve different purposes.

**Public port:** If an application relies on Host to generate URLs with `:8080`, `proxy_set_header Host $host;` can drop the port part. `$http_host` can preserve the port, but you need a policy restricting allowed client Host values instead of forwarding unchecked input. When the public origin is fixed and known, configuring the app or proxy to use that origin is clearer.

**Missing Host:** `$http_host` can be empty; Nginx may omit sending the Host header if `proxy_set_header` evaluates to an empty string. `$host` falls back to the server name, though an invalid HTTP/1.1 Host request may be rejected by Nginx before proxying.

## 4. Three Strategies for Sending Host to the Backend

### 4.1. Preserve the Public Host with `$host`

~~~nginx
location / {
    proxy_pass http://app_pool;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

With client `Host: shop.example.test`, the backend receives `Host: shop.example.test`. This works when the backend is already configured for that virtual host, or a multi-tenant application uses the public hostname for tenant selection.

If the backend only accepts `app.internal.test`, the result may be 404. Therefore, the first question when choosing `$host` is: **does the backend actually serve this public host?**

### 4.2. Use a Fixed Internal Host

~~~nginx
location / {
    proxy_pass http://app_pool;

    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
~~~

The backend receives two distinct pieces of information:

~~~http
Host: app.internal.test
X-Forwarded-Host: shop.example.test
X-Forwarded-Proto: http
~~~

- **Internal Host** selects the correct virtual host.
- **X-Forwarded-Host** informs the app of the public hostname, if the app is configured to trust headers only from trusted proxies.
- **X-Forwarded-Proto** indicates the protocol Nginx directly observes. If Nginx sits behind a TLS-terminating CDN and receives internal HTTP, `$scheme` can be `http` even though the browser used HTTPS.

Prevent the backend from trusting forwarded headers sent directly by arbitrary clients. Only use them inside a trusted proxy model with clear network boundaries.

### 4.3. Keep the Default Host via `$proxy_host`

If the backend serves the hostname used in `proxy_pass`, overriding Host may be unnecessary:

~~~nginx
location / {
    proxy_pass http://app.internal.test;
}
~~~

Here `$proxy_host` matches the backend's hostname. However, if switched to `proxy_pass http://app_pool;`, the default Host changes to `app_pool`. That fails if the backend has no virtual host with that name.

### 4.4. Forward Raw Host with `$http_host` Only When Needed

~~~nginx
proxy_set_header Host $http_host;
~~~

This value can preserve a public port or the exact client Host formatting, but it can also be empty and depends on untrusted external input. Never use the raw value to decide tenants, build password-reset links, or create redirects without validating against allowed hostnames.

### 4.5. Selection Table

| Requirement | Suggested Upstream Host | Condition to Check |
|---|---|---|
| Backend serves public hostnames | `$host` | Hostname allowlist, tenant config, and public URLs |
| Backend only has one internal virtual host | Fixed `app.internal.test` | Configure public origin / trusted forwarded headers |
| Backend uses the exact hostname in `proxy_pass` | `$proxy_host` | Renaming the upstream group changes Host |
| Need to preserve public port | Validated authority value | Do not blindly trust arbitrary raw client Host strings |
| Multiple tenants and shared cache | Validated public host | Separate tenant and cache keys, enforce auth |

## 5. Lab: Two Virtual Hosts on the Same Backend

A simple way to verify this is using Nginx itself as frontend on port 8080 and simulated backend on port 9000. The following file is **standalone** and meant for lab use; do not insert it verbatim inside an existing `http` block:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:9000;
    }

    # Backend: default virtual host.
    server {
        listen 9000 default_server;
        server_name _;
        return 404 "backend-default-vhost\n";
    }

    # Backend: primary application virtual host.
    server {
        listen 9000;
        server_name app.internal.test;

        add_header X-Demo-Vhost "app.internal.test" always;
        add_header X-Demo-Host "$http_host" always;

        location / {
            return 200 "backend-selected\n";
        }
    }

    # Frontend: reject unconfigured hostnames.
    server {
        listen 8080 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 8080;
        server_name shop.example.test;

        location / {
            proxy_pass http://app_pool;
            proxy_set_header Host app.internal.test;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
}
~~~

This config only demonstrates HTTP on lab ports. `return 444` is an Nginx-specific code that closes the connection. The name `_` is not a wildcard; **`default_server`** is what determines the default virtual host on that listener.

First, send requests directly to the backend:

~~~bash
curl -i -H 'Host: app.internal.test' \
  http://127.0.0.1:9000/products/42

curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:9000/products/42
~~~

Expected: the first request hits `app.internal.test` on the backend, returning `200` and `X-Demo-Vhost`; the second hits the default backend and returns `404`. **IP and port are identical; only Host differs.**

Send through the frontend:

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/products/42
~~~

Expected: `200` and `X-Demo-Host: app.internal.test`. Here the frontend switched Host to the matching backend virtual host.

In the lab, change just the line `proxy_set_header Host app.internal.test;` to:

~~~nginx
proxy_set_header Host $host;
~~~

After validating and reloading, the public request may return `404` because the backend only accepts `app.internal.test`. If you remove the `Host` line altogether and have no parent `Host` directive, the default Host becomes `app_pool`, and the backend again enters the default vhost.

**Lesson:** `nginx -t` can pass in all three configurations. To know which is right, check the backend's virtual host expectations and test with real requests.

## 6. `proxy_set_header` Inheritance Pitfall

`proxy_set_header` can be declared in `http`, `server`, or `location` contexts. These directives **are inherited from a parent level only when the current level declares no `proxy_set_header` directives at all**.

Example:

~~~nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;
        server_name shop.example.test;

        location /api/ {
            proxy_pass http://app_pool;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
~~~

Because `location /api/` contains `proxy_set_header X-Request-ID ...`, the two declarations in `http` are not inherited as operators often expect.

If Host and Proto are needed in that location, redeclare them:

~~~nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Other required headers such as `X-Real-IP` and `X-Forwarded-For` must also be managed consistently. When sharing settings via `include`, place contents in the right context and avoid duplicates or omissions.

When a route suddenly returns 404 after adding a tracing header, inspect the entire `proxy_set_header` set in `nginx -T`. A `Host` defined at a parent level may no longer apply in the edited location.

## 7. HTTP Host, TLS SNI, and Upstream HTTPS Certificates

### 7.1. Two Separate Layers on the Connection to the Backend

If the backend uses HTTPS, Nginx must perform the **TLS handshake before sending the HTTP Host**:

~~~text
Browser --HTTPS--> Nginx public
                      │
                      ├─ TCP to 10.0.0.11:8443
                      ├─ TLS ClientHello + SNI: app.internal.test
                      ├─ Backend presents certificate for app.internal.test
                      └─ HTTP request Host: app.internal.test
                                     │
                                     ▼
                          HTTPS backend / virtual host
~~~

There are three names/addresses that do not have to match:

- IP:port used to connect.
- SNI/name used to verify the backend certificate.
- HTTP Host used to select the backend's virtual host after TLS.

**`proxy_set_header Host` does not set SNI.** A successful TLS handshake also does not prove the HTTP Host will select the right application.

### 7.2. Configuring SNI and Certificate Verification

Suppose all backends on port 8443 have certificates valid for `app.internal.test`, signed by an internal CA. In the `http` context:

~~~nginx
upstream secure_app_pool {
    server 10.0.0.11:8443;
    server 10.0.0.12:8443;
}
~~~

In the frontend `server`:

~~~nginx
location / {
    proxy_pass https://secure_app_pool;

    # HTTP Host for the application-side virtual host.
    proxy_set_header Host app.internal.test;
    proxy_set_header X-Forwarded-Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    # TLS SNI name and name to verify against the certificate.
    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ssl/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Explanation:

1. `proxy_pass https://secure_app_pool;` opens a TLS connection to a pool member.
2. `proxy_ssl_server_name on;` enables sending SNI to the upstream.
3. `proxy_ssl_name app.internal.test;` selects the name used for SNI and upstream identity verification.
4. `proxy_ssl_verify on;` enables server certificate verification.
5. `proxy_ssl_trusted_certificate` specifies the trusted CA bundle.
6. `proxy_set_header Host app.internal.test;` controls the HTTP Host after the TLS handshake completes.

Every backend in the pool must present compatible certificates and virtual hosts. If one node is misconfigured, part of the requests may fail with TLS/502 while another node stays healthy.

Under typical defaults, `proxy_ssl_server_name` is `off` and `proxy_ssl_verify` is `off`. Therefore, `proxy_pass` using `https://` **does not mean Nginx automatically verifies backend identity thoroughly**. When verification is required, enable the appropriate directives and supply the proper CA.

### 7.3. Why Changing Host Alone Still Does Not Fix TLS

If the backend selects its certificate based on SNI and the outbound SNI is missing or wrong, the TLS handshake can fail before the backend ever reads the HTTP Host. Conversely, if SNI and certificate are valid yet the HTTP Host is `secure_app_pool`, the backend HTTP server may still fall back to the default vhost, returning 404/421 depending on the server.

Browser-side SNI to the public Nginx (e.g., `shop.example.test`) **does not automatically become** Nginx-side SNI to the backend (e.g., `app.internal.test`). These are two distinct TLS connections.

When a backend has multiple HTTPS nodes, sending one internal Host/SNI to all nodes works only if every node serves that name. Never point internal Host values to selected IPs without understanding topology, CA, and virtual hosts.

## 8. Public Origin, `X-Forwarded-Host`, and `X-Forwarded-Proto`

### 8.1. Backend Receives the Correct Internal Host Yet Generates Wrong URLs

Suppose Nginx sends `Host: app.internal.test` and the backend processes the request properly. However, the application returns:

~~~http
HTTP/1.1 302 Found
Location: http://app.internal.test/login
~~~

External browsers may not resolve `app.internal.test`. The cause is the application treating its **internal serving Host** as the **public URL**.

Remediation options:

- Configure an explicit **public base URL** in the application, such as `https://shop.example.test`.
- Or provide `X-Forwarded-Host`, `X-Forwarded-Proto`, and normalized public port; configure the framework to **trust these headers only when requests arrive from trusted reverse proxies**.
- Where appropriate, `proxy_redirect` can rewrite certain `Location`/`Refresh` response headers, though it operates on **upstream responses**, not request HTTP Host selection.

Do not rely solely on `proxy_redirect` to mask public-origin problems, as the application may emit absolute URLs in HTML, emails, API docs, cookies, or OAuth/OIDC callbacks.

### 8.2. Trusting Forwarded Headers in the Right Place

A common header group:

~~~nginx
proxy_set_header Host app.internal.test;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

These headers are **actively set by Nginx when connecting to the backend**. Even so, the application must restrict which proxies are trusted. If the backend can be accessed directly and honors `X-Forwarded-Host` from any client, an attacker can spoof public URLs in password reset flows, redirects, or logs.

`$proxy_add_x_forwarded_for` appends the client address Nginx sees to any existing `X-Forwarded-For` header. The pre-existing portion could have been forged by the client. If the backend needs the true IP for auth or rate limiting, it must rely on a **trusted proxy chain**, never blindly taking the first item in the header as identity.

### 8.3. Nginx Behind a CDN or Load Balancer

~~~text
Browser --HTTPS--> CDN/LB --HTTP--> Nginx --HTTP--> App
                   TLS terminated  $scheme=http
~~~

If Nginx uses `X-Forwarded-Proto $scheme`, the app receives `http` even though the browser used HTTPS. An app enforcing HTTPS may emit continuous redirects or misconfigure cookies.

The solution is to establish which tier owns public host/scheme, propagate information across trusted proxy boundaries, or use HTTPS between edge and origin. **Never implicitly trust `X-Forwarded-Proto` or `X-Forwarded-Host` sent by arbitrary Internet clients.**

## 9. Validating Hosts and Preventing Tenant Misrouting

Host can influence tenant selection, login paths, password reset URLs, SSO callbacks, and access control. Forwarding `$host` without restricting allowed hostnames can route requests to the wrong tenant or generate unintended URLs.

Example system serving a single hostname on port 8080:

~~~nginx
server {
    listen 8080 default_server;
    server_name _;
    return 444;
}

server {
    listen 8080;
    server_name shop.example.test;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host shop.example.test;
    }
}
~~~

This is merely an **illustrative approach**: the default server rejects unknown Hosts using Nginx's special `444` code. `server_name _` is a conventional dummy name, **not** a wildcard; what makes it the default vhost is `default_server` on that listener. With TLS, also consider the default certificate/SNI design before HTTP handling.

If the system intentionally serves multiple public hostnames, maintain an appropriate allowlist/mapping; do not use a single fixed Host that unintentionally merges all tenants.

### 9.1. Host Affects Rate-Limiting Policies

If Nginx uses `limit_req_zone` with a key including `$host`, each valid host can be counted separately. Sending a shared internal Host to the backend does not alter the frontend request's `$host` value used for rate limiting.

However, if the backend itself rate-limits by the Host it receives, mapping multiple public domains to a single internal Host can lump all tenants into one bucket. Clarify **which tier enforces limits and on what key**.

## 10. Host and Caching: Preventing Cross-Response Sharing

An overlooked risk when reverse-proxying multiple virtual hosts is **a cache key that ignores the public Host**.

HTTP proxy cache in Nginx has the default cache key:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

If two public hostnames share `proxy_pass http://app_pool;`, `$proxy_host` is identical for both. When the backend returns different responses per public Host for the same URI, the default cache key can collide.

Example:

~~~text
Host: shop-a.example.test  GET /catalog  -> content A
Host: shop-b.example.test  GET /catalog  -> content B

$proxy_host   = app_pool  (both)
$request_uri = /catalog   (both)
~~~

In that case, evaluate splitting the cache key by validated hostname, for instance:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

An example in the proper context:

~~~nginx
# Placed in http:
proxy_cache_path /var/cache/nginx/public
                 levels=1:2 keys_zone=public_cache:10m inactive=10m;

# Placed in a server that validates allowed Hosts:
location /public/ {
    proxy_pass http://app_pool;
    proxy_set_header Host $host;

    proxy_cache public_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 1m;
}
~~~

This example is strictly for publicly cacheable content. Adding `$host` only **partitions** the cache by hostname; it does not ensure safety for `Authorization`, cookies, sessions, private responses, `Cache-Control`, or `Vary`. Those require proper bypass/no-cache policies and testing across multiple users/tenants.

If the backend uses a fixed internal Host for every request while content varies by a tenant stored in another header, the cache key must reflect that trusted tenant identity, not just the hostname.

## 11. WebSocket and gRPC Also Need Appropriate Host/Authority

### 11.1. WebSocket Starts with an HTTP Handshake

A WebSocket backend may choose its virtual host via Host just like standard HTTP endpoints. At the same time, Nginx must configure connection-upgrade headers.

Variable declaration in `http`:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

In a server with an appropriate `upstream ws_pool`:

~~~nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 60s;
}
~~~

If the WebSocket backend only accepts `ws.internal.test`, set the fixed Host accordingly. A successful TCP connection with the wrong Host can still result in 404 or a failed upgrade, even when `Upgrade` is passed properly.

### 11.2. gRPC Has Its Own Directive Set

gRPC uses HTTP/2 and identifies services via authority/method path. When using `grpc_pass`, look at gRPC module directives such as `grpc_set_header`. **`proxy_set_header` from the HTTP proxy module is not the directive for requests routed through `grpc_pass`.**

When a gRPC backend has multiple virtual hosts, verify the authority/Host received by the backend, configure SNI if using TLS, and verify RPC method paths. Use a real gRPC client to check requests/status/trailers; `curl -I` is only a basic HTTP check.

### 11.3. Do Not Blame Every Upstream Error on Host

The right Host cannot fix missing `Upgrade`, wrong HTTP/2 settings, timeouts, a backend not listening, wrong URI routing, or broken networking. Conversely, successful TLS does not prove the HTTP virtual host is right. Categorize failures by layer.

## 12. Practical Testing with curl, nginx, and Logs

### 12.1. Changing Host When Calling the Backend Directly

If the backend listens on `127.0.0.1:9000`, test:

~~~bash
curl -i -H 'Host: app.internal.test' \
  http://127.0.0.1:9000/health

curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:9000/health
~~~

When the two requests produce different statuses/bodies, the backend is likely selecting virtual hosts or applying logic based on Host. With the Section 5 lab, the first request returns `200`; the second returns `404`.

Test through the frontend:

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:8080/health
~~~

Use `curl -i` to inspect statuses and lab debug headers, then compare against direct requests.

### 12.2. Upstream HTTPS and SNI

When the backend has a certificate for `app.internal.test` and IP `10.0.0.11`:

~~~bash
curl -v --resolve app.internal.test:8443:10.0.0.11 \
  https://app.internal.test:8443/health
~~~

`--resolve` forces connection to the specified IP while preserving the URL hostname for SNI and certificate verification. The client must trust the issuing CA. **Do not use `-k` as proof that production certificates are valid.**

If the public frontend uses HTTPS while DNS does not yet point to the test host:

~~~bash
curl -v --resolve shop.example.test:443:203.0.113.10 \
  https://shop.example.test/health
~~~

`203.0.113.10` is a documentation IP only; replace with the real address. Testing both frontend and backend helps pinpoint which hop has the problem.

### 12.3. Logging Variables for Diagnostics

A log format for a test environment:

~~~nginx
http {
    log_format host_debug
        'server="$server_name" client_host="$host" '
        'raw_host="$http_host" proxy_host="$proxy_host" '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'status=$status location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/host-debug.log host_debug;

    # Server/upstream blocks placed or included here.
}
~~~

This snippet illustrates **placement** of `log_format` inside `http`; do not nest an extra `http` inside an existing `http` block. Frontend logs reflect Nginx-side variables; to prove definitively which Host reached the backend, inspect backend logs or an echo endpoint.

Add a request ID to correlate two-tier logs during diagnostics. Limit logging of queries, tokens, or sensitive data in debug logs on real systems.

### 12.4. Validating Configuration and Reload Status

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` checks syntax and certain file/init conditions. `nginx -T` prints contents read from `include` files, helping locate all `proxy_pass`, `proxy_set_header`, and related contexts. Do not share the full dump broadly as it may contain secrets.

Valid syntax does not prove the backend chooses the right virtual host. After editing configuration and reloading with your system's service tool, send test requests through the frontend and inspect responses, `access_log`, and `error_log`. `nginx -T` reads configuration on disk at check time; if reload has not succeeded, running workers may still be serving the previous configuration.

### 12.5. Common Failure Matrix

| Symptom | Possible Origin | How to Check |
|---|---|---|
| Frontend proxies to right IP yet returns 404 | Wrong Host, backend picks default vhost | Vary Host while curling backend directly |
| Changing `proxy_pass` from hostname to `upstream app_pool` breaks route | Default Host became `app_pool` | Set expected Host explicitly |
| Adding trace header causes backend to see different Host | Parent `proxy_set_header` not inherited | Inspect `nginx -T` at the exact location |
| Backend redirects to `app.internal.test` | App mistakes internal Host for public origin | Configure public URL or trusted forwarded headers |
| HTTPS redirect loop behind CDN | App sees wrong scheme due to edge TLS termination | Check topology and trusted `X-Forwarded-Proto` |
| Upstream TLS fails cert verification | Wrong SNI, certificate name, or CA | Check `proxy_ssl_name`, SNI, trusted CA |
| TLS succeeds yet HTTP returns another site | HTTP Host differs from backend vhost | Check `proxy_set_header Host` |
| Two public domains share cached output | Cache key fails to distinguish Host/tenant | Check `proxy_cache_key`, auth/cookies |
| WebSocket handshake returns 404 | Wrong Host or missing Upgrade settings | Test with WebSocket client and backend logs |
| gRPC fails | Authority/SNI/HTTP2 or wrong module | Test real RPC with `grpc_pass`/`grpc_set_header` |
| Unexpected Host handled by primary site | Missing proper default virtual host | Audit listeners and `default_server` |

## 13. Practice Exercises

### Exercise 1 — Default Host with an Upstream Group

~~~nginx
upstream payments_pool {
    server 10.0.0.21:8000;
    server 10.0.0.22:8000;
}

location /payments/ {
    proxy_pass http://payments_pool;
}
~~~

Client sends `Host: pay.example.test`. The backend only accepts `payments.internal.test`.

**Question:** What default Host does Nginx usually send? How do you fix it?

**Hint:** `payments_pool` from `$proxy_host`. To make the backend choose the right virtual host, set `proxy_set_header Host payments.internal.test;`. If the public host is needed to generate URLs, pass public origin info via application config or trusted headers.

### Exercise 2 — Two Applications Requiring Different Host Strategies

App A serves tenants based on public hostnames `a.example.test`, `b.example.test`. App B only recognizes virtual host `app.internal.test` yet must generate public links `shop.example.test`.

**Hint:** App A can consider `Host $host` after validating allowed hostnames; App B uses a fixed internal Host alongside a configured public URL or `X-Forwarded-Host` from a trusted proxy. Both need login, cookie, callback, and cache testing.

### Exercise 3 — Why Does Backend TLS Still Fail?

~~~nginx
proxy_pass https://secure_app_pool;
proxy_set_header Host app.internal.test;
proxy_ssl_verify on;
~~~

The backend certificate is issued solely for `app.internal.test`. Why can this still fail verification?

**Hint:** HTTP Host does not set SNI; check `proxy_ssl_server_name`, `proxy_ssl_name`, trusted CA, and certificate names. The TLS handshake happens before the backend receives HTTP Host.

### Exercise 4 — `proxy_set_header` Inheritance Trap

At `http` level:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Inside a location:

~~~nginx
proxy_pass http://app_pool;
proxy_set_header X-Request-ID $request_id;
~~~

**Question:** Are the parent-level headers still inherited automatically?

**Hint:** No, per group inheritance rules, because the location contains a `proxy_set_header`. Redeclare all required headers or organize with a suitable `include`.

### Exercise 5 — Cache Across Two Tenants

Two public domains share `app_pool`. The backend returns different catalogs per Host. Both enable proxy caching with the default key.

**Hint:** `$proxy_host` can be identical, causing key collisions. Evaluate putting the validated host/tenant in the key, alongside `Authorization`, cookies, and private-response policies.

### Exercise 6 — Ordered 502 Troubleshooting

Client calling `https://shop.example.test/health` receives 502; calling the backend directly over HTTP with `Host: app.internal.test` returns 200.

**Task:** propose an investigation sequence.

**Hint:** Check Nginx logs and whether proxying uses HTTP or HTTPS; test directly from the Nginx host to the backend; if HTTPS, inspect SNI/certificate; verify the Host actually received; check DNS/network/timeouts and reload status. **502 alone does not prove Host is wrong**, as many connection-level issues produce it.

## 14. Key Takeaways

- **Client-sent Host and upstream-received Host can differ.** By default, Nginx HTTP proxy uses `$proxy_host`, not automatically the public Host.
- **`proxy_set_header Host $host;`** fits when the backend serves the public hostname; **a fixed Host** fits when the backend uses an internal virtual host.
- **An upstream group name is not a backend virtual host name.** When switching `proxy_pass` to an upstream group, check the default Host.
- **For HTTPS backends, SNI and certificate verification are a separate layer from HTTP Host.** Configure `proxy_ssl_server_name`, `proxy_ssl_name`, and CA/verify per policy.
- **`proxy_set_header` is inherited as a whole group.** Adding one header in a location drops settings inherited from parent contexts.
- **Host impacts routing, absolute URLs, tenants, caching, and access control.** Establish clear trust boundaries for Host and forwarded headers.
- **Test with real requests across both hops.** Compare the same IP:port with multiple Hosts, inspect backend and frontend logs, check `nginx -T`, and re-verify after reload.

Official references for these directives: [HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html), [HTTP gRPC module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html), and [HTTP core variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables). Hostnames, IPs, and ports in this lesson are illustrative; replace them for real systems and verify compatibility with your deployed Nginx version.

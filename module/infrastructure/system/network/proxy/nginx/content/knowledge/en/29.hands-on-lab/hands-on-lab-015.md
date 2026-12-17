# Designing a Combined Configuration With Verification Report and Incident Runbook

## 1. Objectives and Scope

In the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy for multiple applications. A sound operational configuration must combine virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; while also governing caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

This lab requires learners to design a combined configuration, define deployment assumptions, verify configuration and request paths, record evidence in a verification report, and write an incident response runbook. The deliverables must be clear enough for another engineer to review, deploy within a change window, and recover if post-deployment checks fail.

Scope includes:

- One Nginx gateway serving multiple hostnames.
- HTTPS at the edge and separate TLS to the gRPC upstream.
- HTTP reverse proxying with multi-replica upstreams.
- WebSocket proxying.
- gRPC proxying over HTTP/2.
- Selective caching for public data.
- Access control via `allow`/`deny` and `auth_request`.
- Rate limiting and connection limiting.
- Access logs with request IDs and upstream timings.
- Config validation plus functional, security, performance, and resilience testing.
- Evidence report, go/no-go decision, and runbooks for common scenarios.

This lesson does not assume example IP addresses, hostnames, certificates, CIDRs, or performance thresholds can be used verbatim in production. Before applying, replace them with values verified by the system owner.

After this lesson, learners will be able to:

1. Translate service requirements into request flow diagrams and hostname/path/upstream mapping tables.
2. Write an integrated Nginx configuration and explain key directives.
3. Choose suitable load balancing, timeout, buffering, caching, and retry policies.
4. Establish trust boundaries for forwarded headers and real client IPs.
5. Verify TLS on both client-to-Nginx and Nginx-to-upstream legs.
6. Design positive, negative, load, and recovery tests with expected outcomes.
7. Collect request IDs, statuses, upstream addresses, and timings as behavioral evidence.
8. Write a verification report documenting evidence, deviations, and release decisions.
9. Execute runbooks for 4xx/5xx, TLS, DNS, backend, cache, and overload incidents.
10. Roll back cleanly and confirm service recovery.

## 2. Deployment Context and Assumptions

### 2.1. Sample System

Suppose the organization operates the following hostnames:

| Hostname | Function | Upstream Type | Primary Policies |
| --- | --- | --- | --- |
| www.example.test | Web frontend and static assets | HTTP application pool | HTTPS, static caching |
| api.example.test | REST API | Multiple HTTP replicas | Rate limit, request ID, selective public cache |
| admin.example.test | Administration interface | Admin application | Network allowlist and auth_request |
| ws.example.test | WebSocket endpoint | WebSocket service | Upgrade headers, long timeouts |
| grpc.example.test | gRPC API | gRPC service over TLS | HTTP/2, certificate verification |

Hostnames use the `.test` domain to avoid colliding with public domains. The `10.20.0.0/16` range is an example network for internal load balancers and management networks. All `10.20.x.x` upstream addresses in the configuration are placeholders.

### 2.2. Request Flow Diagram

```text
                       Client / API Consumer
                                |
                         HTTPS / HTTP/2
                                |
                                v
                    +-----------------------+
                    |       NGINX EDGE      |
                    |                       |
                    | TLS / SNI / vhosts    |
                    | locations / policies  |
                    | rate / access control |
                    | cache / access logs   |
                    +-----------+-----------+
                                |
           +--------------------+--------------------+
           |                    |                    |
           v                    v                    v
     www.example.test     api.example.test     admin.example.test
           |                    |                    |
           v                    v                    v
      app_backend          api_backend          auth_backend
      static files         API replicas         admin_backend

           +--------------------+--------------------+
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
            ws.example.test             grpc.example.test
                  |                           |
                  v                           v
             ws_backend                 grpcs://grpc_backend
                                              |
                                        Internal CA
```

Typical HTTP requests follow these steps:

1. Client resolves the hostname and connects to an Nginx listener.
2. TLS SNI helps Nginx pick the virtual host/certificate when using HTTPS.
3. Host and URI determine the server block and location.
4. Nginx applies access control, rate limits, cache policy, and request size limits.
5. If proxying is needed, Nginx selects a peer from the upstream group.
6. Nginx forwards Host, forwarded headers, and request ID to the backend.
7. Backend processes the request and returns a response.
8. Nginx writes status, upstream address, timing, and request ID to the access log.
9. Metrics/logs/traces are correlated to confirm the outcome.

gRPC uses HTTP/2 on the client side and the gRPC protocol toward upstreams. WebSocket begins with an HTTP handshake and upgrades the connection. Therefore, the same proxy directive set cannot be applied blindly across all traffic types.

### 2.3. Design Decisions Table

| Topic | Sample Decision | Rationale and Conditions |
| --- | --- | --- |
| TLS edge | TLS 1.2/1.3, certificate with SANs for served hostnames | Clients verify hostname and chain accurately |
| HTTP redirect | Valid hostnames on port 80 redirect to HTTPS | Never generate redirects from unvalidated Host headers |
| HTTP upstream | `least_conn` for APIs with varied request durations | Distributes by active connection count |
| Retry | Retry only connect/timeout errors and permitted statuses | Avoid unguarded retries on write operations |
| Request ID | Nginx generates `$request_id`, logs it, and sends upstream | Correlates requests across layers |
| Forwarded IP | Trust only verified load balancer CIDRs | Prevents client X-Forwarded-For spoofing |
| Cache | Public GET/HEAD endpoints only; bypass requests with Authorization/Cookie | Reduces risk of caching private data |
| Admin | Network allowlist paired with `auth_request` | Controls both network layer and identity |
| Rate limit | Keyed by verified client IP via trusted proxy chain | Dampens bursts and protects backends |
| WebSocket | Upgrade headers and dedicated timeouts | Supports long-lived connections |
| gRPC | HTTP/2 edge and TLS verification to backend | Protects metadata and payloads on internal leg |
| Logging | JSON access logs with status and upstream timings | Easy to search, aggregate, and alert on |

These decisions form a practical baseline. Production systems must choose according to traffic patterns, SLAs, threat models, and Nginx edition/version capabilities.

## 3. Preparation Before Writing Configuration

### 3.1. Mandatory Information to Gather

Do not write final configurations without confirming:

- Hostnames and DNS records for each virtual host.
- Listener IPs/ports and any load balancer sitting in front of Nginx.
- Exact CIDRs of trusted proxies/load balancers.
- Backend addresses, ports, protocols, and health endpoints.
- Certificate full chains, private keys, SANs, and expiration dates.
- CA bundle used to verify upstream TLS.
- Which API routes are cacheable and which data is personalized.
- Admin network allowlists and auth service contract.
- WebSocket paths, ping intervals, and expected idle durations.
- gRPC service names, methods, deadlines, and streaming behavior.
- Request body size, concurrency, and rate limits matching applications.
- Log destinations, retention, access controls, and masking policies.
- Metrics, alert thresholds, dashboards, and on-call owners.
- Config owner, approver, change window, and rollback revision.

### 3.2. Verify Binary and Modules

```bash
nginx -v
nginx -V 2>&1
```

Confirm the version, configure arguments, and compiled modules. The sample config below uses the `http2 on;` directive introduced in Nginx 1.25.1+. On older versions, adapt HTTP/2 syntax per that specific version's documentation and test on staging.

Confirm required modules:

- HTTP SSL module for HTTPS.
- HTTP proxy module for HTTP upstreams.
- HTTP real IP module if receiving traffic via a trusted load balancer.
- HTTP `auth_request` module for authorization subrequests.
- HTTP `limit_req` and `limit_conn` modules.
- HTTP cache support.
- HTTP/2 and gRPC modules.
- Stub status module if using the built-in status endpoint.

Never assume a module is present merely because a config contains its directives. Running `nginx -V` and `nginx -t` on the target binary confirms build capabilities and config loading.

### 3.3. Placeholder Replacement Conventions

Sample values:

| Placeholder | Example Value | Replace With |
| --- | --- | --- |
| `10.20.0.0/16` | Trusted load balancer/admin CIDR | Approved production CIDR |
| `10.20.1.11:8080` | API replica A | Actual backend IP/port |
| `10.20.1.12:8080` | API replica B | Actual backend IP/port |
| `10.20.2.11:8080` | Web application | Actual backend |
| `10.20.3.11:8080` | WebSocket service | Actual backend |
| `10.20.4.11:8080` | Auth service | Actual backend |
| `10.20.5.11:50051` | gRPC service | Actual backend |
| `10.20.6.11:8080` | Admin application | Actual backend |
| `/etc/nginx/tls/...` | Certificate/key | Actual secret mount path |
| `/etc/nginx/ca/internal-ca.pem` | Internal CA | Managed CA bundle |

Example ranges do not represent real networks. Never replace trusted CIDRs with `0.0.0.0/0`; doing so allows any client to spoof forwarded addresses.

## 4. Integrated Nginx Configuration

### 4.1. File Layout

The example uses one main configuration file so learners can trace the entire request path:

```text
/etc/nginx/
├── nginx.conf
├── tls/
│   ├── example.fullchain.pem
│   └── example.key
├── ca/
│   └── internal-ca.pem
├── logs/
└── cache/
    └── public/
```

In production, certificates/private keys/CAs should be mounted from a secret manager or platform secrets store. Private keys require read permissions restricted to the master process/appropriate user. Never commit private keys to source repositories.

The cache root directory must exist and be writable by Nginx's worker user before loading config. Provision directories according to OS ownership/security policies; never grant broad write access to all users.

### 4.2. Main, Events, and HTTP Sections

The following config is an integrated baseline. Substitute addresses, hostnames, certificates, and thresholds before deploying.

```nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 4096;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    server_tokens off;
    sendfile on;
    tcp_nopush on;
    keepalive_timeout 65s;

    client_header_timeout 15s;
    client_body_timeout 30s;
    send_timeout 30s;
    client_max_body_size 20m;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLS:20m;
    ssl_session_timeout 1d;

    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"server_name":"$server_name",'
          '"host":"$host",'
          '"remote_addr":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_length":$request_length,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/access.log access_json;

    # Trust only the actual load balancer/proxy CIDRs.
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    map $http_authorization $has_authorization {
        default 1;
        ''      0;
    }

    map $http_cookie $has_cookie {
        default 1;
        ''      0;
    }

    map "$has_authorization:$has_cookie" $skip_public_cache {
        default 1;
        "0:0"   0;
    }

    map $request_method $skip_cache_method {
        default 1;
        GET     0;
        HEAD    0;
    }

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=addr_conn:10m;

    limit_req_status 429;
    limit_conn_status 429;

    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:20m
        max_size=2g
        inactive=60m;

    upstream app_backend {
        least_conn;
        server 10.20.1.11:8080 max_fails=3 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=3 fail_timeout=10s;
        keepalive 32;
    }

    upstream web_backend {
        server 10.20.2.11:8080;
        keepalive 16;
    }

    upstream websocket_backend {
        server 10.20.3.11:8080;
    }

    upstream auth_backend {
        server 10.20.4.11:8080;
        keepalive 8;
    }

    upstream admin_backend {
        server 10.20.6.11:8080;
        keepalive 8;
    }

    upstream grpc_backend {
        server 10.20.5.11:50051;
    }

    # Unknown HTTP hostnames are not routed to an application.
    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    # Unknown HTTPS hostnames complete TLS with the default certificate,
    # then close without routing to an application.
    server {
        listen 443 ssl default_server;
        http2 on;
        server_name _;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        return 444;
    }

    # Only explicitly listed names receive the HTTPS redirect.
    server {
        listen 80;
        server_name
            www.example.test
            api.example.test
            admin.example.test
            ws.example.test
            grpc.example.test;

        return 308 https://$host$request_uri;
    }

    # Web frontend.
    server {
        listen 443 ssl;
        http2 on;
        server_name www.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;
        add_header X-Content-Type-Options nosniff always;

        location /assets/ {
            root /srv/www;
            expires 7d;
            add_header Cache-Control "public, max-age=604800" always;
            add_header X-Request-ID $request_id always;
            add_header X-Content-Type-Options nosniff always;
        }

        location / {
            proxy_pass http://web_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;
        }
    }

    # REST API. The public catalog path is the only cacheable route.
    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "api-edge-ok\n";
        }

        location /v1/public/catalog/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_conn addr_conn 20;

            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            proxy_cache public_cache;
            proxy_cache_methods GET HEAD;
            proxy_cache_key "$scheme$request_method$host$request_uri";
            proxy_cache_valid 200 5m;
            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_bypass $skip_public_cache $skip_cache_method;
            proxy_no_cache $skip_public_cache $skip_cache_method $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
            add_header X-Request-ID $request_id always;
        }

        location /v1/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_conn addr_conn 20;

            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;
        }

        location / {
            return 404;
        }
    }

    # Administrative application: network allowlist and identity check.
    server {
        listen 443 ssl;
        http2 on;
        server_name admin.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location = /_auth {
            internal;
            proxy_pass http://auth_backend/verify;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Real-IP $remote_addr;
        }

        location / {
            allow 10.20.0.0/16;
            deny all;

            auth_request /_auth;

            proxy_pass http://admin_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 60s;
        }
    }

    # WebSocket service.
    server {
        listen 443 ssl;
        http2 on;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_buffering off;
            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }

        location / {
            return 404;
        }
    }

    # gRPC service. Client-to-edge uses HTTP/2; edge-to-backend uses TLS.
    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location / {
            grpc_pass grpcs://grpc_backend;

            grpc_set_header Host grpc.internal;
            grpc_set_header X-Request-ID $request_id;
            grpc_set_header X-Forwarded-For $remote_addr;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.internal;
            grpc_ssl_verify on;
            grpc_ssl_verify_depth 3;
            grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        }
    }
}
```

### 4.3. General Configuration Explanation

**Processes and Connections**

- `worker_processes auto` selects worker count based on CPUs detected by Nginx.
- `worker_connections` limits connections per worker, not absolute concurrent requests. File descriptors, memory, upstream connections, and OS limits also cap capacity.
- `keepalive_timeout` controls how long idle client connections stay open.
- `client_header_timeout`, `client_body_timeout`, and `send_timeout` are per-I/O-interval timeouts, not total request deadlines.

**TLS**

- `ssl_protocols` restricts accepted protocols.
- `ssl_certificate` requires a chain matching the hostname.
- `ssl_certificate_key` must match the certificate and be protected.
- Certificate SANs must cover all served hostnames.
- The edge certificate and the CA used to verify the gRPC upstream serve two separate purposes.

**Real IP and Trust Boundaries**

`set_real_ip_from` declares only trusted proxy CIDRs. Nginx processes forwarded addresses only from peers inside these CIDRs. Replace the sample range with actual load balancer addresses. When clients connect directly, never trust all sources.

The sample config overwrites `X-Forwarded-For` with `$remote_addr` after real-IP processing. This passes one Nginx-verified client address to backends and strips client-supplied chains. If the system must retain a proxy chain, define trusted hops and chain-parsing rules at every layer; never forward an unverified chain and treat it as trusted data.

**Maps and Cache Bypass**

Maps flag requests carrying `Authorization` or `Cookie` to bypass caching. The method map admits only `GET`/`HEAD` into cache. This is a defense-in-depth layer; cached routes must still be designed strictly for public data containing no per-user or per-tenant content.

**Rate Limiting**

`limit_req_zone` creates a shared-memory zone keyed by verified client IP. `rate=10r/s` and `burst=20` are illustrative values; measure real traffic and evaluate NAT/shared IPs. `limit_conn` caps concurrent connections per key; do not apply it blindly to streaming or WebSocket endpoints.

**Access Log**

`escape=json` escapes values so logs can be ingested cleanly as JSON. `$uri` is chosen over `$request_uri` to avoid logging query strings that may contain tokens or sensitive data. Logs can still contain IP addresses and sensitive metadata; enforce retention, access control, and masking policies.

### 4.4. Upstreams and Load Balancing

In the sample config, `app_backend` has two peers and uses `least_conn`. Nginx Open Source defaults to round robin when no other algorithm is declared. Common choices:

| Algorithm | When Suitable | Considerations |
| --- | --- | --- |
| Round robin | Fairly uniform request durations and capacities | Simple, sequential distribution |
| least_conn | Varying request processing times | Distributes by active connection count |
| ip_hash | Simple client-IP affinity needed | NAT can concentrate many users onto one peer |
| hash | Consistent mapping by application key needed | Keys and membership changes affect distribution |

`max_fails` and `fail_timeout` support per-request passive failure handling. They do not replace active health checks. With Nginx Open Source, advanced active health checks may require external solutions; capabilities also depend on edition/version.

`keepalive 32` retains idle upstream connections in each worker's cache. Total idle connections across the whole instance can exceed this number with multiple workers.

### 4.5. Retries and Idempotency

`proxy_next_upstream` on the API allows trying another peer on certain errors. Never add `non_idempotent` arbitrarily. Retrying a write operation can duplicate side effects if the backend committed before the response was lost. For POST/PUT or payment/resource-creation calls, require idempotency keys and deduplication logic in the application.

### 4.6. Caching and Privacy

Caching is enabled solely on `/v1/public/catalog/`. Requests carrying `Authorization`, `Cookie`, or methods other than `GET`/`HEAD` bypass and never populate cache. Also verify:

- Responses contain no user-specific data.
- Cache keys include every variable affecting representation.
- `Vary` and response headers are designed properly by the application.
- Responses with `Set-Cookie` or no-cache policies are never cached.
- `proxy_ignore_headers` is never used to force caching against policy.
- Controlled purge/invalidation exists when data changes.

`X-Cache-Status` reveals MISS/HIT/BYPASS/EXPIRED/STALE. Never treat HIT as proof of correctness; verify payload contents and cross-user isolation.

### 4.7. Authentication and Allowlists

The admin location combines `allow`/`deny` with `auth_request`:

- CIDR allowlist restricts network sources.
- Auth subrequest queries the auth service before proxying to the admin backend.
- `internal` prevents clients from calling `/_auth` directly.
- Request bodies are not forwarded to the auth service.
- Original URI, method, request ID, and client IP are passed for authorization decisions.

The auth service needs an explicit contract: 2xx permits, 401/403 denies; connection errors or unexpected statuses must be monitored as dependency failures. Verify the `auth_request` module exists in the build.

### 4.8. WebSocket and gRPC

WebSocket requires `Upgrade` and `Connection` headers, HTTP/1.1 to the backend, and suitable timeouts. Applications should send ping/pong frames to detect dead sockets. `proxy_read_timeout 1h` is an example, not a mandate to keep every socket alive indefinitely.

This config uses RFC 6455 HTTP/1.1 WebSocket handshakes into Nginx. Test clients using HTTP/1.1 upgrade; do not assume enabling HTTP/2 on a virtual host automatically enables WebSocket extended CONNECT.

gRPC requires HTTP/2 on the client side and `grpc_pass` to the upstream. Here, `grpcs://` uses TLS to the backend; Nginx verifies the certificate against the internal CA and server name `grpc.internal`. gRPC timeouts are likewise I/O-gap limits and do not replace client RPC deadlines. Applications must set deadlines and handle cancellation cleanly.

## 5. Pre-Release Configuration Verification

### 5.1. Verify the Exact Binary and Config File

```bash
command -v nginx
nginx -v
nginx -V 2>&1
ps -eo pid,ppid,user,args | grep '[n]ginx'
systemctl cat nginx
```

Match the executable, `-c` flag, `-p` prefix, PID file, and service unit. If Nginx runs in a container, run checks inside the exact container/image serving traffic.

### 5.2. Syntax Check and Effective Config

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf > /secure/path/nginx-effective-config.txt
```

- `nginx -t` validates syntax and ability to open referenced files.
- `nginx -T` prints the main configuration along with all included files.
- `nginx -T` output may contain internal details/secrets; store it in a restricted location and redact before sharing.
- Passing syntax checks does not prove DNS, certificates, routes, backends, or runtime policies work.

### 5.3. Configuration Review Checklist

- [ ] Every hostname sits in the right `server_name`.
- [ ] Default server never routes accidentally to an application.
- [ ] Every location uses the right `proxy_pass`/`grpc_pass`/`root`/`return`.
- [ ] No regex location accidentally hijacks routes.
- [ ] URI after `proxy_pass` aligns with the API contract.
- [ ] Upstream peers/ports are reachable from Nginx.
- [ ] Keepalive and proxy HTTP versions are compatible.
- [ ] Forwarded headers never trust arbitrary client inputs.
- [ ] Trusted proxy CIDRs are accurate.
- [ ] Certificates have matching SANs, chains, and private keys.
- [ ] gRPC upstream CA/SNI/hostname verification is accurate.
- [ ] Caching applies only to approved public routes.
- [ ] Auth/rate limit/allowlists sit on the right locations.
- [ ] Timeouts, body sizes, and buffers fit the workload.
- [ ] Access/error logs capture diagnostic fields without logging secrets.
- [ ] No `10.20.x.x` placeholders, `.test` domains, or sample cert paths remain in production config.

### 5.4. Check DNS and Upstream Sockets

```bash
getent hosts app-backend.internal
nc -vz 10.20.1.11 8080
nc -vz 10.20.1.12 8080
nc -vz 10.20.5.11 50051
```

Run from Nginx's host/container/network namespace. DNS resolution on an operator's laptop does not prove Nginx resolves the same result. Successful TCP connect also does not prove the HTTP/gRPC application is healthy; call the actual protocol endpoint.

### 5.5. Check Certificates and TLS

```bash
openssl x509 -in /etc/nginx/tls/example.fullchain.pem -noout -subject -issuer -dates -ext subjectAltName
openssl pkey -in /etc/nginx/tls/example.key -check -noout
openssl s_client -connect 203.0.113.10:443 -servername api.example.test -alpn h2
```

Verify hostname, validity window, issuer, SANs, chain, and ALPN. `203.0.113.10` is a documentation IP only; replace with a confirmed staging/production IP. Never print private keys into terminal logs or tickets.

### 5.6. Before-and-After Configuration Snapshot

Archive:

- Config revision/hash.
- `nginx -V` output.
- Redacted effective config.
- Certificate serial/expiry (never include private keys in reports).
- Upstream inventory.
- DNS answers.
- Test results.
- Diff against the currently running revision.

Every change should identify an owner, reviewer, timestamp, rollout scope, and rollback revision.

## 6. Acceptance Test Suite

### 6.1. Testing Conventions

Each test case needs:

- Test ID.
- Environment and build/config revision.
- Preconditions.
- Executed request/command.
- Expected result.
- Actual result.
- Request ID or evidence link.
- PASS/FAIL/BLOCKED.
- Executor and timestamp.

Never mark PASS merely because a command exited 0. Verify status, headers, body, upstream, and logs against the expected result.

### 6.2. Testing Virtual Hosts and HTTPS

```bash
curl --resolve www.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://www.example.test/

curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/healthz

curl --resolve api.example.test:80:203.0.113.10 \
  -sS -D - http://api.example.test/v1/status
```

Verify:

- HTTPS to valid hostnames presents a valid certificate.
- `X-Request-ID` is present.
- API health route returns expected status/body.
- Declared HTTP hostnames redirect 308 to HTTPS.
- Undeclared hostnames never route to applications.
- Client TLS negotiates policy-permitted protocols.

### 6.3. Testing Upstreams and Load Balancing

Send enough requests to observe multiple peers:

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl --resolve api.example.test:443:203.0.113.10 \
    --cacert /etc/nginx/ca/public-root.pem \
    -sS -o /dev/null \
    -w '%{http_code} %{time_total}\n' \
    https://api.example.test/v1/items
done
```

Cross-check `upstream_addr` and `upstream_response_time` in the access log. With `least_conn`, do not expect rigid alternating peer order. Confirm all expected peers receive traffic under proper test conditions.

### 6.4. Testing Caching

Call the same public endpoint multiple times:

```bash
curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/v1/public/catalog/items

curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/v1/public/catalog/items
```

Expect the first call to MISS and subsequent calls to HIT if backend headers allow caching. Also verify:

- With `Authorization`: BYPASS.
- With `Cookie`: BYPASS.
- `POST` method: BYPASS.
- Responses with user-specific data: not cached.
- Expired cache: EXPIRED/MISS per policy.
- Cache backend error: stale behavior occurs only if explicitly configured and approved.

Never use sensitive production data to test cache isolation.

### 6.5. Testing Rate Limits and Connection Limits

Create a controlled burst on staging:

```bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25; do
  curl --resolve api.example.test:443:203.0.113.10 \
    --cacert /etc/nginx/ca/public-root.pem \
    -sS -o /dev/null -w '%{http_code}\n' \
    https://api.example.test/v1/items
done
```

Confirm 429 responses appear per rate/burst policy and access logs record throttled requests. Evaluate NAT/shared IPs before enforcing thresholds in production. Never run heavy load tests against production without prior approval and traffic caps.

### 6.6. Testing Admin Access

Test from an allowlisted network and a non-allowlisted network:

- Permitted network without auth: auth service must return 401/403 per contract.
- Permitted network with valid auth: request forwards to admin backend.
- Disallowed network: Nginx returns 403 before forwarding to admin backend.
- Auth service unavailable: verify error handling, alerts, and fail-closed behavior.

Never spoof client IPs with self-sent headers. Test from real network paths or trusted staging proxies.

### 6.7. Testing WebSockets

Use a WebSocket client installed in staging:

```bash
websocat --ping-interval 20 wss://ws.example.test/ws/
```

Verify the 101 handshake, bidirectional messages, ping/pong, idle connection stability, and behavior during backend drain/restart. If the client lacks `websocat`, use an equivalent WebSocket tool. Inspect access/error logs and active connections during testing.

### 6.8. Testing gRPC

If the service enables server reflection:

```bash
grpcurl -cacert /etc/nginx/ca/public-root.pem \
  -authority grpc.example.test \
  grpc.example.test:443 list
```

If reflection is disabled, call a known method using the matching proto descriptor instead of enabling reflection solely for testing. Verify unary and streaming RPCs, deadlines, cancellations, status codes, edge TLS, and Nginx certificate verification to the gRPC backend.

### 6.9. Testing Access/Error Logs and Request Correlation

Send an identifiable request, capture the `X-Request-ID` response header, then look up that ID in:

- Nginx access log.
- Nginx error log if the request errored.
- Backend application log.
- Auth service log if an auth subrequest ran.
- Distributed traces if applications are instrumented.

Confirm logs record the right virtual host, URI, status, upstream address, and timings. Do not expect every request to appear in every backend: cache HITs or local returns may never call upstreams.

### 6.10. Testing Performance and Capacity

Measure baseline before and after changes:

- Requests/s and concurrency.
- p50/p95/p99 latency.
- 4xx/5xx/429/499 counts.
- Upstream connect/header/response times.
- Active connections and worker CPU.
- Memory, file descriptors, disk, and inodes.
- Cache hit ratio.
- Backend queues and connection pools.

Set thresholds from real SLOs. Never pick arbitrary CPU or latency limits just to manufacture a fake PASS.

### 6.11. Integrated Acceptance Matrix

| ID | Category | PASS Criterion |
| --- | --- | --- |
| T01 | Syntax | `nginx -t` succeeds on exact binary/config |
| T02 | Effective config | `nginx -T` matches reviewed revision |
| T03 | Virtual hosts | Each hostname enters its intended server block |
| T04 | HTTP redirect | Valid hosts redirect 308 to HTTPS |
| T05 | TLS | SAN, chain, expiry, and protocols are valid |
| T06 | API upstream | Requests hit right peer, responses match contract |
| T07 | Load balancing | Multiple peers receive traffic per selected algorithm |
| T08 | Request ID | ID correlates edge and application logs |
| T09 | Cache | HIT/MISS/BYPASS accurate with zero data leakage |
| T10 | Rate limit | Bursts controlled per policy |
| T11 | Admin | Allowlist and `auth_request` work together |
| T12 | WebSocket | 101 handshake and bidirectional connection stable |
| T13 | gRPC | Unary/streaming, deadlines, and TLS succeed |
| T14 | Error handling | 502/503/504 logged and alerted properly |
| T15 | Rollback | Reverted to prior revision and smoke tests PASS |
| T16 | Observability | Dashboards/alerts contain data needed for on-call triage |

## 7. Verification Report and Release Decision

### 7.1. Purpose of the Report

The verification report is an auditable record proving a specific configuration revision was tested. It helps reviewers answer:

- Which configuration was tested?
- In which environment was it tested?
- Which hostnames/routes were verified?
- Do TLS, upstreams, auth, caching, and rate limiting behave as designed?
- Which tests failed or could not be executed?
- What risks are accepted?
- Who makes the go/no-go decision?
- Which revision do we roll back to if deployment fails?

Never mark PASS by reading config files without executing runtime tests. Clearly distinguish PASS, FAIL, BLOCKED, and NOT RUN.

### 7.2. Report Template

Copy this template into your project's change record or operations documentation:

```markdown
# Nginx Configuration Verification Report

## 1. Change identity

- Change ID:
- Service:
- Environment:
- Nginx version/build:
- Config revision/hash:
- Test window:
- Operator:
- Reviewer:
- Approver:

## 2. Scope

- Virtual hosts:
- HTTP routes:
- Upstream groups:
- TLS edge certificate:
- TLS upstream dependencies:
- Cacheable routes:
- Protected/admin routes:
- WebSocket routes:
- gRPC services:

## 3. Preconditions

- DNS verified:
- Trusted proxy CIDRs verified:
- Backend inventory verified:
- Certificate and CA verified:
- Disk/cache capacity verified:
- Rollback revision available:
- Monitoring and on-call ready:

## 4. Configuration checks

| Check | Result | Evidence |
| --- | --- | --- |
| nginx -t | PASS/FAIL | |
| nginx -T review | PASS/FAIL | |
| Binary/version/modules | PASS/FAIL | |
| Certificate/SAN/expiry | PASS/FAIL | |
| Upstream reachability | PASS/FAIL | |
| Trusted proxy policy | PASS/FAIL | |
| Cache and auth policy | PASS/FAIL | |

## 5. Runtime test results

| Test ID | Expected | Actual | Result | Evidence/request ID |
| --- | --- | --- | --- | --- |
| T01 | | | | |
| T02 | | | | |
| T03 | | | | |
| T04 | | | | |
| T05 | | | | |
| T06 | | | | |
| T07 | | | | |
| T08 | | | | |
| T09 | | | | |
| T10 | | | | |

## 6. Performance observations

- Request rate:
- Concurrency:
- p50 latency:
- p95 latency:
- p99 latency:
- 4xx/5xx/429/499:
- Upstream connect/header/response time:
- CPU/memory/file descriptors:
- Cache hit ratio:
- Backend queue/connection pool:

## 7. Deviations and risks

| Deviation | Impact | Mitigation | Owner | Due date |
| --- | --- | --- | --- | --- |
| | | | | |

## 8. Rollback readiness

- Previous config revision:
- Rollback command/procedure:
- Rollback test result:
- Data/cache considerations:
- Decision owner:

## 9. Release decision

- Decision: GO / NO-GO
- Accepted risks:
- Blocking failures:
- Approver:
- Decision timestamp:
- Post-release monitoring window:
```

### 7.3. Result Scoring Rules

- **PASS:** test executed, actual result matches expected result with evidence.
- **FAIL:** test executed, actual result missed criteria.
- **BLOCKED:** unable to test due to missing dependency, permissions, environment, or data.
- **NOT RUN:** not executed; never count as PASS.

A critical test marked FAIL or BLOCKED can force a NO-GO decision. Accepting any risk requires an owner, rationale, due date, and approver.

### 7.4. GO Conditions

Recommend GO when:

- Syntax and effective config match the reviewed revision.
- DNS, listeners, and upstream connectivity pass.
- TLS certificates and upstream verification pass.
- Virtual host and location routing are accurate.
- Access control and cache isolation pass.
- Rate limits do not drop legitimate traffic erroneously.
- WebSocket/gRPC meet contracts if in release scope.
- Metrics/logging and alerts are observable.
- Rollback revision is ready and the procedure verified.
- No unresolved blocking failures remain.

### 7.5. NO-GO Conditions

Halt release if any of the following occur:

- `nginx -t` fails.
- A hostname routes to the wrong app or presents an invalid certificate.
- Upstream TLS verification fails.
- Admin endpoints are reachable outside policy.
- Cache can serve private data across users/tenants.
- Upstreams lack capacity or 5xx exceeds thresholds.
- Rate limits block valid traffic due to NAT/key issues.
- WebSocket/gRPC breaks committed contracts.
- Logs/metrics are insufficient to detect and triage incidents.
- No rollback revision exists or decision ownership is unclear.

## 8. Incident Response Runbook

### 8.1. General Rules When Receiving an Alert

1. Confirm the alert, service, environment, and start time.
2. Determine scope: a single hostname, route, Nginx node, upstream, or entire system.
3. Capture sample request IDs, timestamps, and status codes.
4. Read access and error logs on the exact affected instance.
5. Check upstream addresses/statuses/timings.
6. Correlate backend logs, health, and dependencies.
7. Form an evidence-backed hypothesis.
8. Change only one small config group at a time.
9. Run syntax checks before reloading.
10. Smoke test and monitor metrics after acting.
11. Roll back if errors rise or tests fail.
12. Record the timeline, decisions, and outcomes.

Never start with mass restarts or blindly bumping timeouts. Such actions can destroy evidence and increase load on backends.

### 8.2. Runbook: HTTP 502 Bad Gateway

**Symptom:** clients receive 502 or access logs show status 502.

**Evidence to collect:**

- `request_id`
- `upstream_addr`
- `upstream_status`
- `upstream_connect_time`
- Error log at the matching timestamp
- Backend health/process state

**Steps:**

1. Identify the Nginx node and attempted upstream peers.
2. Search error logs for `connect() failed`, `upstream prematurely closed connection`, or `SSL_do_handshake() failed`.
3. Test DNS from the exact Nginx host/container.
4. Test listener/port and TCP connect.
5. Call the health endpoint directly from Nginx's network namespace.
6. Check backend logs to see whether requests reached the app.
7. If only one peer fails, inspect health and consider removing the peer via upstream management procedures.
8. If all peers fail, check deployments, network policies, firewalls, and shared dependencies.

**Recovery actions:**

- Restore the identified backend process/listener or network path.
- Update upstream membership only with proof the peer is no longer serving.
- Run `nginx -t` and reload if configuration changed.
- Send smoke requests and confirm 2xx along with healthy upstream peers.

Never increase retries while all backends are failing. Retries can overload any remaining healthy backends further.

### 8.3. Runbook: HTTP 503 Service Unavailable

**Symptom:** upstream or application returns 503; may accompany `no live upstreams`.

**Steps:**

1. Check `upstream_status` to tell whether 503 came from a backend or Nginx/policy.
2. Check backend maintenance flags, readiness, and health.
3. Check upstream peer states and service discovery.
4. Check traffic spikes, queues, worker pools, and database pools.
5. Check whether rate limits, WAF, or maintenance rules return 503.
6. Correlate with recent deployments.

**Recovery:**

- Restore failing dependencies or backend capacity.
- Lift maintenance mode only after backends are ready.
- Shed or rate-limit traffic per incident policy to protect backends.
- Monitor 5xx, queues, and latency after recovery.

### 8.4. Runbook: HTTP 504 Gateway Timeout

**Symptom:** Nginx receives no upstream data within the timeout window.

**Distinguish directives:**

- `proxy_connect_timeout`: time to establish a connection.
- `proxy_send_timeout`: interval between successive writes of the request to upstream.
- `proxy_read_timeout`: interval between successive reads of the response from upstream.

These timeouts are not total request deadlines. For gRPC, `grpc_connect_timeout`, `grpc_send_timeout`, and `grpc_read_timeout` must also be evaluated alongside client/application deadlines.

**Steps:**

1. Read the error log to see whether timeout hit during connecting, sending, or reading.
2. Inspect upstream connect/header/response timings.
3. Check backend queues, worker utilization, and dependencies.
4. Check network retransmissions/latency if connect or response times look abnormal.
5. Compare the slow route with healthy routes and other backend peers.
6. Determine whether the timeout is lower than the SLO/application deadline.

**Recovery:**

- Fix backend/dependency bottlenecks if present.
- Raise timeouts only when long processing is intentional, capacity supports it, and deadlines align.
- Never raise timeouts globally; doing so ties up connections and resources longer.
- Re-test under matching workload and monitor p95/p99.

### 8.5. Runbook: TLS Handshake or Certificate Failure

**Symptom:** clients report cert/handshake errors, Nginx logs TLS alerts, or gRPC upstreams fail handshakes.

**Steps:**

1. Determine whether the failure is client-to-Nginx or Nginx-to-upstream.
2. Check hostname/SNI and SANs.
3. Check certificate expiration, issuer, chain, and system clock.
4. Verify the private key matches the certificate without printing the key to logs.
5. For upstream TLS, inspect `proxy_ssl_*` or `grpc_ssl_*` policies.
6. Check the CA bundle and verified server name.
7. Run `openssl s_client` from the exact network path to inspect the handshake.

**Recovery:**

- Provision/deploy the right certificate and chain via secrets management.
- Verify key permissions.
- Run `nginx -t`, reload, and verify hostnames.
- Never disable certificate verification as a default workaround.

### 8.6. Runbook: DNS or Upstream Address Changes

**Symptom:** `host not found`, connecting to stale IPs, or a single Nginx node failing to resolve backends.

**Steps:**

1. Resolve the hostname from Nginx's host/container/network namespace.
2. Check DNS resolvers, TTLs, and A/AAAA records.
3. Check service discovery and backend IPs post-deployment.
4. Compare DNS answers across Nginx nodes.
5. Verify static upstream resolution versus runtime resolver behavior in your Nginx version.

**Recovery:**

- Fix broken DNS records/service discovery.
- If static configs hold stale IPs, update via standard process, `nginx -t`, and reload.
- If using dynamic DNS, confirm `resolver` directives and version-specific semantics.
- Do not reload an entire cluster just because one node has a local DNS issue.

### 8.7. Runbook: 401/403 on Admin

**Symptom:** valid admin users get 401/403 or unauthorized users gain access.

**Steps:**

1. Identify whether the status came from Nginx access module, `auth_request`, or the admin application.
2. Check source address after real-IP processing.
3. Verify trusted proxy CIDRs and forwarded chains.
4. Check auth service decisions by request ID.
5. Check token expiration, identity mapping, and clocks.
6. Inspect `allow`/`deny` ordering and location matching.
7. Confirm requests are not slipping through another virtual host/location.

**Recovery:**

- Fix verified trusted CIDRs or identity mappings.
- Modify allowlists only via approved change requests.
- Maintain fail-closed behavior if the auth service is down per security policy.
- Test both permitted and disallowed networks after fixing.

Never log tokens or open admin to the entire Internet as a quick fix.

### 8.8. Runbook: Unexpected Spike in 429

**Symptom:** clients receive 429 from rate limiting or quota policies.

**Steps:**

1. Confirm whether 429 came from `limit_req`, `limit_conn`, an API gateway, or the application.
2. Check the key and real client IP.
3. Check NAT/shared IPs, bursts, and rates.
4. Compare legitimate traffic, bots, and traffic spikes.
5. Check `$limit_req_status` if configured in log format and supported by your version.
6. Determine whether the zone is per-instance local or a cluster-wide quota.

**Recovery:**

- Tune key/rate/burst after measuring traffic.
- If many valid users share NAT, consider identity-based keys at the API gateway/app instead of IP alone.
- Never remove limits globally without assessing backend capacity.
- Monitor 429, 5xx, and latency after adjusting.

### 8.9. Runbook: Cache Serving Stale Data or Wrong User's Data

**Symptom:** responses mismatch backend data, users see another user's data, or application logs miss requests.

**Steps:**

1. Check `X-Cache-Status` and cache key policy.
2. Confirm whether the route is truly public/cacheable.
3. Check `Authorization`, `Cookie`, `Vary`, and response headers.
4. Check that the cache key includes hostname/path/query and all representation dimensions.
5. Inspect `proxy_cache_bypass`/`proxy_no_cache`.
6. Compare response bodies against the backend from a test environment.
7. Check invalidation/expiration timestamps.

**Recovery:**

- Immediately bypass caching on suspected routes if data leakage is possible.
- Fix cache keys/policies and test isolation.
- Purge only via approved procedures; full-cache purges can trigger backend surges.
- Document data scope and impacted users for incident owner assessment.

### 8.10. Runbook: WebSocket Disconnections

**Symptom:** handshake is not 101, idle connections drop, or streams cut off after a fixed interval.

**Steps:**

1. Inspect client handshake and response status.
2. Check `Upgrade`/`Connection` headers.
3. Check upstream address and backend logs.
4. Check `proxy_read_timeout`/`proxy_send_timeout`.
5. Check ping/pong and idle policies on upstream load balancers.
6. Check backend drain/restarts and client reconnect behavior.

**Recovery:**

- Fix headers/timeouts to match protocol needs.
- Ensure applications send appropriate heartbeats.
- Drain backends gracefully per plan and test reconnects.
- Do not raise Nginx timeouts if intermediate network/load balancers enforce lower idle timeouts.

### 8.11. Runbook: gRPC Errors or Stream Timeouts

**Symptom:** gRPC status `UNAVAILABLE`/`DEADLINE_EXCEEDED`, upstream TLS failures, or dropped streams.

**Steps:**

1. Confirm the client uses HTTP/2 and the right hostname/SNI.
2. Check `grpc_pass` and upstream protocol.
3. Check upstream CA, SNI, and certificate verification.
4. Correlate gRPC status, client deadlines, and Nginx error logs.
5. Check backend queues, stream durations, and network idle timeouts.
6. Test unary and streaming RPCs separately.

**Recovery:**

- Restore CA/certificates or backend availability.
- Adjust timeouts only to match RPC deadlines and service contracts.
- Preserve cancellation/deadline propagation so backends do not perform wasted work.
- Monitor status codes and stream terminations after changes.

## 9. Release and Rollback Procedure

### 9.1. Before the Change Window

- Lock config revision and reviewer sign-off.
- Verify DNS, upstream inventory, and certificates.
- Run the full test suite on staging.
- Archive the verification report.
- Confirm backups/prior revision.
- Confirm access, on-call personnel, and alerts.
- Announce the change window per internal process.

### 9.2. Canary Rollout

If the architecture has multiple Nginx nodes:

1. Select one canary node.
2. Put the node under controlled traffic.
3. Deploy the reviewed config.
4. Run `nginx -t`.
5. Reload Nginx.
6. Smoke test virtual hosts and routes.
7. Monitor error rates, latency, upstream health, and TLS.
8. Expand to subsequent nodes only after the canary passes.

If there is only a single node, use an appropriate maintenance/drain window with an explicit rollback plan.

### 9.3. Safe Reload

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
sudo systemctl status nginx
```

Ensure commands run against the service's exact binary/config path. Reload tells the master process to read the new config and start new workers; old workers finish in-flight requests. Monitor error logs and run smoke tests after reload.

### 9.4. Rollback Triggers

Roll back if:

- Nginx fails to reload or the service becomes unhealthy.
- TLS handshakes/certificates fail for valid hostnames.
- Routes go to wrong upstreams.
- 5xx exceeds agreed thresholds.
- p95/p99 latency breaches SLOs.
- Admin access control or cache isolation fails.
- WebSocket/gRPC streams fail at a significant rate.
- Logs/metrics become insufficient for incident visibility.

### 9.5. Rollback Steps

1. Halt rollout on any remaining nodes.
2. Restore the previous config revision from a verified source.
3. Run `nginx -t` with the exact binary/config path.
4. Reload, or use restart/binary-upgrade procedures depending on change type.
5. Run smoke tests for every critical hostname and route.
6. Verify TLS, upstream health, and access/error logs.
7. Monitor metrics until they return to baseline.
8. Record revision, timestamp, operator, and rollback cause.

Never run `nginx -s stop` or arbitrarily kill workers during rollback. Never delete logs or cache evidence until the incident owner confirms preservation.

## 10. Operational Dashboards and Alerting

### 10.1. Metrics to Track

| Category | Metric/Log Field | Purpose |
| --- | --- | --- |
| Traffic | Requests/s, active connections | Detect spikes and concurrency |
| HTTP | 4xx, 5xx, 429, 499 by host/route | Distinguish client/policy/backend issues |
| Latency | p50/p95/p99 request time | Detect user-experience degradation |
| Upstream | connect/header/response times | Pinpoint slow hops |
| Load balancing | Request count per peer, peer failures | Spot imbalanced load or down backends |
| TLS | Handshake failures, certificate expiry | Prevent certificate outages |
| Cache | HIT/MISS/BYPASS/STALE ratios | Evaluate efficiency and policy |
| Rate limit | Rejected/delayed requests | Detect abuse or misconfigured thresholds |
| Resources | CPU, memory, FDs, disk, inodes | Catch resource exhaustion |
| Backend | Queues, worker pools, DB pools | Locate bottlenecked dependencies |
| Protocol | Active/closed WebSockets, gRPC status/deadlines | Monitor long streams and RPCs |

### 10.2. Alerts Must Be Actionable

A useful alert should include:

- Service/environment name.
- Affected hostname/route.
- Timestamp and severity.
- Dashboard link.
- Query/log field to look up requests.
- Matching runbook link.
- Owner/on-call rotation.

Example alerts:

- API 5xx ratio stays elevated over a defined window.
- p99 upstream response time breaches SLO.
- Days remaining before certificate expiry fall below policy.
- Zero healthy upstream peers remain.
- Cache/temp disk or inode free space drops below threshold.
- Sudden 429 spike or skew per client key.
- Elevated gRPC `DEADLINE_EXCEEDED` rate.
- Abnormal spike in WebSocket disconnects.

Never reuse generic thresholds across all systems. Base them on each service's baseline, SLOs, and error budget.

## 11. Incident Drill Practice

### Scenario A — An API Peer Fails

**Setup:** staging with two API replicas.

**Execution:**

1. Record baseline request rate, statuses, and upstream addresses.
2. Stop one peer in staging.
3. Send GET requests with request IDs.
4. Read access/error logs and upstream attempts.
5. Verify the remaining peer receives traffic.
6. Restore the peer and confirm health.

**Expected result:** failure is detected; traffic shifts per designed behavior; no infinite retries; after recovery, the peer rejoins the pool per configured mechanics.

### Scenario B — Auth Service Unavailable

**Execution:**

1. Run a valid admin request while the auth service is healthy.
2. Temporarily stop the auth service in staging.
3. Call the admin endpoint again.
4. Record status, error log, and auth backend evidence.
5. Confirm admin does not allow unauthorized access.
6. Restore the auth service and retest.

**Expected result:** the system behaves per the chosen fail-closed policy and triggers dependency-failure alerts.

### Scenario C — Cache Bypass and Data Isolation

**Execution:**

1. Call the public endpoint twice and observe MISS/HIT.
2. Call with an `Authorization` header.
3. Call with a `Cookie`.
4. Call a personalized endpoint.
5. Compare bodies, cache statuses, and backend logs.

**Expected result:** only public GET/HEAD requests are cached per policy; requests carrying credentials or personal data bypass and are never written to public cache.

### Scenario D — Certificate Near Expiration

**Execution:**

1. Use a staging certificate with short validity.
2. Observe certificate expiry metrics/alerts.
3. Update the certificate from a test source.
4. Run syntax check and reload.
5. Inspect SAN/chain with `openssl s_client`.
6. Send an HTTPS smoke request.

**Expected result:** alerts appear ahead of expiry; rotating the certificate keeps hostnames/chains intact and requests keep succeeding.

### Scenario E — Slow gRPC Backend

**Execution:**

1. Call a unary RPC with a reasonable deadline.
2. Call a streaming RPC for an allowed duration.
3. Simulate a slow backend in staging.
4. Inspect gRPC status, Nginx error log, and upstream timing.
5. Verify cancellation and deadline propagation.

**Expected result:** clients receive appropriate statuses, connections are not held indefinitely, and the runbook pinpoints the slow leg.

## 12. Common Design Mistakes

| Design Mistake | Consequence | Prevention |
| --- | --- | --- |
| Trusting `X-Forwarded-For` from all sources | IP spoofing, bypassed ACLs/rate limits | Trust only verified proxy CIDRs |
| HTTPS redirects built from arbitrary hostnames | Can create open redirects or unintended routing | Redirect only declared hostnames |
| Caching APIs with `Authorization`/`Cookie` | Cross-user data leaks | Bypass/no-cache and test isolation |
| Retrying every method/status | Duplicate side effects and extra load | Restrict retries; use idempotency keys |
| Raising timeouts without measurements | Holds connections/resources too long | Base on deadlines, latency, and capacity |
| Using allowlists instead of authentication | Compromised hosts on allowed networks gain access | Combine network ACLs with identity |
| Short HTTP timeouts on WebSockets | Idle connections drop prematurely | Align heartbeats and timeouts |
| gRPC missing HTTP/2 or TLS verification | RPCs fail or upstreams stay unauthenticated | Test protocol, SNI, CA, and deadlines |
| Not logging upstream timings | Hard to isolate which hop is slow | Log connect/header/response times |
| Unconditionally logging full request URI | Risks logging query secrets | Prefer normalized URI, masking, and retention |
| Treating passing `nginx -t` as sufficient | Runtime DNS/backend/TLS can still fail | Run smoke tests and capture runtime evidence |
| Reloading without verifying config path | Loads wrong file or binary | Cross-check service command and `nginx -T` |
| Treating `max_fails` as an active health check | Misunderstands backend state | Distinguish passive failures from active health checks |
| No rollback revision | Slow recovery from bad releases | Retain prior revisions and rehearse rollbacks |
| Unowned alerts | Alerts lead to no action | Attach runbooks, teams, and escalation |

## 13. Final Exercises and Acceptance Criteria

### Exercise 1 — Complete the Inventory

Create a table of hostname, listener, location, upstream, protocol, auth policy, cache policy, and owner for every service. Highlight which fields are still placeholders.

### Exercise 2 — Configuration Review

Review the integrated config and find at least five risks or assumptions that must be confirmed. For each item, list the evidence needed before release.

### Exercise 3 — TLS Testing

Prove certificates have proper SANs, complete chains, valid TLS protocols, and the gRPC upstream is verified against the internal CA.

### Exercise 4 — Cache Isolation Testing

Create two distinct identities; verify public endpoints cache properly and private endpoints never cross-leak. Save request IDs, cache statuses, and response evidence.

### Exercise 5 — Load Balancing and Retry Testing

Stop one API peer in staging. Measure attempts, statuses, and latency. Evaluate whether retries fit the HTTP methods and idempotency guarantees.

### Exercise 6 — Access Control Testing

Test admin from both permitted and disallowed networks; test auth success, auth denial, and auth dependency outage. Prove no bypass exists via alternate hostnames/locations.

### Exercise 7 — WebSocket and gRPC Testing

Record handshakes, stream durations, gRPC statuses, deadlines, and error evidence. Compare behavior when backends restart or slow down.

### Exercise 8 — Write a Verification Report

Complete the report template with revision, version, test IDs, actual results, evidence, deviations, risk owners, and GO/NO-GO decision.

### Exercise 9 — Write an Alert Runbook

Pick 502, 504, TLS expiry, or 429. Write symptoms, data to collect, verification commands, recovery decisions, rollback triggers, and incident closure criteria.

### Exercise 10 — Rehearse a Rollback

On staging, introduce a controlled config change, run syntax checks, reload, detect failing tests, and roll back. Record recovery time and post-rollback smoke tests.

### Acceptance Criteria

- Request flow diagram and inventory match the configuration.
- Nginx configuration tested against the exact binary/version.
- Virtual host, location, upstream, and URI routing are accurate.
- Edge TLS and upstream TLS verified separately.
- Cache leaks zero data and applies only to approved routes.
- Admin access control enforces both network ACLs and authentication.
- Rate limiting has verified keys/trust boundaries and measured thresholds.
- WebSocket/gRPC meet protocol contracts within deployment scope.
- Access logs record request IDs, upstream statuses/addresses, and timings.
- Test suite captures expected/actual/evidence and clear statuses.
- Verification report states deviations, risk owners, and release decision.
- Runbook covers investigation, recovery, verification, and rollback steps.
- Rollback was rehearsed in an appropriate environment.

## 14. Official References

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): configuration structure, servers, and locations.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): worker processes, connections, and error logs.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `server_name`, `location`, `root`, timeouts, and request handling.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, forwarded headers, buffering, retries, and upstream timings.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): load balancing, peer failures, and keepalive.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listeners, certificates, protocols, and sessions.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxies and client addresses.
- [NGINX Auth Request Module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): subrequest authorization.
- [NGINX Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): request rate limiting.
- [NGINX Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): concurrent connection limits.
- [NGINX Proxy Cache Guide](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/): cache configuration and behavior.
- [NGINX WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade/Connection and WebSocket proxying.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass`, TLS, and gRPC upstreams.
- [curl Manual](https://curl.se/docs/manpage.html): HTTP, resolve, timings, and TLS testing.
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): TLS handshakes, SNI, and ALPN.
- [gRPC Documentation](https://grpc.io/docs/): RPC semantics, deadlines, and streaming.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate`.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): instrumentation, context propagation, and Collectors.

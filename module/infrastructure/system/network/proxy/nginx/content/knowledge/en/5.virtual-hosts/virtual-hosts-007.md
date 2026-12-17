# Running Multiple Domains and Multiple Applications on the Same Nginx

## 1. Problem: one Nginx, multiple websites and backends

An Nginx server can simultaneously serve a storefront, an API, documentation pages, and a WebSocket channel, even when all websites share a single public IP address. Nginx accepts requests on a few ports such as 80 and 443, selects the **virtual host** by domain name, then selects how to process the path and forwards to the appropriate application.

Example system with three domains:

| Public domain | Role | Processing target |
| --- | --- | --- |
| `app.example.com` | User interface | Frontend app at `127.0.0.1:3000` |
| `api.example.com` | REST API | API app at `127.0.0.1:4000` |
| `docs.example.com` | Static docs | Files in `/srv/www/docs` |

This is an example of **name-based virtual hosting**: multiple hostnames can share the same IP/port while receiving separate configurations. The addresses `example.com` and `example.test` in this lesson are illustrative; when deploying, use real domains you manage, along with proper DNS and certificates.

This lesson belongs to the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module. Learners will practice Nginx as a **web server and reverse proxy**, and see how multi-website architecture connects to `server_name`, `listen`, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

After this lesson, you will be able to:

1. Diagram and explain a request's path from domain name to application.
2. Define multiple HTTP `server` blocks on the same IP/port without conflict.
3. Choose between **separating apps by subdomain** and **separating apps by path**.
4. Configure reverse proxies with separate backends and distinguish client-side URIs from upstream-side URIs.
5. Organize HTTPS, default host, logging, and testing for each website.
6. Identify root causes when a domain returns the wrong website, 404, 502, or wrong TLS certificate.

## 2. Architecture diagram and routing order

~~~mermaid
flowchart LR
    C["Browser / mobile app"] --> D["DNS\nDomain → IP"]
    D --> N["Nginx\nsame IP:443"]
    N -->|"Host: app.example.com"| A["server: app.example.com"]
    N -->|"Host: api.example.com"| B["server: api.example.com"]
    N -->|"Host: docs.example.com"| T["server: docs.example.com"]
    A -->|"proxy_pass"| F["Frontend :3000"]
    B -->|"proxy_pass"| P["API :4000"]
    T -->|"root / try_files"| S[("Documentation files")]
~~~

There are three distinct decisions occurring in logical order:

1. **Where to connect?** The client resolves DNS and connects to the IP/port Nginx listens on. HTTPS also includes a TLS handshake.
2. **Which website?** Nginx picks the HTTP virtual server by address/port and the name in HTTP `Host` or `:authority`, while also potentially using TLS SNI at the handshake step.
3. **How to handle the path?** Inside the chosen server block, `location` decides whether to serve files, redirect, proxy to an app, or return an error.

The key point is **`server_name` chooses the website, `location` chooses how URIs inside that website are handled, and `proxy_pass` chooses the backend destination**. Multiple websites do not require multiple Nginx processes or one IP per domain.

An example request:

~~~http
GET /v1/products HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

If connecting to Nginx on the port configured for `api.example.com`, the request enters the API server block. Then `location /` can proxy to `127.0.0.1:4000`. The `app.example.com` frontend and `docs.example.com` docs do not participate in handling this request despite sharing the same listener.

## 3. DNS, IP, port, and server block: conditions for multi-domain operation

### 3.1. Domains can point to the same IP

Example DNS records:

~~~text
app.example.com   A    203.0.113.10
api.example.com   A    203.0.113.10
docs.example.com  A    203.0.113.10
~~~

`203.0.113.10` is a documentation example IP. In real deployments, use a valid IP assigned to the machine or load balancer. `AAAA` records for IPv6 or `CNAME` records can be used per DNS design, provided clients ultimately connect to Nginx.

**DNS helps find the connection address; DNS does not directly choose Nginx's `server { ... }`.** After connecting, the client still sends the server name in the HTTP request and usually sends SNI for HTTPS.

### 3.2. One address/port has multiple server blocks

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://127.0.0.1:4000;
    }
}
~~~

These are **two server blocks** sharing port 80, with different `server_name` values. Nginx does not open a separate TCP listener per domain in this model. The actual number of OS sockets also depends on bind config, addresses, and options like `reuseport`.

A single logical website can also use **two server blocks**, such as one block on port 80 to redirect and one block on port 443 to serve HTTPS. Thus, the number of hostnames, server blocks, and sockets does not have a one-to-one relationship.

### 3.3. Nginx port differs from backend port

| Component | Address/port | Meaning |
| --- | --- | --- |
| Public Nginx listener | `203.0.113.10:443` | Endpoint where clients send HTTPS requests. |
| Internal frontend | `127.0.0.1:3000` | Destination connection Nginx opens to the frontend. |
| Internal API | `127.0.0.1:4000` | Destination connection Nginx opens to the API. |
| Lab Nginx | `127.0.0.1:8080` | Listener strictly for local testing. |

Backend applications do not need to listen on public IPs. Placing them on loopback or controlled internal networks reduces external direct exposure. However, `127.0.0.1` means **the loopback of the network environment containing the Nginx process**: if Nginx and the backend live in two separate containers, `127.0.0.1:4000` inside the Nginx container does **not** point to the API container automatically.

### 3.4. Configuration context

HTTP virtual servers live inside `http { ... }`. Directives like `upstream`, `map`, `log_format`, and `limit_req_zone` are typically declared in `http`; `listen` and `server_name` belong inside `server`; `proxy_pass` usually belongs inside `location`.

If `/etc/nginx/conf.d/multi-site.conf` is already `include`d **inside `http`**, write `upstream` and `server` blocks directly—**do not nest another `http { ... }`**.

Verify effective config:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -T` prints the contents of included files too; output may contain sensitive config values and should be reviewed before sharing. File paths depend on packaging: some environments use `conf.d/*.conf`, others use `sites-available` and symlinks in `sites-enabled`. A file takes effect only if actually included by the running Nginx instance's config.

## 4. Practice: three domains on the same Nginx, using local HTTP

This example is **isolated from production**: Nginx listens for HTTP on `127.0.0.1:8080`, serving three distinct hostnames. You do not need to edit public DNS or have TLS certificates to observe virtual host selection.

**Prerequisites:** Nginx is installed with a valid `http` config; a frontend is listening on `127.0.0.1:3000`; an API on `127.0.0.1:4000`; `/srv/www/docs` contains `index.html` readable by the Nginx worker. Without backends, proxied endpoints may return 502; static responses can still work.

### 4.1. Create upstream groups

Inside the `http` context:

~~~nginx
upstream frontend_app {
    server 127.0.0.1:3000;
}

upstream backend_api {
    server 127.0.0.1:4000;
}
~~~

`frontend_app` and `backend_api` are backend group names. Multiple apps are clearly separated and easy to expand with additional servers per group for load balancing later.

### 4.2. Default block for unknown hostnames

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name _;

    default_type text/plain;
    return 404 "Unknown virtual host\n";
}
~~~

`default_server` is a `listen` parameter designating the block receiving requests matching no other hostname on that address/port set. `server_name _;` is only a placeholder name, **not a special wildcard**.

In HTTPS production, handling invalid names must also consider the TLS/SNI step and certificates before the HTTP request is read.

### 4.3. Frontend virtual host

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://frontend_app;
    }
}
~~~

Every HTTP request to hostname `app.example.test` on this listener is processed by the frontend server block, unless other `location` blocks are declared and match with higher priority.

`proxy_set_header Host $host;` lets the backend know which hostname Nginx processed. `X-Forwarded-For` can contain an IP list across multiple proxies; apps must not blindly trust this header without identifying authorized proxies.

### 4.4. API virtual host

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log;
    error_log  /var/log/nginx/api-error.log warn;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://backend_api;
    }
}
~~~

Even though requests arrive at the same `127.0.0.1:8080`, hostname `api.example.test` routes them into the API block and onward to port 4000. If both frontend and API expose a `/health` path, the two endpoints can return different results because they belong to different applications.

### 4.5. Static documentation virtual host

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name docs.example.test;

    root /srv/www/docs;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Here Nginx reads files directly from the filesystem without `proxy_pass`. URI `/guide/start.html` maps to a file under `/srv/www/docs` per `root` and Nginx URI rules.

The examples in Sections 4.1–4.5 are **configuration fragments combined in the same `http` context**. Do not redefine duplicate `upstream` or `server` blocks across multiple included files. Create only one default server per `listen` group.

### 4.6. Validate before applying

On Linux with systemd managing Nginx:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Only reload if `nginx -t` succeeds.** If Nginx is stopped, `sudo systemctl start nginx` may be needed after testing. In containers, reload operations depend on the image/orchestrator's process manager.

Check listeners:

~~~bash
sudo ss -ltnp
~~~

Look for `127.0.0.1:8080`. If it conflicts with another site on port 8080, choose a different port across the entire lab configuration before testing.

### 4.7. Test each hostname without editing DNS

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve api.example.test:8080:127.0.0.1 \
  http://api.example.test:8080/health

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/

curl -i --resolve unknown.example.test:8080:127.0.0.1 \
  http://unknown.example.test:8080/
~~~

`--resolve` instructs curl to send the connection to the specified IP while keeping the hostname in the URL and HTTP request. Responses depend on the actual backends/files:

| Hostname | Expected routing result | Condition |
| --- | --- | --- |
| `app.example.test` | Nginx proxies to frontend port 3000 | Frontend is running. |
| `api.example.test` | Nginx proxies to API port 4000 | Backend exposes `/health` to return 200. |
| `docs.example.test` | Nginx serves doc files | `/srv/www/docs/index.html` exists and is readable. |
| `unknown.example.test` | Default server returns 404 | Lab default server is loaded. |

Sending a request to `http://127.0.0.1:8080/` without specifying an application Host can hit the **default server**. This is expected behavior, not proof the frontend or API is broken.

## 5. Organizing applications by subdomain or by path?

There are two common ways to expose multiple apps through the same Nginx.

### Approach A: one subdomain per application

~~~text
https://app.example.com/        → frontend :3000
https://api.example.com/v1/     → API      :4000
https://docs.example.com/       → static files
~~~

Each hostname typically gets its own HTTP `server` block. Advantages:

- Separates web origins by hostname, making separate certificates, logs, and policies convenient.
- Easy to move one app to another backend cluster without changing public paths.
- Uses `server_name` and logs to clearly distinguish applications.

Trade-off: browsers treat `https://app.example.com` and `https://api.example.com` as **two different web origins**, even with the same root domain. When frontend JavaScript calls the API, CORS and cookie/credentials settings may need proper configuration.

### Approach B: multiple apps under the same hostname

~~~text
https://portal.example.com/         → frontend :3000
https://portal.example.com/api/     → API      :4000
https://portal.example.com/docs/    → documentation
~~~

One server block can use multiple `location` blocks. With matching scheme, hostname, and port, these paths share **the same web origin** in browsers, reducing CORS requirements for same-origin API calls. However, URI prefixes, cookie `Path`, redirects, backend routes, and `location` priority rules must be managed carefully.

### Decision matrix

| Criterion | Multiple subdomains | Multiple paths sharing a host |
| --- | --- | --- |
| Hostname boundary | Separated by `server_name` | Shared `server_name` |
| App boundary | Often clearer | Depends on `location` policies |
| Browser/CORS | Cross-subdomain calls may need CORS | Usually same-origin if scheme/port match |
| TLS certificate | Needs coverage per hostname or SAN/wildcard cert | One hostname serves all paths |
| Proxy URI | Usually preserves URI as-is | Requires special attention to `/api/` prefix |
| Logs and policies | Easy to separate by block | Must distinguish by location/app |

You can **combine both approaches**: `app.example.com` and `api.example.com` are two virtual hosts; inside `app.example.com`, `/assets/` is served by Nginx and `/ws/` is proxied to a realtime service.

## 6. Path-based routing example and the `proxy_pass` trap

One hostname `portal.example.test` serves frontend on port 3000 and API on port 4000:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name portal.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:4000;
    }

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

With this config, `GET /api/users?id=1` enters `location /api/` and is sent to the API as `/api/users?id=1`, because `proxy_pass` **has no URI part** after the upstream address.

If the API only defines `/users`, you may need to **strip the `/api/` prefix**:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:4000/;
}
~~~

When `proxy_pass` includes a `/` URI part, Nginx normally replaces the URI portion matching the `/api/` location prefix with `/`. Thus `/api/users?id=1` arrives at the upstream as `/users?id=1` in standard prefix location setups.

| Public request | `proxy_pass http://127.0.0.1:4000;` | `proxy_pass http://127.0.0.1:4000/;` |
| --- | --- | --- |
| `/api/users` | `/api/users` | `/users` |
| `/api/v1/items?q=x` | `/api/v1/items?q=x` | `/v1/items?q=x` |
| `/api/health` | `/api/health` | `/health` |

**The two `location` blocks above are alternatives—do not declare duplicate `location /api/` blocks in one server block.** `proxy_pass` URI replacement rules have exceptions when using regex locations, variables in `proxy_pass`, or URI rewrites; do not generalize the simple table to every config.

### `/api` differs from `/api/`

When exposing an API under `/api/`, explicitly decide the behavior for the slashless `/api` path. Example:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

HTTP `308` preserves the request method per redirect semantics, useful when APIs use POST/PUT; however, clients still must follow the redirect, so handling it directly may be chosen depending on the API contract. Avoid prefix `location /api` if only `/api/` is intended, since that prefix also matches URIs like `/apix`.

### Each path can use a different backend

~~~nginx
server {
    listen 127.0.0.1:8082;
    server_name portal.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:4000;
    }

    location /media/ {
        proxy_pass http://127.0.0.1:5000;
    }

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

This is **one virtual host** with **three backends**. Conversely, multiple virtual hosts can point to one backend. Therefore, website names and backend counts behind Nginx must be modeled separately.

## 7. Moving multiple domains onto HTTPS

In production, clients usually connect on port 443. HTTPS adds an essential stage: **TLS SNI** helps Nginx select the right certificate before reading the HTTP request.

### 7.1. Two hostnames, two certificates or one covering both

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx :443
    participant A as Frontend/API
    C->>N: TCP connect to IP:443
    C->>N: TLS ClientHello, SNI=app.example.com
    N-->>C: Valid certificate for app.example.com
    C->>N: HTTPS request, Host=app.example.com
    Note over N: Select server block and location
    N->>A: HTTP/TLS to backend via proxy_pass
    A-->>N: Response
    N-->>C: HTTPS response
~~~

`app.example.com` and `api.example.com` can use two separate certificates or a single certificate containing both domain SANs. A wildcard certificate like `*.example.com` only applies to names covered by its wildcard scope and must still be configured properly. **Certificates valid for the hostname and trusted by clients** are what make HTTPS succeed.

Illustrative example of two HTTPS blocks, assuming cert files exist:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate     /etc/nginx/tls/api.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/api.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:4000;
    }
}
~~~

Additional TLS policies, private key permissions, header/proxy policies, and Nginx version verification for the environment are required. The example omits HTTP redirects, a default HTTPS server, and certificate renewal workflows; this is **a config illustrating vhost selection**, not a complete production config set.

### 7.2. HTTP → HTTPS and avoiding unknown-hostname redirects

Create separate redirect blocks per hostname:

~~~nginx
server {
    listen 80;
    server_name app.example.com;
    return 301 https://app.example.com$request_uri;
}

server {
    listen 80;
    server_name api.example.com;
    return 301 https://api.example.com$request_uri;
}
~~~

Using fixed destinations avoids accidentally building redirects from an unexpected Host value. Also declare an appropriate default HTTP server to handle unmatched hostnames. Nginx sets default servers per `listen` group; `server_name _;` alone does **not** make a block default.

### 7.3. Inconsistent SNI, Host, and domain names

TLS SNI is sent in ClientHello before HTTP headers are decrypted. HTTP `Host` or `:authority` is used at a later stage. The two names can differ if a client sends abnormal requests; configuration and protocol rules can produce wrong-name certificates, unexpected routing, or rejected requests.

Test with exact hostnames using curl:

~~~bash
curl -i --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/

curl -i --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
~~~

Replace the illustrative IP with the real IP for testing. `--resolve` keeps the hostname in the URL so both SNI and Host match. Only run HTTPS when certificates are trusted; if using a private CA, supply it to curl with `--cacert` in the lab rather than treating skipped certificate checks as successful TLS verification.

When HTTP/3/QUIC is enabled, Nginx also needs a UDP listener and compatible version config. Nginx listening on TCP 443 does not prove HTTP/3 support.

## 8. When Nginx serves multiple apps: naming upstreams and load balancing

Separating hostnames does not mean having only one backend per site. One API can have two replicas:

~~~nginx
upstream api_cluster {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}

server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://api_cluster;
    }
}
~~~

If no other algorithm is configured, Nginx generally distributes requests across group backends via **round robin**. However, failure states, timeouts, connection counts, session affinity, and request types affect actual results; observed request counts per backend need not be strictly equal over a small sample.

Multiple upstream groups can coexist:

~~~nginx
upstream frontend_cluster {
    server 10.0.2.11:3000;
    server 10.0.2.12:3000;
}

upstream api_cluster {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}
~~~

Each server block then references its respective group. Defining groups inside `http` avoids duplicating backend address lists across multiple `location` blocks, while `server_name` remains responsible for hostname routing.

**Deployment boundary:** upstream names, backend sockets, app environment variables, and internal DNS infrastructure are distinct concepts. For instance, `127.0.0.1` in an Nginx pod/container does not point to another pod/container; use internal service hostnames or addresses reachable on the actual network.

## 9. WebSocket and gRPC in a multi-virtual-host model

Many apps use protocols needing extra proxy configuration, yet the principle **hostname → server block → location → backend** stays the same.

### 9.1. WebSocket on a dedicated subdomain or path

For example, `app.example.com/ws/` connects to a realtime app. Inside the `http` context, you can define:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

Then place a location inside the **application server block**:

~~~nginx
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;

    proxy_pass http://127.0.0.1:3001;
}
~~~

`Upgrade` and `Connection` are needed for HTTP/1.1-based WebSocket forwarding because they are hop-by-hop headers not forwarded automatically by Nginx in the standard way. The backend must support protocol upgrade at that URI; Nginx does not turn an arbitrary HTTP API into WebSocket on its own.

**Long-lived connections during reload:** active WebSockets belong to connection-managing workers and can be impacted by worker lifecycle, shutdown policies, and timeouts. When running multiple vhosts, test reload behavior on long-lived connections, not just short GETs.

### 9.2. gRPC on a dedicated virtual host

A gRPC service is often deployed under `grpc.example.com` or an appropriate route using `grpc_pass` instead of standard HTTP `proxy_pass`. Example only illustrates directive placement:

~~~nginx
server {
    listen 443 ssl;
    # On Nginx versions supporting this directive and HTTP/2 module:
    http2 on;

    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/grpc.example.com.key;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
~~~

The example assumes Nginx is built with gRPC/HTTP/2 modules and supports `http2 on;` (older versions may use different syntax). The backend on port 50051 must speak the declared protocol. For TLS-enabled gRPC backends, use `grpcs://` and proper upstream TLS verification config. Do not assume `proxy_pass http://...` handles gRPC traffic correctly.

When testing, use a proper gRPC client; `curl -i` sending plain HTTP is insufficient to verify gRPC streams, metadata, or gRPC statuses.

## 10. Side effects when multiple websites share one Nginx

### 10.1. CORS, cookies, and browser origin

Browsers define a **web origin** by the triple of scheme, hostname, and port. Thus:

- `https://app.example.com` and `https://api.example.com` are two different origins.
- `https://app.example.com` and `http://app.example.com` are also two different origins.
- `https://portal.example.com/api/` and `https://portal.example.com/` share the same origin if both use the same port.

Frontend JavaScript calling an API on a different hostname may require the API to supply appropriate CORS headers. If using cookies or credential-based auth, consider `Access-Control-Allow-Origin`, credential policies, `SameSite`, `Secure`, `Domain`/`Path` scopes, and browser behavior. **Nginx does not solve CORS automatically just because domains are served on the same machine.**

Avoid setting `Access-Control-Allow-Origin: *` alongside allowing browser credentials; apply specific origin policies per resource and caller.

### 10.2. Host and forwarded headers

Example information commonly forwarded:

~~~nginx
proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

These headers help the backend construct URLs, log, recognize scheme, and apply hostname-based routing. When Nginx sits behind a CDN/load balancer, `$remote_addr` by default may be the upstream proxy's IP. To determine real user IPs for security/rate limiting, configure **trusted proxies** and the Real IP module properly instead of trusting a client-supplied header directly.

The backend also needs to know its **public base path** when mounted behind `/api/`. An app assuming it serves `/` may generate broken redirects or asset paths when published under `/api/`. Solving this belongs to the URL contract between proxy and backend, not just changing hostname.

### 10.3. Caching: avoiding cross-site response mix-ups

If enabling proxy cache across multiple vhosts, verify whether the cache key distinguishes **hostname/application**. Suppose two websites share a cache zone and both have URI `/profile`; if the cache key does not separate context sufficiently, one site's content could be served wrongly to another.

Example cache key containing hostname info:

~~~nginx
# Placed inside a location configured with appropriate proxy_cache:
proxy_cache_key "$scheme|$host|$request_uri";
~~~

This is only one part of cache design. When responses depend on user, cookies, Authorization, method, or other headers, **you cannot conclude caching is safe merely because `$host` is in the key**. Follow HTTP caching policies, separate public vs. private resources, and check bypass or no-cache conditions; never enable caching carelessly on APIs with private data.

### 10.4. Rate limiting per host or application

Dedicated policies can be applied to the API:

~~~nginx
# Inside http:
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

# Inside the API server's location:
limit_req zone=api_per_ip burst=20 nodelay;
limit_req_status 429;
~~~

The zone holds rate-limit state across workers within the same Nginx instance, while `limit_req` placement decides which requests are subject to the policy. **Do not put `limit_req` inside the frontend server by mistake** if the goal is limiting only the API. If running multiple Nginx instances, each instance has its own zone; cluster-wide limits require broader coordination.

### 10.5. Restricting access to internal websites

One Nginx can serve both a public site and an admin site. The admin block then needs dedicated authentication, network, and logging configurations; **hiding a hostname or using an obscure port does not create security**.

Example IP policy on an admin server/location:

~~~nginx
location / {
    allow 192.0.2.0/24;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
~~~

The CIDR range above is illustrative only; replace with the actual permitted network range and understand real client IPs behind trusted proxies. IP access control is usually only one layer and does not replace authentication and authorization in the admin application.

## 11. Logging and observability: which site did a request actually hit?

When multiple websites coexist, the most common issue is "right IP, wrong application returned." Log **client-requested Host**, **selected server block**, **path**, and **upstream**.

Inside the `http` context:

~~~nginx
log_format vhost_debug
    'remote=$remote_addr '
    'host=$host http_host=$http_host '
    'selected=$server_name '
    'uri="$request_uri" status=$status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';
~~~

Inside each HTTP server block:

~~~nginx
access_log /var/log/nginx/app-access.log vhost_debug;
~~~

Separate logs can be configured for API and docs using distinct paths. Ensure log directories exist and Nginx has write permission; avoid logging tokens, passwords, or sensitive data in queries/headers without proper log protection policies.

| Variable | Helps diagnose |
| --- | --- |
| `$host` | Host name Nginx determined from request or fallback; may differ from raw header. |
| `$http_host` | HTTP `Host` header sent by client, if present. |
| `$server_name` | Primary server name of the virtual server that processed the request. |
| `$server_addr` / `$server_port` | Local address/port of the connection. |
| `$ssl_server_name` | SNI name from TLS handshake, if present. |
| `$request_uri` | Original request URI, including query string. |
| `$upstream_addr` | Backend contacted, if any; may contain multiple addresses on retries. |
| `$upstream_status` | HTTP status from upstream when a corresponding response exists. |
| `$status` | Status Nginx returned to the client. |

If a request hits the wrong host, `$server_name` typically reveals it entered the default server or an unexpected block. If `$server_name` is right but `$upstream_addr` is wrong, inspect `location` and `proxy_pass`. If the backend is right yet the response errors, check error logs and the application itself.

## 12. Multi-hostname deployment and testing workflow

A practical workflow should separate **configuration actions** from **behavior verification**:

### Step 1. Build a routing table before writing config

| Hostname | Ingress port | Path | Target | TLS |
| --- | --- | --- | --- | --- |
| `app.example.com` | 443 | `/` | Frontend pool :3000 | App or SAN certificate |
| `app.example.com` | 443 | `/ws/` | WebSocket :3001 | Same HTTPS listener |
| `api.example.com` | 443 | `/` | API pool :4000 | API or SAN certificate |
| `docs.example.com` | 443 | `/` | Doc files | Docs or SAN certificate |

This table surfaces routing, certificate, and access policy needs before Nginx receives traffic.

### Step 2. Verify backends independently

On the machine/container running Nginx:

~~~bash
curl -i http://127.0.0.1:3000/
curl -i http://127.0.0.1:4000/health
~~~

Adjust addresses if backends live on another network. If direct requests fail, resolve the application or upstream connectivity before evaluating the proxy.

### Step 3. Load the proper config files

Place `server` and `upstream` blocks in files included by `http` per your packaging style. Check for errors or duplicates:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Watch for warnings such as `conflicting server name`, `duplicate default server` errors, directives in the wrong context, or missing certificate paths. `nginx -T` can print sensitive config; safeguard its output.

### Step 4. Apply with conditional reload

If `nginx -t` passes and the instance is managed by systemd:

~~~bash
sudo systemctl reload nginx
systemctl status nginx --no-pager
~~~

After reload, verify ports:

~~~bash
sudo ss -ltnp
~~~

In containers, use the corresponding reload/deploy workflow. If the service isn't running, reload alone won't substitute for `start`. Editing files does not take effect until Nginx reloads configuration.

### Step 5. Test exact hostname, protocol, and port

In the port 8080 lab:

~~~bash
curl -i --resolve app.example.test:8080:127.0.0.1 \
  http://app.example.test:8080/

curl -i --resolve api.example.test:8080:127.0.0.1 \
  http://api.example.test:8080/health

curl -i --resolve docs.example.test:8080:127.0.0.1 \
  http://docs.example.test:8080/
~~~

On real HTTPS, test certificates, DNS, SNI, and responses with exact hostnames. Also test an unconfigured hostname to verify the default server, and an invalid path to confirm the expected 404.

### Step 6. Verify from the outside in

When localhost works but external access fails, inspect:

- DNS `A`/`AAAA`/`CNAME`, TTL, and the actual IP clients resolve.
- Firewall, security groups, NAT, upstream reverse proxy/CDN, port mappings.
- `listen` on `127.0.0.1` vs. public/wildcard address.
- Certificates and TLS SNI for each domain.
- Access/error logs in each server block.

A listener on `127.0.0.1:8080` intentionally does **not** accept connections from external machines over a public IP. You do not need to open lab ports to the Internet to prove the exercise succeeded.

## 13. Troubleshooting table in multi-vhost systems

| Symptom | Common cause | Priority check |
| --- | --- | --- |
| Two domains display the same page | One or both hit default server; wrong/duplicate `server_name`; DNS points to wrong instance | `curl --resolve`, `nginx -T`, `$server_name` in logs. |
| Request to bare IP shows unexpected page | Host is the IP or matches no declared hostname | Check IP/port `default_server`, test with exact hostname. |
| Site A works while B returns 502 | B's upstream is down or unreachable | `curl` backend B directly, `$upstream_addr`, and error log. |
| New domain works over HTTP but HTTPS has wrong cert | Missing server block/cert for 443 or wrong SNI | `curl --resolve` for HTTPS, certificate SAN, `listen 443 ssl`. |
| `502 Bad Gateway` only inside containers | `127.0.0.1` points to Nginx container, backend is in another container | Verify network namespace, service DNS, and backend port. |
| API always returns 404 under `/api/` | Backend expects stripping or keeping a different prefix from proxy mapping | Check trailing `/` in `proxy_pass` and actual backend URL. |
| Frontend loads but API calls hit CORS | Frontend and API are on two different origins | Inspect `Origin`/preflight requests and API CORS policy. |
| Login cookies are not sent | Wrong Domain/Path/SameSite/Secure or browser condition | Inspect `Set-Cookie`, request credentials, HTTPS, cookie policy. |
| WebSocket fails to upgrade | Missing `Upgrade`/`Connection` headers or backend lacks route support | Check 101 handshake, WebSocket client, and upstream. |
| gRPC calls fail despite HTTP GET succeeding | HTTP/2 listener, `grpc_pass`, or upstream protocol misconfigured | Use gRPC client, check error log and HTTP/2 config. |
| Cached response appears on unexpected host | Cache key, bypass, or cache policy lacks host/user context | Audit `proxy_cache_key`, request headers, and cache policy. |
| Rate limit hits many users mistakenly | Nginx sees an upstream proxy's IP or wrong limit key | Verify trusted proxies, `$remote_addr`, and zone. |
| Config changed yet old website still returns | File not included, reload failed, cache/CDN, or wrong instance | `nginx -t`, `nginx -T`, journal, and direct request test. |

### Two techniques to speed up investigation

**Separate host selection bugs from backend bugs.** Inside a server block, you can temporarily add a lab test endpoint:

~~~nginx
location = /__whoami {
    default_type text/plain;
    return 200 "site=app\n";
}
~~~

Test that endpoint with the right Host. If you do not get `site=app`, focus on DNS/address/port/`server_name`; if you do get it yet `/api` returns 502, focus on location and upstream. Never leave public debug endpoints exposing sensitive info.

**Test Nginx directly, bypassing DNS/CDN when needed.** `curl --resolve` reveals how Nginx at a specific IP serves a hostname. If direct access works while via CDN fails, the problem may lie in CDN config, caching, or intermediate routing.

## 14. Exercises and self-check questions

**Question 1.** Three hostnames `app.example.com`, `api.example.com`, and `docs.example.com` all point to one IP. Must you run three Nginx processes or open three separate HTTP ports?

**Question 2.** A request to `api.example.com/v1/users` entered the right API server block. Which directives usually decide which backend receives this request?

**Question 3.** Why can the same `/health` path be handled by different applications even though clients connect to the same IP/port?

**Question 4.** When using `location /api/`, how do `proxy_pass http://backend;` and `proxy_pass http://backend/;` differ in URI forwarding?

**Question 5.** Does `portal.example.com` placing the frontend at `/` and API at `/api/` need CORS for JavaScript calls from frontend to API under the same scheme/host/port?

**Question 6.** Why are both HTTP `Host` and TLS SNI important when Nginx serves multiple HTTPS domains?

**Question 7.** Nginx runs in container A, API runs in container B. Does `proxy_pass http://127.0.0.1:4000;` in container A reach the API?

**Question 8.** If a public site and an admin site share the same Nginx, is setting `server_name admin.example.com` alone enough to protect admin from outsiders?

**Question 9.** Nginx shares a single cache zone across two hostnames. Why must you review the cache key and private data policies?

**Question 10.** You see `nginx -t` succeed yet `api.example.com` returns 502. Which layers should you inspect in order?

### Suggested answers

1. No. Name-based virtual hosting allows multiple hostnames to share one listener; each hostname has its own server block or matching config group.
2. `location` determines path handling; `proxy_pass`/`upstream` determines the backend.
3. Because Nginx selects the virtual host by request name before applying `location`.
4. Without a URI in `proxy_pass`, the `/api/` prefix is normally preserved; with a `/` URI, the prefix is replaced by `/` in normal prefix locations.
5. No CORS is needed for same-origin calls matching scheme, host, and port; authentication, cookies, and access policies still apply.
6. SNI selects the TLS context/certificate during the TLS handshake; Host/`:authority` is used in HTTP for virtual server selection and subsequent routing.
7. No. Container A's loopback is not container B's loopback; you must use a network/backend service reachable from A.
8. No. Authentication, authorization, and access controls at network/proxy/app layers are required as appropriate.
9. If the cache key does not sufficiently distinguish hostname, user, or response-varying factors, content may be misserved across sites.
10. Verify Host/SNI and server block; inspect `location`, `proxy_pass`, backend reachability, error logs, and application status.

When running multiple domains and multiple applications on the same Nginx, maintain a consistent routing map: **DNS/IP/port → server block by hostname → location by URI → upstream or static resources**. Testing each hop individually keeps growth manageable, catches routing bugs early, and preserves per-application TLS, logging, caching, and access policies.

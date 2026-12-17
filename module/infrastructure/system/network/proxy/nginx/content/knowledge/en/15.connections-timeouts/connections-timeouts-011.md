# Distinguishing client-side protocols from upstream connection protocols

When Nginx acts as a reverse proxy, the protocol used by the browser is not necessarily the protocol Nginx uses to talk to the backend. **Client → Nginx** and **Nginx → upstream** are two independent connection hops. The client may use HTTP/2 over TLS while Nginx forwards each request to the backend over HTTP/1.1; or the client may use HTTP/1.1 while Nginx connects to the backend over HTTPS. The two hops can use different HTTP versions, TLS settings, and keepalive policies.

Distinguishing the two hops prevents common mistakes: enabling HTTP/2 on the frontend and assuming upstream automatically uses HTTP/2; enabling TLS on the website while the backend still receives plaintext HTTP; confusing `Host` with SNI; misconfiguring keepalive; or applying client timeouts to upstream connections. For WebSocket, gRPC, and TCP streams, the distinction matters even more because each protocol has its own way of establishing and maintaining connections.

This lesson belongs to the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module. The goal is understanding how Nginx terminates protocols on each hop, configuring `proxy_http_version`, upstream TLS, HTTP/2, gRPC, WebSocket, keepalive, and timeouts, and verifying real protocols using logs and an HTTP/2 frontend → HTTP/1.1 upstream lab.

## 1. Two independent connection hops

A typical HTTP reverse proxy involves two connections:

~~~mermaid
flowchart LR
    C["Browser / API client<br/>HTTP/1.1 or HTTP/2"] -->|"Connection A<br/>TCP + optional TLS"| N["Nginx<br/>terminates client request"]
    N -->|"Connection B<br/>HTTP/1.1 or HTTPS"| U["Upstream / Backend"]
    U --> A["Application"]
~~~

Nginx acts as an **HTTP server** on the first hop and an **HTTP client** on the second hop. It receives requests from the client, processes virtual hosts/locations, optionally decrypts TLS, applies policies, and constructs a new request to send to upstream.

Example:

~~~text
Client:
  HTTPS + HTTP/2
       |
       v
Nginx:
  terminates TLS, reads HTTP/2 streams
  translates requests to HTTP/1.1
       |
       v
Backend:
  HTTP/1.1 on internal network
~~~

In this model, the client and backend **do not share an end-to-end HTTP/2 session**. Nginx terminates the client-side HTTP/2 session and opens a separate upstream communication session. HTTP/2 requests are translated into regular HTTP requests; the backend does not need to know the client used HTTP/2.

### 1.1. Comparison table of both protocol sides

| Property | Client → Nginx | Nginx → upstream |
| --- | --- | --- |
| Connection initiator | Browser, mobile app, API client | Nginx worker |
| Nginx's HTTP role | Server | Client |
| HTTP version | Client and Nginx negotiate/support | Determined by proxy config or protocol module |
| TLS | Frontend settings like `listen ssl`, `ssl_protocols`, certificate | Upstream settings like `proxy_pass https://`, `proxy_ssl_*` |
| Server name in HTTP | `Host`/`:authority` from client | `Host` header sent by Nginx to backend |
| SNI | Client may send SNI to Nginx | Nginx may send SNI to backend |
| Keepalive | Client connections to Nginx | Nginx connection pool to backend |
| Timeouts | `client_header_timeout`, `client_body_timeout`, `keepalive_timeout`, `send_timeout` | `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout` |
| Request unit | HTTP request/stream sent by client | Request created by Nginx to send upstream |

**Frontend TLS and upstream TLS are also independent.** A website can use HTTPS externally and plaintext HTTP on the backend network; or HTTPS on both hops to re-encrypt traffic. Which setup fits depends on network boundaries, data policies, and backend authentication capabilities.

### 1.2. HTTP reverse proxy is not a TCP tunnel

When Nginx uses **proxy_pass http://backend**, it parses the HTTP request and builds a new HTTP request for upstream. It can rewrite `Host`, add `X-Forwarded-For`, route by URI, cache, cap body sizes, or log status codes.

When Nginx uses **stream TCP proxy**, it forwards raw bytes of a TCP connection to a peer. Nginx does not parse HTTP methods, URIs, headers, or status codes to convert HTTP versions. The two modes have different purposes:

| Configuration | Semantics |
| --- | --- |
| `http` context + `location` + `proxy_pass http://pool` | HTTP reverse proxy, handling requests and responses |
| `http` context + `proxy_pass https://pool` | HTTP reverse proxy over TLS to backend |
| `stream` context + `proxy_pass tcp_pool` | TCP connection proxy, forwarding raw byte streams |
| `http` context + `grpc_pass grpc://pool` | gRPC reverse proxy over HTTP/2 |

A `proxy_http_version` directive cannot turn a TCP stream into HTTP/2 or gRPC; pick the right module and protocol.

## 2. Does the client use HTTP/1.1, HTTP/2, or HTTP/3?

### 2.1. HTTP/1.1

HTTP/1.1 uses a request line, headers, and body. Connections can be reused to send multiple requests if both sides support keepalive. Each request retains its own framing.

~~~http
GET /api/products HTTP/1.1
Host: shop.example.test
Accept: application/json
Connection: keep-alive
~~~

A client can send multiple requests over the same TCP connection using HTTP/1.1 persistent connections. Nginx receives those requests and proxies each to upstream.

### 2.2. HTTP/2

HTTP/2 encodes messages into frames and supports **multiplexing**: multiple HTTP streams can run concurrently on one TCP/TLS connection. Over HTTPS, clients typically negotiate the protocol via TLS ALPN, such as `h2` for HTTP/2 and `http/1.1` for HTTP/1.1.

~~~text
One client → Nginx TLS connection
  Stream 1: GET /api/products
  Stream 3: GET /api/orders
  Stream 5: POST /api/cart
  Stream 7: GET /static/app.js
~~~

Nginx HTTP can terminate HTTP/2 and process each stream as an application-layer HTTP request. Depending on `location`, each request can route to a different upstream. Nginx does not need an equivalent HTTP/2 connection on the backend side.

To enable HTTP/2 on the frontend, Nginx syntax depends on version:

~~~nginx
server {
    listen 443 ssl;

    # Modern syntax on supported versions.
    http2 on;

    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
}
~~~

On older Nginx versions, the common syntax is:

~~~nginx
server {
    listen 443 ssl http2;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
}
~~~

These two examples are **version-specific alternatives**; do not blindly mix `http2 on` and the `http2` parameter on `listen`. Check `nginx -v`, `nginx -V`, and the docs for your running version.

### 2.3. HTTP/3

HTTP/3 uses QUIC over UDP instead of TCP and is typically negotiated via ALPN `h3`. When Nginx is built/configured to serve HTTP/3, that remains the **client → Nginx** protocol. The Nginx → upstream hop is still decided separately: HTTP reverse proxying forwards requests per HTTP upstream configuration, while gRPC or TCP proxying uses its own module.

Do not assume that because clients use HTTP/3, Nginx must use HTTP/3 to the backend. Nor can a curl HTTP/1.1 test prove clients negotiated HTTP/3; inspect curl version, ALPN, and frontend logs/metrics.

## 3. proxy_http_version decides the HTTP protocol to upstream

In an HTTP reverse proxy, the **proxy_http_version** directive determines which HTTP version Nginx uses when sending requests to upstream.

Example:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
    }
}
~~~

In this configuration, whether clients use HTTP/1.1 or HTTP/2 on the frontend, Nginx sends upstream requests over HTTP/1.1. **proxy_http_version does not change the client-side protocol**.

### 3.1. Why declare it explicitly?

The default of `proxy_http_version` has changed across Nginx versions; older versions defaulted to HTTP/1.0, while newer versions switched to HTTP/1.1. To avoid relying on defaults and ensure compatibility, explicitly set:

~~~nginx
proxy_http_version 1.1;
~~~

When special capabilities like WebSocket Upgrade or upstream keepalive are needed, specifying HTTP/1.1 explicitly makes configurations clearer and easier to audit. Consult the docs for your running Nginx version for supported values; do not copy newer options into older versions without checking `nginx -t`.

### 3.2. Frontend HTTP/2 does not automatically become upstream HTTP/2

~~~mermaid
flowchart LR
    C["Client<br/>HTTP/2"] --> N["Nginx HTTP<br/>terminates HTTP/2"]
    N -->|"proxy_http_version 1.1"| U["Backend<br/>HTTP/1.1"]
~~~

A single HTTP/2 connection can carry many concurrent requests. Nginx handles each request and dispatches it to upstream using the configured protocol. Nginx can use one or more HTTP/1.1 connections to the backend depending on load, keepalive pools, and worker behavior; there is no requirement that each HTTP/2 stream map to a dedicated TCP connection.

This is a major advantage of reverse proxies: clients and backends can upgrade protocols independently while keeping HTTP-layer API contracts compatible.

## 4. Host, :authority, SNI, and upstream addresses

Because the two connection hops are independent, their identifiers can also differ:

~~~text
Client connection:
  TCP destination: 203.0.113.10:443
  TLS SNI: shop.example.test
  HTTP Host / :authority: shop.example.test

Nginx connection:
  TCP destination: 10.0.1.11:8443
  TLS SNI: orders.service.internal
  TLS verify name: orders.service.internal
  HTTP Host: orders.service.internal
~~~

| Value | Layer | Effect |
| --- | --- | --- |
| Destination IP:port | TCP/IP | Identifies the target socket for the connection |
| SNI | TLS ClientHello | Lets the TLS server pick the right certificate/config |
| `Host` (HTTP/1.1) | HTTP header | Selects the virtual host or HTTP application |
| `:authority` (HTTP/2) | HTTP pseudo-header | Represents the authority of an HTTP/2 request |
| `proxy_ssl_name` | Upstream TLS verification | Name Nginx uses to verify the upstream certificate and for SNI |

**Host is not SNI.** Once Nginx terminates frontend TLS, it can send a completely different SNI to the backend. Changing `proxy_set_header Host` does not fix upstream TLS certificate errors; changing `proxy_ssl_name` does not alter the `Host` header seen by the application.

### 4.1. Forwarding Host to the backend

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Here `$host` is the Host Nginx uses for the request, and `$scheme` reflects the scheme Nginx sees on the client hop. If Nginx sits behind a load balancer that already terminated TLS, `$scheme` may be `http` even though the public scheme is HTTPS; establish a trust boundary and take scheme information from trusted proxies rather than untrusted client headers.

### 4.2. HTTPS to upstream

~~~nginx
location /api/ {
    proxy_pass https://orders_pool;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root.pem;

    proxy_set_header Host orders.service.internal;
}
~~~

`proxy_pass https://` selects TLS for the upstream hop. `proxy_ssl_*` configures Nginx's TLS client; `proxy_http_version` configures the HTTP version sent inside the connection after TLS is established. These are two distinct layers.

## 5. Keeping connections open on client side and upstream side

A reverse proxy has at least two groups of keepalive:

~~~text
Client <---- frontend keepalive ----> Nginx
Nginx  <---- upstream keepalive ----> Backend
~~~

Do not lump both together as "Nginx keepalive" because they have separate scopes and directives.

### 5.1. Client-side keepalive

Common HTTP directives:

~~~nginx
http {
    keepalive_timeout 65s;
    keepalive_requests 1000;
}
~~~

- **keepalive_timeout**: how long Nginx keeps an idle client connection open waiting for the next request.
- **keepalive_requests**: maximum requests served over one keepalive connection before Nginx closes it.

These values are examples; they are not requests/second limits or system-wide concurrent connection caps. When a connection closes, the client can open a new one; that does not mean application sessions are preserved or lost.

### 5.2. Keepalive to upstream

Example:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;

    # Cache at most 32 idle upstream connections per worker.
    keepalive 32;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

To reuse HTTP/1.1 upstream connections, configurations commonly need:

1. `proxy_http_version 1.1;`
2. `proxy_set_header Connection "";` to remove `Connection` headers that would close the connection.
3. `keepalive 32;` in the upstream group to store idle upstream connections in each worker's cache.

**keepalive 32 does not limit total active connections across the upstream to 32.** It is the number of idle connections retained in cache **per worker**. With multiple workers, total idle connections can exceed 32. Any cap on total active connections must be designed using separate mechanisms compatible with your version.

### 5.3. Frontend connections do not map one-to-one to upstream

One client HTTP/2 connection can carry many streams. Nginx processes each request and can utilize an HTTP/1.1 upstream pool. One HTTP/1.1 keepalive client can also send multiple requests without forcing them onto the same backend. Conversely, one upstream keepalive connection can be reused across requests arriving from different clients per pool rules.

Therefore:

- Closing a client connection does not automatically make the backend immediately close all idle connections in the pool.
- One client request does not necessarily open a new TCP connection to the backend.
- Keepalive is not sticky sessions and does not guarantee requests from the same user reach the same backend.
- When backend IPs/DNS change, existing connections keep their own lifecycles; DNS updates do not migrate already open sockets.

## 6. Frontend TLS and upstream TLS

### 6.1. External HTTPS, internal HTTP

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app.key;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
    }
}
~~~

Clients connect to Nginx over HTTPS. Nginx decrypts requests and forwards plaintext HTTP to the backend. This can be acceptable when both machines sit inside a protected internal network and policy permits it, though eavesdropping or tampering risks on the internal leg must be evaluated.

### 6.2. External HTTPS, HTTPS to backend (TLS re-encryption)

~~~nginx
location / {
    proxy_pass https://app_pool;
    proxy_ssl_server_name on;
    proxy_ssl_name app.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
    proxy_set_header Host app.service.internal;
}
~~~

Nginx terminates client TLS and establishes a fresh TLS connection to the backend. Verify the backend's certificate using the right CA and name; merely writing `https://` does not enable upstream identity verification.

### 6.3. TLS passthrough via stream

~~~nginx
stream {
    upstream tls_pool {
        server 10.0.1.11:443;
        server 10.0.1.12:443;
    }

    server {
        listen 443;
        proxy_pass tls_pool;
    }
}
~~~

In this `stream` example, Nginx forwards the TCP/TLS byte stream to a backend; it does not decrypt HTTP to route by `location`. The backend itself terminates TLS with the client. This differs from an HTTP reverse proxy using `proxy_pass https://...`, where Nginx acts as a TLS client on the upstream hop.

## 7. WebSocket: connection protocol after HTTP Upgrade

WebSocket usually begins with an HTTP/1.1 request carrying `Upgrade: websocket`. When Nginx accepts and forwards Upgrade to upstream, the connection upgrades into a long-lived bidirectional channel. The backend is chosen at connection setup; Nginx does not rebalance individual WebSocket messages.

Example:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_pool {
    server 10.0.2.11:8080;
    server 10.0.2.12:8080;
}

server {
    listen 443 ssl;
    server_name ws.example.test;
    ssl_certificate     /etc/nginx/certs/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/ws.key;

    location /ws/ {
        proxy_pass http://websocket_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
~~~

`Upgrade` and `Connection` are hop-by-hop headers; forward them appropriately. Do not use `proxy_set_header Connection "";` in this location when the goal is classic Upgrade header forwarding.

### 7.1. HTTP/2 frontend and WebSocket

A website can serve HTTP/2 for standard requests, yet classic HTTP/1.1 Upgrade WebSockets follow their own rules. Do not assume every HTTP/2 client can use the same classic Upgrade mechanism on a single request. HTTP/2 defines Extended CONNECT for WebSocket in supporting implementations; verify compatibility across client, Nginx, and backend before deploying.

### 7.2. Timeouts for long-lived connections

`proxy_read_timeout` is the wait interval between reads from upstream, not the maximum total lifetime of a WebSocket. If no frames or heartbeats pass within the configured period, Nginx can close the connection. Design appropriate ping/pong or heartbeats and set timeouts larger than expected idle gaps.

## 8. gRPC: HTTP/2 at the application layer

gRPC uses HTTP/2, pseudo-headers, streams, and trailers. Nginx's HTTP module supports gRPC reverse proxying via the **grpc_pass** directive rather than standard HTTP `proxy_pass` for general cases.

Example:

~~~nginx
upstream grpc_pool {
    server 10.0.3.11:50051;
    server 10.0.3.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;
    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
        grpc_set_header Host $host;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
    }
}
~~~

In this model, the client speaks HTTP/2/gRPC to Nginx and Nginx speaks gRPC/HTTP/2 to the backend. This differs from the `proxy_http_version 1.1` example.

If the gRPC backend uses TLS, use `grpcs://` and appropriate `grpc_ssl_*` directives for CA verification, name matching, and SNI. Do not mistakenly apply `proxy_ssl_verify` to a `grpc_pass` location; check the right module and version documentation.

### 8.1. Streaming RPCs and connection reuse

One HTTP/2 connection can carry many concurrent RPC streams. Streaming RPCs can live long; timeouts must match inter-frame wait expectations and SLAs. If a stream breaks, Nginx cannot automatically replay already sent and processed messages. Clients and applications need reconnect/resume semantics, offsets, or idempotency where business logic requires it.

## 9. TCP stream: preserving the connection protocol

If the backend speaks a non-HTTP TCP protocol or needs TLS passthrough, Nginx can use the **stream** module:

~~~nginx
stream {
    upstream database_pool {
        server 10.0.4.11:5432;
        server 10.0.4.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 30m;
        proxy_pass database_pool;
    }
}
~~~

Nginx picks a peer when establishing the TCP connection and forwards bytes bidirectionally. It does not parse HTTP requests, rewrite `Host` headers, rewrite URIs, or use `proxy_http_version`.

### 9.1. A TCP connection is not equivalent to an HTTP request

A single TCP connection can carry many application-protocol messages. With a database connection, one socket can carry many queries; with TLS passthrough, one connection can carry many HTTP/2 streams. A stream proxy selects a peer per **connection**, not per inner query or stream.

### 9.2. Stream timeouts differ from HTTP timeouts

In `stream`:

- **proxy_connect_timeout** limits upstream connection establishment time.
- **proxy_timeout** limits the interval between read/write operations on either side per stream module rules; it is not the absolute maximum duration of every session.

Do not drop `proxy_read_timeout` or `proxy_send_timeout` into a stream server as if it were an HTTP location. Directives with similar names/meanings belong to different module contexts.

## 10. Timeouts on each hop

Timeouts must be set per phase and data direction:

| Directive | Scope | Meaning |
| --- | --- | --- |
| **client_header_timeout** | Client → Nginx | Time waiting to read request headers |
| **client_body_timeout** | Client → Nginx | Time between body reads from client |
| **send_timeout** | Nginx → Client | Time between response write operations to client |
| **keepalive_timeout** | Client ↔ Nginx | Time to keep idle client connections open |
| **proxy_connect_timeout** | Nginx → upstream | Time to establish upstream connection |
| **proxy_send_timeout** | Nginx → upstream | Time between request write operations to upstream |
| **proxy_read_timeout** | Upstream → Nginx | Time between response read operations from upstream |
| **proxy_next_upstream_timeout** | Switching upstream peers | Time limit for peer-switching mechanism per this directive |
| **proxy_timeout** | TCP stream | Wait interval between I/O operations in a stream connection |

Timeouts such as `client_body_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` typically measure **the interval between I/O operations**, not total upload or response duration. If the backend sends one byte before the inter-read timeout expires, the connection can continue longer than the timeout value.

### 10.1. Timeouts are not end-to-end deadlines

Suppose:

~~~text
Client deadline: 3 seconds
Nginx proxy_connect_timeout: 1 second
Nginx proxy_read_timeout: 2 seconds
Backend processing: 2.5 seconds
~~~

You cannot simply add these numbers to conclude a request will certainly finish in 3 seconds. Connect, request send, backend processing, response reading, and retries can overlap or run sequentially. Client deadline is the overall cap from the client's view; Nginx timeouts mainly bound individual phases/operations. To achieve an end-to-end deadline, application layers must coordinate a time budget and cancel work appropriately.

### 10.2. Choosing timeouts by workload

- **Short APIs:** small connect timeout, read timeout based on p99 latency and SLA.
- **Large uploads:** body timeout matched to minimum acceptable client speed; account for request buffering and temporary disk space.
- **SSE/WebSocket:** need longer timeouts and heartbeats; overly short timeouts sever valid connections.
- **gRPC streaming:** timeouts must account for inter-message intervals and stream lifetime; an RPC can outlive unary APIs.
- **TCP databases:** `proxy_timeout` must match protocol heartbeats/idle policies and connection pools.

Do not raise all timeouts to hours to mask slow backends; doing so keeps hung connections occupying workers/sockets longer and delays failure detection.

## 11. Verifying real protocols via logs

Measure **both client side and backend side**, because a frontend HTTP access log does not always tell which HTTP version was used upstream.

### 11.1. Logging client protocol in Nginx

In the `http` context:

~~~nginx
log_format protocol_trace
    'client="$remote_addr" request="$request" '
    'server_protocol="$server_protocol" '
    'status=$status upstream="$upstream_addr" '
    'request_time=$request_time';

access_log /var/log/nginx/protocol-trace.log protocol_trace;
~~~

The **$server_protocol** variable reflects the request protocol Nginx received on the HTTP hop, such as `HTTP/1.1` or `HTTP/2`. It does not tell which HTTP version Nginx used to call the backend.

### 11.2. Logging protocol at the backend

If the backend is also Nginx, log:

~~~nginx
log_format backend_protocol
    'request="$request" server_protocol="$server_protocol" '
    'host="$http_host" connection="$http_connection"';

access_log /var/log/nginx/backend-protocol.log backend_protocol;
~~~

The backend logs `$server_protocol` as received. If the client sends HTTP/2 to Nginx while the backend logs **HTTP/1.1**, that proves the two hops use different HTTP versions.

### 11.3. Do not infer upstream protocol from User-Agent or headers

`User-Agent` only describes what the client claims. `X-Forwarded-Proto` typically conveys the public scheme passed by the proxy to the application, not the upstream HTTP version. To verify the real protocol, inspect backend logs, suitable debug logs, or protocol handshakes in an authorized test environment.

## 12. Lab: HTTP/2 frontend with HTTP/1.1 upstream

Lab objectives:

1. Nginx accepts HTTPS and HTTP/2 on the frontend port.
2. Nginx sends requests to the backend over HTTP/1.1.
3. Use `curl -v` and backend logs/responses to prove the two protocols differ.

This lab uses two Nginx server blocks on localhost and a self-signed certificate strictly for testing. Never move lab private keys into production.

### 12.1. Creating a lab certificate for the frontend

On a test machine with OpenSSL:

~~~bash
mkdir -p "$HOME/nginx-protocol-lab"
cd "$HOME/nginx-protocol-lab"
umask 077

openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout frontend.key \
  -out frontend.crt \
  -days 2 \
  -subj "/CN=lab.proxy.test" \
  -addext "subjectAltName=DNS:lab.proxy.test"
~~~

The self-signed certificate is trusted by curl only when explicitly passing `--cacert frontend.crt`. This is an isolated lab, not a certificate chain for a public website. `-addext` requires OpenSSL support; if an older build rejects it, supply SAN via an OpenSSL config file rather than skipping hostname verification.

### 12.2. Configuring HTTP backend and HTTPS/HTTP2 frontend

Place the blocks below inside the **http** context of your test Nginx. If the file is already included inside `http`, do not add another nested `http` block.

~~~nginx
# HTTP-only backend listening on localhost.
server {
    listen 127.0.0.1:19098;
    server_name _;
    default_type text/plain;

    location /protocol {
        return 200 "backend_server_protocol=$server_protocol\nbackend_host=$http_host\nbackend_connection=$http_connection\n";
    }
}

# Cache some idle HTTP/1.1 upstream connections.
upstream backend_http11 {
    server 127.0.0.1:19098;
    keepalive 16;
}

# HTTPS frontend capable of accepting HTTP/2.
server {
    listen 127.0.0.1:18443 ssl;
    http2 on;
    server_name lab.proxy.test;

    ssl_certificate     /etc/nginx/protocol-lab/frontend.crt;
    ssl_certificate_key /etc/nginx/protocol-lab/frontend.key;

    location /protocol {
        proxy_pass http://backend_http11;

        # Upstream protocol chosen independently.
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

If an older Nginx does not support `http2 on;`, use `listen 127.0.0.1:18443 ssl http2;` per version. Pick **only one** syntax. Place the certificate/key at the exact paths with read permissions for Nginx; ports 18443/19098 must be free.

Example installing certificates into the lab directory:

~~~bash
sudo install -d -m 0750 /etc/nginx/protocol-lab
sudo install -m 0644 frontend.crt /etc/nginx/protocol-lab/frontend.crt
sudo install -m 0600 frontend.key /etc/nginx/protocol-lab/frontend.key
~~~

### 12.3. Checking config and calling HTTP/2

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -v --http2 \
  --cacert "$HOME/nginx-protocol-lab/frontend.crt" \
  --resolve lab.proxy.test:18443:127.0.0.1 \
  https://lab.proxy.test:18443/protocol
~~~

In `curl -v` output, verify ALPN negotiated `h2` or curl reports using HTTP/2. The response body from the backend should show:

~~~text
backend_server_protocol=HTTP/1.1
backend_host=lab.proxy.test
~~~

This proves the client used HTTP/2 to Nginx while the backend received HTTP/1.1. `$http_connection` may be empty because Nginx stripped the `Connection` header when proxying; this is intentional to support upstream keepalive.

### 12.4. Comparing with an HTTP/1.1 frontend call

~~~bash
curl -v --http1.1 \
  --cacert "$HOME/nginx-protocol-lab/frontend.crt" \
  --resolve lab.proxy.test:18443:127.0.0.1 \
  https://lab.proxy.test:18443/protocol
~~~

This time the frontend uses HTTP/1.1 and the backend still reports HTTP/1.1. Compare both calls:

| Client command | Client → Nginx protocol | Backend recorded |
| --- | --- | --- |
| `curl --http2 ...` | HTTP/2 if ALPN `h2` is negotiated | HTTP/1.1 |
| `curl --http1.1 ...` | HTTP/1.1 | HTTP/1.1 |

If curl reports no HTTP/2 support, check `curl -V` to verify whether the build includes `HTTP2`. Do not treat a `curl --http2` option error as an Nginx upstream failure.

### 12.5. Reading logs on both sides

Frontend Nginx:

~~~text
server_protocol="HTTP/2.0" request="GET /protocol HTTP/2.0"
~~~

Backend:

~~~text
server_protocol="HTTP/1.1" request="GET /protocol HTTP/1.1"
~~~

Exact formatting depends on log format/version, yet the takeaway proved is that **Nginx receives a request under one HTTP version and sends a new request under a different version**.

### 12.6. Lab limitations

- The lab uses a plaintext HTTP backend on localhost; it does not verify upstream TLS.
- The self-signed frontend certificate is solely for intentional trust by curl.
- The lab does not benchmark throughput or prove HTTP/2 is always faster than HTTP/1.1.
- Upstream keepalive is a per-worker idle cache; a single curl call alone does not prove socket reuse.
- If the frontend fails to negotiate `h2`, check Nginx HTTP/2 support, `listen`/`http2` config, TLS/ALPN, and curl build before concluding.

## 13. Diagnosing errors caused by confusing the two protocol sides

| Symptom | Possible cause | Check direction |
| --- | --- | --- |
| Client uses HTTP/2, yet backend logs only HTTP/1.1 | Often a normal configuration | Check `proxy_http_version`; do not assume an error |
| Backend requires HTTP/1.1, yet Nginx sends HTTP/1.0 | `proxy_http_version` not set appropriately | Explicitly set `proxy_http_version 1.1` |
| Upstream keepalive does not reuse | HTTP/1.0, `Connection: close`, or missing upstream keepalive | Check `proxy_http_version`, `Connection` header, and keepalive pool |
| WebSocket returns 400/426 or fails to Upgrade | Missing `Upgrade`/`Connection`, wrong HTTP version, or backend unsupported | Check Upgrade request/response and location config |
| gRPC backend reports protocol error | Using HTTP `proxy_pass` instead of `grpc_pass` or mismatched HTTP/2 | Check `grpc_pass`, frontend/upstream h2, grpc module |
| HTTPS frontend succeeds, yet backend returns TLS error | Upstream TLS has different CA/SNI/hostname/protocol | Check `proxy_pass https://` and `proxy_ssl_*` |
| Nginx logs `upstream prematurely closed connection` | Backend closed socket, timeout, or protocol mismatch | Error log, upstream log, HTTP version, body framing |
| `Host` header mismatches backend virtual host | `Host` header misconfigured or unintended default | `proxy_set_header Host ...` and backend logs |
| Timeout on large upload requests | Client body timeout, upstream send timeout, or slow backend reads | Distinguish `client_body_timeout` from `proxy_send_timeout` |
| SSE/streaming responses arrive in batches | Response buffering or application-level flush/timeout | Check `proxy_buffering` and backend flushing |
| Multiple HTTP requests share one backend TCP socket in `stream` | `stream` balances per connection | Use HTTP proxy if per-request routing is required |
| HTTP/3 client yet HTTP/1.1 upstream | Two independent hops; can be normal | Check frontend ALPN and backend logs |

### 13.1. Quick inspection commands

~~~bash
# Nginx version and build options.
nginx -v
nginx -V

# Effective configuration; requires proper privileges, output can be sensitive.
sudo nginx -T

# Test frontend with HTTP/1.1.
curl -v --http1.1 https://app.example.test/health

# Test frontend with HTTP/2 if curl supports it.
curl -v --http2 https://app.example.test/health

# Check frontend TLS handshake and ALPN.
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -alpn h2,http/1.1 </dev/null
~~~

To determine the **actual upstream protocol**, use logs or an inspection endpoint on the backend. `curl --http2` only tests client → Nginx; it does not force Nginx to speak HTTP/2 to upstream.

### 13.2. TLS errors and HTTP errors are two separate layers

When `proxy_pass` uses HTTPS:

1. Nginx must connect over TCP to the backend.
2. Both sides perform a TLS handshake, negotiating version/ciphers, SNI, and certificates.
3. Once TLS succeeds, Nginx sends an HTTP request per upstream HTTP configuration.
4. The backend processes and returns an HTTP response.

An error in step 2 cannot be fixed by changing `proxy_http_version`. A backend 404 after step 4 cannot be fixed by changing `proxy_ssl_protocols`. Diagnosing the right layer avoids unnecessary security changes.

## 14. Two-hop connection configuration checklist

1. **Draw two separate connections:** client → Nginx and Nginx → upstream.
2. **Document client protocol:** HTTP/1.1, HTTP/2, or HTTP/3; is TLS/ALPN enabled?
3. **Document upstream protocol:** HTTP/1.1, HTTPS, gRPC/HTTP2, or TCP stream.
4. **Pick the right module:** `proxy_pass` in `http`, `grpc_pass` for gRPC, `proxy_pass` in `stream` for TCP.
5. **Set `proxy_http_version` explicitly** matching backend capabilities and requirements.
6. **Set `Connection` header properly:** drop hop-by-hop headers for upstream keepalive; forward `Upgrade` for classic WebSocket.
7. **Separate keepalive:** `keepalive_timeout` for clients and `keepalive` in `upstream` for idle backend connection pools.
8. **Separate TLS:** frontend `ssl_protocols`/certificates and upstream `proxy_ssl_protocols`/`proxy_ssl_*`.
9. **Separate names:** TCP destination, SNI, `proxy_ssl_name`, HTTP `Host`/`:authority`.
10. **Set per-stage timeouts:** connect, send, read, body, keepalive, stream; avoid confusing I/O timeouts with total deadlines.
11. **Account for long-lived connections:** WebSocket, SSE, gRPC streaming, and TCP sessions need heartbeats, draining, and reconnects.
12. **Log both sides:** `$server_protocol` on Nginx and backend to verify each hop's protocol.
13. **Test ALPN:** use curl/openssl versions supporting HTTP2/HTTP3.
14. **Validate config:** `nginx -t` before reload, test a request through the target virtual host/location.
15. **Monitor post-rollout:** 4xx/5xx, upstream latency, connection counts, timeouts, retries, and protocol mismatches.

## 15. Applied exercises

### Scenario A — HTTP/2 frontend, HTTP/1.1 backend

Clients use HTTP/2 and Nginx access logs record HTTP/2. Backend logs `$server_protocol=HTTP/1.1`.

**Question:** Is this necessarily an error? Which directive determines the upstream HTTP version? How do you prove client and backend use two different protocols?

### Scenario B — Backend needs keepalive

An API receives many small requests; the backend logs massive numbers of new TCP handshakes. Nginx currently uses `proxy_http_version 1.0` and `Connection: close`.

**Task:** rewrite the upstream group with `keepalive`, set HTTP/1.1, and clear the `Connection` header properly. Explain why `keepalive 32` does not cap total active connections.

### Scenario C — External TLS, internal HTTP

An HTTPS website works, yet a new policy requires encrypting Nginx → backend traffic.

**Task:** switch `proxy_pass` to HTTPS, list required `proxy_ssl_*` directives, distinguish `ssl_protocols` from `proxy_ssl_protocols`, and explain whether the frontend CA must match the upstream CA.

### Scenario D — WebSocket Upgrade

A client opens a WebSocket over HTTPS, yet the backend returns 400. Nginx already proxies normal requests successfully.

**Task:** check `proxy_http_version`, `Upgrade`, `Connection`, timeouts, and backend support. Why should you not clear the `Connection` header in a WebSocket location the way REST upstream keepalive configs do?

### Scenario E — gRPC via proxy_pass

A gRPC backend reports an HTTP/2 protocol error after Nginx forwards requests with `proxy_pass http://grpc_pool`.

**Task:** explain the difference between standard HTTP proxying and `grpc_pass`, write a proper gRPC location, and identify timeouts to evaluate for streaming RPCs.

### Scenario F — HTTP/2 multiplexing and stream proxy

A client opens 100 HTTP/2 streams on one TCP connection. An Nginx `stream` TCP proxy selects backend A.

**Question:** can a `stream` proxy distribute those 100 streams across multiple backends? Why is an HTTP-aware proxy needed to route per request/RPC?

### Scenario G — Upload timeout

A client uploads slowly; Nginx reports a client body read error before upstream receives the full request. Someone proposes increasing `proxy_read_timeout`.

**Task:** explain why this likely targets the wrong timeout direction; distinguish `client_body_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, and total deadlines.

### Scenario H — Lab verification

Perform the HTTP/2 frontend → HTTP/1.1 upstream lab. Run `curl --http2` and `--http1.1`, comparing frontend ALPN against backend `$server_protocol`.

**Task:** state what evidence confirms HTTP/2 was negotiated and what evidence confirms the backend received HTTP/1.1. Why is looking at `User-Agent` insufficient?

### Self-check questions

1. Why are client protocol and upstream protocol two independent configurations?
2. What role does Nginx play on the client hop vs. the upstream hop?
3. Which protocol does `proxy_http_version 1.1` control?
4. Does an HTTP/2 client require an HTTP/2 backend?
5. How does HTTP/2 multiplexing differ from HTTP/1.1 keepalive?
6. On which hop in a reverse proxy does HTTP/3 use QUIC/UDP?
7. How do `Host`, `:authority`, SNI, and `proxy_ssl_name` differ?
8. Why does `proxy_set_header Host` not fix certificate verification errors?
9. Which two connection groups do `keepalive_timeout` and `keepalive` in `upstream` affect?
10. Why is `keepalive 32` not a limit on total connections to the backend?
11. Which directives should be reviewed to enable upstream HTTP/1.1 keepalive?
12. Which headers must WebSocket Upgrade forward?
13. Why does gRPC require `grpc_pass` and proper HTTP/2 settings?
14. Does a `stream` TCP proxy load-balance per request or per connection?
15. Is `proxy_read_timeout` total response time or the interval between reads?
16. When should TLS passthrough be used instead of TLS termination/re-encryption?
17. Which hop's protocol does `$server_protocol` in Nginx logs report?
18. How do you check ALPN using `curl` and `openssl`?
19. Why can a single frontend HTTP/2 connection result in multiple upstream connections?
20. When a backend changes protocols, which timeouts, keepalive, and health behaviors must be rechecked?

**Conclusion:** client protocol and upstream protocol are **two separate decisions** in an Nginx reverse proxy. Clients can speak HTTP/2 or HTTP/3 while Nginx forwards requests over HTTP/1.1, HTTPS, or gRPC depending on module and configuration. Keep **HTTP version, TLS, Host/SNI, keepalive, and timeouts** clearly separated on each hop; use `proxy_http_version` for HTTP upstreams, `grpc_pass` for gRPC, `stream` for raw TCP, and logs on both Nginx and backends to verify actual protocols. Proper configuration enables efficient connection usage, backend compatibility, and accurate layer-by-layer diagnostics.

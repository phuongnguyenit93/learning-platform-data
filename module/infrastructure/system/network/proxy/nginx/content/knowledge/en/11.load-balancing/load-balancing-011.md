# Distinguishing HTTP Load Balancing from TCP Connection Load Balancing

When a service has multiple backends, Nginx can distribute traffic at **two different levels**: **HTTP requests** or **TCP connections**. At first glance, both use an upstream group, backend addresses, and algorithms like round robin or weights; yet **the unit chosen, what Nginx inspects, when backends can switch, and security boundaries** are completely different.

Imagine a browser opens one TCP connection and sends multiple HTTP requests to the same hostname. Operating at the HTTP layer, Nginx can pick a backend **for each HTTP request**. Acting solely as a TCP proxy, Nginx picks a backend **for the TCP connection**; all bytes and HTTP requests traveling over that connection stay with that same backend for the life of the session. Confusing the two models causes wrong conclusions about load ratios, session affinity, HTTP keep-alive efficiency, WebSocket/gRPC behavior, TLS, and retry safety.

This lesson belongs to the **Load Balancing** chapter in the **NETWORK_PROXY_NGINX** module. Learners will distinguish Nginx's **http** and **stream** contexts, configure illustrative examples, predict behavior with multiple requests on one connection, and select the right architecture for web servers, reverse proxies, upstreams, TLS/HTTPS, caching, logging, access limits, and backend protocols.

## 1. Distinguishing the two load-balancing units

### 1.1. HTTP load balancing: every request is an opportunity to select a backend

In the **http** context, Nginx understands HTTP structure: request line, method, URI, headers, status, and location rules. For each HTTP request needing proxying, it selects an upstream peer using the configured algorithm. Without affinity constraints or special conditions, two consecutive requests over **the same client → Nginx TCP connection** can still go to **two different backends**.

~~~mermaid
flowchart LR
    C["Client<br/>one TCP keep-alive connection"] --> N["Nginx http<br/>reads each HTTP request"]
    N -->|"GET /api/a"| A["Backend A"]
    N -->|"GET /api/b"| B["Backend B"]
    N -->|"POST /api/c"| D["Backend C"]
~~~

Conceptual example:

~~~text
Client -- TCP connection #1 --> Nginx HTTP
    Request 1: GET /api/items       -> Backend A
    Request 2: GET /api/orders      -> Backend B
    Request 3: POST /api/orders     -> Backend A
~~~

Do not treat the A–B–A sequence as a strict guarantee of the algorithm: multiple workers, concurrent connections, caches, peer failures, or retries can change outcomes. The key point is that **HTTP load balancing does not necessarily pin a client TCP connection to a single backend**.

### 1.2. TCP connection load balancing: every session is an opportunity to select a backend

In the **stream** context, Nginx operates on byte streams at the TCP layer. Typically, when a client opens **one TCP connection** to Nginx, Nginx picks **one upstream peer** and relays bytes bidirectionally between the two sockets without parsing HTTP requests inside the stream.

~~~mermaid
flowchart LR
    C["Client<br/>TCP connection #1"] --> S["Nginx stream<br/>picks peer on connect"]
    S --> A["Backend A<br/>holds entire session"]
    C2["Client<br/>TCP connection #2"] --> S
    S --> B["Backend B<br/>separate session"]
~~~

Example of one TCP connection carrying multiple HTTP/1.1 requests:

~~~text
Client -- TCP connection #1 --> Nginx stream --> Backend A
    Request 1: GET /api/items       -> Backend A
    Request 2: GET /api/orders      -> Backend A
    Request 3: POST /api/orders     -> Backend A

Client -- TCP connection #2 --> Nginx stream --> Backend B
    Request 4: GET /api/items       -> Backend B
~~~

Here, Nginx stream has no knowledge of the first three requests' paths. It simply forwards connection #1's bytes to backend A. A **new connection** can land on another backend per round robin or weights.

### 1.3. Quick comparison table

| Criterion | HTTP load balancing | TCP connection load balancing |
| --- | --- | --- |
| Nginx context | **http { ... }** | **stream { ... }** |
| Typical selection unit | **One proxied HTTP request** | **One TCP connection** |
| Understands HTTP method, path, headers? | Yes | No, for pure TCP proxying |
| Uses `server_name` and `location` by Host/URI? | Yes | No HTTP `location` inside `stream` |
| Can switch requests on the same client TCP connection to other peers? | Yes, between HTTP requests | No, within an active proxied TCP session |
| Can rewrite/inspect URIs, headers, cookies? | Yes, via HTTP directives | No when merely forwarding TCP bytes |
| Typical TLS handling | Can terminate TLS and parse HTTP | Can pass TLS through intact or terminate TLS at stream layer |
| Traffic metric unit | Requests sent upstream | Upstream connections established |
| Typical use cases | Websites, REST APIs, reverse proxies, caching | Arbitrary TCP, TLS passthrough, non-HTTP protocols |

**Both can use `upstream` and `weight`**, yet upstreams are defined **in separate contexts**. Never define an upstream in `http` and assume `stream` shares it automatically.

## 2. HTTP and TCP are not two names for the same algorithm

Round robin, weighted round robin, and least connections are **peer selection algorithms**. HTTP and TCP are **the semantic layers of traffic** Nginx handles.

There are two independent questions:

1. **When do we choose?** Per HTTP request or per TCP connection?
2. **By what rule do we choose?** Round robin, weight, least connections, hash...?

Example:

~~~text
Nginx HTTP:
    request 1 -> peer A
    request 2 -> peer B
    request 3 -> peer A

Nginx stream TCP:
    connection 1 -> peer A
    connection 2 -> peer B
    connection 3 -> peer A
~~~

With weight 3:1 between A and B, assuming all peers are eligible and no other factors interfere, nominal ratios are:

~~~text
HTTP:  ~75% of proxied requests to A; 25% to B.
TCP:   ~75% of new connections to A; 25% to B.
~~~

**75% of connections does not mean 75% of requests or 75% of bandwidth.** One TCP connection might send a few bytes and close, while another stays open for hours carrying millions of messages. Hence, identical weights can yield drastically different real loads between HTTP and TCP.

### 2.1. Quantitative example

Suppose a TCP proxy uses weight A:B=1:1 and receives two connections:

| Connection | Selected backend | HTTP requests inside | Total data |
| --- | --- | ---: | ---: |
| TCP #1 | A | 100 | 20 MiB |
| TCP #2 | B | 1 | 100 KiB |

By **connection count**: A and B each get 50%. By **actual HTTP requests**: A gets 100/101 (~99%), B gets 1/101. By **bytes**, the skew differs again. Connection-level balancing has no visibility to redistribute the 99 HTTP requests riding inside connection #1.

With HTTP proxying, Nginx picks per request—yet if requests vary greatly in cost, **splitting request counts evenly still does not guarantee equal CPU or latency**.

## 3. Two Nginx modules: http and stream

Nginx separates these into two top-level configuration blocks:

~~~nginx
# Top-level structure example; do not nest http inside stream.
events {
    worker_connections 1024;
}

http {
    upstream web_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18081;
        location / {
            proxy_pass http://web_pool;
        }
    }
}

stream {
    upstream tcp_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18082;
        proxy_pass tcp_pool;
    }
}
~~~

This example highlights syntax differences:

- **http upstream** sits inside `http`; HTTP servers contain **location** and **proxy_pass http://web_pool**.
- **stream upstream** sits inside `stream`; TCP servers place **proxy_pass tcp_pool** directly in the **stream server**, with no HTTP locations.
- Both upstreams have distinct names (**web_pool** and **tcp_pool**) and belong to separate config scopes even when pointing to the same backend IPs/ports.
- Inside `stream`, Nginx cannot inspect **/api**, **Host**, or **Content-Type** to pick backends via HTTP rules.

**Installation note:** **ngx_stream_module** may be a dynamic module or omitted from minimal packages. To use `stream`, Nginx must have the module built/installed and loaded properly. Check build flags with **nginx -V**, inspect loaded configs via **nginx -T**, and validate with **nginx -t**. Never place `stream` inside `http` or assume every build supports `stream` without checking.

### 3.1. Why can't stream route /api paths?

HTTP runs atop TCP, so the HTTP/1.1 request line and headers sit inside the byte stream—and under HTTPS, those bytes are **encrypted**. A stream proxy does not run an HTTP parser to extract URIs and locations. Nor does it rewrite **/api** or inject **X-Forwarded-For** headers. Those capabilities require an HTTP reverse proxy or an application-layer system.

If your goal is routing **/api/** to an API pool and **/static/** to a static pool by path, pick HTTP proxying (or an equivalent L7 tier). If you must forward untouched TLS/TCP to servers without the proxy inspecting HTTP requests, `stream` fits better.

## 4. Configuring HTTP load balancing for websites and APIs

HTTP example using weighted round robin between two backends sharing an API contract:

~~~nginx
# Placed inside Nginx's http context.
upstream http_api_pool {
    server 10.0.1.11:8080 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 weight=1 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api.key;

    location ^~ /api/ {
        proxy_pass http://http_api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Forwarded "";
        proxy_set_header Connection "";
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
~~~

This depicts **Nginx terminating HTTPS directly at the edge** with no proxy ahead of it; behind a CDN/LB, adjust client IP and public scheme handling per trust boundaries. Certificates and backend IPs are illustrative only—do not copy verbatim to production.

**Explanation:**

1. TLS terminates at **listen 443 ssl**, allowing Nginx to read HTTP Host and URI.
2. **location ^~ /api/** decides which pool serves API requests.
3. **proxy_pass http://http_api_pool** selects the HTTP upstream and preserves the URI (without rewrites) because no trailing URI is specified.
4. **server weight=3/1** tunes **HTTP request** selection toward ~75%/25% under normal conditions.
5. **keepalive 16** manages the pool of idle upstream sockets; it does not turn round robin into per-client affinity.
6. Backends must still enforce auth, authorization, and identical API contracts across all instances.

### 4.1. What can Nginx HTTP do that TCP stream cannot?

Inside **http**, you can configure rules per URI:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location ^~ /api/ {
        proxy_pass http://http_api_pool;
    }

    location /static/ {
        root /srv/www;
        expires 1h;
    }
}
~~~

Beyond path-based routing, HTTP features include **proxy_cache**, **client_max_body_size**, header manipulation/validation, per-location auth, **limit_req**, request/response buffering, rewrites, and HTTP status logging. None of these exist automatically when declaring a TCP stream.

Importantly, per-request HTTP distribution does not create session consistency by itself. If backends store sessions only in RAM, sequential requests can hit different states; use a shared session store or affinity where required.

## 5. Configuring TCP connection load balancing for a service

TCP stream example using weighted round robin. It does not assume payload bytes are HTTP:

~~~nginx
# Placed inside Nginx's stream context, not http.
upstream tcp_service_pool {
    server 10.0.2.11:9000 weight=3 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:9000 weight=1 max_fails=2 fail_timeout=10s;
}

server {
    listen 9000;
    proxy_connect_timeout 3s;
    proxy_timeout 60s;
    proxy_pass tcp_service_pool;
}
~~~

Nginx picks a peer when a client TCP connection needs proxying and then forwards bytes both ways. Stream's **proxy_timeout** caps inactivity between read/write operations on those connections—**not a fixed maximum total session duration**.

With an arbitrary TCP backend, never assume it speaks HTTP 200 or accepts HTTP requests. Test with clients/tools **matching that service's protocol**. For instance, if the upstream is a TCP database, use its database driver or protocol check rather than HTTP `curl`.

### 5.1. Nginx stream does not understand HTTP Host or URI

Things pure TCP stream **cannot do**:

- Route **GET /api/orders** differently from **GET /static/app.js**.
- Insert **X-Forwarded-Proto** or **X-Request-ID** headers into an HTTP request.
- Return custom HTTP 302/404 responses per URI location.
- Enable HTTP **proxy_cache** or limit body sizes with **client_max_body_size**.
- Split two HTTP requests inside one TCP connection across two different peers.

Conversely, `stream` can proxy **non-HTTP TCP protocols** that Nginx's HTTP module cannot parse. That is why you distinguish **processing semantics** instead of thinking of stream as a “faster HTTP proxy.”

### 5.2. One long-lived connection can skew load

Suppose backend A accepts a multi-hour data-sync TCP connection while B handles short connections. Even if round robin spreads **new connections** evenly, B may stay idle while A consumes heavy resources. For long-lived workloads, monitor **active connections, bytes/second, session duration, CPU, and memory**, not just connection accept counts.

## 6. How HTTP keep-alive and HTTP/2 create overlooked differences

### 6.1. HTTP/1.1 keep-alive: many requests on one TCP connection

A browser or HTTP client can hold one TCP connection to Nginx and send sequential HTTP/1.1 requests. An HTTP load balancer inspects each request and can pick different backends. A TCP load balancer sees only one connection and pins it to the peer picked at setup.

| Requests on the same client TCP connection | Nginx HTTP | Nginx TCP stream |
| --- | --- | --- |
| GET /a | Can pick A | Picks A on connect |
| GET /b | Can pick B | Still A |
| GET /c | Can pick A or C | Still A |

HTTP backend ordering depends on the algorithm and runtime state; the table illustrates capability rather than promising request two always hits B.

### 6.2. HTTP/2: multiple HTTP streams over one connection

With HTTP/2, a client multiplexes **many concurrent HTTP streams** over one TCP/TLS connection. When Nginx **terminates HTTP/2** at the HTTP layer, it can parse and distribute individual HTTP requests/streams across backends per proxy rules. When Nginx performs **TCP/TLS passthrough**, the entire encrypted HTTP/2 connection goes to **one peer**; Nginx stream cannot read individual HTTP/2 streams.

~~~mermaid
flowchart TD
    H["Client<br/>1 TCP + TLS, many HTTP/2 streams"] --> D{"Proxy mode"}
    D -->|"Nginx HTTP terminates TLS/HTTP2"| L["Reads requests per stream"]
    L --> A["Request #1 -> Backend A"]
    L --> B["Request #2 -> Backend B"]
    D -->|"Nginx TCP passthrough"| T["Keeps one TCP/TLS connection"]
    T --> C["All HTTP/2 streams -> Backend C"]
~~~

This matters especially when clients or service meshes reuse long-lived connections. Even with weight=1:1 in Nginx stream, **one HTTP/2 connection carrying thousands of requests** hits only one backend.

### 6.3. Upstream keepalive is a separate leg

There are **two distinct legs**:

~~~text
Client <--- first connection ---> Nginx <--- second connection ---> Backend
~~~

HTTP keep-alive between **client and Nginx** reuses the client-side socket. Upstream keepalive between **Nginx and backend** reuses server-side sockets. They are not pinned 1:1; Nginx can accept many requests on one client connection and dispatch them across multiple upstream connections. Never assume configuring **keepalive** inside `upstream` forces Nginx HTTP to pin all requests from one client to one peer.

## 7. TLS termination, TLS passthrough, and SNI

TLS is a major architectural divider between HTTP and TCP load balancing.

### 7.1. Nginx HTTP terminates TLS and sees Host and URI

~~~text
Client --HTTPS--> Nginx HTTP (decrypts TLS) --HTTP/HTTPS--> Backend
                         |
                         +-- reads Host, path, headers, method
                         +-- picks location /api/, /static/, ...
                         +-- applies cache, limits, auth, logging
~~~

Only when Nginx holds TLS certificates and handles HTTP at the edge can it perform path-based routing for HTTPS. The Nginx-to-backend hop can use internal HTTP or HTTPS per security needs. Terminating TLS at Nginx does not automatically encrypt internal traffic.

### 7.2. Nginx stream passes TLS through untouched (passthrough)

~~~text
Client --encrypted TLS--> Nginx stream --still encrypted TLS--> Backend
                       (does not decrypt HTTP payload)
~~~

Here, **certificates and TLS termination** live on the backends. Nginx stream forwards TCP/TLS bytes to a backend without decrypting HTTP paths or headers, so HTTP locations cannot split traffic by **/api/**.

Conceptual TCP passthrough configuration:

~~~nginx
# Inside stream { ... }.
upstream tls_backends {
    server 10.0.2.11:443;
    server 10.0.2.12:443;
}

server {
    listen 443;
    proxy_pass tls_backends;
}
~~~

**Do not use `listen 443 ssl`** in this passthrough example: a stream server with **listen ... ssl** terminates TLS at Nginx, which is a different model. In pure passthrough, Nginx needs no website certificate, while backends must present valid certificates matching the client's requested domain.

### 7.3. ssl_preread can inspect SNI, yet cannot read HTTP paths

In certain setups, Nginx stream uses **ngx_stream_ssl_preread_module** to peek at **TLS ClientHello** metadata **without terminating TLS**. For instance, reading the **SNI** hostname to route the **TCP connection** to an appropriate backend pool.

~~~nginx
# Blocks below sit inside stream { ... }.
# Requires stream_ssl_preread module installed/loaded.
map $ssl_preread_server_name $tcp_target {
    app.example.test app_tls_pool;
    api.example.test api_tls_pool;
    default          default_tls_pool;
}

upstream app_tls_pool {
    server 10.0.2.11:443;
}
upstream api_tls_pool {
    server 10.0.2.12:443;
}
upstream default_tls_pool {
    server 10.0.2.13:443;
}

server {
    listen 443;
    ssl_preread on;
    proxy_pass $tcp_target;
}
~~~

This illustrates selecting a **pool by SNI name**, not picking backends by HTTP **Host** or **URI path**. Everything after ClientHello still passes as an opaque TLS stream to the selected peer. Some clients omit SNI; and with **Encrypted ClientHello (ECH)**, the inner routing SNI may be hidden or reflect only an outer name. Always design a default branch, proper backend certificates, and compatibility tests.

**SNI is not proof of domain authorization either.** Clients can send arbitrary SNI values, so combine routing rules with network policies and proper TLS validation where TLS terminates.

### 7.4. Stream can still terminate TLS

Do not claim every stream configuration must do passthrough. With the stream SSL module supported, Nginx can **terminate TLS at the stream layer** and forward plaintext TCP upstream, or speak TLS toward backends. Even after terminating TLS in `stream`, a TCP proxy **does not magically become an HTTP reverse proxy with locations, caching, or header rewriting**. For HTTP semantics, use the HTTP context or an equivalent L7 layer.

## 8. WebSockets, SSE, and gRPC: choosing the balancing level by protocol

| Workload | What does HTTP proxy usually do? | What does TCP stream proxy usually do? | Key operational point |
| --- | --- | --- | --- |
| REST API GET/POST | Picks per HTTP request; can route by path | Picks per TCP connection | REST usually fits L7 if URI/headers matter |
| WebSocket | Handles HTTP Upgrade then tunnels bidirectionally to selected peer | Picks peer for the TCP connection carrying handshake + frames | Long-lived WebSockets do not auto-rebalance |
| Server-Sent Events (SSE) | One long-open HTTP response; check response buffering | Relays bytes of one connection to a peer | Many long SSEs require monitoring active sessions |
| gRPC over HTTP/2 | Proxies gRPC with **grpc_pass** and service routing | TLS/TCP passthrough pins entire HTTP/2 connection to one peer | One HTTP/2 connection carries many RPC streams |
| Proprietary TCP database | Nginx http cannot parse DB protocols | TCP stream forwards connections | Set appropriate timeouts and failover |
| Non-HTTP TLS service | HTTP proxy usually unsuitable | Stream can pass through or terminate TLS per config | Handle SNI/PROXY protocol/trust separately |

### 8.1. WebSockets over HTTP are not “re-balanced per message”

WebSockets start with an HTTP Upgrade request; the HTTP reverse proxy picks a backend **when establishing the upgraded connection**. Once upgraded, WebSocket frames flow over that connection to the chosen backend. Nginx **does not re-select a backend for each WebSocket message**.

Basic HTTP Upgrade config example:

~~~nginx
# Inside http { ... }.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_pool {
    server 10.0.2.21:8080;
    server 10.0.2.22:8080;
}

server {
    listen 80;
    server_name ws.example.test;

    location /ws/ {
        proxy_pass http://ws_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
~~~

With tens of thousands of long-lived WebSockets, track **active connection skew** per instance, not just HTTP Upgrade request rates. Configure heartbeats/pings so timeouts do not drop healthy connections.

### 8.2. gRPC and HTTP/2 cannot be extrapolated from HTTP/1.1 examples

gRPC runs over HTTP/2 and uses **grpc_pass** in Nginx's HTTP module under matching protocol rules. When Nginx acts as an L7 gRPC proxy, each RPC maps to an HTTP/2 stream and upstream selection occurs at the proxied application layer; streaming RPCs can still remain open long-term.

If Nginx uses stream TLS passthrough in front of gRPC backends, an entire HTTP/2 connection lands on **one** peer. That causes severe load skew when a client opens few TCP connections yet sends thousands of RPCs.

Do not copy **proxy_pass**, **proxy_set_header**, and REST timeouts blindly to gRPC; consult the **grpc_*** directives and test with a gRPC client.

## 9. Session continuity, sticky routing, and backend state

TCP stream picks one peer per connection; technically, every byte on **that connection** reaches the same backend. However, that **is not user session affinity across multiple connections**:

- A user can close a TCP connection and open a new one; round robin may pick another backend.
- Browsers often open **multiple concurrent TCP connections** that can land on different peers.
- Mobile clients reconnect after network switches and can hit another peer.
- Multiple users behind NAT share an IP yet do not share sessions.

At HTTP, preserve sessions via a **shared session store**, tokens verifiable across all backends, or intentional affinity. At TCP, stateful connection-bound apps need reconnect, state recovery, or data replication when peers fail.

**Keeping the same peer while alive** does not mean **durable transaction handling**. For database protocols or message streams, if a peer dies mid-stream, Nginx cannot salvage a half-finished transaction by sending remaining bytes to another peer.

## 10. How do health checks, errors, and retries differ?

### 10.1. HTTP proxy has request-level error semantics

In `http`, Nginx detects connection errors, timeouts, or specific HTTP upstream responses. Directives like **proxy_next_upstream** govern when another peer can be tried:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_next_upstream error timeout;
        proxy_next_upstream_tries 2;
    }
}
~~~

Nginx can retry only when protocol state and response/body transmission allow. It cannot switch backends after sending response bytes to the client. Non-idempotent requests like order-creation POSTs must be protected against duplicate execution; never enable `non_idempotent` retries carelessly. **`proxy_request_buffering off`** also restricts retry capability once request body streaming begins.

### 10.2. TCP proxy can only try another peer before session establishment

In `stream`, **proxy_next_upstream** also exists with different semantics: it governs trying another server when **establishing a connection** to the prior peer fails:

~~~nginx
upstream tcp_pool {
    server 10.0.2.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:9000 max_fails=2 fail_timeout=10s;
}

server {
    listen 9000;
    proxy_connect_timeout 3s;
    proxy_next_upstream on;
    proxy_next_upstream_tries 2;
    proxy_pass tcp_pool;
}
~~~

Once connected and exchanging bytes in a TCP session, if the backend drops the connection, **Nginx cannot splice the mid-stream byte flow onto another peer at the exact offset**. The new backend lacks the prior TCP/transaction state. Clients/apps must implement reconnect, retry, and state recovery.

### 10.3. Passive health and limits of inference

In typical Nginx Open Source deployments, **max_fails** and **fail_timeout** mark peers temporarily unavailable based on **observed communication failures**. They do not promise Nginx actively probed an app health endpoint and verified DB or business health.

| Incident | HTTP load balancing | TCP connection load balancing |
| --- | --- | --- |
| Backend refuses TCP connection | Can try another peer if eligible | Can try another peer before session starts |
| Backend returns HTTP 500 | Nginx HTTP sees status; retry per policy | Stream cannot read inner HTTP status |
| Backend connects yet business API fails | Can inspect HTTP status/logs; needs app health checks | TCP connect success does not prove app health |
| Backend drops mid-transfer | Cannot replay already-sent client bytes | Cannot migrate active session to a new peer |
| Side-effecting POST/transaction | Needs idempotency/retry policy | Needs app/client transaction recovery |

Active health checks depend on Nginx version, modules, or edition. Never assume your running build supports active health checks simply because an online snippet uses similar syntax.

## 11. Client IP, PROXY protocol, and trust boundaries

In HTTP reverse proxying, Nginx can forward metadata via headers:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Forwarded "";
}
~~~

This assumes **Nginx is the edge proxy receiving requests directly**; behind a CDN/load balancer, restore client IP from trusted proxies first. **X-Forwarded-For/X-Real-IP** are HTTP data—never proof of identity if backends accept direct client calls or trust unvalidated headers.

### 11.1. Stream cannot inject X-Forwarded-For into TCP payloads

In TCP stream, Nginx does not parse HTTP headers and therefore cannot use HTTP's **proxy_set_header** to insert X-Forwarded-For. TCP backends normally see **Nginx** as the peer IP. If backends need the original client IP, a common option is **PROXY protocol** sent on new upstream connections.

~~~nginx
# Placed inside stream { ... }.
upstream tcp_pool {
    server 10.0.2.11:9000;
    server 10.0.2.12:9000;
}

server {
    listen 9000;
    proxy_pass tcp_pool;
    proxy_protocol on;
}
~~~

**proxy_protocol on** in a stream proxy instructs Nginx to prepend a **PROXY protocol header** before application payload bytes. **Backends must support and enable PROXY protocol** on that port. If a backend expects raw HTTP or another protocol without PROXY protocol, those initial bytes are misparsed and connections fail.

PROXY protocol is **not X-Forwarded-For** and not an HTTP header. Strictly control who can send PROXY protocol to backends; if anyone can connect directly and send a forged header, PROXY protocol IPs can be spoofed too.

### 11.2. When Nginx receives PROXY protocol from an upstream proxy

An Nginx stream server behind a load balancer can configure a listener expecting PROXY protocol from the LB:

~~~nginx
# Use ONLY when the LB genuinely sends PROXY protocol.
server {
    listen 9001 proxy_protocol;
    proxy_pass tcp_pool;
}
~~~

Such a listener is not a general TCP endpoint for arbitrary clients: clients sending raw payloads without a PROXY header are rejected or misparsed. Restrict allowed sources via firewalls/network policies, match protocol versions, and verify the proxy chain. **Receiving PROXY protocol** and **sending PROXY protocol upstream** are independent directions.

## 12. Rate limiting, buffering, and caching at each layer

### 12.1. HTTP-layer policies

As an HTTP reverse proxy, Nginx can:

- Use **limit_req** to rate-limit HTTP requests by key.
- Use **client_max_body_size** and **proxy_request_buffering** to control upload bodies.
- Use **proxy_buffering** and **proxy_cache** for eligible responses.
- Block methods or paths by **location**, inspecting headers/cookies.
- Read upstream HTTP statuses to analyze business and operational errors.

### 12.2. Stream-layer policies

In `stream`, Nginx provides controls for **connection counts**, **byte rates**, timeouts, or session limits per module/config; these are not equivalent to understanding HTTP requests. For example, capping concurrent TCP connections per IP does not become an **HTTP requests/second** cap, because one keep-alive socket carries many requests.

Key inequalities:

~~~text
HTTP request rate (requests/s) ≠ TCP connection rate (connections/s)
HTTP request concurrency    ≠ Open TCP connection count
Requests per backend        ≠ Total bytes received per backend
~~~

For WebSockets or TCP databases, **connection limits** can matter greatly. For REST APIs, **request or account rate limits** fit better. Never use an L4 mechanism to replace L7 security or business quotas at backends.

## 13. Lab comparing both proxy paths to the same HTTP backends

This lab **observes the unit of distribution** using two mock backends echoing their identity. Two Nginx ports target **the exact same two HTTP backends**, one via **HTTP proxy** and one via **TCP stream**:

~~~text
Client -> 127.0.0.1:18081 -> Nginx HTTP   -> backend A/B
Client -> 127.0.0.1:18082 -> Nginx stream -> backend A/B

Backend A: 127.0.0.1:19081
Backend B: 127.0.0.1:19082
~~~

The lab backends speak HTTP purely for easy testing with `curl`. **Putting HTTP behind `stream` does not turn `stream` into an HTTP proxy**: Nginx stream still relays HTTP bytes like any opaque TCP payload.

### 13.1. Lab configuration in both contexts

Assume Nginx has the stream module and loads a **top-level context** file allowing both **http** and **stream** blocks. If your config file is included **inside `http`**, do not paste the combined `http`/`stream` example directly inside it—place each piece in its matching top-level context.

~~~nginx
# These blocks sit at the top level of the example config file.
# events is configured separately in Nginx's main config.

http {
    # Simulated Backend A.
    server {
        listen 127.0.0.1:19081;
        server_name _;
        default_type text/plain;

        location / {
            return 200 "backend=A path=$request_uri\n";
        }
    }

    # Simulated Backend B.
    server {
        listen 127.0.0.1:19082;
        server_name _;
        default_type text/plain;

        location / {
            return 200 "backend=B path=$request_uri\n";
        }
    }

    upstream http_demo_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18081;
        server_name _;

        location / {
            proxy_pass http://http_demo_pool;
            proxy_set_header Host $host;
        }
    }
}

stream {
    upstream stream_demo_pool {
        server 127.0.0.1:19081;
        server 127.0.0.1:19082;
    }

    server {
        listen 127.0.0.1:18082;
        proxy_pass stream_demo_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
~~~

**Avoid duplicate `http`/`events` blocks on real hosts.** Nginx normally defines `events` and `http` in the main config. To merge into an existing setup, put the HTTP backends/proxy inside the existing `http` block and `stream` at top-level after confirming the stream module is loaded. Do not alter unrelated exercise files if permissions or modules are missing.

### 13.2. Verifying backends and single requests

Once placed in proper context with free localhost ports:

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -sS http://127.0.0.1:19081/identify
curl -sS http://127.0.0.1:19082/identify

curl -i http://127.0.0.1:18081/identify
curl -i http://127.0.0.1:18082/identify
~~~

The two mock backends return **backend=A** and **backend=B** respectively. Both proxy ports 18081 and 18082 return HTTP responses from backends; the main difference is **the unit being balanced**, not whether `curl` can read the response.

### 13.3. Multiple HTTP requests on **one** TCP connection

This is the key experiment:

~~~bash
# Use one curl process for two URLs with the same origin over HTTP/1.1.
curl -v --http1.1 \
  http://127.0.0.1:18081/a \
  http://127.0.0.1:18081/b

curl -v --http1.1 \
  http://127.0.0.1:18082/a \
  http://127.0.0.1:18082/b
~~~

Inspect **`-v`** output to confirm `curl` **actually reused the same TCP connection** between `/a` and `/b`. `curl` may reopen a connection if the server closes it or for other reasons; **if connection reuse did not happen, that run does not prove the difference**.

When a TCP connection is successfully reused:

| Test port | Nginx chooses peer per | Responses for `/a` and `/b` can come from |
| --- | --- | --- |
| 18081 (HTTP) | Individual HTTP request | A then B, or any sequence per HTTP upstream state |
| 18082 (TCP stream) | Same TCP connection | **Same backend**, A/A or B/B |

HTTP proxy **can** pick two different backends; it does not promise strictly A/B if multiple workers or concurrent requests alter state. TCP stream is deterministic here: **when both requests travel over the same established connection, they go to that connection's peer**.

### 13.4. Multiple separate connections

~~~bash
for i in $(seq 1 20); do
    curl -sS -H 'Connection: close' \
      http://127.0.0.1:18082/identify
done
~~~

Each `curl` invocation is a separate process opening a fresh TCP connection to the stream proxy. With round robin and two healthy backends, connection selections trend toward **1:1**. With weight A:B=3:1 in the stream upstream, expect ~**75% of new connections** to hit A—not necessarily 75% of HTTP requests if connections carry differing request counts.

### 13.5. Lab limitations

- Backends A/B live in the same Nginx process/host for easy visibility, not simulating separate machine capacities.
- Observed results depend on worker count, keepalive state, how `curl` reuses connections, and background requests.
- The lab uses plaintext HTTP over stream to inspect payloads; HTTPS passthrough needs real backend TLS, certificates, and distinct SNI.
- This is not a throughput benchmark; never infer stream is always faster than HTTP from `curl` timings.

## 14. Logging: counting HTTP requests differs from counting TCP sessions

### 14.1. Access log in http

Example placed **inside the `http` context**:

~~~nginx
log_format http_lb
    'req="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time="$upstream_response_time"';

access_log /var/log/nginx/http-lb.log http_lb;
~~~

Normally, one HTTP request emits one access log record upon completion. **`$upstream_addr`** can list multiple peers on retries. When measuring HTTP load balancing, clarify whether you are counting **client HTTP requests**, **upstream attempts**, or **successful responses**.

### 14.2. Access log in stream

Example placed **inside the `stream` context** when the stream log module is available:

~~~nginx
log_format tcp_lb
    'peer="$remote_addr:$remote_port" '
    'upstream="$upstream_addr" '
    'session_time=$session_time '
    'bytes_received=$bytes_received bytes_sent=$bytes_sent';

access_log /var/log/nginx/tcp-lb.log tcp_lb;
~~~

Stream logs record **sessions/connections**, with no HTTP URI, method, or inner status from TCP/TLS payloads. **`$bytes_received`** and **`$bytes_sent`** track bytes received/sent on the client connection at the stream layer per module semantics, differing from HTTP's **`$request_length`**.

For TCP services, monitor:

- **New sessions/second** and **concurrent sessions** per upstream.
- **Session duration** and premature disconnects.
- **Byte throughput** in/out per peer.
- **Failed upstream connects** and timeouts.
- Actual backend **CPU, memory, and network I/O**.

**Never directly compare** line counts between `http-lb.log` and `tcp-lb.log` to claim one algorithm balances better: their denominators are completely different.

## 15. Security and deployment limits

### 15.1. TLS passthrough keeps HTTP payloads opaque to Nginx

When Nginx stream forwards untouched TLS:

- Nginx sees no HTTP headers/paths/bodies to enforce L7 URI checks.
- TLS certificates are validated where clients terminate TLS against backends, not inspected by Nginx while relaying bytes.
- HTTP security controls (request WAF, path auth, caching policies) must live on backends or another L7 tier.
- If backends are directly reachable over another network, policies at Nginx can be bypassed; enforce strict network policies.

### 15.2. PROXY protocol and forwarded headers require trusted sources

Both PROXY protocol and X-Forwarded-For can be forged by untrusted senders. Any listener or backend trusting client IP metadata must restrict allowed source peers and verify which proxies may generate it. Never use client-supplied IPs for identity, authorization, or billing limits.

### 15.3. Load balancing does not solve sessions or transactions

Neither HTTP nor TCP load balancing guarantees backends share identical data or state. Session stores, database transactions, idempotency, API versions, and rollback plans must be engineered separately.

### 15.4. Connection limits do not replace request limits

To block >100 requests/second per user, capping at 10 TCP connections/IP fails if a client pipelines/multiplexes requests over one socket. Conversely, to block excessive TCP sessions from a source, URI-based HTTP rate limiting does not describe a pure TCP service properly.

## 16. Choosing HTTP or TCP for a specific system

| Requirement | Better fit | Why |
| --- | --- | --- |
| Route **/api/** and **/static/** to separate pools | **HTTP** | Requires reading URI and locations |
| Modify or enforce `Host`, `X-Forwarded-Proto` headers | **HTTP** | Requires understanding HTTP requests |
| Cache GET API responses by policy | **HTTP** | Needs HTTP caching semantics |
| Load-balance a non-HTTP TCP protocol | **TCP stream** | Relays bytes without an HTTP parser |
| Pass TLS through to backends holding certs | **TCP stream** | Avoids terminating TLS at Nginx |
| Pick TLS pool by SNI without decrypting HTTP | **TCP stream + `ssl_preread`** (if supported) | SNI lives in handshake, not URI |
| Balance individual requests over long HTTP/2 connections | **HTTP/gRPC-aware proxy** | Needs visibility into HTTP/2 streams/RPCs |
| Stateful database connection keeping session state | **TCP stream**, plus reconnect design | Picks peer per TCP session |
| Rate-limit HTTP requests/sec per route | **HTTP** | Has URI/request visibility |
| Observe status/latency of each HTTP request | **HTTP** | Has HTTP metadata |
| Observe TCP connection counts, bytes, session duration | **TCP stream** | Logs per connection |

In practice, you can **stack both layers**: a TCP passthrough tier routing TLS clusters by SNI, followed by an HTTP tier behind it terminating TLS and routing requests by path. That architecture must explicitly solve **client IP propagation, PROXY protocol, TLS, timeouts, health checks, logging, and hop count**, not merely chain two `proxy_pass` blocks.

### 16.1. Decision flow

~~~mermaid
flowchart TD
    A["App needs load balancing"] --> B{"Must Nginx inspect HTTP path/headers?"}
    B -->|"Yes"| H["Prefer HTTP reverse proxy"]
    B -->|"No"| C{"Need TLS passthrough<br/>or custom TCP protocol?"}
    C -->|"Yes"| T["Consider stream TCP proxy"]
    C -->|"No"| D{"Need per-request balancing<br/>over keep-alive/HTTP2?"}
    D -->|"Yes"| H
    D -->|"No"| E["Re-evaluate connection patterns,<br/>security, and backends"]
    H --> V["Measure request rate, latency,<br/>HTTP status, and upstreams"]
    T --> W["Measure connection rate, active sessions,<br/>bytes, and session duration"]
~~~

## 17. Common incidents and how to recognize them

| Symptom | Possible reason | Check steps |
| --- | --- | --- |
| Stream weighted 1:1 yet A gets most HTTP requests | One keep-alive/HTTP2 connection carries many requests | Count TCP sessions vs. HTTP requests on backends |
| Nginx stream fails to route `/api/` | Stream does not parse HTTP URIs | Move path routing to HTTP proxy |
| HTTPS backend throws cert error through stream passthrough | Backend serves wrong cert hostname or lacks TLS config | Check SNI and backend certificates |
| Adding PROXY protocol breaks backend immediately on connect | Backend does not support PROXY headers | Check listener config and protocol on both ends |
| HTTP requests hitting multiple backends “lose” sessions | RAM-only state on one instance | Shared session store/tokens or proper affinity |
| Stream log lacks URI and HTTP status | Logs TCP sessions, unaware of HTTP | Use backend logs or HTTP proxy if detail is needed |
| gRPC load skews despite balanced TCP connections | One HTTP/2 connection carries many RPC streams | Measure per-RPC load on backends, use gRPC-aware proxy |
| Retry after backend TCP death corrupts transaction | Cannot migrate an active mid-stream session | Client retry/reconnect and app recovery |
| HTTP proxy returns 502/504 even though TCP port is open | Backend returns HTTP error or app-layer timeout | Inspect upstream status/time, backend logs, app health |
| `nginx -t` says `unknown directive stream` | Stream module missing/unloaded, or placed in wrong context | Check `nginx -V`, `load_module`, and top-level placement |
| CDN → Nginx → backend loses original client IP | Sees nearest peer only; missing forwarded/PROXY contract | Check trust boundaries and metadata per hop |
| Cap of 10 TCP connections still allows thousands of HTTP reqs | Keep-alive/multiplexing sends many requests per socket | Enforce L7 request limits or app auth |

When analyzing a system, **draw the topology first**: where does TLS terminate, is Nginx running **http** or **stream**, what is the real peer-selection unit (request or connection), and can backends recover when connections drop?

## 18. Practice scenarios

### Scenario A — 100 requests on one connection

A client sends **100 HTTP/1.1 requests** over a single TCP keep-alive connection. Nginx has two backends A/B weighted 1:1.

**Question:** in HTTP proxy mode, can requests split across A/B? What about stream TCP proxy? **Hint:** HTTP can re-select per request; stream pins all 100 requests on that connection to the chosen peer.

### Scenario B — Equal weights yet skewed traffic

Two backends have weight 1:1. A stream proxy receives two connections: one sends 1,000 messages, the other sends 1 message.

**Question:** does balancing connection count balance message count? What extra metrics do you need? **Hint:** measure messages/sec on backends, byte rate, active sessions, and session duration.

### Scenario C — Routing two APIs by path

A system needs to proxy **/catalog/** to service A and **/payment/** to service B under the same HTTPS domain.

**Question:** choose `http` or `stream`? Where must TLS terminate so Nginx can read URIs? **Hint:** HTTP reverse proxy must see HTTP requests, so Nginx typically terminates TLS before matching locations.

### Scenario D — HTTPS certificates kept on backends

Requirement: Nginx must not hold the website private key; backends terminate TLS themselves, yet multiple machines serving one domain must be load-balanced.

**Question:** which model applies? To group by SNI, which module is needed? Can Nginx read the path? **Hint:** stream passthrough; `ssl_preread` reads SNI, not URIs.

### Scenario E — gRPC over one long connection

A gRPC service uses one HTTP/2 connection carrying thousands of RPCs. Stream round robin spreads TCP connections evenly, yet one backend overloads.

**Question:** why? To distribute individual RPCs/streams, at which layer is capability needed? **Hint:** an L7 proxy layer that understands gRPC/HTTP2.

### Scenario F — Backend TCP fails mid-transaction

Nginx stream proxies a connection mid-transaction; the backend crashes after receiving half the stream.

**Question:** can `proxy_next_upstream` replay the remaining half to another machine? What do backend/client need to recover? **Hint:** cannot resume a broken session state on another peer; requires reconnect and transaction recovery.

### Scenario G — Passing client IP

A TCP proxy sits in front of a backend needing client IP. A colleague enables **proxy_protocol on**, yet the backend does not support PROXY protocol and immediately errors out.

**Question:** explain the initial bytes the upstream sees, receiving vs. sending PROXY protocol, and trusted source restrictions. Why is adding X-Forwarded-For meaningless in pure TCP stream?

### Scenario H — Lab verification

Use both lab listeners **18081** (HTTP) and **18082** (stream). Request two URLs in one `curl` command with **`-v`** to verify TCP connection reuse. When can you truly conclude both stream responses came from the same peer?

**Hint:** confirm `curl` actually reused the same socket; opening two separate connections allows stream round robin to pick different peers as expected.

### Self-check questions

1. By which **selection unit** do HTTP load balancing and TCP connection load balancing differ?
2. Which context does Nginx HTTP use, and which context does Nginx TCP use?
3. Why can one TCP keep-alive connection deliver requests to two different backends in an HTTP proxy?
4. Why doesn't a stream proxy automatically spread individual HTTP/2 streams across multiple backends?
5. Does weight 3:1 apply to requests or connections in each model?
6. Does balancing 50% of connections guarantee balancing 50% of bytes or CPU?
7. When must TLS terminate at Nginx to route by URI?
8. How does TLS passthrough differ from TLS termination?
9. What can `ssl_preread` read, and why can't it read HTTP Host/path inside TLS?
10. When is a backend selected for a WebSocket? Does Nginx re-select per message?
11. For gRPC, why does a long-lived HTTP/2 connection skew load on a TCP stream proxy?
12. Do HTTP proxy and TCP stream proxy share the same retry conditions when a backend disconnects mid-session?
13. Why does PROXY protocol require backend support and trusted connection sources?
14. How do HTTP access logs and stream access logs differ in their denominator?
15. To cap at 100 HTTP requests/second, why is capping TCP connections alone insufficient?

**Conclusion:** **HTTP** load balancing selects a **backend per HTTP request** in a mode where Nginx parses methods, URIs, and headers; **TCP** load balancing selects a **backend per connection** and relays bytes bidirectionally without parsing HTTP. The exact same round-robin or weight config produces vastly different **request** vs. **connection** ratios under keep-alive, HTTP/2, WebSockets, or gRPC streaming. To choose rightly, first decide **how deeply Nginx must understand the protocol**, where TLS terminates, session/backend state, retry/health mechanics, and the real metrics to balance—then configure **http** or **stream** accordingly.

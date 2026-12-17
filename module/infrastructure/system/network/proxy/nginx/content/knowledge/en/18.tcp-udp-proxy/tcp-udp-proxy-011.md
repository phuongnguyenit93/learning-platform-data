# Risks of Applying HTTP Expectations to a Transport-Layer Proxy

## 1. Both Are Proxies, Yet They Operate at Two Different Layers

Nginx has two capability sets commonly used to forward traffic:

- **HTTP reverse proxy (Layer 7):** Nginx understands HTTP request/response structure. It can route by host, URI, method, headers, and cookies, authenticate, alter headers, cache responses, and log each individual request.
- **Stream proxy (Layer 4):** Nginx forwards TCP connections or UDP datagrams/sessions. For ordinary TCP, it handles byte streams and connection state; it does not parse the request line, URI, cookies, HTTP status, or body to make business-level decisions.

Both can sit in front of backends, yet their observability and decision points differ:

~~~mermaid
flowchart TD
    C["Client"] --> N["Nginx"]
    N --> Q{"Configured in which module?"}
    Q -->|"HTTP module"| H["Read HTTP request"]
    H --> H1["Host / URI / method / headers"]
    H1 --> H2["Select location, upstream,\ncache, auth, response policy"]
    Q -->|"Stream module"| S["Accept TCP connection\nor UDP datagram"]
    S --> S1["Peer address, port,\nprotocol, SNI if preread"]
    S1 --> S2["Select upstream per connection\nor UDP session"]
~~~

**The biggest risk** is projecting HTTP expectations onto a proxy that merely forwards at the transport layer. A successful TCP connection does not prove the inner HTTP request is valid; selecting a backend for a connection does not mean Nginx can pick a different backend per URL; and a session logged as successful does not mean the inner HTTP business operation succeeded.

This lesson belongs to the **TCP/UDP Proxy** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

### Learning Objectives

After this lesson, you can:

1. Distinguish HTTP reverse proxies from TCP/UDP proxies in Nginx.
2. Explain why Stream proxy does not route by URI, method, cookies, or HTTP headers.
3. Distinguish per-HTTP-request load balancing from per-TCP-connection load balancing.
4. Understand the effects of HTTP keepalive, HTTP/2 multiplexing, and long-lived connections.
5. Choose proper timeouts, retries, health checks, and access controls for each layer.
6. Understand limits when proxying WebSocket, gRPC, TLS passthrough, and UDP at Layer 4.
7. Avoid misplacing HTTP directives in the Stream context and vice versa.
8. Design logging/monitoring that accurately reflects connection state and application state.
9. Choose L4, L7, or a hybrid architecture based on requirements.
10. Practice testing the same HTTP service through both an HTTP proxy and a TCP Stream proxy.

## 2. HTTP Proxy Understands Requests; Stream Proxy Forwards Connections

### 2.1. HTTP reverse proxy

An HTTP request has structure that Nginx can parse:

~~~http
GET /products/42?view=full HTTP/1.1
Host: shop.example.com
Accept: application/json
Authorization: Bearer example-token
Cookie: session=abc123
~~~

The HTTP module can read these elements and decide:

- Select a virtual host by `Host`.
- Select a `location` by URI and location-matching rules.
- Select an upstream by `location` or variables.
- Add, remove, or modify headers sent to the upstream.
- Run `auth_request`, request rate limits, or response caching.
- Log per request, status, upstream timing, and cache status.

Example:

~~~nginx
http {
    upstream product_api {
        server 10.0.2.11:8080;
        server 10.0.2.12:8080;
    }

    server {
        listen 80;
        server_name shop.example.com;

        location /products/ {
            proxy_pass http://product_api;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }

        location /admin/ {
            proxy_pass http://admin_api;
        }
    }
}
~~~

Nginx can send `/products/` requests to `product_api` and `/admin/` requests to `admin_api` because it understands URIs.

### 2.2. Stream TCP proxy

With a TCP Stream proxy, Nginx accepts one connection and opens another connection to the upstream:

~~~nginx
stream {
    upstream database_nodes {
        server 10.0.2.21:5432;
        server 10.0.2.22:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass database_nodes;
    }
}
~~~

Nginx knows the connecting peer, addresses/ports, connection state, and bytes transferred. If the payload is HTTP, HTTP is still merely bytes inside a TCP stream to the Stream module. If the payload is PostgreSQL, SSH, SMTP, TLS, or a custom protocol, Stream likewise forwards bytes without turning into an HTTP-aware proxy.

### 2.3. Capability comparison

| Capability | HTTP reverse proxy | Stream TCP proxy |
| --- | --- | --- |
| Select virtual host by Host | Yes | Does not read HTTP Host; can use SNI preread in TLS ClientHello |
| Route by URI/path | Yes | No |
| Route by HTTP method | Yes | No |
| Route by cookie/header | Yes | No |
| Add `X-Forwarded-For` | Yes, via HTTP header directives | No HTTP headers to add |
| Cache HTTP responses | Yes, via `proxy_cache` | No |
| Inspect HTTP status and response headers | Yes | Does not parse HTTP responses |
| Authenticate per HTTP request | Can integrate `auth_request` and HTTP auth mechanisms | No request context |
| Limit HTTP requests | Can use `limit_req` | Does not count inner HTTP requests inside TCP |
| Limit connections | Has `limit_conn` | Has `limit_conn` in Stream |
| TLS termination | Yes | Can use Stream SSL listener, yet still does not parse HTTP |
| TLS passthrough | Depends on HTTP/stream architecture | Can forward TCP, or route SNI via `ssl_preread` |
| UDP proxy | Not an ordinary HTTP proxy feature | Yes |
| Log per HTTP request | Yes | No; logs per session/connection |

Not every HTTP proxy configuration needs all those features. This table outlines the crucial functional boundary: the HTTP module has a request/response context; the Stream module has a connection/session context.

## 3. Risk 1: Assuming Routing Works by URI or HTTP Header

A TCP Stream listener only accepts connections. Suppose a client sends two requests over one HTTP/1.1 connection:

~~~http
GET /images/logo.svg HTTP/1.1
Host: example.com
Connection: keep-alive

GET /api/orders HTTP/1.1
Host: example.com
Connection: keep-alive
~~~

The Stream proxy does not see those two URIs as independent routing targets. It picks an upstream when establishing the connection and forwards all bytes of that connection to the chosen peer.

If the connection carries HTTP/2, one TCP connection can hold multiple HTTP/2 streams, each with its own method/path. Stream proxy still sees a single TCP connection and cannot pick a different backend per HTTP/2 stream.

**Consequence:** an L4 configuration cannot replace HTTP location routing. Do not use Stream proxy expecting:

- `/api/` to reach the API backend.
- `/images/` to reach the static backend.
- `/admin/` to reach the admin backend.
- Requests with a VIP cookie to reach a dedicated backend.
- `POST` methods to be handled differently from `GET`.

When those decisions are needed, use the HTTP module or an application-protocol-aware gateway.

### 3.1. Limited exception: SNI preread

For TLS passthrough, Nginx Stream can read certain TLS ClientHello fields via the `ssl_preread` module, such as SNI and ALPN, without decrypting TLS.

~~~nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        api.example.com    api_tls;
        files.example.com  files_tls;
        default            fallback_tls;
    }

    upstream api_tls {
        server 10.0.2.31:443;
    }

    upstream files_tls {
        server 10.0.2.32:443;
    }

    upstream fallback_tls {
        server 10.0.2.33:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
~~~

This is routing by **hostname inside TLS ClientHello**, not by HTTP `Host` header, URI, cookie, or method. Nginx has not decrypted TLS, so it cannot read the inner HTTP request.

SNI preread also has limits: ClientHello may lack SNI; ECH can hide the hostname in certain deployments; ALPN reveals only protocols offered/negotiated at the TLS layer, not HTTP paths. A default upstream and real client testing are essential.

If `ssl_preread` is required, verify your Nginx build/modules. The module normally needs the corresponding Stream SSL preread build option or dynamic module package.

### 3.2. Do not confuse TLS SNI with HTTP Host

SNI appears during the TLS handshake before HTTP data is sent inside TLS. HTTP `Host` sits inside the HTTP request after TLS is established.

The two values often match, yet are not the same field and should never be assumed always to match. If TLS terminates on an appliance ahead of Nginx, Nginx Stream cannot read the ClientHello from that device as an intact TLS stream.

## 4. Risk 2: Assuming Load Balancing Happens Per Request

### 4.1. Stream selects an upstream per connection

In a Stream TCP proxy:

~~~nginx
stream {
    upstream app_tcp {
        least_conn;
        server 10.0.2.11:9000;
        server 10.0.2.12:9000;
    }

    server {
        listen 9000;
        proxy_pass app_tcp;
    }
}
~~~

Nginx picks an upstream peer when handling the connection. The entire TCP byte stream of that connection goes to the chosen peer. When the connection closes, the session ends.

If a connection stays open a long time, it remains pinned to that backend. `least_conn` in Stream considers active connections/sessions, not the number of HTTP requests or HTTP/2 RPCs running inside the connection.

### 4.2. HTTP proxy can select backends per request

An HTTP reverse proxy has a request context. One HTTP/1.1 keepalive connection from a client can carry multiple sequential requests; Nginx still handles each request and can pick upstreams per HTTP policy. With HTTP/2, many request streams travel concurrently over one TCP connection to Nginx; the HTTP module sees the individual HTTP/2 request streams and routes per HTTP semantics.

This differs completely from a Stream TCP proxy in front of backends: when an entire HTTP/2 TCP connection is forwarded raw via Stream, all RPCs/requests inside that connection hit the same backend.

~~~mermaid
flowchart TD
    C["Client TCP connection"] --> N{"Proxy layer"}
    N -->|"Stream L4"| S["Pick backend once\nfor TCP connection"]
    S --> B1["Backend A\nall requests/streams on connection"]
    N -->|"HTTP L7"| H["Parse each HTTP request/stream"]
    H --> R1["Request /api -> Backend A"]
    H --> R2["Request /images -> Backend B"]
    H --> R3["Request /admin -> Backend C"]
~~~

### 4.3. Impact on long-lived connections and multiplexing

One HTTP/2 or gRPC client can issue many requests/RPCs over a single TCP connection. If Stream proxy selects backend A for that connection, every multiplexed RPC on it continues to backend A.

Outcomes can include:

- One backend receives far more RPCs even though TCP connection counts look even across backends.
- One long connection ties up backend resources for extended periods.
- Connection counts fail to reflect request counts, RPC counts, or CPU usage.
- One tenant opens few connections with many active streams each, causing load skew.
- Changing upstream policy does not automatically rebalance already-open connections.

**Do not judge L4 load balancing purely by connection count when workloads inside each connection vary widely in cost.** Also monitor active requests/streams, CPU, queue depth, and latency at the application layer.

### 4.4. IP hashing can skew load

Example:

~~~nginx
upstream tcp_by_client {
    hash $remote_addr consistent;

    server 10.0.2.11:9000;
    server 10.0.2.12:9000;
    server 10.0.2.13:9000;
}
~~~

Client IP hashing keeps connections from the same IP on the same backend. However, many users may sit behind one NAT/proxy sharing a single IP; one client may open many connections; or the peer IP Nginx sees may be a load balancer rather than the real client.

If using addresses from PROXY protocol or Stream RealIP, verify trust boundaries first. Client IP hashing is also not cookie-based sticky sessions: Stream does not read cookies.

## 5. Risk 3: Treating a TCP Connection as One HTTP Request

HTTP has a request/response lifecycle; TCP has a byte-stream lifecycle.

A single TCP connection can:

- Carry one HTTP request and close.
- Carry many HTTP/1.1 requests over keepalive.
- Carry many concurrent HTTP/2 streams.
- Carry WebSocket traffic after an HTTP Upgrade.
- Carry a long-lived SSH or database session.
- Carry TLS records that the proxy does not decrypt.

A Stream session has no concept of HTTP request count. It cannot tell where one request ends in the byte stream without parsing the application protocol.

### 5.1. Do not apply request timeouts to connection timeouts

The HTTP module provides directives such as:

- `proxy_connect_timeout`: upstream connection establishment time.
- `proxy_send_timeout`: interval between successive writes sending requests to the upstream.
- `proxy_read_timeout`: interval between successive reads receiving responses from the upstream.
- `send_timeout`: interval between successive writes sending responses to the client.

The Stream module provides its own directives:

- `proxy_connect_timeout`: upstream connection establishment time.
- `proxy_timeout`: interval between successive read/write operations on the proxied connection.
- `proxy_half_close`: controls half-closed TCP connection handling in supporting versions.
- `proxy_socket_keepalive`: enables `SO_KEEPALIVE` on the upstream socket.

Similar directive names do not mean they share the same context or scope. `proxy_read_timeout` is an HTTP directive; `proxy_timeout` is a Stream directive.

### 5.2. Silence-interval timeouts are not total lifetime caps

In HTTP proxy, `proxy_read_timeout` is the maximum wait between two successive reads from the upstream, not the maximum duration of the entire response.

In Stream, `proxy_timeout` likewise caps the interval between successive read/write operations in a proxied connection, not the total lifetime of the TCP session.

Stream example:

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
    }
}
~~~

A connection can stay open longer than 10 minutes if data keeps flowing without an idle gap exceeding the timeout. A connection passing no data for longer than the timeout may be closed even if the application still considers the session valid.

### 5.3. TCP keepalive is not an application heartbeat

`proxy_socket_keepalive on;` enables TCP socket keepalive on the Nginx → upstream hop. This is a kernel mechanism checking the peer at the TCP layer using OS parameters.

It is not equivalent to:

- An HTTP ping endpoint.
- WebSocket Ping/Pong.
- A gRPC heartbeat message.
- An application-check database query.
- A fresh HTTP request.

TCP keepalive can detect dead peers after kernel-configured intervals, yet does not prove the backend still processes business requests properly.

## 6. Risk 4: Expecting HTTP Statuses or HTTP Errors from a Stream Proxy

An HTTP proxy can receive and forward statuses like 200, 301, 404, 500 or generate gateway errors like 502/504 when an upstream fails.

A Stream proxy does not generate HTTP response statuses just by being a proxy. It can:

- Fail to establish a connection to the upstream.
- Close or reset the connection.
- Forward received TCP bytes.
- Record session status in the Stream access log.

The `$status` variable in Stream logs is Nginx's session processing status, not the HTTP status line returned to the client. For example, a log line with `status=200` does not prove the inner TCP application returned HTTP 200; it reflects only the Stream session state per module semantics.

If a client sends HTTP through a Stream proxy, the HTTP backend can still return HTTP 404 or 500 as raw bytes. However, the Stream proxy does not recognize those as statuses and cannot automatically retry, cache, or rewrite responses based on them.

### 6.1. A successful TCP connect does not prove application readiness

A TCP port can accept connections even when:

- The application has not finished initializing.
- The database is unreachable.
- Worker pools are exhausted.
- Upstream API dependencies are failing.
- The service returns HTTP 500 for every request.
- A gRPC service has not registered the target method.

A TCP health check proves only that a transport-layer connection can be established. Verifying business health requires an application-protocol health endpoint or health check.

## 7. Risk 5: Retries and Failover Cannot Replay a TCP Session

### 7.1. Stream proxy retries at connection establishment time

Stream upstreams can configure passive failure handling and fail over to another peer when connecting to the chosen peer fails, subject to `proxy_next_upstream`, try limits, and time windows.

~~~nginx
stream {
    upstream tcp_app {
        server 10.0.2.11:9000 max_fails=2 fail_timeout=10s;
        server 10.0.2.12:9000 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 9000;
        proxy_pass tcp_app;

        proxy_connect_timeout 2s;
        proxy_next_upstream on;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

Verify retry directives by version and upstream type. They help pick another peer when upstream connection establishment fails within configured bounds.

### 7.2. Cannot move an active TCP session to another backend

Suppose a client connected to backend A and already sent partial data:

1. Backend A receives part of a request or transaction.
2. Backend A updates internal state.
3. The connection drops.
4. Nginx cannot know exactly how far the backend processed.
5. Nginx cannot recreate the session on backend B and resume from the exact byte/transaction state.

TCP sequence numbers, receive windows, socket state, TLS state, database protocol state, and application session state are bound to the established connection. Switching backends mid-stream is not a simple peer address swap.

**Failover before upstream connect differs fundamentally from recovering an already-started session.** For running sessions, the client or application must reconnect and perform protocol-level recovery to continue.

### 7.3. HTTP retries also have limits

An HTTP proxy has richer request and response visibility, yet retries remain unsafe in many cases. If a `POST` was processed and committed by the backend while the response was lost, retrying can execute side effects a second time.

With HTTP, you can apply idempotency keys, transaction IDs, deduplication, and method/business retry policies. With Stream TCP, Nginx has no visibility into methods or idempotency semantics to decide whether replay is safe.

### 7.4. Retry storms

If clients, Nginx, load balancers, and applications each retry independently, a struggling backend receives multiplied copies of the same work. During widespread outages, traffic surges rapidly and worsens the incident.

Define a retry budget, backoff, jitter, deadlines, and try caps. Never raise retry counts simply because connections drop.

## 8. Risk 6: Confusing L4 Health Checks with L7 Readiness

Nginx Stream Open Source can perform passive health checking using connection outcomes and upstream parameters such as `max_fails` and `fail_timeout` (aside from special cases such as single-server groups, where certain passive failure rules do not apply as they do in multi-peer groups).

~~~nginx
stream {
    upstream tcp_service {
        server 10.0.2.11:9000 max_fails=3 fail_timeout=15s;
        server 10.0.2.12:9000 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 9000;
        proxy_pass tcp_service;
    }
}
~~~

Passive health checks observe failures during live proxying. They do not send `HTTP GET /health` to backends.

NGINX Plus provides active health checks for Stream; exact capabilities and syntax depend on version and supported protocol types. If business health checks are needed, design suitable checks or use orchestration/monitoring systems capable of inspecting the application.

| Check | What it proves | What it does not prove |
| --- | --- | --- |
| TCP connect | Backend port accepts connections | HTTP routes, database queries, or business operations work |
| TLS handshake | TLS endpoint completes handshakes | Inner application returns valid data |
| `HTTP GET /health` | HTTP endpoint returns expected status | Every transaction or dependency is healthy |
| gRPC health check | Service health protocol reports status | Every business method works properly |
| Synthetic transaction | One test business flow completes | Every tenant/user and every code path is healthy |

Never mark a backend healthy solely because a TCP port accepts connections when the system requires application-layer readiness.

## 9. Risk 7: Assuming Stream Proxy Can Alter Headers, Cookies, or Authenticate HTTP

Stream proxy lacks an HTTP request/response context. Therefore, HTTP directives such as:

- `proxy_set_header`
- `proxy_hide_header`
- `proxy_cookie_domain`
- `proxy_cookie_path`
- `proxy_cache`
- `proxy_cache_bypass`
- `proxy_no_cache`
- `proxy_redirect`
- `proxy_intercept_errors`

are not part of the Stream context toolkit.

In Stream, `proxy_pass` means forward a connection to an upstream; in HTTP, `proxy_pass` means forward an HTTP request to an upstream. Same name, different semantics and contexts.

### 9.1. X-Forwarded-For does not appear automatically

An HTTP reverse proxy can add:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Real-IP $remote_addr;
~~~

A Stream proxy cannot inject those HTTP headers into a raw TCP session. If the TCP backend supports PROXY protocol, connection metadata can be sent using:

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

The backend must parse PROXY protocol before the payload. If it lacks support, the header becomes garbage bytes to the application protocol.

### 9.2. Cannot authenticate by cookie/session in Stream

A Stream listener can restrict source addresses via `allow`/`deny`, cap connections, or use TLS preread data for routing. It cannot read HTTP cookies to identify users or validate JWTs in `Authorization` headers.

When authorization by user, role, tenant, or resource is required, place an HTTP-aware gateway/application where it can parse requests. L4 IP ACLs do not replace L7 authorization.

## 10. Risk 8: Confusing Rate Limits and Connection Limits

One HTTP client can send many requests over a keepalive connection. One HTTP/2 connection can carry many concurrent request streams.

- HTTP `limit_req` limits request rates per key.
- HTTP `limit_conn` limits concurrently processed requests per key; for HTTP/2 and HTTP/3, each concurrent request counts as a connection for this limit.
- Stream `limit_conn` limits TCP connections or UDP sessions per key in the Stream context.
- Stream connection limits do not count individual HTTP requests or gRPC messages inside a TCP connection.

Stream example:

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        listen 9000;
        limit_conn per_ip 20;
        proxy_pass tcp_backend;
    }
}
~~~

This limits connections/sessions per chosen address key. If multiple users share a NAT, they share one IP and hit the limit together. If an upstream proxy does not pass trusted client addresses, Nginx may see only the load balancer's IP and lump all clients under one key.

Do not treat connection limits as request rate limits. One connection can transmit thousands of requests or messages over its lifetime. To limit HTTP request, RPC method, or message rates, enforce limits at a layer that understands those units.

## 11. Risk 9: Assuming TLS Passthrough Equals TLS Termination

Two configurations serve distinct purposes:

### 11.1. TLS passthrough

Nginx Stream forwards TCP bytes containing the TLS handshake and TLS records to the backend. Nginx does not decrypt the TLS payload.

~~~nginx
stream {
    upstream tls_backend {
        server 10.0.2.20:443;
    }

    server {
        listen 443;
        proxy_pass tls_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
    }
}
~~~

The backend owns the certificate and handles TLS. Nginx cannot read HTTP paths, `Authorization`, cookies, or response statuses inside TLS.

### 11.2. SNI routing while still passing through

~~~nginx
stream {
    map $ssl_preread_server_name $backend {
        app.example.com app_tls;
        admin.example.com admin_tls;
        default fallback_tls;
    }

    upstream app_tls {
        server 10.0.2.21:443;
    }

    upstream admin_tls {
        server 10.0.2.22:443;
    }

    upstream fallback_tls {
        server 10.0.2.23:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $backend;
    }
}
~~~

Nginx reads only TLS ClientHello metadata to pick a backend. Certificates still come from the backend; Nginx cannot route by HTTP URI.

### 11.3. TLS termination in Stream

Stream can terminate TLS on its listener:

~~~nginx
stream {
    server {
        listen 443 ssl;
        ssl_certificate     /etc/nginx/tls/site.crt;
        ssl_certificate_key /etc/nginx/tls/site.key;

        proxy_pass 10.0.2.20:8080;
    }
}
~~~

TLS is decrypted at Nginx Stream, yet Stream still does not become the HTTP module. It forwards plaintext bytes per connection to the upstream. To route by URI, alter HTTP headers, cache responses, or authenticate per request, you need the HTTP module or an L7 gateway.

You can also configure TLS on the upstream hop separately using Stream SSL directives such as `proxy_ssl on;`, certificate trust, and SNI as needed. Client-side TLS and upstream-side TLS are separate settings.

### 11.4. Security implications

TLS passthrough preserves TLS to the backend, but Nginx cannot enforce HTTP WAF rules, inspect paths, strip headers, or validate inner tokens. TLS termination at Nginx permits upper-layer plaintext inspection only when paired with a component that understands that protocol; the Stream module itself does not provide full HTTP security policies.

## 12. Risk 10: Confusing WebSocket/gRPC Transport with Application Semantics

WebSocket and gRPC both run over TCP, yet their application protocols differ.

### 12.1. WebSocket

A WebSocket session begins with an HTTP Upgrade handshake, followed by bidirectional frames over the connection.

- A Stream TCP proxy can forward WebSocket bytes.
- Stream does not inspect the Upgrade request's path, `Origin`, cookies, or `Upgrade` header.
- Stream does not add `Upgrade`/`Connection` headers.
- Stream does not observe WebSocket close codes, Ping/Pong frames, or application message types.

When path routing, Upgrade header management, auth, or HTTP handshake logging is needed, use an HTTP reverse proxy. When pure TCP passthrough suffices and the backend handles the full handshake itself, Stream can fit.

### 12.2. gRPC

Native gRPC runs over HTTP/2, using method paths and trailers carrying `grpc-status`.

- Stream can forward TCP connections carrying HTTP/2/gRPC.
- Stream does not route by `/package.Service/Method`.
- Stream does not read `grpc-status` trailers or distinguish unary from streaming RPCs.
- One HTTP/2 TCP connection can multiplex many RPCs; Stream keeps the whole connection on one backend.

When gRPC-aware routing or `grpc_pass` is needed, use the HTTP module with HTTP/2 and gRPC proxy directives. If only TCP passthrough to a gRPC endpoint is needed, Stream can forward the connection while the application/backend handles the protocol.

## 13. Risk 11: Expecting HTTP Caching on a TCP Session

HTTP response caching stores representations keyed by cache key, method, status, headers, freshness, and related conditions. A public `GET` response can be reused for qualifying requests.

Stream proxy cannot tell whether TCP payload is a `GET`, does not know where a response ends in HTTP semantics, and knows nothing of `Cache-Control`, `ETag`, `Vary`, or `Set-Cookie`.

Therefore, it makes no sense to expect:

- Caching responses by URI.
- Caching `GET` while bypassing `POST`.
- Honoring `Cache-Control: private/no-store`.
- Revalidating with `If-None-Match`.
- Serving stale HTTP responses when backends error.
- Partitioning caches by `Authorization` or cookie.

To cache HTTP responses, use HTTP proxy cache or an HTTP-aware CDN/cache layer. For custom TCP protocols, caching must be built in the application or a specialized protocol-aware proxy.

## 14. Risk 12: UDP Is Not a Stripped-Down TCP Connection

Nginx Stream can also proxy UDP:

~~~nginx
stream {
    upstream dns_nodes {
        server 10.0.2.31:53;
        server 10.0.2.32:53;
    }

    server {
        listen 5353 udp;
        proxy_pass dns_nodes;
        proxy_timeout 5s;
        proxy_responses 1;
    }
}
~~~

UDP establishes no TCP handshake, lacks an ordered byte stream, and has no FIN/RST. Nginx manages pseudo-sessions tailored to UDP traffic to forward datagrams and replies per configuration.

One datagram usually corresponds to one UDP-layer message unit, yet is not synonymous with an HTTP request or a business transaction. A UDP application can send multiple datagrams per transaction, or pack multiple protocol fields into one datagram.

`proxy_responses` in Stream UDP controls how many response datagrams Nginx expects from the upstream before closing the pseudo-session. It is not an HTTP response count and does not replace application-protocol sequence numbers, transaction IDs, or timeouts.

A UDP proxy cannot supply TCP's delivery, ordering, or retransmission guarantees. The application must handle packet loss, duplicates, timeouts, and correlation if required by the protocol.

### 14.1. DNS illustration

A UDP DNS query is one datagram; a DNS reply is another datagram. Nginx Stream does not inspect QNAME, record type, or RCODE merely because traffic crosses port 53. Routing by domain name in DNS questions, filtering records, or caching DNS requires a DNS-aware resolver/proxy.

Do not confuse TLS SNI preread with DNS query inspection. They are different protocols and observation points.

## 15. Risk 13: Stream Logs Cannot Replace HTTP Access Logs

HTTP access logs can record:

- Request method and URI.
- HTTP status.
- Request length and response length.
- Request time, upstream response time.
- Cache status.
- Host, referer, user agent, and selected headers.

Stream access logs record session/connection details such as:

- Peer address and port.
- TCP/UDP protocol.
- Stream module session status.
- Bytes received/sent.
- Session duration.
- Upstream address and upstream connect/session timing if configured with matching variables.
- PROXY protocol address if the listener parses headers.

Example:

~~~nginx
stream {
    log_format tcp_session
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_session=$upstream_session_time';

    server {
        listen 9000;
        access_log /var/log/nginx/stream-access.log tcp_session;
        proxy_pass tcp_backend;
    }
}
~~~

A Stream log line is normally written when the session closes. For connections lasting hours, the final log line will not appear while the session stays open. Use live metrics and application telemetry to monitor request counts, RPCs, messages, business errors, and latency inside sessions.

### 15.1. Stream status is not HTTP status

`$status` in Stream access logs reflects Nginx Stream module session status. It is not the inner payload's HTTP status code. If the application returns HTTP 500 while the TCP connection transfers normally and closes, Stream logs may not indicate HTTP 500.

To observe HTTP statuses, log at the HTTP module or in the backend HTTP application.

### 15.2. Byte counts are not request throughput

`$bytes_received` and `$bytes_sent` show session bytes. They do not reveal how many HTTP requests, gRPC messages, or transactions occurred inside. Compression, framing, TLS overhead, and protocol metadata also make byte counts differ from business payload sizes.

## 16. Risk 14: IP ACLs Do Not Replace Authorization

The Stream access module supports `allow`/`deny` by client address:

~~~nginx
stream {
    server {
        listen 9000;

        allow 10.0.0.0/8;
        deny all;

        proxy_pass tcp_backend;
    }
}
~~~

This is network-layer access control. It helps restrict connection sources to internal services, yet cannot answer:

- Is the user logged in?
- Is the user permitted to read this record?
- Has the token expired?
- Which tenant may invoke this method?
- Does the HTTP request satisfy CSRF/CORS policies?
- Is the client allowed to perform write operations?

If Nginx sits behind a load balancer, `$remote_addr` may be the load balancer's address. PROXY protocol and Stream RealIP can recover client addresses, yet trust only authorized senders allowed to supply headers. Trusting addresses from unauthenticated sources lets attackers bypass ACLs with forged IPs.

## 17. Risk 15: Mixing Up Directives Between HTTP and Stream Contexts

Some directives share names yet belong to different modules/contexts:

| Purpose | HTTP module | Stream module |
| --- | --- | --- |
| Forwarding | `proxy_pass http://...` | `proxy_pass ...` in `stream` |
| Upstream connect | `proxy_connect_timeout` | `proxy_connect_timeout` |
| Read/write timeouts | `proxy_read_timeout`, `proxy_send_timeout` | `proxy_timeout` |
| Forward client IP | `proxy_set_header X-Forwarded-For ...` | `proxy_protocol on` if upstream understands PROXY protocol |
| Caching | `proxy_cache`, `proxy_cache_path` | No equivalent HTTP response cache |
| Request rate limit | `limit_req` | Does not count HTTP requests inside connections |
| Connection limit | `limit_conn` | `limit_conn` in Stream context |
| TLS | HTTP server SSL directives | Stream listener SSL and Stream proxy SSL directives |
| Logging | HTTP request access log | Stream session access log |

Matching names do not guarantee shared contexts. For instance, `proxy_connect_timeout` exists in both modules, whereas other directives are rejected outside their own context.

A misplaced directive causes `nginx -t` to fail with errors such as:

~~~text
"proxy_read_timeout" directive is not allowed here
"proxy_set_header" directive is not allowed here
"proxy_cache" directive is not allowed here
~~~

Do not fix errors by moving directives into random blocks. Determine whether traffic is handled by HTTP or Stream, then consult the matching module and docs.

## 18. Choosing L4, L7, or Both?

### 18.1. When to choose Stream L4

Stream fits when:

- You need a TCP/UDP proxy for databases, SMTP, SSH, DNS, or custom protocols.
- You need TLS passthrough so backends hold certificates and terminate TLS.
- Routing by address/port or SNI preread suffices.
- Long-lived connections must be proxied without altering payloads.
- Inspecting URIs, cookies, HTTP statuses, or bodies is unnecessary.

### 18.2. When to choose HTTP L7

HTTP reverse proxying fits when:

- Virtual hosts by `Host` are needed.
- Locations by URI are needed.
- Routing by method, headers, or cookies is needed.
- HTTP auth, CORS, redirects, or response header policies are needed.
- HTTP response caching is needed.
- gRPC routing by method path or WebSocket handshake processing is needed.
- Per-HTTP-request/status/latency logging is needed.

### 18.3. When to combine L4 and L7

You can use L4 at the edge to receive traffic, then forward to internal HTTP gateways:

~~~mermaid
flowchart LR
    C["Client"] --> L4["Nginx Stream\nTCP/TLS ingress"]
    L4 --> L7["Nginx HTTP\nTLS termination / routing"]
    L7 --> A["API backend"]
    L7 --> S["Static content"]
    L7 --> G["gRPC service"]
~~~

Example:

- Stream receives TCP/443 and uses SNI preread to pick an HTTP gateway cluster.
- The HTTP gateway terminates TLS and routes by `Host`/URI.
- The HTTP module applies caching/auth/header policies.
- Backends receive requests routed by application semantics.

An extra L4 tier adds another hop, another connection, and its own timeouts/logs. Add it only for clear benefits such as TLS passthrough, listener consolidation, SNI-level multiplexing, or network requirements.

### 18.4. Decision matrix

| Requirement | L4 Stream | HTTP L7 |
| --- | --- | --- |
| Proxy PostgreSQL/SSH/raw TCP | Suitable | Unsuitable |
| Proxy UDP/DNS datagrams | Suitable | Unsuitable |
| Route by URI | No | Suitable |
| Route by HTTP `Host` header | No | Suitable |
| Route by TLS SNI without decrypting | Yes with `ssl_preread` | Requires TLS termination or a TLS-aware layer |
| Route by cookie/JWT | No | Suitable with auth/gateway config |
| Cache `GET` responses | No | Yes |
| Limit TCP connection count | Yes | Yes |
| Limit HTTP request rate | Not per request inside TCP | Yes |
| Check HTTP health endpoint | Does not understand HTTP natively | Possible via HTTP-aware health check/gateway |
| Log HTTP method/status | No | Yes |
| Preserve end-to-end TLS to backend | Yes | Normally terminates TLS at HTTP proxy; can re-encrypt upstream |

## 19. Lab: Testing the Same HTTP Service via HTTP Proxy and Stream Proxy

This lab demonstrates the critical difference: the HTTP proxy injects debug headers and routes by path; the Stream proxy merely forwards the TCP connection, so it adds neither `X-Cache-Status` nor `X-Forwarded-For`.

Topology:

~~~mermaid
flowchart TD
    C["curl client"] --> H["Nginx HTTP :18080"]
    C --> S["Nginx Stream :18443"]
    H --> A["Node HTTP backend :18081"]
    S --> A
~~~

**Prerequisites:** a Linux lab host with Nginx built with HTTP and Stream modules, Node.js, curl, and permissions to create test configs. Ports 18080, 18081, and 18443 are free. Lab binds only to loopback.

### 19.1. Create an HTTP backend with a counter

Create the lab directory and `server.js`:

~~~bash
mkdir -p nginx-l4-l7-lab
cd nginx-l4-l7-lab
~~~

~~~javascript
const http = require("node:http");

let count = 0;

const server = http.createServer((req, res) => {
  count += 1;

  res.writeHead(200, {
    "Content-Type": "application/json",
    "X-Origin-Count": String(count)
  });

  res.end(JSON.stringify({
    method: req.method,
    url: req.url,
    host: req.headers.host,
    forwardedFor: req.headers["x-forwarded-for"] || null,
    count
  }) + "\n");
});

server.listen(18081, "127.0.0.1", () => {
  console.log("HTTP origin listening on 127.0.0.1:18081");
});
~~~

Run:

~~~bash
node server.js
~~~

The backend responds with method, URL, Host, `X-Forwarded-For`, and request count.

### 19.2. Configure the HTTP reverse proxy

Inside the `http` context:

~~~nginx
upstream lab_http_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18080;
    server_name l7.lab.test;

    location /api/ {
        proxy_pass http://lab_http_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        add_header X-Proxy-Layer "HTTP-L7" always;
    }

    location /admin/ {
        return 403;
    }
}
~~~

Here Nginx routes `/api/` and blocks `/admin/`. The HTTP module inserts `X-Forwarded-For` so the backend sees client address info per policy.

### 19.3. Configure the Stream TCP proxy

Inside the `stream` context:

~~~nginx
upstream lab_stream_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18443;
    proxy_connect_timeout 2s;
    proxy_timeout 30s;
    proxy_pass lab_stream_backend;
}
~~~

The Stream proxy forwards TCP connections to the same Node HTTP backend. It does not inject `X-Forwarded-For`, does not add `X-Proxy-Layer`, and does not route `/api/` or `/admin/`.

Nginx must include the Stream module and place the `stream` block properly in `nginx.conf`. Never place `stream` inside `http`.

### 19.4. Validate configuration

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Reload only after `nginx -t` passes. If running Nginx in a container without systemd, use that environment's reload mechanism.

Verify:

- HTTP proxy listens on `127.0.0.1:18080`.
- Node origin listens on `127.0.0.1:18081`.
- Stream proxy listens on `127.0.0.1:18443`.

### 19.5. Call the HTTP proxy

~~~bash
curl -i http://127.0.0.1:18080/api/orders
~~~

Expected:

- HTTP status 200.
- Header `X-Proxy-Layer: HTTP-L7`.
- Backend receives URL `/api/orders`.
- Backend sees `X-Forwarded-For`.
- JSON response includes method, URL, Host, and count.

Test the blocked path:

~~~bash
curl -i http://127.0.0.1:18080/admin/settings
~~~

The Nginx HTTP module returns HTTP 403 due to `location /admin/`.

### 19.6. Call the same HTTP backend through the Stream proxy

~~~bash
curl -i http://127.0.0.1:18443/api/orders
~~~

Expected:

- Backend still returns HTTP 200 because the HTTP payload was forwarded intact.
- No `X-Proxy-Layer: HTTP-L7` header.
- Backend receives no `X-Forwarded-For` because Stream proxy does not add HTTP headers.
- URL `/api/orders` is handled by the backend, yet Stream has no awareness it is a URI.

Test `/admin/settings` through Stream:

~~~bash
curl -i http://127.0.0.1:18443/admin/settings
~~~

Because the Node backend handles all paths, the request still returns HTTP 200. The Stream proxy does not enforce `location /admin/` from the HTTP server block because traffic hits a different listener.

This is the key experiment: the exact same HTTP service works over a TCP proxy, yet none of the HTTP server block's L7 policies apply on the Stream path.

### 19.7. Compare backend counters

Call URLs sequentially through both listeners and watch `X-Origin-Count`. The backend increments its counter for every HTTP request that actually reaches it.

- The HTTP proxy inspects each request and can apply URI routes/policies.
- The Stream proxy forwards the connection; inner HTTP requests still get handled by the backend, yet Stream never reads methods/paths.
- When reusing a single TCP connection, Stream pins that connection to one upstream; it does not pick a new backend per inner request.

### 19.8. Test keepalive and long-lived connections

You can run verbose `curl` to observe connections and send multiple requests. With HTTP/1.1, clients can keep connections open; with HTTP/2, one TCP connection multiplexes multiple streams if supported by the frontend.

To demonstrate the load-balancing unit difference, run two separate Node backends on two ports, put both servers in an upstream, and send multiple requests:

- Through the HTTP module, Nginx processes each HTTP request and can distribute requests per upstream policy.
- Through the Stream module, Nginx picks a peer per TCP connection; multiple requests on the same connection hit the same peer.
- When opening new connections, Stream can pick another peer per policy.

Never infer perfect distribution from just a few requests, since algorithms, keepalives, connection lifetimes, and peer states affect results.

### 19.9. Clean up the lab

- Remove the test HTTP and Stream server blocks from included configs.
- Run `nginx -t` and reload the right instance.
- Stop the Node.js backend.
- Delete the lab directory and test logs.
- Confirm loopback listeners 18080, 18081, and 18443 are gone.
- Never alter production configs while running labs.

## 20. Symptom-Based Troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Stream proxy fails to route `/api` and `/admin` separately | Stream does not parse URIs. | Check whether the listener is in `stream` or `http` context. |
| Backend does not see `X-Forwarded-For` | Stream does not add HTTP headers. | Use the HTTP module or PROXY protocol if supported by the backend. |
| Nginx reports HTTP directive not allowed here | Placed `proxy_set_header`, `proxy_cache`, or `proxy_read_timeout` inside `stream`. | Check module/context and use proper directives. |
| One backend gets many HTTP/2 RPCs | Stream load-balances per TCP connection, not per RPC. | Check connection counts, active streams, and backend metrics. |
| TCP connect succeeds yet API returns errors | L4 proves only transport reachability. | Hit L7 health endpoints or run synthetic transactions. |
| Stream log shows `status=200` yet API fails | Stream status is not HTTP status. | Inspect HTTP access logs/backend logs. |
| Client receives no HTTP 502/504 from Stream | Stream proxy does not generate HTTP gateway replies. | Check socket close/reset and error logs; backend itself may send HTTP statuses. |
| Stream connection closes after silence | `proxy_timeout` expired waiting for I/O. | Check idle gaps and protocol heartbeats. |
| Connection outlives `proxy_timeout` | Data keeps flowing before the idle gap expires. | Distinguish idle timeout from total session lifetime. |
| Retry does not recover database session | TCP session state cannot replay onto a new peer. | Implement client/application reconnect and resume. |
| Nginx routes TLS by SNI yet fails to route by path | `ssl_preread` reads only ClientHello metadata. | Terminate TLS and use HTTP routing when URIs matter. |
| IP ACL blocks many users behind NAT | Multiple users share one peer address. | Pick better keys, trust PROXY protocol from valid sources, or enforce L7 auth. |
| `limit_conn` fails to cap request rate | Directive counts connections/sessions, not inner HTTP requests. | Use HTTP `limit_req` or application rate limiting. |
| UDP query gets no reply | Upstream, timeout, `proxy_responses`, or protocol mismatch. | Inspect datagram path and UDP service semantics. |
| WebSocket handshake fails over Stream | Backend/client disagree on TLS, Upgrade, or path. | Inspect byte stream, TLS termination, and endpoint HTTP handshake. |
| gRPC RPCs concentrate on one backend | One HTTP/2 connection multiplexes many RPCs on one Stream peer. | Use an HTTP gRPC-aware proxy for method-level routing. |

### 20.1. Process for catching layer mix-ups

Whenever an expectation fails, ask:

1. Is the listener in the `http` or `stream` context?
2. Does Nginx see requests/responses or just a connection/byte stream?
3. Is the routing unit an HTTP request, HTTP/2 stream, TCP connection, or UDP session?
4. Is the timeout measuring connect time, I/O silence gap, or business deadline?
5. Do logs record HTTP requests or Stream sessions?
6. Does the health check test a TCP port or a business endpoint?
7. Does the backend understand the headers/metadata sent by the proxy?

These answers pinpoint the right directive and where to inspect.

## 21. Design and Operations Checklist

### Choosing the right module

1. Use the HTTP module when host, URI, method, headers, cookies, caching, auth, or HTTP response policies are needed.
2. Use the Stream module when proxying TCP/UDP without parsing application requests.
3. Use `ssl_preread` only when routing by TLS ClientHello metadata suffices.
4. Never assume TLS termination in Stream automatically enables HTTP routing.

### Routing and load balancing

5. Identify the balancing unit clearly: HTTP request vs. TCP connection/UDP session.
6. Account for long-lived connections, HTTP keepalive, and HTTP/2 multiplexing.
7. Do not rely on cookie/session stickiness in Stream because the module does not read cookies.
8. When hashing by IP, account for NAT and trust boundaries.
9. Measure active requests/streams and backend load, not just TCP connection counts.

### Timeouts, retries, and health

10. Distinguish HTTP `proxy_read_timeout` from Stream `proxy_timeout`.
11. Distinguish idle-gap timeouts from total deadlines/session lifetimes.
12. Never expect retries to migrate an already-established TCP session.
13. Use application-level idempotency and recovery when retries carry side effects.
14. Distinguish TCP connect health from HTTP/gRPC/application readiness.
15. Enforce timeouts, backoff, jitter, and retry budgets end-to-end.

### Security and observability

16. Never expect Stream to add `X-Forwarded-For` or validate JWTs/cookies.
17. Use PROXY protocol only when receivers support it and senders are trusted.
18. TCP connection limits in Stream do not replace HTTP request rate limits.
19. Log Stream sessions and HTTP requests in their respective modules.
20. Never interpret Stream `$status` as HTTP status.
21. Verify TLS passthrough/termination and where certificates are managed.
22. Track errors, latency, bytes, active connections, and application-level metrics.

### Deployment verification

23. Run `nginx -t` before reloading.
24. Test every listener and protocol separately.
25. Test new connections, keepalive, long-lived connections, and reconnects.
26. Test scenarios where backend TCP connects succeed while application health fails.
27. Test HTTP status, URI routing, caching, and auth along the HTTP path.
28. Confirm the Stream path enforces no unexpected HTTP policies.
29. Keep a rollback plan ready if module or listener changes break a protocol contract.

~~~mermaid
flowchart TD
    A["Need to proxy traffic"] --> B{"Need to understand HTTP requests?"}
    B -->|"Yes"| C["HTTP reverse proxy"]
    C --> D["Route by Host/URI/method/header"]
    D --> E["Auth, cache, rate limit,\nHTTP log/status"]
    B -->|"No"| F{"TCP or UDP?"}
    F -->|"TCP"| G["Stream TCP proxy"]
    F -->|"UDP"| H["Stream UDP proxy"]
    G --> I["Route by peer/SNI metadata\nand balance per connection"]
    H --> J["Forward datagrams/sessions"]
    I --> K["Timeouts, connection limits,\nPROXY protocol, session logs"]
    J --> K
    E --> L["Verify readiness and SLOs"]
    K --> L
~~~

## 22. Self-Check Questions

**Q1.** How does an HTTP reverse proxy differ from a Stream TCP proxy in the data Nginx parses?

**Q2.** Why can a Stream proxy not route `/api` and `/images` to two different backends by URI alone?

**Q3.** One HTTP/2 TCP connection carries 100 RPCs. Can a Stream proxy pick 100 different backends for those 100 RPCs?

**Q4.** What does SNI preread tell Nginx, and what can it not tell Nginx?

**Q5.** Why is SNI not synonymous with the HTTP `Host` header?

**Q6.** In a Stream upstream, what unit does `least_conn` evaluate?

**Q7.** Why can load balancing by TCP connection count skew when connections carry unequal numbers of requests?

**Q8.** Is Stream `proxy_timeout` a total connection lifetime or an idle interval between I/O operations?

**Q9.** Is `proxy_socket_keepalive` equivalent to an application heartbeat?

**Q10.** Does Stream `$status=200` prove the backend returned HTTP 200?

**Q11.** Does a successful TCP connect prove API readiness?

**Q12.** Why can Nginx not automatically move an active database TCP session to another backend?

**Q13.** What information can PROXY protocol carry that `X-Forwarded-For` cannot carry in raw TCP?

**Q14.** Why does `limit_conn` in Stream not replace `limit_req` for HTTP?

**Q15.** Does TLS passthrough let Stream route by URI?

**Q16.** If Stream terminates TLS, does it automatically become the HTTP module?

**Q17.** Why can Stream not cache HTTP responses by `Cache-Control` or `ETag`?

**Q18.** Can a WebSocket session traverse a Stream proxy? Can Stream inspect `Origin` or the `Upgrade` header?

**Q19.** Why can many gRPC RPCs pile onto a single backend when using a Stream proxy?

**Q20.** How does a UDP proxy session differ from a TCP connection and an HTTP request?

**Q21.** Why might Stream access logs not appear while a connection remains open?

**Q22.** When a backend TCP port is open yet the API returns 500, which layer should be investigated?

### Reference Answers

1. The HTTP module parses requests/responses; Stream primarily handles connections/sessions and raw bytes/datagrams.
2. URIs are HTTP content; Stream does not parse HTTP request lines.
3. No. Stream picks an upstream per TCP connection, not per HTTP/2 stream.
4. SNI and TLS ClientHello metadata; it reveals no URI, cookie, Authorization, or HTTP response.
5. SNI sits inside the TLS handshake; `Host` sits inside the HTTP request after the handshake, and the two values may differ.
6. Active connection/session count on upstream peers.
7. Because one connection can hold many requests/RPCs or stay open long, so connection counts do not reflect actual work.
8. An idle silence interval between read/write operations, not total lifetime.
9. No. TCP keepalive is a transport-layer kernel mechanism; heartbeats are protocol/application signals.
10. No. Stream status is Nginx Stream's session status, not the HTTP status inside the payload.
11. No. It proves only that the TCP port accepts connections.
12. Socket/TCP/TLS/application state is tied to the old peer; Nginx cannot replay exact byte and transaction state.
13. PROXY protocol carries source/destination addresses and ports at connection start; `X-Forwarded-For` is an HTTP header.
14. `limit_conn` counts connections/sessions; `limit_req` counts HTTP requests.
15. No. TLS passthrough does not decrypt HTTP payloads; SNI preread routes only by ClientHello metadata.
16. No. TLS is decrypted, yet Stream still provides no HTTP request/response routing semantics.
17. Because Stream does not parse HTTP methods, statuses, headers, cache keys, or freshness policies.
18. Yes, since WebSocket runs over TCP; however, Stream does not parse the handshake, `Origin`, cookies, or `Upgrade` headers.
19. Multiple RPCs multiplex over one HTTP/2 TCP connection, and Stream picks peers per connection.
20. UDP uses datagrams and pseudo-sessions with no TCP handshake/byte stream; a datagram is not an HTTP request.
21. Stream access logs are typically written when the session closes.
22. Application/HTTP layer: check endpoints, request logs, dependencies, and health/readiness—not just TCP connect.

## 23. References

- [Nginx Stream Core Module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html) — Stream context, listeners, variables, and routing.
- [Nginx Stream Proxy Module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — TCP/UDP proxy, timeouts, retries, upstreams, and proxy protocol.
- [Nginx HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — HTTP request proxying, headers, timeouts, caching, and retries.
- [Nginx Stream SSL Preread Module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html) — reading SNI/ALPN from TLS ClientHello without terminating TLS.
- [Nginx Stream Access Module](https://nginx.org/en/docs/stream/ngx_stream_access_module.html) — allow/deny by source address.
- [Nginx Stream Limit Conn Module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html) — limiting connection/session counts.
- [Nginx Stream Log Module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html) — access logging per Stream session.

**Conclusion:** a transport-layer proxy forwards connections or datagrams; it does not inherently gain HTTP semantics. Identify the exact routing unit, timeouts, retries, health checks, access controls, and logging before picking a module. When URIs, methods, cookies, headers, HTTP caching, or statuses are required, use an HTTP-aware proxy. When transparent TCP/UDP forwarding or TLS passthrough is required, Stream is a better fit—provided you recognize connection-level proxying limits and supplement with application-layer telemetry.

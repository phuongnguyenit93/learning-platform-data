# Routing gRPC Services with grpc_pass
gRPC is a Remote Procedure Call (RPC) framework that typically runs over HTTP/2. A client invokes a service method, sends a message (usually Protobuf), and receives a response, status, and metadata. When placing Nginx in front of a gRPC service, Nginx must accept HTTP/2 properly and forward requests to the backend using the `grpc_pass` directive.

Each RPC uses an HTTP/2 stream; the path identifies the service/method; and the RPC result typically resides in `grpc-status` in the trailers. Therefore, an HTTP response with `:status 200` can still indicate a failed RPC. gRPC configuration does not use WebSocket's `Upgrade`/`Connection` header pair.

This lesson belongs to the **gRPC** chapter of the **NETWORK_PROXY_NGINX** module. The content applies when configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, logging, and diagnosing errors in front of backends.

After this lesson, you will be able to:
- Explain the relationship between gRPC, HTTP/2, ALPN, service paths, and methods.
- Configure Nginx to accept gRPC over HTTP/2 and route via `grpc_pass`.
- Use `upstream` and `location` to forward services/methods to the appropriate backends.
- Forward metadata and request IDs, understand trailers, and distinguish HTTP status from gRPC status.
- Configure TLS/mTLS from Nginx to backends and verify certificates.
- Choose timeouts, deadlines, and retries suitable for unary and streaming RPCs.
- Test with `grpcurl`, `curl`, `openssl s_client`, and logs.

## 1. gRPC Runs Over HTTP/2

### 1.1. One RPC Is One HTTP/2 Stream

gRPC normally uses HTTP/2 as its transport. Each RPC is sent as an HTTP/2 stream over a connection, consisting of request headers, message frames, and response trailers. A single HTTP/2 connection can carry multiple concurrent RPCs.

~~~mermaid
sequenceDiagram
    participant C as gRPC client
    participant N as Nginx
    participant B as gRPC backend
    C->>N: HTTP/2 stream: POST /package.Service/Method
    N->>B: grpc_pass: HTTP/2 request
    B-->>N: HTTP/2 response + message
    B-->>N: trailers: grpc-status
    N-->>C: HTTP/2 response + trailers
~~~

Methods typically have a path of the form `/package.Service/Method`, the HTTP method is usually `POST`, and the content type is typically `application/grpc` or a variant like `application/grpc+proto`. Messages are usually Protobuf-encoded and framed according to gRPC message framing. Metadata is carried via HTTP/2 headers and trailers.

Nginx does not need to decode Protobuf for basic routing. It handles transport and routes by hostname/path/location, then forwards the stream to the gRPC backend.

### 1.2. HTTP Status Is Not gRPC Status

A typical gRPC response has HTTP/2 headers:

~~~http
:status: 200
content-type: application/grpc
grpc-encoding: identity
~~~

and trailers:

~~~text
grpc-status: 0
grpc-message:
~~~

If an RPC fails at the application layer, the HTTP status may still be `200`, while the trailer contains `grpc-status: 5` (NOT_FOUND), `7` (PERMISSION_DENIED), `14` (UNAVAILABLE), or another code.

| Layer | Example | Meaning |
|---|---|---|
| HTTP status | `:status 200` | HTTP/2 exchange at the HTTP layer |
| gRPC status | `grpc-status: 0` | RPC succeeded |
| gRPC status | `grpc-status: 14` | RPC unavailable |
| Nginx `$status` | `200` | HTTP status recorded by Nginx |
| Application log | `UNAVAILABLE` | RPC outcome at the gRPC layer |

If you only count HTTP 5xx in Nginx, the system may miss RPCs with HTTP 200 but non-zero `grpc-status`. You need gRPC-aware metrics/logs from the backend or client telemetry.

### 1.3. gRPC Is Not WebSocket

| Characteristic | gRPC | WebSocket |
|---|---|---|
| Common transport | HTTP/2 | HTTP/1.1 Upgrade or Extended CONNECT when supported |
| Route | `/package.Service/Method` | Application-defined URI |
| Result | HTTP response + gRPC trailers/status | WebSocket frames and close codes |
| Nginx directive | `grpc_pass` | `proxy_pass` with Upgrade/Connection |
| Timeout | `grpc_*_timeout` | `proxy_*_timeout` |

Do not add `Upgrade: websocket` or `Connection: upgrade` to gRPC configurations. HTTP/2 does not permit these connection-specific headers in the way HTTP/1.1 uses them.

## 2. Traffic Path and Service Routing

### 2.1. Two HTTP/2 Hops

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"TLS + ALPN h2"| N["Nginx: HTTP/2 listener"]
    N -->|"grpc_pass"| U["gRPC upstream"]
    U -->|"HTTP/2 response + trailers"| N
    N -->|"HTTP/2 response + trailers"| C
~~~

The client can connect over TLS to Nginx; TLS ALPN selects `h2`. Nginx can use `grpc://` to call the backend via unencrypted HTTP/2 (h2c) in an internal network, or `grpcs://` to call the backend over TLS. TLS on the client hop does not automatically encrypt the upstream hop.

### 2.2. Routing by Service Path

Example method paths:

~~~text
/helloworld.Greeter/SayHello
/inventory.v1.Inventory/GetItem
/payments.v1.Payment/Authorize
~~~

Nginx uses `location` to select an upstream by service prefix:

~~~nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://hello_backend;
}

location /inventory.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}

location /payments.v1.Payment/ {
    grpc_pass grpcs://payment_backend;
}
~~~

For a specific method, use an exact match:

~~~nginx
location = /payments.v1.Payment/Authorize {
    grpc_pass grpcs://payment_backend;
}
~~~

Exact matching is useful when one method needs a dedicated upstream, timeout, or mTLS configuration. Routing to a different upstream does not itself authenticate or authorize the client; the backend must still check authorization.

### 2.3. Preserving the Service Path

~~~nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://hello_backend;
}
~~~

When `grpc_pass` uses an upstream group without adding a replacement URI, Nginx forwards the RPC path such as `/helloworld.Greeter/SayHello` to the backend. The backend must register the exact package, service, and method in its descriptor.

Do not arbitrarily rewrite URIs. The path is part of the RPC protocol; if altered, you must verify that the backend receives the expected method path and that client/server remain compatible.
## 3. Configuring Nginx to Receive gRPC Over HTTPS

### 3.1. Enabling HTTP/2 on a Virtual Host

With Nginx supporting the `http2 on` directive:

~~~nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

With older versions, the common syntax is:

~~~nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

The `http2 on` directive was added in Nginx 1.25.1; the `http2` parameter on `listen` was historically used prior to that and is deprecated in newer versions. Verify using `nginx -V` and `nginx -t`. gRPC clients over TLS need to negotiate HTTP/2 using ALPN `h2`.

### 3.2. Declaring an Upstream Backend

~~~nginx
upstream grpc_backend {
    server 10.40.0.21:50051;
    server 10.40.0.22:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

IP addresses and certificate paths are examples only. Backends must listen for gRPC on the declared ports and allow connections from Nginx. `grpc://` uses unencrypted HTTP/2 (h2c); if the backend requires TLS, use `grpcs://` and configure certificate verification.

### 3.3. Routing Multiple Services

~~~nginx
upstream hello_backend {
    server 10.40.0.21:50051;
    server 10.40.0.22:50051;
}

upstream inventory_backend {
    server 10.40.0.31:50052;
    server 10.40.0.32:50052;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location /helloworld.Greeter/ {
        grpc_pass grpc://hello_backend;
    }

    location /inventory.v1.Inventory/ {
        grpc_pass grpc://inventory_backend;
    }
}
~~~

One virtual host can serve multiple services. Define a clear default route for unsupported paths and do not let clients specify upstream hostnames via headers/queries. Service-path routing is routing; permission to invoke a service/method remains authorization.

## 4. Metadata and Headers for gRPC

### 4.1. What Is Metadata?

gRPC metadata is auxiliary information accompanying an RPC, transported via HTTP/2 headers/trailers. Examples include bearer tokens, request/correlation IDs, tenant/locale per application policy, tracing, and backend response metadata.

Nginx provides the `grpc_set_header` directive to set headers sent to a gRPC upstream:

~~~nginx
location / {
    grpc_set_header x-request-id $request_id;
    grpc_set_header x-forwarded-for $proxy_add_x_forwarded_for;
    grpc_set_header x-forwarded-proto $scheme;
    grpc_pass grpc://grpc_backend;
}
~~~

Metadata/header names should be lowercase per HTTP/2 rules. Do not fabricate metadata granting elevated privileges or overwrite identities trusted by the backend without an explicit policy.

### 4.2. Host and Authority

You can set the Host for the upstream:

~~~nginx
grpc_set_header Host grpc.internal.example.test;
~~~

Host/authority affects virtual host routing at the HTTP/2 layer or subsequent gateways. Do not use a client-supplied Host to select arbitrary upstream targets. SNI when connecting to a TLS upstream is a separate concept; HTTP Host/authority does not replace certificate verification.

### 4.3. Do Not Add WebSocket-Style Headers

In HTTP/2, connection-specific headers such as `Connection`, `Upgrade`, `Keep-Alive`, and `Transfer-Encoding` are not used as in HTTP/1.1.

~~~nginx
# Do not use WebSocket configuration for gRPC:
grpc_set_header Connection upgrade;
grpc_set_header Upgrade websocket;
~~~

Do not set `proxy_http_version 1.1` or `proxy_set_header Upgrade` for locations using `grpc_pass`. The Nginx gRPC module handles transport to the upstream.

### 4.4. Protecting Sensitive Metadata

- Do not write bearer tokens/cookies into access logs.
- Only forward metadata needed by the corresponding service.
- Do not trust client identity metadata unless verified.
- The backend must verify tokens and authorization independently.
- Avoid using arbitrary metadata to route to IPs/hostnames.
- Use request IDs/tracing IDs that contain no secrets.

Nginx is a transport gateway; it does not inherently understand the authorization semantics of each RPC method.

## 5. TLS and mTLS to the Backend

Client → Nginx TLS and Nginx → backend TLS are two independent hops. Nginx's public certificate does not verify the backend.

~~~nginx
upstream secure_grpc_backend {
    server grpc.internal.example.test:50052;
}

location /payments.v1.Payment/ {
    grpc_pass grpcs://secure_grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example.test;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    grpc_ssl_verify_depth 2;
}
~~~

- `grpc_ssl_server_name on` enables sending SNI to the upstream.
- `grpc_ssl_name` specifies the hostname used for SNI/verification.
- `grpc_ssl_verify on` enables certificate verification.
- `grpc_ssl_trusted_certificate` specifies the trusted CA.
- The backend certificate's SAN must match the verified hostname.

Do not disable verification just to avoid 502s. If the backend requires mTLS, Nginx can present a client certificate:

~~~nginx
grpc_ssl_certificate     /etc/nginx/mtls/grpc-client.crt;
grpc_ssl_certificate_key /etc/nginx/mtls/grpc-client.key;
~~~

This is the certificate Nginx sends to the backend, distinct from the certificate Nginx sends to clients. Manage CAs, private keys, and service identities according to least privilege.
## 6. Timeouts, Deadlines, and Streaming

Nginx has a dedicated group of timeouts for gRPC:

| Directive | Common Default | Meaning |
|---|---:|---|
| `grpc_connect_timeout` | 60s | Establishing connection to the upstream |
| `grpc_send_timeout` | 60s | Wait interval between request writes |
| `grpc_read_timeout` | 60s | Wait interval between response reads |

Example:

~~~nginx
location /reports.v1.Report/ {
    grpc_connect_timeout 3s;
    grpc_send_timeout 15s;
    grpc_read_timeout 45s;
    grpc_pass grpc://report_backend;
}
~~~

The send/read timeouts are intervals between successive I/O operations, not the total RPC duration. A streaming RPC can last longer if data continues to be transferred within the limit. A unary RPC that does not send a response within the read timeout may be terminated.

gRPC clients usually set a deadline for an RPC. A deadline is the time budget from the client's perspective; Nginx timeouts limit individual connect/send/read phases. The backend should enforce its own deadlines/cancellations for DBs and downstream calls.

| RPC Type | Characteristics | Considerations |
|---|---|---|
| Unary | One request, one response | Deadline and processing time |
| Server streaming | One request, many responses | Silent gaps, flow control |
| Client streaming | Many requests, one response | Long request uploads, backpressure |
| Bidirectional streaming | Both directions in one RPC | Lifetime, heartbeats, cancellation |

Client deadline expiration does not automatically roll back backend transactions. If the backend committed before the client received the response, retries can cause duplicate side effects. Use idempotency keys, transactions, and queryable states; the backend should handle context cancellation.

## 7. Load Balancing, Health Checks, and Retries

~~~nginx
upstream catalog_grpc {
    least_conn;
    server 10.40.0.41:50051 max_fails=2 fail_timeout=10s;
    server 10.40.0.42:50051 max_fails=2 fail_timeout=10s;
}

location /catalog.v1.Catalog/ {
    grpc_pass grpc://catalog_grpc;
    grpc_connect_timeout 3s;
    grpc_read_timeout 30s;
}
~~~

Nginx distributes RPCs across servers in the upstream group. `least_conn` is one option; evaluate it under real load. HTTP/2 multiplexes multiple RPCs over one connection, so TCP connection count does not necessarily accurately reflect RPC stream count, CPU, or queue depth.

`max_fails` and `fail_timeout` support passive failure detection based on actual request attempts. They are not full application readiness checks. gRPC has a Health Checking Protocol, such as `grpc.health.v1.Health/Check` and `Watch`; platform probes or gRPC-aware tools can be used.

Retries can be bounded using:

~~~nginx
grpc_next_upstream error timeout http_502 http_503 http_504;
grpc_next_upstream_tries 2;
grpc_next_upstream_timeout 5s;
~~~

Do not retry blindly:
- You cannot switch backends after the response has started being sent to the client.
- Losing a response does not prove the backend failed to execute the business operation.
- gRPC typically uses HTTP POST at the transport layer; write RPCs may have side effects.
- Retries at the client, Nginx, and other services can compound into a retry storm.

Nginx retries based on HTTP conditions are not equivalent to retries based on gRPC status in trailers. If you need policies based on gRPC status, place them in a gRPC-aware client/service mesh/gateway.

## 8. Error Handling and Trailers

`grpc_intercept_errors on` allows Nginx to handle certain HTTP error responses from the upstream via `error_page`:

~~~nginx
location / {
    grpc_intercept_errors on;
    error_page 502 503 504 /__errors/grpc-gateway.html;
    grpc_pass grpc://grpc_backend;
}
~~~

This applies to HTTP statuses 502/503/504. It does not mean Nginx interprets every `grpc-status` trailer. An RPC with HTTP 200 and `grpc-status 14` is still seen as HTTP 200 at the proxy layer.

gRPC clients need trailers to determine the outcome. Do not let gateways/CDNs/WAFs strip trailers or arbitrarily turn responses into HTML. If semantically accurate RPC errors are needed, let the gRPC server/gateway return the appropriate gRPC status.

## 9. gRPC-Web and Browsers

Native gRPC and gRPC-Web are two different protocols. If a browser sends gRPC-Web, Nginx `grpc_pass` does not automatically convert the request to native gRPC. A gRPC-Web-compatible gateway/bridge is required.

If a browser application needs to call the service, verify protocol support across the entire proxy and gateway chain. Do not assume a native gRPC route can directly serve all fetch requests from browsers.

## 10. Logging and Observability

~~~nginx
log_format grpc_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status upstream_status="$upstream_status" '
    'upstream="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';

server {
    access_log /var/log/nginx/grpc-access.log grpc_audit;
}
~~~

`$status` and `$upstream_status` are HTTP statuses, not gRPC statuses. Backends should log the request ID alongside service/method, gRPC status, latency, cancellation, and transaction outcome.

Monitor HTTP/2 handshakes, TLS/ALPN, upstream connect/read timeouts, retries, RPC counts per service/method, gRPC status codes, latency, deadline exceeded, open streams, cancellations, queue depth, and downstream errors.

Do not log tokens, Protobuf payloads, or sensitive metadata into access logs. Use tracing with redaction.
## 11. Testing with grpcurl, curl, and openssl

Check TLS, SNI, and ALPN:

~~~bash
openssl s_client \
  -connect grpc.example.test:443 \
  -servername grpc.example.test \
  -alpn h2 \
  -verify_hostname grpc.example.test \
  -verify_return_error \
  -brief </dev/null
~~~

The expected result is a successful TLS handshake, a certificate matching the hostname, and ALPN selecting `h2`. This is a transport check; it does not invoke an RPC method. If using an internal CA, add `-CAfile /path/to/internal-ca.pem`.

Check HTTP/2:

~~~bash
curl -v --http2 https://grpc.example.test/
~~~

curl tests basic TLS/HTTP2, but does not construct Protobuf requests and gRPC trailers.

If the server enables reflection:

~~~bash
grpcurl -vv \
  -cacert /path/to/internal-ca.pem \
  grpc.example.test:443 list
~~~

Calling a method when reflection is disabled using a proto file:

~~~bash
grpcurl \
  -cacert /path/to/internal-ca.pem \
  -import-path ./proto \
  -proto helloworld.proto \
  -d '{"name":"Ada"}' \
  grpc.example.test:443 \
  helloworld.Greeter/SayHello
~~~

In an h2c lab:

~~~bash
grpcurl -plaintext \
  -import-path ./proto \
  -proto helloworld.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
~~~

`-plaintext` is only suitable for h2c endpoints in a lab network. Do not use it to call production backends requiring TLS. When reflection is disabled, you need a proto/descriptor matching the server.

## 12. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| TLS succeeds but gRPC reports protocol error | ALPN did not select h2 or proxy lacks gRPC support | `openssl s_client -alpn h2`, grpcurl |
| HTTP 400/404 | Location/path mismatch | `nginx -T`, service/method path |
| HTTP 502 | Backend refused, TLS verify error, or upstream protocol error | Error log, upstream address, grpc_ssl |
| HTTP 504 | Connect/read timeout or silent backend | Timeouts, timing, backend logs |
| HTTP 200 but RPC reports UNAVAILABLE | Non-zero gRPC status trailer | grpcurl and telemetry |
| UNIMPLEMENTED | Wrong package/service/method or backend did not register method | Proto, path, backend |
| UNAUTHENTICATED | Missing or invalid token/credentials | Metadata and auth middleware |
| PERMISSION_DENIED | Valid identity but insufficient permissions | Authorization policy |
| DEADLINE_EXCEEDED | Client or downstream deadline exceeded budget | Client deadline, trace, grpc_read_timeout |
| Idle stream disconnected | Read timeout, LB idle timeout, or server restart | Heartbeat and timeouts at every layer |

Do not fix UNAVAILABLE by immediately increasing timeouts. The error may stem from DNS, TCP, TLS, server unavailability, load shedding, or the application. Isolate each layer before changing configurations.

## 13. Deployment Checklist

1. Is the client connecting over HTTP/2 with ALPN h2?
2. Does Nginx support HTTP/2 and the required gRPC module?
3. Does the http2 syntax match the running version?
4. Does `grpc_pass` use the right `grpc://` or `grpcs://` scheme?
5. Does the backend support gRPC/HTTP2 on the declared port?
6. Does the location match the exact service/method path?
7. Are Host/authority and metadata set properly?
8. Does upstream TLS have SNI, CA, and `grpc_ssl_verify on`?
9. Are timeouts aligned with client and backend deadlines?
10. Does streaming have flow control, heartbeats, and cancellation?
11. Are retries bounded and safe with respect to idempotency?
12. Do health checks measure gRPC readiness rather than just TCP?
13. Do logs capture upstream, timing, request ID, and gRPC status from application telemetry?
14. Do front-facing gateways/CDNs support HTTP/2 gRPC and trailers?
15. Do browsers need gRPC-Web translation?

## 14. Practice Exercises and Self-Check

1. Draw the path of a unary RPC through Nginx, marking the HTTP/2 stream and trailers.
2. Why can't a listener serving only HTTP/1.1 handle native gRPC even with a valid TLS certificate?
3. Distinguish between `grpc://` and `grpcs://`.
4. Write an HTTP/2 virtual host for gRPC using both new and old Nginx syntax.
5. Route `/inventory.v1.Inventory/GetItem` to a dedicated upstream.
6. Route exact method `/payments.v1.Payment/Authorize` and prefix all other methods.
7. Why are WebSocket Upgrade/Connection headers not used for gRPC?
8. Explain HTTP 200 accompanied by `grpc-status 14`.
9. Nginx logs `$status=200` while the client reports UNAVAILABLE: which telemetry should you inspect?
10. Write `grpc_set_header x-request-id` and explain correlation IDs.
11. Distinguish HTTP Host/authority from TLS SNI.
12. Write a `grpcs` configuration with SNI, CA, and `grpc_ssl_verify on`.
13. The backend requires mTLS: on which hop is Nginx's certificate sent?
14. Compare `grpc_connect`/`send`/`read` timeouts with client deadlines.
15. Server-streaming sends a message every 20 seconds, read timeout is 60 seconds, stream lasts 10 minutes: will it necessarily time out?
16. Client deadline expires while the backend has already committed to DB: why, and what idempotency is needed?
17. Why does TCP connection count not necessarily equal the number of HTTP/2 RPC streams?
18. When can retrying an RPC cause duplicate side effects?
19. Does `grpc_intercept_errors` treat `grpc-status` trailers like HTTP 503?
20. Client receives UNIMPLEMENTED: check package, service, method, location, or backend?
21. Why is `curl --http2` insufficient to call Protobuf RPCs? How do you use `grpcurl` when reflection is disabled?
22. Write an `openssl s_client` command to verify SNI, hostname, and ALPN h2.
23. Health service returns NOT_SERVING while the TCP port is open: why is a TCP check insufficient?
24. Why can't a CDN that only supports HTTP/1.1 forward native gRPC?
25. Build a test matrix for unary and the three streaming types, recording HTTP status, grpc-status, deadline, backend, and cancellation.

When practicing, record **hostname/SNI**, **HTTP/2/ALPN**, **service/method path**, **selected upstream**, **HTTP status**, **gRPC status/trailers**, **deadline**, **connect/header/response times**, and **business outcome** separately. Separating these layers helps route accurately with `grpc_pass` and pinpoint faults in transport, gateway, or service without mistaking HTTP 200 for RPC success.

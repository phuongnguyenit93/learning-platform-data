# Connecting grpc and grpcs to Upstreams in Nginx

In the **gRPC** chapter of the **NETWORK_PROXY_NGINX** module, Nginx can sit in front of one or more gRPC services to accept RPCs from clients, select a backend, forward metadata, apply timeouts, and terminate TLS at one or both hops. When configuring this, clearly distinguish the two connection types from Nginx to the backend:

- **`grpc://`**: Nginx transmits gRPC over unencrypted HTTP/2 (cleartext HTTP/2, commonly called h2c).
- **`grpcs://`**: Nginx transmits gRPC over HTTP/2 protected by TLS.

These are the two schemes of the **`grpc_pass`** directive belonging to the `ngx_http_grpc_module` module. They specify how Nginx connects to the **upstream**; the scheme does not automatically enable HTTPS on the client side. A client can call HTTPS into Nginx while Nginx forwards to the backend using `grpc://`. Conversely, a client can connect to a different listener, while Nginx uses `grpcs://` to protect the hop to the backend.

This lesson is set in the context of practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while connecting to logging, timeouts, access control, WebSocket, and diagnosing errors in front of backends.

After this lesson, you will be able to:

- Explain how gRPC runs over HTTP/2 and why the appropriate Nginx module is required.
- Distinguish `grpc://`, `grpcs://`, frontend TLS, and upstream TLS.
- Configure `grpc_pass` to an address, upstream group, or Unix domain socket.
- Preserve service/method paths and forward required metadata.
- Enable upstream certificate verification using `grpc_ssl_verify`, `grpc_ssl_trusted_certificate`, `grpc_ssl_server_name`, and `grpc_ssl_name`.
- Distinguish mTLS on the client-facing listener from the client certificate Nginx presents to the gRPC backend.
- Choose timeouts appropriate for unary RPCs and streaming RPCs.
- Design safe retries and load balancing to avoid re-sending RPCs with side effects.
- Verify using `grpcurl`, `openssl s_client`, access logs, and error logs.
- Build a lab with one plaintext backend and one TLS backend to compare both schemes.

## 1. How Does gRPC Flow Through Nginx?

gRPC is an RPC framework that typically uses Protocol Buffers to describe services/messages and HTTP/2 to transmit requests/responses. An RPC call typically has the following components:

- HTTP method is usually `POST`.
- HTTP/2 pseudo-header `:path` carries the service and method name.
- `content-type: application/grpc` or an appropriate variant.
- RPC metadata is represented via HTTP/2 headers.
- Payload is protobuf-encoded and framed in the gRPC format.
- RPC status is typically returned in trailers, specifically the `grpc-status` field and optionally `grpc-message`.

Example call:

```text
POST /acme.inventory.v1.Stock/GetItem
content-type: application/grpc
te: trailers
grpc-timeout: 3S
```

The path `/acme.inventory.v1.Stock/GetItem` identifies the service and method. This is a **protocol path**, not an arbitrary REST URL.

### 1.1. Two-Hop Diagram

```mermaid
flowchart LR
    C["gRPC client"] -->|"HTTP/2 + TLS or h2c"| N["Nginx<br/>ngx_http_grpc_module"]
    N -->|"grpc://: HTTP/2 cleartext"| P["Plaintext gRPC backend"]
    N -->|"grpcs://: HTTP/2 + TLS"| S["TLS gRPC backend"]
```

Nginx receives a gRPC request, selects a `location`, and uses `grpc_pass` to forward it to the gRPC server. If the upstream is a server group, Nginx selects a peer according to the load balancing algorithm and upstream health state.

**`grpc://` and `grpcs://` govern the Nginx → upstream hop.** The protocol on the client → Nginx hop is determined independently by the listener, TLS, and client HTTP/2 capabilities.

### 1.2. gRPC Is Not Standard HTTP JSON

A standard HTTP client can open a URL, send JSON, and read status/body. However, gRPC uses protobuf framing, HTTP/2, and trailers. Therefore:

- Standard `curl` is not a suitable tool for invoking RPCs as a full gRPC client.
- `grpcurl` can read service reflection or `.proto` files, convert JSON to protobuf, and call methods.
- `grpc_pass` is the directive dedicated to gRPC; do not replace it with `proxy_pass http://...` just because both use HTTP.
- A gRPC-Web application in a browser is not equivalent to native gRPC. gRPC-Web requires a proxy/adapter component supporting that protocol.

### 1.3. HTTP Status and gRPC Status Are Two Different Layers

An RPC can complete with HTTP status `200` while the gRPC status in the trailer is `UNAVAILABLE`, `NOT_FOUND`, or another code. Therefore:

- `$status` in the Nginx access log typically reflects the HTTP status.
- `grpc-status` is the RPC status in trailers and should not be inferred solely from `$status`.
- Nginx forwards trailers from the gRPC upstream to the client without interpreting them as a standard HTTP error code.
- When diagnosing, examine `grpcurl` output and backend application logs rather than looking only at HTTP 200.

## 2. Required Nginx Modules and Version

The `ngx_http_grpc_module` module was introduced in Nginx **1.13.10** and requires the `ngx_http_v2_module` module. Verify the actual running binary:

```bash
nginx -v 2>&1
nginx -V 2>&1
```

In the build output, look for the option corresponding to HTTP/2, for example:

```text
--with-http_v2_module
```

Some distributions package modules in their own ways and may not display the exact same build flags. Verify capabilities via the binary's documentation and `nginx -t` with a test configuration.

### 2.1. HTTP/2 on the Client-Facing Listener

If gRPC clients connect via HTTPS to Nginx, the listener must support HTTP/2. In newer Nginx versions with the standalone `http2` directive (from 1.25.1), you can configure:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

In older versions, the common syntax is:

```nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

The `http2` parameter on `listen` is deprecated in newer versions. Choose the syntax matching your version; do not combine both styles arbitrarily.

### 2.2. Frontend TLS Does Not Imply Upstream TLS

Example:

```text
Client --HTTPS / HTTP2--> Nginx --grpc:// / h2c--> Backend
```

The client connection is encrypted, but the segment from Nginx to the backend is plaintext HTTP/2. This may be an option inside an internal network protected by network policies, but you must evaluate the risks of eavesdropping, backend spoofing, and network boundaries.

If both hops need encryption:

```text
Client --HTTPS / HTTP2--> Nginx --grpcs:// / TLS + HTTP2--> Backend
```

In that case, Nginx must verify the backend's certificate against a trusted CA and hostname. Using `grpcs://` alone is insufficient if certificate verification is disabled.

## 3. `grpc_pass` with `grpc://`

Syntax:

```nginx
location / {
    grpc_pass grpc://127.0.0.1:50051;
}
```

Or reference an upstream group:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`grpc://` uses non-TLS HTTP/2 between Nginx and the backend. Nginx does not perform an upstream TLS handshake in this mode.

### 3.1. When to Use a Plaintext Upstream?

It can be considered when:

- Nginx and the backend reside on the same host or inside a tightly controlled private network.
- Network policies/firewalls restrict which sources can connect to the gRPC port.
- Infrastructure already provides another evaluated encryption/protection layer.
- Data classification and the threat model permit plaintext transmission on that network segment.

Do not assume "inside a VPC" or "inside a Kubernetes cluster" automatically makes plaintext safe. Assess cross-workload access, traffic capture risk, tenant boundaries, and organizational policy.

### 3.2. Plaintext Upstreams Must Still Speak HTTP/2

`grpc://` does not mean sending HTTP/1.1 to the backend. gRPC still requires HTTP/2 framing. The backend must listen and support gRPC over cleartext HTTP/2 compatible with Nginx as a client.

If the backend only serves REST/HTTP/1.1, `grpc_pass grpc://...` will not turn that backend into a gRPC server. You need a gRPC server or a properly designed protocol-translating gateway.

### 3.3. IP Addresses, Hostnames, and Unix Sockets

`grpc_pass` can reference an IP/port, hostname/port, server group, or Unix domain socket:

```nginx
location / {
    grpc_pass grpc://grpc.internal.example:50051;
}
```

```nginx
location / {
    grpc_pass unix:/run/grpc/service.sock;
}
```

When a hostname resolves to multiple addresses, Nginx can use them according to the module's round robin mechanism. If variables are used in the address, understand resolver and server group rules; never let clients dynamically choose the upstream hostname without an allowlist, as this can create an SSRF path.

## 4. `grpc_pass` with `grpcs://`

When the backend requires TLS:

```nginx
location / {
    grpc_pass grpcs://grpc.internal.example:50051;
}
```

Or using an upstream group:

```nginx
upstream grpc_tls_backend {
    server 10.20.0.21:50051;
    server 10.20.0.22:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpcs://grpc_tls_backend;
    }
}
```

`grpcs://` instructs Nginx to establish a TLS connection to the gRPC upstream. The backend must support gRPC over HTTP/2 via TLS.

**Key takeaway:** if the TLS upstream uses an internal certificate, Nginx needs a trusted CA and an appropriate verification hostname. Do not merely switch `grpc://` to `grpcs://` and skip identity verification.

## 5. Verifying TLS of the gRPC Upstream

Important directives:

| Directive | Effect |
|---|---|
| `grpc_ssl_server_name on;` | Enables sending SNI when Nginx connects to a TLS gRPC upstream |
| `grpc_ssl_name name;` | Specifies the name used for SNI and upstream certificate verification |
| `grpc_ssl_verify on;` | Enables verification of the upstream server certificate |
| `grpc_ssl_trusted_certificate file;` | Trusted CA file used to verify the upstream certificate |
| `grpc_ssl_verify_depth number;` | Limits certificate chain verification depth |
| `grpc_ssl_protocols` | Restricts TLS versions for gRPC upstream connections |
| `grpc_ssl_certificate` / `grpc_ssl_certificate_key` | Client certificate/key presented by Nginx to the backend when mTLS is needed |

Per module defaults, `grpc_ssl_server_name` is `off` and `grpc_ssl_verify` is also `off`. To verify backend identity, enable them explicitly.

### 5.1. Verified Upstream TLS Configuration

```nginx
http {
    upstream grpc_tls_backend {
        server 10.20.0.21:50051;
        server 10.20.0.22:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        location / {
            grpc_pass grpcs://grpc_tls_backend;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.backend.internal;

            grpc_ssl_verify on;
            grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
            grpc_ssl_verify_depth 2;
        }
    }
}
```

In this example:

1. Nginx picks a backend IP from `grpc_tls_backend`.
2. Nginx opens a TLS connection to the selected peer.
3. `grpc_ssl_server_name on;` allows sending SNI.
4. `grpc_ssl_name grpc.backend.internal;` sets the DNS identity that the backend certificate must match.
5. `grpc_ssl_verify on;` requires chain verification.
6. `grpc_ssl_trusted_certificate` specifies the CA trusted to build the chain.

### 5.2. Why Must `grpc_ssl_name` Be Set When Using an Upstream Group?

If you use:

```nginx
grpc_pass grpcs://grpc_tls_backend;
```

then the hostname in the `grpc_pass` address may just be the upstream group name, not a DNS name appearing in the backend certificate's SAN. Nginx documentation states that `grpc_ssl_name` defaults to the host portion of `grpc_pass`.

Therefore, when the backend certificate is issued for `grpc.backend.internal`, explicitly set:

```nginx
grpc_ssl_server_name on;
grpc_ssl_name grpc.backend.internal;
```

Otherwise, Nginx may send an unsuitable SNI name or verify the certificate against a name that does not match the intended backend identity.

### 5.3. Certificate Chain and Internal CA

The `grpc_ssl_trusted_certificate` file must contain the CA certificates required for Nginx to verify the backend's chain. With private PKI:

- The root CA must be trusted according to policy.
- The backend must send appropriate intermediates if required by the chain.
- The certificate SAN must match `grpc_ssl_name`.
- The certificate must be within its validity period and valid for TLS server authentication.
- Clocks on Nginx and backends must be accurate.

Do not use the browser-facing frontend certificate as the trusted CA for backends just because they reside on the same host. The trust stores of the two TLS hops may differ.

### 5.4. Do Not Disable Verification to Bypass Errors

The following configuration is unsuitable for production if the goal is backend identity verification:

```nginx
grpc_ssl_verify off;
```

The connection may still be encrypted, but Nginx will not verify the server certificate per the desired policy. When encountering errors, check the CA, SAN, SNI, validity dates, and chain. Only disable verification in an intentional, isolated test—never treat it as a fix.

## 6. mTLS: Who Authenticates Whom?

There can be two distinct directions of client certificate authentication:

1. **Client → Nginx:** Nginx requires the gRPC client to present a certificate to authenticate the client (frontend mTLS).
2. **Nginx → gRPC backend:** Nginx presents its own client certificate so the backend authenticates Nginx (upstream mTLS).

These are two independent configurations.

### 6.1. Client Certificate on the Frontend

Example of Nginx requiring a client certificate:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    ssl_client_certificate /etc/nginx/tls/client-ca.pem;
    ssl_verify_client on;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`ssl_client_certificate` declares the CA used to verify client certificates; `ssl_verify_client on;` requires clients to provide a valid certificate per the configuration. This is TLS verification on connections incoming to Nginx.

### 6.2. Client Certificate on the Upstream

If the backend requires Nginx to authenticate with a client certificate:

```nginx
location / {
    grpc_pass grpcs://grpc_tls_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.backend.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    grpc_ssl_certificate /etc/nginx/tls/nginx-client.crt;
    grpc_ssl_certificate_key /etc/nginx/tls/nginx-client.key;
}
```

The certificate/key here are **Nginx's identity when connecting to the backend**, not the certificate a browser sends to Nginx. The backend must trust the CA that issued the client certificate and enforce appropriate validation policies.

Do not place private keys in repositories or publicly readable config files. Protect file permissions, secret stores, and rotation workflows.

## 7. Preserving the gRPC Service Path and Routing via Location

A gRPC method typically has the path:

```text
/package.Service/Method
```

Examples:

```text
/acme.inventory.v1.Stock/GetItem
/acme.inventory.v1.Stock/UpdateItem
/grpc.health.v1.Health/Check
```

Nginx can route by prefix:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    location /acme.inventory.v1.Stock/ {
        grpc_pass grpc://inventory_backend;
    }

    location /acme.billing.v1.Payments/ {
        grpc_pass grpcs://billing_backend;

        grpc_ssl_server_name on;
        grpc_ssl_name billing.grpc.internal;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    }
}
```

### 7.1. Do Not Arbitrarily Rewrite Method Paths

With REST proxies, operators sometimes alter the URI prefix before forwarding to a backend. With gRPC, the path is the service/method identifier agreed upon by client and server. If rewritten incorrectly, the backend may return method-not-found errors or unexpected gRPC statuses.

For example, the client calls:

```text
/acme.inventory.v1.Stock/GetItem
```

The backend must receive that exact method path unless the system has an explicit gateway design that translates service/method names. Use `location` to match routes, preserve the path on `grpc_pass`, and test with `grpcurl`.

### 7.2. Exact Match or Service Prefix Match

You can match a specific method:

```nginx
location = /grpc.health.v1.Health/Check {
    grpc_pass grpc://health_backend;
}
```

Or an entire service:

```nginx
location /grpc.health.v1.Health/ {
    grpc_pass grpc://health_backend;
}
```

If you want to route all RPCs in the system through the same upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

Do not place a catch-all REST location with `proxy_pass` that matches before gRPC routes unintentionally. Verify location precedence and any regex/prefix rules in use.

## 8. Forwarding Metadata and Headers

gRPC metadata is transmitted via HTTP/2 headers. Applications commonly use metadata for:

- Authorization tokens.
- Request IDs / correlation IDs.
- Tenant or routing context.
- Trace context.
- Authenticated client identity permitted for forwarding.

Nginx provides the `grpc_set_header` directive to set or add headers sent to the gRPC upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_set_header Host $host;
    grpc_set_header X-Real-IP $remote_addr;
    grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    grpc_set_header X-Forwarded-Proto $scheme;
    grpc_set_header X-Request-ID $request_id;
}
```

`grpc_set_header` supports text and variables. If the value is an empty string, that header is not sent to the upstream. These directives are inherited from the previous configuration level if and only if the current level defines no `grpc_set_header` directives; when declaring at a lower level, review the headers you want to keep.

### 8.1. Metadata Is Not Protobuf Data

Metadata resides in HTTP/2 headers/trailers; message payloads reside inside protobuf framing. Do not confuse `grpc_set_header` with modifying fields in a protobuf message.

If a backend requires mandatory metadata, verify key names, values, HTTP/2/gRPC lowercase rules, and trust sources. Do not forward an arbitrary client header and treat it as a verified identity.

### 8.2. Authorization and Client Identity

If Nginx authenticates clients via mTLS or an upstream auth mechanism, only pass identity information to the backend when that header is **overwritten by Nginx from a verified source**. Do not trust a client-supplied header such as `X-Authenticated-User`.

For example, if a separate authentication process populates a trusted variable:

```nginx
grpc_set_header X-Authenticated-Subject $verified_subject;
```

The `$verified_subject` variable is illustrative only; it must be populated by a real authentication mechanism. Do not use a non-existent variable or raw incoming header as proof of access rights.

## 9. Upstream Groups and gRPC Load Balancing

Nginx can use an upstream group:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
    server 10.20.0.13:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

If no other algorithm is declared, Nginx uses Round Robin. You can consider `least_conn` if workload characteristics make active connection/operation counts a useful signal:

```nginx
upstream grpc_backend {
    least_conn;

    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
    server 10.20.0.13:50051;
}
```

### 9.1. Unary RPCs and Streaming RPCs Have Different Load Behavior

- **Unary RPC:** one request and one response; typically finishes relatively quickly.
- **Server streaming:** the client sends one request, and the backend returns multiple messages.
- **Client streaming:** the client sends multiple messages within one RPC.
- **Bidirectional streaming:** both sides send multiple messages within the same RPC.

A long-lived streaming RPC can pin the chosen backend for a long time. Nginx does not dispatch individual messages of the same RPC to different peers; the stream stays bound to the upstream connection selected for that RPC.

Therefore, with streaming workloads, per-request Round Robin can produce uneven stream distribution and resource utilization. `least_conn` can help in some cases, though it does not always accurately represent CPU cost or message volume.

### 9.2. Session Affinity and State

If backends store session state in local RAM, subsequent requests may need to return to the same backend. A gRPC channel/client connection does not automatically ensure business state is shared across backends.

Prefer stateless backend designs or shared state stores/replication. If affinity is required, define the key, how it behaves on node failures, and its load distribution impact. Do not assume one client HTTP/2 connection maps to a single backend across all RPCs when Nginx proxies multiple requests/streams.

### 9.3. Passive Failure Detection

Peer parameters can be set:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:50051 max_fails=2 fail_timeout=10s;
}
```

These parameters support passive failure detection based on upstream communication attempts considered failed. They are not active probes periodically sending health requests.

In a group with only one peer, marking the peer unavailable via `max_fails`/`fail_timeout` is limited; you need actual backup/alternative peers for failover.

### 9.4. Active Health Checks Do Not Appear Automatically Just Because of grpc_pass

A monitoring tool calling `grpc.health.v1.Health/Check` every few seconds can detect a failing backend and alert. However, that **does not automatically** cause Nginx OSS to remove the peer from the upstream group.

To have health state influence routing, you need a supported integration mechanism: a controller/service discovery updating upstreams, a load balancer with appropriate active health checks, or an explicit orchestration solution. Check features against the exact product/module/version.

## 10. Timeouts for gRPC and Streaming

Important directives:

| Directive | Common Default | Meaning |
|---|---:|---|
| `grpc_connect_timeout` | 60s | Time to establish a connection to the gRPC upstream |
| `grpc_send_timeout` | 60s | Maximum interval between two successive writes of a request to the upstream |
| `grpc_read_timeout` | 60s | Maximum interval between two successive reads of a response from the upstream |

Example:

```nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 90s;
}
```

`grpc_send_timeout` and `grpc_read_timeout` are intervals between two consecutive I/O operations, **not the maximum total duration of the entire RPC**.

### 10.1. Unary RPC

For short unary RPCs, choose a low connect timeout and a read timeout large enough for legitimate tail latency. If the backend takes long to process, measure DB/dependency times and client deadlines rather than just raising Nginx timeouts.

### 10.2. Streaming RPC

With server/client/bidirectional streaming, an RPC can last minutes or hours. If a stream sends no data for an interval exceeding `grpc_read_timeout`, Nginx may close the upstream connection.

When designing long streams:

- Choose a read timeout matching legitimate silent gaps.
- Use application-layer heartbeats/keepalives where appropriate.
- Account for client deadlines and cancellations.
- Ensure clients handle reconnect/resume if connections are closed.
- Measure concurrent streams and backend resources.
- Have a draining procedure during backend deployments or maintenance.

An HTTP/2 transport-level heartbeat is not necessarily equivalent to a business-level gRPC message. Distinguish TCP keepalive, HTTP/2 PING, and application-level heartbeats.

### 10.3. gRPC Deadlines and Nginx Timeouts

gRPC clients can transmit a deadline via `grpc-timeout` metadata. The deadline is the RPC's time budget according to gRPC semantics; Nginx's `grpc_read_timeout` only bounds silent intervals between upstream response reads.

For example, if a client sets a 3-second deadline while Nginx has a 90-second read timeout: the gRPC client/backend can still cancel the RPC at the deadline before Nginx times out. Conversely, Nginx can close the upstream if no data arrives within 90 seconds even if the client set a longer deadline.

Coordinate client deadlines, backend deadlines, and gateway timeouts; do not treat a proxy timeout directive as a replacement for all application-layer deadlines.

## 11. Retries and gRPC Status

Nginx provides these directives:

```nginx
grpc_next_upstream error timeout;
grpc_next_upstream_tries 2;
grpc_next_upstream_timeout 3s;
```

`grpc_next_upstream` specifies which upstream communication errors cause Nginx to try another peer. The default is typically `error timeout`.

### 11.1. Bounded Retries

- `error`: error establishing a connection, sending a request, or reading response headers.
- `timeout`: timeout during those respective steps.
- `invalid_header`: upstream returned an empty/invalid response.
- Values `http_500`, `http_502`, `http_503`, `http_504`, and `http_429` can be selected if policy considers those upstream HTTP statuses as unsuccessful attempts.
- `grpc_next_upstream_tries` limits the number of attempts.
- `grpc_next_upstream_timeout` limits the time spent on retry attempts.

HTTP status and gRPC status trailers are two different layers. Do not add `http_503` just because an RPC returns trailer `grpc-status: UNAVAILABLE`; Nginx does not automatically treat that gRPC trailer code as HTTP 503.

### 11.2. Do Not Blindly Retry RPCs with Side Effects

gRPC typically uses HTTP method `POST`. Nginx follows rules against retrying non-idempotent requests already sent to an upstream under certain conditions unless `non_idempotent` is explicitly enabled. Do not enable this option merely to boost success rates.

For example, a `CreatePayment` RPC may have recorded a transaction on backend A while the response was lost on the network. Retrying to B could create the transaction a second time.

Safe retry design requires:

- Identifying which methods are business-idempotent.
- Using idempotency keys for side-effecting operations where appropriate.
- Ensuring backends store and validate idempotency keys.
- Setting clear attempt limits and total time bounds.
- Avoiding overlapping retries in clients, Nginx, and service meshes that multiply calls into a retry storm.

### 11.3. Cannot Retry After Response Transmission to Client Has Started

Once Nginx has sent part of a response to the client, a mid-stream failure cannot be fixed by selecting another backend and replaying the whole response transparently. This is especially important for server streaming and bidirectional streaming.

Retries are most useful when failures happen early—before response data reaches the client—and the operation can be executed safely.

## 12. gRPC Health Service, Reflection, and Access Control

### 12.1. Health Checking

gRPC defines a standard service `grpc.health.v1.Health`. The `Check` method can return statuses such as `SERVING` or `NOT_SERVING`; `Watch` can stream status changes.

The health service helps monitoring and orchestrators verify readiness. However, ensure the endpoint reflects real serving capability rather than merely that the process is alive.

- `SERVING` should indicate the backend is ready to handle corresponding RPCs.
- `NOT_SERVING` is appropriate during startup, draining, or when a mandatory dependency is unavailable.
- Probes should not trigger heavy queries or impose high load when called repeatedly.

### 12.2. Server Reflection

Reflection allows tools like `grpcurl` to query a server for service/method descriptors without separate proto files. It is a development/diagnostic convenience, not a requirement for gRPC operation.

Enable reflection only on authorized endpoints. In production, restrict access via internal networks, mTLS, or appropriate policies; do not expose service metadata publicly if unnecessary.

### 12.3. Do Not Treat Health/Reflection as Authorization

A successful `Health/Check` request does not prove the caller is authorized to call `Payments/Create`. Nginx can restrict access by listener, mTLS, IP, or an auth layer; the backend must still enforce authorization per RPC.

If authenticating users via metadata tokens, ensure headers are verified and the backend checks permissions. SNI, Host, health status, or server reflection do not replace authorization.

## 13. Logging and Observing gRPC Through Nginx

Access logs can record HTTP/upstream details:

```nginx
http {
    log_format grpc_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'host="$host" '
        'protocol="$server_protocol" '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        '"$request"';

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        access_log /var/log/nginx/grpc-access.log grpc_trace;

        location / {
            grpc_pass grpc://grpc_backend;
        }
    }
}
```

Fields:

| Field | Meaning |
|---|---|
| `$server_protocol` | HTTP protocol received by Nginx, typically HTTP/2.0 for gRPC |
| `$status` | HTTP status of the response |
| `$request_time` | Request processing duration as measured by Nginx |
| `$upstream_addr` | Backend peers attempted |
| `$upstream_status` | HTTP status from upstream attempts |
| `$upstream_connect_time` | Time to connect to upstream |
| `$upstream_response_time` | Time to receive upstream response |

### 13.1. HTTP 200 Does Not Mean the RPC Succeeded

An access log entry may show:

```text
protocol="HTTP/2.0" status=200 upstream_status="200"
```

Yet the gRPC trailer may carry a non-zero `grpc-status`. Nginx must not be treated as the sole source for determining business RPC outcomes. Combine:

- Client-side `grpcurl` output and status.
- Application logs containing method, trace/request ID, and gRPC status.
- Nginx access/error logs with upstream peer and latency.
- gRPC metrics such as call counts by method/status, processing latency, and open stream counts.

### 13.2. Avoid Logging Sensitive Metadata

Do not log full Authorization metadata, cookies, protobuf payloads, or private tokens solely for troubleshooting. Log request IDs, method/path, peer, status, latency, and trace IDs when sufficient; protect logs and apply appropriate retention limits.

### 13.3. Error Logs

Errors to recognize:

- Failure to connect to backend.
- Upstream TLS handshake failure.
- Invalid upstream certificate.
- gRPC send/read timeout.
- Upstream returned invalid response.
- Failure to resolve hostname.
- No available peers.

Correlate error logs with `$upstream_addr` and the RPC timestamp; do not look solely at the final status.

## 14. Self-Contained Lab: Nginx Accepting gRPC and Forwarding to grpc:// or grpcs://

This lab uses two small backends that both provide the gRPC Health service and Server Reflection:

- Plaintext backend: `127.0.0.1:50051`.
- TLS backend: `127.0.0.1:50052`.
- Nginx plaintext-upstream frontend: `127.0.0.1:18443`.
- Nginx TLS-upstream frontend: `127.0.0.1:18444`.
- Both frontends use TLS and HTTP/2 toward clients, while each listener uses a different upstream scheme.

The lab requires Linux or an environment with Nginx supporting HTTP/2/gRPC, Go SDK, OpenSSL, and `grpcurl`. It can run inside an isolated VM/container. Do not use production ports/PIDs/certificates.

### 14.1. Prepare Directories

```bash
mkdir -p /tmp/nginx-grpc-lab/certs
mkdir -p /tmp/nginx-grpc-lab/logs
cd /tmp/nginx-grpc-lab
```

Ensure Nginx workers have permission to read certificates/keys and write logs. Backends bind only to loopback to keep the lab scoped locally.

### 14.2. Create a Go gRPC Server with Health and Reflection

Create `server.go`:

```go
package main

import (
    "flag"
    "log"
    "net"

    "google.golang.org/grpc"
    "google.golang.org/grpc/credentials"
    health "google.golang.org/grpc/health"
    healthpb "google.golang.org/grpc/health/grpc_health_v1"
    "google.golang.org/grpc/reflection"
)

func main() {
    listenAddr := flag.String("listen", "127.0.0.1:50051", "listen address")
    certFile := flag.String("tls-cert", "", "TLS certificate PEM")
    keyFile := flag.String("tls-key", "", "TLS private key PEM")
    flag.Parse()

    listener, err := net.Listen("tcp", *listenAddr)
    if err != nil {
        log.Fatalf("listen: %v", err)
    }

    options := []grpc.ServerOption{}
    if *certFile != "" || *keyFile != "" {
        if *certFile == "" || *keyFile == "" {
            log.Fatal("both tls-cert and tls-key are required")
        }

        transportCredentials, err := credentials.NewServerTLSFromFile(
            *certFile,
            *keyFile,
        )
        if err != nil {
            log.Fatalf("load TLS credentials: %v", err)
        }
        options = append(options, grpc.Creds(transportCredentials))
    }

    server := grpc.NewServer(options...)

    healthServer := health.NewServer()
    healthServer.SetServingStatus(
        "",
        healthpb.HealthCheckResponse_SERVING,
    )
    healthpb.RegisterHealthServer(server, healthServer)

    reflection.Register(server)

    log.Printf("gRPC server listening on %s", *listenAddr)
    if err := server.Serve(listener); err != nil {
        log.Fatalf("serve: %v", err)
    }
}
```

This is a minimal lab server, not a production business application. It registers the Health service and Reflection; TLS mode is enabled when both certificate and private key are passed.

Initialize the Go module and fetch dependencies:

```bash
go mod init example.test/nginx-grpc-lab
go get google.golang.org/grpc
```

Actual library versions depend on the Go SDK and execution time. For reproducible environments, pin dependency versions in `go.mod` after testing.

### 14.3. Create a Test CA

```bash
cd /tmp/nginx-grpc-lab/certs

openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout lab-ca.key \
  -out lab-ca.crt \
  -days 30 \
  -subj "/CN=Lab gRPC Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

This CA and private key are for the lab only. Do not place `lab-ca.key` in repositories or production trust stores.

### 14.4. Create a Certificate for the Nginx Frontend

Create key and CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout front.key \
  -out front.csr \
  -subj "/CN=grpc.front.test"
```

Create extension file:

```bash
cat > front.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.front.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Sign with the lab CA:

```bash
openssl x509 -req -in front.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out front.crt -days 7 -sha256 \
  -extfile front.ext
```

### 14.5. Create a Certificate for the TLS gRPC Backend

Create key and CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout backend.key \
  -out backend.csr \
  -subj "/CN=grpc.backend.test"
```

Create extension file:

```bash
cat > backend.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.backend.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Sign with the lab CA:

```bash
openssl x509 -req -in backend.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out backend.crt -days 7 -sha256 \
  -extfile backend.ext
```

Verify SAN and validity dates:

```bash
openssl x509 -in front.crt -noout -dates -ext subjectAltName
openssl x509 -in backend.crt -noout -dates -ext subjectAltName
```

### 14.6. Run Both Backends

Open a first terminal in `/tmp/nginx-grpc-lab` and run the plaintext backend:

```bash
go run server.go -listen 127.0.0.1:50051
```

Open a second terminal and run the TLS backend:

```bash
go run server.go \
  -listen 127.0.0.1:50052 \
  -tls-cert /tmp/nginx-grpc-lab/certs/backend.crt \
  -tls-key /tmp/nginx-grpc-lab/certs/backend.key
```

Both backends serve the same `grpc.health.v1.Health` service and reflection, but with different transports.

### 14.7. Test Backends Directly with grpcurl

Plaintext:

```bash
grpcurl -plaintext 127.0.0.1:50051 list
```

TLS:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.backend.test \
  127.0.0.1:50052 list
```

If the TLS command reports a certificate error, check the SAN, CA file, authority hostname, and system clock. Do not add `-insecure` as a permanent workaround.

Call Health/Check directly:

```bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
```

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.backend.test \
  -d '{"service":""}' \
  127.0.0.1:50052 \
  grpc.health.v1.Health/Check
```

Expected output shows status `SERVING`. If server reflection is inactive, `grpcurl list` cannot discover schemas; in that case, supply an appropriate proto or protoset file.

### 14.8. Complete Nginx Configuration

Save `/tmp/nginx-grpc-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-grpc-lab/nginx.pid;
error_log /tmp/nginx-grpc-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format grpc_lab
        'time="$time_iso8601" '
        'protocol="$server_protocol" '
        'host="$host" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'response="$upstream_response_time" '
        '"$request"';

    access_log /tmp/nginx-grpc-lab/logs/access.log grpc_lab;

    upstream grpc_plain_backend {
        server 127.0.0.1:50051;
    }

    upstream grpc_tls_backend {
        server 127.0.0.1:50052;
    }

    # Client -> Nginx: TLS/HTTP2
    # Nginx -> backend: grpc:// (HTTP/2 cleartext)
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name grpc.front.test;

        ssl_certificate /tmp/nginx-grpc-lab/certs/front.crt;
        ssl_certificate_key /tmp/nginx-grpc-lab/certs/front.key;

        location / {
            grpc_pass grpc://grpc_plain_backend;

            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 90s;
        }
    }

    # Client -> Nginx: TLS/HTTP2
    # Nginx -> backend: grpcs:// (TLS/HTTP2, certificate verified)
    server {
        listen 127.0.0.1:18444 ssl;
        http2 on;
        server_name grpc.front.test;

        ssl_certificate /tmp/nginx-grpc-lab/certs/front.crt;
        ssl_certificate_key /tmp/nginx-grpc-lab/certs/front.key;

        location / {
            grpc_pass grpcs://grpc_tls_backend;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.backend.test;
            grpc_ssl_verify on;
            grpc_ssl_trusted_certificate /tmp/nginx-grpc-lab/certs/lab-ca.crt;
            grpc_ssl_verify_depth 2;

            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 90s;
        }
    }
}
```

Both listeners share the same frontend certificate because both use SAN `grpc.front.test`. Listener `18443` uses a plaintext upstream; listener `18444` uses a TLS upstream and verifies the backend against the lab CA.

This is a standalone configuration for a lab instance, not a snippet to paste into an existing `http` block. If an older Nginx version does not accept `http2 on;`, use the HTTP/2 listener syntax matching that version.

### 14.9. Validate and Start Lab Nginx

```bash
nginx -t \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

`nginx -t` only tests configuration syntax and certain resources; it does not start an instance. If valid and loopback ports are free:

```bash
nginx \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

Do not launch another instance if the lab is already running. When editing configurations, always validate and reload with the exact `-c`/`-p` flags to avoid affecting production Nginx.

### 14.10. Call the Plaintext Backend Through Nginx

The client connects to Nginx over TLS, and Nginx forwards via `grpc://`:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  127.0.0.1:18443 \
  list
```

Call Health/Check:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  -d '{"service":""}' \
  127.0.0.1:18443 \
  grpc.health.v1.Health/Check
```

If successful, the client verified the frontend certificate and reached the plaintext backend through Nginx. The Nginx → backend hop remains unencrypted without TLS.

### 14.11. Call the TLS Backend Through Nginx

The client still connects to the `grpc.front.test` frontend certificate, while Nginx uses `grpcs://` and verifies the backend:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  127.0.0.1:18444 \
  list
```

Call Health/Check:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  -d '{"service":""}' \
  127.0.0.1:18444 \
  grpc.health.v1.Health/Check
```

If the upstream hop encounters a certificate error, Nginx usually logs the reason in the error log and the client may receive a gateway error. Check `grpc_ssl_name`, SAN `grpc.backend.test`, the lab CA, and `grpc_ssl_verify` before adjusting timeouts.

### 14.12. Intentionally Induce an Upstream SNI Error

In listener `18444`, temporarily change:

```nginx
grpc_ssl_name wrong.backend.test;
```

Run `nginx -t`, reload the lab instance, and call `grpcurl` again. Because the backend certificate only has SAN `grpc.backend.test`, hostname verification must fail.

Restore:

```nginx
grpc_ssl_name grpc.backend.test;
```

Validate and reload again. This test demonstrates that **TCP can connect to the right IP while TLS still fails due to hostname identity mismatch**.

### 14.13. Inspect Logs and Peers

```bash
tail -n 30 /tmp/nginx-grpc-lab/logs/access.log
tail -n 50 /tmp/nginx-grpc-lab/logs/error.log
```

Compare requests to `18443` and `18444`:

- `$upstream_addr` indicates the peer chosen by Nginx.
- `$upstream_status` indicates the upstream HTTP status.
- `$upstream_connect_time` and `$upstream_response_time` help locate connection/latency issues.
- `$status` is the final HTTP status, not necessarily reflecting the `grpc-status` trailer.

Use `grpcurl` to confirm the actual RPC status. Do not conclude an RPC succeeded solely because the access log records HTTP 200.

### 14.14. Stop the Lab

Stop the exact instance:

```bash
nginx -s quit \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

Confirm lab Nginx has stopped before cleaning up directories. Stop both Go servers by terminating those two lab processes. Never send stop signals to production PIDs.

## 15. Common Errors When Connecting grpc/grpcs

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `unknown directive "grpc_pass"` | Build/module lacks gRPC module or unexpected binary | `nginx -V`, package/module, version |
| `grpc_pass` fails with HTTP/1.1 backend | Backend does not serve gRPC/HTTP2 | Verify backend gRPC and HTTP/2 |
| Client reports protocol/HTTP2 error | Nginx listener lacks HTTP/2 or missing module | `http2 on`/version syntax, ALPN, build |
| `grpc://` connects but RPC fails | Wrong method path, missing service, or payload/schema mismatch | `grpcurl list/describe`, path and proto |
| `grpcs://` reports handshake failure | TLS protocol, cert, SNI, CA, or backend not listening on TLS | Error log, `grpc_ssl_*`, `openssl s_client` |
| Certificate verify failed | Untrusted CA or missing chain | `grpc_ssl_trusted_certificate`, backend chain |
| Certificate hostname mismatch | `grpc_ssl_name` does not match SAN | Set proper backend identity and enable SNI |
| Nginx connects to right IP but gets default cert | `grpc_ssl_server_name` is off or wrong SNI | Enable SNI, check `grpc_ssl_name` |
| Client receives HTTP 502 | Upstream connection/TLS/protocol failure | Error log, peer, connect time |
| Client receives HTTP 504 | Upstream connect/read timeout or network issue | `grpc_connect_timeout`, `grpc_read_timeout` |
| Unary RPC works, streaming disconnects | Silent gap exceeds read timeout or closed connection | Heartbeats, read timeout, stream lifecycle |
| Health Check returns SERVING while business method fails | Health endpoint does not cover that dependency/method | Readiness contract, backend logs |
| Access log status 200 while grpcurl fails | Non-zero gRPC status trailer | Read gRPC status, not just HTTP status |
| Retries cause duplicate actions | Side-effecting RPC retried after backend processed it | Idempotency key, retry policy |
| Uneven RPC distribution | Long streams, algorithm/peer state, or uneven traffic | Peer metrics, active streams, balancing |
| Reflection list fails | Backend disabled reflection or blocked it | Use proto/protoset, reflection config |
| Client sends gRPC-Web to Nginx `grpc_pass` | Client protocol is not native gRPC | Use a gRPC-Web-capable gateway/adapter |
| Nginx fails to resolve upstream hostname | DNS/resolver or wrong hostname | DNS in proper network namespace and config |
| One backend fails without trying another peer | Retry policy/tries/response started or unsafe RPC to retry | `grpc_next_upstream`, method semantics, logs |

### 15.1. Distinguishing HTTP 502/504 from gRPC Status

HTTP 502/504 generally indicates the gateway could not connect or receive an upstream response within timeout/error conditions. gRPC statuses such as `UNAVAILABLE`, `DEADLINE_EXCEEDED`, and `NOT_FOUND` are transmitted within the gRPC protocol.

An HTTP 200 with trailer `grpc-status: 14` is an RPC failure at the gRPC layer, not an HTTP 502. Determine whether the error occurred at the gateway or inside the backend application.

### 15.2. Distinguishing Frontend Errors from Upstream Errors

- If the client cannot complete TLS to Nginx: inspect frontend certificate, SNI, listener, ALPN.
- If the client completes TLS but the gRPC protocol is rejected: inspect HTTP/2 module/listener and client.
- If Nginx accepts the RPC but cannot reach the backend: inspect `grpc_pass`, upstream address, port, and network.
- If `grpcs` handshake fails: inspect SNI, certificate, CA, and upstream TLS policy.
- If the backend receives the request but returns a gRPC error: inspect method, metadata, deadline, and application logs.

## 16. Security When Proxying gRPC

### 16.1. Protect Both Hops

If sensitive data traverses the network between Nginx and the backend, consider `grpcs://` with certificate verification. TLS encrypts traffic, but only protects identity when certificate verification is enabled and configured properly.

### 16.2. Do Not Expose Reflection/Health Services More Broadly Than Needed

Reflection helps discover schemas and health services help with probes. Both are useful, yet should not be exposed publicly to all Internet clients by default. Restrict them via network controls, mTLS, or appropriate authentication policies.

### 16.3. Control Metadata

Do not forward arbitrary headers as identities. Validate tokens and permissions at the appropriate layer; if Nginx injects verified metadata, overwrite any values the client could send itself.

### 16.4. Rate Limiting and Concurrency

A gRPC stream can live long and hold resources. Consider `limit_conn` and `limit_req` in Nginx, application-side limits, per-tenant quotas, and stream/request caps. Ensure rate-limit keys come from trusted sources; NAT can cause many clients to share one IP.

### 16.5. Protect Private Keys and CAs

- Frontend/backend/client private keys must not be committed to repositories.
- CA private keys must only be used inside the PKI system.
- Trust bundles must only include approved CAs.
- Certificate renewal/rotation must be tested over the network and support rollback.
- Logs must not contain tokens or sensitive payloads.

## 17. Practice Exercises with Answers

### Exercise 1. Distinguishing the Two Schemes

Nginx accepts gRPC clients over HTTPS but uses `grpc_pass grpc://grpc_backend;`. Which hop is encrypted?

**Answer:** Client → Nginx is encrypted with TLS. Nginx → backend uses HTTP/2 cleartext because of `grpc://`. To encrypt the upstream hop, use `grpcs://` and configure certificate verification.

### Exercise 2. Backend Only Supports HTTP/1.1

Can `grpc_pass grpc://rest_backend;` be used to send RPCs to an HTTP/1.1 REST server?

**Answer:** No. `grpc://` still requires gRPC over HTTP/2. The REST server needs a protocol-translating gateway/adapter to accept calls from gRPC clients.

### Exercise 3. Upstream SNI

The upstream group is named `grpc_tls_backend`, while the backend certificate has SAN `grpc.backend.internal`. What needs to be configured?

**Answer:** Enable `grpc_ssl_server_name on;` and set `grpc_ssl_name grpc.backend.internal;`, while also enabling `grpc_ssl_verify on;` and providing the appropriate CA.

### Exercise 4. HTTP 200 Code

The access log shows HTTP 200 while `grpcurl` returns `Unavailable`. Is that a contradiction?

**Answer:** No. HTTP status and gRPC status trailers are two separate layers. An RPC can fail at the gRPC layer even when the HTTP response status is 200.

### Exercise 5. Streaming Timeout

A server stream sends a message every 20 seconds, while `grpc_read_timeout` is 15 seconds. What can happen?

**Answer:** Because the silent interval between two reads exceeds the timeout, Nginx may close the connection. Adjust the timeout appropriately or design heartbeats/messages per the application contract.

### Exercise 6. Retrying an Order-Creation RPC

Nginx has `grpc_next_upstream error timeout`. The `CreateOrder` RPC may have created the order on backend A, but the response was lost. Should `non_idempotent` be enabled to boost success rates?

**Answer:** Do not enable it blindly. It can create duplicate orders. Idempotency keys and a safe business contract are required before retrying.

### Exercise 7. Reflection Not Working

`grpcurl list` reports it cannot fetch service descriptors. Does that necessarily mean `grpc_pass` is wrong?

**Answer:** No. The backend may have disabled server reflection or blocked it. You can use a proto/protoset file to call methods; verify the Health service and actual methods separately.

### Exercise 8. HTTP/2 Frontend, gRPC Upstream

Clients use HTTP/2 to Nginx; the backend is also gRPC. Should `proxy_pass http://...` be used?

**Answer:** Use `grpc_pass` with the appropriate scheme. The gRPC module handles gRPC framing/trailers and forwards to the gRPC server. `proxy_pass` is for standard HTTP proxying.

### Exercise 9. One Backend Fails

An upstream has two peers, and one peer is unreachable. Under what conditions can Nginx try the next peer?

**Answer:** The failure must match the `grpc_next_upstream` policy, remain within allowed tries/timeout budgets, and no response data may have been sent to the client yet. The remaining peer must also be healthy.

### Exercise 10. Health Check SERVING

The Health service returns `SERVING`, yet a business method fails due to a database issue. Can you conclude the backend is completely healthy?

**Answer:** No. The health endpoint only reflects the conditions the application was designed to check. Readiness should match request requirements, without turning probes into heavy queries.

### Exercise 11. Upstream TLS with Verify Off

Nginx uses `grpcs://`, traffic is encrypted, yet `grpc_ssl_verify off;`. Is backend identity verified?

**Answer:** Not via certificate verification. You must enable verification, specify the trusted CA, and set the proper name/SNI.

### Exercise 12. Streaming and Load Balancing

A backend handles a bidirectional stream lasting 30 minutes. Will Nginx route subsequent messages to another backend as load rises?

**Answer:** No. A running RPC stream stays pinned to the selected upstream. To redistribute, the client must close/reconnect or implement application-level streaming/resume.

### Exercise 13. HTTP 503 and gRPC UNAVAILABLE

The backend returns HTTP 200 with trailer `grpc-status` set to `UNAVAILABLE`. Does adding `http_503` to `grpc_next_upstream` enable retries?

**Answer:** Not based on the gRPC trailer. `http_503` evaluates the upstream's HTTP response status and does not convert a gRPC status trailer into HTTP 503.

### Exercise 14. Client Certificate

The backend requires mTLS from Nginx. Which directives configure client identity on the upstream hop?

**Answer:** `grpc_ssl_certificate` and `grpc_ssl_certificate_key`. To verify the backend server, you still need `grpc_ssl_verify`, `grpc_ssl_trusted_certificate`, and proper SNI/name settings.

### Exercise 15. Calling via grpcurl Through Nginx

How do you test a self-signed frontend certificate issued by a lab CA while forcing authority `grpc.front.test` when connecting to loopback?

**Answer:** Use `grpcurl -cacert lab-ca.crt -authority grpc.front.test 127.0.0.1:18443 list`. `-authority` sets the HTTP/2 authority and server name used for TLS verification; `-cacert` supplies the lab root CA.

## 18. Deployment Checklist for grpc/grpcs

- [ ] Nginx binary includes `ngx_http_grpc_module` and `ngx_http_v2_module`.
- [ ] Client-facing listener supports HTTP/2 and TLS as required.
- [ ] Client → Nginx and Nginx → upstream hops are clearly defined.
- [ ] `grpc://` is used only where plaintext upstreams are acceptable under the threat model.
- [ ] `grpcs://` is configured with SNI, verification name, CA, and verify enabled.
- [ ] When using an upstream group, `grpc_ssl_name` matches the backend SAN rather than an arbitrary group name.
- [ ] Client certificate/key for upstream mTLS are protected.
- [ ] `location` matches exact service/method paths without improper path rewrites.
- [ ] Metadata is restricted, validated, and client-supplied headers are not blindly trusted.
- [ ] Connect/send/read timeouts fit both unary and streaming workloads.
- [ ] Client/backend gRPC deadlines are coordinated with gateway timeouts.
- [ ] Retries have bounded tries/timeouts and do not cause duplicate side effects.
- [ ] Long streams, draining, and reconnects during deployments are accounted for.
- [ ] Health/reflection are exposed only within authorized scopes.
- [ ] Access logs record peer, HTTP status, latency, and request ID; application logs record gRPC status.
- [ ] Both plaintext and TLS upstreams have been tested with `grpcurl`.
- [ ] Certificate mismatch, missing CA, timeouts, and unavailable backends have been tested.
- [ ] `nginx -t` passed and the right instance was reloaded.
- [ ] Actual RPCs were verified post-deploy, not merely syntax checks.

## 19. Summary

`grpc://` and `grpcs://` are the two ways Nginx connects to gRPC upstreams over HTTP/2:

- `grpc://` transmits gRPC over HTTP/2 cleartext.
- `grpcs://` transmits gRPC over HTTP/2 with TLS.

A proper deployment distinguishes frontend TLS from upstream TLS. With `grpcs://`, enable `grpc_ssl_server_name` when SNI is needed, set `grpc_ssl_name` to the certificate's hostname, enable `grpc_ssl_verify`, and provide the right CA. If the backend requires mTLS, use `grpc_ssl_certificate` and `grpc_ssl_certificate_key` for Nginx's identity on the upstream hop.

`grpc_pass` requires the HTTP/2 and gRPC modules, preserves service/method paths, forwards appropriate metadata, and applies timeouts suited to the RPC type. Streaming RPCs can hold connections long; retries cannot fix responses that have already started streaming and can cause duplicate side effects if methods are not idempotent.

A complete verification test must prove that **the client verifies the frontend, Nginx reaches the right upstream, upstream TLS is verified if using grpcs, and the RPC returns the expected gRPC status**. HTTP 200 or `nginx -t` succeeding in isolation does not prove the entire gRPC flow works.

## References

- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [gRPC — Core concepts, architecture and lifecycle](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC — Health Checking](https://grpc.io/docs/guides/health-checking/)
- [gRPC — Server Reflection](https://grpc.io/docs/guides/reflection/)
- [gRPCurl — Command-line tool for gRPC](https://github.com/fullstorydev/grpcurl)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)

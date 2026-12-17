# Passing Metadata, Client Identity, and Trace Context

## 1. Why Pass Metadata Through Nginx When Proxying gRPC?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends. With gRPC, business payloads are transmitted as messages over HTTP/2, while much of the control information and call context of an RPC is exchanged via **metadata**.

Metadata can carry:

- Authentication credentials such as bearer tokens.
- The client address as observed by the proxy.
- Request IDs to correlate logs between Nginx and backends.
- Trace context such as **traceparent** and **tracestate**.
- Tenant info, client version, or verified application context.
- Response metadata and trailers describing the RPC outcome.

When Nginx sits between clients and gRPC services, you must decide which metadata to forward, which metadata to normalize or overwrite, and which metadata to strip. Passing wrong client identity can corrupt audit logs or access policies; passing wrong trace context can break distributed traces; leaking tokens or sensitive data into logs creates security risks.

Illustrative architecture:

~~~text
gRPC client
    |
    | HTTP/2 + gRPC metadata
    v
Nginx :443
    |
    | HTTP/2 + selected/modified metadata
    v
gRPC upstream pool
    |
    +----> service-a:50051
    |
    +----> service-b:50051
~~~

Nginx can add, replace, or remove headers sent to the upstream using **grpc_set_header**. For gRPC, these application headers are seen as metadata by the server-side runtime. Nginx can also log selected HTTP request and upstream variables to aid correlation.

**Distinguish three types of identity:**

1. **Connection identity:** IP address/port of the peer connecting to Nginx or TLS client certificate.
2. **Application identity:** user, service account, tenant, or client authenticated via token/certificate/application policy.
3. **Trace identity:** request ID, trace ID, and span/parent ID used to link operations across multiple services.

These three types can be correlated in logs, but **they cannot substitute for one another**. An IP address does not prove who the user is; a request ID is not an authentication token; traceparent is not proof of identity.

### Learning Objectives

After this lesson, you will be able to:

- Explain how gRPC metadata is carried in HTTP/2 headers and trailers.
- Configure **grpc_set_header** to add, overwrite, or strip metadata sent to upstreams.
- Distinguish HTTP/2 pseudo-headers from custom gRPC metadata.
- Normalize client IPs with the Real IP module when Nginx sits behind a trusted load balancer.
- Forward Authorization, verified identities, and mTLS details without trusting client-asserted headers.
- Generate request IDs and forward W3C Trace Context.
- Understand **traceparent**, **tracestate**, binary metadata **-bin**, and header size limits.
- Configure gRPC over TLS/mTLS and verify backend certificates.
- Log, inspect metadata at the backend, diagnose errors, and practice with a test gRPC service.

## 2. Where Does gRPC Metadata Live in the Protocol?

gRPC normally runs over HTTP/2. Each RPC maps to an HTTP/2 stream. Key components:

| Component | Location in HTTP/2/gRPC | Role |
| --- | --- | --- |
| Request pseudo-headers | HTTP/2 HEADERS | Method, scheme, path, authority. |
| Initial metadata | HTTP/2 HEADERS | Authorization, trace context, and app metadata sent at RPC start. |
| Request messages | HTTP/2 DATA | Serialized and framed gRPC messages. |
| Response initial metadata | HTTP/2 HEADERS | Initial metadata from server to client. |
| Response messages | HTTP/2 DATA | Response gRPC messages. |
| Trailing metadata | HTTP/2 trailing HEADERS | RPC result such as grpc-status, grpc-message, and final metadata. |

Diagram of a unary RPC:

~~~mermaid
sequenceDiagram
    participant C as gRPC Client
    participant N as Nginx
    participant B as gRPC Backend
    C->>N: HTTP/2 HEADERS + initial metadata
    N->>B: HTTP/2 HEADERS + configured metadata
    C->>N: DATA: gRPC request message
    N->>B: DATA: gRPC request message
    B-->>N: HEADERS: response initial metadata
    N-->>C: HEADERS: response initial metadata
    B-->>N: DATA: gRPC response message
    N-->>C: DATA: gRPC response message
    B-->>N: Trailers: grpc-status + trailing metadata
    N-->>C: Trailers
~~~

With server streaming, client streaming, and bidirectional streaming, one HTTP/2 stream can hold multiple gRPC messages in one or both directions. Initial metadata typically appears at the start of the RPC; trailers terminate the RPC.

### 2.1. HTTP Status and gRPC Status Are Not the Same

A successful gRPC response typically has:

~~~text
HTTP/2 :status = 200
content-type: application/grpc
...
grpc-status: 0
~~~

If the gRPC application returns an error, the HTTP status may still be **200**, while the RPC result code is conveyed in the trailer:

~~~text
HTTP/2 :status = 200
content-type: application/grpc
...
grpc-status: 7
grpc-message: permission%20denied
~~~

Some common gRPC codes:

| grpc-status | Name | General Meaning |
| ---: | --- | --- |
| 0 | OK | RPC succeeded. |
| 1 | CANCELLED | RPC was cancelled. |
| 3 | INVALID_ARGUMENT | Invalid input. |
| 4 | DEADLINE_EXCEEDED | Deadline expired. |
| 5 | NOT_FOUND | Resource not found. |
| 7 | PERMISSION_DENIED | Insufficient permissions. |
| 8 | RESOURCE_EXHAUSTED | Quota/resource exhausted or rate-limited. |
| 13 | INTERNAL | Internal error. |
| 14 | UNAVAILABLE | Service temporarily unavailable. |
| 16 | UNAUTHENTICATED | Unauthenticated or invalid credentials. |

Do not infer **HTTP 200 = RPC succeeded**. Nginx access logs with **$status** can record 200 while the backend ended the RPC with a non-zero **grpc-status**. To know the business outcome, capture gRPC status in the application/telemetry or a system that understands gRPC trailers.

### 2.2. Metadata Differs from Protobuf Payloads

Suppose an RPC sends the message:

~~~protobuf
message GetOrderRequest {
  string order_id = 1;
}
~~~

**order_id** belongs to the protobuf payload. Information such as authorization, traceparent, or x-request-id typically belongs to **metadata**.

Metadata does not replace business data and should not contain entire request objects. Keep payloads in the protobuf schema and use metadata for call context.

## 3. Metadata Naming and Value Rules

gRPC metadata is represented as HTTP/2 header fields. According to gRPC rules:

- Key names are ASCII strings, case-insensitive; lowercase names should be sent.
- Custom keys typically consist of letters, digits, and **-**, **_**, **.**.
- Custom keys **must not start with the grpc- prefix**, as that prefix is reserved for the gRPC protocol.
- ASCII metadata uses standard keys.
- Binary metadata uses keys ending with **-bin**; values are Base64-encoded when transmitted over HTTP/2.
- Do not send header values containing CR/LF or invalid characters.
- HTTP/2 pseudo-headers begin with a colon and are managed by the transport/gRPC module.

Examples of valid custom metadata:

~~~text
authorization: Bearer eyJ...
x-request-id: 5c9e3c7a...
x-client-ip: 203.0.113.18
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: vendor=value
tenant-id: tenant-42
feature-version: v2
~~~

Example of binary metadata:

~~~text
device-context-bin: AAECAwQFBgc=
~~~

Examples of names you should not define yourself:

~~~text
grpc-user-id: 42
grpc-custom-auth: token
~~~

Keys starting with **grpc-** belong to the protocol's reserved namespace; do not define custom metadata in this namespace. Use names such as **x-user-id**, **tenant-id**, or an organization-defined namespace.

### 3.1. Binary Metadata -bin

Certain information such as binary signatures, opaque contexts, or binary data may require binary metadata. In gRPC, the key must end with **-bin** and the value must be Base64-encoded per protocol formatting.

Example byte value:

~~~text
Bytes: 00 01 02 03 04 05 06
Base64: AAECAwQFBgc=
Metadata key: device-context-bin
~~~

**grpc_set_header** accepts text/configuration variable values. If binary metadata must be passed, produce a valid Base64 value before configuring it. Do not pass raw arbitrary bytes or strings containing control characters directly into headers.

### 3.2. Metadata Has Size Limits

Metadata is transmitted in the HTTP/2 header list and may be subject to limits from the client, proxy, server, or gRPC library. gRPC guidelines suggest a default limit of roughly **8 KiB** for Request-Headers in many implementations, though actual limits vary.

Avoid putting into metadata:

- Very large JWTs or entire certificate chains.
- JSON user profiles.
- Business payloads.
- Large binary blobs.
- Long permission lists or thousands of values.

If metadata exceeds the limit, the handshake/RPC may be rejected or fail before the application handler runs. Check limits in both Nginx and the gRPC runtime.

## 4. grpc_set_header: Adding, Overwriting, or Stripping Metadata

The **grpc_set_header** directive belongs to the HTTP gRPC module:

~~~nginx
grpc_set_header field value;
~~~

It allows redefining or appending header fields sent to the gRPC upstream. The value can contain text, Nginx variables, or a combination of both. If the value is an empty string, the corresponding field is not sent to the gRPC server.

Example:

~~~nginx
location / {
    grpc_set_header x-request-id $request_id;
    grpc_set_header x-client-ip $remote_addr;
    grpc_set_header traceparent $http_traceparent;

    grpc_pass grpc://grpc_backend;
}
~~~

Meaning:

- **x-request-id** is set to the ID generated by Nginx.
- **x-client-ip** is taken from the client address recognized by Nginx.
- **traceparent** is forwarded from the incoming header if present; if the variable is empty, the field is omitted.

### 4.1. Overwriting Incoming Metadata

Suppose a client sends:

~~~http
x-client-ip: 198.51.100.99
x-user-id: administrator
~~~

Do not trust these values simply because they share names with internal metadata. If Nginx acts as a trust boundary, overwrite the client IP with the value determined by Nginx:

~~~nginx
grpc_set_header x-client-ip $remote_addr;
~~~

For user identity, only overwrite with values supplied by a trusted authentication system. Nginx does not automatically verify a JWT merely because an authorization header is present. Without an authentication step, the backend must treat tokens/identities as untrusted input.

### 4.2. Stripping Disallowed Metadata

~~~nginx
location /public.v1.PublicService/ {
    grpc_set_header x-internal-debug "";
    grpc_set_header x-legacy-user "";
    grpc_pass grpc://public_backend;
}
~~~

An empty value means that field is not forwarded to the upstream. Use this to strip unauthorized internal headers, while verifying which headers clients actually send and which ones must be kept.

### 4.3. Error-Prone Inheritance Rule

**grpc_set_header** directives are inherited from the previous configuration level **if and only if there are no grpc_set_header directives defined on the current level**.

Example:

~~~nginx
http {
    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;

    server {
        location /orders.v1.OrderService/ {
            # This directive stops parent-level grpc_set_header directives
            # from being inherited in this location.
            grpc_set_header x-client-ip $remote_addr;

            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

In the location above, do not assume **x-request-id** and **traceparent** are still sent. Once you declare **grpc_set_header** in a location, re-declare the entire set of metadata needed at that level:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;
    grpc_set_header tracestate $http_tracestate;
    grpc_set_header x-client-ip $remote_addr;

    grpc_pass grpc://orders_backend;
}
~~~

You can use an include snippet file to avoid repetition, while verifying include order and context. Do not use HTTP **proxy_set_header** directives for **grpc_pass**; the gRPC module uses **grpc_set_header**.

### 4.4. Do Not Manually Override Pseudo-Headers

gRPC/HTTP/2 uses pseudo-headers such as:

~~~text
:method
:scheme
:path
:authority
~~~

The Nginx gRPC module constructs the required fields from the request and configuration. Do not manually set **:method**, **:path**, or **:scheme** using **grpc_set_header**. If the backend requires a specific authority/virtual host, consider the **Host** field per your version and topology rather than modifying pseudo-headers arbitrarily.

## 5. Configuring Nginx to Accept gRPC Over HTTP/2

Nginx requires HTTP/2 support to accept gRPC requests. The HTTP gRPC module has been available since **Nginx 1.13.10** and requires **ngx_http_v2_module**.

Example modern TLS listener:

~~~nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

**http2 on;** is supported starting in **Nginx 1.25.1**. In older versions, configurations commonly use the **http2** parameter on **listen**, e.g. **listen 443 ssl http2;**; check your version before choosing syntax.

Requirements:

- Binary includes the HTTP/2 module.
- gRPC module is built/enabled.
- TLS and ALPN are configured properly when accepting HTTP/2 over TLS.
- Client uses gRPC over HTTP/2, not a standard HTTP/1.1 request.
- Upstream backend actually serves gRPC.

Check the build:

~~~bash
nginx -v
nginx -V 2>&1
sudo nginx -t
~~~

Look for **--with-http_v2_module** and module/build info. If Nginx is installed from vendor packages, check package/build flags in the actual environment.

### 5.1. gRPC Routing by Service/Method

A gRPC method typically has a path formatted as:

~~~text
/package.Service/Method
~~~

Examples:

~~~text
/orders.v1.OrderService/GetOrder
/orders.v1.OrderService/CreateOrder
/users.v1.UserService/GetProfile
~~~

Nginx can select locations by prefix:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}

location /users.v1.UserService/ {
    grpc_pass grpc://users_backend;
}
~~~

gRPC paths are case-sensitive per protocol. If service name, package, or method differs, requests may enter an unintended location or the backend may return unimplemented/not found errors.

### 5.2. Do Not Use proxy_pass for Standard gRPC

The configuration:

~~~nginx
location /orders.v1.OrderService/ {
    proxy_pass http://orders_backend;
}
~~~

is a standard HTTP reverse proxy, not the way to forward gRPC. Use:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}
~~~

**grpc_pass** understands gRPC transport over HTTP/2, message framing, and trailers. Do not replace it with **proxy_pass** merely because both point to a hostname/port.

## 6. Passing Request IDs for Log Correlation

A Request ID identifies a request at one layer of the system. Nginx provides the **$request_id** variable to generate a new ID and pass it to the backend.

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-request-id $request_id;
    grpc_pass grpc://orders_backend;
}
~~~

When a request passes through Nginx, the backend can log:

~~~text
request_id=6b7d2f8c...
service=OrderService
method=GetOrder
status=OK
duration_ms=18
~~~

Nginx can also log the same ID:

~~~nginx
log_format grpc_access
    'time=$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'host=$host '
    'request="$request" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/grpc-access.log grpc_access;
~~~

With the same **request_id**, operators can look up logs across Nginx and backends without relying on approximate timestamps.

### 6.1. Generate a New ID or Keep the Client-Sent ID?

There are two strategies:

- **Nginx generates an ID at the edge:** use **$request_id** as a trusted internal ID, overwriting any **x-request-id** sent by the client.
- **Preserve ID from an upstream gateway:** only when that gateway sits within the trust boundary, has validated/normalized the ID, and Nginx is configured to trust that source.

Do not allow clients to pick arbitrary request IDs if the system uses IDs for auditing, security correlation, or incident analysis. Clients might intentionally send duplicate IDs, strange characters, or spoof another request's ID.

### 6.2. A Request ID Is Not a Trace ID

**$request_id** is an ID generated by Nginx for log correlation. It does not have the structure or semantics of W3C **traceparent**. Do not use directly:

~~~nginx
# Incorrect: request_id is not a valid traceparent.
# grpc_set_header traceparent $request_id;
~~~

A single trace can contain multiple spans/requests across many services. A Request ID typically represents just one request at a single layer or hop.

## 7. Passing W3C Trace Context via gRPC Metadata

W3C Trace Context standardizes two key fields:

- **traceparent:** contains version, trace-id, parent-id, and trace-flags.
- **tracestate:** contains additional vendor-specific information; may be absent.

Example:

~~~text
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: vendorA=value1,vendorB=value2
~~~

Meaning:

| Field | Role |
| --- | --- |
| version | Trace context format version. |
| trace-id | Trace identifier across the entire system. |
| parent-id | ID of the preceding parent span/request. |
| trace-flags | Flags such as sampled. |
| tracestate | Extended key/value pairs per tracing vendor. |

A trace might traverse:

~~~text
API Gateway
   |
   v
Nginx
   |
   v
Order Service
   |
   +----> Payment Service
   |
   +----> Inventory Service
~~~

If Nginx forwards trace context, services with tracing SDKs can link their spans to the trace started at the client/gateway.

### 7.1. Configuration to Forward traceparent and tracestate

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header traceparent $http_traceparent;
    grpc_set_header tracestate $http_tracestate;
    grpc_set_header x-request-id $request_id;

    grpc_pass grpc://orders_backend;
}
~~~

**$http_traceparent** and **$http_tracestate** read header values from the incoming request to Nginx. If absent, **grpc_set_header** with an empty value omits the field.

**Nginx only forwards metadata in this example.** This configuration does not start a trace, create new spans, modify parent-id, or determine sampling policies. Those tasks belong to tracing instrumentation/SDKs or tracing gateways built for that purpose.

### 7.2. Nginx Does Not Synthesize traceparent from request_id

W3C traceparent has a specific structure. For example, version **00**:

~~~text
00-{32 hex chars trace-id}-{16 hex chars parent-id}-{2 hex chars flags}
~~~

**trace-id** and **parent-id** must not be all-zero strings. **$request_id** does not generate all these fields and does not represent a trace/span graph.

If a trace must start at the edge, use compatible tracing instrumentation (such as an OpenTelemetry module/agent or a gateway capable of creating spans and propagating context). Do not manually concatenate **$request_id** into a fake traceparent.

### 7.3. Forwarding vs. Participating

An intermediary can simply **forward** traceparent/tracestate, or a tracing system can **participate** by creating a span and updating parent-id/tracestate per the standard.

Nginx configured with **grpc_set_header traceparent $http_traceparent;** is forwarding. Backend tracing SDKs will create child spans if configured to extract metadata and instrument RPCs.

If the backend has no tracing SDK/interceptor, simply having a traceparent header in metadata is not enough to produce a distributed trace in your observability platform.

### 7.4. Validating and Protecting Trace Context

Trace headers sent by external clients may be malformed or forged. W3C requires tracing implementations to validate traceparent structure, handle invalid values, and establish trust boundaries.

Remember:

- **traceparent** is not a credential.
- **tracestate** may contain opaque vendor data; do not log it unconditionally in full.
- Do not use trace flags to decide access permissions or billing.
- Do not let clients inject arbitrary trace IDs if your organization requires trace origin integrity.
- Backend tracing SDKs should validate and handle context per W3C Trace Context.

## 8. Forwarding Client Identity and IP Addresses

Nginx can pass the client address to the backend as metadata:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header x-client-ip $remote_addr;
    grpc_set_header x-forwarded-for $remote_addr;
    grpc_set_header x-forwarded-proto $scheme;

    grpc_pass grpc://orders_backend;
}
~~~

When Nginx receives connections directly from clients, **$remote_addr** is typically the peer address Nginx observes. If Nginx sits behind a load balancer or another reverse proxy, **$remote_addr** may be the IP of the upstream proxy in front.

### 8.1. When Nginx Sits Behind a Trusted Load Balancer

If the load balancer is under trusted administration and sends **X-Forwarded-For**, you can use the Real IP module:

~~~nginx
http {
    # Trust only the exact CIDR of administered load balancers/proxies.
    set_real_ip_from 10.20.0.0/16;
    set_real_ip_from 192.0.2.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream orders_backend {
        server 10.20.1.11:50051;
        server 10.20.1.12:50051;
    }

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        location /orders.v1.OrderService/ {
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-for $remote_addr;
            grpc_set_header x-request-id $request_id;

            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

**set_real_ip_from** must contain the addresses or CIDRs of trusted proxies, not arbitrary Internet client networks. With **real_ip_recursive on**, Nginx walks the address list per trust rules to pick the last appropriate untrusted address.

The Real IP module may not be built by default; verify build options and binary documentation. If the module is not enabled, **$remote_addr** may remain the front proxy's address.

### 8.2. Do Not Trust Client-Supplied X-Forwarded-For

A malicious client can send:

~~~http
X-Forwarded-For: 127.0.0.1
~~~

If Nginx has no trusted proxy boundary and the backend trusts this value, the client can spoof an IP address. When Nginx is the direct edge, the simple safe pattern is overwriting metadata with **$remote_addr** rather than preserving untrusted header chains.

If you need to preserve a proxy chain, only use **$proxy_add_x_forwarded_for** after explicitly designing which hops are trusted and how incoming headers are sanitized. **$proxy_add_x_forwarded_for** appends the address Nginx sees to the existing X-Forwarded-For value; it does not verify prior entries.

### 8.3. IP Address Is Not User Identity

**x-client-ip** only represents the network address determined by Nginx. It does not prove:

- The user is logged in.
- The client is authorized to read an order.
- Which tenant the request belongs to.
- That a token has not expired or been revoked.
- That clients do not share a NAT/VPN/proxy.

Use IPs for auditing or network policies where appropriate, but business authentication and authorization must rely on tokens, client certificates, or other trusted identity mechanisms.

## 9. Passing Authorization and Verified Identity

gRPC metadata commonly uses the **authorization** field to send bearer tokens or credentials. Nginx can forward it:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_set_header authorization $http_authorization;
    grpc_set_header x-request-id $request_id;
    grpc_pass grpc://orders_backend;
}
~~~

Example request:

~~~text
authorization: Bearer eyJhbGciOi...
~~~

The backend must verify the token per policy: signature, issuer, audience, expiration, scope/role, and revocation status if required by the system.

**Forwarding authorization does not mean Nginx verified the token.** Unless Nginx performs a dedicated auth step, the backend remains responsible for validating tokens and permissions.

### 9.1. Do Not Trust x-user-id from Clients

Do not write:

~~~nginx
# Unsafe if the incoming header is controlled by the client.
grpc_set_header x-user-id $http_x_user_id;
~~~

and then let the backend treat it as a verified identity. Clients can send **x-user-id: admin** themselves.

If an authentication gateway sits in front of Nginx and issues identity metadata, you must:

1. Allow connections to Nginx only from the trusted gateway.
2. Have the gateway strip client-supplied identity headers.
3. Have the gateway set identity only after authentication.
4. Have Nginx accept identity only from the trusted peer/transport.
5. Have the backend trust identity metadata only from the authenticated Nginx/gateway, e.g., over a private network or mTLS.
6. Record the identity issuer clearly in logs and audits.

If Nginx receives requests directly from the Internet, forward the token for backend validation or use an explicit edge authentication mechanism.

### 9.2. Client Certificate on the Client → Nginx Hop

If the system uses mutual TLS to authenticate clients, Nginx can require client certificates:

~~~nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.com;

    ssl_certificate /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server-privkey.pem;

    ssl_client_certificate /etc/nginx/ca/client-ca.pem;
    ssl_verify_client on;

    location /orders.v1.OrderService/ {
        grpc_set_header x-client-cert-verify $ssl_client_verify;
        grpc_set_header x-client-cert-subject $ssl_client_s_dn;
        grpc_set_header x-client-cert-serial $ssl_client_serial;

        grpc_pass grpc://orders_backend;
    }
}
~~~

In the example, Nginx verifies the client certificate against the configured CA before accepting the request. **$ssl_client_verify**, **$ssl_client_s_dn**, and **$ssl_client_serial** provide verification status and client certificate details.

The backend should trust these certificate metadata fields only when requests are guaranteed to arrive from trusted Nginx. Do not allow external clients to send headers with the same names directly to the backend. Block direct backend access or use mTLS between Nginx and the backend.

### 9.3. Upstream mTLS Identity Is a Separate Matter

If Nginx must authenticate to the gRPC backend with a client certificate, that is mTLS on the Nginx → backend hop:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpcs://orders_backend;

    grpc_ssl_certificate /etc/nginx/tls/nginx-client.crt;
    grpc_ssl_certificate_key /etc/nginx/tls/nginx-client.key;

    grpc_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
    grpc_ssl_verify on;
    grpc_ssl_server_name on;
    grpc_ssl_name orders.internal.example;
}
~~~

The client certificate on the listener (**ssl_client_certificate**, **ssl_verify_client**) authenticates client → Nginx. **grpc_ssl_certificate** authenticates Nginx to the gRPC backend. The two hops have distinct CAs, keys, and purposes.

## 10. Complete gRPC Metadata Configuration in a Location

The example below combines HTTP/2, upstream, request ID, trace context, and client info determined by Nginx.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream orders_grpc {
        least_conn;

        server 10.20.1.11:50051 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:50051 max_fails=2 fail_timeout=10s;
    }

    log_format grpc_access
        'time=$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_response_time="$upstream_response_time"';

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        ssl_certificate /etc/nginx/tls/grpc-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc-privkey.pem;

        access_log /var/log/nginx/grpc-access.log grpc_access;

        location /orders.v1.OrderService/ {
            grpc_pass grpc://orders_grpc;

            # Internal Request ID generated by Nginx.
            grpc_set_header x-request-id $request_id;

            # Network identity as seen by Nginx.
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-proto $scheme;

            # Forward W3C trace context if sent by the request.
            grpc_set_header traceparent $http_traceparent;
            grpc_set_header tracestate $http_tracestate;

            # Forward bearer token for backend verification.
            grpc_set_header authorization $http_authorization;

            grpc_connect_timeout 3s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;
        }
    }
}
~~~

This is an illustrative template. Before deploying, replace hostnames, certificates, IPs, ports, and CAs with real values; decide whether trusted proxies exist; restrict backend access; verify module/build; and verify logs do not expose tokens.

### 10.1. Why Not proxy_set_header?

**grpc_pass** uses the **ngx_http_grpc_module** module, so use **grpc_set_header** to edit metadata/headers sent to the gRPC upstream. **proxy_set_header** belongs to the HTTP proxy module and is not the directive for modifying metadata in the gRPC module.

### 10.2. Why Are Timeouts Still Needed?

- **grpc_connect_timeout**: bounds the time to establish the upstream connection.
- **grpc_send_timeout**: interval between successive writes of requests to the upstream.
- **grpc_read_timeout**: interval between successive reads of responses from the upstream.

Send/read timeouts are not the maximum total time for the entire RPC. With streaming RPCs, messages may be sent periodically over a long period; if no data arrives within the read timeout, Nginx may close the connection. The gRPC deadline sent by the client via **grpc-timeout** is a separate concept belonging to the RPC's time budget.

## 11. gRPC Over TLS and Backend Verification

When the backend supports gRPC over TLS, use the **grpcs://** scheme:

~~~nginx
upstream secure_orders {
    server orders-1.internal.example:8443;
    server orders-2.internal.example:8443;
}

location /orders.v1.OrderService/ {
    grpc_pass grpcs://secure_orders;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    grpc_ssl_verify_depth 3;

    grpc_set_header x-request-id $request_id;
    grpc_set_header traceparent $http_traceparent;
}
~~~

Directives:

- **grpc_pass grpcs://...**: uses gRPC over TLS on the upstream hop.
- **grpc_ssl_server_name on**: sends SNI when establishing TLS to the backend.
- **grpc_ssl_name**: name used for SNI and certificate verification; defaults to the host from grpc_pass.
- **grpc_ssl_verify on**: enables verification of the backend certificate.
- **grpc_ssl_trusted_certificate**: CA trust bundle used to verify certificates.
- **grpc_ssl_verify_depth**: chain verification depth.

Do not turn off **grpc_ssl_verify** merely to bypass certificate errors. Fix SAN, SNI, CA chain, or hostname to match the backend.

### 11.1. HTTP/2 and TLS on Both Sides

There can be two hops:

~~~text
gRPC client -- HTTP/2 + TLS --> Nginx
Nginx -- HTTP/2 + TLS --> gRPC backend
~~~

If Nginx terminates TLS at the edge but uses **grpc://** to the backend, the second hop is unencrypted HTTP/2 on the backend network. If using **grpcs://**, Nginx establishes TLS to the backend and must verify server identity.

Client → Nginx TLS does not protect data on the Nginx → backend hop. Choose a model based on network boundaries, data sensitivity, and security policy.

## 12. Response Metadata and Trailers

Metadata does not travel only from client to backend. A gRPC server can send:

- **Initial metadata:** sent before response messages.
- **Trailing metadata:** sent when the RPC completes.
- **grpc-status / grpc-message:** RPC outcome details in trailers.

The Nginx gRPC module forwards trailer fields received from the upstream to the client without interpreting their content. Some response headers are hidden by default, such as **Date**, **Server**, and **X-Accel-*** headers; if you need to allow passing a hidden field, consider **grpc_pass_header** after assessing risks.

For example, the backend may send trailing metadata:

~~~text
grpc-status: 0
x-server-region: ap-southeast-1
x-operation-id: op-12345
~~~

Client applications receive trailers via their language's gRPC API. Do not confuse trailers with initial HTTP response headers.

### 12.1. Nginx Access Logs Do Not Automatically Read All gRPC Trailers

Standard Nginx access logs have variables such as **$status**, **$upstream_status**, **$request_time**, and **$upstream_addr**. These variables are useful for diagnosing HTTP transport and upstreams, but do not assume **$status** equals **grpc-status**.

For example, an RPC has HTTP status 200 and gRPC status 7 (**PERMISSION_DENIED**). Counting only HTTP 5xx may make a dashboard show requests succeeding even though the application denied them.

To observe gRPC status, log in gRPC server/client interceptors or OpenTelemetry instrumentation. Request IDs can join application logs with Nginx access logs.

## 13. Trace IDs and Distributed Trace Structure

A trace typically contains multiple spans:

~~~mermaid
flowchart LR
    A["API Gateway<br/>span A"]
    N["Nginx edge<br/>forward context"]
    B["Order Service<br/>span B"]
    C["Payment Service<br/>span C"]
    D["Inventory Service<br/>span D"]
    A --> N --> B
    B --> C
    B --> D
~~~

Nginx in a basic configuration can forward context, while instrumented services create spans. A shared trace ID helps find all related operations.

### 13.1. Request ID and Trace ID in Logs

A sample application log entry:

~~~text
request_id=6b7d2f8c
trace_id=0af7651916cd43dd8448eb211c80319c
span_id=b7ad6b7169203331
service=orders
method=GetOrder
grpc_status=0
duration_ms=18
~~~

- **request_id:** identifier generated by Nginx/gateway for the request at the edge.
- **trace_id:** trace identifier spanning multiple services.
- **span_id:** identifier for one operation within the trace.
- **grpc_status:** RPC outcome at the gRPC layer.

Log both request ID and trace context when available, but do not replace trace ID with request ID. A single trace may encompass multiple distinct RPCs/request IDs.

### 13.2. Do Not Use Trace Metadata for Security Decisions

**traceparent** and **tracestate** serve observability. Do not use them as access permissions, tenant IDs, or proof of user login. Clients can send arbitrary traceparent values; the sampling flag is not a security policy either.

### 13.3. Privacy and Sensitive Data

**tracestate** may contain vendor-specific data. Do not stuff emails, usernames, account numbers, or personal data into trace context. Do not log authorization tokens, cookies, or sensitive binary metadata.

If correlation by user is needed, use pseudonymous/opaque identifiers per policy, with proper access control and retention on the tracing system.

## 14. Controlling Metadata Across Trust Boundaries

A proxy should classify metadata into groups:

| Group | Examples | Policy |
| --- | --- | --- |
| gRPC protocol | content-type, te, grpc-timeout, grpc-encoding | Managed by gRPC runtime/module; do not fabricate grpc-* fields arbitrarily. |
| Authentication | authorization | Forward intentionally; verified by backend or auth gateway. Do not log tokens. |
| Client network | x-client-ip, x-forwarded-for | Take only from verified $remote_addr or trusted proxy chain. |
| Request correlation | x-request-id | Generate/normalize at edge; log the same value. |
| Distributed trace | traceparent, tracestate | Forward/validate per tracing policy; do not treat as identity. |
| Application identity | tenant-id, x-user-id | Trust only if authenticated and issued by a trusted component. |
| Binary context | device-context-bin | Use only when needed; Base64, size-bounded, and content-checked. |

### 14.1. Preventing Identity Header Spoofing

An architectural pattern:

~~~text
Internet client
     |
     v
Trusted auth gateway
     |
     | verified identity metadata
     v
Nginx gRPC edge
     |
     | mTLS / private network
     v
gRPC backend
~~~

If the gateway authenticates the user and attaches **x-authenticated-user**, Nginx should trust that header only when connections arrive from the authenticated gateway and other access paths are blocked. The backend must also verify requests come from trusted Nginx/gateway.

No **grpc_set_header** directive by itself turns a client-sent string into a verified identity.

### 14.2. Limiting Metadata Count and Size

- Send only metadata the backend actually needs.
- Avoid repeating multiple values for the same key if the application lacks handling rules.
- Keep tokens compact and avoid putting full profiles in headers.
- Enforce appropriate header list size limits on client, proxy, and server.
- Handle binary metadata with **-bin** and Base64.
- Do not write sensitive metadata into logs or tracing attributes without justification.

## 15. Logging and Diagnostics at Nginx

A gRPC-oriented access log:

~~~nginx
http {
    log_format grpc_observe
        'time=$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'request="$request" '
        'http_status=$status '
        'upstream="$upstream_addr" '
        'upstream_http_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;

        server_name grpc.example.com;

        access_log /var/log/nginx/grpc-access.log grpc_observe;

        location /orders.v1.OrderService/ {
            grpc_set_header x-request-id $request_id;
            grpc_set_header traceparent $http_traceparent;
            grpc_pass grpc://orders_backend;
        }
    }
}
~~~

Variables to observe:

| Variable | Meaning |
| --- | --- |
| **$request_id** | Request ID generated by Nginx. |
| **$remote_addr** | Client address as adjusted by the Real IP module if enabled. |
| **$request** | Request line, including the gRPC method path. |
| **$status** | Final HTTP status returned by Nginx. |
| **$upstream_addr** | Upstream addresses selected/attempted. |
| **$upstream_status** | HTTP status from upstream per attempt. |
| **$upstream_connect_time** | Time to connect to upstream. |
| **$upstream_header_time** | Time to receive response headers. |
| **$upstream_response_time** | Time to receive upstream response. |
| **$request_time** | Total request duration at Nginx. |

Nginx error logs can reveal connection failures, timeouts, TLS errors, upstream resets, or invalid response headers. Correlate with gRPC backend logs to obtain method, request ID, trace ID, gRPC status, and processing time.

### 15.1. Do Not Log All Metadata

Do not use debug logs or arbitrary log formats to dump all request headers. Authorization, cookies, client certificate details, tokens, personal data, and **tracestate** can be sensitive.

Log only selected fields such as request ID, normalized client IP, service/method, upstream, HTTP status, and timings. Log gRPC status in the application per security policy.

### 15.2. Distinguishing HTTP Transport Errors from RPC Errors

| Symptom | Possible Layer | Where to Check |
| --- | --- | --- |
| HTTP 502 | Nginx failed to communicate with upstream or invalid response | Nginx error log, backend listener, TLS, network. |
| HTTP 504 | Upstream communication timeout | grpc_connect_timeout, grpc_send_timeout, grpc_read_timeout, backend logs. |
| HTTP 200 + grpc-status 7 | Transport succeeded, application denied permission | gRPC server logs/interceptors, authorization metadata. |
| HTTP 200 + grpc-status 14 | RPC unavailable | gRPC status/trailers, backend health, retry policy. |
| HTTP 415 | Content-Type is not valid gRPC or request hit wrong endpoint | Client protocol, route, gRPC module. |
| HTTP 404 | Wrong service/method path or location | /package.Service/Method, location, server registration. |
| Deadline exceeded | Client deadline or timeout at a layer | gRPC client deadline, Nginx timeouts, backend processing. |
| Metadata too large | Header list exceeded a component's limit | Client, Nginx, gRPC server header limits. |

## 16. Lab: Forwarding Metadata, Request ID, and Trace Context to a Backend

The lab needs a gRPC backend capable of reading metadata and logging it. Nginx acts as an HTTP/2 edge on loopback, then proxies to the gRPC backend.

### 16.1. Prerequisites

- Nginx with **ngx_http_v2_module** and **ngx_http_grpc_module**.
- A test gRPC server listening at **127.0.0.1:50051**.
- Server exposes an example method **orders.v1.OrderService/GetOrder**.
- Server reads initial metadata and logs **x-request-id**, **x-client-ip**, **traceparent**, **tracestate**.
- Nginx listens on **127.0.0.1:8443**.
- Lab TLS certificate for **localhost**, or adapt configuration for an appropriate test environment.

Addresses/ports are illustrative values. Do not use lab domains/certificates in production.

### 16.2. Lab Nginx Configuration

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    upstream grpc_lab_backend {
        server 127.0.0.1:50051;
    }

    log_format grpc_lab
        'request_id=$request_id '
        'remote=$remote_addr '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    server {
        listen 127.0.0.1:8443 ssl;
        http2 on;

        server_name localhost;

        ssl_certificate /etc/nginx/tls-lab/server.crt;
        ssl_certificate_key /etc/nginx/tls-lab/server.key;

        access_log /var/log/nginx/grpc-lab-access.log grpc_lab;

        location /orders.v1.OrderService/ {
            grpc_pass grpc://grpc_lab_backend;

            grpc_set_header x-request-id $request_id;
            grpc_set_header x-client-ip $remote_addr;
            grpc_set_header x-forwarded-proto $scheme;

            grpc_set_header traceparent $http_traceparent;
            grpc_set_header tracestate $http_tracestate;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 30s;
        }
    }
}
~~~

This configuration uses HTTP/2 TLS on client → Nginx and unencrypted gRPC on Nginx → backend. In production environments, evaluate encrypting the backend hop and use **grpcs://** if TLS is needed.

### 16.3. Validate and Load Configuration

~~~bash
nginx -v
nginx -V 2>&1

sudo nginx -t
sudo nginx -s reload
~~~

Only reload the lab instance after syntax validation succeeds. If using an Nginx container or custom binary, run commands inside that exact environment.

### 16.4. Call RPC with Metadata

With a test gRPC client supporting metadata, call:

~~~bash
grpcurl -insecure \
  -H 'x-test-client: lab' \
  -H 'traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01' \
  -H 'tracestate: lab=example' \
  localhost:8443 \
  orders.v1.OrderService/GetOrder
~~~

Request body syntax depends on the protobuf service; if the method requires a message, pass the appropriate JSON body. **-insecure** is only suitable for self-signed certificates in a lab, never for production TLS verification.

### 16.5. Inspect Metadata at the Backend

The backend should log the received metadata, for example:

~~~text
x-request-id: 9c1f...
x-client-ip: 127.0.0.1
x-forwarded-proto: https
traceparent: 00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01
tracestate: lab=example
~~~

**x-request-id** is generated by Nginx; **traceparent** and **tracestate** are forwarded from the client in the lab. Nginx does not create trace spans just because these headers are present.

Correlate **x-request-id** in the backend log with the Nginx access log. Check HTTP status and gRPC status separately.

### 16.6. Test Overwriting Client Metadata

Send additionally:

~~~text
x-client-ip: 203.0.113.99
~~~

If Nginx sets:

~~~nginx
grpc_set_header x-client-ip $remote_addr;
~~~

the backend must receive the address as observed by Nginx, not the client-asserted value. This test demonstrates why identity metadata must be normalized at the trust boundary.

### 16.7. Test Stripping Metadata

Add:

~~~nginx
grpc_set_header x-test-client "";
~~~

Then invoke the RPC again. The backend no longer receives **x-test-client**. Note that an empty **grpc_set_header** directive removes the field from requests sent to the upstream.

### 16.8. Test Invalid Trace Context

Send a malformed **traceparent**. Nginx in a basic configuration may forward this value; the backend tracing SDK must validate and handle it per W3C Trace Context. Nginx does not parse traceparent structure in this example.

Do not use malformed trace headers to test production. Perform this in a lab and observe backend tracing behavior.

## 17. Troubleshooting: Metadata, Identity, and Trace Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Backend does not receive x-request-id | grpc_set_header unset or lost via location inheritance | Inspect effective config and re-declare headers in location. |
| Backend receives load balancer IP | Nginx lacks Real IP config or does not trust proxy properly | Check set_real_ip_from, real_ip_header, module build, and $remote_addr. |
| Backend receives spoofed IP from client | Forwarding untrusted X-Forwarded-For verbatim | Overwrite with normalized $remote_addr or trust only verified proxy chains. |
| Backend receives client-set x-user-id | Missing authentication/identity overwrite step | Backend validates tokens; accept identity only from authenticated gateways. |
| Trace splits into two traces | Traceparent not forwarded, overwritten, or SDK does not read metadata | Compare traceparent, tracing interceptors, and trace exporters per service. |
| Invalid traceparent | Client sent malformed format or value was altered | Validate per W3C; ignore/restart trace per SDK policy. |
| Traceparent arrives without spans | Header forwarded only; backend not instrumented | Enable tracing SDK/interceptor; Nginx does not auto-create spans. |
| HTTP 200 yet RPC fails | Non-zero gRPC status in trailers | Check gRPC server/client logs, not just $status. |
| Binary metadata fails to parse | Key does not end with -bin or invalid Base64 value | Check binary metadata rules and runtime. |
| Header too large | Token/tracestate/custom metadata exceeds limit | Shrink size and check client/proxy/server limits. |
| grpc_set_header unknown directive | Missing gRPC module or incompatible build | Check nginx -V, package/module, and nginx -t. |
| HTTP/2 handshake fails | Missing HTTP/2 module, TLS/ALPN, or H2 disabled on listener | Check http2 on, certificate, OpenSSL, and build flags. |
| gRPC returns 404 | Wrong service/method path or location | Check /package.Service/Method and backend registration. |
| gRPC returns 415 | Client sends content-type other than application/grpc | Verify client uses proper gRPC protocol. |
| Backend TLS verify fails | CA, SAN, SNI, or hostname mismatch | Check grpc_ssl_name, grpc_ssl_server_name, trusted certificate. |
| Metadata at http/server missing in location | Location has its own grpc_set_header so parent level is not inherited | Re-declare full set of required metadata. |
| Tokens appear in logs | Raw headers logged or sensitive debug data | Strip authorization/cookies from logs, restrict debug and retention. |

### Diagnostic Procedure

1. Determine whether the client is calling the proper HTTP/2 gRPC endpoint or HTTP/1.1/REST.
2. Run **nginx -V** and **nginx -t** to verify modules/build.
3. Check whether the location matches the service/method path.
4. Confirm **grpc_pass** points to the right upstream.
5. Inspect **grpc_set_header** at http/server/location levels and inheritance rules.
6. Verify metadata keys are valid, lowercase, and do not arbitrarily use the grpc- prefix.
7. Cross-check **$remote_addr**, trusted proxy chain, and Real IP configuration.
8. Verify tokens/identities at the backend, not merely whether metadata arrived.
9. Compare request IDs in Nginx and backend logs.
10. Compare traceparent/tracestate across services and inspect tracing SDKs.
11. Distinguish HTTP status from **grpc-status** in trailers.
12. If upstream TLS fails, check SNI, certificate name, CA trust, and client certificate.
13. Check header sizes, timeouts, logs, and connection limits.
14. Do not log full sensitive metadata while debugging.

## 18. Practice Exercises and Self-Check Questions

### Exercise 1. Adding Metadata with grpc_set_header

Given a location:

~~~nginx
location /orders.v1.OrderService/ {
    grpc_pass grpc://orders_backend;
}
~~~

Add:

- **x-request-id** generated by Nginx.
- **x-client-ip** from the normalized client address.
- **traceparent** and **tracestate** if sent by the client.
- **authorization** for the backend to verify the token itself.

Explain which fields are generated by Nginx, which are forwarded, and which must not be considered pre-authenticated.

### Exercise 2. grpc_set_header Inheritance

At the **http** level, **x-request-id** and **traceparent** are configured. At the location level, **x-client-ip** is added. Why might the backend only receive **x-client-ip**? Rewrite the location so all required metadata is sent.

### Exercise 3. Handling IPs Behind a Load Balancer

An Nginx instance receives requests from a load balancer at **10.20.0.10**; the X-Forwarded-For header contains **198.51.100.25**. Write the **set_real_ip_from**, **real_ip_header**, **real_ip_recursive** configuration and explain why arbitrary Internet addresses sending X-Forwarded-For must not be trusted.

### Exercise 4. Distinguishing Request ID from traceparent

A colleague writes:

~~~nginx
grpc_set_header traceparent $request_id;
~~~

Explain why this is incorrect. Write how to generate a request ID and how to forward W3C trace context separately.

### Exercise 5. HTTP 200 Yet gRPC Error

Nginx access logs record status 200 while the client reports **PERMISSION_DENIED**. Explain the difference between HTTP status and gRPC status, and identify where to inspect trailers and application logs.

### Exercise 6. Binary Metadata

An application wants to pass 7 binary bytes in metadata. Choose a key with the **-bin** suffix, compute/verify Base64, and explain why raw bytes must not be placed into **grpc_set_header**.

### Exercise 7. Two-Hop mTLS

Design two hops:

1. Client authenticates to Nginx using a client certificate.
2. Nginx authenticates to the gRPC backend using a different client certificate.

State the roles of **ssl_client_certificate**, **ssl_verify_client**, **grpc_ssl_certificate**, **grpc_ssl_certificate_key**, **grpc_ssl_trusted_certificate**, **grpc_ssl_verify**, and SNI.

### Exercise 8. Broken Trace

The client sends a valid traceparent, Nginx forwards it, yet the backend starts a new trace. Propose hypotheses involving interceptors, metadata key casing, SDK propagation format, trust policy, and trace exporters. Distinguish Nginx forwarding errors from instrumentation errors.

### Exercise 9. Metadata Spoofing

A client sends:

~~~text
x-user-id: admin
x-client-ip: 127.0.0.1
traceparent: 00-00000000000000000000000000000000-0000000000000000-01
~~~

Analyze which fields can be spoofed, which are invalid, and how the backend/Nginx must handle them so permissions are never granted based on self-asserted metadata.

### Self-Check Questions

1. In which HTTP/2 component is gRPC metadata transmitted?
2. How do initial metadata and trailing metadata differ?
3. Why does HTTP 200 not prove an RPC succeeded?
4. What is **grpc_set_header** used for?
5. What effect does an empty value in **grpc_set_header** have?
6. Why does `grpc_set_header` in a location drop inheritance of same-type directives from parent levels?
7. Why should custom metadata not start with **grpc-**?
8. What suffix must binary metadata use and how is it encoded?
9. How does **$remote_addr** change when the Real IP module is enabled?
10. Why should X-Forwarded-For be trusted only from trusted proxies?
11. Why is an IP address not a user identity?
12. Does forwarding **authorization** mean Nginx verified the JWT?
13. How does **x-request-id** differ from trace-id and span-id?
14. Which fields make up a W3C traceparent?
15. Does Nginx automatically create a span just by forwarding traceparent?
16. Why should trace flags not be used for access permissions?
17. How does **grpc_pass** differ from **proxy_pass**?
18. Why does gRPC require HTTP/2 support?
19. How do **grpc://** and **grpcs://** differ on the upstream hop?
20. What does Nginx need to verify a gRPC backend certificate?
21. Why must gRPC status be logged in the application rather than only counting HTTP 5xx?
22. Which metadata should not be written to access logs?

## 19. Key Takeaways

- gRPC metadata consists of key/value pairs attached to an RPC and carried via HTTP/2 headers; trailers carry the RPC result and final metadata.
- **HTTP status 200 does not imply gRPC status OK**. Inspect **grpc-status** in trailers and application logs.
- **grpc_set_header** adds, overwrites, or strips headers/metadata sent to the gRPC upstream. An empty value removes the field.
- **grpc_set_header** directives in a location drop inheritance of all same-type directives from parent levels; declare all needed metadata in the location.
- Custom metadata should use lowercase ASCII keys and not start with **grpc-**. Binary metadata uses the **-bin** suffix and Base64.
- Network identity, application identity, and trace identity are three distinct concepts. Do not trust **x-user-id** or **x-client-ip** asserted by clients.
- When behind a load balancer, trust address headers only from peers declared in **set_real_ip_from**; the Real IP module must be built/enabled.
- **$request_id** is useful for joining logs, not as a W3C traceparent. Forward **traceparent/tracestate** separately and use a tracing SDK to create spans.
- Forwarding authorization does not verify tokens. The backend or an auth gateway must check signatures, issuer, audience, expiration, and permissions.
- For TLS upstreams, use **grpcs://**, SNI, verification name, CA trust, and enable **grpc_ssl_verify** per policy.
- The Nginx gRPC module needs HTTP/2 support. Verify binary, **http2** syntax, and modules before deploying.
- Nginx logs show HTTP transport/upstream details; gRPC server/client logs and tracing instrumentation reveal full RPC status, business metadata, and trace spans.

### Official References

- Nginx — HTTP gRPC module (grpc_pass, grpc_set_header, timeouts, TLS): https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — HTTP/2 module: https://nginx.org/en/docs/http/ngx_http_v2_module.html
- Nginx — Real IP module (set_real_ip_from, real_ip_header): https://nginx.org/en/docs/http/ngx_http_realip_module.html
- gRPC — Metadata: https://grpc.io/docs/guides/metadata/
- gRPC — gRPC over HTTP/2 protocol: https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md
- W3C — Trace Context: https://www.w3.org/TR/trace-context/

Addresses, certificates, tokens, and metadata in examples are illustrative data. When deploying, cross-check actual Nginx versions, gRPC runtimes, and tracing SDKs; define clear trust boundaries before letting backends trust any identity metadata.

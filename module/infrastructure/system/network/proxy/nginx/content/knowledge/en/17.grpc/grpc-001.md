# Relationship Between gRPC, HTTP/2, and the ngx_http_grpc_module Module

A gRPC application calls the `helloworld.Greeter/SayHello` method through an Nginx reverse proxy. The operator opened HTTPS on port 443 and added `proxy_pass http://grpc_backend;`, but the client reports a protocol error or receives HTTP 404. The reason is that gRPC is not a standard HTTP request with a JSON body: the gRPC protocol is mapped onto HTTP/2, using HEADERS, DATA frames, and trailers according to its own conventions. Nginx must use **`grpc_pass` in the `ngx_http_grpc_module` module** to forward this type of request properly.

HTTP/2 is the transport foundation of traditional gRPC. An RPC is represented by an HTTP/2 stream; method information and metadata reside in HEADERS, messages are framed in DATA, and the RPC result is sent in the `grpc-status` trailer. Multiple RPCs can run concurrently over a single HTTP/2 connection. Therefore, HTTP/2 and gRPC are closely related but are not the same thing: HTTP/2 provides streams/frames and transport, whereas gRPC defines RPC methods, serialization, metadata, status, and call lifecycle.

This lesson belongs to the **gRPC** chapter of the `NETWORK_PROXY_NGINX` module. The module covers practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; the content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends. This lesson focuses on explaining **how gRPC operates over HTTP/2 and how Nginx uses the `ngx_http_grpc_module` module to receive and forward RPCs**, along with limitations around routing, timeouts, retries, TLS, and streaming.

After studying this lesson, you will be able to:

- Distinguish gRPC, HTTP/2, Protocol Buffers, and `ngx_http_grpc_module`.
- Describe how an RPC is mapped to an HTTP/2 stream, HEADERS, DATA, and trailing HEADERS.
- Explain the four RPC types: unary, server streaming, client streaming, and bidirectional streaming.
- Identify `content-type`, `:path`, `te: trailers`, `grpc-timeout`, and `grpc-status`.
- Check whether Nginx supports HTTP/2 and the gRPC module.
- Configure client-facing HTTP/2, `grpc_pass` to an HTTP/2 backend, and `grpcs://` for an upstream with TLS.
- Distinguish HTTP status codes from gRPC status codes in trailers.
- Design timeouts, deadlines, retries, load balancing, and error observability suitable for RPCs and streaming.
- Practice with a sample gRPC server, Nginx, and `grpcurl` to verify the RPC path.

## 1. What Is gRPC and What Problem Does It Solve?

gRPC is a Remote Procedure Call (RPC) framework. A client application calls a method defined by a service on another machine through a stub/client generated from an API definition. Application developers work with method calls and data types, while the gRPC library handles message transmission, encoding, stream management, and RPC status handling.

A service can be defined in a `.proto` file:

```protobuf
syntax = "proto3";

package helloworld;

service Greeter {
    rpc SayHello (HelloRequest) returns (HelloReply);
}

message HelloRequest {
    string name = 1;
}

message HelloReply {
    string message = 1;
}
```

From this definition, the Protocol Buffers compiler (`protoc`) together with a language-specific plugin generates client and server code. The server implements the `SayHello` method; the client uses the stub to call the corresponding method.

### 1.1. Protocol Buffers Is the Default, Not HTTP/2

gRPC commonly uses Protocol Buffers (protobuf) as:

- **IDL (Interface Definition Language):** describes services, RPC methods, requests, and responses.
- **Message serialization:** represents data as a byte stream for transmission over the network.

These two roles are distinct. gRPC uses protobuf by default, though the protocol can support other serialization formats depending on the agreed implementation and content type.

HTTP/2 does not understand the `name` field in protobuf, nor does it know what logic `SayHello` should execute. HTTP/2 only transports bytes and headers/frames. The gRPC server decodes the message, invokes the handler, and encodes the response.

### 1.2. How Does gRPC Differ from REST/JSON?

| Aspect | Common REST API | gRPC |
| --- | --- | --- |
| Model | Resources and HTTP methods | Services and RPC methods |
| Common payload | JSON | Binary protobuf |
| Common transport protocol | HTTP/1.1 or HTTP/2 | HTTP/2 |
| API definition | OpenAPI, schema, or documentation | `.proto` file |
| Client/server code | Can be hand-written or code-generated | Usually generated from `.proto` |
| Streaming | Can use SSE/WebSocket or custom mechanisms | Streaming is defined in the RPC |
| Application error result | Usually based on HTTP status and body | gRPC status, usually in HTTP/2 trailers |
| Browser | Supported directly via fetch/XHR | Native gRPC requires HTTP/2 and libraries; browsers typically need gRPC-Web |

gRPC is well suited for service-to-service communication requiring strict contracts, strong data typing, streaming, or multi-language code generation. REST/JSON remains useful for public APIs, browsers, and simple integrations. Choosing a protocol depends on clients, operations, observability, versioning, and compatibility requirements.

## 2. Four RPC Types in gRPC

gRPC defines four method types:

| RPC Type | Client sends | Server returns | Example |
| --- | --- | --- | --- |
| Unary | One request | One response | Fetching a user profile |
| Server streaming | One request | A stream of responses | Watching processing status |
| Client streaming | A stream of requests | One response | Sending multiple telemetry samples |
| Bidirectional streaming | A stream of requests | A stream of responses | Two-way data synchronization |

### 2.1. Unary RPC

The client sends one message and receives one message:

```protobuf
rpc SayHello (HelloRequest) returns (HelloReply);
```

This is the type closest to a regular function call. Even with a single request/response, it still travels over an HTTP/2 stream and uses gRPC framing.

### 2.2. Server Streaming RPC

The client sends one request, and the server returns multiple messages:

```protobuf
rpc WatchStatus (WatchRequest) returns (stream StatusUpdate);
```

For example, a client requests to watch a job, and the server sends each status update. The RPC completes only when the server ends the stream and sends the final status.

### 2.3. Client Streaming RPC

The client sends multiple messages, and the server aggregates them and returns a single response:

```protobuf
rpc UploadSamples (stream Sample) returns (UploadSummary);
```

For example, a device sends multiple measurement samples in one RPC call. The server can process each message as it arrives and only return a summary when the client finishes sending.

### 2.4. Bidirectional Streaming RPC

Both the client and server send multiple messages within the same RPC:

```protobuf
rpc Chat (stream ChatMessage) returns (stream ChatMessage);
```

The two stream directions operate independently. Client and server can read/write interleaved according to application logic; message ordering within each direction is preserved per stream.

**Consequence for proxies:** a streaming RPC can be long-lived and carry many messages after being established. Nginx selects an upstream when processing the RPC, but cannot migrate an in-progress stream to another backend while preserving the conversation state.

## 3. HTTP/2 Provides the Transport Foundation for gRPC

Traditional gRPC is mapped onto HTTP/2. Key concepts:

- **Connection:** an HTTP/2 connection between two endpoints, typically protected by TLS when communicating over a network.
- **Stream:** a bidirectional logical flow within a connection. A gRPC RPC typically uses one HTTP/2 stream.
- **HEADERS frame:** carries pseudo-headers and metadata.
- **DATA frame:** carries the bytes of gRPC messages.
- **Trailing HEADERS:** terminates the RPC and carries the gRPC result.
- **Multiplexing:** multiple streams can operate concurrently on a single HTTP/2 connection.
- **Flow control:** regulates the amount of in-flight data to prevent overwhelming the receiver.

```mermaid
sequenceDiagram
    participant C as gRPC client
    participant N as Nginx
    participant G as gRPC server
    C->>N: HTTP/2 HEADERS (POST, path, content-type)
    C->>N: HTTP/2 DATA (gRPC message)
    N->>G: HTTP/2 HEADERS + DATA
    G-->>N: HTTP/2 HEADERS (initial metadata)
    G-->>N: HTTP/2 DATA (response message)
    G-->>N: Trailing HEADERS (grpc-status)
    N-->>C: HTTP/2 response + trailers
```

Nginx accepts the HTTP/2 connection from the client and establishes an upstream path to the gRPC server. These are two separate connection hops; Nginx handles forwarding the RPC between them.

### 3.1. One HTTP/2 Connection Can Carry Multiple RPCs

For example, a client opens a channel to `api.example.test` and concurrently invokes three RPCs. They can reside on different streams of the same HTTP/2 connection:

```text
HTTP/2 connection
  ├── Stream 1: /helloworld.Greeter/SayHello
  ├── Stream 3: /catalog.Catalog/GetItem
  └── Stream 5: /orders.OrderService/GetOrder
```

Each stream has its own lifecycle, metadata, messages, and status. When an RPC completes, that stream closes; the connection can continue serving other RPCs.

**Do not equate a stream with a connection:** one connection does not mean only one RPC. Also do not equate an RPC with a single message: a streaming RPC can carry many messages on the same stream.

### 3.2. HTTP/2 Alone Does Not Guarantee gRPC Success

Client and server must agree on:

- HTTP/2 operating at both ends.
- Proper TLS/ALPN if using HTTP/2 over TLS.
- The exact service/method path.
- The valid gRPC content type.
- Compatible message framing and serialization.
- Trailers being forwarded so the client receives the gRPC status.

An HTTP/2 connection can be established successfully while an RPC still fails because the method does not exist, protobuf is incompatible, authorization fails, the deadline expires, or the backend is unavailable.

## 4. What Does a gRPC Request Look Like Over HTTP/2?

A typical RPC is represented as an HTTP/2 request with pseudo-headers and metadata. Conceptual example:

```http
:method: POST
:scheme: https
:path: /helloworld.Greeter/SayHello
:authority: api.example.test
te: trailers
content-type: application/grpc
grpc-timeout: 3S
authorization: Bearer <token>
```

Important fields:

| Field | Meaning |
| --- | --- |
| `:method: POST` | gRPC uses HTTP POST for RPCs |
| `:path` | Path containing the service name and method name |
| `:authority` | Target authority/host of the request |
| `te: trailers` | Indicates capability to process trailers |
| `content-type: application/grpc` | Identifies a gRPC payload |
| `grpc-timeout` | Deadline/timeout duration propagated by the client |
| `authorization` | Authentication metadata, if used by the application |

`:path` typically has the format:

```text
/<package>.<Service>/<Method>
```

Examples:

```text
/helloworld.Greeter/SayHello
/catalog.Catalog/GetItem
/orders.OrderService/CreateOrder
```

Path names are case-sensitive. If Nginx routes by prefix, you must write the exact package/service name and avoid letting gRPC requests fall into an incompatible HTTP/JSON location.

### 4.1. How Are gRPC Messages Framed?

Each gRPC message is wrapped with a 5-byte header:

```text
+------------------+--------------------------+
| Compressed flag  | Message length           |
| 1 byte           | 4 bytes, big-endian      |
+------------------+--------------------------+
| Serialized message payload                    |
+------------------------------------------------+
```

- The first byte indicates whether the message is compressed.
- The next four bytes contain the payload length.
- The remainder is the serialized message, typically protobuf by default.

Framed messages are transmitted inside HTTP/2 DATA frames. A single gRPC message may be split across multiple DATA frames; HTTP/2 frame boundaries do not necessarily align with gRPC message boundaries.

The Nginx gRPC module forwards the protocol at the HTTP/2 layer; it does not decode protobuf fields to invoke business logic.

### 4.2. Responses and Trailers Carry the RPC Result

A response may start with:

```http
:status: 200
content-type: application/grpc
```

Then the server sends DATA containing the message, and finishes with trailing HEADERS:

```http
grpc-status: 0
grpc-message:
```

`grpc-status: 0` means the RPC succeeded. Some common gRPC status codes:

| Code | Name | Common Meaning |
| --- | --- | --- |
| 0 | `OK` | Success |
| 1 | `CANCELLED` | The RPC was cancelled |
| 3 | `INVALID_ARGUMENT` | Invalid argument |
| 4 | `DEADLINE_EXCEEDED` | Deadline expired |
| 5 | `NOT_FOUND` | Resource not found |
| 7 | `PERMISSION_DENIED` | Insufficient permissions |
| 8 | `RESOURCE_EXHAUSTED` | Quota/resource exhausted |
| 13 | `INTERNAL` | Internal error |
| 14 | `UNAVAILABLE` | Service temporarily unavailable |
| 16 | `UNAUTHENTICATED` | Unauthenticated or invalid credentials |

**HTTP status and gRPC status are two different layers.** An RPC can return HTTP `:status 200` while the trailer reports `grpc-status: 14` (UNAVAILABLE), meaning the HTTP/2 protocol delivered the response, but the RPC operation failed. Do not rely solely on the HTTP status column in access logs to conclude that an RPC succeeded.

## 5. Nginx and the ngx_http_grpc_module Module

`ngx_http_grpc_module` enables Nginx to forward requests to gRPC servers. This module was introduced in Nginx **1.13.10** and requires the HTTP/2 module `ngx_http_v2_module`.

This means:

- Nginx must have the HTTP/2 module compiled into the binary.
- The client-facing listener must accept HTTP/2.
- Nginx uses `grpc_pass` to send requests to the gRPC backend.
- Related directives use the `grpc_` prefix, such as `grpc_set_header`, `grpc_read_timeout`, and `grpc_next_upstream`.
- `grpc_pass` replaces `proxy_pass` when proxying gRPC.

### 5.1. Checking the Build and Version

Run:

```bash
nginx -v
nginx -V
nginx -t
```

In the `nginx -V` output, check the build arguments for HTTP/2 support, usually `--with-http_v2_module`. Distribution Nginx packages may already have the module enabled; there is no need to rebuild from source if the current binary already supports it.

If Nginx reports `unknown directive "grpc_pass"`, check whether the binary includes the gRPC module, the version/build, and the installed package. If it reports an HTTP/2 directive/listener error, check `ngx_http_v2_module` and the version-appropriate syntax.

### 5.2. Enabling HTTP/2 on the Client-Facing Listener

With current Nginx versions, you can use:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;
}
```

`http2 on;` was introduced in Nginx 1.25.1. On older versions, the common syntax is:

```nginx
server {
    listen 443 ssl http2;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;
}
```

Choose the syntax matching your actual binary; do not copy both styles into the same configuration just to test. When using TLS, the client and Nginx negotiate HTTP/2 via ALPN; the certificate must be valid for the hostname.

### 5.3. HTTP/2 Cleartext in Internal Networks

HTTP/2 can also be used without TLS in some internal environments via prior knowledge / h2c. Example loopback listener in a lab:

```nginx
server {
    listen 127.0.0.1:50052;
    http2 on;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
```

This is a demo configuration for loopback networking. Do not expose cleartext gRPC to public networks without appropriate protection; service-to-service communication over untrusted networks should use TLS or mTLS.

## 6. grpc_pass: Forwarding Requests to a gRPC Backend

Basic syntax:

```nginx
location / {
    grpc_pass grpc://127.0.0.1:50051;
}
```

`grpc_pass` accepts an IP address, hostname, port, UNIX-domain socket, or an upstream server group. You can explicitly specify the scheme:

- `grpc://`: gRPC upstream without TLS encryption.
- `grpcs://`: gRPC upstream over SSL/TLS.

Example using an upstream group:

```nginx
upstream greeter_backend {
    server 10.0.1.11:50051;
    server 10.0.1.12:50051;
}

server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;
    }
}
```

Nginx uses the upstream group to select a backend according to the HTTP upstream load balancing mechanism. If no other algorithm is declared, round robin is the default. Each RPC is routed to one backend; an already-started streaming RPC continues on the backend selected for that stream.

### 6.1. How grpc_pass Differs from proxy_pass

| Directive | Protocol Handled | Purpose |
| --- | --- | --- |
| `proxy_pass` | Standard HTTP proxy | Forwards HTTP requests to web/API backends |
| `grpc_pass` | gRPC over HTTP/2 | Forwards RPCs, metadata, and trailers |
| `fastcgi_pass` | FastCGI | Forwards requests to FastCGI applications |
| `uwsgi_pass` | uWSGI protocol | Forwards requests to uWSGI servers |

Do not use `proxy_pass` merely because gRPC also uses HTTP headers. A standard HTTP proxy does not natively handle all framing, trailers, and gRPC conventions. Use `grpc_pass` so Nginx handles the protocol via the appropriate module.

### 6.2. Routing by Service and Method Path

A gRPC method has the path:

```text
/helloworld.Greeter/SayHello
```

You can route by service prefix:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /catalog.Catalog/ {
    grpc_pass grpc://catalog_backend;
}

location /orders.OrderService/ {
    grpc_pass grpc://orders_backend;
}
```

If you use `location /` to send all requests to a single backend, other services might be misrouted. When Nginx serves both web/REST and gRPC simultaneously, design clear locations so JSON requests are not sent to gRPC backends or vice versa.

### 6.3. gRPC Paths Are Case-Sensitive

Package, service, and method names in `:path` must match the API definition. For example:

```text
/helloworld.Greeter/SayHello
/helloworld.Greeter/sayHello
```

The two paths above are not equivalent by default. If an Nginx location prefix or rewrite rule alters the path, the backend may return UNIMPLEMENTED or a routing error. Avoid rewriting gRPC paths unless a specific contract has been tested.

## 7. Configuring Metadata and Headers for gRPC

gRPC metadata is represented by HTTP/2 headers and trailers. Metadata commonly carries authentication details, tracing, request IDs, tenant identifiers, or application control data.

Nginx uses `grpc_set_header` to define or override headers sent to the gRPC server:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;

    grpc_set_header X-Request-ID $request_id;
    grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    grpc_set_header X-Forwarded-Proto $scheme;
    grpc_set_header Authorization $http_authorization;
}
```

The example above passes the request ID, forwarding information, and Authorization if the request includes that header. The gRPC backend can read these values as metadata using the API of the language in use.

### 7.1. Metadata Is Not Protobuf Data

Distinguish between:

- **Message payload:** serialized application data (typically protobuf) inside gRPC messages.
- **Initial metadata:** HTTP/2 headers sent at the start of an RPC.
- **Trailing metadata:** HTTP/2 trailers sent at the end of an RPC.
- **gRPC status:** the RPC result, usually in the `grpc-status` trailer.

Do not put all business data into headers. Headers/metadata have size limits; large payloads should use the message body according to API design.

### 7.2. Metadata Naming Rules

Custom metadata keys typically use lowercase ASCII letters, digits, and `-`, `_`, `.` per gRPC rules. Names starting with `grpc-` are reserved for the protocol; applications must not define custom metadata names starting with this prefix.

Binary metadata carries the `-bin` suffix. The gRPC runtime is responsible for encoding/decoding according to protocol rules. Nginx forwards headers; it is not the place to implement custom protobuf serialization logic.

### 7.3. Be Careful with Header Inheritance

`grpc_set_header` is inherited from a parent context **only when the current context declares no `grpc_set_header` directives**. When adding a header in a location, verify whether other headers are still applied as intended.

Example:

```nginx
server {
    grpc_set_header X-Request-ID $request_id;
    grpc_set_header X-Forwarded-Proto $scheme;

    location /helloworld.Greeter/ {
        grpc_set_header Authorization $http_authorization;
        grpc_pass grpc://greeter_backend;
    }
}
```

In a location containing `grpc_set_header Authorization`, do not assume the two server-level headers are still inherited. An easier-to-control approach is to declare the full set of required metadata in the location or use a consistent include snippet.

### 7.4. Do Not Blindly Trust Client-Supplied Metadata

Clients can send arbitrary custom headers. The backend must validate tokens, check permissions, and verify tenant/identity data according to policy. Nginx can normalize or overwrite metadata, but a header like `X-User-ID` does not by itself prove the user is authenticated.

Do not log Authorization, tokens, cookies, or sensitive data in access logs. Only log request IDs and non-sensitive metadata needed for tracing.
## 8. gRPC Over TLS: Client to Nginx and Nginx to Backend

Each hop can be encrypted independently:

```text
gRPC client --HTTP/2 + TLS--> Nginx
Nginx       --gRPC + TLS----> Backend
```

Client-facing TLS and upstream TLS have separate configurations. Nginx's certificate protects client→Nginx; the backend's certificate protects Nginx→backend.

### 8.1. Clients Using HTTPS/HTTP2 to Nginx

Example public server:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api-privkey.pem;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;
    }
}
```

The client uses TLS and negotiates ALPN `h2`. If a client only connects via HTTP/1.1, native gRPC cannot operate over this path as a regular HTTP/1.1 request.

### 8.2. Nginx Using TLS to a gRPC Upstream

Use `grpcs://`:

```nginx
upstream secure_grpc_backend {
    server grpc-01.internal.example:50051;
    server grpc-02.internal.example:50051;
}

location /helloworld.Greeter/ {
    grpc_pass grpcs://secure_grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    grpc_ssl_verify_depth 2;
}
```

Important directives:

| Directive | Effect |
| --- | --- |
| `grpc_pass grpcs://...` | Uses TLS when connecting to the gRPC upstream |
| `grpc_ssl_server_name on` | Sends SNI during the TLS handshake to the backend |
| `grpc_ssl_name` | Sets the hostname used for SNI and certificate verification |
| `grpc_ssl_verify on` | Enables backend certificate verification |
| `grpc_ssl_trusted_certificate` | Specifies the trusted CA |
| `grpc_ssl_verify_depth` | Limits certificate chain depth |

According to Nginx documentation, `grpc_ssl_verify` defaults to **off**, and `grpc_ssl_server_name` also defaults to **off**. When using gRPC TLS upstreams in production, you must explicitly enable certificate verification and SNI according to your system's PKI. Encrypting the connection without verifying the backend's identity still leaves the risk of connecting to the wrong endpoint.

### 8.3. Mutual TLS to the Backend

If the backend requires a client certificate, Nginx can present one:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpcs://grpc.internal.example:50051;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

    grpc_ssl_certificate     /etc/nginx/certs/nginx-client.pem;
    grpc_ssl_certificate_key /etc/nginx/certs/nginx-client.key;
}
```

The certificate/key in the example represent Nginx's identity when connecting to the backend; they must be issued by an internal CA and trusted by the backend. Protect the private key, restrict file read permissions, and maintain a rotation process. Upstream mTLS does not replace user authentication at the gRPC layer; the two authentication layers serve different subjects.

## 9. Timeouts, Deadlines, and Streaming

gRPC has RPC-level deadlines. The client indicates how long it is willing to wait; if the deadline expires, the client can terminate the RPC with `DEADLINE_EXCEEDED`.

Nginx has timeouts for upstream connection and data transfer:

```nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://greeter_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 90s;
}
```

### 9.1. Nginx's Three Timeouts Have Different Meanings

| Directive | Controls | Does Not Mean |
| --- | --- | --- |
| `grpc_connect_timeout` | Time to establish a connection to the gRPC upstream | Total RPC deadline |
| `grpc_send_timeout` | Wait interval between successive writes of request data to the upstream | Total time to upload the entire stream |
| `grpc_read_timeout` | Wait interval between successive reads of response data from the upstream | Total time within which the RPC must finish |

The default value of `grpc_connect_timeout` is 60 seconds; `grpc_send_timeout` and `grpc_read_timeout` also default to 60 seconds per the module documentation. The practical connect timeout typically cannot exceed 75 seconds.

### 9.2. grpc_read_timeout Is Not the Deadline for the Entire Stream

With server streaming, the server might send one message every 20 seconds for several minutes. If `grpc_read_timeout 60s`, each read receives data within the allowed interval; the total stream duration can exceed 60 seconds.

If the backend stays silent longer than the allowed read timeout, Nginx closes the upstream connection. Therefore:

- Streaming APIs should design heartbeat/message cadences if long silent periods are possible.
- Timeouts must match the workload and network idle policy.
- Do not set huge timeouts just to mask a hung backend.
- Client deadlines must still be set at the application layer.

### 9.3. gRPC Deadlines Differ from Nginx Timeouts

The `grpc-timeout` header conveys how long the client is willing to wait, with units such as hours, minutes, seconds, milliseconds, microseconds, or nanoseconds. For example, `3S` means three seconds.

Nginx `grpc_read_timeout` does not create a business deadline and does not replace the deadline set by the gRPC client. The backend must read deadlines/cancellations from the gRPC runtime and halt work when the RPC is cancelled whenever possible.

A request may terminate on the client with `DEADLINE_EXCEEDED` while the server has already completed side effects and the response arrived too late. For data-mutating operations, applications need idempotency and handling for ambiguous transaction states; do not assume a timeout means the backend did not execute the work.

### 9.4. Streaming Changes Resource Accounting

A streaming RPC can hold streams and resources much longer than a unary call. You should measure:

- Active RPCs and concurrent streams.
- Average/p95 stream lifetime.
- Message frequency and message size.
- Flow control, buffers, and backpressure.
- Number of connections to backends, CPU, and memory.
- Streams cancelled due to client disconnect or deadline.
- Timeout rates in Nginx and gRPC statuses in the application.

Nginx cannot rebalance an in-progress stream to another backend. If recovery after a disconnect is needed, the client and application must implement reconnect, resume tokens, offsets, or replay according to business design.

## 10. Retries and Load Balancing for gRPC

Multiple backends can be declared:

```nginx
upstream greeter_pool {
    server 10.0.1.11:50051 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:50051 max_fails=2 fail_timeout=10s;
    server 10.0.1.13:50051 backup;
}

server {
    listen 443 ssl;
    http2 on;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_pool;

        grpc_next_upstream error timeout;
        grpc_next_upstream_tries 2;
        grpc_next_upstream_timeout 3s;
    }
}
```

Nginx selects a backend according to the upstream policy. Round robin is the default; supported upstream parameters/algorithms such as `weight`, `backup`, or `least_conn` can be used as needed.

### 10.1. gRPC Retries Require Extra Caution

gRPC requests use HTTP POST. Nginx does not know whether a specific RPC method only reads data or produces side effects. By default, non-idempotent request methods such as POST are not passed to another peer **after the request has been sent to an upstream**, unless `non_idempotent` is enabled.

Example:

```nginx
grpc_next_upstream error timeout;
```

This configuration allows trying another upstream on errors/timeouts under the specified conditions, without enabling POST retries after the request has already been sent by default. Do not arbitrarily add:

```nginx
# Only enable if the backend has a clear idempotency/dedup contract:
grpc_next_upstream error timeout non_idempotent;
```

If an RPC creates an order or transfers money, retrying after the backend has committed while the response was lost can execute the side effect a second time. You need idempotency keys, shared deduplication, and business logic that guarantees safety.

### 10.2. Retries Cannot Save a Stream That Has Already Sent a Response

Nginx can only pass a request to another upstream when no response data has been sent to the client yet. If server streaming has already sent several messages and then the connection fails, Nginx cannot silently shift the remainder to another server while keeping a single consistent RPC.

Design client-side retry/reconnect at the gRPC layer when appropriate, with resume/dedup for streaming and adherence to deadlines. Retries at the client, Nginx, and service mesh can multiply call counts; limit the total retry budget.

### 10.3. gRPC Status Is Not the Same as Upstream HTTP Status in Retries

`grpc_next_upstream http_503` evaluates the **HTTP status 503** returned by the upstream. It is not synonymous with the gRPC trailer `grpc-status: 14` (UNAVAILABLE). In the gRPC protocol, a normal response can carry HTTP 200 while the trailer reports an error.

Therefore, do not assume `grpc_next_upstream http_503` will retry every RPC with status UNAVAILABLE. Distinguish upstream connection/HTTP errors from gRPC statuses in trailers and design retry policies at the client or a gRPC-status-aware layer when needed.

### 10.4. Health Checks and Backend Readiness

Nginx upstream can use passive failure mechanisms such as `max_fails` and `fail_timeout` to limit failing peers. However, gRPC has its own health checking protocol, such as `grpc.health.v1.Health/Check`.

Do not assume Nginx OSS will automatically call a gRPC health method for every backend simply because `grpc_pass` is used. Use platform health probes or appropriate tools, manage server readiness/draining, and monitor RPC error rates. When a backend is shutting down, stop accepting new RPCs and allow active streaming RPCs to finish via graceful shutdown.

## 11. gRPC Status, HTTP Errors, and Error Handling in Nginx

A gRPC response typically has HTTP status 200, while the RPC outcome is in the `grpc-status` trailer. Example:

```text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 14
grpc-message = upstream temporarily unavailable
```

Here, the HTTP/2 response is sent in valid gRPC format, but the RPC failed with UNAVAILABLE.

### 11.1. grpc_intercept_errors Handles HTTP Status, Not gRPC Trailers

The directive:

```nginx
grpc_intercept_errors on;
```

allows Nginx to intercept responses from the gRPC upstream with HTTP status codes 300 or higher to process them via `error_page`. By default, this directive is `off`.

It does not mean Nginx interprets every `grpc-status` value in trailing HEADERS and converts it into an HTML error page. An RPC with HTTP 200 and gRPC status 14 is still an HTTP 200 response at the HTTP layer.

### 11.2. Do Not Mechanically Use HTML error_page for Native gRPC

gRPC clients expect an HTTP/2 response with the proper content type and trailers. If Nginx replaces an error response with an HTML page, the client may receive a protocol error or an unintended status.

For native gRPC:

- Let the backend return valid gRPC statuses.
- Use Nginx to handle transport/HTTP errors at the proper layer.
- Use client/app metrics to distinguish gRPC statuses.
- If you want to translate errors into JSON/HTML for browsers, that requires a purpose-built API gateway/translation layer, not simply enabling `error_page`.

### 11.3. HTTP 404 and UNIMPLEMENTED Are Not the Same Code

If the method path is wrong, the backend may return gRPC status `UNIMPLEMENTED` in the trailer. If no Nginx location matches or the request is sent to a different web server, the client may receive HTTP 404. The two cases have different root causes:

- HTTP 404: check virtual hosts, locations, routes, and Nginx.
- gRPC UNIMPLEMENTED: check package/service/method path, server registration, and API version.

## 12. gRPC-Web Is Not Native gRPC

Native gRPC clients use HTTP/2 and trailers. JavaScript browsers do not expose full socket/HTTP2 APIs like native gRPC does, so gRPC-Web uses a separate browser-compatible protocol/representation.

Distinguish between:

| Technology | Characteristics |
| --- | --- |
| Native gRPC | gRPC over HTTP/2, supporting RPC types per client/runtime |
| gRPC-Web | Browser-oriented variant with its own framing/trailer conventions and streaming limits per implementation |
| HTTP REST/JSON | Standard HTTP API, easy to call directly from browsers |
| WebSocket | Dedicated bidirectional channel; does not automatically become gRPC |

`ngx_http_grpc_module` serves native gRPC over HTTP/2; **it does not automatically translate gRPC-Web into native gRPC**. If browsers need gRPC-Web, use a proxy/adapter that supports that protocol (such as Envoy with gRPC-Web configuration) or provide a suitable HTTP API.

## 13. Nginx Receives gRPC, What Protocol Does the Backend Use?

A common topology:

```text
Native gRPC client
    |
    | HTTP/2 + TLS
    v
Nginx edge
    |
    | gRPC over HTTP/2 (cleartext or TLS)
    v
gRPC backend
```

Nginx requires the gRPC module and HTTP/2 module. The backend also needs a gRPC server speaking the same protocol. Nginx does not convert gRPC into JSON/REST and does not alter the protobuf schema.

### 13.1. HTTP/3 at the Edge Does Not Mean the gRPC Module Automatically Runs Over HTTP/3

The `ngx_http_grpc_module` module relies on the HTTP/2 module and gRPC protocol mapping over HTTP/2. Do not infer that enabling an HTTP/3/QUIC listener automatically turns `grpc_pass` into gRPC-over-HTTP/3.

If a CDN receives HTTP/3 from browsers and connects to the origin using HTTP/2, the Nginx origin only needs to support the protocol on the CDN→origin hop. For native gRPC, ensure HTTP/2 is used on the actual gRPC hop.

### 13.2. TLS Termination at Nginx and TLS to the Backend

You can terminate TLS at Nginx and forward unencrypted gRPC to backends inside a protected internal network. However, if backend traffic traverses an untrusted network or requires workload authentication, use `grpcs://` with certificate verification/mTLS.

The `X-Forwarded-Proto` header only describes the client-facing scheme; it does not encrypt the Nginx→backend hop.
## 14. Observability and Logging for gRPC

Nginx access logs remain useful for observing HTTP requests, selected backends, and latency. Example:

```nginx
log_format grpc_access
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'remote="$remote_addr" '
    'method="$request_method" uri="$request_uri" '
    'http_status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/grpc-access.log grpc_access;
```

These variables help answer:

- Where did the request reach Nginx from?
- Which method path was called?
- Which backend did Nginx select?
- What was the upstream HTTP status?
- How long did connection and response take?
- What final HTTP status did Nginx return?

### 14.1. HTTP Access Logs Do Not Automatically Reveal grpc-status

If an access log records `http_status=200`, that does not prove the RPC had `grpc-status=0`. The gRPC status lives in the trailer, and standard Nginx HTTP access logs should not be treated as the sole source for classifying RPC outcomes.

Combine:

- Metrics from gRPC servers/clients by service/method/status.
- Distributed tracing with trace IDs propagated via metadata.
- Application logs containing gRPC status and filtered error details.
- Nginx access/error logs for diagnosing HTTP transport, upstream, and latency issues.
- gRPC testing tools such as `grpcurl` or health probes.

Do not log protobuf payloads by default; payloads may contain personal data, tokens, or sensitive business information.

### 14.2. Request ID and Tracing Metadata

Nginx can add an ID:

```nginx
location / {
    grpc_pass grpc://greeter_backend;
    grpc_set_header X-Request-ID $request_id;
}
```

The backend should read and attach the ID to logs/traces. In distributed tracing systems, metadata can be passed according to your organization's tracing standard (e.g., trace context), while ensuring hops do not arbitrarily overwrite or accept untrusted values.

### 14.3. Reading Error Logs at the Proper Layer

Distinguish between these errors:

| Error/log symptom | Possible Cause |
| --- | --- |
| `connect() failed` | TCP connect to backend failed |
| `upstream timed out` | Connect/send/read timeout per the corresponding directive |
| `upstream sent invalid header` | Upstream response is invalid for the gRPC protocol |
| TLS certificate verify error | Upstream CA, hostname, SNI, or certificate chain issue |
| Client reports HTTP/2 protocol error | HTTP/2 listener, proxy path, protocol mismatch, or closed connection |
| HTTP 200 but client reports UNAVAILABLE | Check gRPC trailer/status and backend health |
| HTTP 404 | Check Nginx location and service path |
| UNIMPLEMENTED | Method does not exist or server has not registered that method |

## 15. Lab: Creating a gRPC Server, Placing Nginx in Front, and Calling via grpcurl

This lab uses a Python gRPC server and an Nginx HTTP/2 listener on loopback. The client calls Nginx, and Nginx forwards the request to the backend via gRPC. The lab environment uses h2c (HTTP/2 cleartext) to minimize certificate creation steps; bind only to loopback and do not expose the service to public networks.

### 15.1. Lab Prerequisites

- Python 3.
- Nginx with `ngx_http_v2_module` and `ngx_http_grpc_module`.
- `grpcurl` installed.
- Ports `127.0.0.1:50051` and `127.0.0.1:50052` available.

Check Nginx:

```bash
nginx -v
nginx -V
nginx -t
```

If Nginx lacks HTTP/2 or gRPC support, use a build/package that includes those modules before continuing.

### 15.2. Create the hello.proto File

In a dedicated lab directory, create `hello.proto`:

```protobuf
syntax = "proto3";

package helloworld;

service Greeter {
    rpc SayHello (HelloRequest) returns (HelloReply);
}

message HelloRequest {
    string name = 1;
}

message HelloReply {
    string message = 1;
}
```

The service has a single unary RPC `SayHello` to illustrate a simple request/response flow.

### 15.3. Install Python gRPC Tools and Generate Code

Create a virtual environment and install the libraries:

```bash
python -m venv .venv

# Linux/macOS
. .venv/bin/activate

# On Windows PowerShell, use:
# .venv\Scripts\Activate.ps1

python -m pip install grpcio grpcio-tools
```

Generate Python code from the proto:

```bash
python -m grpc_tools.protoc \
  -I. \
  --python_out=. \
  --grpc_python_out=. \
  hello.proto
```

After this step, two generated files will exist:

```text
hello_pb2.py
hello_pb2_grpc.py
```

### 15.4. Create the gRPC Backend Server

Create `server.py`:

```python
from concurrent import futures

import grpc

import hello_pb2
import hello_pb2_grpc


class Greeter(hello_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        return hello_pb2.HelloReply(
            message="Hello, " + request.name
        )


def serve():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    hello_pb2_grpc.add_GreeterServicer_to_server(
        Greeter(), server
    )

    # Listen on loopback only for the lab.
    server.add_insecure_port("127.0.0.1:50051")

    server.start()
    print("gRPC backend listening on 127.0.0.1:50051")
    server.wait_for_termination()


if __name__ == "__main__":
    serve()
```

Run the backend in the first terminal:

```bash
python server.py
```

The server uses HTTP/2 cleartext in the loopback lab. In real deployments, configure TLS/mTLS according to security requirements and trust boundaries.

### 15.5. Configure Nginx as a gRPC Reverse Proxy

Inside the `http` context of the lab Nginx configuration, add:

```nginx
upstream greeter_backend {
    server 127.0.0.1:50051;
}

log_format grpc_lab
    'status=$status '
    'request="$request" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:50052;
    http2 on;

    server_name grpc-lab.local;

    access_log /var/log/nginx/grpc-lab.log grpc_lab;

    location /helloworld.Greeter/ {
        grpc_pass grpc://greeter_backend;

        grpc_set_header X-Request-ID $request_id;

        grpc_connect_timeout 3s;
        grpc_send_timeout 15s;
        grpc_read_timeout 30s;
    }
}
```

This configuration creates:

- An HTTP/2 cleartext listener at `127.0.0.1:50052` for `grpcurl -plaintext` calls.
- An upstream group `greeter_backend` pointing to the Python server.
- A location matching the `/helloworld.Greeter/` service path.
- `grpc_pass` forwarding gRPC requests to the backend.
- Appropriate timeouts for unary tests.

If an older Nginx version uses a different HTTP/2 listener syntax, refer to `listen 127.0.0.1:50052 http2;` per your version. Do not replace `grpc_pass` with `proxy_pass`.

### 15.6. Validate and Reload Nginx

Run:

```bash
sudo nginx -t
sudo nginx -s reload
```

If using a dedicated Nginx instance or separate config prefix, run the commands against that instance. Do not accidentally reload an Nginx instance serving production.

### 15.7. Call the Backend Directly for a Baseline Result

First, call the backend directly:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
```

Expected output:

```json
{
  "message": "Hello, Ada"
}
```

If the direct call fails, troubleshoot the server/proto before investigating Nginx.

### 15.8. Call Through Nginx

Call the same RPC through the proxy listener:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50052 \
  helloworld.Greeter/SayHello
```

Expected output is also:

```json
{
  "message": "Hello, Ada"
}
```

If calling the backend directly works but calling via Nginx fails, check:

1. Does the Nginx listener have HTTP/2 enabled?
2. Does the location match `/helloworld.Greeter/SayHello`?
3. Does `grpc_pass` point to the right upstream?
4. Is the backend listening on the expected address/port?
5. Does the Nginx error log show connect/protocol/timeout errors?

### 15.9. Verify Metadata and Request ID

Try adding custom metadata:

```bash
grpcurl -plaintext \
  -import-path . \
  -proto hello.proto \
  -H 'x-client-name: lab' \
  -d '{"name":"Ada"}' \
  127.0.0.1:50052 \
  helloworld.Greeter/SayHello
```

Nginx can inject upstream metadata via `grpc_set_header`. In real environments, the backend must read metadata via the gRPC API of the language in use and verify values related to identity/permissions.

### 15.10. Reproduce Backend Unavailable Error

Stop the Python server, then call again through Nginx. Nginx may return a gateway error or a status matching the upstream failure; inspect the error log and access log to distinguish connection errors from gRPC application statuses.

Restart the backend and retry. This test verifies the upstream connection path; it does not simulate every gRPC status such as NOT_FOUND or PERMISSION_DENIED.

### 15.11. Calling Over TLS in a Production-Like Setup

The loopback lab uses h2c. In a real TLS environment:

- The client calls the Nginx hostname over TLS with ALPN `h2`.
- The Nginx listener uses `listen 443 ssl; http2 on;`.
- Nginx uses `grpc_pass grpcs://...` if the upstream also requires TLS.
- Upstream certificate/SNI/CA are verified.
- The client uses the proper CA/trust store and does not skip certificate verification.

You can test TLS gRPC using `grpcurl` with the appropriate CA (e.g., `-cacert`) or an equivalent client tool. Do not use verify-skipping modes as a production configuration.

## 16. Common Errors When Deploying gRPC Through Nginx

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `unknown directive "grpc_pass"` | Binary lacks the gRPC module | Check package/build and Nginx version |
| `grpc_pass` exists but HTTP/2 does not work | Missing HTTP/2 module or H2 not enabled on listener | Check `ngx_http_v2_module`, `http2 on`/listener syntax |
| Client reports protocol error | Client uses HTTP/1.1 or a proxy hop lacks HTTP/2 support | Check ALPN and HTTP/2 on each hop |
| HTTP 404 | Location/path mismatch or request hits wrong virtual host | Check `:path`, package/service/method, and `server_name` |
| gRPC UNIMPLEMENTED | Server has not registered the method or path is wrong | Cross-check proto file and server registration |
| HTTP 200 but RPC fails | Non-zero `grpc-status` trailer | Inspect verbose client output, app logs, and gRPC metrics |
| gRPC UNAVAILABLE | Backend unavailable, connection error, or app returned status | Check upstream, health, deadline, and error logs |
| DEADLINE_EXCEEDED | Client deadline expired or backend processing took too long | Check deadlines, per-hop latency, and cancellation |
| Upstream TLS handshake error | CA/SNI/hostname/certificate mismatch | Configure `grpc_ssl_*` and PKI properly |
| Backend certificate not verified | `grpc_ssl_verify` defaults to off | Enable verify, trusted CA, and matching hostname |
| Streaming closed after silent period | Short `grpc_read_timeout` or idle timeout at another hop | Adjust timeouts, heartbeats, and client deadline |
| Large request body fails | Flow control, message limits, backend memory, or network | Check message size/flow control in gRPC runtime and buffers |
| Metadata disappears after editing location | `grpc_set_header` inheritance behaves unexpectedly | Declare full set of headers in location or include snippet |
| Backend receives wrong Host/authority | Improper host/authority configuration | Check `grpc_set_header` and backend virtual host |
| Nginx retry does not fail over to another backend | No remaining peer, insufficient tries/time, or POST already sent | Check `grpc_next_upstream` and retry limits |
| Streaming RPC does not fail over mid-stream | Stream already started sending response | Design client/app reconnect/resume |
| gRPC-Web client cannot connect | Nginx gRPC module does not translate gRPC-Web | Use a gRPC-Web-capable adapter/gateway |
| gRPC health check fails despite open port | TCP accept does not prove health RPC succeeds | Call `grpc.health.v1.Health/Check` with a proper probe |
| Access log shows HTTP 200 while users see errors | HTTP logs do not capture gRPC trailer status | Collect gRPC status from client/backend telemetry |
| Direct backend works but proxied via Nginx fails | Wrong listener, location, grpc_pass, TLS, or network policy | Separate direct vs. proxied tests, read error log |

## 17. Production gRPC Deployment Checklist

1. **Verify build:** Nginx includes `ngx_http_grpc_module` and `ngx_http_v2_module`.
2. **Enable HTTP/2 on the right listener:** TLS/ALPN `h2` for client-facing gRPC.
3. **Route service paths accurately:** locations must match `/<package>.<Service>/<Method>`.
4. **Use `grpc_pass`:** do not substitute `proxy_pass` for native gRPC.
5. **Choose upstream scheme:** `grpc://` for protected internal non-TLS hops; `grpcs://` when TLS is needed.
6. **Secure TLS:** enable upstream certificate verification, CA, and SNI; use mTLS when required.
7. **Control metadata:** forward only necessary headers, validate Authorization, and do not trust client-asserted identity metadata.
8. **Design timeouts:** separate Nginx connect/send/read timeouts from client RPC deadlines.
9. **Handle streaming:** measure stream duration, heartbeats, flow control, and active resources.
10. **Design retries:** consider HTTP POST, side effects, idempotency, tries/time limits, and client retries.
11. **Health/readiness:** use the gRPC health protocol or platform probes; do not rely solely on port checks.
12. **Observe the right status:** log HTTP status and upstream latency; obtain gRPC status from app/client telemetry.
13. **Check browsers:** distinguish native gRPC from gRPC-Web, choosing an appropriate gateway if needed.
14. **Test multiple backends:** failover, draining, deadlines, backend restarts, and stream interruptions.
15. **Security boundaries:** protect backend ports, restrict access permissions, safeguard certificates/private keys, and protect logs.
16. **Validate configuration:** `nginx -t` and `nginx -T` before reloading; deploy to staging before production.

## 18. Practice Exercises with Answers

**Question 1.** Is gRPC just JSON sent over HTTP/2?

**Answer:** No. gRPC is an RPC framework; by default it typically uses protobuf to define APIs and serialize messages. HTTP/2 provides transport, while gRPC defines methods, message framing, metadata, and status.

**Question 2.** Why does traditional gRPC require HTTP/2?

**Answer:** gRPC maps RPCs onto HTTP/2 streams, uses HEADERS/DATA/trailers, and multiplexes multiple RPCs over a connection. Native gRPC is not a standard HTTP/1.1 request.

**Question 3.** Does a unary RPC use an HTTP/2 stream or a dedicated connection?

**Answer:** An RPC typically uses one stream; multiple RPCs can share a single HTTP/2 connection.

**Question 4.** What format does the gRPC `:path` field have?

**Answer:** Typically `/<package>.<Service>/<Method>`, for example `/helloworld.Greeter/SayHello`.

**Question 5.** The HTTP response returns `:status 200`, but the client reports UNAVAILABLE. Is that a contradiction?

**Answer:** No. HTTP status 200 is the result at the HTTP layer; the gRPC status resides in the `grpc-status` trailer and can be non-zero.

**Question 6.** Why is `ngx_http_v2_module` required when using `ngx_http_grpc_module`?

**Answer:** Nginx's gRPC module requires the HTTP/2 module to handle gRPC transport over HTTP/2.

**Question 7.** Should `proxy_pass` or `grpc_pass` be used to forward native gRPC?

**Answer:** Use `grpc_pass` so Nginx properly handles the gRPC protocol, metadata, and trailers.

**Question 8.** What is the difference between `grpc://` and `grpcs://`?

**Answer:** `grpc://` uses gRPC without TLS to the upstream; `grpcs://` uses TLS. With upstream TLS, verify certificates and SNI according to PKI.

**Question 9.** Does `grpc_read_timeout 60s` mean an RPC must finish within one minute?

**Answer:** No. It limits the wait interval between response reads; streaming can last longer as long as data continues arriving within the timeout interval.

**Question 10.** Why should Nginx not automatically retry an order-creation RPC after the request has been sent?

**Answer:** gRPC uses HTTP POST and Nginx does not know whether a method has side effects. Retrying after the backend has committed can create duplicate orders; idempotency/deduplication is required.

**Question 11.** A server-streaming RPC has sent 10 messages and then the backend fails. Can Nginx shift the next 10 messages to another backend?

**Answer:** Not transparently within the same response after data has already been sent to the client. The application needs reconnect/resume or stream error handling.

**Question 12.** Does `grpc_intercept_errors on;` turn trailer `grpc-status: 14` into HTTP 503?

**Answer:** No. The directive intercepts HTTP status responses of 300 and above; gRPC status in trailers is a separate layer.

**Question 13.** A client uses gRPC-Web to call Nginx with `grpc_pass`. Does Nginx automatically translate the protocol?

**Answer:** No. Native gRPC and gRPC-Web are different; a gRPC-Web-capable adapter/gateway is required.

**Question 14.** Why can't you conclude an RPC succeeded from an access log showing HTTP status 200?

**Answer:** The gRPC status is sent in trailers. You must inspect gRPC status from client/backend metrics or tracing.

**Question 15.** A TLS backend uses an internal certificate and Nginx reports a verify error. What should you do?

**Answer:** Install the trusted internal CA for Nginx, enable `grpc_ssl_verify on`, enable SNI, and set `grpc_ssl_name` to match the hostname on the certificate. Do not disable verify to hide errors in production.

**Question 16.** Does one HTTP/2 connection carrying 100 concurrent RPC streams mean Nginx opens only one connection to the backend?

**Answer:** You cannot deduce the number of upstream connections from the number of client connections/streams. Client↔Nginx and Nginx↔backend are two separate hops; Nginx selects upstreams and manages connections per module/configuration.

## 19. Operational Summary

The relationship among the three components can be summarized as:

```text
gRPC
  = RPC methods + message framing + metadata + status
  + HTTP/2 mapping

HTTP/2
  = connection + streams + HEADERS/DATA frames + trailers
  + multiplexing + flow control

ngx_http_grpc_module
  = Nginx module receiving/forwarding gRPC over HTTP/2
  + grpc_pass + grpc_* directives
```

Nginx does not need to know protobuf fields to forward RPCs; it needs proper HTTP/2/gRPC protocol handling, routes, upstreams, TLS, timeouts, and trailers. Observe both HTTP transport and gRPC application status together to pinpoint root causes.

**Conclusion:** Traditional gRPC uses HTTP/2 to transport RPC streams, and `ngx_http_grpc_module` enables Nginx to receive and forward those requests via `grpc_pass`. HTTP/2 handles connections/streams/frames; gRPC defines services/methods, protobuf messages, metadata, and statuses. When deploying, enable HTTP/2, choose the appropriate upstream scheme, secure TLS, configure timeouts/deadlines and retries according to RPC semantics, and monitor the `grpc-status` trailer rather than HTTP status alone. For streaming, design cancellation, reconnect, and graceful shutdown at the application layer because proxies cannot migrate an active stream to another backend.

## References

- [Nginx — Module ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [Nginx — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [gRPC — Introduction to gRPC and Protocol Buffers](https://grpc.io/docs/what-is-grpc/introduction/)
- [gRPC — Core concepts, architecture and lifecycle](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC — Metadata](https://grpc.io/docs/guides/metadata/)
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/)
- [gRPC — Status Codes](https://grpc.io/docs/guides/status-codes/)
- [gRPC — Protocol: gRPC over HTTP/2](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [Protocol Buffers — Overview](https://protobuf.dev/overview/)

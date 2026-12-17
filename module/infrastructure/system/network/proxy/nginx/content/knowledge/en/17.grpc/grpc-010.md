# Testing gRPC Through Nginx with grpcurl

## 1. Goal: Verifying the Complete Path of an RPC

In the **gRPC** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

When a gRPC service runs behind Nginx, testing by calling the backend directly is not enough. You must confirm that the client establishes HTTP/2 to Nginx, Nginx routes the right RPC method to the upstream, TLS and authority match, metadata is forwarded, timeouts fit the RPC type, and responses/trailers reach the client.

`grpcurl` is a command-line tool for discovering services and invoking gRPC methods. It accepts input in JSON or protobuf text format, uses schema descriptors to encode requests into Protocol Buffers on the wire, and decodes responses into readable output. It supports server reflection, `.proto` files, `protoset` descriptor files, TLS, mutual TLS, and all streaming types.

After this lesson, you will be able to:

1. Explain why HTTP/2 and Nginx `grpc_pass` are needed when proxying gRPC.
2. Distinguish the client → Nginx hop from the Nginx → upstream hop, including h2c and TLS.
3. Use `grpcurl` to list services, describe methods, and invoke RPCs.
4. Choose schemas from server reflection, `.proto` files, or `protoset` files.
5. Test unary, server streaming, client streaming, and bidirectional streaming.
6. Send metadata, set `:authority`, deadlines, CAs, and client certificates properly.
7. Inspect gRPC statuses/trailers, timeouts, and upstream logs to locate faults at the right layer.
8. Build a lab with a gRPC Greeter behind Nginx and test both directly and through the proxy.

> **Scope:** This lesson focuses on the Nginx HTTP gRPC module and `grpcurl`. Addresses, hostnames, certificates, and service names in examples are lab data; substitute details from the environment you manage.

## 2. Path of gRPC Through Nginx

### 2.1. gRPC Uses HTTP/2 and Protocol Buffers

A standard gRPC RPC is encapsulated inside HTTP/2. The path can look like:

```mermaid
flowchart LR
    C["grpcurl / Application client"] -->|"HTTP/2 + TLS or h2c"| N["Nginx"]
    N -->|"HTTP/2 + h2c or TLS"| U["gRPC upstream"]
    U -->|"Protobuf message + gRPC status/trailers"| N
    N --> C
```

- **HTTP/2** provides streams and framing to transport RPCs.
- **Protocol Buffers** defines schemas and encodes messages.
- **gRPC method path** identifies the service and method.
- **Metadata** carries auxiliary info such as authorization, tenant ID, and trace context.
- **Trailers** carry the final RPC status, usually `grpc-status` and optionally `grpc-message`.

Nginx requires HTTP/2 support and the `ngx_http_grpc_module` module. This module has been supported since Nginx 1.13.10 and depends on `ngx_http_v2_module`. If Nginx reports `unknown directive "grpc_pass"`, inspect the running binary/modules and how it was built or packaged.

### 2.2. Two Hops Can Use Different Security Protocols

| Hop | Example Configuration | Meaning |
| --- | --- | --- |
| Client → Nginx | HTTP/2 over TLS | Client connects over TLS to public endpoint |
| Nginx → backend | Cleartext HTTP/2 gRPC (h2c) | Nginx uses `grpc://` inside internal network |
| Nginx → backend | gRPC over TLS | Nginx uses `grpcs://`, verifying upstream certificate |

A common architecture has clients use TLS to Nginx while Nginx uses h2c to backends inside a controlled internal network. If security requirements demand encryption on both hops, use TLS to the upstream and enable certificate verification.

**Do not confuse h2c with standard HTTP/1.1.** `grpcurl -plaintext` means using HTTP/2 without TLS; it does not turn a regular HTTP/1.1 listener into a gRPC endpoint.

### 2.3. Nginx Uses grpc_pass, Not proxy_pass

A gRPC location is configured with `grpc_pass`:

```nginx
upstream grpc_backend {
    server 127.0.0.1:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`grpc_pass` forwards gRPC requests to a server or upstream group. `grpc://` uses non-TLS gRPC to the upstream; `grpcs://` uses gRPC over TLS.

If Nginx already has an `http { ... }` block, place `upstream` and `server` inside the proper context of the existing configuration. The example above illustrates the full structure; do not nest an extra `http` block inside a running configuration.

### 2.4. Enabling HTTP/2 by Nginx Version

In modern Nginx, HTTP/2 can be enabled in the server block:

```nginx
server {
    listen 443 ssl;
    http2 on;
    # ...
}
```

In older Nginx versions, the common syntax is:

```nginx
server {
    listen 443 ssl http2;
    # ...
}
```

Pick the syntax matching your installed version. `http2 on;` appeared in newer versions; the `http2` parameter on `listen` has been superseded in modern configs. Check your version and run `nginx -t` before reloading.

### 2.5. Routing by Service or All gRPC Traffic

A gRPC method path has the form:

```text
/<package>.<Service>/<Method>
```

Examples:

```text
/demo.v1.Greeter/SayHello
/demo.v1.Greeter/WatchGreetings
```

You can route all RPCs through one upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

Or route a specific service:

```nginx
location /demo.v1.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /demo.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

The `location` prefix must match the actual service path. If configuring rewrites or URI modifications, test carefully because altering the path can prevent the gRPC server from finding the method.

## 3. What Can grpcurl Do and Which Schemas Does It Need?

### 3.1. grpcurl Is a gRPC Client, Not HTTP curl

Regular `curl` can check HTTP/TLS connectivity or protocol-level HTTP/2, yet does not natively know how to build Protobuf messages for a specific RPC. `grpcurl` understands schemas and can:

- List services/methods.
- Describe request/response messages.
- Send JSON requests and encode them into Protobuf.
- Decode Protobuf responses into human-readable JSON.
- Send metadata and configure TLS.
- Invoke unary and streaming calls.
- Display detailed output when verbose mode is enabled.

Install the binary from the project's official release page or use an installation method approved by your organization. Once installed:

```bash
grpcurl -version
grpcurl -help
```

Command names and flags can vary by version; run `grpcurl -help` on your actual binary to confirm syntax.

### 3.2. Three Schema Sources

To build valid requests, `grpcurl` needs service descriptors and message types. There are three main sources:

| Source | Usage | When Appropriate |
| --- | --- | --- |
| Server reflection | `grpcurl` queries reflection service on the server | Environments permitting reflection |
| `.proto` file | Pass source file with `-proto` and import paths with `-import-path` | Reflection disabled or not public |
| `protoset` file | Pass compiled descriptor set with `-protoset` | CI/CD or automation needing packaged schemas |

Reflection is a separate gRPC service registered by the application. Not every gRPC server enables reflection. Disabling reflection in production can be a security/operational choice; test clients then use `.proto` or `protoset` distributed via internal channels.

### 3.3. Discovering Services via Reflection

When the endpoint enables server reflection:

```bash
# List services exposed by the server.
grpcurl grpc.example.test:443 list

# List methods of a service.
grpcurl grpc.example.test:443 list demo.v1.Greeter

# Describe a service.
grpcurl grpc.example.test:443 describe demo.v1.Greeter

# Describe a specific method.
grpcurl grpc.example.test:443 describe demo.v1.Greeter.SayHello
```

`grpcurl` defaults to TLS unless `-plaintext` or another transport option is given. The commands above assume the OS/client trusts the certificate and the server supports reflection.

If reflection is denied or finds no services, do not immediately conclude the backend is dead. The server may not have registered reflection, the gateway may block reflection methods, authentication metadata may be missing, or the client may be calling the wrong authority.

### 3.4. Using Proto Files When Reflection Is Absent

Example structure:

```text
project/
  proto/
    greeter.proto
    common/
      types.proto
```

List services from a proto file:

```bash
grpcurl \
  -import-path ./proto \
  -proto greeter.proto \
  grpc.example.test:443 \
  list
```

Invoke a method using a local schema:

```bash
grpcurl \
  -import-path ./proto \
  -proto greeter.proto \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

If the proto imports other files, add `-import-path` for directories containing dependencies. Options must appear before the server address and method name.

### 3.5. Creating and Using Protosets

When reusing the same schema across many calls or in pipelines, generate a descriptor set:

```bash
protoc \
  --proto_path=. \
  --descriptor_set_out=greeter.protoset \
  --include_imports \
  proto/greeter.proto
```

`--include_imports` includes imported files in the descriptor set. Then:

```bash
grpcurl -protoset ./greeter.protoset grpc.example.test:443 list

grpcurl \
  -protoset ./greeter.protoset \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

A `.protoset` file contains binary descriptors, not text `.proto` files. Store and distribute schema versions matching the service under test.

## 4. Invoking RPCs Through Nginx with grpcurl

### 4.1. Calling a Unary RPC

A unary RPC has one request message and one response message:

```bash
grpcurl \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

JSON is converted by `grpcurl` into a Protobuf message according to the schema. Method names follow `package.Service/Method`, case-sensitive per the protobuf definition.

If a method has no schema-required fields, an empty request may be valid protobuf yet still be rejected by backend business validation.

### 4.2. Server Streaming

Server streaming has one request and multiple response messages on the same RPC:

```bash
grpcurl \
  -d '{"name":"Lan","count":3}' \
  grpc.example.test:443 \
  demo.v1.Greeter/WatchGreetings
```

`grpcurl` prints each response as it arrives. For long streams, do not set deadlines too short; verify heartbeats, Nginx read timeouts, and timeouts in CDN/load balancer layers.

### 4.3. Client Streaming

Client streaming has multiple request messages and one final response. You can feed JSON messages via stdin using `-d @`:

```bash
grpcurl -d @ grpc.example.test:443 demo.v1.Greeter/CollectNames <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

Each JSON object is one request message in the stream. `grpcurl` closes the send side at stdin EOF; the server can then aggregate the requests and return one final response.

### 4.4. Bidirectional Streaming

Bidirectional streaming lets client and server send multiple messages on the same RPC:

```bash
grpcurl -d @ grpc.example.test:443 demo.v1.Greeter/Chat <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

In an interactive terminal, run `grpcurl -d @ ...` and type each message; close stdin per your shell to signal the client finished sending. The server can return responses while the client continues sending.

Not every streaming method can be tested with a single JSON object. Inspect the `.proto` definition to see which sides are streams.

### 4.5. Setting Deadlines and Timeouts in grpcurl

Example:

```bash
grpcurl \
  -connect-timeout 3 \
  -max-time 15 \
  -vv \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

- `-connect-timeout` limits connection establishment time from grpcurl.
- `-max-time` sets an overall deadline for the RPC, letting client and server know when to stop.
- `-vv` enables more verbose output, including timing details.

`-max-time` is a client/RPC deadline, not Nginx's `grpc_read_timeout`. A valid stream can run longer than defaults if client deadlines, application logic, and proxy timeouts are designed accordingly.

## 5. Testing Metadata, Authority, and Authentication

### 5.1. Sending Metadata

gRPC metadata carries auxiliary information outside protobuf messages, commonly used for authentication, tenants, tracing, and correlation IDs.

Example sending metadata for an RPC:

```bash
grpcurl \
  -rpc-header 'x-tenant-id: acme' \
  -rpc-header 'x-request-id: test-001' \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

Standard metadata keys should use lowercase. Avoid putting tokens or secrets into commands recorded in shell history or shared logs.

Header flags:

| Option | Scope |
| --- | --- |
| `-H` | Additional headers; also sent in reflection requests |
| `-rpc-header` | Metadata sent only when calling RPC methods |
| `-reflect-header` | Metadata sent only when querying server reflection |

If reflection requires separate authentication, use `-reflect-header`; if only business methods need tokens, use `-rpc-header`.

### 5.2. Authority and SNI

In HTTP/2, `:authority` identifies the request authority. With TLS, this name can also be used for certificate verification and SNI selection.

When testing via a local IP/port while the certificate is issued for a hostname, use `-authority`:

```bash
grpcurl \
  -cacert ./ca.pem \
  -authority grpc.example.test \
  127.0.0.1:18443 \
  list
```

`-authority` overrides the authority name; in TLS mode, it is also used as the server name when verifying certificates. This is useful for testing an IP/port while keeping the expected hostname.

### 5.3. TLS and Private CAs

If the server uses an internal CA:

```bash
grpcurl \
  -cacert ./internal-root-ca.pem \
  grpc.example.test:443 \
  list
```

If the server requires mutual TLS (mTLS), the client must supply a certificate and private key:

```bash
grpcurl \
  -cacert ./internal-root-ca.pem \
  -cert ./client.pem \
  -key ./client-key.pem \
  grpc.example.test:443 \
  list
```

`-insecure` skips certificate/hostname verification. Use it only temporarily in isolated lab environments to narrow down TLS issues; never treat it as acceptable testing config for production. Prefer `-cacert`, valid SAN certificates, and accurate SNI/authority.

### 5.4. Authenticating with Bearer Tokens

Example using authorization metadata:

```bash
grpcurl \
  -rpc-header 'authorization: Bearer <TOKEN>' \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

Replace `<TOKEN>` with a securely provisioned test credential. Do not write real tokens into docs, commits, public tickets, or logs. The backend must still verify tokens and per-RPC permissions; Nginx forwarding metadata does not authenticate users.

## 6. Configuring Nginx for gRPC

### 6.1. TLS at Client, h2c to Upstream

This pattern is common when Nginx acts as the TLS termination point:

```nginx
upstream greeter_backend {
    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://greeter_backend;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;

        grpc_set_header x-request-id $request_id;
        grpc_set_header x-forwarded-for $proxy_add_x_forwarded_for;
    }
}
```

In this example:

- Client connects via HTTP/2 over TLS to Nginx.
- Nginx opens non-TLS gRPC connections to the upstream group.
- `grpc_set_header` adds metadata so the backend can correlate requests.
- `grpc_read_timeout` and `grpc_send_timeout` are wait intervals between consecutive I/O operations, not total RPC deadlines.

Only use h2c between Nginx and backends when the internal network path is controlled and security policy allows it.

### 6.2. TLS on Both Hops

If the backend requires TLS:

```nginx
upstream secure_greeter_backend {
    server greeter-1.internal.example:50051;
    server greeter-2.internal.example:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpcs://secure_greeter_backend;

        grpc_ssl_server_name on;
        grpc_ssl_name greeter.internal.example;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/ca/internal-root-ca.pem;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;
    }
}
```

`grpc_ssl_server_name on` enables SNI when connecting via TLS to the upstream. `grpc_ssl_name` sets the name used for SNI and certificate verification. `grpc_ssl_verify on` enables backend certificate verification; `grpc_ssl_trusted_certificate` supplies the trusted CA.

Explicitly enable upstream certificate verification in environments requiring authenticated TLS. Never resolve errors by turning off certificate verification.

### 6.3. gRPC Timeouts vs. RPC Deadlines

| Directive/Mechanism | Role |
| --- | --- |
| `grpc_connect_timeout` | Limits time to establish connection to gRPC upstream |
| `grpc_send_timeout` | Wait interval between successive request writes to upstream |
| `grpc_read_timeout` | Wait interval between successive response reads from upstream |
| `grpcurl -connect-timeout` | Connection timeout of the grpcurl client |
| `grpcurl -max-time` | Total RPC deadline set by the client |

Common defaults for `grpc_read_timeout` and `grpc_send_timeout` are 60 seconds. For streaming, the server can send messages periodically for a long time without timing out as long as no silent gap exceeds the limit. If the application needs a business deadline, set deadlines on the client/service and propagate/cancel properly; do not use idle timeouts as a substitute.

### 6.4. Upstream Load Balancing

Nginx can select backends via upstream algorithms. Example:

```nginx
upstream greeter_backend {
    least_conn;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Each RPC stream stays pinned to one upstream while that RPC is active. Nginx does not distribute individual messages of the same stream across different backends. Once a stream has sent responses to the client, the remainder cannot be shifted to another peer like an unsent request.

Retries require caution on side-effecting RPCs. Do not enable retries for write operations merely to hide connection failures; the client may not know whether the server already executed the operation before the connection dropped. Design idempotency keys or application-layer retry contracts.

### 6.5. Routing by Service

Backends can be split by service path:

```nginx
location /demo.v1.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /demo.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

Ensure package/service names match `.proto` exactly. A general `location /` can be used when there is a single gRPC upstream or when routing is handled by a backend gateway.

## 7. Understanding gRPC Status, HTTP Status, and Trailers

### 7.1. HTTP 200 Does Not Imply RPC Success

gRPC typically uses HTTP status 200 for HTTP/2-layer responses, while the final RPC result is expressed by `grpc-status` in trailers. Therefore:

- HTTP status 200 can accompany gRPC status `OK`.
- HTTP status 200 can also accompany gRPC status `NOT_FOUND`, `UNAUTHENTICATED`, or `INTERNAL`.
- Connection/HTTP2/proxy errors can prevent the client from receiving valid gRPC trailers.

Do not look solely at `$status` in Nginx access logs to conclude an RPC succeeded. Inspect `grpcurl` output, client-side trailers/statuses, and application logs.

### 7.2. Common gRPC Statuses

| gRPC status | Typical Meaning | Investigation Path |
| --- | --- | --- |
| `OK` | RPC succeeded | Verify response and data |
| `INVALID_ARGUMENT` | Invalid request | Schema, validation, business-required fields |
| `NOT_FOUND` | Business resource/method not found | Resource ID, route, and service version |
| `UNAUTHENTICATED` | Missing or invalid identity | Tokens, mTLS, credentials |
| `PERMISSION_DENIED` | Authenticated but insufficient permissions | Roles, policies, tenants |
| `UNIMPLEMENTED` | Method unimplemented or unsupported | Service/method name and backend version |
| `UNAVAILABLE` | Service temporarily unavailable | Backend, network, upstream pool |
| `DEADLINE_EXCEEDED` | RPC deadline expired | Client deadline, processing time, dependencies |
| `RESOURCE_EXHAUSTED` | Quota/resource exceeded | Rate limits, concurrency, message size |
| `CANCELLED` | RPC cancelled | Client closed, deadline, or app cancellation |
| `INTERNAL` | Server internal error | Application logs and traces |

`grpcurl -vv` helps inspect metadata/timings; correlate with backend logs to distinguish application errors from proxy errors.

### 7.3. Trailers Are Forwarded Through Nginx

The Nginx gRPC module forwards trailer fields from upstreams to clients without interpreting their contents. Hence `grpcurl` can still display the final RPC status when requests pass through Nginx. If trailers are missing or clients report HTTP/2 errors, inspect Nginx error logs, upstreams, and any other proxies/LBs along the path.

## 8. Streaming and Timeouts During Testing

### 8.1. Four RPC Types

| Type | Request | Response | Example |
| --- | --- | --- | --- |
| Unary | One message | One message | `SayHello` |
| Server streaming | One message | Many messages | `WatchGreetings` |
| Client streaming | Many messages | One message | `CollectNames` |
| Bidirectional streaming | Many messages | Many messages | `Chat` |

Streaming can last minutes or longer. `grpc_read_timeout` only measures silent gaps between upstream reads; it sets no cap on total stream duration. `grpc_send_timeout` works similarly for writing requests to the upstream.

### 8.2. Heartbeats and Keepalives

For long streams, distinguish:

- **Application message/heartbeat:** data sent by the application to confirm activity.
- **HTTP/2 PING keepalive:** HTTP/2-layer control frame, dependent on client/server and peer policy.
- **Nginx gRPC timeouts:** read/write wait intervals between I/O operations.
- **RPC deadline:** overall business time limit.

Do not assume an HTTP/2 PING always counts like response data for every proxy timer. Test with real streams and check timeouts across CDNs/LBs/Nginx/backends.

### 8.3. Testing Interrupted Streams

If `grpcurl` runs server streaming and the connection drops after a silent period:

1. Check `grpc_read_timeout` in Nginx.
2. Check idle timeouts in CDNs/load balancers/firewalls.
3. Check whether the server sends response messages or appropriate heartbeats.
4. Check whether `grpcurl -max-time` sets too short a deadline.
5. Check server logs to see whether the RPC was cancelled or kept running after the client left.

If client streaming breaks while sending requests, check `grpc_send_timeout`, producer rate, backpressure, and message limits.

## 9. Logging and Observability Through Nginx

### 9.1. Logging Upstream Timings

Logging can be configured in the `http` context:

```nginx
log_format grpc_timing
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    access_log /var/log/nginx/grpc-access.log grpc_timing;

    location / {
        grpc_pass grpc://greeter_backend;
        grpc_read_timeout 60s;
    }
}
```

Upstream timing variables help isolate slow hops:

| Variable | Meaning |
| --- | --- |
| `$request_time` | Request duration at Nginx until completion |
| `$upstream_addr` | Backend addresses selected/attempted |
| `$upstream_status` | HTTP status from upstreams per attempt |
| `$upstream_connect_time` | Time to establish upstream connection |
| `$upstream_header_time` | Time until upstream response headers arrive |
| `$upstream_response_time` | Time interacting with upstream until completion |

With streaming, `$request_time` and `$upstream_response_time` may roughly equal the stream duration. When retries occur, upstream variables can contain multiple values. Access log `$status` is HTTP-level status; read gRPC status in client/backend telemetry to know whether the RPC succeeded.

### 9.2. Common Error Log Entries

| Symptom | Causes to Check |
| --- | --- |
| `connect() failed` | Backend not listening, wrong port, route, or firewall |
| `upstream timed out while connecting` | Connection to backend did not complete |
| `upstream timed out while reading response header` | Backend slow returning initial header/trailer or congested network |
| `upstream sent invalid header` | Backend/proxy returned response violating expected protocol |
| TLS handshake/certificate error | CA, SNI, certificate name, TLS protocol |
| HTTP/2 protocol error | HTTP/2 not enabled or incompatible intermediate proxy |
| `grpcurl` reports Unavailable | Could be DNS, connect, TLS, HTTP/2, or backend unavailable |

Do not conclude `UNAVAILABLE` always means the backend crashed. Use `grpcurl -vv`, Nginx error logs, and application logs with request IDs to isolate the cause.

### 9.3. Protecting Metadata and Logs

Metadata can hold bearer tokens, session IDs, emails, or identifying data. Do not log full metadata or request bodies into Nginx logs by default. Log only request IDs, service/method, upstreams, timings, and necessary diagnostic fields; enforce read permissions and retention.

## 10. Lab: Python Greeter Behind Nginx and Testing with grpcurl

The lab creates a local gRPC server, enables reflection, puts Nginx in front as an HTTP/2 reverse proxy, and calls both paths: directly to the backend and through Nginx. Run only in a lab environment on dedicated ports.

### 10.1. Create a Proto with All RPC Types

Create a working directory:

```bash
mkdir -p /tmp/grpc-nginx-lab
cd /tmp/grpc-nginx-lab
```

Create `greeter.proto`:

```protobuf
syntax = "proto3";

package demo.v1;

service Greeter {
  rpc SayHello(HelloRequest) returns (HelloReply);
  rpc WatchGreetings(WatchRequest) returns (stream HelloReply);
  rpc CollectNames(stream HelloRequest) returns (HelloReply);
  rpc Chat(stream HelloRequest) returns (stream HelloReply);
}

message HelloRequest {
  string name = 1;
}

message WatchRequest {
  string name = 1;
  int32 count = 2;
}

message HelloReply {
  string message = 1;
}
```

The service includes one unary method, one server-streaming method, one client-streaming method, and one bidirectional-streaming method.

### 10.2. Install Dependencies and Generate Python Code

Create a virtual environment and install lab libraries:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install grpcio grpcio-tools grpcio-reflection
```

On Windows PowerShell, the virtual environment activation command looks like `.venv\Scripts\Activate.ps1`; if PowerShell script policy blocks it, use an activation method approved by your administration environment.

Generate code from proto:

```bash
python -m grpc_tools.protoc \
  -I. \
  --python_out=. \
  --grpc_python_out=. \
  greeter.proto
```

After this step, `greeter_pb2.py` and `greeter_pb2_grpc.py` should exist.

### 10.3. Create a gRPC Server with Reflection

Create `server.py`:

```python
from concurrent import futures
import grpc
from grpc_reflection.v1alpha import reflection

import greeter_pb2
import greeter_pb2_grpc


class Greeter(greeter_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        return greeter_pb2.HelloReply(
            message=f"Xin chao, {request.name}!"
        )

    def WatchGreetings(self, request, context):
        count = max(0, min(request.count, 10))
        for index in range(count):
            yield greeter_pb2.HelloReply(
                message=f"Chao {request.name}, lan {index + 1}"
            )

    def CollectNames(self, request_iterator, context):
        names = [request.name for request in request_iterator]
        return greeter_pb2.HelloReply(
            message="Da nhan: " + ", ".join(names)
        )

    def Chat(self, request_iterator, context):
        for request in request_iterator:
            yield greeter_pb2.HelloReply(
                message=f"Echo: {request.name}"
            )


def main():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    greeter_pb2_grpc.add_GreeterServicer_to_server(
        Greeter(), server
    )

    service_names = (
        greeter_pb2.DESCRIPTOR.services_by_name["Greeter"].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(service_names, server)

    server.add_insecure_port("127.0.0.1:50051")
    server.start()
    print("gRPC server listening on 127.0.0.1:50051")
    server.wait_for_termination()


if __name__ == "__main__":
    main()
```

Run the server:

```bash
python server.py
```

The server binds only to loopback `127.0.0.1:50051`, not exposed externally. This is a lab server without authentication, authorization, or TLS; do not use this configuration in production.

### 10.4. Test the Backend Directly with grpcurl

In another terminal, verify reflection:

```bash
grpcurl -plaintext 127.0.0.1:50051 list
grpcurl -plaintext 127.0.0.1:50051 describe demo.v1.Greeter
```

Invoke the unary method:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan"}' \
  127.0.0.1:50051 \
  demo.v1.Greeter/SayHello
```

Expected output contains a greeting for Lan. Invoke server streaming:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan","count":3}' \
  127.0.0.1:50051 \
  demo.v1.Greeter/WatchGreetings
```

Invoke client streaming:

```bash
grpcurl -plaintext -d @ \
  127.0.0.1:50051 \
  demo.v1.Greeter/CollectNames <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

Invoke bidirectional streaming:

```bash
grpcurl -plaintext -d @ \
  127.0.0.1:50051 \
  demo.v1.Greeter/Chat <<'EOF'
{"name":"An"}
{"name":"Binh"}
EOF
```

If direct calls fail, fix the server/schema/reflection before adding Nginx to the test path.

### 10.5. Create an Nginx HTTP/2 Proxy for the Lab

Create a standalone configuration file `nginx-grpc-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-grpc-lab.pid;
error_log /tmp/nginx-grpc-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format grpc_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time"';

    access_log /tmp/nginx-grpc-lab-access.log grpc_lab;

    upstream greeter_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 127.0.0.1:18080;
        http2 on;
        server_name localhost;

        location / {
            grpc_pass grpc://greeter_backend;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 30s;
        }
    }
}
```

This is a dedicated `main`-level configuration for the lab. If an older Nginx version does not support `http2 on;`, replace it with the corresponding HTTP/2 listener syntax, e.g., `listen 127.0.0.1:18080 http2;`. Do not place both configuration styles simultaneously if the version does not require it.

Validate and start the exact instance:

```bash
sudo nginx -t -c /tmp/nginx-grpc-lab.conf
sudo nginx -c /tmp/nginx-grpc-lab.conf
```

Do not paste the entire `events`/`http` blocks into a production Nginx config that already defines those contexts. The lab uses its own PID, logs, and port.

### 10.6. Invoke the Same RPCs Through Nginx

Query reflection through Nginx:

```bash
grpcurl -plaintext 127.0.0.1:18080 list
grpcurl -plaintext 127.0.0.1:18080 describe demo.v1.Greeter
```

Invoke unary through Nginx:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan"}' \
  127.0.0.1:18080 \
  demo.v1.Greeter/SayHello
```

Test streaming through Nginx using the commands from section 10.4, replacing only the backend address with `127.0.0.1:18080`. If direct calls succeed while calls through Nginx fail, focus on checking the HTTP/2 listener, `grpc_pass`, port, location, and Nginx logs.

### 10.7. Inspect Access Logs and Error Logs

After RPCs complete, read:

```bash
tail -n 30 /tmp/nginx-grpc-lab-access.log
tail -n 30 /tmp/nginx-grpc-lab-error.log
```

Cross-check upstream address `127.0.0.1:50051`, HTTP status, connect/header/response timings, and any errors. Long-lived gRPC streams may cause access logs to be written only when the RPC ends.

### 10.8. Test Controlled Faults

- Stop the Python server and call again through Nginx: observe upstream connection failures.
- Point `grpc_pass` to a port with no listener: inspect the error log.
- Disable reflection in the server: `list` fails, yet invoking methods via `-proto` or `-protoset` still works if the service is active.
- Set a short `grpc_read_timeout` and create a server stream with a long silent gap: observe the stream getting terminated.
- Call a non-existent method: distinguish method/service errors from connection errors.
- Send requests with missing or invalid fields: observe the gRPC status returned by the application.

Never induce faults by altering firewalls or routes on a production machine.

### 10.9. Stop the Lab Instance

Stop the lab Nginx instance with:

```bash
sudo nginx -s quit -c /tmp/nginx-grpc-lab.conf
```

Stop the Python server using Ctrl+C in its running terminal. Do not use `systemctl restart nginx` to clean up a lab instance running with its own PID.

## 11. Quick Troubleshooting Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `grpcurl` reports connection refused | Wrong port or backend/Nginx not listening | `ss -lntp`, processes, upstream address |
| `grpcurl` reports deadline exceeded while connecting | Network, DNS, TLS handshake, or HTTP/2 listener | `-vv`, connect timeout, Nginx error log |
| `grpcurl list` reports server lacks reflection support | Reflection disabled or blocked | Use `.proto`/`protoset`, check reflection service |
| Direct call works, via Nginx fails | HTTP/2 listener, `grpc_pass`, location, or upstream | Compare direct vs. proxy commands and access/error logs |
| Nginx reports `unknown directive grpc_pass` | Binary/module lacks gRPC module | Check version/build/package |
| Client reports HTTP/2 protocol error | HTTP/2 disabled or intermediate proxy incompatible | ALPN, listener, CDN/LB, and Nginx config |
| TLS certificate verify failed | Invalid CA, SAN, hostname, or chain | `-cacert`, `-authority`, certificate chain |
| Backend TLS fails behind Nginx | Missing SNI or upstream CA trust | `grpc_ssl_server_name`, `grpc_ssl_name`, `grpc_ssl_verify` |
| HTTP status 200 yet RPC fails | Non-zero gRPC `grpc-status` trailer | Read grpcurl output and backend status |
| `UNAUTHENTICATED` | Missing/invalid token or client certificate | Metadata, token expiry, mTLS |
| `PERMISSION_DENIED` | Valid identity but insufficient permissions | Authorization policy, tenant/role |
| `UNIMPLEMENTED` | Wrong service/method or backend hasn't implemented it | `describe`, proto version, deployment |
| `UNAVAILABLE` | Backend, network, upstream, or proxy failure | Direct vs. proxy, Nginx error log |
| `DEADLINE_EXCEEDED` | Client/backend deadline too short or slow RPC | `-max-time`, service deadline, traces |
| Stream cut during silence | `grpc_read_timeout` or upstream layer idle timeout | Heartbeats, per-hop timeouts |
| Upload stream cut | `grpc_send_timeout`, slow producer, or backpressure | Client input, Nginx logs, server reads |
| Schema mismatch results | Proto/protoset does not match server version | Sync descriptors with deployment |
| Duplicate RPCs or repeated side effects | Retried after server partially processed | Idempotency keys, retry policies, and app logs |

### 11.1. Step-by-Step Diagnostic Order

1. Call the backend directly with `grpcurl` from an environment Nginx can reach.
2. Call the same command through Nginx, keeping schema, metadata, and deadline identical.
3. Check DNS/IP/port and TCP connectivity to the upstream.
4. Confirm HTTP/2 on both client → Nginx and Nginx → backend.
5. Verify TLS, CA, SNI, and authority on each hop.
6. Check reflection or local schema sources.
7. Cross-check gRPC statuses/trailers, HTTP status, and Nginx error logs.
8. Check deadlines, `grpc_read_timeout`, `grpc_send_timeout`, and CDN/LB timeouts.
9. Check metadata/authentication, method routing, and service versions.
10. Change only one variable at a time and re-run the same RPC to compare.

## 12. Practice Exercises

### Exercise A — Distinguishing h2c from Standard HTTP

Nginx listens on port 8080 using HTTP/1.1. You run:

```bash
grpcurl -plaintext localhost:8080 list
```

The command fails with an HTTP/2 error.

**Question:** Why didn't `-plaintext` make the command succeed?

**Answer:** `-plaintext` only selects HTTP/2 without TLS (h2c). The listener must still support HTTP/2; a plain HTTP/1.1 listener is insufficient to serve gRPC.

### Exercise B — Reflection Disabled

`grpcurl host:443 list` reports the server does not support reflection, yet the backend owner provides `greeter.proto`.

**Task:** write the commands to list services and call `SayHello`.

**Sample answer:**

```bash
grpcurl -import-path ./proto -proto greeter.proto host:443 list

grpcurl -import-path ./proto -proto greeter.proto \
  -d '{"name":"Lan"}' host:443 demo.v1.Greeter/SayHello
```

### Exercise C — HTTP 200 Yet RPC Returns an Error

Nginx access logs record `$status=200`, while `grpcurl` displays `NOT_FOUND`.

**Question:** Why are the two results not contradictory?

**Answer:** `$status` is the HTTP-level status. The gRPC status is sent in the `grpc-status` trailer; HTTP 200 does not guarantee the RPC status is `OK`.

### Exercise D — Authority and Certificate

You connect to `127.0.0.1:18443`, while the certificate is valid for `grpc.example.test`.

**Task:** write a command using the internal CA and right authority.

**Answer:**

```bash
grpcurl -cacert ./ca.pem -authority grpc.example.test \
  127.0.0.1:18443 list
```

### Exercise E — Streaming Times Out

A server stream sends a message every 10 seconds, while Nginx has `grpc_read_timeout 5s`.

**Question:** What happens? Should you raise `grpc_read_timeout` or set a client deadline?

**Answer:** Because the silent gap between two reads exceeds 5 seconds, Nginx can close the stream. `grpc_read_timeout` must exceed legitimate silent gaps; the overall client deadline is a separate bound that must match business requirements.

### Exercise F — Retrying Data-Mutating RPCs

An order-creation RPC encounters a network failure after the backend committed, before the client received the response. The proxy or client automatically retries.

**Question:** Risks and mitigations?

**Answer:** Can create duplicate orders because the server already processed the first attempt. Use idempotency keys/operation IDs, transactions, and safe retry policies; never enable retries for side-effecting RPCs without duplicate-prevention design.

### Exercise G — mTLS

A gRPC endpoint requires a client certificate. `grpcurl` only passes `-cacert`, so the handshake is rejected.

**Question:** What needs to be added?

**Answer:** Provide the client certificate/private key pair using `-cert` and `-key`, while continuing to supply the appropriate CA to verify the server:

```bash
grpcurl -cacert ./root-ca.pem \
  -cert ./client.pem \
  -key ./client-key.pem \
  grpc.example.test:443 list
```

## 13. Pre-Test and Deployment Checklist

- [ ] Nginx binary includes HTTP/2 support and the required gRPC module.
- [ ] Client-facing listener enables HTTP/2 and version-appropriate TLS.
- [ ] `grpc_pass` points to the right upstream; `grpc://` is distinguished from `grpcs://`.
- [ ] Backend verified directly with `grpcurl` before testing through Nginx.
- [ ] Reflection enabled intentionally or matching `.proto`/`protoset` available.
- [ ] Service path and method names match package/service in proto.
- [ ] JSON request matches schema and is encoded into Protobuf by `grpcurl`.
- [ ] Tested unary, server streaming, client streaming, and bidi streaming if supported by the service.
- [ ] Metadata, authorization, tenant, and trace IDs are sent in the proper scope.
- [ ] `:authority`, SNI, SAN, CA, and client certificates are accurate for TLS/mTLS.
- [ ] `grpc_connect_timeout`, `grpc_send_timeout`, and `grpc_read_timeout` fit the workload type.
- [ ] Client/backend RPC deadlines are not confused with Nginx idle timeouts.
- [ ] Inspect gRPC status/trailers rather than concluding success from HTTP 200 alone.
- [ ] Access/error logs record upstream addresses and needed timings; no tokens/secrets logged.
- [ ] Retries do not cause duplicate side effects; write RPCs have idempotency.
- [ ] Checked path through CDN/LB/WAF and timeouts at every layer.
- [ ] `nginx -t` succeeded before reload; logs checked after changes.

## 14. References

- [NGINX HTTP gRPC module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — `grpc_pass`, timeouts, upstream TLS, and related directives.
- [grpcurl README](https://github.com/fullstorydev/grpcurl) — installation, reflection, proto/protoset, metadata, TLS, and streaming.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/) — RPCs, metadata, deadlines, and streaming.
- [gRPC Server Reflection](https://grpc.io/docs/guides/reflection/) — enabling and using reflection.

---

### Remember

Testing gRPC through Nginx must confirm **HTTP/2 on both hops**, accurate schemas, valid authority/TLS, metadata, and the final RPC status. Nginx uses `grpc_pass` to proxy gRPC; `grpcurl` uses reflection, `.proto`, or `protoset` to discover and invoke methods. Test the backend directly first, then run the same RPC through Nginx to isolate faults.

An HTTP 200 response does not guarantee the RPC succeeded: read `grpc-status` in trailers and `grpcurl` output. For streams, `grpc_read_timeout`/`grpc_send_timeout` are I/O wait intervals, whereas `-max-time` is the total deadline set by the client. Combine TLS/mTLS, metadata, timeout, retry, upstream log, and idempotency checks to test gRPC services safely and reproducibly.

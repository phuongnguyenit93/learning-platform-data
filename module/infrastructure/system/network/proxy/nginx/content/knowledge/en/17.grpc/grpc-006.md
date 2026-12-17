# Unary RPCs, Streaming, and Choosing Timeouts

## 1. Why Can an RPC Run Longer Than a Timeout?

Nginx can sit in front of a gRPC service to route calls from clients to one or more backends:

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"HTTP/2 + gRPC"| N["Nginx\nHTTP/2 listener"]
    N -->|"gRPC over HTTP/2"| A["gRPC backend"]
    A --> S["Application / database"]
~~~

An RPC call can be unary (one request, one response), server streaming (one request, many responses), client streaming (many requests, one response), or bidirectional streaming (both sides send multiple messages).

Each RPC type has different data transfer cadences and wait times. Unary calls may wait several seconds for the backend to process before returning a response. A server stream can stay alive for minutes if the server sends messages periodically. A bidi stream may have periods where only one side emits data.

The Nginx gRPC module provides directives such as `grpc_connect_timeout`, `grpc_send_timeout`, and `grpc_read_timeout`. They primarily control **wait intervals during I/O phases**, and are not synonymous with the overall business **RPC deadline**.

Setting `grpc_read_timeout 10s` does not mean every RPC must complete within 10 seconds. If the backend sends data steadily, a stream can last longer than 10 seconds. Conversely, an RPC running for only 5 seconds can time out if Nginx receives no response data within the configured interval.

This lesson belongs to the **gRPC** chapter of the **NETWORK_PROXY_NGINX** module: practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while connecting to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish unary, server streaming, client streaming, and bidirectional streaming.
2. Explain the roles of `grpc_connect_timeout`, `grpc_send_timeout`, and `grpc_read_timeout`.
3. Distinguish inter-I/O timeouts from **RPC deadlines / total deadlines**.
4. Understand `grpc-timeout` metadata, cancellation, and deadline propagation.
5. Distinguish HTTP/2 PING, gRPC messages, and application heartbeats.
6. Configure Nginx `grpc_pass`, HTTP/2 frontend, upstreams, TLS, and logging.
7. Understand why HTTP status 200 is not enough to prove RPC success; `grpc-status` in trailers must be checked.
8. Evaluate retries, idempotency, streaming, and cancelling work when deadlines expire.
9. Practice with Nginx, a Node.js gRPC server, and `grpcurl` to compare slow unary RPCs against steadily progressing streams.

## 2. Four RPC Types and Data Flow Shapes

gRPC defines services and methods in Protocol Buffers. Example:

~~~protobuf
syntax = "proto3";

package timing;

service Timing {
  rpc UnaryDelay(DelayRequest) returns (DelayReply);
  rpc ServerStream(DelayRequest) returns (stream DelayReply);
  rpc ClientStream(stream DelayRequest) returns (DelayReply);
  rpc Bidi(stream DelayRequest) returns (stream DelayReply);
}

message DelayRequest {
  uint32 delay_ms = 1;
  uint32 interval_ms = 2;
  uint32 count = 3;
  string text = 4;
}

message DelayReply {
  string message = 1;
  uint32 sequence = 2;
}
~~~

### 2.1. Unary RPC: One Request, One Response

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Unary request
    Note over S: Business processing / waiting on dependencies
    S-->>C: One response
    Note over C,S: RPC ends with grpc-status in trailers
~~~

Examples: order lookup, fetching user profile, confirming a transaction. A unary RPC can remain silent throughout backend processing. If the server has not sent response headers/messages within `grpc_read_timeout`, Nginx may terminate the call before the client's application deadline expires.

### 2.2. Server Streaming: One Request, Many Responses

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: One request
    S-->>C: Message 1
    S-->>C: Message 2
    S-->>C: Message 3
    Note over C,S: Stream can span multiple timeout periods
    S-->>C: Trailers + grpc-status
~~~

Examples: receiving events, chunked large results, progress status updates. If the server sends a message every 4 seconds and `grpc_read_timeout` is 15 seconds, the stream can last longer than 15 seconds. If the server pauses for 20 seconds, the read timeout may fire even though the stream did not intend to end.

### 2.3. Client Streaming: Many Requests, One Response

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Message 1
    C->>S: Message 2
    C->>S: Message 3
    C->>S: Half-close request stream
    Note over S: Aggregate / process
    S-->>C: One response
    S-->>C: Trailers + grpc-status
~~~

Examples: sending telemetry samples, batch uploads, or aggregating chunks. During the client sending phase, Nginx must transfer request messages to the upstream. `grpc_send_timeout` governs the wait interval between successive writes of request data to the server. Once the client finishes its stream, the server may process for some time before responding; at that point `grpc_read_timeout` becomes the critical timeout.

### 2.4. Bidirectional Streaming: Many Messages Both Ways

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as gRPC server
    C->>S: Message A
    S-->>C: Reply A
    C->>S: Message B
    C->>S: Message C
    S-->>C: Reply B
    S-->>C: Reply C
    Note over C,S: Two independent message flows in the same RPC
    C->>S: Half-close request stream
    S-->>C: Trailers + grpc-status
~~~

Examples: device control, state synchronization, or real-time data transfer. In bidi streaming, one side may pause sending messages while the other side remains active. You must identify **which I/O direction each timeout protects** and whether that silent period is valid under the application protocol.

| RPC Type | Request from Client | Response from Server | Where Long Waits Can Occur |
| --- | --- | --- | --- |
| Unary | One message | One message | Backend processing before response. |
| Server streaming | One message | Many messages | Idle gaps between response messages. |
| Client streaming | Many messages | One response | Request upload; processing after client half-closes. |
| Bidirectional streaming | Many messages | Many messages | Either or both directions may pause sending messages. |

**The RPC type dictates the data pattern; the deadline dictates the total time budget; Nginx timeouts protect specific I/O intervals.** All three concepts must be designed together.

## 3. gRPC Runs Over HTTP/2

gRPC normally uses HTTP/2 as its transport. A method call has a path such as:

~~~text
/timing.Timing/UnaryDelay
~~~

The request carries HTTP/2 pseudo-headers such as:

~~~text
:method: POST
:scheme: https
:path: /timing.Timing/UnaryDelay
:authority: grpc.example.com
content-type: application/grpc
te: trailers
grpc-timeout: 15000m
~~~

gRPC messages are framed inside HTTP/2 DATA frames. When the RPC finishes, the server typically sends trailers containing `grpc-status` and optionally `grpc-message` or other metadata.

A successful response may look like:

~~~text
:status: 200
content-type: application/grpc
...
grpc-status: 0
~~~

**HTTP 200 by itself does not mean the RPC succeeded.** The gRPC client must read `grpc-status` in trailers. An RPC can end with HTTP 200 while carrying `grpc-status: 4` (DEADLINE_EXCEEDED), `grpc-status: 14` (UNAVAILABLE), or another application error code.

### 3.1. HTTP Status and gRPC Status Differ

| Signal | Layer | Meaning |
| --- | --- | --- |
| HTTP/2 `:status: 200` | HTTP transport | HTTP response returned; does not conclude RPC success. |
| `grpc-status: 0` | gRPC | RPC finished successfully. |
| `grpc-status: 4` | gRPC | DEADLINE_EXCEEDED. |
| `grpc-status: 14` | gRPC | UNAVAILABLE. |
| HTTP 502/503/504 generated by proxy | HTTP/proxy | May indicate connection or transport failure before valid trailers arrive. |

If Nginx times out waiting on the upstream, it may generate HTTP 504 instead of receiving RPC-terminating trailers from the application. The gRPC client may surface this as a transport error or map the HTTP status per library rules. Do not confuse it with a `grpc-status` explicitly returned by the application server.

### 3.2. Trailers Matter for Streaming

Server streaming is not complete merely because the client received the final expected message. The client still needs trailers and the final status. If the stream is cut before trailers arrive, the client may receive several messages and still fail the RPC with an error.

This matters for incremental data processing: **receiving a partial response does not prove the entire stream succeeded**. Applications must handle final status, resume, or deduplicate if needed.

## 4. Three Primary Timeouts in the Nginx gRPC Module

Example:

~~~nginx
location /timing.Timing/ {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 15s;
    grpc_read_timeout 30s;
}
~~~

| Directive | Phase | Meaning |
| --- | --- | --- |
| `grpc_connect_timeout` | Nginx opens connection to gRPC upstream | Bounds time to establish connection. |
| `grpc_send_timeout` | Nginx writes request to gRPC upstream | Wait interval between successive writes to upstream. |
| `grpc_read_timeout` | Nginx reads response from gRPC upstream | Wait interval between successive reads from upstream. |

The defaults for these directives are typically 60 seconds. Verify against your deployed Nginx version and configurations inherited from parent contexts.

### 4.1. grpc_connect_timeout

This directive applies to establishing the TCP/TLS connection to an upstream peer. It does not limit how long the server spends processing the RPC after the connection succeeds.

Example:

~~~nginx
grpc_connect_timeout 2s;
~~~

If the backend is not listening on the port, the connection may be refused immediately. If a firewall drops packets, Nginx may wait until the timeout expires. Unresolvable DNS, wrong routes, or network namespaces can also make an upstream unreachable; inspect the error log to classify the failure.

### 4.2. grpc_send_timeout

`grpc_send_timeout` limits the interval between successive write operations when Nginx sends a request to the gRPC server. It does not mean the entire client stream must finish uploading within that exact number of seconds.

A client-streaming RPC transmitting one message every 3 seconds can run for several minutes without violating `grpc_send_timeout 10s`, as long as Nginx can write subsequent data within the allowed interval.

If the server stops reading requests, the socket experiences backpressure, and Nginx cannot write further data within the configured period, a timeout can occur. This is an Nginx → upstream request-direction issue, not the server taking too long to compute a response.

### 4.3. grpc_read_timeout

`grpc_read_timeout` limits the interval between successive reads from the gRPC upstream. This is the directive most likely to cut off silent unary or server-streaming RPCs.

Example:

~~~nginx
grpc_read_timeout 10s;
~~~

- Unary server waits 8 seconds before returning a response: may time out if Nginx receives no upstream data for more than 10 seconds.
- Server stream sends a message every 4 seconds: can run longer than 10 seconds.
- Server stream sends one message then stays silent for 20 seconds: may time out after about 10 seconds of silence.
- Bidi stream with continuous client messages while the server returns nothing: activity on the client → server direction does not necessarily reset the read timeout from the server.

**This is an idle/gap timeout, not the total RPC deadline.**

### 4.4. An RPC Can Last Longer Than the Timeout

Suppose `grpc_read_timeout 5s`:

~~~text
t=0s    Server sends message 1
t=2s    Server sends message 2
t=4s    Server sends message 3
t=6s    Server sends message 4
...
t=20s   Server sends message 11 and ends
~~~

Total duration is 20 seconds, exceeding 5 seconds, yet each gap is only 2 seconds. The stream can complete successfully.

Conversely:

~~~text
t=0s    Server sends message 1
t=1s    Server has not sent a new message
t=2s    No data
...
t=5s    Read wait expires
t=9s    Server intended to send message 2
~~~

Nginx may have already terminated the stream before the second message arrives.

## 5. RPC Deadline: Business Limit on Total Time

A **deadline** is the absolute point in time by which the client wants the RPC to finish. It differs from an idle timeout because the deadline runs from the start of the call, even when messages arrive steadily.

Example where the client sets an 8-second deadline:

~~~text
t=0s    RPC starts; deadline at t=8s
t=2s    Server returns message
t=4s    Server returns message
t=6s    Server returns message
t=8s    Deadline expires if RPC has not finished
~~~

Even though the server sends a message every 2 seconds and Nginx never breaches `grpc_read_timeout 5s`, the client can terminate the RPC when the 8-second deadline expires.

### 5.1. Deadlines Are Set in the Client API

gRPC client libraries usually expose deadline or timeout options in their API. Conceptual example:

~~~javascript
const deadline = new Date(Date.now() + 8000);

client.unaryDelay(
  { delayMs: 15000 },
  new grpc.Metadata(),
  { deadline },
  (error, response) => {
    if (error) {
      console.error("RPC failed:", error.code, error.details);
      return;
    }
    console.log(response);
  }
);
~~~

This is an example for a gRPC JavaScript client built from a service definition; method/field names must match generated code or the dynamic loader. Other libraries and languages have their own syntax. Deadlines are often expressed in APIs as an absolute timestamp, though the wire value sent is the remaining duration.

**Setting a client deadline does not automatically stop backend work.** When the client cancels the RPC, the server and downstream dependencies must handle cancellation to halt queries or tasks whenever possible.

### 5.2. grpc-timeout Metadata

On the wire, gRPC can represent the remaining duration via `grpc-timeout` metadata. Example:

~~~text
grpc-timeout: 15000m
~~~

The value above represents 15,000 milliseconds (15 seconds). Units can be:

| Symbol | Unit |
| --- | --- |
| `H` | Hours |
| `M` | Minutes |
| `S` | Seconds |
| `m` | Milliseconds |
| `u` | Microseconds |
| `n` | Nanoseconds |

Wire values have length constraints per protocol; the client library is responsible for producing valid values and tracking remaining time. Normally, you should not manually construct `grpc-timeout` in Nginx configs. Set deadlines via the gRPC API so the library manages and transmits valid metadata.

Nginx's gRPC proxy forwards the protocol/metadata, but `grpc_read_timeout` does not become an RPC deadline merely because the request carries `grpc-timeout`. Nginx does not replace the deadline/cancellation logic of the gRPC runtime.

### 5.3. Deadline Propagation Across Multiple Services

~~~mermaid
flowchart LR
    C["Client\nDeadline 8s"] --> A["API Gateway\n8s remaining"]
    A --> B["Order Service\n6s remaining"]
    B --> D["Inventory Service\n3s remaining"]
    D --> E["Database"]
~~~

If an API calls multiple downstream services, propagate the **remaining time budget** rather than having each service set a fresh timeout longer than the original deadline.

Example:

- Client sets an 8-second deadline.
- Gateway has spent 2 seconds, leaving about 6 seconds.
- Order service calls inventory with the appropriate remaining deadline.
- Inventory should not start a 10-second job when the entire request only has 3 seconds left.

Many gRPC libraries propagate deadlines/cancellation via context, though exact behavior depends on language and API. Verify in your actual runtime; do not assume Nginx recalculates deadlines for downstream calls.

### 5.4. Nginx Timeouts and Client Deadlines Must Align

An illustrative design:

~~~text
Client RPC deadline:              20s
Application processing budget:   16s
Nginx grpc_read_timeout (idle):    25s
Outer load balancer deadline:     23s
~~~

Numbers illustrate relationships only. Because `grpc_read_timeout` is an idle timeout, it can allow streams to run longer than 25 seconds if messages keep arriving. The client/application deadline remains the overall bound.

If the client deadline is 20 seconds while Nginx read timeout is 5 seconds and the server sends no data during the first 6 seconds, Nginx can cut off the RPC before the client deadline expires. Conversely, Nginx may wait longer than the client; the client expires and cancels the stream before Nginx hits its idle timeout.

**Choose timeouts using two separate questions:** how long may the server stay silent between data chunks? And how long may the entire RPC take at most?

## 6. Cancellation When a Deadline Expires

When a deadline expires, the gRPC client typically cancels the RPC. Over HTTP/2, stream cancellation is signaled via stream-level reset/cancellation without necessarily closing the entire HTTP/2 connection.

A server should observe cancellation:

- Cancel database queries if supported by the driver.
- Cancel outbound HTTP requests to dependencies.
- Stop associated timers and background work.
- Free buffers, subscriptions, and resources.
- Avoid continuing side effects after the client stops waiting, unless business requirements demand durable completion.

If the server ignores cancellation, the client may have already reported deadline exceeded while the backend continues consuming CPU, database connections, and worker slots.

### 6.1. Cancellation Does Not Equal Rollback

An order-creation RPC might have already committed data before the client deadline expired. The client receives no response and does not know the outcome. On retry, the application might create a second order unless an idempotency key or status-lookup mechanism exists.

Therefore:

- Deadlines limit waiting time.
- Cancellation asks to abort interruptible work.
- Transactions/rollbacks depend on application and database semantics.
- Idempotency/deduplication handles ambiguous outcome scenarios.

Do not infer from a client receiving `DEADLINE_EXCEEDED` that the backend definitely did not execute the operation.

## 7. HTTP/2 PING, gRPC Messages, and Application Heartbeats

A gRPC stream may go without messages for some period. Three mechanisms are commonly confused:

| Mechanism | Layer | Effect | Is It an RPC Response Message? |
| --- | --- | --- | --- |
| HTTP/2 PING | HTTP/2 connection | Checks/maintains connection liveness at transport. | No. |
| gRPC application message | Stream/RPC | Service-defined request/response data. | Yes. |
| Application heartbeat message | App protocol inside gRPC stream | Reports progress, status, or keeps stream active per service contract. | Yes, if defined in proto. |

HTTP/2 PING can help detect unresponsive connections, but should not be assumed equivalent to a gRPC response message or guaranteed to reset all per-stream idle timeouts. `grpc_read_timeout` tracks upstream data read operations; test the actual behavior of your Nginx version and transport rather than relying on connection-level PINGs.

### 7.1. Heartbeat Messages for Server Streaming

If a stream can legitimately sit without business events, the service can define an explicit heartbeat message:

~~~protobuf
message StreamEvent {
  oneof payload {
    OrderUpdated order_updated = 1;
    Heartbeat heartbeat = 2;
  }
}

message Heartbeat {
  int64 sent_at_unix_ms = 1;
}
~~~

The server sends heartbeat messages on a period shorter than the shortest idle timeout along the path. Clients distinguish heartbeats from business events and do not render heartbeats as user data.

Do not mechanically add heartbeats to every RPC. Unary calls cannot emit multiple heartbeat responses if the contract allows only one response; use deadlines and backend/application progress instead. For server/bidi streaming, heartbeats can be part of the schema if the service contract calls for them.

### 7.2. Heartbeats Must Make Progress in the Upstream Direction

For server streaming, response heartbeats sent by the server produce upstream → Nginx traffic and help avoid overly long read silences.

For client streaming, continuous client request messages do not guarantee resetting `grpc_read_timeout` because the read timeout applies to the upstream response direction. Either the server returns responses (if the contract allows) or the client designs RPCs/streams suited to feedback requirements.

For bidi streaming, both sides can send independently; define heartbeats/ACKs per direction if bidirectional liveness is required.

## 8. Configuring Nginx as a gRPC Reverse Proxy

### 8.1. gRPC Frontends Require HTTP/2

gRPC normally requires HTTP/2. An HTTPS server block:

~~~nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 3s;
        grpc_send_timeout 15s;
        grpc_read_timeout 45s;
    }
}
~~~

Syntax for enabling HTTP/2 depends on the Nginx version. In newer versions, `http2 on;` can be used in the server context alongside the SSL listener; `listen ... http2` is common in older versions and may be marked deprecated in newer versions. Check documentation for your exact version before deploying.

If clients connect over TLS, ALPN must negotiate HTTP/2. An HTTPS endpoint supporting only HTTP/1.1 cannot serve standard native gRPC.

### 8.2. Defining Upstream and Location

~~~nginx
upstream grpc_backend {
    server 10.0.2.21:50051;
    server 10.0.2.22:50051;
}

server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location /inventory.Inventory/ {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 3s;
        grpc_send_timeout 20s;
        grpc_read_timeout 60s;
    }
}
~~~

RPC paths take the form `/package.Service/Method`, so locations can match the package/service prefix. Nginx forwards matching gRPC methods to the backend.

Addresses `10.0.2.21` and `10.0.2.22` are examples only. Peers must genuinely serve gRPC over HTTP/2 and share compatible services/methods, schemas, authentication, and versions.

### 8.3. Do Not Use proxy_pass for Native gRPC

With the gRPC module, use:

~~~nginx
grpc_pass grpc://grpc_backend;
~~~

Do not substitute `proxy_pass http://grpc_backend;` expecting Nginx to understand gRPC framing/trailers/HTTP2. The HTTP proxy module and gRPC proxy module have separate directives.

`grpc_pass` accepts gRPC upstreams via the appropriate scheme. `grpc://` uses non-TLS gRPC on the upstream hop; `grpcs://` uses TLS to the backend.

### 8.4. Forwarding Metadata

The Nginx gRPC module provides `grpc_set_header` to set headers sent to the upstream:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpc://grpc_backend;
    grpc_set_header Host $host;
}
~~~

Do not use `proxy_set_header` inside a gRPC location as if it were the same module. Review headers/metadata passed per application policy; do not log access tokens or sensitive data.

## 9. Client-Side TLS and gRPC Upstream TLS

There can be two independent TLS hops:

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"TLS + HTTP/2"| N["Nginx"]
    N -->|"grpcs:// + HTTP/2"| B["gRPC backend"]
~~~

Client → Nginx TLS uses `ssl_certificate`/`ssl_certificate_key` in the server block. Nginx → gRPC backend TLS uses the `grpc_ssl_*` directives of the gRPC module.

Example:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpcs://inventory.internal.example:50051;

    grpc_ssl_server_name on;
    grpc_ssl_name inventory.internal.example;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    grpc_ssl_verify_depth 2;

    grpc_read_timeout 60s;
}
~~~

Meaning:

- `grpc_ssl_server_name on` enables sending SNI to the TLS backend.
- `grpc_ssl_name` sets the name used for SNI/hostname verification.
- `grpc_ssl_verify on` enables upstream certificate verification.
- `grpc_ssl_trusted_certificate` provides the trusted CA for verification.
- `grpc_ssl_verify_depth` limits chain depth per configuration.

Do not use `proxy_ssl_*` instead of `grpc_ssl_*` in a location using `grpc_pass`. gRPC upstream TLS has its own directives.

By default, SNI sending and upstream certificate verification may not be enabled as desired. **TLS encryption alone does not prove Nginx is talking to the right backend**; configure trust and hostname verification explicitly whenever peer identity protection is needed.

## 10. Choosing Timeouts by RPC Type

There is no single optimal timeout set for all RPCs. Start from application behavior.

| RPC Type | Timing Behavior | Configuration Considerations |
| --- | --- | --- |
| Fast read unary | Single response, relatively short processing. | Client/app deadline, connect/read timeouts. |
| Compute-heavy unary | Backend may stay silent before responding. | Overall deadline and `grpc_read_timeout` large enough for legitimate wait. |
| Steady-event server streaming | Continuous stream of response messages. | `grpc_read_timeout` larger than max gap between messages; heartbeats if needed. |
| Sparse-event server streaming | Can have long gaps with no data. | Idle timeouts across all hops, heartbeat messages, or reconnect policy. |
| Client streaming upload | Client sends many request messages. | `grpc_send_timeout`, flow control, client deadline, and server processing budget. |
| Bidi streaming | Two independent directions; either may pause. | Read/send gap timeouts, heartbeats/ACKs, stream lifetime, and cancellation. |

### 10.1. Unary RPC

Suppose client deadline is 15 seconds and backend processing takes 8 seconds. If `grpc_read_timeout` is 5 seconds and the server sends no response within that time, Nginx may time out early.

Configuring read to 20 seconds permits the 8-second wait, yet the client deadline should still align with SLOs. If the client only waits 6 seconds, the backend should not keep computing for 8 seconds without cancellation.

### 10.2. Server Streaming

Suppose the server sends a message every 10 seconds over a 10-minute stream. `grpc_read_timeout 15s` may be suitable if no other layer enforces a shorter idle timeout.

If the server may have no events for 1 minute, decide:

- Is this a legitimate idle gap? Then use heartbeat messages or raise idle timeouts.
- Does the stream not need to stay open when idle? Then close gracefully and reconnect when needed.
- Is there a hard stream lifetime? Then enforce it separately in the application/client.

### 10.3. Client Streaming

The client sends a request message every 2 seconds for 1 minute. `grpc_send_timeout 10s` does not mean the total upload must finish in 10 seconds. However, the client's overall deadline can terminate the RPC before the first minute ends; `grpc_connect_timeout` is irrelevant once the connection is established.

### 10.4. Bidirectional Streaming

If the client sends messages continuously while the server returns nothing, Nginx may hit `grpc_read_timeout`. If the server sends messages continuously while the client sends nothing, `grpc_send_timeout` does not necessarily expire just because no new requests exist; it relates to pending write operations. Distinguish **having no data to send** from **having data to write that is blocked by backpressure**.

## 11. Retries and Idempotency for gRPC

The Nginx gRPC module has corresponding retry directives such as:

~~~nginx
location /inventory.Inventory/ {
    grpc_pass grpc://grpc_backend;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 3s;
}
~~~

These directives control conditions and limits under which Nginx can pass an RPC to another upstream peer. Exact behavior depends on request/response state and Nginx version. Nginx cannot arbitrarily retry an RPC after it has already started sending a response to the client.

### 11.1. Retry Does Not Mean the Request Was Not Processed

Suppose Nginx sends a transaction-creating RPC to backend A:

1. Backend A receives the request.
2. A commits the transaction successfully.
3. The connection breaks before Nginx receives trailers.
4. Nginx retries on backend B.
5. Backend B also creates the transaction.

The result can be a duplicate transaction even though the client sent only one RPC.

For RPCs with side effects, you need:

- An idempotency key or stable request ID.
- Deduplication in the backend or datastore.
- Rules to determine outcomes when responses are lost.
- Retries restricted to tested policies.
- Distinguishing read methods from write methods.

Do not enable retries blindly for all errors. gRPC clients may also have their own retry policies; stacked retry layers can multiply call counts and trigger a retry storm.

### 11.2. Streaming Is Harder to Retry Than Unary

A server stream that already emitted several messages before losing connection cannot simply restart from the beginning without delivering duplicate messages to the client. A bidi stream that exchanged state on both sides is even harder to recover.

If resume is required, the application schema should include sequence IDs, cursors, or event IDs; the server should support replaying from the acknowledged position. Nginx does not persist message state to continue a stream on another backend.

## 12. Flow Control and Backpressure

HTTP/2 and gRPC have connection-level and stream-level flow control. If the client reads slowly or the server sends rapidly, flow control can pause transmission.

This can cause:

- Nginx to read upstream responses more slowly.
- The server to experience backpressure and stop writing.
- A read/write interval to exceed timeouts.
- Buffers or queues in the application to grow.
- The RPC to hit deadlines/cancellations while unconsumed messages remain.

Do not address this merely by increasing all timeouts. Inspect message size, consumer speed, concurrency, queue limits, streaming APIs, and client/server flow control.

### 12.1. Large Messages and Request Size

A large gRPC message may span many HTTP/2 DATA frames. The Nginx gRPC module has its own buffers/paths; message size limits in the gRPC library, request body limits, and proxy memory are separate layers.

Setting `client_max_body_size` should not be treated as the sole control for all gRPC messages in HTTP/2. Verify message limits on client/server, Nginx module, buffers, memory, and how HTTP/2 framing is handled per version.

### 12.2. Do Not Use Heartbeats to Mask Slow Consumers

If a client is not reading messages and the server is under backpressure, sending additional heartbeats will not solve the problem; it can even enlarge queues further. Heartbeats distinguish legitimate idleness from dead peers; they do not replace capacity planning or flow control.

## 13. Logging and Observing RPCs

Nginx can log timings and upstream peers:

~~~nginx
log_format grpc_trace
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';

server {
    listen 443 ssl http2;
    server_name grpc.example.com;

    access_log /var/log/nginx/grpc-access.log grpc_trace;
    error_log /var/log/nginx/grpc-error.log info;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_read_timeout 45s;
    }
}
~~~

This is an illustrative log/route template; the `grpc_backend` upstream and certificates must be properly defined in the active configuration.

| Field | Meaning | Cannot Conclude |
| --- | --- | --- |
| `$status` | HTTP status Nginx sent to the client. | Not the final gRPC status code in trailers. |
| `$request_time` | Duration the request existed until the access log was written. | Not a deadline enforced by Nginx. |
| `$upstream_addr` | Peer selected/contacted. | Does not say the RPC method completed business logic. |
| `$upstream_status` | Upstream HTTP status per attempt. | Does not replace `grpc-status` in trailers. |
| `$upstream_connect_time` | Time to connect to upstream. | Not server processing time. |
| `$upstream_header_time` | Time to receive upstream response headers. | Not arrival time of final trailers. |
| `$upstream_response_time` | Upstream response time as measured by the module. | Not per-message or per-stream-event latency. |

Access logs are typically written only when the request/stream ends. For a server stream lasting several minutes, you may not see an access log entry until the stream closes. Add application telemetry: RPC method, gRPC status, remaining deadline, cancellation, message count, stream duration, and trace ID.

### 13.1. HTTP 200 Yet RPC Error

If Nginx logs record HTTP 200, still check gRPC client/server metrics to verify whether trailers carried `grpc-status: 0`. An RPC can end with a gRPC-layer error status while HTTP transport remains 200.

If Nginx returns HTTP 504 before receiving trailers, cross-check the error log and upstream timings; do not assume the HTTP status represents an application-returned `grpc-status`.

### 13.2. Do Not Log Secret Metadata

gRPC metadata can carry authorization tokens, sessions, tenant IDs, or sensitive data. Avoid dumping full request headers/trailers in production. Log selected trace IDs, methods, statuses, and timings; redact credentials and follow retention policies.

## 14. Lab: Nginx Proxying to a Node.js gRPC Server

The lab reproduces three scenarios:

- A unary RPC waiting longer than `grpc_read_timeout` before returning a response.
- A server stream sending messages steadily, with total duration exceeding timeout yet completing successfully.
- A server stream sending one message then sitting silent too long and getting terminated.

Topology:

~~~mermaid
flowchart LR
    G["grpcurl client"] -->|"TLS + HTTP/2\n127.0.0.1:18443"| N["Nginx"]
    N -->|"gRPC h2c\n127.0.0.1:50051"| S["Node.js gRPC server"]
~~~

**Prerequisites:** a Linux lab machine with Node.js, npm, Nginx, OpenSSL, and `grpcurl`; ports 18443 and 50051 unused; permissions to create lab files, install test Nginx configs, and reload the right instance. The following commands are instructions for the learner to run in a dedicated lab directory without creating extra files in the lesson workspace.

### 14.1. Create Directory and Install Packages

~~~bash
mkdir -p grpc-timeout-lab
cd grpc-timeout-lab
npm init -y
npm install @grpc/grpc-js @grpc/proto-loader
~~~

Install `grpcurl` via your package manager or release binary matching your OS. Verify:

~~~bash
grpcurl -help
~~~

### 14.2. Define the Service in timing.proto

Create `timing.proto`:

~~~protobuf
syntax = "proto3";

package timing;

service Timing {
  rpc UnaryDelay(DelayRequest) returns (DelayReply);
  rpc ServerStream(DelayRequest) returns (stream DelayReply);
  rpc ServerStreamIdle(DelayRequest) returns (stream DelayReply);
  rpc ClientStream(stream DelayRequest) returns (DelayReply);
  rpc Bidi(stream DelayRequest) returns (stream DelayReply);
}

message DelayRequest {
  uint32 delay_ms = 1;
  uint32 interval_ms = 2;
  uint32 count = 3;
  string text = 4;
}

message DelayReply {
  string message = 1;
  uint32 sequence = 2;
}
~~~

### 14.3. Create the Node.js gRPC Server

Create `server.js`:

~~~javascript
const grpc = require("@grpc/grpc-js");
const protoLoader = require("@grpc/proto-loader");

const definition = protoLoader.loadSync("timing.proto", {
  keepCase: false,
  longs: String,
  enums: String,
  defaults: true,
  oneofs: true
});

const timing = grpc.loadPackageDefinition(definition).timing;
const server = new grpc.Server();

function bounded(value, fallback, min, max) {
  const n = Number(value || fallback);
  return Math.min(max, Math.max(min, n));
}

function unaryDelay(call, callback) {
  const delay = bounded(call.request.delayMs, 0, 0, 20000);
  const timer = setTimeout(() => {
    callback(null, {
      message: "unary complete after " + delay + "ms",
      sequence: 1
    });
  }, delay);

  call.on("cancelled", () => clearTimeout(timer));
}

function serverStream(call) {
  const count = bounded(call.request.count, 8, 1, 30);
  const interval = bounded(call.request.intervalMs, 2000, 100, 10000);
  let sequence = 0;

  const timer = setInterval(() => {
    sequence += 1;
    call.write({
      message: "stream chunk " + sequence,
      sequence
    });

    if (sequence >= count) {
      clearInterval(timer);
      call.end();
    }
  }, interval);

  call.on("cancelled", () => clearInterval(timer));
}

function serverStreamIdle(call) {
  call.write({ message: "first message", sequence: 1 });

  const timer = setTimeout(() => {
    call.write({ message: "message after idle gap", sequence: 2 });
    call.end();
  }, 8000);

  call.on("cancelled", () => clearTimeout(timer));
}

function clientStream(call, callback) {
  let count = 0;

  call.on("data", () => {
    count += 1;
  });

  call.on("end", () => {
    callback(null, {
      message: "received " + count + " request messages",
      sequence: count
    });
  });
}

function bidi(call) {
  call.on("data", (request) => {
    call.write({
      message: "echo: " + request.text,
      sequence: request.sequence
    });
  });

  call.on("end", () => call.end());
}

server.addService(timing.Timing.service, {
  unaryDelay,
  serverStream,
  serverStreamIdle,
  clientStream,
  bidi
});

server.bindAsync(
  "127.0.0.1:50051",
  grpc.ServerCredentials.createInsecure(),
  (error, port) => {
    if (error) {
      console.error("gRPC bind failed:", error);
      process.exit(1);
    }
    server.start();
    console.log("gRPC lab server listening on 127.0.0.1:" + port);
  }
);
~~~

The backend uses non-TLS gRPC solely because the listener is restricted to loopback in the lab. Do not carry this h2c model directly to production networks without evaluating trust boundaries and TLS requirements.

Run:

~~~bash
node server.js
~~~

### 14.4. Create a CA and Certificate for the Nginx Frontend

The lab client will connect via HTTPS/HTTP2 to Nginx. Create a dedicated CA and certificate with SAN `grpc.lab.test`:

~~~bash
openssl req -x509 -newkey rsa:3072 -nodes \
  -keyout lab-ca.key -out lab-ca.crt -days 7 -sha256 \
  -subj "/CN=gRPC Timeout Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -new -newkey rsa:2048 -nodes \
  -keyout grpc-front.key -out grpc-front.csr \
  -subj "/CN=grpc.lab.test"

cat > grpc-front.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.lab.test
EOF

openssl x509 -req -in grpc-front.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out grpc-front.crt -days 2 -sha256 \
  -extfile grpc-front.ext

chmod 600 lab-ca.key grpc-front.key
~~~

The CA and keys are for lab use only. Do not install this root CA into production trust stores. Place the leaf certificate and private key where lab Nginx has read permissions; do not copy the CA private key into Nginx's serving directory.

Example:

~~~bash
sudo install -d -m 755 /etc/nginx/grpc-lab
sudo install -o root -g root -m 644 grpc-front.crt /etc/nginx/grpc-lab/front.crt
sudo install -o root -g root -m 600 grpc-front.key /etc/nginx/grpc-lab/front.key
~~~

### 14.5. Configure the Nginx gRPC Proxy

Place the configuration in a file included by `http`. HTTP/2 listener syntax depends on version:

~~~nginx
upstream grpc_lab_backend {
    server 127.0.0.1:50051;
}

server {
    # listen ... http2 syntax fits many older Nginx versions.
    listen 127.0.0.1:18443 ssl http2;
    server_name grpc.lab.test;

    ssl_certificate     /etc/nginx/grpc-lab/front.crt;
    ssl_certificate_key /etc/nginx/grpc-lab/front.key;

    access_log /var/log/nginx/grpc-lab-access.log;
    error_log  /var/log/nginx/grpc-lab-error.log info;

    location /timing.Timing/ {
        grpc_pass grpc://grpc_lab_backend;

        grpc_connect_timeout 2s;
        grpc_send_timeout 10s;
        grpc_read_timeout 5s;

        grpc_set_header Host $host;
    }
}
~~~

On newer versions supporting `http2 on;`, use an SSL listener and enable HTTP/2 in the server context per that version's documentation. Do not configure both forms if they conflict or emit warnings.

Key points to notice:

- Client → Nginx is TLS + HTTP/2.
- Nginx → Node backend is gRPC h2c on loopback.
- `grpc_read_timeout 5s` is intentionally low to observe timeouts clearly.
- Location prefix matches the `/timing.Timing/Method` service path.
- Do not use `proxy_pass` for native gRPC.

### 14.6. Validate Configuration and Listeners

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Only reload when `nginx -t` succeeds. If Nginx is not running, use your environment's start procedure; in containers without systemd, use the corresponding process manager.

Confirm Nginx is listening on `127.0.0.1:18443` and the Node gRPC server is listening on `127.0.0.1:50051`. If `nginx -t` reports unknown directive `grpc_pass`, inspect packages/builds/modules instead of replacing the directive with `proxy_pass`.

### 14.7. Call a Unary RPC Slower Than grpc_read_timeout

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{"delay_ms":8000}' \
  127.0.0.1:18443 \
  timing.Timing/UnaryDelay
~~~

The backend waits 8 seconds before responding, while Nginx has `grpc_read_timeout 5s`. Nginx can time out before the server finishes. The client usually reports a transport/HTTP error due to upstream timeout; exact details depend on grpcurl, Nginx, and version.

Read the error log to confirm the timeout occurred while Nginx was waiting for the upstream response. Do not treat this as an application-generated `grpc-status` when the backend never had a chance to finish the RPC.

### 14.8. Call Server Streaming with Steady Messages

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{"interval_ms":2000,"count":8}' \
  127.0.0.1:18443 \
  timing.Timing/ServerStream
~~~

The server sends 8 messages spaced roughly 2 seconds apart. Total stream duration exceeds 5 seconds, yet each upstream read gap is shorter than `grpc_read_timeout 5s`. The stream can complete successfully with trailers `grpc-status: 0`.

This is an essential test: **total RPC duration exceeding the configured timeout does not mean the timeout was ignored**, because the directive bounds silent gaps between reads.

### 14.9. Call Server Stream with a Long Pause

~~~bash
grpcurl \
  -cacert lab-ca.crt \
  -authority grpc.lab.test \
  -proto timing.proto \
  -d '{}' \
  127.0.0.1:18443 \
  timing.Timing/ServerStreamIdle
~~~

The backend sends the first message, then waits 8 seconds before sending the next message. With `grpc_read_timeout 5s`, Nginx can cut the stream before the second message. The client may receive the first message and then terminate with an error instead of success trailers.

If you increase the timeout to 10 seconds, the stream can complete. However, in production, choose idle timeouts matching legitimate pauses and consider heartbeats/application policies.

### 14.10. Set an Overall Client Deadline

Lab Nginx has a 5-second read timeout, so the 8-second unary call above is cut by Nginx first. To observe client deadlines independently, create a gRPC client using a deadline shorter than the proxy timeout, or call the backend directly with a deadline.

Conceptual example with gRPC JavaScript:

~~~javascript
const deadline = new Date(Date.now() + 3000);

client.unaryDelay(
  { delayMs: 8000 },
  new grpc.Metadata(),
  { deadline },
  (error, response) => {
    if (error) {
      console.log("client deadline/call error:", error.code, error.details);
    } else {
      console.log(response);
    }
  }
);
~~~

When the 3-second client deadline expires before the server responds, the client cancels the RPC. If Nginx/backend receive cancellation, they can close the corresponding stream; the server application should clear timers/work whenever possible.

To observe the client deadline through Nginx specifically, temporarily raise `grpc_read_timeout` above 8 seconds, run `nginx -t` and reload, then invoke the RPC with a 3-second deadline. Then the client deadline can fire before Nginx's idle timeout.

### 14.11. Test Client Streaming and Bidi Streaming

Client streaming accepts multiple JSON messages from stdin; for example, using `grpcurl -d @` with line-delimited JSON data:

~~~bash
printf '%s\n' '{"text":"one"}' '{"text":"two"}' '{"text":"three"}' \
  | grpcurl -cacert lab-ca.crt -authority grpc.lab.test \
      -proto timing.proto -d @ \
      127.0.0.1:18443 timing.Timing/ClientStream
~~~

The server returns one summary response with the count of received messages.

With bidi streaming, client and server can exchange messages continuously. `grpcurl` can use stdin for the request stream; check syntax for your tool version and test in an interactive terminal. Do not assume a simple unary command fully simulates backpressure or cancellation in a bidi stream.

### 14.12. Inspect Nginx Logs and Client Output

~~~bash
sudo tail -n 80 /var/log/nginx/grpc-lab-access.log
sudo tail -n 80 /var/log/nginx/grpc-lab-error.log
~~~

Compare the 8-second unary call with a 5-second read timeout, the server stream exceeding 5 seconds total with 2-second intervals, the server stream with an 8-second gap between messages, and a client deadline shorter than the Nginx read timeout.

Nginx access logs primarily record HTTP status and request duration. Use grpcurl output and application logs to determine `grpc-status`, deadlines, and cancellation; do not deduce full RPC state from HTTP `$status`.

### 14.13. Lab Cleanup

- Remove the test server block from included configuration.
- Run `nginx -t` and reload the right instance.
- Stop the Node.js gRPC server.
- Delete lab certificates/keys/logs/directories per test machine policy.
- Confirm no listeners remain on `127.0.0.1:18443` or `127.0.0.1:50051`.
- Do not install `lab-ca.crt` as a system-wide root CA without an explicit lab need.

## 15. Symptom-Based Diagnostics

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Client cannot connect, HTTP/2 handshake fails | Frontend lacks HTTP/2/ALPN or wrong TLS. | Listener, ALPN, certificate, Nginx build. |
| HTTP 404 when calling method | Wrong package/service/method path or unmatched location. | Path `/package.Service/Method` and proto descriptor. |
| Immediate HTTP 502 | Upstream connect refused, upstream TLS/HTTP2 error, or wrong module config. | `grpc_connect_timeout`, peer, error log, h2c/grpcs. |
| HTTP 504 before response | Nginx waited too long on upstream or outer layer timeout. | `grpc_read_timeout`, backend timestamps, client deadline, LB. |
| HTTP 200 yet non-zero gRPC status | Application returned error trailers. | `grpc-status`, server logs, client status. |
| Slow unary times out | Server sent no data within idle gap or deadline too short. | grpc read timeout, RPC deadline, and application trace. |
| Server stream longer than timeout succeeds | Messages arrived steadily before idle timeout. | Gap between messages, not just total duration. |
| Partial server stream then error | Pause too long, upstream reset, or client deadline. | Timestamp of last message, trailers, error logs. |
| Client streaming fails while sending body | Backpressure, client deadline, or grpc_send_timeout. | Send rate, server read, flow control. |
| Bidi stream fails in one direction only | One direction makes no progress or app fails to read/write. | Message timestamps both ways, flow control, timeouts. |
| Client deadline expires while backend keeps working | Server/dependency does not handle cancellation. | Server cancellation handler, DB/HTTP client cancellation. |
| Retries create duplicate transactions | Side-effecting RPC retried after ambiguous outcome. | Idempotency keys, dedupe, retry policy. |
| gRPC TLS upstream reports verify error | Wrong CA/SAN/SNI/chain. | `grpc_ssl_name`, `grpc_ssl_server_name`, CA trust, certificate. |
| Nginx does not recognize `grpc_pass` | Build/module lacks gRPC proxy support. | `nginx -V`, package/module, and build docs. |
| HTTP/2 PING works yet RPC still times out | Connection-level liveness produces no stream response progress. | gRPC message heartbeats and grpc_read_timeout. |
| Long open request missing from access log | Request has not finished so log entry is not written yet. | Live metrics/traces and backend logs. |

### 15.1. Distinguishing Nginx Timeouts from gRPC DEADLINE_EXCEEDED

`DEADLINE_EXCEEDED` is a gRPC status; `504 Gateway Timeout` is an HTTP status that Nginx can generate. Both signals can appear in the same scenario yet are not identical:

- Client deadline expires: the gRPC library typically reports `DEADLINE_EXCEEDED` and cancels the RPC.
- Nginx idle read timeout: Nginx can generate HTTP 504 before the client deadline expires.
- Application itself ends RPC with `grpc-status: 4`: that is a gRPC status from the server.
- Load balancer outside Nginx closes connection: client may report transport error or library-mapped status.

Compare timestamps at the client, Nginx, backend, and outer gateway to identify which component terminated the RPC first.

### 15.2. Do Not Confuse HTTP 200 with Success Trailers

A gRPC server can return HTTP 200 and then end the RPC with `grpc-status: 13` (INTERNAL). This is valid at the transport layer. If client logs record only HTTP status and ignore trailers, observability misses critical information.

## 16. Designing Retries, Deadlines, and Timeouts Together

A request can travel through:

~~~text
gRPC client
   → CDN / load balancer
   → Nginx grpc_pass
   → gRPC service
   → database / dependency
~~~

Each layer can have its own idle timeout and total deadline. Illustrative example for a unary RPC:

~~~text
Client deadline:                 12s
Application processing budget:  9s
Nginx grpc_read_timeout:         15s (idle gap)
Outer load balancer deadline:   14s
~~~

The application can stop itself before the client's deadline expires. Nginx permits a legitimate read wait longer than the expected processing budget; client and application deadlines still bound the total. Values must be chosen from actual latency distributions, SLOs, and business requirements.

### 16.1. Do Not Mechanically Set Idle Timeout Equal to Deadline

If the client deadline is 30 seconds and `grpc_read_timeout 30s`, a unary RPC emitting no response bytes for 30 seconds may hit Nginx's timeout right before or simultaneously with the client deadline. This creates a race whose outcome depends on schedulers/network jitter.

One design pattern is:

- Application deadline lower than client deadline so there is time to return a controlled error.
- Nginx idle timeout higher than the maximum legitimate silent gap, with jitter margin.
- Outer load balancer timeout matching the contract.
- Client deadline large enough to receive the final result or error.

For long streams, idle timeouts must be based on inter-message gaps; total stream lifetime is a separate policy.

### 16.2. Retry Window Is Not Total Deadline

Nginx can limit the time spent trying other peers via `grpc_next_upstream_timeout` and attempt counts via `grpc_next_upstream_tries`. This is a retry window, not the total deadline for the entire RPC.

Retries can be unsafe if:

- The server already received the request and executed side effects.
- Part of the stream response has already been sent.
- The client already received some messages and replay creates duplicates.
- The client library also has its own retry policy.
- Multiple layers retrying simultaneously multiply calls exponentially.

Retry design must account for method semantics, idempotency, and what has already been sent to the client.

## 17. Resource Limits and Scalability

gRPC streaming can keep HTTP/2 streams and connections open for long periods. The system must account for:

- Number of HTTP/2 connections and concurrent streams per connection.
- Nginx worker connections and file descriptors.
- Upstream connections per backend.
- Memory for messages, buffers, queues, and flow-control windows.
- CPU for protobuf encode/decode, TLS, and compression.
- Stream hold time and count of idle streams.
- Database/HTTP dependency concurrency.
- Reconnect storms when backends or Nginx restart.

One client HTTP/2 connection can multiplex many RPC streams. Do not equate concurrent RPC count with TCP connection count. Conversely, a single long stream can hold resources in Nginx/backends for a long time even at a low message rate.

### 17.1. Message and Payload Limits

Enforce message limits in gRPC client/server and application validation. Bound payloads before large decodes/allocations, and set reasonable queues/backpressure. Do not use huge timeouts to solve oversized messages or slow consumers.

### 17.2. Rate Limiting and gRPC Methods

Nginx `limit_req` can rate-limit HTTP requests to method paths, yet a streaming RPC is a single long-lived HTTP/2 request rather than a new request per message. To rate-limit messages within a stream, enforce limits in a gRPC server/interceptor per user, tenant, or method.

Monitor separately:
- RPC starts/successes/failures per method.
- gRPC status codes.
- Deadline exceeded and cancellations.
- Active streams and stream durations.
- Message counts/sizes/rates.
- Retry attempts and peer distribution.
- Upstream latency and queue depth.

## 18. gRPC-Web and Related Protocols

Native gRPC uses HTTP/2 and gRPC framing/trailers. **gRPC-Web** is a browser-oriented variant with different framing/transport and typically requires a proxy/gateway to translate.

Do not assume:

~~~nginx
grpc_pass grpc://grpc_backend;
~~~

automatically translates gRPC-Web into native gRPC. If browsers use gRPC-Web, you need a compatible component (e.g., a gateway supporting gRPC-Web) and proper CORS/headers configuration.

Similarly, WebSocket, SSE, and gRPC streaming are all long-lived connections with different semantics:

- WebSocket uses bidirectional frames after an HTTP Upgrade.
- SSE is unidirectional HTTP response streaming.
- gRPC streaming uses HTTP/2 and protobuf messages with trailers/status.
- Timeouts/heartbeats must be designed for the specific protocol; do not copy directives mechanically.

## 19. Operations Checklist for gRPC Through Nginx

### Protocol and Routing

1. Client → Nginx negotiates HTTP/2 successfully (TLS ALPN if using HTTPS).
2. Nginx build includes the gRPC proxy module and configures `grpc_pass` properly.
3. Location matches exact `/package.Service/Method`.
4. Backend genuinely supports gRPC over HTTP/2; scheme `grpc://` or `grpcs://` is right.
5. Do not confuse gRPC-Web with native gRPC.

### Timeouts and Deadlines

6. Choose `grpc_connect_timeout` per network/connect SLO.
7. Choose `grpc_send_timeout` per request write intervals and backpressure.
8. Choose `grpc_read_timeout` per maximum silence between response data.
9. Set RPC deadlines on client/application per total business budget.
10. Propagate deadlines/cancellation across services and dependencies whenever possible.
11. For streaming, define heartbeats/message progress if legitimate idle gaps exceed proxy timeouts.
12. Do not treat HTTP/2 PING as a response message or rely on it to reset all stream timeouts.

### Retries and Security

13. Retry only when method semantics allow; use idempotency/deduplication for side effects.
14. Limit retry attempts and retry window.
15. For `grpcs://`, enable appropriate SNI/verify and CA trust via `grpc_ssl_*`.
16. Do not log authorization metadata or sensitive data.

### Observability and Rollout

17. Log HTTP status, upstream peer/timing, and gRPC status from application telemetry.
18. Monitor stream duration, active streams, message rates, deadlines, and cancellations.
19. Test slow unary, steadily progressing streams, idle streams, client deadlines, and backend failures.
20. Run `nginx -t` before reloading and verify the right instance/peers after deploy.
21. Implement graceful shutdown/drain and client reconnect/resume for long streams.

~~~mermaid
flowchart TD
    A["RPC slow or disconnected"] --> B{"RPC type?"}
    B -->|"Unary"| C["Measure wait time for response"]
    B -->|"Streaming"| D["Measure gap between messages"]
    C --> E{"Nginx idle timeout or client deadline?"}
    D --> E
    E -->|"Nginx"| F["grpc_read/send/connect timeout\nand error log"]
    E -->|"Client/app"| G["grpc-timeout, deadline,\ncancellation"]
    F --> H["Check backend, flow control,\nTLS, and network"]
    G --> H
    H --> I["Check grpc-status trailers,\nretries, and idempotency"]
~~~

## 20. Self-Check Questions

**Question 1.** How does a unary RPC differ from a server streaming RPC in request/response shape?

**Question 2.** Does `grpc_read_timeout 10s` force a server stream to end within 10 seconds?

**Question 3.** A backend takes 8 seconds to process a unary RPC while `grpc_read_timeout` is 5 seconds. Why might Nginx time out before the client deadline expires?

**Question 4.** A client sends a message every 2 seconds in a client-streaming RPC. Which directive governs the wait interval for writing requests to the upstream?

**Question 5.** A server stream sends one message then sits silent for 20 seconds, with `grpc_read_timeout` set to 10 seconds. What can happen?

**Question 6.** How does an 8-second deadline differ from `grpc_read_timeout 8s`?

**Question 7.** What duration does `grpc-timeout: 15000m` represent?

**Question 8.** When a deadline expires, what can the gRPC client do with the open RPC?

**Question 9.** Does cancellation guarantee that an already-committed transaction will be rolled back?

**Question 10.** Why is an HTTP/2 PING not equivalent to a gRPC heartbeat response message?

**Question 11.** Is a response with HTTP 200 and `grpc-status: 4` a successful RPC?

**Question 12.** Why does an Nginx-generated HTTP 504 differ from an application-generated gRPC status?

**Question 13.** Is `grpc_send_timeout` the total duration of a client streaming upload?

**Question 14.** Why can retrying an order-creation RPC create duplicate orders?

**Question 15.** When a server stream sends 10 messages spaced 2 seconds apart with `grpc_read_timeout 5s`, will a total stream over 5 seconds necessarily fail?

**Question 16.** A gRPC bidi stream only receives client messages with no server responses. Which timeout can trigger?

**Question 17.** Can Nginx migrate an open stream from backend A to B without the client seeing an error?

**Question 18.** Why might Nginx access logs not appear yet while a server stream is still active?

### Reference Answers

1. Unary has one request and one response; server streaming has one request and multiple response messages.
2. No. It is the wait interval between reads from the upstream, not the total stream duration.
3. The server stays silent prior to responding longer than the idle read timeout; Nginx can raise an error before the client deadline expires.
4. `grpc_send_timeout`, because Nginx is writing request messages to the upstream.
5. Nginx may time out the stream when the read pause exceeds 10 seconds, even though the stream did not intend to close.
6. A deadline bounds total RPC duration; read timeout bounds silent gaps between upstream reads.
7. 15,000 milliseconds, i.e., 15 seconds.
8. Cancel the RPC stream; the server and dependencies should handle cancellation to halt interruptible work.
9. No. Cancellation does not automatically roll back committed side effects; idempotency and transaction logic are needed.
10. HTTP/2 PING is a connection-level control frame, not a message belonging to the stream/service contract.
11. No. `grpc-status: 4` is DEADLINE_EXCEEDED; HTTP 200 does not confirm gRPC success.
12. 504 is a proxy-generated HTTP response; gRPC status is the RPC status in trailers from the service or client runtime.
13. No. It limits the wait interval between request writes, not the total upload duration.
14. The backend may have committed while the response was lost; retrying executes the same business operation again without deduplication.
15. Not necessarily. Each 2-second gap is smaller than the 5-second timeout.
16. `grpc_read_timeout` can fire because Nginx is waiting for data from the upstream; client traffic does not automatically reset that read direction.
17. No. The stream is bound to the chosen peer; the client must reconnect/resume by design.
18. Access logs are typically written when the request completes; an open stream has not finished to emit the final log line.

**Conclusion:** when choosing timeouts for gRPC, separate three questions: **How long can Nginx wait between I/O operations? How long do the client and business logic allow the entire RPC to run? How long can a stream legitimately stay silent between messages?** `grpc_connect_timeout` protects connection setup, `grpc_send_timeout` and `grpc_read_timeout` protect write/read wait intervals, and deadlines/cancellation belong to the RPC lifecycle. Unary, streaming, and retries carry distinct risks; proper configuration combines HTTP/2, `grpc-status` trailers, application-level heartbeats when needed, idempotency, telemetry, and testing tailored to each RPC type.

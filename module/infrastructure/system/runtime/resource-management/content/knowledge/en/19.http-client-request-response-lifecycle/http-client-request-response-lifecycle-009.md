# HTTP/2 Stream Concurrency and Per-Connection Budgets

HTTP/2 enables multiple requests/responses to progress concurrently over a single TCP connection by splitting data into independent protocol-level streams. Multiplexing reduces TCP/TLS setups and avoids opening one socket per request. However, an HTTP/2 connection does not have infinite capacity: concurrent streams are capped by the peer, data is constrained by stream-level and connection-level flow control, and CPU, memory, TLS buffers, socket buffers, and downstream capacity remain finite.

When requests exceed the processing capacity of a connection or backend service, applications can pile up waiting requests, retain unconsumed response bodies, and drive up memory and latency. Arbitrarily raising stream or connection counts merely shifts bottlenecks from the client to the server, database, or network.

This lesson explains the HTTP/2 stream lifecycle, peer-advertised concurrency limits, two-level flow control, per-connection resource budgets, coordinating connection pools with admission control, and handling stream resets, `GOAWAY`, timeouts, and graceful draining.

## Learning Objectives

After this lesson, learners will be able to:

- Explain multiplexing and the lifecycle of an HTTP/2 stream.
- Distinguish open connections, active streams, and pending requests.
- Understand `SETTINGS_MAX_CONCURRENT_STREAMS` and peer-advertised limits.
- Distinguish stream-level flow control from connection-level flow control.
- Identify stalls caused by `DATA` windows, slow consumers, TCP loss, and downstream saturation.
- Estimate CPU, heap, native memory, TLS buffer, and socket budgets per connection.
- Design global, per-origin, and per-dependency admission control.
- Choose connection counts and stream concurrency matched to the workload.
- Use Java `HttpClient` with HTTP/2 and verify the actual negotiated protocol.
- Handle `RST_STREAM`, `GOAWAY`, connection failures, and safe retries.
- Drain connections during deployment or shutdown without interrupting in-flight requests.
- Monitor metrics across connections, streams, queues, flow control, and request lifecycles.

## 1. How Does HTTP/2 Multiplexing Work?

HTTP/1.1 persistent connections allow reusing one TCP connection across multiple requests under HTTP/1.1 rules. However, on a single connection, requests/responses are typically constrained by exchange ordering and how clients/servers handle pipelining. Many clients open additional connections to increase concurrency.

HTTP/2 converts messages into frames and tags frames with distinct stream IDs. Multiple streams can be open concurrently on one connection. Header and `DATA` frames from different streams can be interleaved over the same TCP byte stream.

Example of a connection carrying three streams:

~~~mermaid
flowchart TD
    A[One TCP + TLS connection] --> B[HTTP/2 frame sequence]
    B --> C[Stream 1: request A]
    B --> D[Stream 3: request B]
    B --> E[Stream 5: request C]
    C --> F[Response A]
    D --> G[Response B]
    E --> H[Response C]
~~~

Stream IDs are assigned by the initiating endpoint and increment per HTTP/2 rules. In typical connections, client-initiated streams use odd IDs and server-initiated streams use even IDs. Applications do not manage stream IDs manually when using an HTTP client library; the protocol library handles them.

### Multiplexing Does Not Create Extra TCP Connections

All three streams in the diagram share one TCP connection and one socket. This reduces:

- TCP handshakes.
- TLS handshakes.
- Sockets and file descriptors.
- Connection management overhead on client and server.
- Repeated per-connection congestion control and keepalive overhead.

Still, streams share connection resources. If the connection drops or TCP congests, multiple requests can suffer simultaneously.

### HTTP/2 Does Not Eliminate TCP Head-of-Line Blocking

HTTP/2 separates streams at the protocol layer, yet frames still traverse a single ordered TCP byte stream. When one TCP segment is lost, subsequent data must wait for retransmission before the application receives the next bytes. Consequently, packet loss on an HTTP/2 connection can stall many streams sharing that connection.

Multiplexing solves part of HTTP/1.1's application-layer limitations; it does not eliminate TCP-induced head-of-line blocking. HTTP/3 uses QUIC with more independent stream transport, though that is outside this lesson's scope.

## 2. Lifecycle of an HTTP/2 Stream

An HTTP/2 request typically passes through these steps:

1. Client receives the request from the application and checks deadlines/admission.
2. Client selects or creates a connection to the matching origin.
3. Client checks peer stream limits and `DATA` sending capacity.
4. Client allocates a stream ID and sends `HEADERS`.
5. If a request body exists, client sends `DATA` frames according to flow-control windows.
6. Server processes the request and sends response `HEADERS`.
7. Server sends response `DATA` according to flow control.
8. Client consumes the response body.
9. Both stream directions finish with `END_STREAM` or abort with `RST_STREAM`.
10. Stream leaves active state; the connection can keep serving other streams.

Not every request carries a `DATA` body. `GET` requests often need only `HEADERS`; responses may consist only of `HEADERS` or include `DATA`.

### Stream States

HTTP/2 defines states such as `IDLE`, `OPEN`, `HALF_CLOSED_LOCAL`, `HALF_CLOSED_REMOTE`, `CLOSED`, plus reserved states. Applications rarely manipulate this state machine directly, yet should understand its meaning:

- `OPEN`: both directions of the stream can still send frames.
- `HALF_CLOSED_LOCAL`: the local endpoint finished its sending direction.
- `HALF_CLOSED_REMOTE`: the peer finished its sending direction.
- `CLOSED`: the stream finished or was reset.
- `RST_STREAM`: terminates a stream due to protocol-level error/cancellation.

`END_STREAM` closes one sending direction on a stream. In request-response exchanges, the stream usually closes once both request and response finish. If the client has not consumed the response body or the body handler stalls, the stream's lifecycle extends.

### The Response Body Is Part of the Lifecycle

Receiving response headers does not mean the stream has completed. Body data may still be in transit or sitting in client buffers.

With streaming responses, the application must consume or close the body per API contract. If the body is abandoned, the client may retain buffers, stream slots, or connection resources longer than expected.

## 3. SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/2 uses `SETTINGS_MAX_CONCURRENT_STREAMS` for an endpoint to advertise the maximum number of concurrent streams it is willing to accept from the peer on that connection.

Key points:

- The setting is a limit advertised by an endpoint to its peer.
- The server's setting caps client-initiated streams the server will handle concurrently on that connection.
- The client's setting caps server-initiated streams the client will accept.
- The limit applies to active streams per protocol state, not cumulative streams ever opened over the connection's lifetime.
- The value can change in a subsequent `SETTINGS` frame.
- If omitted, the HTTP/2 protocol default is unlimited; implementations may still apply product- or application-level caps.
- Changing the limit affects opening new streams; lowering the value does not automatically close already-open streams.

Clients must never assume servers support thousands of streams. They must respect the peer-advertised value and the client library's concurrency management.

### Peer Limit Example

Suppose the server sends `SETTINGS_MAX_CONCURRENT_STREAMS = 100`. The client can have at most 100 active client-initiated streams on that connection under this limit. If the application submits 300 requests simultaneously, the client library may:

- Wait for stream slots to free up.
- Enqueue requests internally.
- Open another connection if pool and policy allow.
- Reject or delay requests depending on implementation.

There is no universal queuing behavior across all HTTP clients. Read your client library's documentation and measure actual behavior.

### Peer Limits Are Not Application Admission Control

A server may advertise 100 streams while its downstream database handles only 20 concurrent queries smoothly. If the client always fills all 100 streams, the server may queue 80 requests or overload the DB.

The protocol limit is an HTTP/2-layer ceiling. Applications still need limits matching business and dependency capacities.

## 4. Stream Concurrency Differs from Connection Concurrency

Three numbers must be tracked separately:

- **Active streams:** requests/responses currently using a stream on a connection.
- **Open connections:** TCP/TLS connections to an origin or route.
- **Pending requests:** requests waiting for a connection or stream slot.

Example:

| Metric | Value | Meaning |
|---|---:|---|
| HTTP/2 connections | 2 | Two TCP/TLS connections to the origin |
| Peer max streams per connection | 100 | Limit advertised by the peer |
| Active streams | 160 | Total active streams across both connections |
| Pending requests | 240 | Requests waiting for slots or internal processing |

Active stream count can differ from total application in-flight requests if requests sit in queues prior to stream assignment, or if response bodies are still being consumed after headers arrive.

### One Connection May or May Not Suffice

A single HTTP/2 connection can serve many concurrent requests, yet one connection is not always optimal:

- Packet loss affects all streams on the same connection.
- One connection has one TCP congestion window and one path.
- The server may advertise a low stream concurrency limit.
- One connection can become a CPU, TLS, or flow-control hotspot.
- Clients may need multiple connections for higher throughput or failure isolation.

Conversely, opening too many connections increases sockets, descriptors, TLS state, handshakes, server accept load, and memory. Choose connection counts based on latency, throughput, failure domains, and budgets, not merely request volume.

## 5. Two-Level Flow Control

HTTP/2 uses flow control so senders do not transmit `DATA` faster than receivers can consume it.

There are two independent levels:

1. **Stream-level flow control:** bounds `DATA` in flight on an individual stream.
2. **Connection-level flow control:** bounds total `DATA` in flight across the entire connection.

Both use flow-control windows and `WINDOW_UPDATE` frames.

Flow control applies to `DATA` frames. `HEADERS` and certain control frames do not consume flow-control windows the way `DATA` frames do.

### Stream Window

Each stream has its own `DATA` window. If the receiver fails to consume data or update the window, the sender may have to wait before sending more `DATA` on that stream.

This prevents one large response from starving the entire connection's ability to receive `DATA`.

### Connection Window

The connection has one shared `DATA` window across all streams. Even if individual streams have remaining windows, the sender must still wait if the connection window runs out.

Connection-level flow control caps total in-flight data on the connection. One stream consuming heavy `DATA` can stall other streams if the connection window is exhausted.

### Both Windows Must Allow Sending

A sender can transmit `DATA` only when both the stream window and connection window have sufficient capacity for the frame. If either window reaches zero, the sender must wait for the corresponding `WINDOW_UPDATE`.

~~~mermaid
flowchart TD
    A[Application wants to send DATA] --> B{Stream window available?}
    B -- No --> C[Wait for stream WINDOW_UPDATE]
    B -- Yes --> D{Connection window available?}
    D -- No --> E[Wait for connection WINDOW_UPDATE]
    D -- Yes --> F[Send DATA frame]
    C --> A
    E --> A
~~~

### Defaults and Configuration

In HTTP/2, the initial flow-control window for each stream is 65,535 octets. The connection-level flow-control window also starts at 65,535 octets. `SETTINGS_INITIAL_WINDOW_SIZE` lets an endpoint adjust the initial stream window; it does not change the connection-level window.

The connection-level window is adjusted via `WINDOW_UPDATE` frames. There is no setting equivalent to `SETTINGS_INITIAL_WINDOW_SIZE` to set a larger initial connection window directly.

These values are protocol rules; client/server libraries may manage `WINDOW_UPDATE` transmission and internal buffering themselves. Applications typically do not craft frames manually when using high-level HTTP clients.

### Flow Control Is Not TCP Congestion Control

The two mechanisms solve different problems:

- HTTP/2 flow control protects the receiver's ability to ingest `DATA` at the protocol layer.
- TCP congestion control regulates data injected into the network based on path conditions.

A connection can be throttled by the HTTP/2 flow-control window even when network bandwidth has spare capacity. Conversely, open flow-control windows with a small TCP congestion window or packet loss still yield low throughput.

Do not enlarge flow-control windows just to mask latency when the receiver is slow to consume data; doing so can inflate buffers and memory.

## 6. Slow Consumers and Long-Lived Streams

A stream can occupy resources for a long time if the application reads the response slowly or stops reading.

Examples:

- The client receives a large response body yet processes chunks very slowly.
- The application retrieves an `InputStream` from the body handler and forgets to close it.
- A subscriber in a reactive flow stops requesting more items.
- The client writes data to a slow disk.
- The caller drops the reference to the response while the body stream remains open.
- The server sends `DATA` faster than the consumer processes it and flow control backpressures the stream.

One slow stream does not necessarily break the whole connection, yet it can tie up a stream slot and connection-level window. If many streams stall together, connection throughput drops.

### Backpressure

Backpressure is how a consumer signals to a producer how much data it can accept. In HTTP/2, flow control is the protocol mechanism regulating `DATA`; at the application layer, reactive streams or streaming body APIs provide demand control.

When consumers cannot keep up:

- Reduce concurrent large-body requests.
- Stream bodies to disk or bounded buffers.
- Use bounded queues between network and workers.
- Cancel streams when callers no longer need responses.
- Close body streams per ownership.
- Bound total in-flight bytes, not just stream counts.

Identical stream counts can carry vastly different memory footprints depending on body sizes and consumer speeds.

## 7. Resource Budget on One HTTP/2 Connection

A connection can retain multiple kinds of resources:

| Component | Budget Consumed | Impact When Growing |
|---|---|---|
| TCP socket | File descriptor, kernel socket state | Increases FDs and kernel memory |
| TLS session/record buffers | Native/heap memory and encryption CPU | Increases memory and CPU |
| HTTP/2 connection state | Metadata, stream table, settings | Scales with connection count |
| Active stream state | Header/body metadata, timers, callbacks | Scales with stream count |
| HPACK dynamic table | Per-connection header compression memory | Scales with settings and header patterns |
| Flow-control buffers | Queued or unconsumed `DATA` | Scales with throughput and consumer lag |
| Application request context | Heap, tracing, auth, routing state | Scales with in-flight requests |
| Response body buffers | Heap or direct/native memory | Scales with body size and count |
| TCP send/receive buffers | Kernel memory | Scales with connection count and network tuning |
| Downstream work | DB connections, worker slots, CPU | Often becomes the primary bottleneck |

### HPACK and Header State

HTTP/2 uses HPACK for header compression. The dynamic table maintains per-connection state synchronized between endpoints. Header table size is governed by `SETTINGS_HEADER_TABLE_SIZE`.

Header compression shrinks wire bytes, yet every connection holds its own table and memory. Many connections multiply table/buffer costs. Never put sensitive data into headers solely because headers are compressed; compression is not encryption.

### TLS and Socket Buffers

Every TCP/TLS connection retains socket state, congestion state, and TLS contexts/buffers. Increasing connections can raise native memory and file descriptors even if active stream counts stay flat.

One connection carrying many streams saves connection overhead, yet creates a larger blast radius if that connection fails.

### Request Context and Response Bodies

Each in-flight request can hold:

- Request object and headers.
- Trace/span context.
- Authentication/authorization context.
- Timers/deadlines.
- Callbacks or `CompletableFuture`s.
- Body publishers/subscribers.
- Payload buffers or references.
- Connection/stream leases.

Therefore, bounding concurrency strictly by stream count is not enough. Track in-flight bytes and body memory footprints too.

## 8. Building a Concurrency Budget

A sensible application limit can rest on multiple ceilings:

- Peer stream limit.
- Application concurrency limit.
- Connection pool capacity.
- CPU budget.
- Memory budget.
- Downstream database/HTTP dependency capacity.
- Request deadlines and latency SLOs.
- Network throughput and flow-control windows.

A general model:

**Effective concurrency ≤ min(peer stream capacity, application admission limit, downstream capacity, memory budget, CPU budget)**

This is a planning model, not a protocol formula. Some limits cannot be expressed directly as stream counts; measure and benchmark to translate them into suitable concurrency bounds.

### Budget Calculation Example

Suppose a service has:

- Peer allowing 100 streams per connection.
- Client maintaining 2 connections to the origin.
- DB pool having only 30 connections.
- Each request averaging 1 DB connection for 150 ms.
- Application setting a cap of 24 concurrent requests for this endpoint group.

Even though HTTP/2 permits up to 200 streams under the peer's setting, the application admission limit of 24 and DB capacity of 30 are the tighter constraints. The limit of 24 leaves headroom for background tasks and latency spikes.

Do not blindly assume 24 is optimal solely from the DB pool number. Benchmark p95/p99, connection hold times, CPU, and requests that skip the DB.

### Byte Budgets

Suppose each request holds an average 512 KiB response buffer and 100 responses run concurrently; raw payload buffers alone occupy about 50 MiB before accounting for objects, TLS, compression, tracing, and overhead.

For large responses, use streaming bodies and bound total in-flight bytes. A semaphore counting requests cannot distinguish a 10 MiB request from a 10 KiB request.

## 9. Admission Control Before Opening Streams

Admission control decides which requests may enter the system right now.

Layers that can be applied:

1. **Global limit:** caps total in-flight requests in the process.
2. **Per-origin limit:** caps requests to one host/authority.
3. **Per-route limit:** caps by endpoint or dependency.
4. **Per-tenant limit:** prevents one tenant from consuming all capacity.
5. **Per-cost limit:** differentiates light/heavy requests or scales by body size.
6. **Queue limit:** caps requests waiting for slots.
7. **Deadline:** drops requests whose useful time has expired.

Example using `Semaphore` to bound requests to a dependency:

~~~java
private final Semaphore permits = new Semaphore(24);

Response callDependency(Request request)
        throws InterruptedException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new DependencyBusyException();
    }

    try {
        return sendHttpRequest(request);
    } finally {
        permits.release();
    }
}
~~~

The semaphore only illustrates application-level concurrency capping. If `sendHttpRequest` returns as soon as headers arrive while the response body keeps streaming, the permit must be retained until the body is consumed/closed, not released right after headers.

When using asynchronous requests, release the permit in a completion/cleanup path guaranteed to run once. When the caller cancels, still verify the actual stream has ended before returning the slot according to client semantics.

### Queues Must Be Bounded

If all permits are busy, requests may wait. An unbounded queue grows the heap and lets old requests expire before running.

Set:

- Maximum pending requests.
- Maximum queue wait.
- Request deadlines.
- Rejection or overload responses.
- Queue depth and queue wait metrics.
- Fairness policies if required.

When the queue is full, rejecting early or applying backpressure is usually better than holding infinite stale requests.

## 10. Connection Pools and Stream Pools

HTTP/2 clients typically manage connection pools internally. The pool may pick a connection with free stream capacity, open a new connection, or queue the request. Behavior depends on the implementation.

Distinguish:

- Max connections: maximum TCP/TLS connections to an origin/route.
- Max concurrent streams: peer-advertised limit per connection.
- Max pending requests: requests waiting for stream/connection assignment.
- Max in-flight bytes: body data currently transferring/retained.
- Idle timeout/max lifetime: connection lifecycle.
- Connection validation: how stale connections are detected.

A pool of 2 connections each with a peer stream limit of 100 does not mean the application should run 200 concurrent requests. Admission control must still track downstream capacity.

### Do Not Open One Connection per Request

Creating a new connection per request increases handshakes, TLS CPU, sockets/FDs, and connection churn. HTTP/2 is designed to reuse connections and multiplex multiple streams.

Opening more connections can help when:

- One connection hits its stream limit.
- Packet loss or head-of-line blocking significantly hurts performance.
- Tenant or route isolation is required.
- The client implementation hits a per-connection bottleneck.
- The server/peer requires multiple connections for throughput.

However, weigh the gains against added sockets, TLS, and server resource consumption.

### Do Not Assume All Client Libraries Expose the Same Knobs

Some clients let you configure max connections per route, max concurrent streams, or pending acquire queues. Others manage HTTP/2 stream concurrency internally without exposing public setters.

Standard Java `HttpClient` exposes no public API for applications to directly set `SETTINGS_MAX_CONCURRENT_STREAMS` or per-connection flow-control windows. Never rely on internal/undocumented properties in production. If fine-grained control is needed, choose a client library with documented settings and test on your exact version.

## 11. Java HttpClient and HTTP/2

Java `HttpClient` has supported HTTP/2 since JDK 11. You can prefer HTTP/2 when building the client:

~~~java
HttpClient client = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
~~~

This client can be reused across many requests. Do not create and close a client per request if you want connection pooling.

Sending an asynchronous request:

~~~java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/orders"))
    .timeout(Duration.ofSeconds(3))
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> future =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

future.thenApply(response -> {
    System.out.println(response.version());
    return response.body();
});
~~~

Points to watch:

- `Builder.version(HTTP_2)` requests HTTP/2 preference; check the actual protocol via `response.version()`.
- Servers, proxies, or network conditions can cause requests to fall back to HTTP/1.1.
- `Request.timeout` bounds request duration per `HttpClient` contract; it does not replace overall business deadlines if the application performs additional steps.
- With `BodyHandlers.ofInputStream()`, the response may be handed to the application once headers and the `InputStream` are ready; the time the caller takes to consume the body must be bounded separately by application deadlines/timeouts and cleanup.
- `BodyHandlers.ofString()` accumulates the whole body in memory; unsuitable for large responses without a budget.
- `CompletableFuture` cancellation is not proof that the server did not process the request.

### Streaming Response Bodies

For large responses, use `BodyHandlers.ofInputStream()`:

~~~java
HttpResponse<InputStream> response =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    body.transferTo(destination);
}
~~~

`InputStream body` must be closed to complete the response lifecycle. If the body is returned to a caller, the caller takes ownership and must close it. If the method consumes the body itself, it closes it before returning.

`BodyHandlers.ofInputStream()` may return once headers arrive while the body is still being read; therefore, the request method returning does not mean stream/connection resources are finished.

### Verifying HTTP Version

~~~java
if (response.version() != HttpClient.Version.HTTP_2) {
    recordProtocolFallback(response.version());
}
~~~

Track the share of requests actually using HTTP/2. If many requests fall back to HTTP/1.1, connection counts and concurrency behavior will differ.

## 12. Java HttpClient: Limits and What Not to Assume

Standard Java `HttpClient` manages connection reuse and HTTP/2 streams internally. Public APIs do not let you set:

- Client `SETTINGS_MAX_CONCURRENT_STREAMS`.
- Per-connection HTTP/2 flow-control windows.
- HPACK dynamic table size.
- Active stream counts on a specific connection.
- Full per-origin connection pool policies.

These details belong to the implementation and can vary across JDKs. Never depend on internal properties or unexported package classes.

Applications can still control:

- Number of concurrently submitted requests.
- Semaphores/admission limits.
- Deadlines and timeouts.
- Body sizes and streaming.
- Executors for result processing.
- Retry policies and cancellation.
- `HttpClient` lifetime via its owner.

If direct configuration of max connections, stream concurrency, or flow control is required, pick an HTTP client library with documented public APIs for those needs.

### HttpClient Executor

`HttpClient` accepts an optional executor via `builder.executor()`. This executor runs certain asynchronous tasks related to the client; it does not correspond 1-to-1 with HTTP/2 streams or sockets.

Do not size the executor too small if callbacks/body processing can block. Do not use an unbounded executor for heavy body processing. Manage the executor according to client/service ownership.

## 13. Flow Control and Application Body Processing

If the client receives a response body yet the application does not read it, the HTTP/2 flow-control window may stop advancing promptly. The server experiences backpressure on that stream or connection.

For streaming bodies:

- Consume data in chunks.
- Avoid copying the same payload repeatedly.
- Bound buffer queues.
- Do not block event loops or callback threads for long.
- Close bodies when callers no longer need them.
- Cancel requests/streams if deadlines expire.
- Measure bytes received, bytes consumed, and open body durations.

With reactive body subscribers, demand must reflect actual processing throughput. Requesting too many items creates buffering; requesting too few hurts throughput if callback overhead is high.

### Do Not Block the Event Loop

Some HTTP clients use event loops or callback threads for I/O. Running database calls, file I/O, or long CPU work inside callbacks prevents the event loop from serving other streams on the same connection.

Offload heavy work to a dedicated executor with a bounded queue and admission control. When handing data to workers, manage buffer ownership and backpressure so queues do not balloon.

## 14. Stream Errors and Connection Errors

HTTP/2 distinguishes stream-level errors from connection-level errors.

### RST_STREAM

`RST_STREAM` terminates a specific stream. Other streams on the connection can continue normally if the connection itself has no error.

Applications may see resets due to:

- Server rejecting or cancelling the request.
- Client cancelling the request.
- Stream protocol errors.
- Peer deadlines or policies.
- Server shutdown/draining.
- Implementation resource limits.

`RST_STREAM` does not prove the request was never processed on the application server. If the request reached the server, side effects may have occurred before the reset was sent.

### Connection-Level Errors

A connection-level protocol error can close the entire connection. Many active streams can fail at once.

Clients must:

- Mark the connection as no longer accepting new streams.
- Complete or fail remaining streams per protocol/client behavior.
- Release connection resources.
- Reconnect with backoff.
- Retry individual requests based on idempotency and send state.
- Avoid retry storms when multiple connections fail together.

Do not treat a single `RST_STREAM` as if the entire connection died; conversely, do not keep using a connection after a connection-level protocol failure.

## 15. GOAWAY and Graceful Draining

`GOAWAY` lets an endpoint announce it will accept no new streams on the connection and supply a `last-stream-id`. The connection can continue processing previously accepted streams.

When a client receives `GOAWAY` from the server:

- Do not open new streams on the draining connection.
- Streams with IDs greater than `last-stream-id` are confirmed by the peer as unprocessed by the `GOAWAY` sender and can be considered for retry.
- Streams with IDs less than or equal to `last-stream-id` may have been processed; do not assume they are safe to retry.
- The connection can close once remaining streams finish or time out.

`GOAWAY` may be sent during graceful shutdown or when a server retires a connection. An endpoint may send an initial `GOAWAY` with the highest stream ID followed by another with a lower value to give the peer time to stop opening new streams.

### Retrying After GOAWAY

Retry a request only if:

- The request is confirmed unprocessed under `GOAWAY` semantics, or
- The business operation/request is idempotent, or
- An idempotency key/deduplication prevents duplicate side effects.

Never blindly retry requests already received by the server. A response may have been lost after side effects committed.

### Draining During Deployments

A deployment procedure may:

1. Mark the instance out of service so the load balancer stops sending new requests.
2. Send `GOAWAY` or invoke the HTTP server/client stack's drain API.
3. Stop opening new streams on old connections.
4. Wait for active streams to complete within a grace period.
5. Cancel remaining streams when the deadline expires per policy.
6. Close connections and release TLS/socket resources.
7. Complete process shutdown.

`GOAWAY` is a protocol mechanism; the exact API to trigger draining depends on the HTTP/2 server/client stack. Never assume Java `HttpClient` exposes a public API to emit `GOAWAY` per connection.

## 16. Retries, Idempotency, and Request Bodies

A request can fail before sending, while sending, after server receipt, or after server commit before the response returns. Clients rarely know exact business state from `IOException`/timeout alone.

Classification:

- **Not yet sent:** typically safe to retry if the client knows the request never left the queue.
- **Partially sent:** server may have received partial headers/body; consult endpoint semantics.
- **Fully sent yet response lost:** server may have finished processing.
- **`GOAWAY` with stream ID above `last-stream-id`:** `GOAWAY` sender confirmed the stream was not processed by it.
- **`RST_STREAM` or connection reset:** does not determine whether side effects occurred.

### Request Body Repeatability

To retry a request with a body, the body publisher must be able to regenerate content or the application must safely retain the payload. A one-shot `InputStream` cannot replay automatically once consumed.

For large uploads:

- Use files or reopenable sources.
- Compute checksums if verification is required.
- Do not hold the whole body on the heap if too large.
- Use upload session/chunk IDs if supported by the protocol.
- Use idempotency keys for resource-creating operations.
- Define cleanup for incomplete uploads.

Never automatically retry non-idempotent requests merely because a client library has a retry feature. Check endpoint and client contracts.

## 17. Choosing Connection Count and Stream Concurrency

No fixed number fits every workload. One evaluation approach:

1. Measure peer max concurrent streams.
2. Measure active streams and pending requests.
3. Measure p50/p95/p99 latency.
4. Measure throughput and bytes in flight.
5. Measure CPU, heap, native memory, and socket buffers.
6. Measure downstream connection pools and queues.
7. Inspect packet loss, retransmissions, and RTT.
8. Increase concurrency incrementally.
9. Identify the point where throughput plateaus while latency/memory begin climbing.
10. Set limits below the saturation point with headroom.

### One or Multiple Connections?

One connection is often effective when:

- Peer stream limit is high enough.
- The network is stable.
- Workloads have relatively uniform request sizes/latencies.
- Client/server libraries handle multiplexing well.
- Failure domain isolation is unnecessary.

Multiple connections can help when:

- Peer stream limit is low.
- One connection becomes a bottleneck.
- Packet loss impacts many streams.
- Workloads have distinct latency profiles needing isolation.
- Tenant/route separation is required by policy.

More connections also increase TLS handshakes, FDs, kernel memory, and server connection state. Benchmarks must include both cold start and steady state.

## 18. Metrics to Monitor

### Connection-Level

- Connections per origin/route.
- Connection age and idle age.
- TLS handshake duration/failures.
- TCP connect duration.
- Bytes sent/received.
- RTT, retransmissions, and connection resets.
- `GOAWAY` and connection-level error counts.
- Connection creation/close rates.

### Stream-Level

- Active stream count.
- Peer max concurrent streams.
- Stream creation/close rates.
- Stream lifetime.
- `RST_STREAM` by error code.
- Stream queue wait.
- Request/response bytes.
- Response body consumption duration.
- Stream timeout/cancel counts.

### Flow-Control

- Stream window stall duration.
- Connection window stall duration.
- `WINDOW_UPDATE` frequency.
- Bytes in flight.
- `DATA` send/receive throughput.
- Slow consumer count.
- Pending body buffer bytes.

Some client libraries do not directly expose flow-control window or stall metrics. In those cases, rely on telemetry libraries, JFR, protocol instrumentation, or indirect metrics like throughput, body consumption, and queue delay. Never assume all clients share identical metric names.

### Application/Downstream

- Requests in flight and pending.
- Admission permit usage.
- Queue depth and wait times.
- DB pool active/idle/pending.
- Downstream latency/errors.
- CPU, heap, native memory.
- GC pauses and allocation rates.
- Request deadline exceeded counts.
- Retry counts and duplicate operation detections.

Never tag metrics with stream IDs, request IDs, or ephemeral ports because cardinality grows with every request. Use stable labels like origin, route group, client, protocol, and status class.

## 19. Diagnosing When One Connection Has Too Many Streams

Symptoms:

- Active streams persistently hit peer max.
- Pending request queues grow.
- Request latency rises despite low connection counts.
- Stream lifetimes stretch and response bodies stay unconsumed.
- Connection flow-control stalls increase.
- A few large streams delay smaller requests.
- Server lowers `SETTINGS_MAX_CONCURRENT_STREAMS`.
- Frequent `RST_STREAM` or `GOAWAY` frames appear.

Investigation workflow:

1. Verify `response.version()` is actually HTTP/2.
2. Pull metrics for active streams, pending requests, and connection counts.
3. Check peer `SETTINGS_MAX_CONCURRENT_STREAMS` if exposed by client telemetry.
4. Check whether response bodies are consumed/closed.
5. Correlate flow control, network RTT, and TCP retransmissions.
6. Measure downstream pools/queues.
7. Inspect request sizes and stream lifetime distributions.
8. Lower admission limits in a controlled test to observe latency/throughput.
9. Increase connection count only if benchmarks prove beneficial.
10. Verify after changes that memory, FDs, and downstreams stay within budget.

### Distinguishing Stream Limits from Downstream Saturation

If active streams stay well below peer max while DB pool pending is high, the bottleneck is downstream. Raising stream limits will not help.

If active streams hit peer max, pending queues grow, and CPU/DB have spare headroom, more connections or shorter request durations may help. Before opening more connections, check whether the server advertised a lower limit intentionally to throttle load.

## 20. Example: Semaphore Must Span the Response Body Too

A common mistake is releasing the permit right after receiving headers while the body is still being read:

~~~java
permits.acquire();
try {
    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());
    return response;
} finally {
    permits.release();
}
~~~

The method returned the response while the body remained open. The permit no longer reflects active streams/bodies, allowing the application to breach its concurrency budget.

One way to hold the permit until the body is consumed:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

InputStream executeWithPermit(HttpRequest request)
        throws InterruptedException, IOException {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new IOException("HTTP dependency is busy");
    }

    boolean transferred = false;
    try {
        HttpResponse<InputStream> response =
            client.send(request, HttpResponse.BodyHandlers.ofInputStream());

        InputStream body = response.body();
        transferred = true;

        return new FilterInputStream(body) {
            private final AtomicBoolean closed = new AtomicBoolean();

            @Override
            public void close() throws IOException {
                if (closed.compareAndSet(false, true)) {
                    try {
                        super.close();
                    } finally {
                        permits.release();
                    }
                }
            }
        };
    } finally {
        if (!transferred) {
            permits.release();
        }
    }
}
~~~

This example illustrates ownership transfer: once the body stream returns to the caller, the caller must close it to release the permit. Production implementations must handle cases where response headers arrive yet body stream initialization fails, body cancellation, repeated close calls, and exceptions inside the wrapper. An `AutoCloseable` response abstraction is often easier to manage than returning a raw `InputStream`.

Never leave room for callers to forget `close`. Either consume the body inside the method and return the parsed object, or provide a callback with a clear scope.

## 21. Example: Measuring Request Lifecycle with Java HttpClient

You can record submission-to-headers duration separately from body consumption duration:

~~~java
long submittedAt = System.nanoTime();

CompletableFuture<HttpResponse<InputStream>> future =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofInputStream()
    );

future.thenApply(response -> {
    long headersAt = System.nanoTime();
    recordHeaderLatency(headersAt - submittedAt);

    try (InputStream body = response.body()) {
        long bytes = body.transferTo(destination);
        recordBodyBytes(bytes);
        recordBodyDuration(System.nanoTime() - headersAt);
    } catch (IOException failure) {
        recordBodyFailure(failure);
    }

    recordProtocolVersion(response.version());
    return response.statusCode();
});
~~~

Run body transfer on an appropriate executor if the callback is not allowed to block the thread the client uses for completion. In production, handle stage exceptions, cancellation, and destination lifecycle. Never record metrics or logs tagged with request IDs.

Separating header latency from body duration helps distinguish slow server processing from a slow body-reading consumer.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating one connection as having unlimited streams | Queues, memory, and downstreams overload | Respect peer limits and admission control |
| Using peer max streams as the app limit | Exceeds DB/CPU capacity | Set app limits based on dependency capacity |
| Counting only connections | Misses stream/queue saturation | Track connections, streams, and pending separately |
| Assuming HTTP/2 eliminates TCP HOL | Overlooks packet loss impact | Monitor retransmissions and connection blast radius |
| Enlarging flow-control windows when consumers are slow | Buffers/memory grow | Fix consumer/backpressure |
| Not closing response bodies | Stream and connection resources remain held | `try-with-resources`/ownership |
| Releasing permits after headers | Body still occupies the stream | Hold permit until body close/complete |
| Creating a new client per request | Connection/TLS churn | Reuse client per owner |
| Opening arbitrary numbers of connections | FDs, TLS, and server state grow | Benchmark throughput and latency |
| Retrying every `RST_STREAM`/timeout | Duplicate side effects | Idempotency and request semantics |
| Treating `GOAWAY` as an instant connection reset | Cuts off streams that could finish | Drain streams until grace deadline |
| Using internal JDK properties | Depends on implementation/version | Use only public APIs or documented clients |
| Blocking the event loop with body processing | Other streams slow down | Offload to workers and apply backpressure |
| Unbounded queues | Heap grows, requests miss deadlines | Bounded queues and rejection |

## 23. Design and Operations Checklist

- [ ] Verified the actual negotiated protocol is HTTP/2.
- [ ] Tracked connection counts, active streams, and pending requests separately.
- [ ] Understood `SETTINGS_MAX_CONCURRENT_STREAMS` from the peer.
- [ ] Avoided using peer max streams as the sole application limit.
- [ ] Distinguished stream-level and connection-level flow control.
- [ ] Monitored response body consumption and bytes in flight.
- [ ] Configured global/per-origin/per-route admission limits.
- [ ] Configured bounded queues and queue wait timeouts.
- [ ] Matched concurrency to DB pools and downstream capacity.
- [ ] Reused connection pools per owner.
- [ ] Benchmarked connection counts instead of raising them arbitrarily.
- [ ] Observed Java `HttpClient` `response.version()`.
- [ ] Avoided internal properties for setting stream/flow-control limits.
- [ ] Closed or consumed body streams within explicit scopes.
- [ ] Released permits only when operations/bodies actually end.
- [ ] Handled `RST_STREAM` and connection errors differently.
- [ ] Handled `GOAWAY` with draining and safe retries.
- [ ] Enforced idempotency on retries when side effects may have happened.
- [ ] Collected connection, stream, flow-control, queue, and downstream metrics.
- [ ] Tested packet loss, slow consumers, peer stream limits, and graceful shutdown.

## Conclusion

HTTP/2 multiplexes multiple streams over one TCP connection, enabling connection reuse and lowering handshake overhead. Yet stream concurrency remains bounded by the peer's `SETTINGS_MAX_CONCURRENT_STREAMS`, stream- and connection-level flow control, and budgets for CPU, memory, TLS, sockets, and downstreams.

Do not treat the peer stream limit as the application's admission limit. Bound requests by dependency capacity, finite queues, deadlines, and bytes in flight. Monitor active streams, pending requests, response body lifetimes, flow-control stalls, and connection health to pinpoint whether bottlenecks sit in the protocol, network, consumer, or downstream.

Java `HttpClient` supports HTTP/2 and connection reuse without exposing every HTTP/2 connection knob. Verify the negotiated protocol, pick appropriate body handlers, close response bodies, and manage clients by owner. Handle `RST_STREAM` at the stream level, connection errors at the connection level, and `GOAWAY` with graceful draining. When concurrency, connections, and resource budgets are designed together, applications harness multiplexing without letting one connection or request group exhaust runtime resources.

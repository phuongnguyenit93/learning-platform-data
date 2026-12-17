# Distinguishing Connection Pools, Client Pools, and Multiplexed Clients

In systems that use HTTP, Redis, gRPC, message brokers, or external SDKs, the word "pool" can refer to several different kinds of resources. A connection pool holds transport connections for reuse. A client pool holds client or session objects that multiple callers borrow in turn. A multiplexed client allows many logical requests to share a single physical connection through multiple independent streams or channels.

These three models do not completely replace one another. A client can own a connection pool; an HTTP/2 connection can multiplex many requests; an application can still cap the number of in-flight requests even when the transport already multiplexes. In the **RUNTIME_RESOURCE_MANAGEMENT** module, you must accurately identify which resource type is being managed in order to set appropriate limits, timeouts, ownership, and reclamation strategies.

## 1. Why distinguish these three models?

Suppose a service sends 500 concurrent requests to an external API. There are several ways to organize this:

- Open a new TCP connection for each request and close it after receiving the response.
- Use a connection pool to reuse a group of TCP connections.
- Use a single HTTP/2 connection and open multiple logical streams over that connection.
- Create multiple client objects and let requests borrow individual clients from an object pool.

These approaches differ in socket count, object count, queues, threads, and waiting behavior. If you confuse client count with connection count or stream count, your configuration may fail to constrain the actual underlying resources.

Three separate questions need to be answered:

1. **Transport:** how many physical connections/sockets are open?
2. **Client object:** how many client/session instances are held or borrowed?
3. **Workload:** how many requests/streams are active and how many callers are waiting?

| Model | What is pooled or shared? | Unit used by caller | Limits to monitor |
|---|---|---|---|
| Connection pool | Physical connections | Connection/lease | Sockets, active/idle, acquire wait |
| Client object pool | Client or session objects | Client lease | Instance count, borrower, reset, and lifecycle |
| Multiplexed client | One transport with multiple logical streams | Stream/RPC/request | Concurrent streams, in-flight work, flow control |

## 2. What is a connection pool?

A connection pool is a collection of physical connections created in advance or on demand, then reused across multiple calls.

A connection typically contains:

- A socket and file descriptor/handle.
- TCP/TLS or transport protocol state.
- Send/receive buffers and flow control state.
- Authentication info or protocol-layer session state.
- Resources managed by the client library and operating system.

A caller borrows a connection or a lease from the pool, performs work, and then returns the lease. With pooled APIs, `close()` on the connection object usually returns the connection to the pool; it does not necessarily close the physical socket.

A connection pool fits well when physical connections are expensive to establish, are capped on the server side, or need to be reused to reduce handshakes and connection churn.

## 3. Lifecycle of a pooled connection

A connection pool typically has the following logical states:

1. **Create:** create the physical connection and establish transport/session.
2. **Idle:** the connection is in the pool and not currently used by any caller.
3. **Borrow/Acquire:** a caller receives the connection or lease.
4. **In use:** the caller executes a request or protocol operation.
5. **Release:** the caller returns the lease; the pool validates and resets required state.
6. **Idle or Evict:** the connection is reused or removed if stale, past its lifetime, or faulty.

Not every pool uses these exact state names, but the ownership lifecycle is similar.

If a caller fails to release, the pool treats the connection as still borrowed. The active count rises, idle drops, and new callers must wait. If a caller releases twice or uses a connection after release, two borrowers can manipulate the same transport simultaneously and corrupt protocol state.

## 4. What is a client pool?

A "client pool" usually refers to a set of client or session objects that an application lends to callers. A client object may contain:

- Dedicated session state or authentication context.
- Mutable protocol state that is unsafe to share.
- A dedicated native handle or event loop.
- Dedicated buffers, caches, or resources.
- One or more connections owned by the client.

When a caller borrows a client, it uses that client exclusively for a period or according to the library's contract. Afterward, the caller returns the client to the pool so it can be reset or prepared for the next use.

Key point to remember: **a client pool is not synonymous with a connection pool**. A single client object may manage multiple connections; conversely, multiple client objects may share a single transport pool if the library is configured to share it.

The term "client pool" is not standardized across libraries. You must read the API to know whether the pool holds client objects, sessions, channels, or connections.

## 5. When do you need to pool client objects?

A client object pool is useful when the client:

- Is not thread-safe and only one caller may use it at a time.
- Carries session state that cannot be shared across requests.
- Has high initialization cost and no internal reuse mechanism.
- Manages a native resource or protocol handle that must be bounded.
- Must have its state reset before being handed to the next caller.

For example, some legacy libraries create FTP/SFTP sessions or protocol clients that store login state, working directory, and command sequence per instance. Pooling authenticated sessions can reduce the cost of creating new sessions, provided each borrower uses it exclusively and returns it after reset.

You should not create a client pool merely to limit concurrency. A semaphore or bulkhead can cap concurrent requests without duplicating client objects.

## 6. When should you not pool client objects?

Many modern clients are designed to be shared across multiple threads. They typically maintain an internal connection pool, thread pool, TLS configuration, or DNS/cache.

For example, an HTTP client, cloud SDK client, or gRPC channel is usually created once for the service lifecycle and reused. Creating a new instance per request can forfeit connection reuse and increase sockets, threads, TLS handshakes, and memory usage.

If a client is thread-safe, sharing a single instance is usually simpler and more economical than creating a client pool. Client object pooling should only be used when the contract or state isolation genuinely requires it.

## 7. Thread-safe clients and internal connection pools

A thread-safe client can accept many concurrent calls. It usually coordinates them through internal components:

- A connection pool or transport manager.
- An executor/event loop.
- DNS and TLS session caches.
- In-flight request counters.
- Retry, timeout, and cancellation logic.

Therefore, a single client object does not mean a single connection. Conversely, 10 client objects do not necessarily mean 10 connections if they share a single transport manager.

When evaluating a library, determine whether the client is thread-safe, who owns the connection pool, whether the pool can be shared, and which resources are affected by `close`/`shutdown` methods.

## 8. What is multiplexing?

Multiplexing allows multiple logical units of work to share a single physical connection by separating them into independent streams, channels, or messages.

In HTTP/2, a single TCP connection can carry multiple concurrent HTTP streams. Each stream has its own ID and lifecycle. Requests and responses for the streams are split into frames and interleaved over the same connection.

Therefore:

- One physical connection can serve multiple logical requests at the same time.
- Each request does not need its own socket.
- One stream can finish while the connection continues serving other streams.
- The client still needs to limit the number of concurrent streams and manage each stream's body.

Multiplexing improves transport utilization, but it does not make resources infinite.

Multiplexing also does not guarantee that the server executes all requests in parallel on CPU. It lets streams make progress concurrently and share the transport; actual concurrency also depends on the scheduler, worker pool, backend limits, and workload type.

## 9. HTTP/1.1 connection pooling vs. HTTP/2 multiplexing

The two models behave differently:

| Characteristic | HTTP/1.1 connection pool | HTTP/2 multiplexing |
|---|---|---|
| Transport unit | TCP connection | TCP connection |
| Concurrent work per connection | Typically one exchange at a time | Multiple concurrent streams |
| Reuse | Subsequent request reuses connection after previous exchange finishes | Multiple streams share the connection |
| Primary limit | Number of connections in the pool | Number of connections and concurrent stream limit |
| Cost | More sockets and handshakes as concurrency grows | Fewer sockets, but shared transport |
| Cleanup | Consume/close response so connection can be reused | End/cancel stream and release body |

HTTP/1.1 includes pipelining in its specification, but many popular clients do not use it or have limited support. In typical design, assume an HTTP/1.1 connection processes only one active exchange at a time.

HTTP/2 does not eliminate connection pools. A client can still manage multiple HTTP/2 connections to the same origin to increase capacity or isolate load. Pooling and multiplexing are two layers that can coexist.

## 10. Multiplexing is not opening multiple sockets

An HTTP/2 connection can carry many streams while still using only one TCP socket. Each stream does not correspond to its own file descriptor.

This reduces socket count and handshake cost, but the streams share:

- Bandwidth and the congestion window of the TCP connection.
- TCP receive/send buffers.
- TLS session and transport lifecycle.
- Connection-level flow control.
- Certain server/proxy-side limits.

If the physical connection is reset or drops, many active streams on that connection can fail together. This represents a larger failure domain than multiple independent connections.

## 11. Concurrent stream limits and flow control

HTTP/2 allows a peer to advertise its concurrent stream limit via `SETTINGS_MAX_CONCURRENT_STREAMS`. This limit can change over the connection's lifetime and may differ between directions.

Besides stream limits, HTTP/2 has flow control at both the stream level and connection level. Flow control prevents a sender from pushing data faster than the receiver can consume it.

Consequently, the number of streams that can be opened does not mean every stream can transfer data at maximum rate simultaneously. A large response or a slow-reading consumer can hold a stream and flow-control window open longer than expected.

When the stream limit is reached, the client may queue waiting requests, open another connection if the implementation allows it, or apply queueing/timeouts. Exact behavior depends on the library and configuration.

## 12. HTTP/2 still has head-of-line blocking at the TCP layer

HTTP/2 streams are independent at the protocol layer, but they travel over a single TCP byte stream. When a TCP segment is lost, TCP must recover byte order before subsequent data is delivered to HTTP/2. Thus, packet loss can stall multiple streams on the same connection.

This is transport-layer head-of-line blocking. Multiplexing removes the requirement that one slow response must finish completely before frames of another response can be sent, but it does not eliminate all forms of blocking.

HTTP/3 uses QUIC over UDP and has separate transport streams, so losing a packet in one stream does not necessarily block data delivery for other streams. However, streams still share congestion control, connection-level flow control, and connection resources.

## 13. HTTP/3 and multiplexing over QUIC

HTTP/3 maps HTTP semantics onto QUIC streams. QUIC provides multiple bidirectional streams over a single connection and manages retransmission, encryption, and transport state in user space.

Notable differences:

- Streams have independent byte ordering, reducing inter-stream head-of-line blocking when another stream's packet is lost.
- The connection still has stream limits and flow control.
- Connection migration can support network path changes in certain scenarios.
- UDP/NAT/firewall policies can affect HTTP/3 usability.
- Clients may fall back to HTTP/2 or HTTP/1.1 depending on negotiation and environment.

Do not assume an "HTTP/3 enabled" configuration means every request is using HTTP/3. Observe the actual negotiated protocol and measure it on production network paths.

## 14. gRPC channels and RPC multiplexing

gRPC typically runs over HTTP/2. A `Channel` represents a logical connection to a target and may manage multiple transport connections/subchannels depending on the implementation, resolver, and load-balancing policy.

Many RPCs can share a channel; each RPC is typically mapped to an HTTP/2 stream. Therefore, applications usually reuse a long-lived channel rather than creating a channel per RPC.

Illustrative example:

~~~java
ManagedChannel channel = ManagedChannelBuilder
        .forAddress("orders.internal", 443)
        .useTransportSecurity()
        .build();

OrdersGrpc.OrdersBlockingStub stub =
        OrdersGrpc.newBlockingStub(channel);

OrderReply reply = stub.getOrder(
        OrderRequest.newBuilder()
                .setOrderId("order-123")
                .build()
);
~~~

The example omits imports and shutdown handling. The channel is created according to the service lifecycle and must be shut down when the service stops. A stub is usually a lightweight object created from the channel; there is no need to create a new channel for each RPC. Check the thread-safety contract of stubs and any custom interceptors/state in your library version.

## 15. Distinguishing channel, connection, and stream in gRPC

These concepts belong to different layers:

- **Channel:** the client abstraction used to call a target; it may manage name resolution, load balancing, and transport.
- **Connection:** the physical transport to a backend, typically TCP/TLS.
- **HTTP/2 stream:** the logical stream carrying a single RPC.
- **RPC call:** a business operation with a deadline, metadata, status, and cancellation.

A channel can manage multiple connections depending on topology and policy. A connection can carry multiple streams. An RPC is typically bound to a single stream for the duration of the call.

Do not cap concurrency solely by channel count. If each channel multiplexes many RPCs, the number of concurrent RPCs can be much larger than the number of channels.

## 16. Pooling and multiplexing can be combined

These models are not mutually exclusive:

1. One client object uses one connection pool.
2. The connection pool contains multiple HTTP/2 connections.
3. Each HTTP/2 connection carries multiple streams.
4. The application sets a semaphore to cap total in-flight requests.
5. Each response body is consumed or closed to release the stream.

For example, a service has one shared `HttpClient`, the client manages transport internally, HTTP/2 multiplexes many requests, and an admission gate caps total requests being processed. This model combines client reuse, connection management, and workload concurrency control.

Each layer must be measured separately. Client object count, connection count, and stream count cannot be used interchangeably on dashboards.

## 17. Choosing a model based on library characteristics

| Scenario | Typically suitable model | Reason |
|---|---|---|
| JDBC connection | Connection pool | Each borrower needs an independent session/transaction |
| HTTP/1.1 client | Shared client + connection pool | Reuses sockets across exchanges |
| HTTP/2 client | Shared client + multiplexing; optionally multiple connections | Multiple streams share transport |
| gRPC | Shared Channel + RPC streams | Channel manages transport and RPC concurrency |
| Thread-safe cloud SDK | Shared client | Client typically manages an internal connection pool |
| Stateful non-thread-safe session | Client/session object pool | Each borrower needs isolated state |
| Message consumer with partition ownership | Client/consumer per ownership model | A stateful consumer cannot be shared arbitrarily |
| Redis async client | Shared client/connection per protocol and library | Can multiplex commands; some commands require dedicated connections |

This table is a common guide and does not replace specific library documentation. Some libraries use the term "client pool" to mean a connection pool or channel pool; check which object is actually borrowed.

## 18. Choosing a shared client for HTTP in Java

Java `HttpClient` can be created once and used across many requests. You can set HTTP/2 as the preferred version:

~~~java
private final HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

CompletableFuture<HttpResponse<Void>> ping(HttpRequest request) {
    return client.sendAsync(
            request,
            HttpResponse.BodyHandlers.discarding()
    );
}
~~~

`version(HTTP_2)` is the preferred version; the actual protocol depends on negotiation and server capability. You can inspect `response.version()` to see which version was used.

`discarding()` is appropriate when the application only needs status/headers and not the body. The future completes after the body is handled according to the handler. If you use a streaming handler, the application must retain and close the body stream per its contract.

Do not create a new `HttpClient` per request just to get concurrency. Reuse the client and place an application-level limit on in-flight requests if downstream protection is needed.

## 19. Limiting in-flight requests independently from the transport pool

A connection pool bounds the number of physical connections. Multiplexing limits or expands the number of streams per connection. However, the application still needs to control the total number of logical requests being processed.

For example, a semaphore can bound in-flight requests:

~~~java
private final Semaphore inFlight = new Semaphore(100);

CompletableFuture<HttpResponse<Void>> sendBounded(
        HttpClient client,
        HttpRequest request) {

    if (!inFlight.tryAcquire()) {
        throw new RejectedExecutionException(
                "Outbound request capacity is full");
    }

    CompletableFuture<HttpResponse<Void>> call;
    try {
        call = client.sendAsync(
                request,
                HttpResponse.BodyHandlers.discarding()
        );
    } catch (RuntimeException failure) {
        inFlight.release();
        throw failure;
    }

    call.whenComplete((response, failure) -> inFlight.release());
    return call;
}
~~~

The example omits imports. The semaphore is shared per client/dependency, not created per request. If `sendAsync` throws synchronously, the permit is released immediately. When the future completes, the permit is released whether the request succeeded or failed.

The example uses `discarding()` so the future encompasses body consumption. If replaced with `ofInputStream()`, the future may complete as soon as the stream is ready, before the application finishes reading the body; in that case, the permit must be held until the stream is actually closed—for instance, by attaching cleanup to the final body-processing stage.

## 20. Sizing the connection pool, stream limit, and in-flight limit

Three limits should be calculated separately:

- **Connection maximum:** maximum number of physical transport connections.
- **Concurrent stream limit:** number of concurrent streams per connection per peer/client policy.
- **In-flight request limit:** number of logical requests the application allows to run concurrently.

With HTTP/2, an estimate of transport capacity can be:

~~~text
approximate stream capacity
    = usable HTTP/2 connections
      x concurrent streams per connection
~~~

This is only a nominal limit. The server can change the stream limit; some open streams may not be transferring data; flow control, bandwidth, CPU, and downstream capacity determine actual throughput.

If a connection has a high stream limit, that does not mean the application should send that many requests at once. Set the in-flight limit based on latency budget, memory budget, and target service capacity.

## 21. Layered timeouts

Do not use a single global timeout to replace all timeouts:

| Timeout | Scope |
|---|---|
| Pool acquire timeout | Waiting for a connection or client object from the pool |
| Connect timeout | Establishing the transport connection |
| TLS handshake timeout | Establishing TLS if the client supports it separately |
| Stream/request timeout | Deadline for a single logical request |
| Read/body idle timeout | Wait interval for subsequent data per API |
| Client operation deadline | Total operation duration |
| Client shutdown timeout | Time spent waiting for operations to finish when closing the client |

With multiplexing, a slow stream does not necessarily occupy the entire connection, but it still holds stream state, buffers, application context, and part of the flow-control budget. A per-request deadline is needed so streams do not live indefinitely.

## 22. Response bodies and releasing connections/streams

Transport reuse depends on how the response body is terminated:

- HTTP/1.1: read the entire body or let the client close/evict the connection per contract.
- HTTP/2: consume the body to EOF or cancel/reset the stream; the connection can continue serving other streams.
- HTTP/3: finish or cancel the QUIC stream; the connection can continue serving other streams.
- Client/session pool: return the object to the pool after all operations have ended and state has been reset per contract.

Do not leave an unread response body and keep the client object in a cache. The fact that the client is alive does not mean the response's stream has been released.

If an asynchronous callback continues reading the body, ownership of the stream must be explicitly transferred and the stage must represent the entire duration of body usage.

## 23. Multiplexing does not eliminate backpressure

An HTTP/2 connection can hold many streams, but if a producer creates streams faster than the consumer processes them, the application still accumulates request and response buffers.

You still need:

- A bounded queue or admission gate.
- A per-dependency in-flight limit.
- Per-request deadlines and cancellation.
- Backpressure when using reactive/publisher APIs.
- Limits on response body size and decoded payloads.
- Limits on the number of concurrent large-transfer streams.
- Separation of latency-sensitive workloads from bulk transfers if needed.

Multiplexing shares transport more efficiently; it is not a load-shedding mechanism.

## 24. When should you use multiple connections even with multiplexing?

Multiple connections can be useful when:

- One connection has hit its concurrent stream limit.
- A single connection lacks sufficient throughput or is constrained by flow control.
- Workloads with large and small responses need isolation.
- You want a smaller failure domain when a transport connection resets.
- Multiple backends/routes exist and load balancing requires multiple transports.
- A single connection experiences persistent packet loss or congestion.

However, opening additional connections increases sockets, TLS state, kernel buffers, and server overhead. Do not increase connection count merely to shrink a pending queue if the real cause is downstream saturation.

## 25. Ownership and cleanup when using a client pool

With a client object pool, the contract should specify:

- Who creates and closes the physical client?
- Is the borrower allowed to close the client or only return the lease?
- Which state must be reset before returning to the pool?
- Can the client be used concurrently?
- If the borrower times out or is cancelled, who cleans up?
- If the client breaks, how does the pool evict or recreate it?

With a connection pool, the contract should specify whether a connection is borrowed exclusively or shared via multiplexing, when it is released, and which errors cause the connection to be evicted.

With a multiplexed client, response streams have their own ownership. Closing a stream does not necessarily close the connection; closing the client/channel can affect all streams. Do not call client shutdown inside per-request cleanup.

## 26. Ordered shutdown management

When a service stops, stop accepting new work before closing transport:

1. Close the admission gate or transition the service to draining state.
2. Reject new requests or route them to other instances.
3. Wait for active requests/streams within a grace period.
4. Cancel remaining operations according to policy.
5. Close any remaining managed response bodies, streams, and leases.
6. Shut down service-owned clients/channels/connection pools and executors.
7. Record unfinished operations and cleanup errors.

If you close the client too early, all in-flight requests can fail together. If you wait indefinitely, shutdown may never complete. The grace period must align with request deadlines and the orchestrator's termination grace period.

## 27. Metrics to observe per layer

| Metric | Layer | Purpose |
|---|---|---|
| `client_instances` | Client object | Number of existing clients/sessions |
| `client_pool_active/idle/pending` | Client pool | Utilization and queueing |
| `transport_connections_active/idle` | Connection pool | Open sockets/connections |
| `connection_creation_total` | Transport | Connection creation rate |
| `connection_reuse_total` | Transport | Reuse effectiveness |
| `http2_streams_active` | Multiplexing | Number of open streams |
| `http2_stream_limit` | Multiplexing | Observed stream limit |
| `requests_in_flight` | Application | Active logical requests |
| `request_admission_rejected_total` | Application | Requests rejected due to capacity |
| `pool_acquire_wait_seconds` | Pool | Acquire wait time |
| `request_duration_seconds` | Application | End-to-end latency |
| `response_body_bytes` | Stream/body | Amount of data consumed |
| `stream_cancel_total` | Multiplexing | Number of cancelled streams |
| `client_shutdown_pending` | Lifecycle | Operations still active at shutdown |

Metric names are suggestions; libraries may expose different names or omit some metrics. Use low-cardinality labels such as client name, destination group, protocol, and outcome. Do not put request IDs, dynamic URLs, or stream IDs into metric labels.

## 28. How to read overload signals

| Observation | Investigation direction |
|---|---|
| Connection pool active = max, pending rising | Insufficient connections or connections held too long |
| Low connection count but high HTTP/2 active streams | A few connections are multiplexing many requests |
| Stream limit reached, request queue rising | Client/server concurrent stream limit |
| In-flight requests rising, pool still has capacity | Admission limit is too loose or multiplexed client is receiving too many requests |
| Client instances growing with request rate | Clients may be created per request |
| High connection creation rate, low reuse | Client/pool lifecycle or response body cleanup issue |
| HTTP/2 connection reset causes many requests to fail at once | Failure domain of a multiplexed connection |
| Low pool acquire wait but high request latency | Slowness in stream, server, body processing, or another dependency |
| Low pending but rising heap | Leak of response buffers, request contexts, or clients/sessions |

Always correlate metrics on the same timeline and by destination. A connection with many streams does not mean the server is processing them efficiently; examine response latency and downstream saturation.

## 29. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Equating client objects with connections | Miscalculating socket and concurrency budgets | Measure clients, connections, and requests separately |
| Creating a new client per request | Loses reuse, increases sockets/threads/handshakes | Use a shared thread-safe client |
| Pooling thread-safe clients unnecessarily | Increases objects and may duplicate connection pools | Share the client per contract |
| Limiting only connections when using HTTP/2 | Many streams/requests can still exceed capacity | Add an in-flight limit |
| Assuming multiplexing is unlimited | Streams, flow control, and server still have limits | Track concurrent streams and backpressure |
| Not closing response bodies | Streams/connections may never be released | Consume, close, or cancel per API |
| Closing the client after every request | Breaks connection reuse and causes churn | Close client with service lifecycle |
| Pooling multiple clients that each create their own pool | Multiplies sockets and idle connections | Share transport or sum total budget |
| Sharing a non-thread-safe stateful client | Requests mix session/configuration state | Use separate sessions or an object pool with reset |
| Increasing connections when downstream is saturated | Increases load and reduces stability | Admission control, load shedding, and sizing to target capacity |

## 30. Process for choosing a pooling model

1. **Read the library contract:** is the client thread-safe, which objects are closeable, and who owns the transport?
2. **Identify the physical resource:** socket, channel, session, native handle, or event loop.
3. **Identify the logical unit:** request, stream, RPC, command, or session.
4. **Choose the reuse model:** connection pool, shared client, client object pool, or multiplexing.
5. **Calculate capacity:** connection maximum, stream limit, client count, and in-flight request limit.
6. **Set admission and timeouts:** cap waiting callers, request deadlines, and body processing.
7. **Define release:** return lease, close response, cancel stream, or shut down client.
8. **Define failure policy:** stale connections, stream resets, client invalidation, and retries.
9. **Instrument:** measure objects, connections, streams, pending, reuse, and latency separately.
10. **Load test:** bursts, packet loss, slow consumers, server stream limits, cancellation, and shutdown.

## 31. Review checklist

- [ ] Distinguished client instances, physical connections, and logical streams/requests.
- [ ] Read thread-safety contracts for clients and stubs.
- [ ] Thread-safe clients are reused according to service lifecycle.
- [ ] Client object pools are used only when state or contract requires them.
- [ ] Connection pools have maximums, idle/lifetime policies, and acquire timeouts.
- [ ] HTTP/2/HTTP/3 stream limits are accounted for separately from connection count.
- [ ] In-flight request limits and bounded admission are in place.
- [ ] Response bodies are consumed, closed, or cancelled per contract.
- [ ] Client/channel shutdown is never called in per-request cleanup.
- [ ] Clients/sessions are properly reset or evicted when returned to the pool.
- [ ] Timeouts exist for both requests and body streams.
- [ ] Backpressure and response buffer/queue limits are enforced.
- [ ] Connection budgets account for all clients/pools and replicas.
- [ ] Metrics distinguish clients, connections, streams, and pending requests.
- [ ] Tested connection resets, stream cancellations, pool saturation, and shutdown.

A connection pool manages physical transport; a client pool manages client/session objects; multiplexing lets multiple logical requests share one connection. A system can use all three simultaneously, so measure and bound each layer independently. Prefer sharing thread-safe clients, pool objects with exclusive state only when necessary, and enforce in-flight/backpressure limits even when HTTP/2 or HTTP/3 supports many streams. When ownership, timeouts, and cleanup are defined at the right layer, the application reduces connection churn, avoids unbounded queues, and stays within its budgets for sockets, threads, buffers, and memory.

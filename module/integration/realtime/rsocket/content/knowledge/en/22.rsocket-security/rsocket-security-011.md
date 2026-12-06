# Limiting Size, Streams, and Rate to Prevent Abuse

RSocket multiplexes many interactions over a single connection and supports streaming data flows. These traits make realtime applications efficient, yet also expose multiple resources that a buggy or malicious client can exhaust: memory to receive large payloads, CPU to decode metadata, active streams, queries to downstream dependencies, queues, and network bandwidth.

To prevent abuse, the server must enforce limits across multiple layers: frame and payload size, concurrent connections and streams, request counts over time windows, stream data demand, processing duration, and queue capacity. No single limit suffices to protect the entire system. For instance, backpressure controls stream emission rate without capping new request-response calls per second; rate limiting caps request counts without stopping a single request from sending a massive payload.

## 1. Resources That Need Protection

Common abuse scenarios include:

- Sending huge payloads or metadata forcing the server to spend memory receiving, reassembling, and decoding them.
- Opening many connections or initiating too many concurrent streams.
- Flooding requests to CPU-intensive or database-heavy routes.
- Opening long-lived streams while consuming very slowly, holding server resources open for long periods.
- Sending channel messages faster than handlers can process them.
- Creating unbounded queues or buffers to hold pending data.
- Opening connections without sending `SETUP`, or sending requests that never complete within a reasonable time.
- Using multiple accounts or IP addresses to bypass limits applied at only one layer.

Treat every request as a cost. The server must bound data size, concurrent in-flight work, and total work generation rate per identity as well as globally across the system.

## 2. Multi-Layer Limit Matrix

| Resource | Recommended Limit | Enforcement Scope |
|---|---|---|
| TCP/WebSocket connections | Connection count, connection open rate, handshake timeout | IP, principal, gateway, and entire server |
| Transport frames | Maximum frame size | Transport or WebSocket server |
| Reassembled payloads | Data and metadata size after reassembly | Each inbound payload |
| Metadata | Byte count, entry count, and per-field length | Each payload or `SETUP` |
| Streams | Active stream count | Per connection, principal/tenant, and entire server |
| Requests | Request count within a time window | Principal, tenant, route, and system-wide |
| Business processing | Concurrent tasks, execution timeout | Per route and downstream dependency |
| Stream output | `REQUEST_N` demand, prefetch, and buffers | Per subscription |
| Queues | Element count or total pending bytes | Per producer/consumer and application-wide |

Combine hard transport limits with identity-based application limits. IP-based limits help before authentication, though they fall short when many legitimate users sit behind NAT or a single user rotates IPs.

## 3. Distinguishing Frame Size, Payload Size, and Fragmentation

RSocket frames and payloads are two different concepts:

- **Frame size** is the size of a single RSocket frame delivered by the transport to the protocol layer.
- **Payload size** is the combined data and metadata of a message once fragments are reassembled.
- **Fragment size/MTU** is the frame threshold a sender uses to split a large payload into multiple fragments.

Per the RSocket specification, the maximum size of a single frame is 16,777,215 bytes. Fragmentation allows a payload to travel across multiple smaller frames, yet does not inherently cap total reassembled payload size. Thus, setting a small `fragment-size` does not stop a client from sending a massive overall payload.

RSocket Java provides `maxInboundPayloadSize(...)` on `RSocketServer` and `RSocketConnector` to cap reassembled payload sizes. This value must be at least 64 bytes and greater than or equal to the active transport's `Transport.maxFrameLength()`. To set a limit smaller than the default frame length, configure the transport accordingly so both limits remain compatible.

Low-level RSocket Java server configuration example:

```java
RSocketServer.create(acceptor)
    .maxInboundPayloadSize(maxInboundPayloadBytes)
    .fragment(16 * 1024)
    .maxTimeToFirstFrame(Duration.ofSeconds(10))
    .bind(transport);
```

Here:

- `maxInboundPayloadSize` caps inbound payloads after fragment reassembly.
- `fragment(16 * 1024)` sets the MTU for outbound frames sent by the server.
- `maxTimeToFirstFrame` limits how long the server waits for the first frame such as `SETUP` after accepting a connection.
- `transport` must have a `maxFrameLength()` not exceeding `maxInboundPayloadBytes`.

The client side can also set an inbound payload limit to protect its own memory:

```java
RSocketConnector.create()
    .maxInboundPayloadSize(maxInboundPayloadBytes)
    .connect(clientTransport);
```

Do not pick limits based solely on protocol maximums. Measure actual application payloads, choose sizes sufficient for legitimate requests, and leave safety headroom for metadata and overhead.

## 4. Configuring WebSocket Limits in Spring Boot

For RSocket running over WebSocket, Spring Boot exposes WebSocket server properties. For example:

```yaml
spring:
  rsocket:
    server:
      transport: websocket
      mapping-path: /rsocket
      fragment-size: 16KB
      spec:
        max-frame-payload-length: 64KB
```

`spring.rsocket.server.spec.max-frame-payload-length` caps frame payloads accepted by the WebSocket server. This property applies only to the WebSocket transport. `spring.rsocket.server.fragment-size` controls outbound frame size when fragmenting data. Neither replaces the total reassembled payload limit at the RSocket Java layer.

For TCP, there is no WebSocket frame spec. Limits must be configured on the RSocket transport/runtime and at the application layer. Always check the transport in use before applying configuration properties; do not assume properties under `spring.rsocket.server.spec` take effect on TCP.

## 5. Validating Data and Metadata at the Application Layer

Protocol-layer limits protect memory while receiving and reassembling frames. Once a payload is decoded, the application still needs business-level structure and size checks:

- Number of items in a batch, e.g., rejecting a request containing hundreds of thousands of IDs.
- String lengths, filenames, search queries, or chat message bodies.
- Number of entries in composite metadata and length of each value.
- Number of filters, query predicates, or sort fields requested by the client.
- File or binary content sizes allowed by business rules.

Example validating a DTO before invoking a service:

```java
@MessageMapping("orders.batch-find")
public Flux<OrderView> findBatch(@Payload BatchOrderRequest request) {
    if (request.orderIds() == null || request.orderIds().size() > 100) {
        return Flux.error(new InvalidException("Batch size must be between 1 and 100"));
    }

    if (request.orderIds().stream().anyMatch(id -> id == null || id.length() > 40)) {
        return Flux.error(new InvalidException("Invalid order id"));
    }

    return orderService.findAll(request.orderIds());
}
```

Handler-level validation happens after receiving and decoding the payload. Therefore, it does not replace `maxInboundPayloadSize`; the two controls protect different stages.

Metadata also requires dedicated limits. Never allow arbitrary metadata containing huge strings, thousands of entries, or deeply nested structures. Accept only defined MIME types and schemas, and cap lengths of values such as route variables, correlation IDs, and tenant contexts.

## 6. Limiting Concurrent Connections and Streams

RSocket multiplexes many streams over one connection. A client does not need to open a new connection per request, nor should it be allowed to create unlimited streams. Enforce at least three levels:

1. **Per connection**: limit concurrent streams on a single connection.
2. **Per principal/tenant**: limit total streams for a user or tenant, even across multiple connections.
3. **Global**: limit total active work on an instance or across the cluster.

Example using a `Semaphore` to cap concurrent request-response executions within an instance:

```java
private final Semaphore requestSlots = new Semaphore(128);

@MessageMapping("orders.find")
public Mono<OrderView> find(@Payload FindOrderRequest request) {
    return Mono.defer(() -> {
        if (!requestSlots.tryAcquire()) {
            return Mono.error(new RejectedException("Server is busy"));
        }

        return orderService.findById(request.orderId())
            .doFinally(signal -> requestSlots.release());
    });
}
```

`tryAcquire()` rejects immediately when slots are exhausted, avoiding an unbounded wait queue. `doFinally` releases the slot when the publisher completes, errors, or cancels. Use `Mono.defer` so slot acquisition occurs when each subscription starts, not when Spring builds the publisher.

The example above is a global limit within one instance. To limit per connection or per principal, maintain counters/permits keyed by a trusted identifier and release them when streams end. Never use a client-supplied `tenantId` as a quota key before identity verification. In multi-instance deployments, a local semaphore does not enforce a cluster-wide quota; use a gateway or distributed limiter if quotas must hold system-wide.

For long-lived streams, retain the permit for the entire active duration of the stream:

```java
private final Semaphore watchSlots = new Semaphore(64);

@MessageMapping("orders.watch")
public Flux<OrderEvent> watch(@Payload OrderWatchRequest request) {
    return Flux.defer(() -> {
        if (!watchSlots.tryAcquire()) {
            return Flux.error(new RejectedException("Too many active streams"));
        }

        return orderService.watch(request.customerId())
            .doFinally(signal -> watchSlots.release());
    });
}
```

The permit is held only until the stream completes, errors, or cancels. If a client keeps a stream open long-term without consuming, flow control and timeouts are still required to avoid holding resources indefinitely.

## 7. Limiting Parallel Tasks Inside Request-Channel

A request-channel can carry many inbound payloads. If a handler uses `flatMap` without setting concurrency, many downstream operations can execute simultaneously and exhaust connection or thread pools.

Example capping parallel processing to at most 16 tasks:

```java
@MessageMapping("events.ingest")
public Flux<EventAck> ingest(@Payload Flux<ClientEvent> events) {
    return events.flatMap(
        event -> eventService.accept(event)
            .map(result -> new EventAck(event.eventId(), result.status())),
        16
    );
}
```

If event ordering must be preserved, use `concatMap` for sequential processing:

```java
return events.concatMap(event -> eventService.accept(event)
    .map(result -> new EventAck(event.eventId(), result.status())));
```

`flatMap(..., 16)` caps active inner publishers in this pipeline; `concatMap` processes only one inner publisher at a time. Choose based on ordering guarantees and downstream capacity. Handler concurrency limits do not substitute for overall per-tenant or server-wide quotas.

## 8. Backpressure and REQUEST_N

RSocket uses credit-based flow control for `request-stream` and `request-channel`. The requester sends `REQUEST_N` to grant the responder credit to emit a certain number of payloads. The responder may only emit within the granted demand; once credit runs out, it must wait for the requester to grant more.

This protects slow consumers from unbounded data pushes. However, backpressure does not limit:

- How many request-response or fire-and-forget calls a client initiates per second.
- How many new streams are opened concurrently.
- The byte size of a single payload.
- The CPU cost of a request or database query.

Therefore, use backpressure for streams alongside payload caps, concurrency limits, and rate limits for the remaining resources.

Example limiting responder prefetch speed with RSocket Java's `LimitRateInterceptor`:

```java
RSocketServer.create(acceptor)
    .interceptors(registry -> registry.forResponder(
        LimitRateInterceptor.forResponder(64)
    ))
    .bind(transport);
```

This interceptor applies `Flux.limitRate` to outbound streams to regulate how peer demand translates into prefetch batches. It helps bound how many elements a publisher prefetches, yet **is not a rate limiter for new requests** and does not cap per-payload bytes.

Never place an unbounded `onBackpressureBuffer()`. If the source is a hot publisher that cannot slow down, use a bounded buffer with an explicit overflow strategy, or drop older/newer events per business rules.

## 9. Limiting Requests Over Time with RSocket LEASE

RSocket includes a **Leasing** extension allowing a responder to grant a requester a quota of requests over a time window. A lease includes:

- `numberOfRequests`: number of requests permitted.
- `timeToLive`: duration the lease remains valid.
- Optional metadata if the application needs to convey extra context.

`LEASE` limits how many requests a peer may initiate during the lease window across interaction types. It does not limit payloads within an active stream, does not cap payload sizes, and does not replace handler concurrency controls.

Example server granting up to 40 requests per second:

```java
RSocketServer.create(acceptor)
    .lease(spec -> spec.sender(() ->
        Flux.interval(Duration.ofSeconds(1))
            .map(tick -> Lease.create(Duration.ofSeconds(1), 40))
    ))
    .bind(transport);
```

The client must enable leasing and respect the granted quota:

```java
RSocketConnector.create()
    .lease(spec -> spec.maxPendingRequests(16))
    .connect(clientTransport);
```

`maxPendingRequests(16)` caps how many requests may wait for a lease to be granted. This value is not requests per second; time-window quotas are determined by the `Lease` frames emitted by the server.

Leasing operates at the connection/requester level. If a server handles many clients or requires quotas per user/tenant/route, still pair it with application-layer rate limiters. Do not assume a shared lease automatically distributes resources fairly across tenants.

## 10. Rate Limiting at the Application Layer

Rate limiters commonly use token bucket or sliding window algorithms. With a token bucket:

1. The bucket has a maximum capacity, permitting short bursts.
2. Tokens replenish steadily over time.
3. Each request consumes one or more tokens depending on cost.
4. When tokens are insufficient, the server rejects the request or asks the client to retry later.

Enforce quotas across multiple dimensions:

- Authenticated principal.
- Verified tenant.
- Route or operation group.
- IP/gateway for pre-authentication traffic.
- Global quota for the entire service.

Example applying a rate limiter inside a handler using an application-defined interface:

```java
@MessageMapping("orders.find")
public Mono<OrderView> find(@Payload FindOrderRequest request) {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .flatMap(authentication -> {
            String principal = authentication.getName();

            if (!rateLimiter.tryAcquire(principal, "orders.find")) {
                return Mono.error(new RejectedException("Rate limit exceeded"));
            }

            return orderService.findById(request.orderId());
        });
}
```

`rateLimiter` here is an application component implementing a token bucket or sliding window. Quota keys must come from the authenticated principal, never directly from `userId` or `tenantId` fields in the payload. In multi-replica deployments, synchronize quotas or enforce rate limits at an API gateway so individual instances do not multiply the allowed total quota.

This snippet assumes the route is authenticated by Spring Security and a security context is always present. If no principal exists, the application must fail closed per authentication policy; never skip the rate limit check or return an empty result as if the request succeeded.

When rejecting before business execution starts, `RejectedException` can emit an RSocket `REJECTED` error. The responder must reject before side effects so the caller knows the request was not processed. Clients should retry with backoff if the contract allows; immediate retries worsen overload.

## 11. Timeouts and Bounding Task Lifetimes

Size and rate limits are still insufficient if a single request can hold resources indefinitely. Set appropriate timeouts for:

- Waiting for the first frame/`SETUP` after transport acceptance.
- Request-response processing duration.
- Waiting on downstream dependencies such as databases or HTTP services.
- Maximum idle duration of realtime streams.
- Retaining inactive connections.

RSocket Java provides `maxTimeToFirstFrame(Duration)` on `RSocketServer` to cap how long the server waits for the initial frame after accepting a connection. At the application layer, apply timeouts per route and SLA:

```java
@MessageMapping("reports.generate")
public Mono<ReportView> generate(@Payload ReportRequest request) {
    return reportService.generate(request)
        .timeout(Duration.ofSeconds(5));
}
```

For streams, a timeout may apply to gaps between signals or an overall deadline depending on the chosen operator. `Flux.timeout(Duration)` typically triggers when no signal arrives within that duration, not automatically as a total stream lifetime limit. If a hard total deadline is required, implement a separate deadline and cancel the subscription when it expires.

Upon timeout or client cancellation, handlers must propagate cancellation to underlying queries and dependencies to release resources. Do not merely stop emitting responses while leaving background work running.

## 12. Bounded Queues and Load Shedding

If work arrives faster than the system processes it, queues grow. Unbounded queues merely delay out-of-memory failures. Configure:

- Maximum element count in queues.
- Maximum total bytes when items vary in size.
- Maximum wait time allowed per queued item.
- Full-queue policy: reject, drop, coalesce, or persist to a durable broker.

Example for a hot publisher source that cannot slow down, using a bounded buffer:

```java
Flux<MetricEvent> boundedMetrics = hotMetrics
    .onBackpressureBuffer(
        500,
        dropped -> metrics.counter("rsocket.metrics.dropped").increment(),
        BufferOverflowStrategy.DROP_OLDEST
    );
```

Choosing `DROP_OLDEST` fits metrics or realtime state where newer readings matter more than stale history. For payment commands or business events that must never be dropped, do not use drop policies; reject early or persist to a durable queue with bounded capacity and explicit retry semantics.

Load shedding means controlled rejection when the server approaches protective thresholds. Use `RejectedException` when a valid request cannot be accepted due to lack of capacity. Record metrics for rejections and prevent clients from retrying immediately.

## 13. Connection Limits and Preventing Connection Floods

RSocket multiplexes many streams over one connection, so clients should reuse connections for related interactions. On servers and gateways, limit:

- Concurrent connections per IP or principal.
- Rate of new connection openings over a time window.
- Total connections served per instance.
- `SETUP` wait time and unauthenticated pending connections.
- Idle connections and how long they are kept open.

Pre-authentication limits should use IP/gateway with thresholds accounting for NAT. Post-authentication, enforce quotas per principal/tenant so a single user cannot open multiple connections to bypass stream limits. During rolling deployments, drain connections gracefully to prevent reconnect storms.

## 14. Classifying Errors When Limits Are Exceeded

Not every quota violation requires closing the connection. Pick the appropriate rejection scope:

| Situation | Typical Appropriate Response | Scope |
|---|---|---|
| Payload exceeds frame or reassembly limit | Reject frame/payload per transport/protocol mechanism | Frame, payload, or connection depending on error |
| Malformed DTO or field exceeds limit | `INVALID` or contract-defined application error | Current request |
| Request quota temporarily exhausted | `REJECTED` | Current request |
| Concurrent processing slots exhausted | `REJECTED` prior to side effects | Current request |
| Stream cancelled by requester | `CANCEL` | Corresponding stream |
| `SETUP` violates policy | Reject setup | New connection |
| Severe or repeated security violations | Reject request, revoke session, or close connection per policy | Request or connection |

Error messages should provide stable error codes and safe retry hints if supported by the application. Never send internal details, stack traces, or sensitive quota configurations to clients.

## 15. Observability and Alerting

Track these metrics to detect abuse before server resources exhaust:

| Metric | Meaning |
|---|---|
| Active connections | Current TCP/WebSocket connection count |
| Active streams | Running streams per instance and per connection |
| Rejected requests | Requests rejected due to rate limits or exhausted slots |
| Payload size distribution | Size distribution of data and metadata |
| Frame/reassembly failures | Errors from oversized frames or payloads |
| Requests per second by route | Request rate per route |
| In-flight handler count | Number of handlers currently executing |
| Queue depth and dropped events | Queue occupancy and dropped item counts |
| Stream lifetime and idle duration | Active lifetime and idle periods of streams |
| Downstream pool saturation | Utilization of dependency connection and thread pools |

Avoid using user IDs, tokens, session IDs, or connection IDs as high-cardinality metric labels. Use masked principals or tenant tiers for grouping, and use controlled logs/tracing to investigate individual requests.

## 16. Testing Abuse Resistance

Tests must verify both legitimate requests and limit-exceeding behavior:

1. Send payloads just below, exactly at, and above the allowed threshold.
2. Send metadata with many entries or an oversized value.
3. Open concurrent streams up to the limit and beyond the limit.
4. Send requests in short bursts followed by sustained high rates to verify token buckets.
5. Send request-stream/request-channel with a slow-consuming subscriber to verify `REQUEST_N` and backpressure.
6. Send channel messages faster than service capacity and confirm bounded concurrency/queues.
7. Open a connection without sending `SETUP` to verify the first-frame timeout.
8. Cancel a stream mid-flight and verify permits, listeners, and queries are released.
9. Run multiple instances to verify distributed quotas do not multiply unintentionally.
10. Retry requests after `REJECTED` using backoff and confirm the server recovers cleanly.

Measure CPU, heap, direct memory, connection count, active streams, p95/p99 latency, queue depth, and rejection rate. A test passes when valid load maintains SLAs, excess load is shed cleanly, and resources are released after client cancellations or timeouts.

## 17. Implementation Checklist

- [ ] Inbound frame and payload limits match the transport.
- [ ] `fragment-size` is distinguished from reassembled payload limits.
- [ ] Data, metadata, batch counts, and DTO field sizes are bounded.
- [ ] Concurrent connections and streams are capped per connection, principal/tenant, and globally.
- [ ] Rate limits exist per principal/tenant/route alongside global quotas.
- [ ] RSocket `LEASE` is used if connection-level time-window throttling is needed.
- [ ] Backpressure/`REQUEST_N` is used for streams and channels; not mistaken for a new-request rate limiter.
- [ ] Concurrency is capped in `flatMap`, using `concatMap` when ordering is required.
- [ ] No unbounded queues or buffers are used.
- [ ] Timeouts cover `SETUP`, requests, dependencies, and stream idle/deadlines.
- [ ] Early rejection occurs before side effects when quotas or slots run out.
- [ ] Metrics and tests cover bursts, slow consumers, large payloads, and high connection counts.
- [ ] Quotas key off authenticated identities and remain effective across multiple replicas.

Preventing RSocket abuse requires multiple layers of controls working together. Frame and payload limits protect memory; connection and stream quotas protect concurrent work; rate limiting and `LEASE` govern request rates; backpressure governs stream data volume; timeouts and bounded queues govern resource lifecycles. When limits tie to trusted identities and are continuously measured and tested, the server can reject abnormal load while preserving service for valid clients.

## References

- [RSocket Protocol — Frames, REQUEST_N, and Flow Control](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Spring Boot 3.5 — RSocket Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [RSocket Java 1.1.5 — RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 — LimitRateInterceptor](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/plugins/LimitRateInterceptor.html)
- [RSocket Java 1.1.5 — LeaseSpec](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/LeaseSpec.html)
- [RSocket Java 1.1.5 — RejectedException](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/exceptions/RejectedException.html)
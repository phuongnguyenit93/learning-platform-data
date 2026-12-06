# Trade-Offs Between Connection Sharing and Traffic Group Isolation

RSocket supports multiplexing multiple interactions over a single connection. A client can use one TCP or WebSocket connection to send request-responses, open request-streams, and run request-channels concurrently. Sharing reduces sockets, handshakes, and management overhead; however, streams still share bandwidth, the TCP congestion window, socket buffers, the event loop, and the connection's failure domain. When one high-volume or slow traffic group consumes resources, latency-sensitive requests on the same connection can suffer.

Separating connections by traffic group establishes stronger isolation boundaries: for example, one pool for fast interactive requests, one pool for streams/bulk transfers, and one pool for control channels. In return, the application must manage more connections, handshakes, keepalives, pool capacities, and connections across more backends. Neither "one connection for everything" nor "one connection per route" fits every system. Group interactions with matching latency, security, codec, and lifecycle requirements, then measure real loads to decide the degree of separation.

## 1. How Multiplexing Works in RSocket

Once two peers establish an RSocket connection, many streams can coexist over that connection. Each interaction is identified by a stream ID and exchanges protocol frames. Rather than opening a separate socket per request, frames from multiple streams travel over the same transport connection.

For example, a single connection can concurrently serve:

- Request-response reading device status.
- Request-stream tracking continuous telemetry.
- Request-channel sending commands and receiving bidirectional replies.
- Fire-and-forget sending a best-effort event.

```mermaid
flowchart TB
    subgraph Client
        A[Status request]
        B[Telemetry stream]
        C[Control channel]
        D[Telemetry publish]
    end
    A --> M[Multiplexed RSocket connection]
    B --> M
    C --> M
    D --> M
    M --> T[TCP or WebSocket transport]
    T --> S[One selected server instance]
```

Multiplexing saves connections and lets multiple interactions progress concurrently at the protocol layer. It does not create a dedicated physical link for each stream. Frames still traverse the same socket and are subject to shared-resource contention.

## 2. Benefits of Sharing a Connection

Sharing connections is typically suitable when interactions share operational requirements:

- Reduces TCP sockets, file descriptors, and kernel resources.
- Reduces TCP/TLS handshakes and RSocket SETUPs.
- Reuses authenticated connections with initialized codec/metadata conventions.
- Cuts keepalive and lifecycle management overhead.
- Multiplexes many small requests without opening a socket per request.
- Reduces endpoint connections that load balancers and servers must manage.
- Keeps interactions under the same service identity on a connection with a clear lifecycle.

For example, a Realtime Gateway calling a Device Service with many small request-response calls inside the same trust boundary. A reused requester can serve multiple routes without creating a new socket for each request.

Connection sharing also simplifies connection pooling: instead of maintaining many small pools, the application can manage one pool per remote service and security identity. However, a single pool helps only when workloads are relatively uniform and no single stream can monopolize shared resources.

## 3. Costs and Risks of Shared Connections

Streams share resources across multiple layers:

| Shared resource | Potential impact |
|---|---|
| TCP congestion window and network path | Packet loss or congestion can slow transmission for every stream on the connection |
| TCP send/receive buffers | Large data bursts can increase queueing and wait times |
| Sockets and file descriptors | Connection failure or closure affects all streams on it |
| Netty channel/event loop | Heavy callbacks or processing can delay other channels/streams |
| Outbound queues and application buffers | Fast producers can build backlogs and raise memory usage |
| Selected backend instance | Every stream on the connection typically hits the same instance |
| Connection-scoped security/setup | Requests may share the established identity and setup configuration |

Stream-level RSocket flow control lets a consumer pace demand for that stream. Still, `REQUEST_N` is not a connection-level QoS scheduler and does not guarantee priority streams send ahead of bulk streams. Streams still compete for bandwidth, buffers, and CPU. With TCP and WebSocket over TCP, packet loss forces the byte stream to recover in order; TCP head-of-line blocking can affect all multiplexed streams on the same socket.

A large payload does not necessarily block every stream logically, since the protocol and implementation can interleave frames/fragments in their own way. Yet it can still consume bandwidth, buffers, and processing time; never assume multiplexing automatically prioritizes small payloads.

## 4. When Should Traffic Groups Be Separated?

Consider separate connections or pools when clear differences exist across one or more criteria:

- **Latency:** interactive requests need quick responses, while bulk streams can occupy bandwidth for long periods.
- **Throughput:** file transfers or historical replay streams have high data rates and sizes.
- **Reliability:** control traffic must stay operational when telemetry/bulk traffic errors or overloads.
- **Security:** groups use distinct service identities, credentials, or setup authentication.
- **Codec/metadata:** peers need differing `dataMimeType`, `metadataMimeType`, or metadata conventions.
- **Lifecycle:** telemetry streams are long-lived, while interactive requests are short-lived.
- **Capacity:** load groups have separate quotas, connection caps, or backends.
- **Failure domain:** a saturated pool or closed connection should not take down all traffic types.

For example, a Gateway can divide traffic into:

| Group | Common interaction | Goal |
|---|---|---|
| Interactive | Request-response | Low latency, short deadlines |
| Realtime control | Request-channel | Bidirectional, bounded session counts, priority command handling |
| Telemetry | Request-stream or fire-and-forget | Steady throughput, backpressure, and quotas |
| Bulk transfer/replay | Batched request-stream | Avoid consuming interactive traffic capacity |

Not every row needs its own connection pool. If load is low and security/lifecycle boundaries do not differ, sharing works. Start with few groups, then split when metrics prove contention or clear security boundaries demand it.

## 5. Shared Connections Do Not Always Imply Shared Identity

RSocket SETUP can carry authentication metadata and connection-level settings. If the server authenticates a principal during SETUP and binds that security context to the connection, every multiplexed request on that connection may run under that identity.

Therefore:

- A connection set up with a service identity suits requests acting on behalf of that service.
- Do not share a connection-scoped user identity across multiple end users if the server relies on the SETUP principal to authorize per-request access.
- If a gateway acts for many users, use request-level authentication metadata following Spring Security RSocket patterns, or separate connections per identity.
- When credentials, trust boundaries, or policies differ, separate connections make boundaries easier to reason about and audit.

Request-level authentication can allow sharing a transport connection among multiple callers, provided you verify the server truly authenticates each request and does not inadvertently inherit SETUP identity. Client-asserted `tenantId` or `userId` metadata does not replace authentication.

## 6. Setup Configuration and MIME Types Are Also Grouping Criteria

An RSocket connection establishes defaults for data and metadata MIME types, setup metadata, and session parameters. If two traffic groups require incompatible contracts, do not assume one requester can freely switch connection settings per request.

Examples:

- Interactive traffic uses JSON DTOs and Composite Metadata.
- Bulk transfer uses binary payloads with metadata containing transfer/chunk information.
- One service identity uses dedicated setup authentication for the control plane.
- Another connection uses an identity dedicated to telemetry publishing.

When requirements diverge at setup level, maintain separate connections/pools or design a unified contract with clear envelopes and codecs. Never swap `dataMimeType` or `metadataMimeType` arbitrarily across requests on the same connection.

## 7. Stream-Level Backpressure and Connection-Level Limits

RSocket request-stream/request-channel uses demand to regulate payload counts. Consumers request more when ready; producers must not emit beyond demand per Reactive Streams semantics. This prevents a slow stream from forcing a producer to push unbounded data into a consumer.

However, stream-level flow control does not impose a global cap on the connection. One connection can carry hundreds of streams, each holding valid demand. Total payloads, buffers, and generated work can still exceed process capacity.

Combine limits across scopes:

| Scope | Mechanism |
|---|---|
| Per stream | Request-N, bounded buffers, cancellation |
| Per connection | Max active streams, total in-flight requests, outbound queue cap |
| Per traffic class | Concurrency limits, rate limits, pool sizes, deadlines |
| Per caller/tenant | Quotas, admission control, and fairness |
| Process-wide | Worker pools, memory budgets, connection caps, CPU budgets |
| Dependencies | Database pools, HTTP pools, bulkheads, and timeouts |

To prioritize traffic, enforce scheduler/queue/admission policies at the application layer or separate connections. Never treat `REQUEST_N` as cross-stream prioritization or a byte limit.

## 8. Grouping by Traffic Class

A practical design defines a small, stable set of traffic classes:

```java
public enum TrafficClass {
    INTERACTIVE,
    CONTROL,
    TELEMETRY,
    BULK
}
```

Each class should specify:

- Allowed routes.
- Allowed interaction models.
- Default timeouts/deadlines.
- Concurrency and rate limits.
- Payload/buffer limits.
- Min/max connection pool sizes.
- Retry and reconnect policies.
- Security identity and codec profile.

Do not let callers self-select classes via metadata unchecked. The server/gateway must map configured routes and policies to traffic classes. If every request can claim `INTERACTIVE`, classification loses all value.

## 9. Defining Keys for Connection Pools

A pool must distinguish connections that are not interchangeable. A key can include:

```java
public record ConnectionKey(
    String serviceId,
    String endpointId,
    String transport,
    String securityProfile,
    String codecProfile,
    TrafficClass trafficClass
) {}
```

Not every system needs all fields. `endpointId` can be a selected instance ID or a service target if load balancing happens at the network layer. `securityProfile` represents the connection's identity/trust policy; never put raw tokens into keys or logs. `codecProfile` distinguishes data/metadata MIME types and strategies. `trafficClass` separates pools needing isolation.

If authentication is per-request and codecs/setup match, multiple user requests can share a service-identity connection. If authentication binds to SETUP, the connection key must reflect the principal/security profile so callers never mix.

## 10. Managing Shared and Separated Pools

A connection pool is an application-managed abstraction; `RSocketRequester` does not automatically decide that every workload gets its own pool. Pools can hold requesters/sockets keyed by target and hand active connections to callers.

Example configuration by traffic class:

```yaml
app:
  rsocket:
    pools:
      interactive:
        max-connections-per-instance: 2
        max-in-flight: 200
        connect-timeout: 2s
      control:
        max-connections-per-instance: 2
        max-channels: 100
        connect-timeout: 2s
      telemetry:
        max-connections-per-instance: 2
        max-streams: 300
        max-buffered-events: 512
      bulk:
        max-connections-per-instance: 1
        max-in-flight: 4
        max-buffered-bytes: 16777216
```

These numbers only illustrate config structure. Size them via benchmarks, server capacity, file-descriptor limits, memory, and replica counts. Never copy sample numbers straight into production without measuring.

A pool manager should handle:

1. Selecting the pool by `ConnectionKey`.
2. Reusing active connections.
3. Capping connections and active interactions.
4. Preventing duplicate connection storms when concurrent requests arrive.
5. Tracking `onClose`/lifecycle and evicting disposed requesters.
6. Reconnecting with backoff/jitter and retrying only safe operations.
7. Draining old connections when endpoints or settings change.
8. Disposing connections and schedulers on application shutdown.

## 11. Choosing Separation Granularity: One Pool, Several Pools, or Many Pools

| Design | Advantages | Costs/risks | When to use |
|---|---|---|---|
| One shared connection | Fewest sockets, fewest handshakes, simple management | Shared contention and failure domain | Small workloads with shared identity/codec/lifecycle |
| One pool per service/identity | Reuses connections while capping capacity | Traffic classes still share resources | Many similar requests to the same service |
| One pool per traffic class | Socket-level isolation for bulk/interactive/control | More connections, handshakes, and configuration | Divergent latency/throughput or isolation needs |
| Dedicated pools per tenant | Isolates quotas and identities | Pool count grows fast, more idle connections | Large/special tenants with strict isolation requirements |
| Dedicated instances or networks | Stronger failure/capacity isolation | High infrastructure and operational cost | Critical workloads or compliance mandates |

Do not create a dedicated pool per route if routes share characteristics. Pool counts should reflect genuinely distinct policy groups, not API endpoint counts.

## 12. How Shared Connections Affect Load Balancing

Layer-4 TCP load balancers usually pick a backend when establishing the connection. Multiplexed streams over the same connection typically hit the same instance. If a client shares one connection for interactive and bulk traffic, both groups pin to the same backend.

This leads to several effects:

- One backend may receive fewer connections yet far higher stream/byte rates than peers.
- Adding new instances does not automatically rebalance running streams onto new instances.
- Multi-connection pools let clients spread across backends, at the cost of more sockets and handshakes.
- Traffic-class pools can distribute workloads and limit cross-group blast radius.

Track load by streams, requests, bytes, and processing time rather than connection counts alone. Connection round-robin does not guarantee balanced bytes or CPU when some streams are long-lived and heavier than others.

## 13. Picking a Connection for a New Request

When multiple connections exist, selection should follow traffic-class policies:

- Interactive: prefer healthy connections with low in-flight counts and remaining capacity.
- Control: prefer connections with stable latency, matching identity, and channels under quota.
- Telemetry: distribute streams by stream count/byte rate, avoiding piling all subscriptions onto one socket.
- Bulk: cap concurrent transfers and keep them in a dedicated pool if they can saturate bandwidth for long stretches.

Do not pick connections by stream count alone when streams carry different costs. A lightweight telemetry stream and a historical replay stream both count as one stream yet consume vastly different resources. Moving averages of bytes/sec or in-flight work can help if telemetry is reliable, though avoid over-engineering complex policies before gathering data.

## 14. Preventing Starvation and Protecting Critical Traffic

If bulk transfers continually fill queues, interactive requests may stall in outbound queues or wait on workers despite short deadlines. Ways to mitigate impact:

- Use separate connection pools for bulk and interactive traffic.
- Enforce concurrency caps and byte budgets on bulk traffic.
- Use bounded queues and admission control; reject early when full.
- Bound payload and chunk sizes.
- Use dedicated schedulers/worker pools for bulk blocking work.
- Set separate deadlines and cancel when callers no longer need data.
- Apply per-tenant quotas so one caller cannot exhaust the pool.
- Where strict QoS is needed, isolate service instances, network classes, or infrastructure resources.

Separating connections isolates only partially: two sockets still share NICs, CPU, memory, event-loop groups, and host network paths when inside the same process/host. For strong isolation, consider separating workers, processes, pods, or nodes rather than simply adding sockets.

## 15. Failure Domains and Reconnects

When a shared connection closes, every stream on that connection is disrupted. If traffic groups use separate connections, a transport error in the bulk pool need not drop interactive connections.

However, separating connections increases reconnect volume during rollouts or network flaps. Ensure:

- Backoff with jitter to prevent synchronized client reconnects.
- Connection caps and concurrent handshake limits.
- Clear setup and authentication timeouts.
- Monitoring `onClose` and distinguishing graceful closures from failures.
- Retrying only safe request-response calls or commands carrying idempotency keys.
- For streams, resuming from business cursors/checkpoints when protocol resume is unavailable.
- For channels, persisting outbox/inbox state and command IDs when bidirectional recovery is needed.

Never assume a new connection equals the prior session. Setup metadata, security identity, MIME types, resume state, and backend endpoints may differ. Connection managers must rebuild requesters strictly according to the configured key/policy.

## 16. Timeouts, Keepalives, and Connection Lifetimes

Different traffic classes may require different timeouts and lifecycles:

| Property | Interactive | Stream/Control | Bulk |
|---|---|---|---|
| Connect timeout | Short | Short or moderate | Can be longer depending on network |
| Request deadline | Short, per SLO | Per session/lifetime policy | Per chunk/batch or transfer deadline |
| Keepalive | Frequent enough to detect dead links | Tuned for long-lived streams | Avoid keeping idle connections open too long |
| Max in-flight | Moderately high, bounded | Bounded by stream/channel count | Low to cap resource usage |
| Retry | Transient errors and idempotent only | Reconnect + business cursor | Resume transfer from chunk/checkpoint |

Values must align with transport, load balancers, and peers. Overly frequent keepalives add overhead; overly sparse ones slow dead-connection detection. Proxy/load-balancer idle timeouts must be compatible with keepalives and stream behavior.

## 17. Observing the Effect of Separation

Before and after splitting pools, measure the same metric set:

- Request-response p50/p95/p99 by route and traffic class.
- Stream/channel counts and lifetimes.
- Bytes/sec, payload sizes, and outbound queue depth.
- TCP retransmissions, connection resets, and connect latency if exposed by infrastructure.
- Active connections, handshake rate, and file descriptors.
- CPU, heap, direct memory, GC pauses, and event-loop delay.
- Pool utilization, in-flight requests, and admission-control rejections.
- Error rates, timeouts, cancellations, and reconnects by traffic class.

If splitting pools fails to improve interactive latency while significantly raising connection counts, CPU, and memory, you may have too many pools or the bottleneck sits elsewhere. If latency drops once bulk is separated, check whether the gain holds under load and failover scenarios.

## 18. Benchmarking to Decide

Never decide from a single run. Compare at least two topologies:

1. **Shared:** one connection/pool serving all traffic groups.
2. **Separated:** distinct pools for interactive and bulk traffic; optionally control/telemetry if warranted.

Hold server instance counts, payloads, codecs, TLS, network, and workloads constant. Generate a mixed workload combining small latency-sensitive request-response calls, continuous telemetry streams, and bulk transfers/replays. Run steady state as well as bursts, simulated packet loss/network delay, server rollouts, and reconnect storms.

Measure:

- Interactive p95/p99 latency as bulk load increases.
- Bulk throughput and completion times.
- Errors/timeouts and disrupted streams.
- Total connections, handshakes, memory/direct buffers, and CPU.
- Server instance utilization and load skew across instances.
- Recovery time after closing a connection or killing an instance.

A thorough benchmark tests both performance and failure behavior. Measuring only peak throughput without packet loss misses the most important isolation benefit of separate pools.

## 19. Example Client Structure by Traffic Class

Business code should request a client capability while the connection manager selects the corresponding pool:

```java
public interface RSocketClient {
    <T> Mono<T> requestResponse(
        TrafficClass trafficClass,
        String route,
        Object data,
        Class<T> responseType);

    <T> Flux<T> requestStream(
        TrafficClass trafficClass,
        String route,
        Object data,
        Class<T> responseType);
}
```

```java
public Mono<DeviceStatus> status(String deviceId) {
    return rsocketClient.requestResponse(
        TrafficClass.INTERACTIVE,
        "devices.status",
        new DeviceQuery(deviceId),
        DeviceStatus.class);
}

public Flux<TelemetryPoint> replay(String deviceId, String cursor) {
    return rsocketClient.requestStream(
        TrafficClass.BULK,
        "telemetry.replay",
        new ReplayRequest(deviceId, cursor),
        TelemetryPoint.class);
}
```

This is an illustrative abstraction, not a built-in Spring API. The implementation looks up `TrafficClass` policy, selects the pool by `ConnectionKey`, checks capacity, and invokes `RSocketRequester`. Route-to-class mappings should be configured centrally and validated at startup so new routes do not accidentally hit the wrong bulk or interactive pool.

## 20. Common Mistakes

- Using one connection for both interactive and bulk traffic despite different SLOs and loads.
- Opening a dedicated connection per request, driving up handshakes and socket counts.
- Splitting pools per route, causing uncontrolled pool and connection proliferation.
- Assuming one stream's backpressure protects other streams on the same connection.
- Treating `REQUEST_N` as a byte cap or priority mechanism.
- Sharing a connection-scoped identity across multiple end users.
- Sharing a pool across traffic with incompatible codec/setup metadata.
- Separating connections while letting all groups share an unbounded application-layer queue.
- Load-balancing solely by connection count while ignoring stream count, byte rate, and CPU.
- Immediately closing connections when draining an endpoint, breaking active streams.
- Retrying side-effecting commands without idempotency keys.
- Assuming multiple connections guarantee complete network/CPU isolation.
- Skipping benchmarks under mixed loads and failure scenarios.

## 21. Decision and Implementation Workflow

1. Inventory routes, interaction models, latency SLOs, throughput, and lifetimes for each workload.
2. Identify security identities, setup metadata, MIME types, and trust boundaries.
3. Group routes with similar characteristics into a small set of traffic classes.
4. Start with shared connections if there is no evidence of contention or isolation requirements.
5. Enforce stream, in-flight, buffer, payload, and quota limits even when sharing.
6. Split pools when bulk, control, or latency-sensitive workloads need distinct capacity/failure boundaries.
7. Define connection keys across service, endpoint, transport, security/codec profile, and traffic class.
8. Manage connection reuse, health, reconnects, draining, and shutdown across the lifecycle.
9. Collect metrics per traffic class and benchmark shared vs. separated topologies under mixed loads.
10. Escalate isolation to separate processes/pods/networks if socket separation proves insufficient.

## 22. Design Rules

1. Share connections when interactions share identity, codec, lifecycle, and load profile.
2. Remember multiplexing saves sockets yet streams still share TCP congestion, buffers, event loops, and failure domains.
3. Never treat per-stream backpressure as QoS or a connection-wide resource cap.
4. Separate pools for traffic with major differences in latency, throughput, security, or failure tolerance.
5. Keep the number of traffic classes/pools small and grounded in real workloads, not per-route.
6. Keep traffic-class mapping in internal policy; do not trust caller-supplied class labels.
7. Distinguish connection-scoped identity from request-level authentication.
8. Include codec/MIME types and setup metadata in connection reuse criteria.
9. Bound connections, streams, in-flight requests, buffers, byte rates, and handshakes.
10. Benchmark steady state, bursts, packet loss, failovers, and reconnects.
11. Drain streams before disposing connections; use business resume/idempotency for recoverable interactions.
12. If stronger isolation than sockets is required, separate workers, processes, pods, or network resources.

Connection sharing exploits multiplexing and trims overhead, while pool separation bounds contention and failure domains between load groups. Effective design groups traffic by latency, throughput, identity, codec, and lifecycle; applies quotas/backpressure at each layer; and validates via benchmarks. Intentional connection separation provides meaningful isolation without inflating socket counts and operational complexity beyond need.

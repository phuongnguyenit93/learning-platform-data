# Limiting Connections, Streams, Memory, and OS Resources

## Objective

RSocket supports asynchronous, bidirectional, reactive communication over TCP or WebSocket. A single connection can carry many concurrent interactions across request-response, fire-and-forget, request-stream, and request-channel models. Multiplexing reduces the number of sockets needed, but it also allows one connection to carry a massive workload. Limiting only the number of sockets without bounding streams, queues, memory, and downstream work still allows a single client or tenant to exhaust server resources.

When deploying RSocket, establish clear budgets for each layer: physical connections, RSocket interactions, in-flight work, buffered data, and operating system resources. Limits must coordinate with backpressure, tenant authentication, database capacity, and dependent services. The goal is to keep latency within service thresholds, isolate tenants under overload, and let the system reject cleanly before the process or host runs out of resources.

## 1. Distinguishing Connections, Streams, and Concurrency

Several quantities are loosely called "connection count," yet they describe distinct resources:

| Quantity | Meaning | Impacted Resources |
| --- | --- | --- |
| TCP/WebSocket connection | Socket and RSocket session between two peers | File descriptors, baseline memory, connection tables, keepalive |
| Active RSocket stream | A logical interaction multiplexed over a connection | Stream state, buffers, emitters, and interaction lifetime |
| Executing work | Running handlers, DB queries, or service calls | CPU, connection pools, threads, or schedulers |
| Pending queue | Requests received but not yet processed | Heap/direct memory, latency, and cascading load risk |
| Demand of a stream | Number of items the receiver has requested from the publisher | Data volume allowed to emit under backpressure |

One RSocket connection can carry many streams. Therefore, limiting connection count does not automatically limit stream count. Similarly, limiting stream count does not guarantee concurrent database queries stay within connection pool capacity.

Each interaction model has a different resource profile:

- **Request-response** is usually short-lived, though high traffic can still spawn many concurrent handlers and queries.
- **Fire-and-forget** does not wait for a response on the sender side, yet the server must still authenticate, receive, schedule, and process the request. Never treat it as free.
- **Request-stream** can live a long time and emit many items. Limit stream count, lifetime, emission rate, and buffered data.
- **Request-channel** carries data in both directions. Control demand and buffers for both inbound and outbound streams.

`REQUEST_N` is the demand signal of a single stream: it tells how many more items the receiver is ready to accept. This is stream-level backpressure, not a quota on total open streams or executing handlers. A client can still open very many streams, each requesting just one item. The system must enforce separate limits on interaction count and processing concurrency.

## 2. Designing Multi-Layer Quotas

No single threshold fits every deployment. Divide quotas by control points:

1. **At the ingress or transport:** limit accepted connections per instance, connection creation rate, and max frame size. This layer protects sockets, file descriptors, and baseline memory.
2. **At the RSocket session:** count active interactions per connection. Set separate limits for request-response, stream, and channel if load profiles differ.
3. **At the application layer:** limit executing work across the instance and per tenant. This is where tenant identity and service tiers are known.
4. **At each dependency:** limit DB queries, HTTP calls, CPU tasks, and write operations. RSocket quotas do not replace connection pool or downstream service limits.
5. **At queues:** cap item count and total buffered bytes. When a queue is full, reject early or apply a defined load-shedding policy.

Distinguish four quota types:

- **Connection quota:** concurrent sockets for a client, tenant, or entire instance.
- **Concurrency quota:** interactions or tasks running at the same instant.
- **Rate quota:** requests or messages accepted within a time window, typically using a token bucket or sliding window.
- **Buffer quota:** items or bytes held in queues and streams.

Rate limits do not replace concurrency limits. A tenant can send at a moderate rate while opening long-lived streams, steadily increasing live stream count. Conversely, concurrency limits do not stop a tenant from firing short requests at an excessive rate. Choose both when the workload requires it.

### Connection-Level and Stream-Level Quotas

Connection quotas should be checked before or immediately when the server accepts a session. Thresholds can sit at the load balancer, transport server, or an application admission-control layer. Connection-level quotas should include:

- Total connections per instance to protect file descriptors and baseline memory.
- Connections per client identity or tenant so one tenant cannot consume every socket.
- New connection rate limits to avoid reconnect storms when an instance restarts.
- Idle timeout, keepalive, and draining policies during new version deployments.

Stream quotas must be checked when receiving a new interaction. Track active streams per connection, per tenant, and across the instance. When thresholds are exceeded, reject new interactions with a recognizable application error instructing the client to retry with backoff. Never queue over-quota requests unboundedly.

Some RSocket stacks support the protocol's **Lease** mechanism. A responder can grant a requester a number of requests within a time window. Leases are useful for throttling peer request volume in alignment with current capacity. However, Leases do not replace per-tenant quotas, handler concurrency quotas, memory limits, or database limits. Verify whether the client/server libraries in use support and properly enable this mechanism.

Maximum frame or payload size limits must also be configured separately. A stream with few items can still consume large amounts of memory if each payload is huge. Frame size limits block abnormal inputs early, though they do not replace limits on total buffered bytes across a stream's lifetime.

## 3. Ensuring Fairness Across Tenants

When multiple tenants share an RSocket server, a global quota alone does not guarantee fairness. A high-traffic tenant can exhaust all permits before smaller tenants get served. Combine global limits with per-tenant budgets.

A baseline policy may include:

- **Per-tenant connection limit:** prevents one tenant from opening too many sockets.
- **Per-tenant active stream limit:** prevents one tenant from occupying all interaction slots.
- **Per-tenant concurrent work limit:** protects CPU, databases, and dependent services.
- **Per-tenant rate and byte limits:** controls bursts and oversized payloads.
- **Bounded per-tenant queues:** a tenant filling its queue does not stall other tenants behind it.
- **Global budget:** the sum across all tenants must still fit within instance capacity.

Tenant identity must come from trusted authentication results, such as a verified principal or validated metadata. Never use an unverified client-supplied tenant field as a quota key. If a tenant holds multiple connections, its quota must be shared across those connections; quotas counted per socket can be bypassed simply by opening more sockets.

When tenants have different service tiers, quotas can be weighted or allocated by tier. A fair scheduler can pull work round-robin from per-tenant queues according to weights. Set limits on both item count and byte count for every queue. A fair queue without a size bound can still exhaust heap.

Do not hold a concurrency permit only for startup and release it immediately once a stream is created if the goal is to limit concurrently live streams. For long-lived request-stream or request-channel interactions, concurrency permits must remain held until the stream completes, errors, or cancels. If a rate quota is needed, use a separate token bucket and consume tokens at request arrival time.

The example below illustrates a per-tenant concurrency quota for a request-response handler using Reactor:

~~~java
Mono<Reply> handle(TenantId tenantId, Request request) {
    return Mono.defer(() -> {
        TenantQuota quota = quotas.forTenant(tenantId);
        if (!quota.tryAcquire()) {
            return Mono.error(new TenantOverloadedException());
        }

        // defer turns synchronous exceptions in the handler into error signals.
        // doFinally releases the permit on complete, error, or cancel.
        return Mono.defer(() -> applicationService.handle(request))
                .doFinally(signal -> quota.release());
    });
}
~~~

For request-stream or request-channel, apply the same pattern to `Flux` and hold the permit across the entire publisher lifecycle. In production code, the quota manager should enforce both global and per-tenant budgets simultaneously. When acquiring multiple permits, implement reservation with explicit rollback if a step fails; avoid blocking locks or blocking semaphores on the event loop. Test cancellation paths as well so permits do not leak when clients disconnect.

Under overload, responses should be consistent: inform clients that the request was rejected due to quota, whether it is retryable, and an appropriate backoff if applicable. Retries must include jitter and a retry cap. If all clients retry immediately in sync, load can spike even higher right after the server rejects them.

## 4. Managing Heap, Direct Memory, and Buffers

A Java process uses multiple memory regions. Heap stores Java objects; direct memory stores off-heap regions often used for I/O; additionally there are metaspace, code cache, thread stacks, JVM native structures, TLS, and system libraries. Consequently, setting `-Xmx` equal to the container RAM limit can cause the OS to kill the process before the heap is full.

In RSocket applications using Reactor Netty, payloads and network data pass through `ByteBuf` and pooled allocators. Direct buffers reduce copies between heap and native I/O, yet still consume container RAM. Allocators may retain memory chunks for reuse; low heap metrics do not imply low total process memory.

Budget based on total memory:

~~~text
Container RAM
  >= max heap
   + direct/native buffer budget
   + metaspace and code cache
   + sum of thread stacks
   + TLS, native libraries, and runtime structures
   + headroom for OS and load fluctuations
~~~

This is a budgeting model, not an exact prediction formula. Measure components on the actual JDK, Netty version, allocator settings, and container limits being deployed. `-Xmx` caps heap; `-XX:MaxDirectMemorySize` can cap JVM-managed direct buffers. Check the behavior of the Netty version in use and track container RSS or working set.

Memory control principles:

- Limit inbound frame/payload sizes and post-decode message sizes.
- Cap item counts and total bytes of all queues, buffers, and batches.
- Maintain backpressure end-to-end from publisher to consumer; avoid creating unbounded queues.
- Avoid operations like collecting an entire stream into a list, unbounded caches, or unbounded buffers.
- Limit long-lived streams and slow consumers.
- Monitor heap, GC, direct memory, RSS, and buffered bytes per tenant.
- With Netty APIs using reference-counted `ByteBuf`, follow the library's ownership and release rules. Do not hold payloads longer than necessary, and never release a buffer still owned by another layer.

Backpressure only works when preserved through the entire pipeline. If an operator pushes data into an unbounded queue, or a handler ingests items rapidly into an unbounded structure, memory pressure still grows despite protocol `REQUEST_N`. Buffer operators must have maximum sizes and explicit overflow policies: reject, drop per business rules, or terminate the stream.

## 5. Operating System Limits

### File Descriptors and Sockets

On Linux, each TCP socket typically consumes one file descriptor in the process. Inbound RSocket connections, outbound connections to other services, log files, config files, and other open resources share the descriptor budget. Reaching the `nofile` limit prevents the server from accepting new connections or opening required resources.

Check limits on the application process, such as `ulimit -n`, service manager config, or container runtime limits. Thresholds must cover expected peak inbound and outbound sockets plus descriptors for logs, files, and headroom. Monitor open descriptor counts and alert before approaching the cap. Do not size the limit solely by inbound connections if the application opens many outbound connections.

### Ephemeral Ports, TIME_WAIT, and Conntrack

When a client opens an outbound TCP connection, the OS allocates a local ephemeral port for the connection tuple. A client opening too many short-lived connections to the same destination can exhaust available port ranges or leave many sockets in `TIME_WAIT`. Infrastructure NAT, firewalls, and conntrack tables also have separate limits.

RSocket multiplexing and reusing long-lived connections generally reduce outbound sockets compared to opening a connection per request. Monitor outbound connection counts, TCP state distribution, `ip_local_port_range`, conntrack tables, and connections per destination. Adjust `sysctl` only after measuring bottlenecks and understanding node-wide impacts; do not treat tweaking `TIME_WAIT` as a default fix for a design that creates excessive connections.

### Threads and Stacks

Each Java thread allocates a native stack. Spawning a thread per request or per stream rapidly increases stack memory and scheduling overhead. RSocket and Reactor are built to multiplex many interactions onto a few event loops; stream counts must not map 1:1 to thread counts.

Control thread pools for blocking and CPU-bound tasks. Set thread limits, queue bounds, and rejection policies for every pool. Change `-Xss` only after verifying application stack depth and testing; smaller stacks can trigger `StackOverflowError`, whereas oversized stacks inflate native memory at high thread counts.

### CPU and Container Limits

Containers can be CPU-constrained via quotas or cpusets. Configure the JVM and networking libraries for the CPUs actually allocated to the process, not the host machine's core count. CPU throttling can delay event loops, trigger keepalive timeouts, and spike p99 latency even at constant request rates. Monitor CPU usage, throttling, run queues, and event-loop latency in realistic container environments.

## 6. Event Loops, Schedulers, and Concurrency

Netty event loops process I/O events for many channels. One blocked event loop can stall every channel assigned to it. Never execute synchronous queries, blocking HTTP calls, blocking file I/O, `Thread.sleep()`, or heavy CPU work directly on the event loop.

Offload blocking work to a dedicated scheduler or executor with bounded threads and queues. For CPU-bound work, use a pool sized to allocated CPUs. `boundedElastic` can suit some blocking integrations, yet you must still monitor thread counts, queue depths, and wait times; large queues merely defer overload and increase latency. For critical workloads, consider dedicated executors with explicit budgets and rejection policies.

Do not add event loops or threads merely to treat latency symptoms. First determine whether the event loop is blocked, whether downstreams are slow, whether queues are growing, or whether CPU is throttled. Adding threads can increase context switching, stack memory, and resource contention.

Control concurrency at every tier:

- Active streams per connection and per tenant.
- Executing handlers per instance.
- Concurrent operations against databases, caches, and external services.
- Blocking or CPU-bound tasks in each executor.
- Pending items and bytes in each queue.

Downstream limits are often lower than the RSocket server's ingestion capacity. For instance, if a database only sustains a fixed number of concurrent queries, handlers must enforce concurrency limits before acquiring a DB connection. Limiting only at the database pool allows thousands of streams to wait for connections and occupy memory for long periods.

## 7. Capacity Estimation and Setting Thresholds

Do not pick limits from defaults or core counts alone. Measure the marginal cost of one connection, one stream, and one unit of work on the exact application version and deployment configuration.

Useful relationships for initial sizing:

**Average active streams** can be estimated with Little's Law:

~~~text
active streams ≈ stream start rate per second × average stream lifetime
~~~

For example, continuously created long-lived streams drive up concurrent stream counts even when the creation rate looks modest. For request-stream and request-channel, lifetime is a critical factor; measuring requests/second alone misses resource consumption.

**Safe connection budget** is bounded by the smallest of these budgets:

~~~text
C_safe = min(C_file_descriptor, C_memory, C_transport, C_policy)
~~~

**Safe stream budget** depends on memory for state and buffers, CPU capacity, downstream limits, and latency targets:

~~~text
S_safe = min(S_memory, S_cpu, S_downstream, S_latency)
~~~

This is a problem decomposition, not ready-made numbers. Each component must be determined through measurement and testing. Once theoretical thresholds are known, set operational limits lower to leave headroom for bursts, uneven load across replicas, reconnects, and dependency jitter.

Follow this sizing workflow:

1. Define SLOs for throughput, p95/p99 latency, error rate, and recovery time.
2. Measure low-load baseline: base memory, thread count, file descriptors, event loops, and single-connection cost.
3. Gradually increase connection count while keeping stream count low to measure pure socket cost.
4. Hold connection count steady and increase stream count, lifetime, and payload size to measure stream and buffer costs.
5. Increase handler and downstream concurrency to find the point where queues, throttling, GC, or latency begin rising.
6. Repeat with multiple tenants and skewed load distributions; verify one tenant cannot consume the whole budget.
7. Pick operational limits below saturation with margin for losing a replica and uneven load distribution.

When running across multiple replicas, theoretical aggregate quota equals the sum of instance quotas only when load is relatively balanced and quotas are enforced per instance. If global per-tenant quotas are required across the system, introduce cross-replica coordination or budget partitioning. Otherwise, each replica may grant the full tenant quota and total usage will exceed plans.

## 8. Designing and Running Load Tests

Load tests must simulate long-lived connections and multiplexed streams, not just short request-response calls from one client. Include these scenarios:

- **Ramp-up:** gradually increase clients, connections, and streams to find where degradation begins.
- **Steady state:** hold target load long enough to observe GC, direct memory, pools, and queues after stabilization.
- **Burst:** spike traffic rapidly to test quotas, backpressure, and rejection responses.
- **Long-lived streams:** keep request-stream and request-channel open for long durations, including slow-reading consumers.
- **Connection churn:** continually open and close connections, simulating reconnects after pod or network disruptions.
- **Tenant skew:** one tenant sends heavy load while many small tenants still need service.
- **Payload mix:** use small, large, and realistic size distributions; test frame limits.
- **Failure and cancellation:** cancel streams mid-flight, disconnect clients, slow down or fail downstreams, and verify permits are released.
- **Realistic transport:** test the exact TCP or WebSocket transport, TLS, load balancer, timeouts, and container limits of production.

During tests, collect at least:

| Category | Metrics to Monitor |
| --- | --- |
| Connections | Active connections, new connections/sec, reconnects, rejected connections |
| Streams | Active streams by type and tenant, lifetime, cancelled streams, rejected streams |
| Processing | Throughput, handler concurrency, queue wait, error rate, retries |
| Latency | p50, p95, p99, and downstream processing times |
| Memory | Heap, GC pauses, direct/native memory, RSS, buffered bytes |
| OS | File descriptors, threads, socket states, ephemeral ports, and conntrack |
| Reactor/Netty | Event-loop pending tasks, event-loop blocked time, allocator and buffer metrics |
| Container | CPU usage, CPU throttling, memory working set, and restarts/OOMs |

A test passes when target load sustains within SLOs, memory and descriptors remain stable, queues do not grow continuously, event loops are not blocked for extended periods, and quotas reject within intended scope. When one tenant exceeds its budget, remaining tenants must still meet committed service levels. After a burst, the system must return to steady state without restarting.

Also test losing one replica. Load shifting onto remaining replicas can hit per-instance quotas sooner than expected. Verify reconnect storms, long-lived connection redistribution, and load balancer behavior during server drains or restarts.

## 9. Pre-Production Checklist

- [ ] Global instance-level and per-tenant/client connection limits exist.
- [ ] Active stream limits exist per connection, tenant, and instance.
- [ ] Concurrency quotas exist for handlers and each dependent service.
- [ ] Rate quotas and queue byte/item limits exist.
- [ ] Tenants are identified from authenticated identity; quotas are shared across connections of the same tenant.
- [ ] Permits are released on complete, error, and cancel.
- [ ] Backpressure is preserved end-to-end; no unbounded buffers or queues exist.
- [ ] Heap, direct/native memory, and RSS budgets fit container limits.
- [ ] Frame/payload limits exist and large payloads are tested.
- [ ] File descriptors, ephemeral ports, conntrack, and threads have adequate headroom.
- [ ] Event loops perform no blocking or heavy CPU work.
- [ ] Metrics, dashboards, and alerts cover connections, streams, memory, queues, event loops, and OS.
- [ ] Load tests cover long-lived streams, tenant skew, bursts, reconnects, cancellations, and slow downstreams.
- [ ] Clients use backoff and jitter when rejected; retries do not trigger retry storms.
- [ ] Thresholds are verified under replica loss and skewed load distribution.

## Conclusion

RSocket multiplexing makes connections efficient, yet it does not eliminate memory, CPU, database, or operating system limits. Stable operations require separate quotas for sockets, streams, concurrent work, rates, and buffers, alongside fair per-tenant budgets. Final thresholds must come from measurements in the actual deployment environment and be validated through load tests covering both sustained traffic and overload conditions.

# Managing Connection Counts and Per-Server Stream Limits

RSocket multiplexes multiple interactions over a single connection. A client can open a long-lived TCP or WebSocket connection and run many request-response, fire-and-forget, request-stream, and request-channel interactions over that connection. Therefore, connection count does not fully reflect server load: two nodes each holding 100 connections can bear very different loads if one node is processing 200 streams while the other is processing 5,000 streams.

For stable load balancing, the system must separately manage accepted connection counts, active interaction counts, and stream creation rates. This lesson explains how to set per-connection and per-server limits, combine admission control with RSocket Lease, distribute connections through a load balancer, and operate when a server is overloaded or needs to drain for deployment.

## 1. Connection and Stream Are Two Different Load Units

A connection is the transport channel between client and server, usually long-lived. A stream is an RSocket interaction multiplexed inside that connection. Each stream has its own stream ID; frames from multiple streams can interleave on the same transport.

```mermaid
flowchart TD
    C[Client] --> LB[Load balancer]
    LB --> S1[Server A]
    LB --> S2[Server B]
    subgraph A[Connection to Server A]
        S1 --> A1[Stream 1: request-response]
        S1 --> A2[Stream 3: request-stream]
        S1 --> A3[Stream 5: request-channel]
    end
    subgraph B[Connection to Server B]
        S2 --> B1[Stream 1: fire-and-forget]
        S2 --> B2[Stream 3: request-stream]
    end
```

A connection may have no streams for a period while still holding a socket, session context, buffers, and keepalives. Conversely, a connection may carry many long-lived streams and consume substantial CPU, memory, database connections, or broker subscriptions.

Thus, track at least three quantities:

- **Active connections:** number of accepted connections not yet closed.
- **Active streams/interactions:** number of interactions running at a given point in time.
- **Stream start rate:** number of new interactions opened per unit of time.

Connection limits protect transport and session resources. Stream limits protect application processing capacity. Stream start rate limits protect the system from bursts and request storms.

## 2. How RSocket Multiplexing Affects Load Balancing

A TCP or WebSocket load balancer typically chooses a backend when the connection is established. Once a connection is routed to a node, RSocket streams on that connection continue passing through the same connection and node. A transport-layer load balancer does not automatically distribute individual streams to other backends.

This leads to several consequences:

- A client opening one connection can send thousands of streams to a single server.
- Connection-based round-robin does not guarantee balance in stream count or processing cost.
- Long-lived connections make initial distribution decisions persist for a long time.
- A node can become overloaded due to a few connections carrying long streams or large payloads, even when total connection count is low.

If application-level request distribution is needed, the client can maintain a pool of multiple connections across nodes and select a connection per interaction. This preserves multiplexing within each connection while creating opportunities to spread load. Cap the pool size to avoid creating too many sockets and handshakes.

## 3. Determining the Connection Budget per Server

There is no single maximum connection count suitable for every server. The budget depends on:

- Baseline memory and average memory per connection/session.
- Number of file descriptors/sockets the OS allows the process to open.
- Overhead of TLS, transport buffers, keepalives, and metadata/session contexts.
- Average stream count per connection and stream lifetime.
- Limits on CPU, event loops, database pools, broker consumers, and dependent services.
- Required headroom when another node in the cluster goes down.

You can estimate an upper bound from multiple constraints and take the minimum value:

\[
C_{max} \leq \min\left(\frac{M_{budget}}{M_{connection}},\; FD_{available},\; C_{tested}\right)
\]

Where `M_budget` is the memory allocated for connections, `M_connection` is measured memory consumption per connection, `FD_available` is the remaining usable socket/file descriptors, and `C_tested` is the load-tested connection count that meets SLAs. This is only an initial budgeting method; measure in a production-like environment and reserve headroom for spikes, reconnects, and rolling deployments.

Never treat the OS theoretical maximum as the operational limit. The server needs resources for request processing, GC, buffers, and background tasks.

## 4. Where Should Connections Be Limited?

Apply multiple layers of control because each layer protects a different scope:

| Location | Goal | Implementation |
|---|---|---|
| Load balancer/API gateway | Prevent a single backend from receiving too many new connections. | Per-target connection cap, health checks, slow start, and connection draining. |
| Transport/server acceptor | Cap accepted connections or accepted setups on the server. | Track connection lifecycle and reject setup when out of capacity. |
| Application session registry | Limit sessions per principal, tenant, or client type. | Post-authentication admission control and identity-based quotas. |
| Client connection pool | Prevent one client from opening too many sockets to the same backend. | Pool size, idle timeout, reconnect backoff, and connection reuse. |

Limiting at the load balancer protects the node before the application creates sessions. Limiting at the server covers traffic arriving via other paths or cases where the gateway lacks context. Limiting per principal prevents a single tenant from exhausting server capacity.

## 5. Admission Control on SETUP

An RSocket connection begins with `SETUP`. The server can verify capacity and access policies before accepting the session. If the server has reached its connection limit, it should reject setup cleanly rather than accepting more connections and running out of memory or threads.

An admission flow typically includes:

1. Transport accepts a new socket.
2. Server receives the `SETUP` frame and reads required metadata.
3. Authenticate principal and determine tenant/client class.
4. Check server-wide connection limits and per-principal/tenant limits.
5. If capacity remains, acquire a connection permit and create the session context.
6. When the connection closes, release the permit exactly once.
7. If capacity is exhausted, reject setup with an appropriate connection-level error, typically `REJECTED_SETUP`.

`REJECTED_SETUP` indicates the server refused connection establishment—for instance, because the server is busy. Clients can retry later using backoff and jitter; do not retry continuously, as that further overloads the node.

Connection counting must be safe under concurrent `SETUP` arrivals. A simple approach uses an atomic counter with compare-and-set or a semaphore. Never use separate `if (active < max) active++` steps because multiple threads can simultaneously see an available slot and exceed the limit.

## 6. Managing Connection Permit Lifecycle

Each accepted connection must own one permit. The permit must be released when the connection closes, when setup fails after acquiring a permit, or when acceptance is canceled. Release operations should be idempotent so multiple termination paths never decrement the counter more than once.

Example of a transport-independent capacity gate:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

final class ConnectionGate {
    private final int limit;
    private final AtomicInteger active = new AtomicInteger();

    ConnectionGate(int limit) {
        if (limit < 1) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    ConnectionPermit tryAcquire() {
        for (;;) {
            int current = active.get();
            if (current >= limit) return null;
            if (active.compareAndSet(current, current + 1)) {
                return new ConnectionPermit(active);
            }
        }
    }

    int activeConnections() {
        return active.get();
    }
}

final class ConnectionPermit implements AutoCloseable {
    private final AtomicInteger active;
    private final AtomicBoolean released = new AtomicBoolean();

    ConnectionPermit(AtomicInteger active) {
        this.active = active;
    }

    @Override
    public void close() {
        if (released.compareAndSet(false, true)) {
            active.decrementAndGet();
        }
    }
}
```

`ConnectionGate` only manages the budget inside a single JVM. The application's `SocketAcceptor` or transport lifecycle adapter must call `tryAcquire()` when accepting a connection and tie `permit.close()` to the actual connection close event. If setup is rejected or canceled before completion, release the permit immediately. Do not tie permit retention solely to the return of a `@ConnectMapping` handler, since the connection can live long after setup completes.

In a multi-node cluster, each instance has its own gate to protect itself. If a cluster-wide total quota for a tenant is required, use a shared counter or partitioned quota; per-JVM counters do not enforce a global limit.

## 7. Limiting Concurrent Streams per Connection

A client can open many streams over the same connection. If each stream creates subscriptions, buffers, database queries, or background tasks, the server must limit active interactions on that connection.

RSocket multiplexing does not mean the server must accept unlimited streams. However, the protocol does not provide a generic `max-concurrent-streams-per-connection` field in `SETUP` for peers to automatically negotiate a number like HTTP/2 settings. Applications must implement admission control at the server/handler layer or use leases for request-initiation policies.

Distinguish:

- **Active stream limit:** number of concurrent streams running on one connection.
- **Request rate limit:** number of new requests opened within a time window.
- **Payload/item limit:** number of payloads or bytes processed within a stream.
- **Connection limit:** number of active transports/sessions.

A long-lived request-stream counts as only one active stream, yet can keep consuming resources for many minutes. A short request-response also occupies a slot while processing. Units must be consistent across the policy.

## 8. Using a Semaphore to Limit Active Streams

A limiter can use a `Semaphore` to hold a permit from subscription start until publisher termination. `doFinally` runs on complete, error, or cancel, making it suitable for releasing permits.

```java
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

final class StreamLimiter {
    private final Semaphore permits;

    StreamLimiter(int maxActiveStreams) {
        if (maxActiveStreams < 1) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.permits = new Semaphore(maxActiveStreams);
    }

    <T> Mono<T> withPermit(Supplier<Mono<T>> work) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new StreamLimitExceededException());
            }
            return Mono.defer(work).doFinally(signal -> permits.release());
        });
    }

    <T> Flux<T> withStreamPermit(Supplier<Flux<T>> work) {
        return Flux.defer(() -> {
            if (!permits.tryAcquire()) {
                return Flux.error(new StreamLimitExceededException());
            }
            return Flux.defer(work).doFinally(signal -> permits.release());
        });
    }
}
```

`StreamLimitExceededException` is an application exception. The RSocket adapter can map overload to an appropriate request-level error, typically `REJECTED`, or to a contract-defined application error code. Never turn an overload error into a fake success response.

The scope of the limiter depends on where the instance is created:

- Creating one `StreamLimiter` inside each `ConnectionContext` scopes the limit to that connection.
- Using a singleton `StreamLimiter` creates a server-wide limit shared across connections.
- Using a per-principal/tenant registry gives each key its own budget; remove entries when principals expire or go inactive so the registry does not grow unboundedly.

Example handler using an application-managed context:

```java
@MessageMapping("orders.watch")
Flux<OrderEvent> watch(OrderWatch query, ConnectionContext connection) {
    return connection.streamLimiter().withStreamPermit(
        () -> orderService.watch(query)
    );
}
```

`ConnectionContext` in this example is an application type created when the connection is accepted and attached to the connection via a `SocketAcceptor`, interceptor, or custom argument resolver. Spring does not automatically provide a parameter named `ConnectionContext`; the application must map the current request to the authenticated context of the right connection.

For request-response, the permit is held until the `Mono` completes or errors. For request-stream/request-channel, the permit is held for the entire `Flux` lifecycle, including when the subscriber cancels. For fire-and-forget, the permit should be held until business processing finishes, not merely until the server receives the frame.

## 9. Limits by Connection, Tenant, and Server-Wide

A single server-wide semaphore alone can allow one client to consume all capacity. Only having a per-connection limiter lets a tenant open multiple connections to multiply slots. In practice, hierarchical limits are usually needed:

```mermaid
flowchart TD
    R[Incoming request] --> G{Global server capacity?}
    G -- No --> X[Reject overload]
    G -- Yes --> T{Tenant capacity?}
    T -- No --> X
    T -- Yes --> C{Connection capacity?}
    C -- No --> X
    C -- Yes --> P[Process stream]
    P --> F[Release all acquired permits]
```

Common tiers:

- **Global server limit:** protects total CPU, memory, and downstream pools.
- **Tenant/principal limit:** shares capacity fairly across customers.
- **Per-connection limit:** prevents a single socket from opening too many streams.
- **Per-route limit:** protects resource-intensive routes such as exports or report queries.

When acquiring multiple permits, acquire them in a consistent fixed order and release all already-acquired permits if a subsequent step fails. Otherwise, permits can leak or deadlocks can occur from inconsistent acquisition order.

For long-lived streams, consider separate quotas for interactive streams and short requests. A long-lived stream subscription may occupy a slot for a long time with low CPU; heavy compute routes may require tighter concurrency limits.

## 10. RSocket Lease and Stream Limits

RSocket Lease grants the responder control over how many requests a requester is allowed to initiate within a time window. A lease carries a duration (TTL) and a granted request count; the requester may open requests only while holding a valid lease.

Lease is useful for throttling request initiation rates and informing the client how much permission the server grants over an interval. However, lease is not an active stream counter:

- A request-stream consumes one request grant yet can live for a very long time.
- Requests started within a lease window may still be active after the TTL expires.
- Lease does not itself limit TCP/WebSocket connection counts.
- Lease does not replace semaphores or bulkheads protecting processing resources.

If the goal is concurrency limiting, combine Lease with an active stream limiter. If the goal is limiting requests per minute, Lease or a rate limiter may be more appropriate depending on requirements and client/server implementations.

## 11. Client Connection Pool and Connection Distribution

Because load balancers usually choose backends per connection, a client can use a small pool of long-lived connections to spread requests across multiple nodes. Each connection still multiplexes many streams, reducing handshake overhead compared to opening a new socket per request.

A client strategy can include:

1. Discover healthy endpoints from service discovery or a load balancer.
2. Create up to a configurable maximum number of connections per client/host.
3. Select a connection by active stream count, pending request count, or load-aware round-robin.
4. Avoid selecting draining or closed connections.
5. On connection error, reconnect with backoff and jitter; update the pool when node status changes.
6. Cap the client's total connections to avoid creating excessive load on the cluster.

Not every client needs multiple connections. For light workloads, a single connection may suffice. A pool is helpful when a single connection becomes a hotspot or independent streams need distribution across nodes. Pool size must be budgeted against client count, node count, and cluster-wide connection budgets.

## 12. Load Balancers, Sticky Routing, and Connection Resumption

RSocket connection resumption requires the server to locate the prior session and frame buffer when the client sends `RESUME`. If session state lives only in one instance's memory, the resuming connection must return to that instance or nodes must share a compatible session/frame store.

Therefore, when using resume:

- Configure sticky routing by connection/session token if session state is local.
- Or use a shared session/frame state store if the implementation supports and verifies it.
- Set session duration and buffer capacity to match the outage duration you intend to recover.
- If resume is rejected, create a new session and synchronize business state from a checkpoint.

Sticky routing is not always needed for standard RSocket. It matters when subsequent requests or resumes must reach the exact instance holding state. For independent, stateless requests, distributing new connections via least-connections or an equivalent algorithm may suffice.

## 13. Handling Server Limit Exhaustion

When a limit is reached, the server needs explicit behavior rather than letting queues grow without bound:

| Situation | Recommended Behavior |
|---|---|
| Connection cap reached | Reject new `SETUP` with an appropriate error; load balancer stops sending new connections to that node. |
| Active stream cap reached | Reject new requests with `REJECTED` or an application error code; leave running streams unaffected. |
| Tenant quota reached | Reject or throttle that specific tenant; preserve capacity for other tenants. |
| Downstream pool exhausted | Reduce concurrency, time out, or return an overload error; avoid unbounded queuing. |
| Node draining | Stop accepting new setups, let existing streams finish within the grace period, then close remaining connections per policy. |

Clients must distinguish transient overload errors from validation or authorization errors. Only recoverable errors should be retried; use exponential backoff, jitter, and retry limits. A retry storm can re-overload a recovering server.

## 14. Connection Draining and Rolling Deployments

Because RSocket connections are usually long-lived, rolling deployments require a drain process:

1. Mark the node so it no longer receives new connections in service discovery/load balancer.
2. Reject or stop advertising the endpoint to new clients.
3. Keep existing connections open for a grace period.
4. Let short streams complete; for long streams, send an application signal telling clients to reconnect or move to a new checkpoint.
5. Cancel remaining streams when the grace period expires and release sessions/resources.
6. Stop the transport server once connection count drops to an acceptable level.

Do not close sockets immediately at deployment start if running streams must be preserved. Conversely, do not wait forever because a stream could last for hours. Establish a deadline and a policy for streams that cannot finish in time.

## 15. TCP/WebSocket Configuration and Proxy Timeouts

For TCP, the load balancer must support long-lived TCP connections and preserve ordered byte streams. For WebSocket, the reverse proxy must support HTTP Upgrade, keep connections open long-term, and forward the proper RSocket path.

Timeouts across proxies, load balancers, client keepalives, and server lifetimes must be configured compatibly. If the proxy idle timeout is shorter than the keepalive interval, the proxy can drop connections before RSocket notices. Explicitly define:

- TCP connect timeout and handshake timeout.
- WebSocket upgrade timeout and idle timeout.
- RSocket keepalive interval/max lifetime.
- Application request timeout and stream idle timeout.
- Grace period when draining a node.

Do not confuse request timeout with connection timeout. One request can expire while the connection continues serving other streams.

## 16. Observing Connections and Streams per Node

To balance load according to true capacity, collect metrics at both transport and RSocket/application layers:

| Metric Group | Examples |
|---|---|
| Connection | Active, accepted, rejected, closed, connection churn, average lifetime. |
| Stream | Active streams by interaction type, stream start rate, duration, cancel/error/complete. |
| Admission | Counts of connection cap hits, stream cap hits, tenant quota hits, and rejected requests. |
| Resource | CPU, heap, direct memory, file descriptors, event-loop pending tasks. |
| Downstream | Database pool active/pending, broker lag, HTTP connection pool, queue depth. |
| Load balancing | Connection/stream counts per node, request distribution, node draining, and health state. |

Do not look only at connection counts. A node with fewer connections yet many long streams or large payloads can still be a hot node. Active stream count, pending downstream work, and CPU can serve as supplementary signals for distributing new connections.

Avoid using connection IDs, user IDs, or tokens as metric labels because cardinality grows unboundedly. Use node, route, interaction type, and tenant tier; specific identifiers belong in controlled logs.

## 17. Testing Connection and Stream Limits

Testing must cover concurrent load and full lifecycles:

- Open connections up to the exact limit; the next connection setup is rejected.
- Close one connection; the permit is released and a new connection is accepted.
- Concurrent `SETUP` arrivals never exceed the connection cap due to race conditions.
- A connection reaches its stream cap; new streams are rejected while existing streams continue.
- Stream complete, error, and cancel each return the permit exactly once.
- A tenant cannot exceed its quota by opening multiple connections if the policy is tenant-wide.
- Expired leases prevent new requests without mistakenly canceling running streams.
- Client pool distributes new connections across nodes according to the chosen strategy.
- Draining nodes refuse new connections while existing streams are processed within the grace period.
- Resume routes back to the right node or works via shared state as configured.
- Proxy idle timeouts do not sever connections with valid keepalives.
- Load tests verify SLAs when a node goes down and traffic redistributes.

For semaphores, test complete, error, and cancel separately with `StepVerifier` and check remaining permit counts. For connection gates, use multithreaded tests to confirm active count never exceeds the limit. For load balancers, run multi-node integration tests rather than inferring behavior from unit tests.

## 18. Common Mistakes

**Balancing solely by connection count.** Each connection can hold vastly different stream counts and costs. Track active streams and downstream load.

**Opening one connection per request.** This raises handshake, socket, and TLS overhead. Reuse connections and multiplex streams.

**Assuming the load balancer distributes individual streams.** TCP/WebSocket load balancers typically select backends per connection; streams on the same connection stay on that node.

**Assuming RSocket automatically caps active streams to a single global config number.** You need application/server admission control or lease-based request admission.

**Using Lease like a semaphore.** Lease limits requests started within a TTL, not concurrently active streams.

**Limiting only per connection.** A tenant can open multiple connections to multiply its quota. Combine global, tenant, per-connection, and per-route limits.

**Failing to release permits on cancel/error.** Use `doFinally` or equivalent resource lifecycles and make releases idempotent.

**Using local counters as cluster-wide quotas.** Each instance has its own counter; use a shared store or intentional quota partitioning for cluster-wide limits.

**Not draining connections on deploy.** Long-lived connections can pin sessions and streams on a terminating node. Use health states, grace periods, and reconnect policies.

## 19. Key Takeaways

- Connection is transport/session; stream is an interaction multiplexed inside the connection. Both metrics need separate limits.
- TCP/WebSocket load balancers typically distribute connections, not individual streams on those connections.
- Budget connections based on memory, socket/file descriptors, TLS/session cost, and load test results; always leave headroom.
- Admission control on `SETUP` can reject new connections with `REJECTED_SETUP` when the server is out of capacity.
- Use per-connection permits and tie release to actual connection closure lifecycles.
- Cap active streams with semaphores/admission control; hold permits until complete, error, or cancel.
- Combine global, tenant/principal, connection, and route limits to stop one client from exhausting resources.
- RSocket Lease caps requests initiated within a TTL and does not replace active stream concurrency limits.
- Client pools can spread streams across multiple connections/nodes, but total socket counts must be capped.
- Resume requires sticky routing or shared session/frame state if sessions reside on a single instance.
- Drain nodes with a grace period, stop accepting new connections, and let existing streams complete or reconnect from checkpoints.
- Observe active connections, active streams, start rates, resource pressure, and downstream queues per node.

# Combining leasing with concurrency limits and load control

RSocket leasing helps a peer control how many new requests the other peer is allowed to initiate over a period of time. This mechanism is useful when a server serves many realtime clients and needs to throttle incoming work. However, a request quota does not directly cap how many requests run concurrently. A client can open many requests nearly simultaneously and keep them active for a long time; conversely, a modest rate of new requests where each request runs long can still exhaust resources.

Therefore, a system must combine multiple protection layers: leasing to control admission from the peer, concurrency limits to cap actively executing operations, rate limits to control arrival rate, bounded queues to absorb short bursts, and load shedding to reject early when the system can no longer serve. For request-stream and request-channel, flow control via `REQUEST_N` also regulates payload counts within each stream. Each mechanism addresses a distinct kind of pressure.

## 1. What does leasing control?

Leasing is a mechanism for granting request-opening permission in RSocket. When an initiating peer wants the responder to grant leases, that peer enables lease requesting in the `SETUP` frame. The responder can send `LEASE` frames to grant an allowance to the requester.

A `LEASE` frame contains two primary limits:

- **TTL (time to live):** how long the lease remains valid.
- **Number of requests:** the maximum number of new requests the requester is allowed to initiate during the validity period.

The requester may open new requests only within a valid lease. If the quota is exhausted or the TTL expires, the requester must wait for the next valid grant before opening new requests. Optional lease metadata can carry policy or granting context if both sides' applications and libraries support it.

Request-opening interactions include:

- `REQUEST_RESPONSE` — one request, at most one response.
- `REQUEST_FNF` — sends a request without expecting a business response.
- `REQUEST_STREAM` — opens a response stream.
- `REQUEST_CHANNEL` — opens a bidirectional channel.

Each frame that opens an interaction is a new request and consumes one unit of allowance. Once a stream is open, subsequent stream payloads are not new requests. `PAYLOAD`, `REQUEST_N`, `CANCEL`, `KEEPALIVE`, and `METADATA_PUSH` do not consume request-opening quota like `REQUEST_*` frames do.

For example, the server grants a lease with a 10-second TTL and a quota of 40 requests. The client can initiate at most 40 new interactions during that validity window. A request-stream still consumes only one unit when opening the stream, even if the server later emits thousands of payloads according to demand. `REQUEST_N` adds demand to an existing stream without consuming additional lease credits.

```mermaid
sequenceDiagram
    participant C as Requester / Client
    participant S as Responder / Server
    S-->>C: LEASE (TTL=10s, requests=40)
    C->>S: REQUEST_RESPONSE (request 1)
    C->>S: REQUEST_STREAM (request 2, initial N=5)
    S-->>C: PAYLOAD (stream 2, item 1)
    C->>S: REQUEST_N (stream 2, N=5)
    S-->>C: PAYLOAD (stream 2, item 2)
    Note over C,S: Payloads and REQUEST_N do not open new requests
    Note over C: New requests still consume the lease allowance
```

Leasing is an optional mechanism and must be negotiated during session setup. If the session does not enable or implement leasing, do not assume a lease quota is in effect. Exact configuration depends on the RSocket Java and Spring versions in use.

## 2. Why don't lease quotas replace concurrency limits?

A lease quota limits the total number of new requests opened within the TTL. A concurrency limit restricts how many operations remain active at the same moment. These two quantities are different.

Suppose the server grants 100 requests in 10 seconds. The client can send all 100 requests in the very first second. If each request takes 5 seconds, the server may have to handle nearly 100 concurrent operations without the lease quota ever being exceeded. If each request takes 30 seconds, a similar burst can hold resources much longer.

Conversely, a server with a concurrency limit of 20 can still become overloaded if requests arrive faster than they complete. New requests wait in queues, consume memory, or drive up latency. Concurrency limits must go hand in hand with rate limits and bounded queues.

| Mechanism | Controls | Question answered |
|---|---|---|
| RSocket `LEASE` | New requests within TTL | How many more requests is the peer allowed to open? |
| Concurrency limit / bulkhead | Running operations | At most how many jobs is the system processing at once? |
| Rate limiter | Requests per unit time | At what rate are requests arriving? |
| Bounded queue | Waiting requests | How many unstarted jobs can be held? |
| Load shedding | Current load acceptance capacity | When overloaded, which requests must be rejected early? |
| `REQUEST_N` | Payloads emitted on a stream | How many more items can the consumer receive? |

Do not use the lease request count as the limit on concurrent requests. Nor should you treat TCP flow control or `REQUEST_N` as a limit on how many business routes can be initiated.

## 3. Multi-layered admission control model

A new request can pass through the following control steps:

1. **Session and identity check:** the connection is set up, the peer is authenticated, and the route is permitted.
2. **Requester-side lease check:** the client sends a new request only if valid allowance remains.
3. **Business quota/rate-limit check:** apply limits by tenant, user, route, or operation type.
4. **Concurrency check:** start processing only when an appropriate slot is free.
5. **Bounded queue (if permitted):** if slots are temporarily full, queue within time and size bounds.
6. **Execute and release:** when the request completes, errors, or is canceled, release the permit and record metrics.

```mermaid
flowchart TD
    A[New request] --> B{Session and permissions valid?}
    B -- No --> R[Reject]
    B -- Yes --> C{Lease allowance left?}
    C -- No --> Q[Wait for new lease / reject]
    C -- Yes --> D{Rate limit allows?}
    D -- No --> R
    D -- Yes --> E{Concurrency slot free?}
    E -- Yes --> X[Execute request]
    E -- No --> F{Queue space and deadline left?}
    F -- No --> R
    F -- Yes --> W[Bounded queue]
    W --> E
    X --> G[Complete / error / cancel]
    G --> H[Release slot and record metrics]
```

This is a conceptual model. A system may perform some checks on the client, some at a gateway, and the final decision on the server. The server must always protect its own resources; leasing is a cooperative peer-throttling mechanism, not a security boundary for blindly trusting every client.

## 4. Choosing concurrency limits by resource

Concurrency limits should reflect the workload type and constrained dependencies. Every route does not necessarily share the same number.

- **CPU-bound:** cap near CPU capacity and the number of workers that can run effectively in parallel. Setting concurrency too high can cause context switching and increase latency.
- **Database-bound:** cap by connection pool size, query processing capacity, and database load. Never let requests waiting for connections grow unbounded.
- **HTTP downstream:** cap by connection pool, target service quota, and per-call timeout.
- **Memory-bound:** cap how many requests hold large payloads or results in memory.
- **Long-lived stream:** cap active streams separately from short-lived request-response calls, because streams can hold subscriptions and resources for a long time.

Bulkheads can be applied at multiple scopes:

| Scope | Purpose |
|---|---|
| Server-wide | Protect overall CPU, heap, and serving capacity |
| Per route | Prevent a slow route from consuming slots of other routes |
| Per tenant or client | Prevent one customer from monopolizing total system capacity |
| Per dependency | Limit calls to a database or downstream service |
| Per interaction type | Isolate short request-response calls from long-lived streams |

Too low a limit wastes throughput even when resources are idle. Too high a limit increases queueing, memory pressure, and tail latency. Measure real load, set conservative initial thresholds, and tune based on p95/p99 latency, error rate, queue depth, and resource utilization.

## 5. Implementing a non-blocking bulkhead in Reactor

When no concurrency slot remains, the handler should fail fast or place the request into a bounded queue. Never call blocking `Semaphore.acquire()` on an EventLoop because that blocks I/O threads. You can use `tryAcquire()` to check immediately and release the permit when the publisher terminates.

```java
import java.util.concurrent.Semaphore;
import reactor.core.publisher.Mono;

public class InventoryService {
    private final Semaphore permits = new Semaphore(32);

    public Mono<Reservation> reserve(ReserveCommand command) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(new ServiceOverloadedException());
            }

            return Mono.defer(() -> performReservation(command))
                .doFinally(signal -> permits.release());
        });
    }

    private Mono<Reservation> performReservation(ReserveCommand command) {
        // Call reactive repository/client and return Mono.
        return reservationRepository.reserve(command);
    }
}
```

`tryAcquire()` does not wait for a slot. `doFinally` releases the permit when the publisher completes, emits an error, or is canceled. `Mono.defer` ensures acquiring the permit happens upon subscription, not when constructing the `Mono` variable.

This is a simple single-instance example. Across multiple replicas, each instance has its own semaphore; cluster-wide concurrency can reach the per-instance limit multiplied by the replica count. If you need cluster-wide quotas or per-tenant fairness, use a central coordinator or explicit budget allocation. In production, you can use Resilience4j's Reactor bulkhead or your system's standardized limiting mechanism.

A Spring handler can return the overload error so the mapping layer translates it into an appropriate stream error:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import reactor.core.publisher.Mono;

@MessageMapping("inventory.reserve")
public Mono<Reservation> reserve(@Payload ReserveCommand command) {
    return inventoryService.reserve(command);
}
```

Do not catch every overload error and return a fake success response. Clients must distinguish load-based rejection from business outcomes such as out-of-stock.

## 6. Bounded queues and wait timeouts

Queues absorb short bursts when concurrency slots are temporarily exhausted. Yet queues do not create extra processing capacity. If arrival rate continuously exceeds completion rate, the queue grows until full, raising both latency and memory usage.

A safe queue needs:

- **Finite capacity:** cap waiting request count or total queued bytes.
- **Queue timeout:** requests may wait only as long as they remain useful to the business.
- **Deadline:** do not start executing an already expired request.
- **Fairness:** prevent a single tenant or route from occupying the entire queue.
- **Overflow policy:** fail fast, evict stale entries, or persist to a durable queue depending on task type.
- **Cancellation:** if the client cancels while waiting, remove the request from the queue and free state.

Not every request should be queued. A dashboard query may become worthless after a few seconds; a payment command needing durable processing may require a persistent queue and job status rather than holding an open network stream.

When the queue is full, the server can return an overload error with a recognizable code, such as `REJECTED_OVERLOADED`, and suggest a retry delay if policy permits. Do not let clients automatically retry immediately in a loop, as that triggers a retry storm and worsens load.

## 7. Combining leases with a concurrency budget

A server issuing leases should factor in remaining capacity rather than using only a fixed quota. A straightforward policy can rely on:

- Available concurrency slots.
- Current queue depth.
- Recent latency on critical routes.
- Error and timeout rates.
- CPU, heap load, and dependency health.
- Quotas already allocated to other peers/tenants.

For example, the server can issue smaller grants when queues deepen or p99 latency climbs, and larger grants when load is low. Short TTLs keep issued permissions from lingering too long after load conditions shift; long TTLs reduce lease-issuance overhead but make issued allowances slow to adapt to bursts or load changes.

There is no universal grant formula for every application. A conceptual model is:

```text
available = max(0, capacity - active - reserved)
grant = min(perPeerCap, fairShare, available * safetyFactor)
```

Here `active` is the number of running operations, `reserved` is capacity set aside for other work, `fairShare` is the current peer's budget, and `safetyFactor` leaves a safety margin. This is a way of thinking about an admission budget, not a mandatory RSocket protocol algorithm.

Lease quotas and concurrency permits must be managed separately. When the client actually opens a new request, the lease allowance is consumed. When the server starts processing, a concurrency permit is held; the permit is released when processing ends or is canceled. A request that consumed a lease credit yet is later rejected by the server's bulkhead still spent one request-opening credit under the lease.

## 8. Client-side load control

Clients also need to protect themselves. Upon receiving a lease with a large allowance, a client does not necessarily have to spend it all immediately. A client can combine:

1. Tracking lease quota and expiration time.
2. Maintaining a cap on in-flight requests awaiting responses.
3. Bounding requests queued internally waiting to be sent.
4. Prioritizing important requests and dropping requests past their deadline.
5. Consuming allowance only when a request is genuinely ready to be sent.
6. Using the same idempotency key when retrying a business intent that has side effects.

If the client runs out of lease credits, it can wait for a new grant in a bounded queue, return an error to the caller, or use an appropriate fallback. Never hold thousands of requests in memory just waiting for the next lease. If a lease's TTL expires while a request is still waiting, that request must be re-evaluated against the new grant before sending.

When using Spring RSocket, the library can handle receiving leases and rejecting requests exceeding allowance once leasing is configured. The application still needs queuing, concurrency, and retry policies at the business layer. Check the API and configuration of the exact Spring/RSocket Java version you deploy rather than assuming every version enables or observes leases the same way.

## 9. Rate limits, leases, and flow control are distinct layers

These mechanisms are often lumped together as "load limiting," yet their units and scopes differ:

| Mechanism | Unit | Scope |
|---|---|---|
| Leasing | New requests within TTL | Permission to open requests on a connection/peer |
| Token bucket or sliding window | Requests per unit time | Route, user, tenant, or system-wide |
| Concurrency bulkhead | Executing requests | Instance, route, or dependency |
| Queue limit | Waiting requests or held bytes | Internal queue |
| `REQUEST_N` | Payloads in a stream | One request-stream/channel stream |
| TCP flow control | Bytes | TCP connection |

For example, a request-stream consumes only one lease unit when opened. The server can emit hundreds of payloads if the requester granted enough demand via initial N and `REQUEST_N`. Meanwhile, a rate limiter can cap new streams per second, a concurrency bulkhead caps streams being processed, and TCP regulates bytes on the socket.

For realtime systems, apply layers in the right order: admission for new requests, concurrency for running work, flow control for stream payloads, and byte/buffer bounds for memory. Never use a single number to represent all of them.

## 10. Fairness across multiple clients and tenants

If every connection receives the same lease grant, clients can generate total load exceeding server capacity as connection counts grow. For example, 200 clients each granted 50 requests in the same TTL can generate 10,000 new requests in a short window.

To prevent one group of clients from monopolizing resources:

- Set a server-wide cap alongside per-connection limits.
- Allocate budgets by tenant or service tier.
- Set per-peer caps so one client cannot claim the entire allowance.
- Use weighted fair queuing or round-robin across tenants with different priority tiers.
- Reserve capacity for critical routes or operational tasks.
- Track lease grants and actual requests per peer/tenant.

If a tenant sends a burst, you can reduce subsequent grants for that tenant or apply a dedicated rate limit. Avoid a single unpartitioned shared queue when tenants have different SLAs, because one tenant can cause head-of-line blocking for others.

## 11. Retries and overload: avoiding retry storms

When the server rejects due to overload, immediate retries typically make matters worse. Clients must distinguish transient retryable errors from business or unrecoverable errors.

- Use exponential backoff and jitter to spread out retry attempts.
- Cap retry count and total retry duration.
- Honor `Retry-After` or wait-time hints if your application defines a convention for transmitting them.
- Never retry validation, authentication, or authorization errors.
- For commands with side effects, use a stable idempotency key across all retries.
- When lease quota is exhausted, wait for the next valid grant instead of opening requests beyond allowance.
- Once a deadline has passed, stop retrying because the result is no longer useful.

Bounded retry example in Reactor:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<Reservation> reservation = sendReservation(command, idempotencyKey)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(250))
        .maxBackoff(Duration.ofSeconds(3))
        .jitter(0.5)
        .filter(this::isTransientOverloadOrTransportFailure));
```

This snippet illustrates a retry policy; configure the filter so only truly transient errors are retried. Do not unconditionally retry every `RSocketException` or every application error.

## 12. Observing and tuning grants

To know how much lease quota and concurrency limit the system should issue, observe both incoming load and processing capacity.

Recommended metrics:

- Lease grants: grant count, TTL, granted allowance, and consumed allowance.
- Admission: admitted requests, rejections due to exhausted lease, rate limit, or bulkhead.
- Concurrency: running requests by route, tenant, and dependency.
- Queue: depth, wait time, overflow, and requests canceled while waiting.
- Latency: p50, p95, and p99 per route; separate processing time from queue wait time.
- Dependency: connection pool usage, query latency, downstream errors, and timeouts.
- Resource: CPU, heap, GC pauses, network throughput, and active streams.
- Retry: retry count, retry reason, and retry success rate.

Diagnostic signals:

| Symptom | Likely area to inspect |
|---|---|
| Queue grows steadily, concurrency always full | Arrival rate exceeds processing capacity; reduce admission or add verified capacity |
| Low concurrency yet high latency | Slow dependency, network latency, or misconfigured timeouts/retries |
| Low CPU yet requests rejected | Bulkhead may be set too low, or dependency/connection pool is the bottleneck |
| Many requests rejected right after grant | Grant may be too large relative to concurrency budget, or client is bursting |
| One tenant dominates the queue | Per-tenant quota/fairness is needed |
| Retries climb alongside timeouts | Risk of retry storm; add backoff, jitter, and load shedding |

Tune lease TTL, quota, and concurrency based on actual load. Avoid changing multiple thresholds at once because it becomes hard to identify which factor improved or degraded the system.

## 13. Testing coordinated leasing and concurrency

Tests should verify that protection layers work together properly:

1. **Valid lease:** requester opens new requests only within granted quota and TTL.
2. **Quota exhausted:** requester sends no further new requests until a valid grant arrives.
3. **TTL expired:** unused allowance also loses validity.
4. **Concurrency full:** server rejects or queues within configured capacity; never blocks the EventLoop.
5. **Queue full:** requests are rejected per overflow policy; memory does not grow unbounded.
6. **Bursts:** many simultaneous requests do not breach concurrency limits.
7. **Multiple clients:** combined load from multiple leases does not exceed server-wide limits; per-tenant fairness holds.
8. **Long streams:** a request-stream consumes one lease credit when opened; payloads and `REQUEST_N` are not counted as new requests.
9. **Cancellation:** canceled requests release concurrency permits and are removed from queues if not yet running.
10. **Retries:** client uses backoff, jitter, and idempotency; does not trigger a retry storm during server overload.
11. **Dependency failures:** when a database or downstream slows down, grants/admission are adjusted or load shedding engages.

You can use `StepVerifier` to verify publishers, cancellation, and retries at the Reactor layer. Integration tests should run real RSocket clients/servers to verify lease frames, quotas, and stream behavior. Load tests should simulate varying client counts, bursts, request durations, and large stream payloads; a unit test with a few requests does not prove the system handles load.

## 14. Design rules

1. Use leasing to limit new requests by TTL and quota; do not treat it as a concurrency limit.
2. Remember that each interaction opened by `REQUEST_*` consumes one credit; payloads and `REQUEST_N` inside a stream do not open new requests.
3. Bound concurrency by actual resources, optionally split by route, tenant, and dependency.
4. Use rate limiters to control rate, bounded queues to absorb short bursts, and load shedding during overload.
5. Never block the EventLoop while waiting for a concurrency slot or a new lease.
6. Grant leases based on remaining capacity, queues, latency, and fairness across peers.
7. Keep queues finite with explicit timeouts, deadlines, and overflow policies.
8. Retry overload errors with backoff, jitter, caps, and idempotency for side-effecting commands.
9. Distinguish lease admission, `REQUEST_N` flow control, and TCP byte flow control.
10. Load-test with multiple clients and long streams before tuning quotas or concurrency.

Leasing regulates how many new requests a peer may open; concurrency limits protect how many operations are running; rate limits, bounded queues, and load shedding control arrival rate and queued work. When these layers are combined properly, an RSocket system can absorb short bursts, maintain fairness across clients, and protect resources while preserving predictable realtime communication latency.

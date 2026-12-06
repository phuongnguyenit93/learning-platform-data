# Distinguishing request quotas from in-flight stream backpressure

In an RSocket system, both backpressure and request quotas can limit the amount of work entering the system, yet they solve two different problems. Backpressure regulates how many items a subscriber is willing to receive within an active subscription. A quota is a resource-usage authorization policy: how many requests, how many items, or how many bytes a client, tenant, or route is allowed to open, send, or consume within a time period.

Treating both mechanisms as one leads to two common mistakes: assuming a stream with backpressure needs no rate limit, or using a quota as though it automatically controls publisher demand. With Java, Spring Boot, Reactor, and RSocket over TCP/WebSocket, both layers must be designed separately: per-stream flow control and application-level quotas.

## 1. Backpressure regulates subscription demand

Reactive Streams defines the contract between `Publisher`, `Subscriber`, and `Subscription`. After receiving `onSubscribe`, the subscriber requests a number of items via `Subscription.request(n)`. The publisher may only emit `onNext` signals within the requested demand. The subscriber can request more once it has processed data.

In RSocket, stream flow control is carried out through frames requesting a number of payloads, commonly known as `REQUEST_N`. When a stream receiver is slow, it can request more data only when ready to process it. This mechanism coordinates speed between both sides of an active subscription.

```mermaid
sequenceDiagram
    participant C as Subscriber / requester
    participant S as Publisher / responder
    C->>S: REQUEST_STREAM (initial request N = 2)
    S-->>C: PAYLOAD 1
    S-->>C: PAYLOAD 2
    Note over C: Process two items
    C->>S: REQUEST_N (2)
    S-->>C: PAYLOAD 3
    S-->>C: PAYLOAD 4
```

Backpressure answers the question: *how many more items can this subscriber currently receive?* It does not answer the question: *how many times per minute is this client allowed to call the service?* A subscriber can request `Long.MAX_VALUE` and consume at the source's emission speed; in that case, backpressure creates no time-based quota.

## 2. Request quotas are resource-usage policies

A quota defines maximum usage by a scope and a time window or a resource budget. The policy can apply to:

- An authenticated client identity or principal.
- A tenant or organization.
- A route, such as `orders.create` or `telemetry.ingest`.
- A device, account, or resource group.
- A connection or a group of connections belonging to the same client.

Quotas can limit several quantities:

| Quota type | Example | Goal |
| --- | --- | --- |
| Request count | 120 requests in 1 minute per tenant. | Limit the number of interaction initiations. |
| Message/item count | 1,000 payloads in 1 minute on a stream or route. | Limit the number of items sent or processed. |
| Byte quota | 20 MB in 1 minute per client. | Limit bandwidth or data volume. |
| Concurrency quota | At most 10 requests processing simultaneously. | Limit work currently occupying resources. |
| Connection quota | At most 5 active connections for a principal. | Limit socket and session resources. |

A quota answers the question: *how much resource is this subject still permitted to use under policy?* It can be checked before opening a request, before accepting a stream item, or before an expensive operation.

A quota is not a flow-control feature automatically applied by RSocket. It is an application or infrastructure policy that the server must implement and enforce. RSocket provides message-passing and flow-control mechanisms; the application decides who is allowed to send how much and when quotas refresh.

## 3. Comparing quotas and backpressure

| Criterion | Backpressure | Request quota |
| --- | --- | --- |
| Purpose | Synchronize emission and consumption rates. | Allocate and limit resource-usage rights. |
| Scope | One subscription/stream and its corresponding data direction. | Can be per principal, tenant, route, connection, or system-wide. |
| Mechanism | Subscriber requests `n` items; publisher emits according to demand. | Counters, token bucket, sliding window, semaphore, or byte budget. |
| Time | Based on current subscription demand. | Usually tied to time windows, refresh cycles, or concurrency limits. |
| When limit is reached | Publisher temporarily must not emit more items without demand. | Application rejects, delays, throttles, queues, or applies fallback policy. |
| Identity/tenant aware? | Does not inherently understand business identity. | Usually tied directly to authenticated principal, tenant, or API key. |
| Protects cluster-wide quota automatically? | No. | Only when counters/policies are shared or coordinated across instances. |

Both mechanisms can operate simultaneously. For instance, a subscriber requests only 10 items at a time to avoid being overwhelmed, while the subscriber's tenant is allowed to process at most 5,000 events per minute. Backpressure controls the subscriber's receiving pace; the quota controls the tenant's usage budget.

## 4. Distinguishing request-opening quotas from stream-item quotas

Not every quota is counted per payload. You must specify the exact accounting unit in the service contract.

### Request-initiation quota

This quota counts how many times a client starts an RSocket interaction, such as the number of request-response, request-stream, request-channel, or fire-and-forget calls within a time window. A request-stream is counted once upon initiation, even if it emits thousands of payloads afterward.

Request-opening quotas are useful for protecting interaction setup costs, authentication, initial queries, or session allocation. They do not automatically limit the number of items emitted within an already accepted stream.

### Per-stream-item quota

This quota counts each payload or event passing through a stream. For example, a connection may open 10 streams, while each tenant is allowed to process only 1,000 telemetry events per minute. The server must check the quota while the stream is active, typically per item or per batch.

### Byte-based quota

Two payloads can have the same count yet vastly different sizes. If resources are dominated by bandwidth or memory, a byte quota is more suitable than a message-count quota. The application can consistently measure decoded bytes or payload size and cap the maximum size of each payload.

### Concurrency quota

A concurrency quota limits the number of operations running at the same time, such as at most 20 database queries per tenant. It differs from a requests-per-minute quota: if each operation takes only a few milliseconds, 20 slots can serve many requests in a minute; if operations are long-running, fewer requests complete.

## 5. Common quota algorithms

### Fixed window

Fixed window counts usage within a fixed time interval, such as from 10:00 to 10:01. When entering a new window, the counter resets.

The advantage is simplicity and ease of implementation with Redis or a database. The drawback is that bursts can occur at window boundaries: a client can exhaust its quota in the final second of one window and immediately consume the full quota at the start of the next window.

### Sliding window

Sliding window calculates usage over a rolling time period relative to the current moment. It curbs boundary bursts better than fixed window, but requires storing or approximating usage history, so memory and processing overhead can be higher.

### Token bucket

A token bucket holds a finite number of tokens. Tokens are replenished at a configured rate up to maximum capacity. Each request or payload consumes a number of tokens. The bucket allows short bursts when tokens have accumulated while capping the long-term average rate.

For example: a bucket has a capacity of 60 tokens and refills at 1 token per second. A client can send a burst of up to 60 requests if the bucket is full; after the burst, the sustained average rate is 1 request per second.

### Leaky bucket

A leaky bucket queues requests and processes them at a steady pace. This smooths bursts, but requires bounded queues and an overflow policy. If requests cannot wait, immediate rejection may be more suitable than queuing.

### Semaphore for concurrency

A semaphore or bulkhead limits the number of active operations. When slots are exhausted, new requests can wait in a bounded queue or be rejected. Ensure slots are released across completion, error, and cancellation paths.

## 6. Applying quotas to RSocket requests

For request-response, the quota is typically checked before running business logic. If the quota is exhausted, the server can reject the request with an appropriate application error. Clients must distinguish quota errors from network errors so they do not retry immediately.

For request-stream or request-channel, there are at least two distinct checkpoints:

1. **When opening the stream:** a request-count quota or connection quota decides whether the client may start the interaction.
2. **While the stream runs:** an item/byte quota decides whether each subsequent payload is processed.

If the item quota runs out mid-stream, the application must choose a clear behavior: terminate the stream with a quota error, emit a business rejection result and continue, or pause/queue data if policy permits. Do not silently drop important data.

For fire-and-forget, the requester has no business response payload to receive quota notifications per event. If the client needs to know events were rejected, provide a separate acknowledgment or quota-status channel, or use an interaction model with a response.

## 7. Backpressure does not replace quotas in an active stream

Suppose a client opens a request-stream and the subscriber requests only 5 payloads at a time. The server emits according to demand. If the client processes fast, it can continuously request more data and consume millions of payloads in an hour. Backpressure is still working properly because the subscriber is capable of receiving data; yet the tenant's quota policy may already be exceeded.

Conversely, the tenant's quota may have ample room left while the subscriber requests only 1 payload and stops. The server must not unilaterally emit extra payloads beyond demand just because quota remains.

```mermaid
flowchart TD
    A[New request or payload] --> B{Quota still valid?}
    B -- No --> Q[Reject / throttle / terminate per policy]
    B -- Yes --> C{Subscriber has demand?}
    C -- No --> W[Wait for demand; do not emit payload]
    C -- Yes --> D[Allow processing and emit within demand]
    D --> E[Update used quota]
    E --> A
```

The diagram illustrates two independent conditions. Quota grants permission to use resources under policy; demand permits emitting an item at that moment. A payload should be processed/emitted only when both relevant conditions are satisfied.

## 8. Implementing quota checks in Reactor

Quotas should be isolated into a service so algorithms or storage backends can be changed without mixing them into business logic. The example below illustrates checking quota for each event before processing:

```java
import java.security.Principal;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<ProcessedEvent> processEvents(
        Flux<IncomingEvent> events,
        Principal principal) {

    return events.concatMap(event ->
        quotaService.tryConsume(
                principal.getName(),
                "telemetry.ingest",
                event.estimatedBytes())
            .flatMap(decision -> {
                if (!decision.allowed()) {
                    return Mono.error(new QuotaExceededException(
                        decision.retryAfter()
                    ));
                }
                return telemetryService.process(event);
            })
    );
}
```

In this example, `tryConsume` takes the authenticated principal, route, and estimated bytes. `concatMap` checks each event sequentially and invokes the business service only when the quota allows. If the quota is exhausted, the stream terminates with `QuotaExceededException`. This is an illustrative policy; the system can choose to represent rejections as result items so the stream continues if the business contract allows.

`tryConsume` must perform atomic quota updates. If multiple requests check a quota concurrently, a non-atomic read-then-increment operation can allow all requests to exceed the threshold together. You can use transactions, Redis scripts, atomic counters, or a dedicated quota service depending on architecture.

For per-request quotas, place the check at the boundary before invoking the handler. For per-item quotas, place the check inside the stream pipeline. For concurrency quotas, use a semaphore/bulkhead and ensure slots are released on every termination path.

## 9. Combining quotas with Reactor backpressure and concurrency

Reactor provides several throttling tools, each with its own role:

| Tool | Effect | Does not replace |
| --- | --- | --- |
| `request(n)` / demand | Requests the number of items a subscriber is ready to receive. | Quotas per principal or time window. |
| `limitRate(n)` | Adjusts how a subscriber requests upstream data in batches. | Rate limit of N requests/second. |
| `delayElements(duration)` | Creates time-spaced emission pacing in a pipeline. | Shared quota across multiple instances. |
| `flatMap(mapper, concurrency)` | Limits the number of simultaneously active inner publishers. | Request count quota in a time window. |
| `onBackpressureBuffer(capacity)` | Buffers items within capacity when upstream is faster than downstream. | Authorization or quota policies. |
| Token bucket/rate limiter | Limits usage by rate and burst. | Subscriber demand. |
| Semaphore/bulkhead | Limits concurrent work. | Total request limit per day or minute. |

A pipeline can apply multiple layers: quota before accepting a request, concurrency limit during processing, demand to regulate the stream, and a bounded buffer to absorb short bursts. Avoid adding multiple queues across layers without an overall bound, as total queued data may grow larger than expected.

## 10. Distributed quotas and subject identification

In a multi-instance Spring Boot environment, quotas stored in each instance's memory do not create a global limit. If a tenant is granted 100 requests per minute and there are 4 independent instances, each instance can allow 100 requests, pushing total usage to 400.

Implementation options:

- Use a shared store such as Redis with atomic operations and keys with TTL.
- Use database transactions or conditional counters if traffic and latency permit.
- Use an API gateway or central quota service to control multiple services.
- Partition quotas by tenant or principal if scalability is needed and per-shard limits are acceptable.

Quota keys should contain the authenticated identity and policy dimensions, such as `tenantId + route + window`. Never use an unverified `tenantId` or `userId` from the payload as a security key. If keying quotas by client IP, understand the impact of proxies, NAT, and forwarding headers; trust headers only from properly configured trusted proxies.

When the shared quota store fails, decide between fail-open and fail-closed. Fail-open preserves availability but risks exceeding quotas; fail-closed protects resources but may reject valid clients. The decision depends on service sensitivity and requires alerting metrics.

## 11. Handling quota exhaustion

When a quota runs out, the response should inform the client that this is a policy limit and when it can retry if that information is meaningful. You can include `retryAfter` or the quota reset timestamp in the application error payload or response metadata according to your contract.

Selectable behaviors:

| Behavior | When appropriate | Notes |
| --- | --- | --- |
| Reject immediately | Request cannot wait or quota is a hard limit. | Client must not retry immediately. |
| Throttle/delay | Request can be delayed without violating deadlines. | Queue must have bounds and timeout. |
| Queue | Work can be processed later and tolerates latency. | Requires persistence, capacity bounds, and expiration policy. |
| Degrade | Data frequency or granularity can be reduced. | Must be explicit about what data is aggregated or dropped. |
| Terminate stream | Stream item quota is depleted and cannot continue. | Emit a clear error; client opens a new stream after quota recovers if allowed. |

Do not retry without backoff when a quota is exhausted. Many clients retrying immediately upon error can generate a new load spike right when the system is being rate-limited. Use exponential backoff, jitter, and `retryAfter` if provided by the server.

## 12. Observing quotas and backpressure

Quotas and backpressure need separate metrics because they indicate two different types of issues.

Recommended quota metrics:

- Allowed and rejected requests per route/tenant.
- Payloads or bytes consumed in each window.
- Number of quota hits and wait duration until quota recovery.
- Concurrency slots in use and waiting requests.
- Quota store access errors and fail-open/fail-closed counts.

Recommended flow-control metrics:

- Payloads requested and emitted per stream.
- Buffer depth, queued item age, and processing latency.
- Upstream and downstream rates.
- Subscriptions canceled or terminated with errors.

Avoid tagging metrics with user IDs or high-cardinality values. Use normalized route, tenant tier, or client group labels; identifying details can be looked up via security logs with proper access controls.

## 13. Testing quotas and backpressure independently

Tests should prove each mechanism fulfills its specific role:

- When the subscriber requests 2 items, the publisher does not emit a third item before new demand arrives.
- When the subscriber requests unbounded items but the tenant's request quota is exhausted, new requests are still rejected.
- When request quota remains but the subscriber has not requested more, the publisher does not emit beyond demand.
- When the item quota runs out mid-request-stream, termination, throttling, or business-result behavior matches policy.
- Two concurrent requests consuming quota cannot exceed the limit due to a race condition.
- Multiple instances sharing a distributed quota still obey the total allowance.
- Cancellation and errors release semaphore/concurrency slots.
- Byte quotas calculate size according to the chosen convention.
- Clients handle `retryAfter` and backoff without triggering a retry storm.
- When the quota store fails, fail-open/fail-closed behavior matches configuration.

You can use `StepVerifier` to test publisher demand and test `QuotaService` separately with a fake clock to verify time windows. Integration tests with multiple instances or concurrent clients help uncover distributed quota bugs that single unit tests miss.

## 14. Common mistakes

**Treating backpressure as a rate limit.** `request(n)` limits item count based on subscriber demand, not requests per minute. Use a quota or rate limiter for time-based policies.

**Checking quota only when opening a stream.** A stream can live long and emit many payloads. If policy limits items or bytes, check while the stream runs.

**Checking quota only per stream.** Multiple streams from the same principal can exceed the total quota if each stream has its own counter. Choose the right shared scope for the policy.

**Using local counters in multi-instance systems.** Each instance may grant its own quota and cause total usage to exceed the limit. Use shared counters or intentional quota partitioning.

**Confusing concurrency with requests-per-second.** Limiting concurrent operations does not create a time-based quota. Apply the right algorithm for each quantity.

**Using unbounded queues when quota runs out.** This merely delays overload and can exhaust memory. Queues need capacity, timeout, and full-queue policies.

**Retrying immediately upon rejection.** Retry storms amplify load. Respect retry-after, backoff, and jitter.

## 15. Takeaways

- Backpressure regulates subscriber demand within a subscription; quotas limit resource-usage rights according to policy.
- Stream-level RSocket flow control does not automatically enforce quotas by tenant, route, time, or total bytes.
- Distinguish request-opening quotas, stream-item quotas, byte quotas, concurrency quotas, and connection quotas.
- Fixed window, sliding window, token bucket, leaky bucket, and semaphores address different types of limits.
- Request quotas can be checked when opening an interaction; item/byte quotas must be checked within the running stream.
- `request(n)`, `limitRate`, `delayElements`, `flatMap` concurrency, and buffers are distinct throttling tools and do not replace a quota service.
- In multi-instance systems, global quotas require shared counters or deliberate partitioning schemes.
- When a quota is exhausted, define explicit behavior such as reject, throttle, queue, degrade, or terminate stream; clients must back off rather than retry continuously.
- Test quotas and backpressure independently, including race conditions, multiple instances, cancellation, and quota-store failures.

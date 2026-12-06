# Avoiding Multi-Layer Retries and Traffic Amplification During Incidents

Retries help a request survive transient failures, but retrying at multiple layers simultaneously can turn a minor glitch into widespread overload. Browser retries, gateway retries, service retries, and database client retries can multiply call counts several times over. When the system is already slow from resource exhaustion, retry attempts keep occupying connections, threads, CPU, and queues, making it even harder for new requests to succeed.

In the `INTEGRATION_REALTIME_RSOCKET` module, a logical request may traverse browser/WebSocket, RSocket edge, downstream services, and databases or brokers. Therefore, design retries as an end-to-end budget across the request, explicitly designate the layer responsible for retrying, propagate deadlines down through layers, and combine circuit breakers, bulkheads, and load shedding. The goal is recovering from transient failures without amplifying load when dependencies degrade.

## 1. Why Do Multi-Layer Retries Cause Amplification?

Suppose a request traverses four layers: client, gateway, service, and database client. Each layer allows up to three total attempts, including the initial call. If every call from an upper layer triggers the full chain below it, the worst-case number of attempts hitting the database is:

\[
A_{total} = A_{client} \times A_{gateway} \times A_{service} \times A_{database}
\]

With three attempts at each layer:

\[
A_{total} = 3 \times 3 \times 3 \times 3 = 81
\]

A single logical operation can generate up to 81 attempts against the database. In practice, the actual count depends on which layer detects the failure and whether requests proceed further down; the multiplication shows the amplification ceiling when every layer retries the same failure.

```text
Client: 3 attempts
   |
   +-- Gateway: 3 attempts per client call
          |
          +-- Service: 3 attempts per gateway call
                 |
                 +-- DB client: 3 attempts per service call
                        |
                        +-- Up to 81 DB attempts
```

If the request also fans out to multiple dependencies, total load scales further by the branch factor. A service calling four dependencies concurrently and retrying each branch three times can create substantially more work than a single request.

## 2. Retry Storms and Overload Feedback Loops

Retry storms usually unfold as a feedback loop:

1. A dependency slows down or starts returning errors due to exhausted connections, threads, or CPU.
2. Client/gateway/service times out and resends the request.
3. The old request may still be executing; the new request adds duplicate work.
4. Queues, connection pools, and thread pools fill up faster.
5. Higher latency causes multiple layers to time out at the same time.
6. Layers keep retrying, increasing load while processing capacity stays flat.

Retries do not create extra processing capacity. When overload is the root cause, synchronous retries usually make things worse. The system must reduce accepted requests, cap concurrency, and give dependencies time to recover.

Common symptoms include:

- Requests/attempts rising sharply while successful business requests fall.
- p95/p99 latency climbing and timeouts appearing across multiple layers.
- Connection pools, event-loop queues, or worker queues nearing saturation.
- Multiple requests sharing the same correlation ID across different attempt numbers.
- Sudden spikes in new connections/reconnects.
- CPU and serialization/deserialization counts rising while user traffic stays constant.

## 3. Designate a Single Retry-Owning Layer

For each business operation, choose one layer with enough context to decide whether to retry. That layer must know the error type, idempotency, remaining deadline, and dependency health. Other layers should propagate errors upward rather than adding another retry loop.

Example assignment:

| Layer | Recommended Responsibility |
|---|---|
| Browser/mobile client | Retry only permitted operations per product policy; carry a command ID if side effects exist. |
| API gateway / edge | Enforce deadlines, request limits, circuits/load shedding; avoid business retries if the service already owns retries. |
| Orchestrating service | Retry a specific dependency when transient failures, deadlines, and idempotency can be determined. |
| Shared HTTP/RSocket client | Propagate errors by default; retry only if explicitly configured as the operation's retry owner. |
| Database driver/client | Use internal retries for safe connection errors per driver contract; avoid repeating transactions or non-idempotent writes. |
| Service mesh / proxy | Retry only when protocol-aware and requests can be replayed safely; avoid stacking with application retries. |

No single layer must own all retries. What matters is that one logical operation has one primary retry policy documented in its contract. If a lower layer needs retries for narrow connection errors, that policy must fit within the overall budget and never form an unbounded independent retry loop.

### 3.1. Distinguish Connection Retries from Interaction Retries

With RSocket, a connection is a logical session that can serve many streams. Retrying initial connection establishment (`connectTcp` or `connectWebSocket`) differs from retrying a Request-Response after the requester is already connected.

- **Connect retry:** attempting transport/`SETUP` establishment when the server is not yet ready or the network glitches temporarily.
- **Interaction retry:** re-issuing a specific request/stream/channel on an active or new requester.
- **Reconnect/Resume:** restoring transport/session after disconnect; Resume can replay unacknowledged frames if state remains.
- **Business retry:** resending a command because the business outcome is uncertain; requires idempotency and reconciliation.

Never use a single blanket `retryWhen` to handle all four cases. If the client retries the entire `Mono<RSocketRequester>` while every service also retries interactions, connection counts and request counts can surge simultaneously.

A standard TCP load balancer distributes connections and does not understand the semantics of individual RSocket streams. Only a protocol-aware proxy/gateway can decide interaction-level retries; do not assume every service mesh or L4 load balancer can safely retry an RSocket frame.

## 4. Propagate Deadlines Across the Entire Request

A deadline is the final point in time when a result is still useful. Instead of each layer resetting a fresh timeout from scratch, upper layers should propagate remaining time downward.

Example:

```text
Client deadline: 2.0 seconds
   |
   +-- Gateway has 1.8 seconds left
          |
          +-- Service has 1.4 seconds left
                 |
                 +-- Database has 0.9 seconds left
```

Each layer must reserve a slice of time for processing and returning the response. Do not let the database consume the entire deadline, leaving the service no time to serialize and return the result.

Principles:

- Establish the deadline at the request's trust boundary.
- Propagate `remaining timeout` or deadline metadata according to a defined internal contract.
- Before each retry attempt, recalculate remaining time; do not reset a full timeout for the new attempt.
- Do not start an attempt if remaining time is insufficient to execute and return the result.
- A client timeout does not prove the server stopped processing; the server must still propagate cancellation and manage tasks.
- Align deadlines with database, HTTP client, and proxy timeouts so lower layers do not outlive the overall request.

Example in a reactive service:

```java
Mono<DeviceStatus> loadStatus(String deviceId, Duration remaining) {
    if (remaining.isZero() || remaining.isNegative()) {
        return Mono.error(new DeadlineExceededException());
    }

    return requester
        .route("devices.{deviceId}.status.get", deviceId)
        .data(new StatusQuery())
        .retrieveMono(DeviceStatus.class)
        .timeout(remaining);
}
```

This is an illustrative example. In real systems, `remaining` must be computed from the original deadline or an authenticated context; never accept an arbitrary client-supplied timeout and let it exceed server limits. RSocket metadata can carry deadlines/timeouts by application convention; RSocket does not automatically enforce a universal business deadline across interactions.

## 5. Exponential Backoff and Jitter

When retrying is appropriate, do not resend immediately. Exponential backoff increases the wait duration after each failure:

\[
T_n = \min(T_{max}, T_{base} \times 2^n)
\]

If every client uses the exact same backoff schedule, they can wake up and retry at the same instant. Jitter adds randomness to spread out attempts:

\[
T_{wait} \sim U(0, T_n)
\]

This is full jitter: wait time is chosen uniformly at random between 0 and the attempt's maximum backoff. Equal jitter or decorrelated jitter can also be used depending on library and policy.

Reactor example:

```java
Mono<DeviceStatus> status = requester
    .route("devices.{deviceId}.status.get", deviceId)
    .data(new StatusQuery())
    .retrieveMono(DeviceStatus.class)
    .timeout(Duration.ofSeconds(2))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(1))
        .jitter(0.5)
        .filter(this::isTransientFailure));
```

In Reactor, `Retry.backoff(2, ...)` allows up to two retries after the initial attempt, meaning three total attempts at most. `.jitter(0.5)` adds variance around Reactor's generated backoff schedule; do not describe it as exact full jitter without verifying your Reactor version's semantics. This example is only for safe-to-repeat read queries and transient errors.

### 5.1. Bound Both Attempt Count and Total Duration

Limiting retry count alone is insufficient. Three attempts can still take far too long if each attempt nearly exhausts its timeout. Policies must bound:

- Total attempt count.
- Maximum duration per attempt.
- Overall deadline of the logical request.
- Maximum backoff interval.
- Number of requests retrying concurrently.

If a dependency returns `Retry-After` or recovery timing information, consider honoring that value within client deadline and policy bounds. Do not retry before the server-requested time if doing so keeps generating load.

## 6. Retry Budgets: Capping Total Retry Volume

A retry budget limits the ratio or volume of extra attempts relative to original requests. For example, a service allows retries on at most 5% of requests within a time window. Once the budget is exhausted, new requests execute once or fail early instead of continuing to retry.

One implementation uses a token bucket:

- Original requests do not consume retry tokens.
- Every retry attempt must acquire one token.
- Tokens replenish at a fixed rate or proportionally to successful requests.
- When no tokens remain, return an error or fallback per policy.

Budgets should be scoped per service/dependency and optionally partitioned by tenant or priority. Never use an unbounded global budget. If multiple replicas maintain local budgets, the cluster-wide retry budget equals the sum of per-replica budgets; account for this when configuring.

Useful metrics:

- `requests_total` and `retry_attempts_total`.
- Ratio of retries to original requests.
- Remaining retry budget and attempts rejected due to budget exhaustion.
- Logical requests that eventually succeed after retry.
- Requests failing after exhausting budget/deadline.

Never include request IDs or tokens in metric labels; use low-cardinality labels such as service, route template, dependency, and error class.

## 7. Retry Only Transient, Recoverable Errors

Not every error is worth retrying. Classify errors by root cause and likelihood of success on retry:

| Error | Retry? | Notes |
|---|---|---|
| Transient DNS/connection reset | Possibly | Cap attempts and deadline; check whether the request reached the server. |
| HTTP 503 / service unavailable | Possibly | Honor `Retry-After`, backoff, and retry budget. |
| HTTP 429 / rate limit | Conditionally | Shed load and wait per policy; do not retry immediately. |
| Timeout | Conditionally | Outcome may be unknown; retry only idempotent or deduplicated operations. |
| Validation error | No | Fix input data. |
| Authentication/authorization error | No | Refresh credentials or handle permissions via a dedicated flow; never loop infinitely. |
| Non-existent route / protocol mismatch | No | Configuration/contract error. |
| Business rejection | Usually no | Retry only if business state changed and policy permits. |
| Database deadlock/serialization conflict | Possibly | Retry only the whole transaction within bounds; never retry a single mid-transaction statement. |
| Circuit breaker open | Do not retry immediately | Fail fast or fall back until recovery probes succeed. |

`isTransientFailure` must check specific exception/status types. Never use `filter(error -> true)` or retry every `RuntimeException`.

## 8. Idempotency Is a Prerequisite for Safe Retries

A timeout or disconnect does not reveal whether the server already executed the side effect. If a client retries a payment, order creation, or device control command, the server might execute it twice.

For commands with side effects:

1. Client generates a `commandId`/idempotency key before the first send.
2. Every retry reuses the exact same key and business payload.
3. Server stores the key scoped by tenant/operation alongside a payload hash.
4. A unique constraint prevents two concurrent requests from creating duplicate commands.
5. Server returns the stored receipt/result upon seeing a duplicate key with a matching payload.
6. If the same key arrives with a different payload, return a conflict and log an anomaly.

Example DTO:

```java
public record DeviceCommand(
    String commandId,
    String deviceId,
    String action
) {}
```

For side effects inside the same database, persist the idempotency record and business update within the same transaction. For external services outside the database, use a Transactional Outbox with downstream idempotency or reconciliation. Never treat RSocket `CANCEL` as a rollback; the server may have already executed the side effect before receiving cancellation.

### 8.1. Do Not Blindly Retry Fire-and-Forget

Completion of `RSocketRequester.send()` does not confirm the server processed the command. If a timeout or connection drop occurs, the client has even less knowledge of whether the server received it.

- For best-effort telemetry, dropping samples without retrying can be acceptable.
- For critical events, persist events to an outbox/queue and resend with the same event ID.
- If the client needs confirmation that the server accepted a command, use Request-Response to return a receipt or use a separate status query.
- The server must deduplicate event/command IDs before executing side effects.

## 9. Retries for Streams and Channels Need Cursors/Sequences

Retrying a read-only `Mono` is usually simpler than retrying a long-lived `Flux`. When retrying a Request-Stream, the publisher may open a new subscription and replay data from the beginning. When retrying a Request-Channel, the client may resend commands emitted before disconnect.

For streams/channels:

- Use sequence numbers, event IDs, or cursors to track received/processed data.
- On reconnect, send the last acknowledged cursor so the server continues from the proper position.
- Server deduplicates commands by ID and sequence.
- Define clear semantics for in-flight items during cancel or disconnect.
- If long-range replay is required, source data from an event store/broker; do not rely on in-memory publishers or Resume buffers as historical storage.

RSocket Resume can restore logical session frames while the session and buffer remain valid. It does not replace retry budgets, idempotency, or business cursors. Avoid enabling Resume and simultaneously retrying the entire stream on disconnect without checking session state, as that can create a duplicate subscription and replay work twice.

## 10. Circuit Breakers, Bulkheads, and Load Shedding

Retries are one recovery tool; other mechanisms are needed to protect the system when a dependency degrades.

### 10.1. Circuit Breaker

A circuit breaker tracks error/timeout rates. Once past a threshold, the breaker transitions to `OPEN` and rejects new calls for a cooldown period. It then moves to `HALF_OPEN`, letting a few probes test the dependency. If probes succeed, the breaker closes; if they fail, it opens again.

Circuit breakers prevent requests from piling onto a failing dependency. When the breaker is open, never keep retrying inside the breaker; fail fast or return a meaningful fallback.

### 10.2. Bulkhead and Concurrency Limits

A bulkhead caps concurrent work sent to a dependency so that dependency's failure does not exhaust the service's resources. You can use semaphores, bounded schedulers, bounded connection pools, or client concurrency limits.

Set limits according to the dependency's actual capacity. Wait queues must also be bounded; overly long queues merely turn brief overload into high latency and cascading timeouts.

### 10.3. Load Shedding

When the system is already overloaded, rejecting lower-priority requests early protects critical requests. You can return appropriate statuses such as `503`/`429` at the HTTP boundary or standardized application errors in RSocket.

Never accept extra work and buffer it unboundedly in memory. Use bounded queues, payload limits, concurrency caps, and deadlines. Clients must recognize overload signals and back off rather than retrying immediately.

## 11. Hedged Requests and Parallel Retries

Hedged requests send the same request to multiple replicas to cut tail latency when one replica is slow. The first result wins and remaining attempts are canceled.

Hedging can help idempotent read queries across multiple independent replicas, but it proactively multiplies load even when no error has occurred. When the system is already busy, hedging can worsen tail latency rather than improve it.

Consider hedging only when:

- Tail latency has been measured and part of the slowness is known to come from outlier replicas.
- Applied strictly to read/idempotent operations or those with strong deduplication.
- Kept to a small hedge rate, staggered launch delay, and concurrency cap.
- Losing attempts are canceled, while accepting that cancellation does not guarantee the server stopped side effects.
- Dedicated metrics track hedge rate and extra resource consumption.

Never use hedging for payments, write commands, or Fire-and-Forget without idempotency. With RSocket, do not assume every load balancer can hedge an interaction on a single session; this typically requires application-client logic and separate connections/streams to other replicas.

## 12. Example Coordinating Policies in a Service

A service can apply deadlines, concurrency limits, circuit breakers, and retries around a single dependency call:

```java
Mono<DeviceStatus> getStatus(String deviceId, Duration remaining) {
    if (remaining.compareTo(Duration.ofMillis(100)) < 0) {
        return Mono.error(new DeadlineExceededException());
    }

    return Mono.defer(() ->
        bulkhead.executeSupplier(() ->
            circuitBreaker.executeSupplier(() ->
                requester
                    .route("devices.{deviceId}.status.get", deviceId)
                    .data(new StatusQuery())
                    .retrieveMono(DeviceStatus.class)
                    .timeout(remaining)
                    .retryWhen(Retry.backoff(1, Duration.ofMillis(100))
                        .maxBackoff(Duration.ofMillis(300))
                        .jitter(0.5)
                        .filter(this::isTransientFailure))
            )
        )
    );
}
```

This is pseudocode close to resilience library APIs; exact `bulkhead`/`circuitBreaker` signatures depend on the library and Reactor integration. The design point is placing a single retry policy adjacent to the dependency call with a deadline, minimal retries, and error classification. In real implementations, verify decorator ordering and library timeout semantics so breakers do not miscount caller cancellations or outer timeouts as dependency failures.

Do not copy this snippet without configuring a service-wide retry budget. If the gateway already retries the same operation, disable retries in the service or adjust them so total attempts stay within the agreed budget.

## 13. Cross-Layer Coordination Rules

An end-to-end retry contract can be documented as follows:

| Layer | Timeout/Deadline | Retry | Action on Failure |
|---|---|---|---|
| Browser | User-experience deadline | Do not retry non-idempotent commands; use command ID | Show uncertain status and allow reconciliation. |
| Gateway | Remaining client deadline, server-capped | No business retries by default if service is owner | Rate limit, load shed, return error with correlation ID. |
| RSocket service | Use remaining deadline | Retry designated dependency calls, within budget | Circuit breaker, bulkhead, and fallback. |
| Database client | Timeout shorter than remaining deadline | Retry only safe transaction errors per driver/policy | Roll back transaction and return classified error. |
| Broker consumer | Broker visibility/ack deadline | Redelivery via broker, idempotent consumer | Dead-letter or bounded retry topic/queue. |

The contract must also specify which layer owns retries for each route/operation. A status read route might retry in the service; a control command might require the client to hold the command ID and retry only after a status query; a background event might rely on broker redelivery and consumer deduplication.

## 14. Testing Retry Amplification and Incidents

Do not merely test that a request succeeds after one retry. Prove that total attempts stay bounded when multiple layers fail simultaneously.

Recommended test scenarios:

1. Force a dependency to return transient errors; confirm exactly one layer retries.
2. Configure client/gateway/service/database retries; measure total attempts and confirm they never exceed the defined budget.
3. Simulate 503/429 responses; verify backoff, jitter, and `Retry-After` handling.
4. Simulate a timeout after server commit; verify command ID prevents duplicate side effects.
5. Make a dependency slow; confirm deadline propagation stops requests from continuing past the deadline.
6. Trip the circuit breaker; verify fail-fast behavior and bounded `HALF_OPEN` probes.
7. Fill the bulkhead/queue; verify load shedding rather than unbounded queue growth.
8. Cancel an RSocket stream/channel; verify cancellation propagates to the source without triggering unwanted retries.
9. Have many clients reconnect simultaneously; verify backoff/jitter and connection rates stay bounded.
10. Test Fire-and-Forget, Request-Stream, and Request-Channel with duplicate events/commands, cursors, and sequences.
11. Verify metrics for original requests, attempts, retry budgets, circuit states, and dependency latencies.

In load tests, compare two scenarios: retrying at every layer versus retrying at a single budgeted layer. Observe successful request throughput, attempt count, p99 latency, queue depth, CPU, connection pools, and recovery time. Looking solely at final error rates can mask massive duplicate work inside the system.

## 15. Common Pitfalls

- **Every layer retrying three times:** attempts multiply by call-chain depth.
- **Resetting timeouts on each retry:** total duration exceeds user deadlines.
- **Retrying all exceptions:** repeats validation, authorization, and business rejections.
- **Retrying immediately:** synchronized clients create traffic bursts at the exact same moment.
- **Retrying non-idempotent commands:** side effects may run multiple times after timeouts.
- **Treating Fire-and-Forget as acknowledged:** client does not know whether the server processed it.
- **Treating `CANCEL` as rollback:** cancellation does not undo committed side effects.
- **Using a circuit breaker while still retrying when `OPEN`:** keeps hammering a failing dependency.
- **Hedging every request:** increases load even when the system has no failures.
- **Unbounded queues:** accumulate excessive work and trigger cascading latency/timeouts.
- **Not measuring attempts separately:** seeing one logical request without knowing how many downstream calls it generated.

## 16. Pre-Retry Checklist

- Retry owner identified for each operation/route.
- Other layers have no overlapping retry policies outside the agreed budget.
- Overall deadline established and remaining time propagated to dependencies.
- Attempt count, total duration, and retry budget bounded.
- Exponential backoff, jitter, and `Retry-After` handling implemented where appropriate.
- Only classified transient failures are retried.
- Side effects protected by idempotency keys, deduplication, or reconciliation.
- Request-Stream/Channel uses cursors/sequences when replay is needed.
- Circuit breakers, bulkheads, bounded queues, and load shedding configured.
- Hedging restricted to safe operations with load caps.
- Metrics distinguish logical requests from retry attempts.
- Outages, post-commit timeouts, reconnect storms, and retry storms tested.

## 17. Conclusion

Retrying at multiple layers can multiply attempts by call-chain depth and worsen overload. Designate a single retry owner per logical operation, propagate deadlines end-to-end, bound attempts with a retry budget, use exponential backoff with jitter, and retry only transient failures. For side effects, require idempotency or reconciliation; for streams/channels, use cursors and sequences. Combine circuit breakers, bulkheads, bounded queues, and load shedding so the system can reject work early when needed. Finally, measure both logical requests and actual attempts to catch amplification before it turns into a retry storm.

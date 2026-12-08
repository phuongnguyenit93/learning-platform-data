# Timeout Budgets and Multi-Tier Call Chains

In the `REACTIVE_PROGRAMMING` module, we build asynchronous event streams under the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When an HTTP request traverses multiple services, gateways, databases, or external APIs, each tier consumes a portion of time. If every tier sets an independent timeout without accounting for time already spent, total duration can exceed what the client accepts.

A **timeout budget** is the maximum total time allocated to a business operation, measured from when the request begins until the result must be returned. A **deadline** is the absolute point in time by which the operation must finish. Each tier inspects the shared deadline, computes remaining time, and enforces its own cap. This coordination prevents tiers from continuing to process a request whose useful time has already expired.

## 1. Why Individual Timeouts Are Not Enough

Suppose a client waits at most 1,000 ms. The request traverses a gateway, Order Service, Inventory Service, and Payment Service. If each tier sets its own 1,000 ms timeout, end-to-end duration can far exceed 1 second:

```text
Client budget: 1,000 ms

Gateway:          up to 1,000 ms
Order Service:    up to 1,000 ms
Inventory:        up to 1,000 ms
Payment:          up to 1,000 ms
```

These timeouts do not form a total deadline. Each tier may start a fresh clock upon receiving the request, even though the client has already spent wait time in preceding tiers.

For instance, the gateway takes 150 ms, Order Service takes 250 ms, and Inventory Service takes 300 ms. By the time the request reaches Payment Service, only 300 ms remain in the 1,000 ms budget. If Payment Service still waits a full 1,000 ms, the response may arrive after the client has timed out and closed the connection.

A shared deadline solves this: each tier may use only the remaining time. Time spent at the gateway, queues, connection pools, prior calls, and current processing all draw from the same budget.

## 2. Allocating Budgets End-to-End

For sequential call chains, the total budget can be modeled as:

\[
B_{total} = B_{gateway} + B_{service} + B_{dependencies} + B_{response}
\]

Where:

- `B_gateway`: time for authentication, routing, and gateway handling.
- `B_service`: business processing time within the current service.
- `B_dependencies`: total time allocated to downstream services/databases called.
- `B_response`: reserve to assemble results, serialize the response, and write bytes back to the client.

Example with a 1,000 ms budget:

| Work Segment | Target Budget |
|---|---:|
| Gateway and request transit | 80 ms |
| Order Service processing | 120 ms |
| Inventory Service | 250 ms |
| Payment Service | 300 ms |
| Aggregation and writing response | 150 ms |
| Variance reserve | 100 ms |
| **Total** | **1,000 ms** |

This is an allocation plan for design and measurement, not a guarantee that every tier always consumes that exact number of milliseconds. When a request actually arrives at a tier, remaining time is the authoritative limit. If Inventory uses only 100 ms instead of 250 ms, the saved time can be used by later tiers, provided the total deadline is still respected.

For dependencies called in parallel, do not sum their durations as in a sequential chain. Branch wait time is typically governed by the slowest branch, plus coordination overhead and subsequent processing. Even so, every branch must share the same deadline so one branch cannot keep running long after the overall request has expired.

## 3. Overall Deadlines and Per-Tier Caps

A request should carry:

1. **Overall deadline:** the final point in time when the entire operation remains valid.
2. **Per-hop cap:** the maximum duration allocated to a single dependency call.
3. **Response reserve:** time retained for the current service to process results and return the response.

The time limit for a dependency call should be the smaller of its per-hop cap and remaining time:

\[
T_{hop} = \min(T_{hop\_cap}, T_{remaining})
\]

To reserve time for returning a response, a service can establish an internal deadline earlier than the client deadline:

\[
D_{internal} = D_{client} - T_{response\_reserve}
\]

Once `D_internal` has passed, the service stops launching new dependency calls so time remains to map errors, record metrics, and respond. The reserve should be measured against actual response sizes and load; do not apply an arbitrary percentage across all endpoints.

## 4. Measuring Remaining Time with the Right Clock

Inside a Java process, use `System.nanoTime()` to measure elapsed time and compute internal deadlines. It is a monotonic clock and is unaffected by wall-clock adjustments like `System.currentTimeMillis()`.

```java
record RequestDeadline(long deadlineNanos) {

    static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("Budget must be greater than 0");
        }
        return new RequestDeadline(System.nanoTime() + budget.toNanos());
    }

    Duration remaining() {
        long nanosLeft = deadlineNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanosLeft));
    }

    Duration cap(Duration perHopCap) {
        Duration left = remaining();
        return left.compareTo(perHopCap) < 0 ? left : perHopCap;
    }

    boolean isExpired() {
        return remaining().isZero();
    }
}
```

`RequestDeadline` is meaningful only within the process that created it. Do not send `deadlineNanos` directly to another service because `System.nanoTime()` has an independent origin per machine. Only use differences between two readings within the same process.

When receiving a `Duration` from a caller tier, validate it and clamp it to the maximum timeout allowed by the service. Do not let a client send an unbounded budget that holds resources indefinitely.

## 5. Propagating Deadlines Across Service Boundaries

When a request crosses multiple processes, services need a deadline-propagation convention. Two common approaches exist:

- **Absolute deadline:** transmit the expiration timestamp on a shared time standard such as Unix epoch. The receiving service calculates remaining time against its own clock. This requires synchronized clocks across machines and accounting for clock skew.
- **Remaining timeout:** transmit remaining duration, and each intermediary subtracts elapsed time before forwarding. This requires every tier to follow the convention; forwarding the original timeout unchanged inadvertently resets the budget.

With gRPC, deadlines are natively supported in the protocol and client/server APIs. Over internal HTTP, an organization can define a custom deadline or timeout header, explicitly specifying units, maximum caps, budget decrement rules, and behavior when the header is missing.

Example internal header using an absolute deadline:

```http
X-Request-Deadline-Epoch-Ms: 1795363200123
```

A service receiving the header should:

1. Trust the header only when added or validated by a trusted internal gateway.
2. Reject or apply a default timeout if the value is malformed or already expired.
3. Clamp the deadline to the service's maximum allowed limit so requests cannot run indefinitely.
4. Compute remaining time and convert it to a local monotonic deadline.
5. Propagate the deadline or remaining timeout under the same contract when calling downstream services.

Do not trust a header supplied directly by an external client to bypass system timeout limits. The gateway should strip untrusted values and set the deadline according to server policy.

## 6. Applying Deadlines in Reactor Pipelines

For a request-response modeled as `Mono`, you can place an overall timeout at the outermost pipeline and individual caps on each dependency call. `Mono.timeout(Duration)` emits `TimeoutException` if the Mono does not emit a result within the limit.

```java
Mono<OrderView> loadOrder(
        String orderId,
        RequestDeadline deadline) {

    return Mono.defer(() -> {
        Duration totalRemaining = deadline.remaining();
        if (totalRemaining.isZero()) {
            return Mono.error(new TimeoutException("Request deadline expired"));
        }

        Mono<Order> order = Mono.defer(() -> orderClient.findById(orderId))
            .timeout(deadline.cap(Duration.ofMillis(180)));

        return order.flatMap(found -> {
            Duration inventoryBudget = deadline.cap(Duration.ofMillis(250));
            if (inventoryBudget.isZero()) {
                return Mono.error(new TimeoutException("No budget for inventory"));
            }

            return Mono.defer(() -> inventoryClient.findBySku(found.sku()))
                .timeout(inventoryBudget)
                .map(inventory -> OrderView.from(found, inventory));
        }).timeout(totalRemaining);
    });
}
```

In this example:

- `Mono.defer` reads remaining time at subscription time, not during bean or controller assembly.
- Order Service has a per-hop cap of 180 ms, but cannot exceed the remaining deadline.
- After Order returns, Inventory receives a fresh budget computed from the time remaining at that moment, capped at 250 ms.
- `timeout(totalRemaining)` at the outermost level protects the entire call chain.
- Calls are wrapped in `defer` so Publisher creation and request initiation occur when the pipeline is subscribed.

In production code, map per-dependency timeouts and overall timeouts to distinct error codes so metrics and API responses distinguish which tier caused the delay. Do not turn every timeout into a seemingly successful fallback value if business rules forbid it.

If the service must retain time for serialization and writing the response, pass an internal deadline with `response reserve` already subtracted into `loadOrder`. The client deadline is still preserved to track end-to-end duration.

## 7. Timeouts on `Mono` and `Flux` Are Not Identical

`Mono.timeout(Duration)` suits operations expecting a single result or completion within a deadline. For `Flux`, `timeout(Duration)` typically limits the wait between signals: the timer applies to the first signal and resets whenever the next element arrives. This is an **idle timeout**, not necessarily the total lifetime limit of the entire stream.

For example, an SSE stream emitting steadily can run for hours without violating `timeout(Duration.ofSeconds(30))`, as long as no silent gap exceeds 30 seconds. If business rules require bounding total stream duration, design a separate overall deadline. If you need to detect a stalled stream, use an idle timeout. Do not confuse these two requirements.

| Limit Type | Question | Example |
|---|---|---|
| Request deadline | By when must the entire request finish? | Lookup API completes within 800 ms |
| Per-hop timeout | How long may a single dependency take at most? | Inventory at most 250 ms |
| Idle timeout | How long without signals is considered stalled? | SSE has no event for 30 seconds |
| Total stream lifetime | What is the maximum lifetime of a stream? | Report subscription lasts at most 10 minutes |

For long-lived streams, also account for heartbeat policies, reconnects, cancellation, and resource limits. Do not apply a short request-response deadline to a subscription designed to stay open long-term.

## 8. Retries Must Consume the Same Budget

Retries are part of request duration, including backoff wait time, connection establishment, and re-execution time. Never grant the full initial timeout anew for each retry attempt.

```java
Mono<Inventory> inventory = Mono.defer(() -> {
    Duration totalRemaining = deadline.remaining();
    if (totalRemaining.isZero()) {
        return Mono.error(new TimeoutException("Request deadline expired"));
    }

    Mono<Inventory> attempts = Mono.defer(() -> {
        Duration attemptBudget = deadline.cap(Duration.ofMillis(250));
        if (attemptBudget.isZero()) {
            return Mono.error(new TimeoutException("No budget for inventory attempt"));
        }
        return Mono.defer(() -> inventoryClient.findBySku(sku))
            .timeout(attemptBudget);
    }).retryWhen(Retry.backoff(2, Duration.ofMillis(40))
        .maxBackoff(Duration.ofMillis(120))
        .filter(this::isTransientFailure));

    return attempts.timeout(totalRemaining);
});
```

This example demonstrates deadline-bounded retries with backoff. `Mono.defer` sits before `retryWhen`, so each resubscription computes a fresh `attemptBudget` from the remaining time. The overall timeout is applied once across the entire retry chain and includes backoff durations. At the same time, ensure the operation is safe to retry—such as a read API or a write operation with an idempotency key.

If the budget runs out during backoff, a new attempt should not start. An outer overall deadline cancels the chain on expiration, while checking remaining time before each attempt avoids starting work guaranteed not to have enough time.

## 9. Parallel Fan-Out and Shared Budgets

A service can call multiple dependencies in parallel using `Mono.zip`. Branches must not be granted independent fresh deadlines; they share the request's deadline:

```java
Mono<OrderSummary> summary = Mono.defer(() -> {
    Duration totalRemaining = deadline.remaining();
    if (totalRemaining.isZero()) {
        return Mono.error(new TimeoutException("Request deadline expired"));
    }

    Mono<Customer> customer = Mono.defer(() ->
        customerClient.findById(customerId)
    ).timeout(deadline.cap(Duration.ofMillis(300)));

    Mono<Inventory> inventory = Mono.defer(() ->
        inventoryClient.findBySku(sku)
    ).timeout(deadline.cap(Duration.ofMillis(300)));

    return Mono.zip(customer, inventory)
        .map(tuple -> new OrderSummary(tuple.getT1(), tuple.getT2()))
        .timeout(totalRemaining);
});
```

The two branches run independently, so waiting time is close to the slowest branch rather than the sum of both. However, both still consume the same deadline; if one slow branch exhausts the time budget, the overall request result is no longer useful and remaining branches should be canceled as supported by the client.

If a branch is optional and supports fallback, configure an intentional fallback for that branch. Do not let a non-essential dependency stretch the entire request or silently fabricate dummy data that corrupts business results.

## 10. Cancellation When a Deadline Expires

When `timeout` emits a timeout error, Reactor cancels the upstream subscription. Cancellation propagates through operators and inner Publishers according to the reactive contract. A reactive HTTP client can typically abort the request or stop reading the response; database drivers may support query cancellation depending on implementation.

Cancellation does not guarantee all underlying work stops instantaneously:

- An active CPU callback is not automatically interrupted at every instruction.
- A blocking library may keep running even after subscription cancellation.
- A database write already committed cannot be undone simply because the client later timed out.
- An external service may have executed side effects before the connection was canceled.

Therefore, deadlines must pair with client timeouts, concurrency limits, short transactions, and idempotency for writes. Do not rely on cancellation as a universal rollback mechanism.

You can observe termination causes with `doFinally`:

```java
Mono<Result> result = operation
    .doFinally(signalType -> metrics.recordTermination(signalType));
```

`SignalType` indicates whether the subscription terminated via complete, error, or cancel. To distinguish timeouts from other failures, record the exception before it is converted into a fallback or business response.

## 11. Testing Deadlines with Virtual Time

You do not need to wait in real time to test timeouts. `StepVerifier.withVirtualTime` lets you advance a virtual clock and verify deadlines.

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMillis(800))
            .thenReturn("done")
            .timeout(Duration.ofMillis(700))
    )
    .thenAwait(Duration.ofMillis(700))
    .expectError(TimeoutException.class)
    .verify();
```

Timed Publishers are created inside the supplier so the virtual scheduler is installed before the pipeline is assembled. After advancing the clock by 700 ms, the operation has not finished, so the subscriber receives `TimeoutException`.

You can also test the difference between per-hop timeouts and an overall deadline:

```java
StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofMillis(400))
            .then(Mono.delay(Duration.ofMillis(400)))
            .thenReturn("ok")
            .timeout(Duration.ofMillis(700))
    )
    .thenAwait(Duration.ofMillis(700))
    .expectError(TimeoutException.class)
    .verify();
```

Each of the two steps takes 400 ms, so individually they would fit under a 500 ms per-hop cap, yet their 800 ms total exceeds the 700 ms overall deadline. Creating the Publisher inside `withVirtualTime`'s supplier ensures timed sources use the virtual scheduler. You should also test cases where the first step consumes nearly the entire budget, preventing the second step from launching.

## 12. Observing and Operating Timeout Budgets

Setting timeouts without measurement makes it hard to identify which tier is consuming the budget. Record:

- Total end-to-end duration from gateway to response.
- Time spent in each service and each dependency.
- Remaining budget when a request arrives at each tier.
- Timeout counts per dependency and per endpoint.
- Retry counts, backoff duration, and post-retry outcomes.
- Canceled requests, requests continuing after the caller timed out, and pool/queue errors.
- Latency percentiles such as p50, p95, and p99 instead of averages alone.

Distributed traces should carry trace IDs and deadline/budget metadata so durations across spans can be compared. Avoid logging sensitive data or authorization headers when recording request metadata.

When analyzing p99, check connection pool wait time, thread/worker queues, DNS, TLS handshakes, retries, and serialization. A dependency with 20 ms database execution can still consume 200 ms if requests wait in connection pools or queues beforehand.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Each tier restarts the full initial timeout | Total duration exceeds client deadline | Propagate deadline and compute remaining time at each hop |
| Using `System.currentTimeMillis()` for internal timing | System clock adjustments skew elapsed time measurements | Use `System.nanoTime()` within each process |
| Passing raw `nanoTime` across processes | Monotonic origins are not shared across machines | Propagate standardized deadlines or remaining budgets per contract |
| Leaving no reserve for writing the response | Dependency finishes right at the deadline and the service fails to respond in time | Subtract response reserve from internal deadline |
| Retrying with a fresh full timeout | Retry storms and requests running past expiration | Share the overall deadline across all attempts and backoffs |
| Confusing `Flux.timeout` with total stream lifetime | Long-running streams never time out if signals keep arriving | Distinguish idle timeout from total lifetime |
| Assuming cancel always stops side effects | Blocking work or committed operations may continue | Use cancellation-aware APIs and idempotency |
| Measuring only total latency | Cannot tell which tier consumes the budget | Record per-hop spans/metrics and remaining budgets |

## 14. Timeout Budget Design Process

When designing a multi-tier call chain, follow these steps:

1. **Determine the client deadline** from user-experience requirements or the API contract.
2. **Reserve response time** for final processing, serialization, and response writing.
3. **Establish an internal deadline** shorter than the client deadline by the measured reserve.
4. **Propagate the deadline across hops** via a trusted contract; each tier clamps to local caps and computes remaining time.
5. **Set per-hop caps** that do not exceed remaining time.
6. **Share a single deadline across parallel branches** instead of issuing separate budgets.
7. **Include retries and backoff in total time**; do not start an attempt when remaining budget is insufficient.
8. **Distinguish request timeouts, idle timeouts, and total stream lifetimes** by Publisher type.
9. **Verify cancellation and side effects** across HTTP clients, drivers, databases, and external services.
10. **Measure p95/p99 and remaining budgets** to tune allocations under real traffic.

Timeout budgets align all tiers around a shared deadline. In Reactor, `Mono.timeout` and related operators bound execution across pipeline segments; `Mono.defer` computes budgets at subscription time; cancellation halts still-running branches when a request expires. When deadlines propagate properly across services, retries share the same budget, and response time is reserved, the system avoids wasting resources on expired requests and keeps end-to-end latency more predictable.

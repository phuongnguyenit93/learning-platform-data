# Cancelling Remaining Branches When an Overall Request Exceeds Its Deadline

> **Chapter:** Concurrency and Load  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions.  
> **Scope:** A single logical request fanning out concurrently to multiple upstreams, aggregating results, and cancelling still-running branches when the operation-wide deadline expires. Examples use Java 17+, JDK HttpClient, CompletableFuture, Spring WebClient, and Reactor; verify APIs against your exact deployed versions.

## 1. The problem: one branch responds late, the entire request has expired

An order summary page calls three services concurrently:

- Customer API to fetch the buyer profile.
- Inventory API to fetch stock levels.
- Pricing API to calculate prices and discounts.

Each individual API has a 5-second timeout. However, the UI allows at most 2 seconds total processing time. If the Pricing API takes 4 seconds to respond, the overall request has already expired. Continuing to wait for the Pricing API holds sockets, workers, buffers, and related resources even though the caller is no longer waiting for the result.

A sound design must:

1. Create **one shared deadline** for the logical request as soon as the operation starts.
2. Pass **remaining time** to each branch; never grant a fresh 2 seconds every time a new call begins.
3. When the deadline expires, signal timeout/cancellation to all still-pending branches.
4. Let the HTTP transport abort/cancel requests where supported and release response bodies, connections, permits, and buffers.
5. Record clearly which branches completed, which were cancelled, and which have unknown outcomes.

**Key point:** client-side cancellation stops waiting or attempts to abort client-side work. It **does not prove the server rolled back** side effects it already received.

### 1.1. Fan-out and overall deadline example

```mermaid
flowchart TD
    A["Inbound request<br/>deadline = 2s"] --> B["Fan-out"]
    B --> C["Customer API"]
    B --> D["Inventory API"]
    B --> E["Pricing API"]
    C --> F["Aggregate results"]
    D --> F
    E --> F
    G["Deadline expires"] --> H["Cancel pending branches"]
    H -.-> C
    H -.-> D
    H -.-> E
    H --> I["Cleanup + timeout result"]
```

Branches finishing before the deadline may have returned data. Cancelled branches may never have sent a request, may be waiting on a response, or may already have been processed by the server with the response still in transit. Always separate **client state** from **business state at the upstream**.

### Learning objectives

After this lesson, you will be able to:

- Distinguish operation-wide deadlines, per-branch timeouts, and HTTP transport timeouts.
- Design fan-outs with one shared deadline and remaining-budget propagation per request.
- Cancel running publishers in Reactor/WebClient when the overall deadline expires.
- Track JDK HttpClient `CompletableFuture`s and explicitly cancel child futures.
- Understand cancellation limitations in blocking RestClient/OpenFeign.
- Choose among all-or-nothing, partial-result, and quorum policies.
- Avoid leaking connections, workers, buffers, and bulkhead permits after timeouts/cancellations.
- Test fast branches, slow branches, failing branches, cancellation, and server-committed side effects.

## 2. Overall deadlines differ from per-HTTP-call timeouts

### 2.1. Timeout of a single branch

A per-branch timeout bounds one HTTP call. Example:

```text
Customer API:  1.5s
Inventory API: 2.0s
Pricing API:   2.0s
```

It keeps that branch from waiting indefinitely. Yet if the caller starts three branches together under a 2-second total deadline, it cannot wait for every branch's full individual timeout before returning.

### 2.2. Deadline of a logical operation

A deadline is the **hard cutoff** by which the entire operation must finish. All child branches draw from the remaining budget:

```text
Total budget: 2.0s

t=0.0s   operation starts, deadline created
t=0.1s   three branches subscribed/sent
t=0.4s   Customer completes
t=0.9s   Inventory completes
t=2.0s   deadline expires
         Pricing still pending -> cancel
         overall operation returns timeout/degraded result
```

If Pricing only begins at t=1.5s, it has only 0.5s left—it must not receive another 2 seconds.

### 2.3. What must a deadline cover?

A logical request can go through:

1. Waiting on admission/bulkheads or executors.
2. Acquiring/refreshing tokens.
3. Waiting on the connection pool.
4. DNS, TCP connect, and TLS handshake.
5. Sending the request and reading the response body.
6. Retries and backoff if permitted.
7. Decoding, validation, data aggregation, and response serialization.

Under a 2-second end-to-end SLA, setting `responseTimeout=2s` on each HTTP client alone is insufficient. **The overall deadline must be established at the operation layer** and checked across steps.

## 3. One shared deadline clock within a process

### 3.1. Use a monotonic clock to measure remaining time

Within the same JVM, `System.nanoTime()` is suited for measuring elapsed time. Never use `System.currentTimeMillis()` as an internal deadline clock because wall-clock time can jump due to NTP adjustments or administrative changes.

```java
import java.time.Duration;

public final class Deadline {
    private final long startedAtNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget == null || budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        this.startedAtNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remainingOrZero() {
        long elapsed = System.nanoTime() - startedAtNanos;
        long remaining = budgetNanos - elapsed;
        return remaining <= 0
                ? Duration.ZERO
                : Duration.ofNanos(remaining);
    }

    public boolean isExpired() {
        return remainingOrZero().isZero();
    }

    public Duration cap(Duration perCallLimit) {
        Duration remaining = remainingOrZero();
        return remaining.compareTo(perCallLimit) <= 0
                ? remaining
                : perCallLimit;
    }
}
```

This class illustrates a budget within **one JVM**. Production code must validate reasonable bounds to prevent nanosecond overflow. A `nanoTime`-based deadline must never be serialized directly to another machine, because each process has its own monotonic origin.

### 3.2. Create the deadline once, not per branch

Right:

```java
Deadline deadline = Deadline.after(Duration.ofSeconds(2));
Mono<Dashboard> result = aggregate(deadline);
```

Wrong:

```java
// Wrong: each branch gets a fresh budget starting when that branch begins.
Mono<Customer> customer =
        customerClient.get().timeout(Duration.ofSeconds(2));
Mono<Inventory> inventory =
        inventoryClient.get().timeout(Duration.ofSeconds(2));
Mono<Pricing> pricing =
        pricingClient.get().timeout(Duration.ofSeconds(2));
```

Per-branch timeouts can still serve as **branch caps**, provided you take the minimum of the per-call cap and the remaining deadline. A branch started later must receive less time than one started earlier.

### 3.3. Propagating deadlines across service boundaries

Never send raw `System.nanoTime()` values to another service. Propagate a relative remaining budget (e.g., an internal `X-Request-Timeout-Ms` header) or a standardized protocol deadline.

The receiving service must:

- Validate the incoming value and apply an internal ceiling.
- Subtract processing/transmission overhead per policy.
- Never trust external callers to demand infinite deadlines.
- Forward the **remaining budget** to further downstreams.
- Never reset the full timeout per branch or retry.

If passing absolute timestamps across machines, account for clock skew and clock synchronization. Within a single process, monotonic elapsed time is simpler and safer.

## 4. Choosing an aggregation policy: all-or-nothing, partial result, or quorum?

Cancelling remaining branches only makes sense once you define **what the overall result requires**.

| Policy | When does it complete? | When the deadline expires |
| --- | --- | --- |
| **All-or-nothing** | All mandatory branches succeed | Cancel pending branches and return timeout/failure |
| **Partial result** | Can return results from finished branches | Cancel remainder; return available data with missing status |
| **Quorum** | Minimum threshold of results reached | If quorum met, cancel remainder; otherwise fail/degrade |
| **First-success** | One branch among redundant sources succeeds | Cancel remaining sources |

For example, a dashboard might show profile and inventory while promotional pricing is optional. If Pricing is slow, returning a partial result with `pricing=UNAVAILABLE` makes sense. Yet if placing an order requires both confirmed inventory and confirmed price, never silently skip a mandatory branch.

### 4.1. Never turn timeouts into fake data

If Pricing is cancelled, never default to `price=0`. If Inventory is cancelled, never set `available=0` or `available=999`. Model the outcome explicitly:

```java
sealed interface BranchResult<T>
        permits BranchSuccess, BranchUnavailable {}

record BranchSuccess<T>(T value) implements BranchResult<T> {}

record BranchUnavailable<T>(
        String reasonCode) implements BranchResult<T> {}
```

This model is illustrative; the application must declare which branches are mandatory, which may degrade, and whether partial data is safe for business decisions.

## 5. Reactor/WebClient: placing timeout outside the fan-out to cancel branches

### 5.1. Mono.zip launches branches on subscription

With three independent publishers:

```java
Mono<Customer> customer = customerClient.get()
        .uri("/customers/{id}", customerId)
        .retrieve()
        .bodyToMono(Customer.class);

Mono<Inventory> inventory = inventoryClient.get()
        .uri("/items/{sku}", sku)
        .retrieve()
        .bodyToMono(Inventory.class);

Mono<Pricing> pricing = pricingClient.get()
        .uri("/prices/{sku}", sku)
        .retrieve()
        .bodyToMono(Pricing.class);

Mono<Dashboard> dashboard = Mono.zip(
        customer, inventory, pricing)
        .map(tuple -> new Dashboard(
                tuple.getT1(), tuple.getT2(), tuple.getT3()));
```

`Mono.zip` subscribes to all sources when the combined publisher is subscribed. It waits for every required result to construct the tuple. When one source errors or ends in a way that prevents zipping, `zip` cancels remaining sources. **Never manually subscribe to individual branches** and combine via side effects.

### 5.2. Wrapping zip with an overall deadline

```java
Mono<Dashboard> dashboard = Mono.defer(() -> {
    Deadline deadline = Deadline.after(Duration.ofSeconds(2));

    Mono<Customer> customer = customerBranch(deadline);
    Mono<Inventory> inventory = inventoryBranch(deadline);
    Mono<Pricing> pricing = pricingBranch(deadline);

    return Mono.zip(customer, inventory, pricing)
            .map(tuple -> new Dashboard(
                    tuple.getT1(), tuple.getT2(), tuple.getT3()))
            .timeout(deadline.remainingOrZero());
});
```

`Mono.defer` creates the deadline at subscription time, which matters when publishers are constructed before framework subscription. Placing `timeout` **after combining branches** emits `TimeoutException` and cancels the upstream aggregate publisher on expiration; cancellation propagates down to branches per Reactive Streams if supported by sources.

If the deadline already expired before zip begins, `remainingOrZero()` is zero and `timeout` triggers immediately. Production code should map errors clearly to distinguish local `DeadlineExceeded` from upstream HTTP `504`.

### 5.3. Each branch also uses the remaining budget

```java
private <T> Mono<T> withinDeadline(
        Deadline deadline,
        java.util.function.Supplier<Mono<T>> source) {
    return Mono.defer(() -> {
        Duration remaining = deadline.remainingOrZero();
        if (remaining.isZero()) {
            return Mono.error(new java.util.concurrent.TimeoutException(
                    "Operation deadline exceeded before branch start"));
        }
        return source.get().timeout(remaining);
    });
}

private Mono<Customer> customerBranch(Deadline deadline) {
    return withinDeadline(deadline, () ->
            customerClient.get()
                    .uri("/customers/{id}", customerId)
                    .retrieve()
                    .bodyToMono(Customer.class));
}
```

Apply the same pattern to Inventory and Pricing. This applies a **publisher timeout based on remaining budget**. Still configure connect/response timeouts on the HTTP connector to guard transport phases; Reactor deadlines do not replace network-stack timeouts.

### 5.4. Complete example: WebClient fan-out with deadline and cancellation observation

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class DashboardGateway {
    private final WebClient customerClient;
    private final WebClient inventoryClient;
    private final WebClient pricingClient;

    public DashboardGateway(
            WebClient customerClient,
            WebClient inventoryClient,
            WebClient pricingClient) {
        this.customerClient = customerClient;
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
    }

    public Mono<Dashboard> load(String customerId, String sku) {
        return Mono.defer(() -> {
            Deadline deadline =
                    Deadline.after(Duration.ofSeconds(2));

            Mono<Customer> customer = withinDeadline(
                    deadline, () -> customerClient.get()
                            .uri("/customers/{id}", customerId)
                            .retrieve()
                            .bodyToMono(Customer.class))
                    .doFinally(signal -> recordBranch("customer", signal));

            Mono<Inventory> inventory = withinDeadline(
                    deadline, () -> inventoryClient.get()
                            .uri("/items/{sku}", sku)
                            .retrieve()
                            .bodyToMono(Inventory.class))
                    .doFinally(signal -> recordBranch("inventory", signal));

            Mono<Pricing> pricing = withinDeadline(
                    deadline, () -> pricingClient.get()
                            .uri("/prices/{sku}", sku)
                            .retrieve()
                            .bodyToMono(Pricing.class))
                    .doFinally(signal -> recordBranch("pricing", signal));

            return Mono.zip(customer, inventory, pricing)
                    .map(t -> new Dashboard(
                            t.getT1(), t.getT2(), t.getT3()))
                    .timeout(deadline.remainingOrZero());
        });
    }

    private <T> Mono<T> withinDeadline(
            Deadline deadline,
            java.util.function.Supplier<Mono<T>> source) {
        return Mono.defer(() -> {
            Duration remaining = deadline.remainingOrZero();
            if (remaining.isZero()) {
                return Mono.error(
                        new java.util.concurrent.TimeoutException(
                                "No remaining operation budget"));
            }
            return source.get().timeout(remaining);
        });
    }

    private void recordBranch(String name, SignalType signal) {
        // Log only classified outcomes/metrics; never log bodies or tokens.
    }
}
```

`Customer`, `Inventory`, `Pricing`, and `Dashboard` are application DTOs. `recordBranch` is an instrumentation hook to implement. Here, when one branch exceeds its remaining budget, it emits a timeout; `Mono.zip` cannot complete the dashboard and cancels the remaining branches. The outer timeout after zip guards the case where all branches stall slowly together.

**Never record every `SignalType.CANCEL` as "server aborted work".** It proves only that the client-side subscriber cancelled the publisher.

### 5.5. Outer timeout vs. per-branch timeout roles

| Timeout | Role |
| --- | --- |
| Reactor Netty connect timeout | Limits TCP connection establishment |
| Connector response/read timeout | Limits network reading phase per connector semantics |
| Per-branch timeout | Prevents a branch from exceeding remaining budget |
| Timeout outside zip | Final deadline for the logical request |

With only per-branch timeouts and staggered branch subscriptions, total runtime can exceed the SLA. The outer timeout acts as the **final guardrail**. With only the outer timeout, a connector could keep holding a transport phase if cancellation does not release immediately; transport timeouts and cleanup tests remain essential.

## 6. Cancellation in Reactor is an upstream signal

Reactive Streams propagates `cancel` from Subscriber upstream to Publisher. When a timeout operator fires, it cancels its upstream subscription. In a fan-out, combinators such as `Mono.zip` forward cancellation to subscribed branches.

```mermaid
sequenceDiagram
    participant O as Overall Mono / timeout
    participant Z as Mono.zip
    participant C as Customer WebClient
    participant I as Inventory WebClient
    participant P as Pricing WebClient
    O->>Z: subscribe
    Z->>C: subscribe
    Z->>I: subscribe
    Z->>P: subscribe
    C-->>Z: onNext Customer
    I-->>Z: onNext Inventory
    Note over O,P: Overall deadline expires
    O-->>Z: cancel
    Z-->>P: cancel
    Z-->>C: release/cancel if still active
    Z-->>I: release/cancel if still active
```

In this diagram, Customer and Inventory returned results before the deadline while Pricing remained pending. Under an all-or-nothing policy, completed results are no longer needed once the overall timeout fires.

### 6.1. Cancellation is not an error signal

`doOnCancel` and `doFinally(SignalType.CANCEL)` observe cancellation, yet cancellation differs from `onError(TimeoutException)`:

- A timeout operator emits a timeout error downstream and cancels upstream.
- A caller closing its connection cancels the subscription without emitting a timeout error downstream.
- A branch can be cancelled due to a sibling error, zip termination, or caller disconnect.
- Not every cancellation means the deadline expired.

Record distinct reasons such as `OPERATION_DEADLINE`, `CALLER_DISCONNECTED`, `SIBLING_FAILED`, and `QUORUM_REACHED` wherever the application can tell them apart.

### 6.2. Cancellation propagation requires transport support

WebClient over Reactor Netty can typically abort active exchanges/channels on subscription cancel. Even so:

- Request bytes may already have reached the server.
- The server may already have read the body and started processing.
- Proxies/gateways may already have buffered or forwarded the request.
- Custom decoding/CPU steps or resources may not halt instantaneously.

Therefore, **cancellation is best effort at the network/remote boundary**, never a transactional rollback.

### 6.3. Do not swallow timeouts before aggregation

Writing:

```java
Mono<Pricing> pricing = pricingBranch()
        .onErrorResume(error -> Mono.empty());

return Mono.zip(customerBranch(), inventoryBranch(), pricing);
```

can cause `Mono.zip` to complete empty without building a tuple when `pricing` emits empty. For partial results, map explicitly to `BranchResult`:

```java
Mono<BranchResult<Pricing>> pricing =
        pricingBranch()
                .<BranchResult<Pricing>>map(BranchSuccess::new)
                .onErrorResume(error ->
                        Mono.just(new BranchUnavailable<>(
                                classify(error))));
```

Never convert an overall operation deadline into `BranchUnavailable` and keep running remaining branches indefinitely. An outer operation timeout must still cancel all pending work.

## 7. JDK HttpClient: cancelling each CompletableFuture when the overall deadline expires

### 7.1. sendAsync returns a handle for each branch

JDK HttpClient's `sendAsync` returns `CompletableFuture<HttpResponse<T>>`. Retain **each original future** so it can be cancelled explicitly:

```java
HttpRequest customerRequest = HttpRequest.newBuilder(customerUri)
        .GET().build();
HttpRequest inventoryRequest = HttpRequest.newBuilder(inventoryUri)
        .GET().build();
HttpRequest pricingRequest = HttpRequest.newBuilder(pricingUri)
        .GET().build();

CompletableFuture<HttpResponse<String>> customer =
        client.sendAsync(customerRequest,
                HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> inventory =
        client.sendAsync(inventoryRequest,
                HttpResponse.BodyHandlers.ofString());
CompletableFuture<HttpResponse<String>> pricing =
        client.sendAsync(pricingRequest,
                HttpResponse.BodyHandlers.ofString());
```

Do not invoke synchronous `client.send(...)` inside an executor wrapper if you need cooperative transport cancellation, as the request blocks a thread before cancellation can be orchestrated.

### 7.2. allOf does not cancel child branches automatically

```java
CompletableFuture<Void> all = CompletableFuture.allOf(
        customer, inventory, pricing);
```

`allOf` creates a composite completion future. It **does not automatically cancel remaining futures** when the operation deadline expires or when one branch errors. Calling `orTimeout` on the composite future likewise does not cancel individual child futures.

Retain the list of child futures and write a coordinator that:

- Schedules a timer for the **remaining deadline**.
- When the timer wins the race, completes the overall future with a timeout and cancels every still-pending child future.
- When the caller cancels the overall future, cancels all child futures.
- When one branch fails under a fail-fast policy, cancels all other branches.
- When all succeed, collects values in deterministic order and cancels the timer.

### 7.3. Illustrative coordinator for CompletableFuture

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class FutureFanOut {
    private FutureFanOut() {}

    public static <T> CompletableFuture<List<T>> allOrCancel(
            List<CompletableFuture<T>> branches,
            Duration remainingBudget,
            ScheduledExecutorService timer) {

        CompletableFuture<List<T>> result = new CompletableFuture<>();
        if (remainingBudget.isZero()
                || remainingBudget.isNegative()) {
            branches.forEach(f -> f.cancel(true));
            result.completeExceptionally(
                    new TimeoutException("Deadline already expired"));
            return result;
        }
        if (branches.isEmpty()) {
            result.complete(List.of());
            return result;
        }

        AtomicInteger successful = new AtomicInteger();
        ScheduledFuture<?> deadlineTask = timer.schedule(() -> {
            if (result.completeExceptionally(
                    new TimeoutException("Overall deadline exceeded"))) {
                branches.forEach(f -> f.cancel(true));
            }
        }, remainingBudget.toNanos(), TimeUnit.NANOSECONDS);

        for (CompletableFuture<T> branch : branches) {
            branch.whenComplete((value, error) -> {
                if (error != null) {
                    Throwable cause = unwrap(error);
                    if (result.completeExceptionally(cause)) {
                        branches.forEach(other -> {
                            if (other != branch) {
                                other.cancel(true);
                            }
                        });
                    }
                    return;
                }

                if (successful.incrementAndGet() == branches.size()) {
                    List<T> values = branches.stream()
                            .map(CompletableFuture::join)
                            .toList();
                    result.complete(values);
                }
            });
        }

        result.whenComplete((value, error) -> {
            deadlineTask.cancel(false);
            if (result.isCancelled()) {
                branches.forEach(f -> f.cancel(true));
            }
        });
        return result;
    }

    private static Throwable unwrap(Throwable error) {
        if (error instanceof CompletionException
                && error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }
}
```

This illustrates an **all-or-nothing** coordinator:

- The deadline comes from the caller; it never invents a fresh budget per branch.
- When the timer finishes `result` first with timeout, it calls `cancel(true)` on child futures.
- When a branch fails before the deadline, it fails the aggregate and cancels sibling branches.
- When all succeed, it returns values in the input list's order.
- When the caller cancels `result`, the callback cancels child futures and the timer is cancelled.

`ScheduledExecutorService` must be a shared, application-managed executor—never spawn a new thread/timer per request. Production code should add per-branch metrics, classified cancellation errors, deadline overflow checks, and partial/quorum policies if needed.

### 7.4. Cancelling CompletableFuture is best-effort

`CompletableFuture.cancel(true)` transitions the future to cancelled state. For JDK HttpClient `sendAsync`, cancellation can request aborting the exchange, yet **does not guarantee the server never received or processed the request**. For `supplyAsync` wrapping blocking `RestClient`, cancelling the future does not reliably interrupt or stop running HTTP I/O.

### 7.5. orTimeout and completeOnTimeout do not replace a coordinator

`orTimeout(long, TimeUnit)` fails a future with `TimeoutException` after the threshold; `completeOnTimeout(value, long, TimeUnit)` completes it with a fallback value. Neither knows about the list of child branches you want cancelled. If applied to an aggregate future, you must still attach callbacks to cancel the original child futures.

Never use `completeOnTimeout(emptyDashboard)` if callers cannot distinguish a real dashboard from one with truncated branches. Partial data must carry explicit status and provenance.

## 8. Blocking Spring RestClient/OpenFeign: cancellation is more limited

### 8.1. Blocking fan-out with a dedicated executor

With synchronous `RestClient` or OpenFeign, each branch ties up a worker thread during network waits. Run them on a bounded executor:

```java
ExecutorService workers = new ThreadPoolExecutor(
        8, 8,
        0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(32),
        new ThreadPoolExecutor.AbortPolicy());

Future<Customer> customer = workers.submit(
        () -> customerRestClient.get()
                .uri("/customers/{id}", customerId)
                .retrieve()
                .body(Customer.class));
```

This snippet submits one branch for illustration. In a real fan-out, retain the `Future` of **every task**, call `cancel(true)` on still-pending/running tasks when the overall deadline expires, and configure real HTTP transport timeouts.

### 8.2. Future.cancel(true) does not guarantee stopping socket I/O

With blocking tasks:

- `cancel(true)` attempts to interrupt the worker thread.
- The HTTP client or request factory may not respond immediately to interrupts.
- The thread may stay blocked until real connect/read timeouts fire.
- The server may already have received and processed the request before interruption.
- Queued tasks not yet started cancel far more reliably than running socket I/O.

Therefore, **never use cancellation as a substitute for connect/read/response timeouts**. Transports still need bounded phase timeouts, pool lease timeouts, and bounded workers/queues.

### 8.3. Wrapping a blocking client in Reactor

When a WebFlux endpoint temporarily invokes blocking `RestClient`/OpenFeign:

```java
Mono<Customer> customer = Mono.fromCallable(
                () -> blockingCustomerClient.get(customerId))
        .subscribeOn(Schedulers.boundedElastic());
```

When the overall operation times out, Reactor cancels the branch subscription. However, an already-started blocking call **may continue running on the worker** if the transport ignores interrupts. You still need:

- Real transport timeouts on `RestClient`/Feign.
- Bounded schedulers/bulkheads and queue caps.
- Tests confirming worker threads return after timeouts.
- Never calling `block()` on an event loop to wait on blocking branches.

When concurrent HTTP I/O fan-out is the primary workload, prefer reactive `WebClient` so cancellation and backpressure flow cleanly end-to-end.

## 9. Overall deadlines and transport timeouts must work together

A fan-out request is guarded by multiple layers:

| Layer | Example | Goal |
| --- | --- | --- |
| Overall operation deadline | 2 seconds for dashboard | Bound entire logical request |
| Per-branch budget | Remaining 1.4 seconds for Pricing | Prevent a branch from exceeding remaining budget |
| Connection pool lease | 200 ms | Avoid waiting too long for a socket |
| Connect timeout | 300 ms | Bound TCP connection setup |
| TLS handshake | Per transport | Bound TLS handshake if separate knob exists |
| Response/read timeout | Per connector | Prevent unbounded response/body waiting |
| Body-size limit | e.g., 1 MB | Avoid buffering oversized responses |

Do not sum timeouts mechanically: phases overlap or timers start at different moments. **The overall deadline is the end-to-end guardrail**, while phase timeouts protect individual resources and isolate root causes.

### 9.1. Passing remaining budget to each branch

Suppose 900 ms remain on the deadline, while Inventory's policy cap is 600 ms:

\[
branchTimeout = \min(remainingDeadline,\ perBranchCap)
\]

Inventory receives 600 ms. If only 250 ms remain on the deadline, Inventory receives 250 ms even though its per-branch cap is 600 ms.

### 9.2. Never let retries reset the deadline

If a branch retries once, never grant a fresh 2-second budget. The second attempt receives **remaining budget after the first attempt and backoff**. When insufficient time remains for backoff plus an attempt, stop retrying and cancel remaining branches if the overall deadline expired.

### 9.3. Queue wait time also consumes the deadline

If a request waited 700 ms in a bulkhead or executor queue before scheduling, only 1.3 seconds remain out of a 2-second deadline. Never start the deadline clock **after** queue wait if the SLA is measured from inbound arrival.

## 10. When one branch fails early: cancel siblings or wait for all?

Deadline expiration is not the only reason remaining branches become pointless. A mandatory branch can fail early, rendering the overall aggregate impossible.

### 10.1. Fail-fast

When every branch is mandatory:

- One branch fails → overall result fails.
- Cancel pending branches immediately.
- Do not wait until the deadline to abort.

`Mono.zip` naturally supports fail-fast when any source failure prevents completing the aggregate. With `CompletableFuture`, the coordinator must explicitly cancel siblings on the first failure.

### 10.2. Partial result

When a branch is optional:

- Map acceptable failures to `BranchUnavailable`.
- Continue waiting for mandatory branches.
- Overall deadline still cancels any remaining pending branches.
- Return partial results listing missing fields and freshness metadata.

Never turn `TimeoutException` into a normal default value and conceal that the branch was cut off. Callers must know which data was verified.

### 10.3. Quorum / first-success

A lookup might query three replicas or redundant sources. Once two matching results (quorum) or one valid fallback (first-success) arrive, remaining branches are no longer needed.

Upon reaching quorum / first-success:

- Cancel pending branches.
- Retain metadata required for reconciliation if consistency policies demand it.
- Never cancel a side-effecting branch without a safe protocol.
- Measure started vs. cancelled branches to track fan-out overhead.

**Cancelling because enough results arrived** differs from cancelling because the deadline expired. Metrics should separate the two reasons.

## 11. Side effects: cancellation does not roll back requests that reached the server

### 11.1. Read fan-outs are safer than write fan-outs

GET profile, GET inventory, and GET pricing can generally be cancelled once the caller no longer needs the response. Even reads can still trigger audit logs, cache fills, or DB load—cancellation does not erase work already performed.

Fanning out multiple POSTs to create orders, payments, or reservations is far riskier. A branch cancelled after sending its body may already have committed. Missing the response on the client never means the operation did not execute.

### 11.2. Example: POST committed despite branch cancellation

```mermaid
sequenceDiagram
    participant A as Aggregator
    participant P as Payment API
    participant O as Order API
    A->>P: POST payment (key=pay-42)
    A->>O: POST order (key=order-42)
    P->>P: Commit payment
    O->>O: Commit order
    Note over A,O: Overall deadline expires
    A--xP: Cancel client wait
    A--xO: Cancel client wait
    Note over P,O: Server may already have committed both
    P-->>P: Internal processing completes
    O-->>O: Internal processing completes
```

If the aggregator returns timeout, business state across both services may be **unknown**. You cannot "cancel remaining branches" to roll back already-committed writes.

### 11.3. Idempotency and operation status

For side-effecting calls:

1. Generate one stable operation key per logical operation.
2. Send that same key across all attempts of that branch.
3. Ensure providers enforce deduplication and define retention windows.
4. When outcome is unknown, query operation/payment/order status before issuing a new command.
5. If reversal is needed, run workflow-level business compensation/sagas rather than relying on TCP cancellation.

### 11.4. Deadline expiration must not silently discard known results

If the Payment branch returned `201` while the Order branch was still pending when the deadline expired, the aggregator must preserve the successful Payment reference for reconciliation—never throw a generic `TimeoutException` that loses the operation ID. For write workflows, persist correlation/operation IDs durably before returning timeout states.

## 12. Cleanup: response bodies, connections, permits, and workers

Cancellation only pays off when it releases resources. Audit every layer:

| Resource | Required cleanup | Risk if omitted |
| --- | --- | --- |
| WebClient subscription | Propagate cancel and handle `doFinally(CANCEL)` | Requests/streams keep running |
| Reactor Netty channel/exchange | Connector aborts/disposes per capability | Connections/sockets stay tied up |
| JDK HttpClient future | Call `cancel(true)` on original futures | Pending branches stay active |
| Response body / stream | Close or drain per contract | Pool cannot reuse connections |
| Semaphore Bulkhead | Release permit on complete/error/cancel | Permit leaks; subsequent calls reject |
| ThreadPoolBulkhead / executor | Cancel queued tasks; interrupt running best-effort | Queues and workers stay occupied |
| Scheduler / timer | Cancel unneeded timeout tasks | Timer queue grows |
| Buffers / files / temp resources | Dispose/delete in `finally` / `usingWhen` | Memory or disk leaks |

### 12.1. Using usingWhen for reactive resources

When a branch owns a resource needing async cleanup, `usingWhen` handles complete, error, and cancel paths:

```java
Mono<Result> readWithResource() {
    return Mono.usingWhen(
            acquireResource(),
            resource -> readFrom(resource),
            resource -> closeAsync(resource),             // complete
            (resource, error) -> closeAsync(resource),    // error
            resource -> closeAsync(resource));            // cancel
}
```

`acquireResource`, `readFrom`, and `closeAsync` are application methods. Cleanup must be idempotent, bounded, and non-blocking on event loops. Never swallow cleanup errors silently; emit metrics and redacted logs.

### 12.2. Do not treat doFinally as the place for blocking cleanup

`doFinally` is great for observing terminal signals. If cleanup performs blocking I/O, never run it directly on the event loop; use async cleanup abstractions or bounded offloading, and bound cleanup duration with its own timeout.

### 12.3. Permits must release on cancellation

When a Bulkhead operator holds a permit for a running branch, cancellation must release it per operator semantics. Test complete, error, and cancel—not only the happy path. When writing custom semaphore wrappers, enforce single release via `try/finally` or lifecycle-matched `doFinally`.

## 13. CompletableFuture: common misconceptions

### 13.1. allOf is not structured cancellation

`CompletableFuture.allOf(a, b, c)` only combines completion notifications. It does not automatically:

- Cancel `b` and `c` when `a` fails.
- Cancel branches when the caller disconnects.
- Enforce an absolute deadline across the fan-out.
- Know which branches are optional vs. side-effecting.

Write a coordinator or adopt structured concurrency abstractions suited to your JDK/runtime.

### 13.2. thenCombine does not cancel sibling branches

`thenCombine` combines two futures once both succeed. If one stalls, the combined future keeps waiting. When the deadline expires, explicitly cancel the retained original futures.

### 13.3. Cancelling a derived stage may not cancel the source

Given:

```java
CompletableFuture<Response> original = client.sendAsync(request, handler);
CompletableFuture<Dto> mapped = original.thenApply(this::decode);
```

...retain both `original` and `mapped`. Cancelling the derived stage must not be assumed to cancel the underlying HTTP exchange reliably. Coordinators should keep handles to the **transport-returned futures**.

### 13.4. Interrupt is not remote rollback

`Future.cancel(true)` or `CompletableFuture.cancel(true)` requests interruption/cancellation depending on implementation, yet:

- HTTP transports may not react instantly.
- Requests may already have left for proxies or origins.
- Servers may already have committed.
- CPU tasks or callbacks may need explicit interrupt/cancel checks.

Always enforce real HTTP client timeouts and design idempotency/compensation for writes.

## 14. Testing cancellation with WebClient and MockWebServer

A thorough test must verify:

1. Branches are actually subscribed and dispatch HTTP requests.
2. Fast branches complete before the deadline.
3. Slow branches remain pending.
4. The overall deadline triggers a timeout.
5. Pending branches receive cancellation signals.
6. No further requests are sent after the operation expires.

### 14.1. MockWebServer: one fast branch, one slow branch

Example with OkHttp MockWebServer 4.x, JUnit Jupiter, Spring WebFlux, and Reactor Test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class FanOutCancellationTest {
    @Test
    void totalDeadlineCancelsSlowBranch() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"name\":\"Ada\"}"));
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeadersDelay(3, java.util.concurrent.TimeUnit.SECONDS)
                .setBody("{\"available\":12}"));
        server.start();

        AtomicBoolean slowBranchCancelled = new AtomicBoolean();
        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<String> fast = client.get()
                    .uri("/customer")
                    .retrieve()
                    .bodyToMono(String.class);

            Mono<String> slow = client.get()
                    .uri("/inventory")
                    .retrieve()
                    .bodyToMono(String.class)
                    .doOnCancel(() -> slowBranchCancelled.set(true));

            Mono<String> total = Mono.zip(fast, slow)
                    .map(tuple -> tuple.getT1() + tuple.getT2())
                    .timeout(Duration.ofMillis(500));

            StepVerifier.create(total)
                    .expectError(java.util.concurrent.TimeoutException.class)
                    .verify(Duration.ofSeconds(3));

            assertTrue(slowBranchCancelled.get());
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

This proves cancellation propagated to the slow publisher and both requests were initiated against loopback. It **does not prove the server halted processing**, nor does it test TLS, proxies, or remote rollback. Keep delays and timeouts well separated to prevent CI flakiness.

### 14.2. Testing that a branch error cancels siblings

Add a fixture:

- Branch A returns 503 immediately.
- Branch B delays its response by several seconds.
- Aggregate under all-or-nothing.

Expected: when A's error is not mapped to a partial result, the aggregate emits an error and B receives cancellation. Under partial-result policy, map A to `BranchUnavailable` and keep awaiting mandatory branches within the shared deadline.

### 14.3. Testing that unsubscribed publishers send no requests

WebClient publishers are lazy:

```java
Mono<String> pending = client.get()
        .uri("/inventory")
        .retrieve()
        .bodyToMono(String.class);

assertEquals(0, server.getRequestCount());
// Only upon subscribe/verify is the HTTP request sent.
```

Never call `subscribe()` inside a service to "kick off early" and then return the same publisher to the controller—that triggers two subscriptions and two HTTP requests.

## 15. Testing JDK HttpClient future cancellation

### 15.1. Testing the coordinator with incomplete futures

Test cancellation coordination deterministically using manually controlled futures:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class FutureFanOutTest {
    @Test
    void deadlineCancelsOutstandingBranches() throws Exception {
        ScheduledExecutorService timer =
                Executors.newSingleThreadScheduledExecutor();
        CompletableFuture<String> fast =
                CompletableFuture.completedFuture("customer");
        CompletableFuture<String> slow = new CompletableFuture<>();

        try {
            CompletableFuture<List<String>> total =
                    FutureFanOut.allOrCancel(
                            List.of(fast, slow),
                            Duration.ofMillis(100),
                            timer);

            ExecutionException error = assertThrows(
                    ExecutionException.class,
                    () -> total.get(2, TimeUnit.SECONDS));
            assertInstanceOf(TimeoutException.class, error.getCause());
            assertTrue(slow.isCancelled());
            assertEquals("customer", fast.join());
        } finally {
            timer.shutdownNow();
        }
    }
}
```

This tests the coordinator rather than HTTP wire behavior, proving pending futures are cancelled when the timer wins. Pair it with an integration test using JDK `HttpClient.sendAsync` and a loopback server to verify transport cancellation on your exact JDK release.

### 15.2. Transport testing with MockWebServer

Recommended scenario:

1. MockWebServer delays Inventory headers longer than the operation deadline.
2. JDK HttpClient invokes `sendAsync` for Customer and Inventory.
3. Coordinator `allOrCancel` runs with a 500 ms deadline.
4. Aggregate future fails with `TimeoutException`.
5. `inventoryFuture.isCancelled()` is true.
6. Server request count confirms Inventory received the request before cancellation fired.
7. Never infer "server did not process" merely from `isCancelled() == true`.

Close both server and timer in `finally`. Leave generous margins between delays and deadlines for CI stability.

## 16. Deadline propagation and cancellation on client disconnect

### 16.1. Caller disconnect is a distinct cancellation reason

A browser or upstream caller may close its connection before the server finishes. Reactive frameworks cancel the response pipeline, making outbound branches unneeded unless a dedicated background workflow was authorized.

Distinguish clearly:

- `OPERATION_DEADLINE`: processing budget expired.
- `CALLER_DISCONNECTED`: inbound client dropped the connection.
- `SIBLING_FAILED`: a mandatory branch failed.
- `QUORUM_REACHED`: enough results arrived.
- `APPLICATION_SHUTDOWN`: service is gracefully shutting down.

Each reason can carry its own policy. For instance, an accepted payment workflow that must finish even if the user closes their browser requires a **durable background workflow**, unlike cancelling a GET dashboard.

### 16.2. Never continue fanning out after the deadline

When one branch completes and its callback is about to launch the next dependent branch, check the deadline before scheduling:

```java
if (deadline.isExpired()) {
    return Mono.error(new TimeoutException(
            "No budget remains for next branch"));
}
return nextBranch(deadline);
```

Never fire new HTTP calls once the operation has timed out. With retries, check **remaining budget both before backoff and before every attempt**.

### 16.3. Propagating cancellation across nested fan-outs

One branch may itself fan out further:

```text
Dashboard operation
  ├─ Customer branch
  ├─ Inventory branch
  │    ├─ Warehouse A
  │    └─ Warehouse B
  └─ Pricing branch
       ├─ Base price
       └─ Promotion
```

When the overall deadline expires, cancellation must propagate down the entire publisher/future tree. If any layer calls `subscribe()` independently and detaches from its parent, it becomes **orphan work** immune to the root operation's cancellation.

Use composition / structured ownership: child branches belong to the parent publisher/future, never detached unless handed off to a managed background workflow.

## 17. Observability: knowing which branch was cancelled and why

### 17.1. Separate metrics by operation and branch

| Metric / event | Meaning |
| --- | --- |
| Logical operation count | Total inbound caller requests |
| Branch started / completed | Branches actually launched / finished |
| Branch cancelled by deadline | Cancelled due to overall deadline |
| Branch cancelled by sibling failure | Aborted after mandatory sibling failed |
| Branch cancelled after quorum | Extra results no longer needed |
| Branch timeout | Per-branch / transport timeout |
| Overall deadline exceeded | Logical operation timed out |
| HTTP request attempts | Actual attempts hitting connector/origin |
| Active connections / pool pending | Network resources held |
| Active workers / queue / rejections | Executor/bulkhead resources |
| Unknown side-effect outcomes | Writes that may have committed without response |

Never merge everything into one `cancelled_total` metric when root-cause analysis matters. Use low-cardinality tags such as branch name (`inventory`/`pricing`) and cancellation reason; never use customer IDs, order IDs, raw URLs, or tokens as metric labels.

### 17.2. Safe and actionable logs

Example event:

```json
{
  "event": "fanout_branch_cancelled",
  "operation": "dashboard-read",
  "branch": "pricing",
  "reason": "OPERATION_DEADLINE",
  "elapsed_ms": 2000,
  "remaining_ms": 0,
  "request_id": "correlation-id"
}
```

This JSON structure is illustrative only. Never log bearer tokens, cookies, sensitive bodies, or PII in production; keep correlation IDs in logs/traces per policy rather than high-cardinality metric labels.

### 17.3. Do not treat lower request counts as proof cancellation works

A request can time out before a branch is scheduled, so the origin never receives it. Alternatively, the request reaches the server and the client cancels before reading the response, so the origin still counts it. Measure all perspectives together:

- Branch subscription/start.
- Connector request started/completed/cancelled (where available).
- Origin request count.
- Server-side operation commit/status for writes.

Only by combining these views can you separate **not sent**, **sent then client-cancelled**, and **committed with lost response**.

## 18. Anti-patterns to avoid

### 18.1. Creating a fresh timeout per branch

```java
// Wrong for an overall shared deadline:
Mono.zip(
    customer().timeout(Duration.ofSeconds(2)),
    inventory().timeout(Duration.ofSeconds(2)),
    pricing().timeout(Duration.ofSeconds(2)));
```

Even with 2-second caps each, staggered queues/scheduling or retries let total operation time exceed the budget. Create one deadline at the start and place an overall timeout outside the aggregate.

### 18.2. Timing out the aggregate without keeping handles to child futures

```java
// Insufficient: timing out the aggregate future does not cancel child futures.
CompletableFuture.allOf(a, b, c)
        .orTimeout(2, TimeUnit.SECONDS);
```

Retain `a`, `b`, and `c` and explicitly call `cancel(true)` when the deadline wins. For fail-fast on branch errors, the coordinator must also cancel siblings on the first failure.

### 18.3. Subscribing to branches manually without lifecycle management

```java
// Wrong: publisher detached from the parent request.
pricingBranch().subscribe();
return Mono.zip(customerBranch(), inventoryBranch());
```

Pricing becomes orphan work outside zip's timeout/cancellation control. Keep every branch inside one composition tree.

### 18.4. Calling Thread.sleep on an event loop to wait on branches

Never use `Thread.sleep` or blocking `Future.get`/`join` inside a WebFlux event loop. Use reactive composition or offload blocking tasks onto bounded executors.

### 18.5. Assuming cancel(true) triggers remote rollback

Cancellation affects only client-side futures/calls per implementation capability. Servers may already have committed. Writes require idempotency, operation status lookups, and compensation.

### 18.6. Using fake fallbacks so zip completes

Never map arbitrary timeouts into normal business values such as price 0, stock 0, or payment success. Use explicit partial/degraded statuses only when the business contract permits.

### 18.7. Leaving response bodies/streams unclosed

A branch timing out mid-body must release its stream and connection per contract. Otherwise subsequent calls wait on pool leases even after the upstream recovers.

### 18.8. Starting the deadline too late

Creating the deadline only after waiting in executor/bulkhead queues excludes queue wait from the SLA. Start the deadline at the very start of the logical operation.

## 19. Case exercises and guided solutions

### Case A — One branch is slower than the overall deadline

Dashboard calls three APIs in parallel: Customer finishes in 300 ms, Inventory in 700 ms, Pricing takes 5 seconds. Overall deadline is 1 second.

**Answer:** Set a shared 1-second operation deadline. At timeout, cancel the still-pending Pricing publisher/future instead of waiting 5 seconds. Return timeout or partial result per contract and record the cancellation reason.

### Case B — Each branch has a 1-second timeout, yet total time hits 2.5 seconds

Branches are staggered due to worker queueing; the last branch starts late and receives a fresh 1-second timeout.

**Answer:** Create and share the deadline before queueing. When each branch starts, budget only remaining time rather than resetting duration at execution time.

### Case C — Mono.zip times out, yet the server still logged the request

WebClient sends GET and the aggregate times out after 200 ms. The mock server received the request, though the client never read the response.

**Answer:** Expected behavior. Cancellation aborts client-side subscriber/transport waiting; a server that already received the request does not un-receive it. For GETs only expended server work remains; for POSTs, treat the outcome as unknown.

### Case D — CompletableFuture.allOf times out, yet branches keep running

A team writes `CompletableFuture.allOf(a, b, c).orTimeout(2, TimeUnit.SECONDS)` assuming `a`/`b`/`c` were cancelled.

**Answer:** Incorrect. Only the aggregate future completes exceptionally; child futures are untouched. Retain child handles and cancel pending children explicitly when the deadline task wins.

### Case E — RestClient runs on boundedElastic and the overall timeout expires

Reactor cancels the Mono wrapping `RestClient`, yet the worker stays blocked on the socket for 15 seconds.

**Answer:** Cancellation does not reliably interrupt/abort blocking socket I/O. Configure real connect/read/response timeouts on the request factory, bound workers/queues, and test resource release. Consider WebClient for heavy I/O fan-outs.

### Case F — Parallel Payment and Order fan-out

Payment API commits, Order API stays pending, the overall deadline expires, and the aggregator cancels both.

**Answer:** Never assume both transactions rolled back. Persist operation IDs and known/unknown states, query/reconcile payment and order statuses, and design sagas/compensation where business rules require.

### Case G — Partial result with stock available but no price

Pricing is optional while Inventory is mandatory. Deadline expires while Pricing is pending and Inventory succeeded.

**Answer:** If the contract allows, return a partial dashboard with `pricing=UNAVAILABLE` and explicit freshness/provenance—never a default price—and cancel the pending Pricing branch.

### Case H — Nested fan-out fails to stop

Dashboard zips three branches, while Pricing calls `subscribe()` internally to fan out to a promotion service.

**Answer:** The promotion publisher detached from the parent lifecycle, blocking parent cancellation from propagating. Compose nested branches as child publishers returned to the parent rather than subscribing manually.

### Case I — Branch finishes right as the deadline timer fires

A branch completes right as the deadline task executes; a race makes the coordinator report timeout despite having the result.

**Answer:** Use atomic single-winner completion (`complete` / `completeExceptionally`), define strict vs. grace semantics, test races repeatedly, and avoid unsynchronized boolean flags.

## 20. Fan-out cancellation implementation checklist

### Deadlines and fan-out

- [ ] Deadline created once at the start of the logical operation, before queues/schedulers.
- [ ] Each branch draws from remaining budget rather than a fresh full timeout.
- [ ] Transport timeouts enforced for connect/read/response alongside body-size limits.
- [ ] Outer aggregate timeout wraps composition to cancel pending branches.
- [ ] Explicit policy chosen: all-or-nothing, partial result, quorum, or first-success.
- [ ] On mandatory branch failure, siblings cancel immediately under fail-fast policy.
- [ ] No new branches or retries dispatched after deadline expiration.

### Reactor / WebClient

- [ ] Branches composed via `Mono.zip`/`Flux` operators; no detached `subscribe()`.
- [ ] `timeout` wraps aggregate while branches enforce remaining budget.
- [ ] Observe `doFinally(CANCEL)` / `doOnCancel` without mistaking them for remote rollbacks.
- [ ] Verified cancellation reaches connector and cleans up response bodies.
- [ ] No `Mono.block()` or `Future.get()` executed on Reactor event loops.
- [ ] Nested fan-outs remain inside the single parent publisher lifecycle.

### JDK futures and blocking clients

- [ ] Handles retained for every original `sendAsync` future.
- [ ] Never assume `CompletableFuture.allOf(...).orTimeout(...)` cancels child futures.
- [ ] Deadline coordinator cancels pending branches; caller cancel also cancels children.
- [ ] `CompletableFuture.cancel(true)` treated as transport best-effort only.
- [ ] Blocking `RestClient`/OpenFeign confined to bounded executors/schedulers.
- [ ] Real HTTP transport timeouts configured to free workers when interrupts do not abort I/O.
- [ ] No per-request timers/executors spawned; centralized lifecycle management.

### Side effects and resources

- [ ] GET fan-outs separated from side-effecting write fan-outs.
- [ ] Unknown POST outcomes persisted/reconciled instead of assumed unprocessed.
- [ ] Stable idempotency key per logical operation where providers support it.
- [ ] Cancellation never assumed to trigger server rollback.
- [ ] Response bodies, streams, connections, bulkhead permits, workers, and buffers cleaned up on complete/error/cancel.
- [ ] Partial results mark missing branches explicitly without fabricated defaults.

### Testing and observability

- [ ] Tested fast + slow branches, deadline expiration, and cancellation signals.
- [ ] Tested sibling failure cancelling remaining branches.
- [ ] Tested `CompletableFuture` child cancellation when timer wins.
- [ ] Tested cancellation after the server received/committed a side effect.
- [ ] Tested caller disconnect with zero orphan work left running.
- [ ] Metrics separate logical operations, branch outcomes, cancellation reasons, and HTTP attempts.
- [ ] Monitored pools, workers, queues, and unknown outcomes.
- [ ] Logs exclude tokens, cookies, PII, and sensitive raw payloads.

**Conclusion:** Once an overall request exceeds its deadline, the application must **stop waiting on valueless results and actively cancel every still-pending child branch**. In Reactor, wrap the aggregate in a timeout and keep all branches in one publisher lifecycle; in JDK `CompletableFuture`, retain child handles and cancel them explicitly; in blocking `RestClient`/OpenFeign, treat cancellation as best effort backed by real transport timeouts and worker caps. Share one deadline from the start of the operation without resetting it per branch. Finally, client-side cancellation **never rolls back side effects on the server**—writes demand idempotency, operation tracking, and reconciliation.

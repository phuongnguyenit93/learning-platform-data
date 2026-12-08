# Time

## `timeout`: Limiting Wait Time and Choosing Fallback Behavior

In the **REACTIVE_PROGRAMMING** module, we learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. We practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When a processing step depends on a network call, database, or event stream, it may wait longer than the business allows. Reactor provides the **`timeout`** operator to set a wait-time limit and decide what the system should do when the source fails to emit a signal in time.

`timeout` can turn a slow operation into a `TimeoutException` error, or switch to an alternative Publisher such as a cache, a fallback service, or a default value. For `Mono`, the limit typically applies from subscription until the first signal or terminal signal. For `Flux`, a `Duration`-based timeout typically applies to the wait for the first signal and the silence interval between two consecutive elements. This distinction is critical: a stream emitting steadily can run indefinitely without timing out, even if total elapsed runtime has grown very long.

### Learning Objectives

After this lesson, you can:

- Explain when the timeout timer starts and resets in `Mono` and `Flux`.
- Distinguish time limits for a single signal wait, individual sub-calls, and an entire workflow.
- Use `timeout(Duration)` to emit an error and `timeout(Duration, fallback)` to switch to an alternative source.
- Combine `timeout` with `onErrorResume`, retries, and fallback Publishers.
- Choose a scheduler for the timer and understand the limits of cancellation.
- Test timeouts and fallbacks using `StepVerifier` with virtual time.
- Avoid common mistakes from placing `timeout` at the wrong position in a pipeline.

## 1. Why Limit Wait Time?

An asynchronous Publisher may fail to emit any signal for a long time. Possible causes include:

- A remote service responds slowly or loses connectivity.
- A database query is waiting on a lock or has exhausted the connection pool.
- A callback API fails to invoke success or error due to a bug in an integration library.
- An event stream emits no data for an extended period.
- An inner Publisher does not complete, forcing subsequent steps to wait.

Without a limit, a request can hold resources such as connections, memory, processing slots, and pending state longer than business requirements permit. A hung request can also block subsequent elements in a sequential pipeline like `concatMap`.

`timeout` establishes a clear time boundary. When the source fails to satisfy the signal condition before the deadline, the operator cancels the upstream subscription and executes the configured timeout behavior.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant T as timeout
    participant P as Source Publisher
    C->>T: subscribe
    T->>P: subscribe upstream
    Note over T,P: Start timer
    alt Source emits within limit
        P-->>T: onNext / onComplete
        T-->>C: forward source signal
    else Deadline exceeded
        T-xP: cancel upstream
        T-->>C: TimeoutException or subscribe fallback
    end
~~~

`timeout` is an application-side control signal. It does not prove that the remote system has not performed the operation. For example, a server may have already committed data successfully while the response was delayed; if the client times out and retries, it could create a duplicate operation. For writes, payments, or notifications, idempotency keys and state reconciliation mechanisms are required.

## 2. Basic Timeout with Mono

A `Mono<T>` emits at most one element and then finishes, completes empty, or emits an error. With `timeout(Duration)`, Reactor starts timing when a subscription occurs. If the `Mono` does not emit an appropriate signal before the deadline, downstream receives a timeout error.

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(Duration.ofSeconds(2));
~~~

In this example, if the source does not emit its first signal within two seconds, the resulting `Mono` emits a `java.util.concurrent.TimeoutException`.

Several cases should be distinguished:

- If the source emits a `Customer` within the limit, the value is forwarded and the `Mono` completes normally.
- If the source completes empty before the limit, the result remains an empty `Mono`; no timeout occurs.
- If the source emits an error before the limit, the original error is propagated downstream.
- If the source emits no signal at all, such as `Mono.never()`, a timeout occurs.
- If the source emits a value before the limit, the timeout waiting for the first signal has already been cancelled and the value is forwarded. `timeout(Duration)` on a `Mono` does not create a separate additional deadline for waiting on `onComplete` after that value.

Example of a Publisher that never emits:

~~~java
Mono<String> never = Mono.<String>never()
    .timeout(Duration.ofMillis(500));
~~~

When subscribed to, the resulting Publisher emits a timeout error after the configured duration. The actual firing time may drift slightly due to the scheduler, CPU load, and timer resolution; do not treat `timeout` as a real-time clock accurate to the exact millisecond.

## 3. Timeout with Flux: Idle Intervals Between Elements

With `Flux<T>`, a stream can emit many elements. When using `timeout(Duration)`, the deadline applies to waiting for the first element and is reset after every `onNext`. Because of this, the operator is commonly understood as an **idle timeout**: the stream times out if no new element arrives within the specified duration.

~~~java
Flux<Price> prices =
    marketData.priceUpdates(symbol)
        .timeout(Duration.ofSeconds(5));
~~~

If the first element arrives after more than five seconds, or if the gap between two consecutive elements exceeds five seconds, the stream emits a timeout error. If each element arrives less than five seconds apart, the stream can continue indefinitely without timing out.

Example of a source emitting three elements with different spacing:

~~~java
Flux<String> events =
    Flux.just("connected", "heartbeat", "updated")
        .delayElements(Duration.ofSeconds(2))
        .timeout(Duration.ofSeconds(3));
~~~

The gap between elements is two seconds, which is shorter than the three-second timeout, so the stream completes normally.

If the timeout is changed to one second, the wait between elements exceeds the limit and the stream errors before receiving all data.

**A `Flux` timeout is not a limit on the stream's total lifetime.** A stream can emit one event per second and keep running for hours without timing out when the idle timeout is five seconds.

## 4. Switching to an Alternative Publisher

In many situations, you do not want to return an error immediately when the primary source is slow. You can provide a fallback Publisher:

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(
            Duration.ofSeconds(2),
            customerCache.findById(customerId)
        );
~~~

If the primary source fails to emit within two seconds, Reactor cancels the primary source subscription and subscribes to the fallback Publisher. The fallback's result becomes the pipeline's result.

A fallback can be:

- A default value via `Mono.just(...)`.
- A cached result or read replica.
- A backup service.
- Another Publisher emitting a domain-specific error.
- An empty Publisher if the business allows no result.

Example using a default value:

~~~java
Mono<FeatureFlags> flags =
    configClient.load()
        .timeout(
            Duration.ofSeconds(1),
            Mono.just(FeatureFlags.safeDefaults())
        );
~~~

This works well when the default configuration is safe and the business accepts running with it. Do not use a default fallback to hide a critical failure if doing so causes the application to silently operate incorrectly.

### Fallbacks Should Be Created Lazily When Needed

If creating the fallback has side effects at pipeline assembly time, the Java expression is still evaluated according to normal evaluation rules. Use `Mono.defer` or `Flux.defer` when you want to construct the fallback Publisher only at the moment timeout occurs:

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(
            Duration.ofSeconds(2),
            Mono.defer(() -> customerCache.findById(customerId))
        );
~~~

The `defer` supplier is invoked only when the fallback is subscribed to. This avoids calling the cache or backup service when the primary source returns on time.

If the fallback itself also needs a time limit, put a separate timeout on the fallback:

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(
            Duration.ofSeconds(2),
            Mono.defer(() ->
                customerCache.findById(customerId)
                    .timeout(Duration.ofMillis(500))
            )
        );
~~~

Here the two-second limit applies to the primary source; the fallback has its own 500 ms limit. If the cache also fails to respond, the fallback's timeout error propagates downstream.

## 5. Classifying Timeouts and Choosing Fallback Behavior

Not every timeout should be handled the same way. Behavior should be chosen based on the type of work and the consequences when data does not arrive on time.

| Scenario | Commonly Considered Behavior | Reason |
|---|---|---|
| Reading data with a valid cache | Switch to cache | Preserves read experience when primary source is slow |
| Optional feature | Return a safe default value | Prevents secondary features from slowing the main flow |
| Critical write command | Report error and reconcile state | Do not assume the remote operation has not happened |
| Heartbeat stream | Report connection loss or reconnect | A silent period may indicate a disrupted connection |
| Calling a redundant service | Switch to replica/fallback | Maintains service within acceptable limits |
| Workflow exceeding time budget | Cancel and return appropriate error | Frees resources and meets SLOs |

A fallback does not necessarily succeed. If the alternative Publisher also emits an error, that error propagates downstream. If the fallback completes empty, the result will be empty. If the fallback emits a value, downstream receives that value as the pipeline's result.

Record timeouts with dedicated metrics, distinguishing them from connection errors, business errors, and empty responses. If all of them are converted into a default value without logging or metrics, the system can mask degradation of the primary service.

## 6. Handling TimeoutException with onErrorResume

Instead of passing a fallback directly into `timeout`, you can let `timeout` emit an error and handle it at a later step:

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(Duration.ofSeconds(2))
        .onErrorResume(
            TimeoutException.class,
            error -> customerCache.findById(customerId)
        );
~~~

This is useful when you need to distinguish timeouts from other errors. Only `TimeoutException` switches to the cache; authentication errors, data errors, or other connection errors still propagate downstream.

If you want to log while preserving the error:

~~~java
Mono<Customer> customer =
    customerClient.findById(customerId)
        .timeout(Duration.ofSeconds(2))
        .doOnError(TimeoutException.class, error ->
            metrics.recordCustomerTimeout()
        );
~~~

`doOnError` only observes the error; it does not replace or recover from it. Use `onErrorResume` when you want to switch to another Publisher; use `doOnError` when you want to record or observe it.

Avoid catching every error and returning a fallback if the business only permits falling back on timeout. A 401 error or invalid-data error should not be treated as "the service is slow".

## 7. Per-Call Timeouts and Whole-Workflow Timeouts

Where the operator is placed determines which part of the work is bounded.

### Bounding Individual Sub-Calls

~~~java
Flux<Result> results =
    requests.flatMap(request ->
        remoteClient.call(request)
            .timeout(Duration.ofSeconds(2)),
        16
    );
~~~

Each inner Publisher has its own two-second wait limit. A slow call can time out while other calls still complete. `flatMap` can continue processing other elements depending on the configured error and recovery policy.

When using `concatMap`, a per-inner timeout prevents a single call from holding the sequential turn forever:

~~~java
Flux<Result> results =
    requests.concatMap(request ->
        remoteClient.call(request)
            .timeout(Duration.ofSeconds(2))
    );
~~~

When an inner Publisher times out, by default the error can terminate the entire stream. If subsequent requests must continue, handle the timeout inside the mapper and convert it into an error result or appropriate fallback.

### Bounding an Entire Mono Workflow

~~~java
Mono<OrderReceipt> receipt =
    orderRepository.findById(orderId)
        .flatMap(inventoryService::reserve)
        .flatMap(paymentService::authorize)
        .timeout(Duration.ofSeconds(5));
~~~

A `timeout` at the end of the chain applies from when subscription starts until the `Mono` workflow emits a terminal signal. If the combined time to load the order, reserve inventory, and authorize payment exceeds five seconds, the workflow times out.

Placing a timeout on each individual step gives each step its own budget. For example, reading the order takes at most one second, reserving inventory at most two seconds, and authorizing payment at most three seconds; total time can exceed three seconds. Placing `timeout` at the end limits the total duration of the entire `Mono` chain.

### Bounding Total Duration of a Flux

For `Flux`, `timeout(Duration)` is an idle timeout, not an overall deadline. If you need to wait for the whole stream to complete within a duration, you can collect it into a `Mono` and apply a timeout:

~~~java
Mono<List<Event>> allEvents =
    eventSource.events()
        .collectList()
        .timeout(Duration.ofSeconds(10));
~~~

Here, the `Mono` emits the list only when the `Flux` completes. If the entire process has not finished within ten seconds, the `Mono` times out.

If the goal is to stop a running stream after a period of time and complete normally, you can use `take(Duration)`:

~~~java
Flux<Event> firstThirtySeconds =
    eventSource.events()
        .take(Duration.ofSeconds(30));
~~~

`take(Duration)` bounds the collection period and completes the stream; it does not emit `TimeoutException`. Choose `timeout` when exceeding the limit is an error condition or requires a fallback; choose `take` when you want the stream to end normally after a duration.

## 8. Timeout with Custom Signals

Beyond overloads taking a `Duration`, Reactor allows specifying Publishers that act as timers. This is useful when the initial wait time differs from the interval between subsequent elements.

~~~java
Flux<Event> events =
    eventSource.events()
        .timeout(
            Mono.delay(Duration.ofSeconds(5)),
            event -> Mono.delay(Duration.ofSeconds(2))
        );
~~~

In this example:

- The subscriber waits up to five seconds for the first signal.
- After each element, Reactor creates a new timeout Publisher with a two-second deadline.
- If the corresponding timeout Publisher signals before the source emits the next element, the stream times out.
- If the source emits in time, the old timer is replaced by the timer for the next element.

This makes it possible to model protocols whose startup time and heartbeat cadence differ. For example, a WebSocket connection might take a few seconds to emit its first event, but once connected, heartbeats must appear more frequently.

You can provide a fallback for this custom timeout form if you want to switch to another source when a timer Publisher signals. Make sure the timeout Publisher truly signals only upon expiration; if it completes or emits immediately, the primary source may time out right away.

## 9. Timer Scheduler

`timeout` requires a timer to detect when the deadline expires. Common overloads use Reactor's default scheduler. When explicit scheduler control is needed, a scheduler can be passed explicitly:

~~~java
Mono<Response> response =
    apiClient.fetch()
        .timeout(
            Duration.ofSeconds(2),
            Schedulers.parallel()
        );
~~~

The scheduler passed here handles scheduling the timeout check. It does not automatically move all upstream work onto that scheduler. If you need to control where the source or downstream executes, use `subscribeOn` or `publishOn` for their intended purpose.

In tests, virtual time lets you verify timeouts without real waiting. When using `StepVerifier.withVirtualTime`, create the Publisher inside the supplier so Reactor can apply the virtual scheduler before the pipeline is assembled.

Do not use a blocking scheduler for timers. A scheduler blocked by long-running tasks can delay timeout callbacks. For blocking tasks, isolate the blocking portion on `boundedElastic`; keep timers on an appropriate scheduler and monitor actual timer latency under load.

## 10. Combining Timeout with Retry

A timeout can be treated as a transient failure and retried, but you must weigh the consequences of re-executing the operation.

~~~java
Mono<Quote> quote =
    Mono.defer(() -> pricingClient.fetchQuote(productId))
        .timeout(Duration.ofSeconds(1))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(TimeoutException.class::isInstance)
        );
~~~

In this example, each resubscription creates a new request Publisher thanks to `defer`. Each call has a one-second limit. `Retry.backoff(2, ...)` allows at most two retries after the initial attempt, with increasing wait intervals. The filter retries only timeout errors.

Keep in mind:

- Retrying increases total wait time because each attempt has a timeout and a backoff delay.
- If a timeout occurs after the server has already executed the operation, retrying can duplicate side effects.
- Unbounded retries can amplify load when a service is already overloaded.
- Only retry recoverable failures and enforce a total time budget.
- For write operations, use idempotency keys or check state before resending.

Operator order changes what timeout means. In the example above, `timeout` sits before `retryWhen`, so each attempt has its own deadline; total duration across the entire chain can exceed one second. If an overall deadline is required, place an outer `timeout` after retry:

~~~java
Mono<Quote> quote =
    Mono.defer(() -> pricingClient.fetchQuote(productId))
        .timeout(Duration.ofSeconds(1))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .filter(TimeoutException.class::isInstance)
        )
        .timeout(Duration.ofSeconds(3));
~~~

The outer timeout bounds the total duration of the `Mono` workflow, including retries and backoff delays. For `Flux`, remember that a `Duration` timeout at the `Flux` level is still an idle timeout; to bound total completion time of a stream, apply the deadline to a `Mono` representing completion such as `collectList()`, or use a deadline mechanism suited to the requirement.

## 11. Cancellation When Timeout Occurs

When a timeout triggers, the operator sends cancellation upstream and then emits an error or subscribes to the fallback. This helps release resources if the source honors cancellation.

However, cancellation is only a signal. Three situations commonly arise:

1. **The source genuinely supports cancellation:** an HTTP client or driver can abort an in-flight request and release the connection.
2. **The source merely stops emitting to the Subscriber:** background work keeps running, though its results are no longer consumed.
3. **Side effects have already been committed:** the operation already committed on the server; cancellation cannot roll it back.

Therefore, a timeout must not be interpreted as "the server definitely hasn't done anything". For write commands, use a stable request ID or idempotency key across retries. When a client times out and the outcome is unknown, querying transaction status before resending may be necessary.

If a fallback is subscribed to after a timeout, the fallback has its own lifecycle within the resulting pipeline. Cancellation from the final Subscriber still propagates to the running fallback. If the fallback is also a remote request, give it its own timeout and an appropriate retry policy.

## 12. Testing Timeouts with StepVerifier

Do not use `Thread.sleep` to test timeouts because tests become slow and dependent on machine scheduling. Reactor Test supports virtual time.

### Testing Error-Emitting Timeout

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(5))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
~~~

The Publisher is created inside the supplier. After advancing virtual time by five seconds, the test verifies the timeout error.

### Testing Fallback

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(
                Duration.ofSeconds(3),
                Mono.just("cached")
            )
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(3))
    .expectNext("cached")
    .verifyComplete();
~~~

When the primary source fails to emit within three seconds, the fallback emits `"cached"` and completes.

### Testing Flux Idle Timeout

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
                Mono.delay(Duration.ofSeconds(1)).map(i -> "A"),
                Mono.delay(Duration.ofSeconds(4)).map(i -> "B")
            )
            .timeout(Duration.ofSeconds(2))
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(1))
    .expectNext("A")
    .thenAwait(Duration.ofSeconds(2))
    .expectError(TimeoutException.class)
    .verify();
~~~

After A is emitted, the next Publisher takes four seconds to emit B. The two-second idle timeout fires before B arrives. The test demonstrates that the timeout resets after each element.

Other important test cases:

- Source completes empty before the deadline; verify the result remains empty.
- Source emits an error before the deadline; verify the original error is preserved.
- Fallback also times out or emits an error; verify the fallback's error propagates downstream.
- Upstream cancellation is invoked on timeout; use a fake source that observes cleanup hooks.
- Retries execute the exact expected count and only retry permitted error types.
- Overall deadline is still enforced across multiple retries and backoffs.

## 13. Common Misconceptions

- **`Flux` timeout is a total duration limit:** `timeout(Duration)` on a `Flux` normally measures the wait for the first signal and the idle gap between elements.
- **Empty completion counts as a timeout:** `onComplete` before the deadline is normal completion, even with zero elements.
- **A fallback always succeeds:** a fallback Publisher may complete empty or error; its outcome propagates downstream like any Publisher.
- **A timeout proves the server never processed the request:** the server may have committed while the response was delayed or lost.
- **`timeout` automatically switches tasks to another scheduler:** the timer only controls when the timeout fires; use `subscribeOn`/`publishOn` separately if execution placement must change.
- **Two retries mean max total time equals one timeout:** each attempt can consume an entire timeout plus backoff; a separate overall deadline is needed.
- **`take(Duration)` is the same as `timeout(Duration)`:** `take` ends the stream normally after a duration; `timeout` emits an error or switches to a fallback when a signal is missing.
- **Placing `timeout` at the end of a `Flux` always bounds the entire stream:** it still measures idle gaps between elements; convert to a completion `Mono` or use an appropriate time-bounding operator.
- **Cancellation definitely halts side effects:** the library or remote system must support cancellation; already-committed operations do not roll back automatically.

## 14. Practice Exercise

An API for fetching payment status returns `Mono<PaymentStatus>`. The service requires:

- Wait at most 800 ms for the primary call.
- On timeout, attempt to read the status from cache.
- If the cache also fails to respond within 300 ms, return a timeout error so the API layer maps it to HTTP 503.
- Do not retry payment write operations because it is unknown whether the server already committed.

Design the pipeline and explain:

1. Write the `Mono<PaymentStatus>` using `timeout` to bound the primary source.
2. How do you ensure the cache is called only when the primary source times out?
3. Where do you place the separate timeout for the cache?
4. If the primary source returns a 401 or 404 error before 800 ms, is the cache called? Why?
5. Why should you not retry a payment write command merely because the client timed out?
6. If the API needs an overall response-time limit, where would you add an outer deadline?
7. Write a `StepVerifier.withVirtualTime` test for the case where the primary source times out and the cache returns a result.

**Hint:** use `timeout(Duration, Mono.defer(...))` to create the fallback lazily; inside the fallback, attach a separate `timeout(Duration)`. If you want to map timeouts to HTTP 503, do so at the API boundary layer. Switch to cache only when the error is specifically a timeout; do not swallow authentication or other business errors.

## Conclusion

`timeout` enforces a limit on waiting for signals and lets you choose between emitting `TimeoutException` or switching to an alternative Publisher. For `Mono`, a `Duration` timeout typically bounds the time from subscription to the first signal; for `Flux`, it typically bounds the wait for the first signal and the idle gap between elements. Operator placement determines whether the limit applies per call or to an entire workflow. When combining fallbacks, retries, and cancellation, consider idempotency, total deadlines, and whether sources truly support cancellation. Testing with virtual time verifies timeout behavior without relying on real-world waiting.

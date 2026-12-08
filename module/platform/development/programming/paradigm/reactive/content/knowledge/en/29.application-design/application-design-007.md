# Designing Cancellation, Timeouts, and Retries from the Start

A reactive pipeline needs clear answers for three situations: the caller no longer needs the result, a processing step waits too long, or an operation fails transiently and needs to be tried again. Cancellation stops work when a subscription is no longer needed; timeouts cap waiting duration; retries create a new subscription to re-run part of the pipeline. These three mechanisms are closely related yet have distinct semantics. Placing them in the wrong positions can keep requests running after clients disconnect, push total duration past deadlines, or execute side effects multiple times.

This lesson belongs to the **Application Design** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is designing subscription lifecycles, allocating deadlines, and determining precisely which work gets re-subscribed on retry.

After this lesson, you will be able to:

- Explain how cancellation propagates from downstream to upstream and its limits with external side effects.
- Tie cleanup to complete, error, and cancel using `using` or `usingWhen`.
- Use `timeout` to limit wait time and distinguish per-attempt timeouts from overall deadlines.
- Use `retry` or `retryWhen` with controlled attempt counts, backoff, and error filters.
- Understand that retries re-subscribe the `Publisher` upstream of the retry operator and can re-emit already emitted items.
- Distinguish cold and hot sources during retries.
- Protect write operations with idempotency and design cancellation, timeout, and retry tests with `StepVerifier`.

## 1. Three mechanisms protecting three different boundaries

| Mechanism | Triggered When | Primary Effect | Design Question |
|---|---|---|---|
| Cancellation | Downstream no longer needs data or actively cancels | Requests upstream to stop emitting and release resources | Which work can be stopped safely? |
| Timeout | No signal arrives within the specified duration | Cancels upstream source and emits a timeout error or switches to a fallback | Does the deadline apply to one step, one attempt, or the whole request? |
| Retry | Upstream emits an error matching the policy | Re-subscribes to the `Publisher` upstream of the retry operator | Which part re-runs, and is it safe to repeat? |

A single request can pass through all three mechanisms. For instance, a client requests an order; WebFlux calls an upstream service with a two-second timeout; on a transient network failure it retries once; if the client disconnects during backoff, cancellation stops the next attempt. If upstream already received a write request, client-side cancellation does not automatically undo server-side side effects.

```text
Client / downstream
       |
       | subscribe + request(n)
       v
  retry policy
       |
       v
  timeout per attempt
       |
       v
  remote Publisher

cancel:  downstream ---------------------------> upstream
signal:  upstream   ---------------------------> downstream
```

Data and terminal signals flow from upstream down to downstream. Cancellation travels upstream via `Subscription.cancel()`. Retry creates a new subscription when a matching error arrives; it is not a backward signal restoring prior state.

## 2. Cancellation is part of the Reactive Streams contract

When a subscriber calls `cancel()`, it signals that it no longer wants further signals from that subscription. The publisher should stop emitting data to that subscriber and free any releasable resources. Cancellation does not require the publisher to emit `onComplete` or `onError` afterward; a cancelled subscriber is no longer waiting for a terminal signal.

Cancellation can originate from several places:

- Client closes the connection or stops reading the response body.
- `timeout` cancels the source when the time limit expires.
- `take(n)` has received the required number of elements.
- `switchMap` switches to a new inner `Publisher` and cancels the previous one.
- A downstream pipeline is disposed or cancelled by the application.

For example, `take(3)` only needs three elements, so it cancels the source after receiving them:

```java
Flux<Long> firstThree = Flux.interval(Duration.ofMillis(100))
    .take(3);
```

The `interval` source does not need to keep emitting indefinitely after downstream receives three values. Cancellation bounds work and resources.

### Cancellation is best effort, not rollback

Cancellation does not guarantee that an external operation already started will be reversed. If an HTTP request has been sent, a database transaction has committed, or a message has been accepted by a broker, cancelling the subscription can only stop work that is still cancellable on the client/adapter side. It does not roll back actions already performed on another system.

For operations with side effects, use transactions, idempotency keys, workflow states, or appropriate compensation processes. Never treat cancellation as a business undo mechanism.

### Observing cancellation

`doOnCancel` runs when the subscription is cancelled; `doFinally` receives `SignalType.CANCEL`, `ON_COMPLETE`, and `ON_ERROR`:

```java
Flux<Event> events = eventSource
    .doOnCancel(() -> metrics.increment("events.cancelled"))
    .doFinally(signal -> log.debug("Stream ended: {}", signal));
```

These hooks are suitable for recording metrics or logs. Do not use them as the primary mechanism to await asynchronous cleanup; `doFinally` is a synchronous callback and does not accept a cleanup `Publisher`.

## 3. Tie cleanup to the subscription lifecycle

If a pipeline opens a cursor, file, connection, or lease, that resource must be closed on complete, error, and cancel. Putting cleanup only in `doOnComplete` misses the error and cancellation paths.

### `using` for synchronous cleanup

```java
Flux<Row> rows = Flux.using(
    cursorFactory::open,
    Cursor::rows,
    Cursor::close
);
```

The resource is created on subscribe, used to build the data `Publisher`, and cleaned up when the `Publisher` finishes or is cancelled. Each subscription gets its own resource lifecycle.

### `usingWhen` for asynchronous cleanup

```java
Flux<Row> rows = Flux.usingWhen(
    connectionFactory.create(),
    connection -> connection.createStatement(SQL).execute(),
    connection -> connection.close(),
    (connection, error) -> rollbackAndClose(connection, error),
    connection -> rollbackAndClose(connection, null)
);
```

`usingWhen` lets you declare separate cleanup publishers for complete, error, and cancel. The callbacks return `Publisher`s so Reactor can subscribe and coordinate them with termination. Exact transaction/connection API names depend on the driver; the snippet above illustrates the management structure.

If a client disconnects while a stream is reading, cancellation propagates back to the source and the cancel cleanup callback executes. For transactions, the typical policy is to roll back and close the connection; handle rollback failures too so the connection is still released.

## 4. `timeout`: bounding wait time

`timeout(Duration)` emits `TimeoutException` if the `Publisher` emits no signal within the specified interval. For `Mono`, this is typically the deadline to wait for a single result. For `Flux`, timeout applies to the interval waiting for the next signal: after each `onNext`, the wait window resets for the following element.

```java
Mono<Product> product = productClient.find(productId)
    .timeout(Duration.ofSeconds(2));

Flux<PriceUpdate> updates = priceFeed.stream()
    .timeout(Duration.ofSeconds(15));
```

- `product` times out if it emits no result within two seconds.
- `updates` times out if no subsequent signal arrives within 15 seconds. A stream can still run longer than 15 seconds in total if it keeps emitting steadily.

When a timeout triggers, Reactor cancels the upstream subscription and emits the timeout error downstream. Cancellation helps stop remaining cancellable work, though it does not guarantee the remote server has stopped processing the request.

### Timeout with a fallback Publisher

The fallback overload switches to another `Publisher` when the timeout expires:

```java
Mono<Product> product = productClient.find(productId)
    .timeout(
        Duration.ofSeconds(2),
        productCache.find(productId)
    );
```

When the primary source times out, the cache source is subscribed to. If the cache also errors, the cache error propagates downstream. If the fallback can take a long time, apply an appropriate deadline to the whole request; do not let fallbacks consume unbounded extra time.

### Timeout is not time-based completion

`take(Duration)` stops and completes the stream normally after a period; `timeout(Duration)` emits an error if no signal arrives in time. The two behaviors differ:

```java
// Completes normally after 5 seconds.
Flux<Event> sample = eventSource.take(Duration.ofSeconds(5));

// Emits TimeoutException if 5 seconds pass without the next signal.
Flux<Event> guarded = eventSource.timeout(Duration.ofSeconds(5));
```

Choose based on the contract: an observation window ending normally is different from an unresponsive dependency.

## 5. Multi-layer timeouts and overall deadlines

In web applications, an operation can wait at multiple layers:

| Limit Type | Scope | Example |
|---|---|---|
| Connect timeout | Transport connection setup | Bounding time to open a connection to upstream. |
| Response/read timeout | Waiting for response or bytes on connection | Detecting a dependency that stopped responding. |
| Publisher timeout | Waiting for reactive signals | Bounding a `Mono` or silent gaps on a `Flux`. |
| Request deadline | Entire API processing | Bounding total time from request receipt to response completion. |

Suppose an API has a three-second overall deadline. If authentication takes 200 ms, calling service A takes up to one second, calling service B takes up to one second, and serializing/writing the response needs the remainder, each layer must have a budget smaller than the total deadline. Setting a three-second timeout on each sequential dependency can cause the request to exceed three seconds multiple times over.

### Per-attempt timeout vs. total retry timeout

Where `timeout` sits relative to `retryWhen` changes its meaning:

```java
// Each attempt has its own timeout.
Mono<Response> perAttempt = client.call()
    .timeout(Duration.ofSeconds(1))
    .retryWhen(Retry.max(2));

// Deadline covers the entire retry chain.
Mono<Response> overall = client.call()
    .retryWhen(Retry.max(2))
    .timeout(Duration.ofSeconds(3));
```

In the first pipeline, each re-subscription to the source gets a one-second timeout. Total elapsed time can exceed one second because there are multiple attempts plus potential backoff. In the second pipeline, `timeout` sits outside retry, so it bounds both attempts and delays between them; after three seconds, the subscription for the entire chain is cancelled.

In production, both are often needed: transport/attempt timeouts to detect a hung call, and an overall deadline so requests do not breach SLOs. Ensure the overall deadline exceeds the budget of a single attempt and backoff while staying within the request budget.

## 6. `retry`: re-subscribing to a Publisher after error

`retry` does not resume from the exact failed instruction or element. It re-subscribes to the `Publisher` upstream of the retry operator. For cold sources, a new subscription normally re-runs the source work from the beginning.

```java
Mono<User> user = Mono.fromCallable(() -> legacyClient.loadUser(userId))
    .retry(2);
```

If the first and second attempts fail, the third may succeed. `retry(2)` permits up to two retries after the initial subscription, meaning at most three total subscriptions.

`retry()` without arguments allows unlimited attempts; never use unbounded retries on web requests or dependencies without a stopping policy. A continuously failing source can generate load and hold requests forever.

### `retryWhen` with backoff and error filtering

`retryWhen` lets you configure attempt counts, delays, and which error types qualify for retry:

```java
Mono<Response> response = client.call()
    .retryWhen(Retry.backoff(3, Duration.ofMillis(100))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(TransientNetworkException.class::isInstance));
```

Illustrated policy:

- Up to three retries after the initial call.
- Backoff starts at 100 ms and grows exponentially.
- Maximum backoff capped at two seconds.
- Jitter spreads retry timing across clients, reducing the risk of synchronized retry bursts.
- Only `TransientNetworkException` is retried.

Do not retry every exception. Validation errors, authorization errors, business `404`s, or rejections from bulkheads/circuit breakers will not heal on retry. Retries are only for transient failures and operations safe to repeat.

### When retries are exhausted

When retry exhaustion happens, Reactor defaults to emitting a retry-exhausted error linked to the last failure. You can customize the final exception with `onRetryExhaustedThrow`:

```java
Retry retryPolicy = Retry.backoff(3, Duration.ofMillis(100))
    .filter(TransientNetworkException.class::isInstance)
    .onRetryExhaustedThrow((spec, signal) -> signal.failure());

Mono<Response> response = client.call()
    .retryWhen(retryPolicy);
```

This example propagates the last failure as the final error. Choose how to represent exhaustion based on the API contract; a controller might map the final error to `503` or `504` depending on root cause and service role.

## 7. Retry only repeats what precedes the retry operator

The placement of `retryWhen` defines the boundary that gets re-subscribed:

```java
Mono<Result> result = source
    .doOnSubscribe(s -> log.info("source subscribed"))
    .map(this::transform)
    .retryWhen(retryPolicy)
    .doOnNext(this::publishMetric);
```

When an error occurs before `retryWhen`, Reactor re-subscribes to `source -> doOnSubscribe -> map`. Side effects before retry may execute multiple times. `doOnNext` after retry only receives items forwarded by the retry operator; however, with `Flux`, elements already emitted during an earlier failed attempt have already reached downstream and cannot be retracted.

This is especially important for `Flux`:

```java
Flux<String> events = Flux.concat(
        Flux.just("A", "B"),
        Flux.error(new IOException("connection lost"))
    )
    .retry(1);
```

Because the cold source restarts from the beginning, downstream can receive `A`, `B` from the first attempt, then `A`, `B` from the retry, and finally the terminal error. Retry does not erase items emitted before the error. If downstream already wrote records or sent messages during the first attempt, the retry can produce duplicates.

### `defer` and `fromCallable` to create fresh work per subscription

If a fresh request or `Publisher` must be created for each attempt, defer creation with `defer`:

```java
Mono<Response> response = Mono.defer(() ->
        webClient.get()
            .uri("/resource/{id}", resourceId)
            .retrieve()
            .bodyToMono(Response.class)
    )
    .retryWhen(retryPolicy);
```

`defer` invokes the supplier for every subscription, including every retry. This ensures a fresh per-attempt `Publisher`. Conversely, if an eager API is invoked before wrapping in `Mono.just(value)`, retries will merely replay the same precomputed value rather than repeating the original call.

## 8. Cold vs. hot sources during retry

Retry works by re-subscribing, but the outcome depends on the source type:

| Source | Behavior on Retry | Risk |
|---|---|---|
| Cold Publisher | Each subscription normally restarts work from the beginning | Side effects or previously emitted items may repeat. |
| Hot Publisher | New subscription only receives signals from the moment it joins | Items emitted during teardown/backoff may be missed. |
| Cached/replayed Publisher | May replay stored data instead of querying the source again | May serve stale data or skip making a fresh request as expected. |

Never assume retry always "re-calls the server from scratch" or always replays every item. Identify whether the source is cold, hot, shared, or replayed. For hot event streams, retrying may only resume listening from the current instant; if zero event loss is required, use offsets, cursors, or broker replay mechanisms.

## 9. Protect side effects with idempotency

Retrying a read operation is usually easier to keep safe than retrying a write. Yet even reads can incur cost or hit rate limits. For write commands, the dangerous scenario is when the server executed the action, but the response was lost before reaching the client. The client sees a timeout and retries, causing the action to run a second time.

Example payment creation:

```java
Mono<PaymentResult> createPayment(PaymentCommand command) {
    return paymentClient.create(
        command,
        command.idempotencyKey()
    );
}
```

The server or payment provider must store the idempotency key and return the result of the same logical request when receiving a duplicate key. Adding `retryWhen` on the client without idempotency is not enough to prevent duplicate transactions.

For a `Flux` that emitted partial data before failing, consider:

- Using event IDs or sequence numbers so downstream can deduplicate.
- Committing offsets/checkpoints after successful processing.
- Placing transactions at the right batch or business-unit boundary.
- Avoiding irreversible side effects until the unit of work is known complete, if business rules require atomicity.

## 10. Combining timeout, retry, and fallback

A pipeline commonly has three layers: timeout to bound each call, retry for transient failures, and fallback when retries are exhausted or a circuit breaker rejects calls.

```java
Mono<Product> loadProduct(String id) {
    Mono<Product> primary = Mono.defer(() ->
            webClient.get()
                .uri("/products/{id}", id)
                .retrieve()
                .bodyToMono(Product.class)
        )
        .timeout(Duration.ofSeconds(1))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isTransientFailure));

    return primary
        .timeout(Duration.ofSeconds(3))
        .onErrorResume(error -> productCache.find(id));
}
```

The illustrated pipeline includes:

1. `defer` creates a new request `Publisher` per subscription.
2. A one-second timeout bounds each attempt.
3. `retryWhen` retries up to two times with backoff for transient errors.
4. An outer three-second timeout bounds the entire retry chain.
5. If the primary chain fails or exceeds the overall deadline, fallback reads from the cache.

In production code, do not fall back on every error when security or business errors exist. Filter error types appropriately, give the cache its own timeout if needed, and verify the cache enforces the same tenant/security policies. Also budget deadlines so the fallback still has time to run.

### Order of fallback and retry matters

```java
source
    .retryWhen(retryPolicy)
    .onErrorResume(this::fallback);
```

This is the usual order: retry the primary source first, and only switch to the fallback if retries are exhausted and still failing.

If fallback is placed before retry:

```java
source
    .onErrorResume(this::fallback)
    .retryWhen(retryPolicy);
```

retry can also apply to the fallback `Publisher` if the fallback errors. This can re-invoke the backup source under the same policy, even though the intent was only to retry the primary dependency. Place retry tightly around the region that needs retrying.

## 11. Backoff, jitter, and retry storms

If many clients hit the same outage and all retry after an exact 100 ms, they can resend requests simultaneously. This triggers a retry storm, overloading a recovering dependency right as it comes back up.

Increasing backoff and jitter spread attempts out:

```java
Retry retryPolicy = Retry.backoff(3, Duration.ofMillis(100))
    .maxBackoff(Duration.ofSeconds(3))
    .jitter(0.5)
    .filter(TransientNetworkException.class::isInstance);
```

In addition, you should:

- Cap the number of retries.
- Cap the total deadline.
- Respect `Retry-After` if the API provides it and the client supports it.
- Avoid retrying errors caused by an OPEN circuit breaker or a full bulkhead.
- Track retry counts and post-retry success rates.
- Consider circuit breakers/bulkheads to protect dependencies during prolonged outages.

Retries add extra load to dependencies. When a system is overloaded, reducing retry counts or failing fast is often better than keeping up retries.

## 12. Testing cancellation with StepVerifier

`StepVerifier` can actively cancel a subscription. Use hooks to confirm the source received cancellation:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source)
    .expectNext(0L)
    .thenCancel()
    .verify();

assertThat(cancelled).isTrue();
```

The test does not need to wait for the source to complete on its own. After receiving the first element, the verifier cancels and confirms the upstream hook ran.

### Testing timeouts with virtual time

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
```

Virtual time allows testing timeouts without waiting five real seconds. Create the `Publisher` inside the `withVirtualTime` supplier so the virtual scheduler is installed at the right moment.

## 13. Testing retries and subscription counts

Use `AtomicInteger` to verify a cold source is invoked multiple times:

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> source = Mono.fromCallable(() -> {
        int attempt = attempts.incrementAndGet();
        if (attempt < 3) {
            throw new IOException("temporary failure");
        }
        return "ok";
    })
    .retry(2);

StepVerifier.create(source)
    .expectNext("ok")
    .verifyComplete();

assertThat(attempts.get()).isEqualTo(3);
```

The source is subscribed to three times: once initially and twice on retry. This verifies retry behavior more clearly than checking only the final value.

### Testing `Flux` re-emitting items after retry

```java
StepVerifier.create(
        Flux.concat(
                Flux.just("A", "B"),
                Flux.error(new IOException("failed"))
            )
            .retry(1)
    )
    .expectNext("A", "B", "A", "B")
    .expectError(IOException.class)
    .verify();
```

This test confirms that `A` and `B` from the first attempt are not retracted. When the cold source re-subscribes, they emit again before the final error. That is why downstream side effects must be idempotent or have deduplication.

### Testing selective error retries

```java
StepVerifier.create(
        Mono.<String>error(new IllegalArgumentException("invalid"))
            .retryWhen(Retry.max(3)
                .filter(TransientNetworkException.class::isInstance))
    )
    .expectError(IllegalArgumentException.class)
    .verify();
```

Validation errors do not match the filter and are not retried. Testing error filtering is just as important as testing attempt counts.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating cancellation as rollback | External side effects may already be complete even after client cancels. | Use transactions, idempotency, or compensation workflows. |
| Cleaning up only in `doOnComplete` | Errors or cancellations can leak resources. | Use `using` or `usingWhen`. |
| Using `timeout` without considering overall deadline | Retries can push total time past the request budget. | Place per-attempt timeouts and an overall timeout in the right positions. |
| Thinking `Flux.timeout` caps total duration | A steadily emitting stream can still run indefinitely. | Understand timeout as inter-signal wait; enforce a separate overall deadline. |
| Unbounded retries | Requests can hold resources indefinitely and generate continuous load. | Bound retry count, backoff, and overall deadline. |
| Retrying all exceptions | Repeats validation, auth, or programming errors. | Use filters strictly for transient errors. |
| Retrying non-idempotent write operations | Creates duplicate transactions or messages. | Use idempotency keys and verify state. |
| Thinking retry erases previously emitted `Flux` items | Downstream may receive duplicate items and repeat side effects. | Use sequence/deduplication or checkpointed processing. |
| Placing retry before fallback without checking scope | The fallback `Publisher` may also be retried unintentionally. | Place retry tightly around the source being retried. |
| Retrying `CallNotPermittedException` or `BulkheadFullException` | Adds extra load when the system is intentionally shedding requests. | Fall back or return an overload error; do not retry immediately. |
| Assuming cancellation always stops a remote server | The server may have already received and be executing the request. | Enforce server-side deadlines and idempotency for side effects. |

## 15. Checklist for designing cancellation, timeouts, and retries

Before deploying a pipeline to production, verify:

- Who can cancel the subscription, and does cancellation propagate to the source?
- Are resources cleaned up on complete, error, and cancel?
- Which side effects cannot be undone after cancellation?
- Do timeouts apply to connection setup, per-attempt, idle gaps, or the overall deadline?
- Is `Flux.timeout` mistakenly assumed to cap total duration?
- Are retries restricted to transient failures with a maximum attempt limit?
- Are backoff and jitter configured to prevent retry storms?
- Is the retried `Publisher` cold, hot, or shared; will a new subscription restart from the beginning?
- Can a `Flux` re-emit elements emitted before an error?
- Are side effects idempotent or protected by deduplication/checkpoints?
- Are retries and fallbacks positioned around the right `Publisher` boundaries?
- Does the overall deadline leave enough room for retries, backoff, and fallback?
- Do tests verify cancellation, timeouts, subscription counts, non-retried errors, and duplicate emissions?

Cancellation stops consumption when downstream no longer needs data; timeouts turn excessive waiting into a bounded decision; retries create fresh subscriptions for selected parts of the pipeline. Proper design defines clear boundaries for each mechanism, binds resource cleanup to the subscription lifecycle, and protects side effects from repeated execution. When deadlines, backoff, idempotency, and cancellation are tested together, reactive applications can recover from failures while respecting time and resource bounds.

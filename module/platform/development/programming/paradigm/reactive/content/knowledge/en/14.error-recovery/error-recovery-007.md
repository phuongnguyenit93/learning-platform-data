# Limiting Attempts, Exponential Backoff, and Random Jitter

In the **Errors and Recovery** chapter, this lesson shows how to let a reactive operation retry transient errors while controlling the number of attempts and the wait time between resubscriptions. When many clients call a disrupted service simultaneously, immediate retries can overload the system further. Bounded retry policies, exponential backoff, and jitter help reduce that pressure.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." In Reactor, we define a retry policy with `Retry` and attach it to a publisher using `retryWhen`.

## 1. Retry Means Resubscribing to the Upstream Publisher

When an upstream publisher emits `onError`, the error signal normally ends the current subscription. A retry operator can resubscribe to upstream to perform the operation again. If the new subscription succeeds, data flows downstream; if it still fails and the policy allows, Reactor can keep trying.

```java
Mono<String> response =
    Mono.defer(() -> remoteClient.fetchProfile(userId))
        .retry(2);
```

With `retry(2)`, Reactor allows at most two resubscriptions after the initial attempt. If all three executions fail, the final error is forwarded downstream. `retry(2)` retries immediately without adding wait intervals.

Distinguish:

- **Initial attempt:** the first subscription to the source publisher.
- **Retry:** each resubscription after upstream emits an error.
- **Maximum total executions:** the initial attempt plus allowed retries.

Therefore, a retry limit of 3 usually means up to 4 total executions when counting the initial run. When reading a retry configuration API, verify whether the parameter counts retries or total attempts to avoid misconfiguring your budget.

Retry does not automatically turn a failing operation into a succeeding one. It only re-runs the source publisher according to a policy. If the error is caused by invalid input data or missing user permissions, retrying generally will not help.

## 2. Limiting Attempts with `Retry`

Reactor provides built-in policies in `reactor.util.retry.Retry`. When an operation only needs a cap on retries without delays, use `Retry.max`:

```java
Mono<Profile> profile =
    Mono.defer(() -> profileClient.fetch(userId))
        .retryWhen(Retry.max(2));
```

This policy permits at most two retries after the first attempt. If upstream keeps failing after exhausting attempts, retry terminates with an error indicating exhaustion; you can customize the final emitted error with `onRetryExhaustedThrow`.

To add a fixed delay between attempts, use `Retry.fixedDelay`:

```java
Mono<Profile> profile =
    profileClient.fetch(userId)
        .retryWhen(
            Retry.fixedDelay(3, Duration.ofMillis(500))
        );
```

Each retry waits 500 milliseconds. The number 3 is the maximum retry count; including the initial execution, there can be up to four upstream calls.

Bounded policies are essential to prevent infinite retries. Every retry can consume connections, threads, quotas, or target-service resources. If an operation cannot succeed within a reasonable budget, the system must terminate and hand the error to a higher layer.

## 3. Exponential Backoff: Growing Wait Intervals Exponentially

If many requests fail together and retry immediately or after a short fixed delay, they can keep piling onto an overloaded service. Exponential backoff progressively increases the wait time between attempts.

Use `Retry.backoff(maxAttempts, minBackoff)` to construct this policy:

```java
Retry retryPolicy =
    Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0d);
```

In this configuration:

- `3` is the maximum number of retries after the initial execution.
- `200 ms` is the base backoff interval for the first retry.
- Subsequent wait intervals grow exponentially.
- `maxBackoff(2 seconds)` sets an upper cap on the wait interval.

Ignoring jitter for clarity, the base delay sequence follows 200 ms, 400 ms, 800 ms, 1,600 ms, capped at the configured maximum. These are intervals between resubscriptions, not individual request execution times.

Attach the policy to a publisher:

```java
Mono<Inventory> inventory =
    Mono.defer(() -> inventoryClient.findBySku(sku))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
        );
```

For a single-value source, downstream receives the result once one execution succeeds. If all attempts fail, the error propagates according to the retry policy. Exponential backoff gives the target service breathing room to recover between calls.

## 4. Jitter: Adding Random Spread Across Clients

Growing backoff alone can still cause many clients to retry at the exact same moment. For instance, thousands of requests failing at once and waiting 200 ms can produce another synchronized wave of calls. This phenomenon is commonly called a *thundering herd*.

Jitter adds random variance to backoff intervals to spread out retry timing. In Reactor, configure it via `jitter(factor)` on a backoff policy:

```java
Retry retryPolicy =
    Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5);
```

The jitter factor ranges from 0 to 1. A factor of 0 disables randomness; larger factors introduce wider variance around the computed backoff. Actual delays remain subject to the policy's limits.

The illustrative table below conveys the idea rather than a fixed retry schedule:

| Retry Attempt | Base Backoff (No Jitter) | With Jitter |
|---|---:|---|
| 1 | 200 ms | Shifted around base interval |
| 2 | 400 ms | Shifted around base interval |
| 3 | 800 ms | Shifted around base interval |
| Subsequent attempts | Grows up to limit | Still bounded by max backoff |

Do not write tests asserting an exact delay duration when jitter is enabled, because delays are randomized. When you need predictable timing in tests, set `jitter(0d)`.

## 5. Retry Only Potentially Transient Errors

Not every failure should be retried. Validation errors, data errors, or business errors generally cannot be resolved by resending the same request. Filter allowed error types with `filter`:

```java
Mono<PaymentReceipt> receipt =
    Mono.defer(() -> paymentGateway.authorize(command))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(300))
                .maxBackoff(Duration.ofSeconds(3))
                .jitter(0.5)
                .filter(this::isTransientFailure)
        );
```

The `isTransientFailure` method can recognize errors such as temporary connection loss, timeouts, or recoverable server responses. Errors failing the filter propagate downstream immediately without consuming remaining retry attempts.

Example of a simple classifier:

```java
boolean isTransientFailure(Throwable error) {
    return error instanceof IOException
        || error instanceof TimeoutException
        || error instanceof ServiceUnavailableException;
}
```

In real applications, match the actual exception types emitted by your network clients and libraries. Avoid classifying solely by error message strings when structured error types or status codes are available.

If upstream emits a non-retryable error, the retry policy stops trying. This ensures unrecoverable failures fail fast and preserves business error semantics.

## 6. Tracking Each Retry and Handling Exhaustion

You can attach observation callbacks to a policy via `doBeforeRetry` or `doAfterRetry`. `RetrySignal` exposes the triggering failure and the number of retries performed so far.

```java
Mono<Profile> profile =
    Mono.defer(() -> profileClient.fetch(userId))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isTransientFailure)
                .doBeforeRetry(signal ->
                    log.warn(
                        "Next retry #{} after error type {}",
                        signal.totalRetries() + 1,
                        signal.failure().getClass().getSimpleName()
                    )
                )
        );
```

Placing the client call inside `Mono.defer` ensures each upstream subscription re-invokes the publisher factory. This helps when a client method eagerly kicks off work on invocation. Even if the client is already lazy, `defer` makes per-attempt publisher creation explicit.

When retries are exhausted, Reactor by default emits an exhaustion exception wrapping the last failure. To preserve and emit the last failure directly, configure `onRetryExhaustedThrow`:

```java
Mono<Profile> profile =
    Mono.defer(() -> profileClient.fetch(userId))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
                .jitter(0.5)
                .filter(this::isTransientFailure)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()
                )
        );
```

This configuration forwards the final underlying error downstream once attempts are exhausted. Choose how to emit the final failure based on your application's API contract: some callers need to know retries were exhausted, while others expect the original error type for downstream mapping.

Retry logs should contain operational context such as error type, retry count, and correlation ID. Avoid logging tokens, personal data, or sensitive request contents.

## 7. Retries Can Repeat Side Effects: Designing for Idempotency

Retry operates by resubscribing to the upstream publisher. Thus, everything upstream of `retryWhen` can execute again. This is especially critical for writes, charges, email notifications, or order creation.

For instance, if a payment request was processed on the server but the response was lost on the wire, the client may time out and resend. If the server does not recognize duplicate requests, the customer may be charged twice.

For operations with side effects, design for idempotency. A common approach is creating a stable idempotency key for a logical business request and sending the same key across all retry attempts:

```java
Mono<PaymentReceipt> authorize(PaymentCommand command) {
    String idempotencyKey = command.idempotencyKey();

    return Mono.defer(() ->
            paymentGateway.authorize(command, idempotencyKey)
        )
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(500))
                .maxBackoff(Duration.ofSeconds(2))
                .filter(this::isTransientFailure)
        );
}
```

The idempotency key must represent the same business operation across every attempt. Never generate a fresh key inside the function re-invoked on each retry, as the server would treat each request as distinct.

With `Flux`, pay close attention to data already emitted before an error. When retry resubscribes to the source, items emitted prior to the error can be emitted again. For example, a source emits A and B then errors; resubscription may emit A and B again before continuing. Downstream may then observe A, B, A, B. If each item triggers a write or notification, deduplicate or tighten the retry boundary around the retryable step.

Do not place non-idempotent side effects upstream of a retry without defining how partial results and duplicate requests are handled.

## 8. Combining Retry with Timeouts and Time Budgets

Retries cap attempt counts, yet total elapsed time can still grow long. Total execution time equals the duration of each call plus the backoff intervals between calls.

There are two distinct needs:

- **Per-attempt timeout:** no single attempt may hang too long. Place `timeout` inside the retried publisher.
- **Overall pipeline timeout:** total time from subscriber start to result must stay within budget. Place `timeout` after `retryWhen`.

Example bounding each attempt:

```java
Mono<Response> perAttemptTimeout =
    Mono.defer(() -> remoteClient.call())
        .timeout(Duration.ofSeconds(2))
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
        );
```

Each retry resubscribes to the publisher with a two-second timeout, so the per-attempt timer resets on each try.

Example bounding the entire retry sequence:

```java
Mono<Response> totalBudget =
    Mono.defer(() -> remoteClient.call())
        .retryWhen(
            Retry.backoff(3, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(2))
        )
        .timeout(Duration.ofSeconds(8));
```

A timeout placed after retry applies to the entire retry sequence. If eight seconds elapse without a result, the pipeline fails with a timeout error. Choose a budget large enough to cover expected request durations and backoff waits.

If the subscriber cancels while waiting during backoff, the retry is cancelled and the next attempt never starts. Cancellation should propagate properly into the client to free active resources.

## 9. Testing Retries with Virtual Time

Do not use `Thread.sleep` to test backoff. `StepVerifier.withVirtualTime` lets you advance a virtual clock to verify execution counts and retry timing without real-time waiting.

The following example simulates two transient failures followed by success on the third attempt:

```java
AtomicInteger attempts = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
    Mono.defer(() -> {
        int attempt = attempts.incrementAndGet();

        if (attempt < 3) {
            return Mono.error(new IOException("temporary"));
        }

        return Mono.just("OK");
    }).retryWhen(
        Retry.backoff(3, Duration.ofSeconds(1))
            .maxBackoff(Duration.ofSeconds(4))
            .jitter(0d)
    )
)
.thenAwait(Duration.ofSeconds(3))
.expectNext("OK")
.verifyComplete();

assertEquals(3, attempts.get());
```

Because jitter is disabled, the two retries occur after about one second and two seconds. Total virtual time to advance is three seconds; the third execution succeeds. The counter confirms three total subscriptions to the source.

You can test exhaustion using an always-failing publisher:

```java
StepVerifier.withVirtualTime(() ->
    Mono.<String>error(new IOException("temporary"))
        .retryWhen(
            Retry.backoff(2, Duration.ofSeconds(1))
                .maxBackoff(Duration.ofSeconds(4))
                .jitter(0d)
                .onRetryExhaustedThrow(
                    (spec, signal) -> signal.failure()
                )
        )
)
.thenAwait(Duration.ofSeconds(3))
.expectErrorMatches(error ->
    error instanceof IOException
        && "temporary".equals(error.getMessage())
)
.verify();
```

With two retries, the chain executes three times: the initial run plus two resubscriptions. The test advances virtual time past two wait intervals, then verifies the final error propagates downstream.

Construct the publisher inside the supplier passed to `withVirtualTime` so the virtual scheduler is installed before pipeline assembly. Set jitter to 0 when testing exact backoff schedules; other tests can verify jitter is enabled without depending on a fixed random delay.

## 10. Choosing a Policy and Avoiding Common Mistakes

| Need | Choice | Behavior |
|---|---|---|
| Retry immediately, bounded attempts | `Retry.max(n)` | No backoff added |
| Fixed wait between retries | `Retry.fixedDelay(n, duration)` | Wait interval does not grow |
| Grow wait intervals exponentially | `Retry.backoff(n, minBackoff)` | Exponentially increasing backoff |
| Cap maximum wait interval | `maxBackoff(duration)` | Caps backoff growth |
| Spread retry timing across clients | `jitter(factor)` | Adds random variance |
| Retry only transient errors | `filter(predicate)` | Non-matching errors propagate immediately |
| Customize error when exhausted | `onRetryExhaustedThrow(...)` | Controls the final emitted error |

Common design mistakes:

- **Confusing retry count with total executions.** `maxAttempts` counts resubscriptions; include the initial attempt when calculating totals.
- **Retrying every error type.** Business, auth, or bad-data errors generally cannot recover by resending. Filter for potentially transient failures.
- **Using backoff without caps.** Always consider `maxBackoff` and an overall time budget.
- **Omitting jitter when many clients retry.** Clients can synchronize retries and create load spikes.
- **Ignoring repeated side effects.** Retry resubscribes upstream; write operations need idempotency keys or deduplication.
- **Retrying an entire `Flux` after partial emissions.** Items emitted before the error can reappear; define retry boundaries and duplicate handling.
- **Using retry instead of fallback.** Retry re-runs the source; `onErrorResume` switches to another publisher. Choose based on recovery goal.
- **Not testing exhaustion and cancellation.** Verify call counts, final errors, and behavior when downstream cancels during backoff.

## 11. Practice Exercise

A reservation service calls an inventory system to hold stock. The inventory system occasionally returns timeouts or temporary unavailability errors. Invalid data errors and product-not-found errors must be returned immediately.

Build a publisher satisfying these requirements:

1. Perform the initial call and allow up to three retries.
2. Start backoff at 250 milliseconds, growing exponentially without exceeding three seconds.
3. Enable jitter so multiple requests do not retry at the exact same instant.
4. Retry only timeouts and transient service errors.
5. Record the retry count along with the error type without logging sensitive data.
6. When retries are exhausted, preserve the last error so the API layer can classify the response.
7. Ensure the reservation request carries a stable idempotency key across all retries.
8. Set a per-attempt timeout and an overall time budget for the full chain.

Use `StepVerifier.withVirtualTime` to test success on the third attempt, exhaustion, and non-retryable errors. Explain why jitter must be disabled in tests checking exact timing schedules, and why a `Flux` that emitted data prior to an error may replay those elements upon retry.

A solid retry policy answers which errors are retried, how many times at most, how long to wait, how retry timing is spread out, and how side effects are protected.

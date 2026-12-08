# Timeout, Cancellation, and Recovery Policies

## Why Design Timeout, Cancellation, and Recovery Together?

A reactive pipeline commonly calls remote services, queries databases, reads from message brokers, or waits for an event source. These operations can be slow, hang, fail temporarily, or become unnecessary when a user navigates away. If an application handles only normal success and generic errors, it may hold resources too long, retry uncontrollably, or continue working after the result has lost value.

In Project Reactor, three related mechanisms serve distinct purposes:

- **Timeout** sets a limit on waiting time. When an expected signal does not arrive within the specified duration, the pipeline switches to an error branch or a fallback publisher.
- **Cancellation** indicates that a subscriber or operator no longer needs data. The cancel request propagates upstream to stop emitting and release resources when possible.
- **Recovery** decides how the application reacts when an error occurs: retrying, using fallback data, switching sources, or propagating the error to the caller.

These three mechanisms must work together. A timeout typically cancels the upstream subscription and emits a timeout error downstream. Retry can resubscribe to the source after that error. Conversely, caller-initiated cancellation is not an error; it should not trigger retry or fallback as if the operation failed.

## Distinguishing Error Signals from Subscription Cancellation

Reactive Streams has two signal-based terminations: `onComplete()` for normal completion and `onError(error)` for termination due to failure. Cancellation is a control command flowing upstream from subscriber to publisher via `Subscription.cancel()`; it is not a terminal signal emitted downstream to the subscriber.

In Reactor, `subscribe(...)` overloads typically return a `Disposable`. Calling `dispose()` requests cancellation of the subscription:

```java
import java.time.Duration;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

Disposable subscription = Flux.interval(Duration.ofMillis(250))
    .subscribe(tick -> System.out.println("Tick: " + tick));

// When the stream owner no longer needs data:
subscription.dispose();
```

Once cancelled, the subscriber receives no further `onNext`, `onComplete`, or `onError` signals from that subscription. Because cancellation is not an error, operators like `onErrorResume` and `retryWhen` are not triggered merely because the caller invoked `dispose()`.

You can observe cancellation and all termination kinds using lifecycle operators:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

Flux<Long> ticks = Flux.interval(Duration.ofMillis(200))
    .doOnCancel(() -> System.out.println("Source received cancel request"))
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            System.out.println("Terminated due to cancellation");
        }
    });
```

`doOnCancel` only observes cancellation. `doFinally` runs after the pipeline terminates and reports the final signal type, such as `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. `doOnTerminate` cannot replace `doFinally` when observing cancellation, since cancellation is not a terminal signal delivered downstream.

## Bounding Wait Time with `timeout`

### Timeout for `Mono`

`Mono.timeout(Duration)` bounds the wait time for a signal from the publisher. If the `Mono` does not emit a value or terminal signal within that duration, Reactor cancels the upstream subscription and emits a timeout error downstream.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<Profile> profile = profileClient.findById(userId)
    .timeout(Duration.ofSeconds(2))
    .onErrorResume(TimeoutException.class, error -> profileCache.findById(userId));
```

If the profile service does not respond within two seconds, the service subscription is cancelled and the pipeline switches to reading the cache. If the cache is also empty or fails, that outcome continues downstream. A fallback must have clear business semantics; avoid returning stale data without telling the caller it is fallback data if freshness matters.

### Timeout for `Flux`

For `Flux`, `timeout(Duration)` typically bounds the wait interval between signals. If the source fails to emit the next signal within the allotted time, the timeout operator cancels the source and emits an error. This is useful for event streams expecting regular heartbeats or steady arrivals:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux<Quote> quotes = marketFeed.streamQuotes(symbol)
    .timeout(Duration.ofSeconds(5));
```

If no quote or subsequent signal arrives within five seconds, the stream emits a timeout error. If the source completes before the deadline, the pipeline completes normally. For streams without steady-cadence requirements, evaluate whether an inter-element timeout actually fits; a valid source that stays quiet for long periods could be misclassified as failing.

### Timeout with a Fallback Publisher

You can pass a fallback publisher directly to `timeout`. When time expires, Reactor cancels the primary source and switches to the replacement publisher:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<ExchangeRate> rate = exchangeClient.fetch("USD", "VND")
    .timeout(
        Duration.ofSeconds(2),
        Mono.defer(() -> exchangeCache.findLatest("USD", "VND"))
    );
```

In this example, timeout is no longer emitted as an error if the cache publisher completes normally; the subscriber receives the cached result. If the fallback publisher errors, the fallback error propagates downstream. If the fallback publisher is empty, the final result can complete empty.

This differs from `timeout(...).onErrorResume(...)`: the first form picks the replacement publisher directly inside the timeout operator, whereas the second emits a timeout error and then decides recovery in a separate operator. The `onErrorResume` form is more flexible when distinguishing timeouts from other error types.

## Per-Attempt Timeout and Total Deadline

When combining timeouts with retries, decide whether the time limit applies to each attempt or to the entire workflow. Two operator placements carry different meanings.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Response> perAttemptTimeout = Mono.defer(() -> remoteClient.call())
    .timeout(Duration.ofSeconds(2));

Mono<Response> retried = perAttemptTimeout.retryWhen(
    Retry.backoff(2, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(1))
);

Mono<Response> withTotalDeadline = retried.timeout(Duration.ofSeconds(5));
```

The inner `timeout` applies to each individual call. `Retry.backoff(2, ...)` allows up to two retries after the first attempt, meaning up to three source calls. The outer timeout sets a deadline for the entire retry sequence and backoff waits. If total elapsed time exceeds five seconds, the outer deadline cancels the running retry sequence and emits a timeout error.

Using only an inner timeout with retry lets total duration grow much longer than a single call's timeout, because each attempt gets its own timer plus backoff waits. Using only an outer timeout lets the first call consume almost the entire deadline, leaving no time for retries. In systems with strict latency budgets, both a per-attempt timeout and an overall deadline are usually needed.

Application-level timeouts should also align with HTTP client, database driver, load balancer, and downstream service timeouts. If a lower layer enforces a shorter timeout, errors may originate from that layer before Reactor's timeout fires. Clarify which timeout governs connection, response wait, read, and full request to avoid confusing overlaps.

## Cancellation Propagates Upstream to Stop Unneeded Work

Cancellation is useful when a user leaves a page, an HTTP client disconnects, a newer result supersedes an older one, or an operator has collected enough data. Operators like `take`, `next`, `switchMap`, and timeout can cancel upstream subscriptions under their respective conditions.

For instance, `switchMap` cancels the previous inner publisher before switching to the inner publisher created from a new value:

```java
import reactor.core.publisher.Flux;

Flux<SearchResult> results = searchTerms
    .switchMap(term -> searchClient.search(term));
```

When a user enters a new keyword, older search results are no longer needed. `switchMap` cancels the prior search branch and subscribes to the new one. This avoids consuming stale results, though how effectively the external request stops depends on whether `searchClient` honors cancellation.

Cancellation can also happen once `take(10)` receives ten elements, when `Mono.firstWithSignal` picks a winning source, or when a subscriber invokes `dispose()`. Treat cancellation as a normal part of pipeline lifecycle, not an incident to log at ERROR level.

### Cancellation Does Not Guarantee Immediate Physical Stoppage

Reactor propagates cancellation to upstream publishers, yet that publisher must wire cancellation to external resources or APIs. If an adapter simply ignores signals after cancel without closing sockets, listeners, or active queries, physical work may continue.

For callback-based sources created with `Flux.create`, attach cleanup to `FluxSink.onCancel` or `onDispose` to unregister listeners and stop the source. For synchronous closable resources, consider `using`; for asynchronous cleanup, use `usingWhen` to handle completion, error, and cancellation separately.

A blocking call running on a thread may also fail to stop immediately when its subscription is cancelled. If the API does not support interruption or cancellation, timeout only lets the pipeline stop waiting and ignore later results; it cannot turn blocking operations into non-blocking I/O. Choose reactive drivers or underlying library cancellation mechanisms, and isolate blocking calls on an appropriate scheduler until the API can be replaced.

## Controlled Retries

Retry creates a new subscription to the upstream publisher when it emits an error. It does not resume from the exact failed line within the same run; the source is resubscribed and may re-execute all side effects from the beginning.

`retry(3)` allows up to three retries after the initial subscription, so up to four total executions can occur. Unbounded retries can hammer a failing service, hold requests open indefinitely, and amplify outages. In production code, set limits, backoff, and error filters.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Catalog> catalog = Mono.defer(() -> catalogClient.loadCatalog())
    .retryWhen(
        Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(3))
            .jitter(0.5)
            .filter(this::isTransientFailure)
            .doBeforeRetry(signal ->
                logger.warn("Retrying catalog load, attempt {}", signal.totalRetries() + 1,
                    signal.failure()))
    );
```

This policy permits up to three retries, with waits growing from 200 milliseconds up to three seconds plus jitter so clients do not retry simultaneously. `filter` allows retries only for failures classified as transient. `Mono.defer` ensures the publisher factory call runs anew on every subscription; the client's returned publisher itself must also support safe resubscription.

Do not automatically retry every error. Validation errors, invalid data, missing permissions, or business rule violations generally do not vanish after a few calls. Retrying them only increases load and latency.

### Distinguishing Transient vs. Non-Recoverable Errors

A retry policy typically classifies errors by cause:

| Error Group | Typical Handling |
|---|---|
| Timeout or temporary connection loss | Bounded retry with backoff if operation is safe to repeat |
| HTTP 429 or rate limiting | Respect `Retry-After` if present, throttle rate, and retry with limits |
| HTTP 5xx from a downstream service | May retry selected status codes per service contract |
| HTTP 400, malformed data | Do not retry if the same request always yields the same failure |
| HTTP 401/403 | Fix authentication or permissions; blind retries rarely help |
| Business resource not found | Switch to empty branch or business error per contract |
| Caller-initiated cancellation | Stop; do not retry |

This table is only a guideline. Base decisions on API contracts and specific exception classifications, not solely on generic class names or status codes.

## Retry Can Repeat Side Effects

Retry is particularly sensitive for write operations. Suppose a client sends a payment creation command; the target service processes it successfully, yet the response is lost in transit. From the client's view, the request timed out. Retrying with a brand-new request could cause the service to create a second payment.

For operations with side effects, guarantee idempotency before retrying. Common measures include:

- Sending a stable idempotency key for the same business operation so the target service detects duplicate requests.
- Using transaction IDs or database unique constraints to prevent duplicate writes.
- Distinguishing "unknown outcome" from "confirmed failure"; after a timeout, you may need to query transaction status before resending.
- Retrying only errors and operations defined as safe by the contract.

For example, the idempotency key must be created once outside `defer` so all attempts share the same key:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

String idempotencyKey = request.idempotencyKey();

Mono<PaymentReceipt> payment = Mono.defer(() ->
    paymentClient.charge(request, idempotencyKey)
).retryWhen(
    Retry.backoff(2, Duration.ofMillis(300))
        .filter(this::isRetryablePaymentFailure)
);
```

If a fresh key were generated on every retry, the target service could treat each attempt as a separate payment. The idempotency key must represent the same business intent and actually be persisted/checked by the receiving service.

## Choosing Fallbacks After Retries Fail

After retrying per policy, the application can fall back to cached data, a default value, or an explicit business error. Place `onErrorResume` after `retryWhen` when the fallback should run only after retries are exhausted:

```java
Mono<Configuration> configuration =
    Mono.defer(() -> configClient.load())
        .timeout(Duration.ofSeconds(1))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
            .filter(this::isTransientFailure))
        .onErrorResume(error -> {
            logger.warn("Unable to load fresh config, using cache", error);
            return configCache.loadLastKnownGood();
        });
```

If `onErrorResume` is placed before `retryWhen` and the fallback turns the error into a normal result, the trailing retry will no longer see an error to retry. Operator order is therefore part of the recovery policy.

Fallbacks should not always hide errors. If the cache has no data, a default configuration might be unsafe, or the business requires the latest data, let the error propagate to the caller so an appropriate status code can be returned or alternative action taken.

### Timeout with Fallback vs. Retry

These two forms behave differently:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

// Timeout becomes an error, which can then be retried:
Mono<Data> retryOnTimeout = source
    .timeout(Duration.ofSeconds(1))
    .retryWhen(Retry.max(2));

// Timeout switches to a normal fallback, so trailing retry does not run if fallback succeeds:
Mono<Data> fallbackOnTimeout = source
    .timeout(Duration.ofSeconds(1), cachedData);
```

If you want to retry first and only then use cache, place fallback after retry. If you intentionally want cache immediately when a single attempt times out, use the timeout fallback overload. Choose based on latency budgets and data freshness requirements.

## Combining Timeout, Retry, and Fallback Within a Budget

An external service call flow typically involves three decision layers:

1. Per-attempt timeout so a single request never hangs too long.
2. Bounded retry for transient errors, with backoff and jitter.
3. Overall deadline capping the entire sequence, including attempts and waits between them; if the deadline expires, fall back or report an error.

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Report> loadReport(String reportId) {
    Mono<Report> oneAttempt = Mono.defer(() -> reportClient.fetch(reportId))
        .timeout(Duration.ofSeconds(2));

    return oneAttempt
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(1))
            .filter(this::isTransientFailure))
        .timeout(Duration.ofSeconds(5))
        .onErrorResume(TimeoutException.class, error ->
            reportCache.findLastSuccessful(reportId));
}
```

Here, each request gets at most two seconds; the chain allows up to two retries; the overall deadline is five seconds. When the overall deadline expires, the active retry subscription is cancelled. The cache fallback handles only the overall timeout error; other errors propagate downstream. If you want to fall back for all errors after retries exhaust, use an unrestricted `onErrorResume`, while deciding explicitly which failures may safely be replaced by cached data.

## Observing Timeout, Retry, and Cancellation

To diagnose recovery policies, record attempt counts, error types, per-attempt duration, total duration, fallback transitions, and termination reasons. Use `doOnSubscribe`, `doOnError`, `doOnCancel`, and `doFinally` at appropriate places:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<Response> observed = Mono.defer(() -> remoteClient.call())
    .doOnSubscribe(ignored -> metrics.increment("remote.attempt"))
    .timeout(Duration.ofSeconds(2))
    .doOnError(TimeoutException.class,
        error -> metrics.increment("remote.timeout"))
    .doOnCancel(() -> metrics.increment("remote.cancelled"))
    .doFinally(signal -> logger.debug("Remote pipeline terminated: {}", signal));
```

Placing instrumentation before vs. after retry yields different numbers. `doOnSubscribe` before retry observes each upstream resubscription inside the retried publisher; placed after retry, it observes only the subscription to the outer retry publisher. Place metrics at the exact boundary you intend to measure and use correlation IDs to link attempts belonging to the same business request.

Do not log cancellation as an ERROR-level system failure. A user leaving a page or a client disconnecting can be normal behavior. Conversely, timeouts on requests the user is still waiting on may warrant metrics and alerts if rates spike.

## Testing Timeout and Cancellation

Reactor Test provides `StepVerifier` and virtual time to verify time-based behavior without waiting on real wall-clock time. The example below verifies that a slow `Mono` times out:

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Mono.delay(Duration.ofSeconds(10))
            .timeout(Duration.ofSeconds(2)))
    .thenAwait(Duration.ofSeconds(2))
    .expectError(TimeoutException.class)
    .verify();
```

`withVirtualTime` creates the publisher after the virtual scheduler is installed. Once virtual time advances by two seconds, timeout emits an error without waiting ten real seconds.

You can verify cancellation propagates to the source using `doOnCancel`:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

AtomicBoolean cancelled = new AtomicBoolean();

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(() -> cancelled.set(true));

StepVerifier.create(source.take(1))
    .expectNext(0L)
    .verifyComplete();

assert cancelled.get();
```

`take(1)` completes downstream after the first element and cancels the interval source. The test verifies the source receives cancellation. For real I/O adapters, also verify that underlying requests, listeners, or external resources are closed/cancelled, not just an in-pipeline flag.

## Common Design Mistakes

- **Using overly short timeouts:** valid requests get cancelled repeatedly, increasing retries and system load. Choose timeouts based on latency distributions, SLAs, and total budgets.
- **Having only per-attempt timeouts without an overall deadline:** multiple retries and backoffs can stretch a request beyond user-acceptable limits.
- **Unbounded retries:** a failing service gets hammered continuously and outages cascade. Use attempt caps, backoff, jitter, and error filtering.
- **Retrying non-idempotent writes:** timeouts can occur after the service processed the request, causing duplicate side effects.
- **Treating cancellation like `onError`:** `dispose()` does not trigger `retryWhen` or `onErrorResume`; cancellation requires lifecycle hooks and cleanup.
- **Assuming timeout definitely stops physical work:** adapters or blocking APIs may not support cancellation. Verify client/driver behavior.
- **Placing fallback before retry:** fallback turns errors into normal outcomes, so trailing retries never activate.
- **Uncontrolled cache usage:** fallback data may be stale, wrong-tenant, or invalid. Define cache TTL and scope.
- **Not measuring attempt counts and termination reasons:** makes it hard to distinguish root errors, per-attempt timeouts, total deadlines, and normal cancellation.

## Process for Building a Recovery Policy

When designing a reactive call to an external service, define the maximum latency per attempt and the overall deadline acceptable to the business. Pick timeouts matching the source type; for long-lived event streams, use inter-element timeouts only when the source truly emits steadily or sends heartbeats.

Next, classify retryable errors, set max attempts with backoff/jitter, and verify the operation is safe to repeat. Place fallback after retry if fallback data should be used only after retries exhaust. Ensure cancellation propagates to clients and source resources without turning normal cancellation into errors.

Finally, measure latency, attempt counts, timeout rates, fallbacks, and cancellations; test with virtual time and mock sources that verify cancellation. A sound policy bounds waiting time, stops work when no longer needed, and recovers under control without amplifying outages or creating duplicate side effects.

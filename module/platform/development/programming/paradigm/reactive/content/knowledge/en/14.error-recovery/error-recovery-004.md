# Replacing Errors with a Default Value or Another Source

A Publisher can fail while querying a service, reading a cache, or processing an event. In some situations, the application can continue with a default value or a fallback data source. Reactor provides `onErrorReturn` to replace an error with a value and `onErrorResume` to switch to another Publisher. Choosing the right operator lets a pipeline recover intentionally while preserving error visibility and data contracts.

This lesson belongs to the **Errors and Recovery** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is replacing an error branch with a usable result, restricting which errors are recovered, and understanding exactly what happens after part of a stream has already been emitted.

After this lesson, you will be able to:

- Use `onErrorReturn` to emit a default value when a source fails.
- Use `onErrorResume` to switch to a fallback source or build a result based on the error cause.
- Recover only the error types allowed by business rules.
- Distinguish errors from empty results and from cancellation.
- Understand how fallback behaves when a `Flux` has already emitted some elements before failing.
- Order `retryWhen`, logging, and fallbacks according to your goal.
- Test the success path, fallback path, and failure of the fallback source itself using `StepVerifier`.

## 1. Error Recovery Means Replacing the Error Signal

In Reactive Streams, `onError` is a terminal signal. Once a Publisher emits `onError`, that subscription cannot emit further `onNext` values or another terminal signal. Reactor lets you place a recovery operator downstream of the error source to replace the error-terminated branch with another branch.

```text
Primary source
    |
    +---- onNext(value) ----> downstream
    |
    +---- onComplete -------> downstream completes
    |
    +---- onError(error)
              |
              v
       recovery operator
          /       \
         /         \
  default value   fallback Publisher
         \         /
          \       /
           downstream
```

Recovery does not make the original operation succeed. It defines how the pipeline proceeds after receiving an error. Therefore, distinguish:

- **Success:** the primary source emits data and completes normally.
- **Recovery:** the primary source fails, and the operator replaces the error branch with a value or another Publisher.
- **Final failure:** the primary source fails and no recovery policy applies, or the fallback branch itself fails.

A fallback should only be used when the replacement result meets business requirements. For example, using a cache when the profile service is temporarily unreachable can make sense; using a default configuration when the system fails to read security policies can create dangerous behavior.

## 2. `onErrorReturn`: Replace an Error with a Fixed Value

`onErrorReturn` emits a specified value when upstream reports an error, then completes normally. This operator fits when a simple default value exists and no other source needs to be queried.

```java
Mono<Configuration> configuration = loadConfiguration()
    .onErrorReturn(Configuration.safeDefaults());
```

If `loadConfiguration()` succeeds, the real configuration value is emitted. If the source signals an error, `Configuration.safeDefaults()` is emitted instead, followed by `onComplete` downstream.

You can restrict the fallback by exception type:

```java
Mono<String> displayName = loadDisplayName(userId)
    .onErrorReturn(TimeoutException.class, "Guest");
```

Only `TimeoutException` is replaced with the string `"Guest"`. Other errors continue propagating downstream as `onError`.

Predicate overloads also let you select errors conditionally:

```java
Mono<Profile> profile = loadProfile(userId)
    .onErrorReturn(
        error -> error instanceof TemporaryProfileException,
        Profile.unavailable(userId)
    );
```

Remember that `onErrorReturn` uses an already-created value. If you need to call another service, compute a fallback based on the exception, or create a new Publisher, use `onErrorResume`.

### `onErrorReturn` with `Flux`

With `Flux`, the default value is emitted as a replacement element for the error signal. Upstream elements already emitted before the error remain emitted:

```java
Flux<Integer> values = Flux.concat(
        Flux.just(10, 20),
        Flux.error(new IllegalStateException("Source interrupted"))
    )
    .onErrorReturn(-1);
```

Downstream receives `10`, `20`, `-1`, then completes. `-1` does not replace the entire stream from the start; it replaces the error signal that occurred after the first two elements.

Only use sentinel values like `-1` when they cannot be confused with valid data. For business data, an explicit result type such as `Result`, `Optional`, or a status record is usually safer than a magic value.

## 3. `onErrorResume`: Switch to Another Publisher

When a fallback needs to query a cache, call a backup service, or construct a result based on the exception, use `onErrorResume`.

```java
Mono<User> user = remoteUserClient.findById(userId)
    .onErrorResume(error -> localUserCache.findById(userId));
```

If the primary source fails, the function receives the exception and returns another Publisher. Reactor subscribes to the fallback Publisher and forwards its signals downstream. The fallback Publisher must emit elements compatible with the pipeline's output type.

In real applications, restrict the error types to recover:

```java
Mono<User> user = remoteUserClient.findById(userId)
    .onErrorResume(TimeoutException.class, error -> {
        log.warn("Profile service timed out, switching to cache", error);
        return localUserCache.findById(userId);
    });
```

If the remote service returns an authentication error, data error, or programming error, those errors do not match `TimeoutException` and continue propagating downstream. Classifying errors prevents turning every failure into a seemingly valid result.

### Choosing a Fallback Source Based on Error Cause

The `onErrorResume` function can select different sources:

```java
Mono<ExchangeRate> rate = primaryRateClient.getRate(currency)
    .onErrorResume(error -> {
        if (error instanceof RateLimitException) {
            return backupRateClient.getRate(currency);
        }

        if (error instanceof TimeoutException) {
            return cachedRates.find(currency);
        }

        return Mono.error(error);
    });
```

Here:

- When rate-limited on the primary source, call the backup provider.
- On timeout, read cached exchange rates.
- For unrecognized errors, re-emit the original error.

In large applications, extract fallback selection logic into a separate method for easier testing. Avoid long `instanceof` chains when class overloads or a structured recovery policy can be used.

### Creating the Fallback Source at the Right Time

The fallback source should only be invoked when the error branch occurs. You can use `Mono.defer` to defer Publisher creation:

```java
Mono<Product> product = catalogClient.findProduct(productId)
    .onErrorResume(CatalogUnavailableException.class,
        error -> Mono.defer(() -> backupCatalog.findProduct(productId)));
```

`onErrorResume` only invokes the fallback function when a matching error arrives. `defer` is helpful when creating the fallback Publisher involves logic or side effects that should run only when the fallback subscription begins. Never call a blocking method eagerly to build a fallback value during pipeline assembly.

## 4. Distinguishing Error, Empty, and Cancellation

Error fallbacks are not triggered by every case where data or results are missing.

| Situation | Signal from Upstream | Commonly Used Operators |
|---|---|---|
| Data not found and this is a valid outcome | `onComplete` without `onNext` | `switchIfEmpty`, `defaultIfEmpty` |
| Operation failed | `onError(error)` | `onErrorReturn`, `onErrorResume` |
| Subscriber no longer needs data | `cancel` | Cancellation handling and resource cleanup |
| Source has not emitted a signal yet | No signal yet | `timeout` if waiting time must be bounded |

For example, if a cache lookup returns `Mono.empty()`, `onErrorResume` does not run because there is no error. If you want a default or fallback when nothing is found, use `defaultIfEmpty` or `switchIfEmpty`:

```java
Mono<User> user = cache.findById(userId)
    .switchIfEmpty(remoteUserClient.findById(userId));
```

If you want to recover from both cache errors and an empty cache result, write both policies explicitly and in the right order:

```java
Mono<User> user = cache.findById(userId)
    .onErrorResume(CacheUnavailableException.class,
        error -> remoteUserClient.findById(userId))
    .switchIfEmpty(remoteUserClient.findById(userId));
```

In this example, matching cache errors fall back to remote; if the cache completes empty, `switchIfEmpty` also calls remote. If remote might be invoked multiple times or Publisher creation has side effects, use `Mono.defer` for the fallback branch and test subscription counts.

Cancellation is not `onError`. When downstream cancels the subscription, `onErrorResume` is not invoked to produce a fallback. This is desirable: when the caller is no longer interested, the system should not continue working just to build a replacement result.

## 5. Fallback in `Flux` After Emitting Part of the Data

With `Flux`, a source can emit multiple elements before failing. When `onErrorResume` switches to a fallback source, already-emitted elements are not retracted. The fallback Publisher continues from the point of failure along the current signal stream.

```java
Flux<String> events = Flux.concat(
        Flux.just("event-1", "event-2"),
        Flux.error(new FeedUnavailableException())
    )
    .onErrorResume(FeedUnavailableException.class,
        error -> Flux.just("backup-event-3", "backup-event-4"));
```

Downstream receives:

```text
event-1
event-2
backup-event-3
backup-event-4
onComplete
```

This is **replacing the remainder of the stream**, not replaying everything from the start. If the fallback source reads history from the beginning, the application may receive duplicate records. If the primary source already emitted up to sequence `2`, the fallback should resume from the next sequence or apply ID-based deduplication.

Example using a sequence number to resume:

```java
Flux<OrderEvent> events = primaryFeed.events()
    .doOnNext(event -> lastSeenSequence.set(event.sequence()))
    .onErrorResume(FeedUnavailableException.class, error ->
        backupFeed.eventsAfter(lastSeenSequence.get())
    );
```

`lastSeenSequence` in this example is shared state, so in a real application it must be protected if accessed by multiple threads and you must define a policy when there are multiple subscribers. You can model state in a dedicated service or use a safe state mechanism. The key point is that the fallback must resume from the appropriate business position.

If the goal is to rerun the entire operation from the beginning, that is a retry problem. `onErrorResume` replaces the error branch with another Publisher; it does not automatically resubscribe to the original source.

## 6. Choosing Between Default Value, Fallback Source, and Retry

These three approaches serve distinct purposes:

| Mechanism | Behavior | When to Use |
|---|---|---|
| `onErrorReturn(value)` | Emits a replacement value and completes | A safe default value exists and no other source is needed. |
| `onErrorResume(error -> publisher)` | Switches to a fallback Publisher | You have a cache, another provider, or error-driven fallback logic. |
| `retry` / `retryWhen` | Resubscribes to the upstream source by policy | The error may be transient and the operation is safe to repeat. |

Example retrying first and then falling back:

```java
Mono<Quote> quote = primaryQuoteClient.get(symbol)
    .retryWhen(Retry.max(2)
        .filter(TransientNetworkException.class::isInstance))
    .onErrorResume(TransientNetworkException.class,
        error -> backupQuoteClient.get(symbol));
```

The primary source is retried up to two times under `Retry.max(2)`; if the transient network error persists, the pipeline switches to the backup provider. Verify the retry semantics of your Reactor version and operation idempotency before applying this to write commands.

Reversing the order has a different meaning:

```java
Mono<Quote> quote = primaryQuoteClient.get(symbol)
    .onErrorResume(error -> backupQuoteClient.get(symbol))
    .retryWhen(Retry.max(2));
```

Here, retry sits after the fallback, so it can resubscribe to the entire recovered chain. It may call both the primary source and the backup source again depending on where an error occurs. If the fallback already returned a successful result, there is no error left to retry. Place retry at the exact source boundary that should be retried.

Retry is not always safe. A payment or order-creation command might already have been executed by the external system before the connection dropped. Retrying without an idempotency key or state verification mechanism can create duplicate transactions.

## 7. Observing Errors Before Replacing Them

When a fallback succeeds, downstream no longer receives the original error. If errors are not recorded before recovery, the system may lose visibility into primary source failures.

```java
Mono<Profile> profile = remoteClient.fetchProfile(userId)
    .doOnError(error -> metrics.increment("profile.remote.failed"))
    .onErrorResume(TimeoutException.class, error -> {
        log.warn("Using cache because primary source timed out", error);
        return profileCache.find(userId);
    });
```

`doOnError` placed before `onErrorResume` observes the primary source error before it is replaced. Placing `doOnError` after `onErrorResume` only observes errors escaping from the fallback branch or unrecovered errors; it will not see primary errors that were successfully recovered.

Do not log the same error at multiple layers if that creates duplicate records. Pick one boundary responsible for error observation while recording metrics for fallback count, fallback success rate, fallback latency, and fallback errors.

### Errors from the Fallback Publisher Itself

A fallback can fail too. For example, the remote service times out and the cache is also unreachable. When the Publisher returned by `onErrorResume` emits `onError`, the fallback error propagates downstream.

```java
Mono<User> user = remoteClient.findUser(userId)
    .onErrorResume(TimeoutException.class,
        primaryError -> cache.findUser(userId)
            .onErrorMap(cacheError ->
                new UserLookupFailedException(userId, primaryError, cacheError)));
```

This example wraps both the primary source error and the cache error into a business exception. This informs the caller that both sources failed. Exception design should preserve root causes for diagnostics.

## 8. Fallback Values Need the Same Business Semantics

A fallback having the same Java type does not necessarily carry the same business meaning. For example, `User.empty()` and a real user both have type `User`, yet the caller needs to know which is real data and which is a fallback state.

A clear way to model this is a status record:

```java
enum DataSource {
    PRIMARY,
    CACHE,
    DEFAULT
}

record UserResult(User user, DataSource source) {}

Mono<UserResult> loadUserResult(String userId) {
    return remoteClient.findUser(userId)
        .map(user -> new UserResult(user, DataSource.PRIMARY))
        .onErrorResume(TimeoutException.class, error ->
            cache.findUser(userId)
                .map(user -> new UserResult(user, DataSource.CACHE))
        )
        .defaultIfEmpty(new UserResult(User.guest(), DataSource.DEFAULT));
}
```

The result indicates whether the data came from the primary source, cache, or default value. This example also shows the difference between error and empty: only a timeout error triggers `onErrorResume`; if whichever source was selected completes empty, `defaultIfEmpty` emits the default result.

Use a default value only when the caller can treat it as a valid result. If a default value distorts business decisions, let the error propagate or model the unavailable state explicitly.

## 9. Testing Fallbacks with `StepVerifier`

Tests should verify both replacement data and that out-of-scope errors still propagate downstream.

### Testing `onErrorReturn`

```java
StepVerifier.create(
        Mono.<String>error(new TimeoutException("slow"))
            .onErrorReturn("cached")
    )
    .expectNext("cached")
    .verifyComplete();
```

### Testing `onErrorResume`

```java
StepVerifier.create(
        Mono.<String>error(new TimeoutException("slow"))
            .onErrorResume(error -> Mono.just("backup"))
    )
    .expectNext("backup")
    .verifyComplete();
```

### Testing Recovery Only for Selected Error Types

```java
StepVerifier.create(
        Mono.<String>error(new IllegalArgumentException("bad input"))
            .onErrorResume(TimeoutException.class,
                error -> Mono.just("backup"))
    )
    .expectError(IllegalArgumentException.class)
    .verify();
```

### Testing `Flux` Keeping Already-Emitted Elements

```java
StepVerifier.create(
        Flux.concat(
                Flux.just("A", "B"),
                Flux.error(new IllegalStateException("broken"))
            )
            .onErrorResume(error -> Flux.just("C", "D"))
    )
    .expectNext("A", "B", "C", "D")
    .verifyComplete();
```

### Testing Fallback Failure as Well

```java
StepVerifier.create(
        Mono.<String>error(new TimeoutException("primary"))
            .onErrorResume(error ->
                Mono.error(new IllegalStateException("fallback")))
    )
    .expectErrorMessage("fallback")
    .verify();
```

Beyond these examples, also verify that the fallback is not subscribed to when the primary source succeeds, cancellation does not trigger the fallback, and the fallback is invoked the expected number of times under retry or multiple subscribers.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `onErrorReturn` when a fallback source must be queried | Only provides a fixed value, performs no alternative lookup | Use `onErrorResume` to return another Publisher |
| Recovering every exception type | Programming, data, or auth errors may be disguised as valid results | Specify a class or predicate for recoverable errors |
| Thinking `onErrorResume` handles empty | Empty is `onComplete`, not `onError` | Use `switchIfEmpty` or `defaultIfEmpty` |
| Thinking fallback runs when downstream cancels | Cancellation is not an error signal | Manage resources with cancellation hooks or `using` |
| Using `onErrorResume` to rerun the primary source | Fallback replaces the error branch with another Publisher | Use `retry`/`retryWhen` when you need to resubscribe to the source |
| Letting a `Flux` fallback read from the beginning after partial emission | Can produce duplicate records or out-of-order items | Resume from the processed cursor/sequence or deduplicate by ID |
| Not observing primary errors before fallback | Incidents are hidden when fallbacks succeed | Log and record metrics before the recovery operator |
| Assuming the fallback always succeeds | The backup source can also error or be empty | Test fallback errors and define the final outcome |

## 11. Fallback Policy Design Checklist

Before shipping a fallback to production, verify:

- Which errors are allowed to recover and which must propagate downstream?
- Is a default value sufficient or is a fallback Publisher needed?
- Does the replacement value share the same business semantics and type contract?
- Has the primary source emitted partial data; from what position should the fallback resume?
- Should the primary source be retried before switching to the fallback?
- Can the fallback be empty, fail, or be slow; does it have its own timeout?
- Are primary errors recorded and fallback usage rates measured?
- Does cancellation stop work on both the primary and fallback sources?
- Have success, selected error, unselected error, fallback error, and partial emission cases been tested?

`onErrorReturn` fits a known default value; `onErrorResume` fits replacing an error branch with another Publisher. Good recovery requires selecting the right error types, preserving data semantics, accounting for already-emitted elements, and observing primary source failures. With those conditions clear, `Mono`/`Flux` pipelines can continue in a controlled way while maintaining the transparency of the Publisher–Subscriber contract.

# Creating Empty, Error, and Never-Terminating Sources

When building reactive pipelines, not every source emits data. Some sources complete immediately without elements, some terminate with an error, and some emit no signals at all. These three cases behave very differently with downstream operators. Understanding them clearly helps you choose the right way to create a `Mono` or `Flux`, design fallback branches, and avoid leaving a pipeline waiting indefinitely.

This lesson belongs to the **Source Creation** chapter of the `REACTIVE_PROGRAMMING` module. The module helps learners grasp reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is on three fundamental source states in Reactor: empty, error, and never.

After this lesson, you will be able to:

- Create `Mono` and `Flux` sources that complete normally without emitting elements.
- Create sources that emit an error and distinguish an error from an empty result.
- Recognize a source that emits no signals, does not complete, and does not error.
- Choose `switchIfEmpty`, `onErrorResume`, or `timeout` appropriately for the situation.
- Test completion, error, no-signal, and subscription cancellation behavior using `StepVerifier`.

## 1. Three Different Outcomes of a Publisher

A Publisher can terminate with one of two terminal signals: `onComplete` or `onError`. Before the terminal signal, it may emit zero, one, or multiple `onNext` signals depending on the Publisher type. A `never` source is a special case: it emits no signals at all, not even a terminal signal.

| Source type | `onNext` | Terminal signal | Meaning |
|---|---:|---|---|
| Empty | No | `onComplete` | Completed successfully with no value. |
| Error | Zero or more elements possible before error | `onError` | Processing failed; the error is the terminal outcome. |
| Never | No | None | The subscription continues to exist until cancelled or terminated by an external operator. |

For `Mono`, a normal outcome has at most one element. Therefore `Mono.empty()` represents completion with no value. For `Flux`, `Flux.empty()` represents a stream with zero elements that completes normally. Both are different from `null`: Reactive Streams does not use `null` as an `onNext` element.

The three cases can be visualized as follows:

```text
EMPTY                         ERROR
subscribe                     subscribe
    |                             |
    v                             v
 onComplete()                 onError(error)

NEVER
subscribe
    |
    v
 (no onNext,
  no onComplete,
  no onError)
    |
    +---- waits until cancelled or an external timeout occurs
```

This difference directly affects composing operators. `switchIfEmpty` only reacts when the source completes without elements. `onErrorResume` only reacts when the source signals an error. Neither can trigger on its own if a never source emits no signals.

## 2. Creating an Empty Source with `Mono.empty()` and `Flux.empty()`

When a valid outcome may not exist, represent that case with an empty source.

```java
Mono<User> findUser(String id) {
    return repository.findById(id);
}

Mono<User> findOptionalUser(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.empty());
}
```

The first example assumes the repository already returns a `Mono<User>` with not-found semantics represented as empty. The second example only illustrates that an empty source can be returned; in this case, `switchIfEmpty(Mono.empty())` adds no useful behavior and can be omitted.

Creating empty sources directly:

```java
Mono<String> noName = Mono.empty();
Flux<Order> noOrders = Flux.empty();
```

When subscribed, `noName` and `noOrders` complete normally. No `onNext` callback is invoked. This fits cases such as:

- An optional query that finds no matching record.
- A `Mono<Void>` operation that only indicates completion of an action without returning data.
- A valid input list that currently contains zero elements.
- A filter branch that discards all elements and then completes.

### Empty is not an error

Consider an API that looks up a user profile. Not finding a profile can be a normal query outcome; a database connection failure is an operational failure. Do not turn every missing-data case into an exception or turn every exception into empty, because doing so loses information needed for business logic and system observability.

```java
Mono<User> loadUser(String id) {
    return repository.findById(id)
        .switchIfEmpty(Mono.defer(() ->
            Mono.error(new UserNotFoundException(id))
        ));
}
```

Here, only the case of completing without a user is converted into a `UserNotFoundException` error. If the repository encounters a database error, that error still propagates downstream. `Mono.defer` creates the error branch only when the fallback branch is actually subscribed to.

If business logic wants a default value instead of signaling an error, you can use `defaultIfEmpty`:

```java
Mono<String> displayName = findDisplayName(userId)
    .defaultIfEmpty("Khách");
```

`defaultIfEmpty` emits the default value and then completes if upstream is empty. It does not replace errors with the default value.

### `switchIfEmpty` runs only after knowing the source is empty

```java
Mono<Product> product = primaryCatalog.findById(id)
    .switchIfEmpty(backupCatalog.findById(id));
```

If the primary catalog emits a product, the backup catalog is not used. If the primary catalog completes without emitting a product, Reactor subscribes to the fallback source. If the primary catalog signals an error, `switchIfEmpty` does not activate; the error continues downstream.

When creating the fallback source is expensive or needs to be evaluated at the moment of use, defer its creation:

```java
Mono<Product> product = primaryCatalog.findById(id)
    .switchIfEmpty(Mono.defer(() -> backupCatalog.findById(id)));
```

`defer` causes the call that builds the fallback Publisher to happen when that branch is subscribed to. This avoids performing unnecessary preparation work during pipeline assembly.

## 3. Creating an Error Source with `Mono.error()` and `Flux.error()`

When an operation cannot produce a valid result, represent the failure with `onError`.

```java
Mono<User> invalidUser = Mono.error(
    new IllegalArgumentException("userId không hợp lệ")
);

Flux<Order> failedOrders = Flux.error(
    new IllegalStateException("Không thể đọc danh sách đơn hàng")
);
```

These Publishers emit no `onNext`; when subscribed to, they terminate with `onError`. An error is a terminal signal: once `onError` is emitted, the subscription does not continue emitting elements or a second terminal signal.

An error can also occur after several elements:

```java
Flux<Integer> valuesThenFailure = Flux.concat(
    Flux.just(10, 20, 30),
    Flux.error(new IllegalStateException("Nguồn phía sau bị lỗi"))
);
```

The subscriber receives `10`, `20`, `30`, and then `onError`. Elements emitted earlier are not retracted. Downstream operators must properly handle a stream terminating with an error after partial data.

### Turning an error into a fallback branch

`onErrorResume` allows replacing an errored source with another Publisher:

```java
Mono<Profile> profile = remoteClient.fetchProfile(userId)
    .onErrorResume(NetworkException.class,
        error -> localCache.findProfile(userId));
```

If the source encounters `NetworkException`, the pipeline switches to reading from the cache. Errors of other types continue downstream. This approach works well when the cache is a fallback source capable of fulfilling the same business contract.

`onErrorReturn` uses a fixed value when an error occurs:

```java
Mono<Configuration> configuration = loadConfiguration()
    .onErrorReturn(Configuration.safeDefaults());
```

Be careful when using default values for errors. A default configuration can help the application start up, but it can also mask a failure to load configuration. If error observability or classification is required, record the exact error type and recover only in cases permitted by business rules.

### Distinguishing error observation from error recovery

`doOnError` adds an observational side action such as logging or incrementing a metric, without handling the error. The error still propagates downstream:

```java
Mono<Receipt> receipt = submitPayment(command)
    .doOnError(error -> metrics.increment("payment.failed"));
```

`onErrorMap` transforms the current error into another error type:

```java
Mono<Receipt> receipt = submitPayment(command)
    .onErrorMap(DatabaseException.class,
        error -> new PaymentStorageException("Không lưu được giao dịch", error));
```

`onErrorResume` replaces the error branch with another Publisher. These three mechanisms serve different purposes: observation, transformation, and recovery. Do not treat `doOnError` as a mechanism for swallowing errors.

## 4. Creating a No-Signal Source with `Mono.never()` and `Flux.never()`

`Mono.never()` and `Flux.never()` create Publishers that emit no `onNext`, no `onComplete`, and no `onError`.

```java
Mono<String> waitForever = Mono.never();
Flux<Event> silentStream = Flux.never();
```

They are useful in certain testing scenarios or when modeling a source that has no events yet and no termination condition within the scope of the subscription. In normal applications, consider carefully because the pipeline may hold resources and wait forever if there is no timeout or cancellation mechanism.

### Never vs. infinite emitting streams

A never source emits nothing at all. An infinite source can continuously emit data without completing on its own. For example:

```java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));
```

`Flux.interval` emits incrementing values periodically until cancelled or errored. It is a time-based infinite emitting source, not a never source. Because the timer keeps producing ticks on schedule, if there is no demand at the moment of emission, an interval source by default can signal an overflow error rather than waiting for the consumer to request. Choose an appropriate backpressure policy if downstream can be slow. This distinction is important:

| Characteristic | `Flux.never()` | `Flux.interval(...)` |
|---|---|---|
| Emits `onNext` | No | Yes, periodically |
| Self-completes | No | Typically does not self-complete |
| Can consume demand | No elements to consume | Yes; emission is subject to the Publisher's demand mechanism |
| Typical purpose | Testing waiting/no-signal states | Ticks, polling, or periodic events |

A pipeline using `Flux.interval` still needs to account for backpressure and processing rate. If downstream is slow, choose sampling, buffering, dropping, or load-handling approaches matching business requirements.

### Ending a wait with timeout

A never source can be placed under `timeout` so the pipeline has a terminating outcome:

```java
Mono<Response> response = Mono.<Response>never()
    .timeout(Duration.ofSeconds(3))
    .onErrorResume(TimeoutException.class,
        error -> Mono.just(Response.unavailable()));
```

If no signal arrives within the deadline, `timeout` emits a timeout error. `onErrorResume` then turns the timeout error into a fallback response. If you do not want a fallback value, you can let the timeout propagate the error to the caller.

Timeout is a pipeline policy external to the source; it does not turn `Mono.never()` into a self-completing Publisher. If the Subscriber cancels the subscription before the deadline, the pipeline also stops according to that cancellation.

## 5. Combining Empty, Error, and Never in a Pipeline

When combining multiple sources, define clearly which branch handles empty results, which handles errors, and which bounds waiting time.

```java
Mono<Account> account = primaryStore.findAccount(accountId)
    .switchIfEmpty(Mono.defer(() -> archiveStore.findAccount(accountId)))
    .switchIfEmpty(Mono.error(new AccountNotFoundException(accountId)))
    .onErrorResume(ArchiveUnavailableException.class,
        error -> Mono.just(Account.unavailable(accountId)))
    .timeout(Duration.ofSeconds(2));
```

The pipeline illustrates the following decisions:

1. If the primary store has the account, use that result.
2. If the primary store is empty, query the archive store.
3. If both are empty, emit `AccountNotFoundException`.
4. If the archive store fails with the selected error type, use the fallback state.
5. If the pipeline receives no signal within two seconds, `timeout` emits a timeout error.

Operator ordering affects the outcome. In the example, `timeout` comes after `onErrorResume`, so a timeout occurring after it is not handled by the earlier `onErrorResume` branch. If you want to recover from timeout as well, place `onErrorResume(TimeoutException.class, ...)` after `timeout` or adjust the operator order according to your intent.

A never source does not trigger `switchIfEmpty` because it does not complete. Nor does it trigger `onErrorResume` because there is no error. This is why timeout or cancellation is important when working with sources that might emit no signals.

## 6. Creating Publishers on Demand with `defer`

Reactor distinguishes pipeline assembly time from subscription time. `Mono.just(value)` takes a value already computed before creating the Publisher. If the expression computing the value has side effects or can throw an exception, it can run immediately at assembly time.

```java
Mono<Instant> assembledAt = Mono.just(Instant.now());

Mono<Instant> subscribedAt = Mono.defer(
    () -> Mono.just(Instant.now())
);
```

`assembledAt` keeps the timestamp evaluated when calling `Mono.just`. `subscribedAt` creates a fresh value on each subscription. `defer` also lets you produce an error at subscription time rather than executing source-creation logic eagerly at assembly time:

```java
Mono<User> user = Mono.defer(() -> {
    if (userId == null || userId.isBlank()) {
        return Mono.error(new IllegalArgumentException("userId rỗng"));
    }
    return repository.findById(userId);
});
```

The supplier of `defer` must return a Publisher. Each subscription invokes the supplier to obtain its Publisher. This is useful when each subscription needs to create a new operation, value, or error source.

Another option is `Mono.fromCallable` when the work produces a synchronous value:

```java
Mono<Report> report = Mono.fromCallable(() -> reportService.buildReport());
```

The callable is executed when there is a subscription. If the callable returns `null`, `Mono.fromCallable` completes empty; if the callable throws an exception, the error is converted into `onError`. If the work can block, schedule it on an appropriate scheduler, such as `subscribeOn(Schedulers.boundedElastic())`, instead of blocking on an event loop thread.

## 7. Testing the Three Source Types with StepVerifier

Tests should verify protocol signals rather than only checking return values.

### Testing an empty source

```java
StepVerifier.create(Mono.<String>empty())
    .verifyComplete();
```

`verifyComplete()` confirms that the Publisher completes normally. You can write `StepVerifier.create(Mono.empty()).verifyComplete()` concisely if no additional checks are needed.

### Testing an error source

```java
StepVerifier.create(
        Mono.error(new IllegalStateException("boom"))
    )
    .expectErrorMessage("boom")
    .verify();
```

If you need to verify the exception type, use `expectError(IllegalStateException.class)` or `expectErrorMatches` to check specific conditions.

### Testing a never source and cancellation

```java
StepVerifier.create(Mono.<String>never())
    .expectSubscription()
    .expectNoEvent(Duration.ofMillis(200))
    .thenCancel()
    .verify();
```

`expectSubscription()` verifies that the subscription was established. `expectNoEvent` verifies that no further signals arrive during that period; then `thenCancel()` actively cancels so the test finishes. Do not let a test wait indefinitely.

### Testing timeout

```java
StepVerifier.withVirtualTime(() ->
        Mono.<String>never()
            .timeout(Duration.ofSeconds(5))
    )
    .thenAwait(Duration.ofSeconds(5))
    .expectError(TimeoutException.class)
    .verify();
```

Virtual time lets you test time-based behavior without waiting five real seconds. For complex schedulers or time operators, create the pipeline inside `withVirtualTime`'s supplier so Reactor can apply the virtual scheduler at assembly time.

Cases that should be included in the test suite:

| Case | What to verify |
|---|---|
| `Mono.empty()` | No `onNext`, has `onComplete`. |
| `Flux.empty()` | No elements, has `onComplete`. |
| `Mono.error()` / `Flux.error()` | Has `onError` with expected type or message; no signals after error. |
| `switchIfEmpty` | Fallback branch is subscribed only when upstream is empty. |
| `onErrorResume` | Fallback branch runs only for matching errors. |
| `Mono.never()` | No signals during observation window; cancellation ends the test. |
| `never().timeout(...)` | Timeout produces an error after the configured deadline. |
| `defer` | Supplier is invoked per subscription, not once at assembly time. |

## 8. Common Mistakes

| Anti-pattern | Consequence | How to handle |
|---|---|---|
| Using `null` to represent missing data | `null` is not a valid Reactive Streams element; easily causes unclear errors. | Return `Mono.empty()` or a result type that explicitly represents the state. |
| Treating empty as error | Creates exceptions for a normal business outcome, increasing overhead and log noise. | Use `switchIfEmpty` or `defaultIfEmpty` where appropriate. |
| Expecting `switchIfEmpty` to handle errors | Fallback branch does not run when upstream terminates with `onError`. | Use `onErrorResume` for errors. |
| Expecting `onErrorResume` to handle never | No error occurs, so the operator is never triggered. | Use `timeout` or cancellation to bound waiting time. |
| Confusing `Flux.interval` with `Flux.never` | Overlooks that interval emits elements continuously. | Distinguish a no-signal source from an infinite emitting source. |
| Buffering or waiting forever without a cancellation policy | Holds resources long-term and can exhaust resources. | Set timeouts, bound queues, and manage cancellation. |
| Creating the fallback source eagerly at pipeline assembly | Can run unnecessary logic or use stale state. | Use `Mono.defer` / `Flux.defer` for per-subscription sources. |

## 9. Source Selection Checklist

Before creating or combining a source, ask yourself:

- Is having no data a valid successful outcome? If yes, use empty.
- Does a failed operation need to propagate the cause to the caller? If yes, emit error and recover only from defined errors.
- Can the source emit no signals for a long time? If yes, specify a timeout or cancellation.
- Does an infinite source emit data continuously or stay completely silent? Choose handling according to exact semantics.
- Should the fallback source be created at assembly time or only when that branch is subscribed? Use `defer` when deferral is needed.
- Have tests verified `onNext`, `onComplete`, `onError`, and cancellation?

When empty, error, and never are modeled properly, `Mono`/`Flux` pipelines clearly express business outcomes, failures, and waiting states. That enables fallback, timeout, error-handling, and testing operators to work properly with the Reactive Streams Publisher–Subscriber contract and backpressure.

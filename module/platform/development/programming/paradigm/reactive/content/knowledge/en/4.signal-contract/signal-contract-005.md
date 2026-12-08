# Propagating Errors via Signals vs. Throwing Exceptions Directly

In the `REACTIVE_PROGRAMMING` module—learning reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem—it is essential to distinguish two ways an error travels through a program: an exception thrown directly in normal Java call flow, and an error delivered to a subscriber via the `onError` signal.

Both approaches can carry the very same `Throwable` object, yet they occur at different times and boundaries. Recognizing the exact boundary helps you choose the right handling mechanism, preventing errors from escaping where you did not intend or terminating the pipeline unexpectedly.

## 1. Two ways errors propagate

**Throwing an exception directly** occurs when a Java statement executes and throws an error at the moment that statement runs. The exception unwinds up the call stack of the current thread. Without an appropriate `try-catch`, it continues exiting the calling method.

**Propagating an error via a reactive signal** occurs when a `Publisher` is already able to emit signals and stream processing encounters an error. The Publisher delivers the error object to the subscriber via `onError(Throwable)`. This is a terminal signal of the subscription: after `onError`, that subscription must not emit any more `onNext` or `onComplete`.

| Aspect | Direct exception | `onError` signal |
|---|---|---|
| Mechanism | Throwing a `Throwable` in a Java call | Publisher calls `Subscriber.onError` |
| Timing | Immediately when the failing statement executes | When the source or an operator in the pipeline detects an error |
| Propagation path | Call stack of the current thread | Signal flow of the subscription |
| Handling location | `try-catch` in upper stack frames | Error-handling operators or `Subscriber.onError` |
| Meaning for the stream | A Publisher might not even have been created yet | The subscription terminates with an error |

The key difference does not lie in the exception class itself. A `NumberFormatException` can be thrown directly or converted into an `onError` signal, depending on where the conversion executes.

## 2. The Reactive Streams signal contract

For each subscription, a valid signal sequence has the general form:

```text
onSubscribe(subscription)
    onNext(value)       // zero or more times
    onNext(value)
    ...
    onComplete()        // successful termination
        OR
    onError(error)      // error termination
```

`onComplete` and `onError` are mutually exclusive terminal signals. A subscription terminates with only one of the two; no `onNext` signal is sent after a terminal signal. Therefore, `onError` is not merely a log notification: it is part of the stream lifecycle control protocol.

Backpressure regulates the number of `onNext` elements the subscriber requests via `Subscription.request(n)`. A terminal signal can still be sent without requiring additional demand for an element. Accordingly, do not treat `onError` as a data element sitting in the `onNext` queue.

## 3. Exceptions occurring before a Publisher is created

Java evaluates method arguments before invoking the method itself. Therefore, in the following example, `Integer.parseInt` runs before `Mono.just`:

```java
String raw = "not-a-number";

Mono<Integer> number = Mono.just(Integer.parseInt(raw));
```

`Integer.parseInt(raw)` throws `NumberFormatException` as soon as the line executes. `Mono.just` has not been called yet and the `number` variable has not received a Publisher. No subscription exists to receive `onError`.

To turn this synchronous error into a failing Publisher, you can catch the exception and create `Mono.error`:

```java
Mono<Integer> parseEagerly(String raw) {
    try {
        return Mono.just(Integer.parseInt(raw));
    } catch (NumberFormatException error) {
        return Mono.error(error);
    }
}
```

The method above still performs parsing immediately when called. The difference is that it explicitly turns the exception into a Publisher that terminates with `onError`.

## 4. Putting error-prone work inside the pipeline

If you want a computation to run only upon subscription and have errors propagated under the reactive contract, place the work inside a source or operator capable of translating exceptions into error signals.

### Using `fromCallable`

```java
Mono<Integer> parseOnSubscribe(String raw) {
    return Mono.fromCallable(() -> Integer.parseInt(raw));
}
```

`fromCallable` invokes the `Callable` when the Publisher is subscribed to. If the callable returns a value, the Mono emits that value and completes. If the callable throws an exception, Reactor converts the exception into `onError` for the subscriber.

### Using the `map` operator

```java
Mono<Integer> number = Mono.just("not-a-number")
    .map(Integer::parseInt);
```

`Mono.just` creates a source containing a valid string. When the subscription executes `map`, the mapping function is invoked. If `Integer.parseInt` throws `NumberFormatException`, Reactor catches the error thrown from the operator's function and propagates it downstream as `onError`.

### Using `defer` to defer source creation

```java
Mono<Integer> parseWithDefer(String raw) {
    return Mono.defer(() -> Mono.just(Integer.parseInt(raw)));
}
```

The supplier in `defer` runs only when there is a subscription. If creating the Publisher inside the supplier throws an exception, Reactor converts that error into the error signal of the returned Mono.

These three approaches differ in execution timing, yet all place the error-prone work inside a boundary managed by Reactor. Choose `fromCallable` for a synchronous task returning a single value; choose `map` to transform an existing element; choose `defer` when you need to defer creating the Publisher itself or select a source per subscription.

## 5. Identifying which boundary an error belongs to

| Origin location | Example | Typical outcome |
|---|---|---|
| Java expression outside the pipeline | `Mono.just(parse(raw))` | Thrown directly when calling the pipeline construction method |
| Function invoked by a Reactor operator | `map(value -> parse(value))` | Reactor converts the function's exception into `onError` |
| Task wrapped by a deferred source | `Mono.fromCallable(() -> read())` | Exception from the task becomes `onError` |
| Supplier of `defer` | `Mono.defer(() -> createSource())` | Exception while running the supplier becomes `onError` |
| Creating a source violating input constraints | `Mono.just(null)` | May throw synchronously immediately when calling the API |

Reactive Streams does not allow `null` as an element signal. Therefore, do not use `null` to represent an error or an absent value. Use `Mono.empty()` for the no-element case, or `Mono.error(cause)` for the failure case. APIs that validate arguments right when creating a source may also throw exceptions directly; that is not a signal of a subscription that does not yet exist.

You can visualize the execution boundary as follows:

```mermaid
flowchart TD
    A[Code calls pipeline assembly method] --> B{Where does the error occur?}
    B -->|Outside Publisher| C[Throws exception along call stack]
    C --> D[Caller's try-catch]
    B -->|Inside Reactor source or operator| E[Reactor catches exception]
    E --> F[Subscriber receives onError]
    F --> G{Recovery operator present?}
    G -->|Yes| H[Switches to fallback source]
    G -->|No| I[Subscription terminates with error]
```

The diagram describes the behavior of common Reactor sources and operators. You should not overgeneralize that every exception anywhere in the application automatically becomes `onError`. An error occurring before pipeline assembly, inside code invoking the subscriber, or in an API outside Reactor's handling boundary still needs to be evaluated according to the contract of that location.

## 6. Handling error signals in the pipeline

Once an error has become `onError`, error-handling operators decide whether that signal is observed, transformed, retried, or replaced.

**`doOnError` only observes the error.** This operator is suitable for logging, incrementing metrics, or adding side effects. It does not turn an error into success; without a subsequent recovery operator, the error still reaches the subscriber.

```java
Mono<User> user = userRepository.findById(userId)
    .doOnError(error -> log.warn("Unable to read user {}", userId, error));
```

**`onErrorMap` changes the exception type or details.** The signal remains an error, but downstream receives the mapped exception.

```java
Mono<User> user = userRepository.findById(userId)
    .onErrorMap(
        DataAccessException.class,
        error -> new UserReadException(userId, error)
    );
```

**`onErrorResume` switches to a fallback Publisher.** This operator is useful when a fallback plan exists or you need to convert an error into another processing stream.

```java
Mono<Profile> profile = profileRepository.findById(userId)
    .onErrorResume(CacheUnavailableException.class,
        error -> backupProfileRepository.findById(userId));
```

If the fallback Publisher emits data and completes, downstream observes the fallback result. If the fallback Publisher also errors, that error continues propagating downstream.

**`onErrorReturn` provides a default value.** This is a simple recovery approach when a replacement value makes business sense.

```java
Mono<String> displayName = accountService.loadName(userId)
    .onErrorReturn("Unknown");
```

**`retry` or `retryWhen` re-subscribes to the source according to a policy.** Retry does not make the previous failed execution succeed; it asks the source to run again. Use it only when the operation can be repeated safely or idempotency protection is already in place. If retry attempts are exhausted, the final error can still be propagated via `onError`.

Choose operators according to your intent: observe with `doOnError`, change error types with `onErrorMap`, recover with `onErrorResume` or `onErrorReturn`, and retry in a controlled manner with `retry`/`retryWhen`. Do not use `doOnError` expecting it to swallow the error.

## 7. Combined example: loading an order

Suppose a repository returns `Optional<Order>` and can throw `SQLException`. We want the query to run only upon subscription, report a clear error if the order is not found, and translate data-access errors into a business-layer exception.

```java
Mono<Order> loadOrder(String orderId) {
    return Mono.fromCallable(() -> repository.findById(orderId))
        .flatMap(result -> result
            .<Mono<Order>>map(Mono::just)
            .orElseGet(() -> Mono.error(
                new OrderNotFoundException(orderId)
            ))
        )
        .map(this::validateOrder)
        .onErrorMap(SQLException.class,
            error -> new OrderReadException(orderId, error));
}
```

How the pipeline progresses:

1. Calling `loadOrder` only assembles the Publisher; the repository has not been called yet.
2. Upon subscription, `fromCallable` calls the repository. If the repository throws `SQLException`, the error becomes `onError`.
3. If the repository returns `Optional.empty()`, `flatMap` turns that case into `Mono.error(OrderNotFoundException)`.
4. If an order is present, `map` validates it. An exception thrown inside `validateOrder` also becomes `onError`.
5. `onErrorMap` translates specifically `SQLException` into `OrderReadException`. `OrderNotFoundException` and other non-matching errors continue propagating untouched.

The example assumes `repository.findById` returns `Optional<Order>` and `validateOrder` returns an `Order`. Actual application types may vary, but the principle remains: place error-prone operations inside reactive sources/operators and explicitly choose how errors propagate to callers.

## 8. Testing the difference

You can use JUnit to confirm that a direct exception occurs before a Publisher exists:

```java
@Test
void eagerExpressionThrowsBeforePublisherExists() {
    assertThrows(NumberFormatException.class, () -> {
        Mono<Integer> number = Mono.just(Integer.parseInt("abc"));
    });
}
```

With `StepVerifier`, verify errors propagated as Publisher signals:

```java
@Test
void exceptionInsideMapBecomesOnError() {
    Mono<Integer> number = Mono.just("abc")
        .map(Integer::parseInt);

    StepVerifier.create(number)
        .expectError(NumberFormatException.class)
        .verify();
}

@Test
void exceptionInsideCallableBecomesOnError() {
    Mono<Integer> number = Mono.fromCallable(
        () -> Integer.parseInt("abc")
    );

    StepVerifier.create(number)
        .expectErrorMatches(error ->
            error instanceof NumberFormatException
        )
        .verify();
}
```

The latter two tests demonstrate that the error occurs when the subscription executes the source or operator and is observed by `StepVerifier`. The first test confirms that the Java expression is evaluated eagerly at assembly time, so the exception is thrown directly to the caller.

## 9. How to choose and review

When encountering an error in reactive code, check these questions in order:

1. **Has the Publisher been created yet?** If the error occurs while evaluating arguments or statements outside the pipeline, handle it as a regular Java exception or explicitly convert it into `Mono.error`/`Flux.error`.
2. **Is the work inside a Reactor source or callback?** If yes, appropriate sources and operators generally convert exceptions thrown during execution into `onError`.
3. **What should downstream do?** Logging, mapping, falling back to another source, returning a default value, or retrying are distinct decisions; pick the corresponding operator.
4. **Is the error actually recovered?** `doOnError` only observes. Without a replacement or recovery operator, the subscription still terminates with an error.
5. **Are you testing the right boundary?** Use `assertThrows` for synchronous errors before the Publisher and `StepVerifier.expectError...` for errors propagated as signals.

Once you clearly grasp the boundary between the Java call stack and the Publisher–Subscriber signal protocol, you can accurately predict when an error appears, where it is observed, and the termination state of the stream. This is the foundation for building `Mono`/`Flux` pipelines with clear, testable error behavior.

# Limitations and Risks of `onErrorContinue` in Reactor

`onErrorContinue` can help a Reactor pipeline skip a failing element in certain operators and continue processing subsequent elements. This mechanism is useful when an error belongs solely to one item, such as an unparseable string or an invalid record. However, `onErrorContinue` is not a general-purpose error handler for an entire pipeline. It works only with operators that support continuation strategy, operates upstreamward, and can make the behavior of a pipeline segment hard to spot when reading code.

This topic belongs to the **Errors and Recovery** chapter of REACTIVE_PROGRAMMING. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. When deciding to use `onErrorContinue`, determine clearly which error types may be skipped, which operators support it, which items will be lost, and which side effects may already have occurred before the exception was thrown.

## What Does `onErrorContinue` Actually Do?

In Reactive Streams, `onError` is a subscription's terminal signal. Once a Publisher emits `onError`, that subscription cannot continue receiving `onNext`. However, another case exists: an operator is processing an item received via `onNext`, and the element-processing function throws an exception. Reactor includes a mechanism for handling errors raised during element processing; certain operators can participate in a continuation strategy, drop the failing element, and move on to the next one.

`onErrorContinue` configures this strategy for supporting upstream operators. Example:

```java
import reactor.core.publisher.Flux;

Flux.just("10", "20", "bad", "40")
    .map(Integer::parseInt)
    .onErrorContinue(NumberFormatException.class, (error, value) ->
        System.err.println("Skip value=" + value + ": " + error.getMessage())
    )
    .subscribe(System.out::println);
```

Because `map` supports this strategy, the output consists of `10`, `20`, `40`. The `"bad"` item is skipped when `Integer.parseInt` throws `NumberFormatException`. The callback receives the exception and the offending input value so the application can log or record metrics.

The key point is that the error occurs while an operator processes an element. `onErrorContinue` does not take a terminal `onError` already emitted by a source and turn it into a skippable item. If the source emits `Flux.error(...)`, or an inner Publisher emits a terminal error, that error still needs an appropriate Publisher-level recovery strategy.

## Operator Placement Determines the Scope of Effect

`onErrorContinue` has special semantics: it configures behavior for compatible operators located upstream of it. It does not configure operators located downstream.

```java
// Hook placed after map: can configure the upstream map.
Flux.just("1", "bad", "3")
    .map(Integer::parseInt)
    .onErrorContinue((error, value) -> logSkipped(value, error));

// Hook placed before map: does not configure the downstream map.
Flux.just("1", "bad", "3")
    .onErrorContinue((error, value) -> logSkipped(value, error))
    .map(Integer::parseInt);
```

In the second example, `map` sits after the hook. If `map` throws an exception, the preceding hook does not handle it; the error terminates the subscription. When reading an operator chain, trace backward from where the error arises toward the source: a hook can affect only supporting operators upstream of where the hook is placed.

Because this mechanism is propagated through Reactor's Context, its effective scope can occasionally extend wider than a single `map` call right next to `onErrorContinue`. An upstream operator or shared library called upstream may fall under the strategy without the caller realizing it. This is why code using `onErrorContinue` can behave surprisingly when pipelines are refactored or reused in a different context.

## Only Certain Operators Support the Continuation Strategy

Not every operator can safely drop an item and keep going. Certain Reactor operators support per-element error handling, such as compatible mapping or filtering operators. Other operators may not support the strategy, or errors may arise where no "current element" exists to skip.

| Error Origin | Is `onErrorContinue` a Suitable Choice? | Reason |
|---|---|---|
| `map` function parsing an element throws `NumberFormatException` | Possibly, if the operator supports it and the hook is downstream of `map` | A specific element caused an error while processing `onNext` |
| Predicate in an element-processing operator throws an exception | Depends on operator support for the strategy | Check the specific operator's contract |
| Source Publisher emits `onError` due to connection drop | No | This is a terminal signal from the source, not a per-element operator error |
| Inner Publisher in `flatMap` emits `onError` | Generally avoid using `onErrorContinue` here | The inner Publisher already emitted a terminal signal; recover that inner Publisher |
| Final `subscribe` callback throws an exception | No | This fails in the final consumer, not an upstream operator transforming an element |
| Side effect already occurred before processing threw an exception | Cannot auto-undo | Skipping the element does not roll back already-executed side effects |

To know whether a specific operator supports `onErrorContinue`, consult the API documentation and behavior for your project's Reactor version. Never infer support merely because an operator sits in the same pipeline as `map`.

## Risks of Using It as a Generic Error Catcher

### Can Mask Programming or Infrastructure Errors

If you use a broad callback without filtering error types, exceptions that should fail the pipeline can end up treated as skippable element errors. For example, `NumberFormatException` from malformed input may be acceptable to skip; `IllegalStateException` from invalid system state or a bug generally needs to surface.

You can restrict which exception types are handled:

```java
Flux.just("10", "bad", "30")
    .map(Integer::parseInt)
    .onErrorContinue(NumberFormatException.class, (error, value) ->
        recordInvalidInput(value, error)
    );
```

Errors outside `NumberFormatException` are not matched by this filtered callback and can continue propagating as terminal errors. Restricting error types clarifies policy, though you must still confirm the upstream operator supports continuation mode.

### Skipped Elements Can Break Business Consistency

A pipeline may complete normally after skipping an item, yet "complete" does not mean the data is complete. If the skipped item is a transaction, balance update, or inventory control event, continuing can leave invalid state.

For instance, if a summation step skips a malformed transaction line, the total no longer represents the full input dataset. Decide by business rules whether invalid items may be dropped, routed to a dead-letter stream, or must halt the batch for investigation.

### Side Effects Are Not Rolled Back

`onErrorContinue` drops the element at the failing operator; it does not undo side effects executed prior to the exception. If the handler already sent an email, wrote partial records, or called an external service before throwing, skipping the item can leave partial state behind.

```java
Flux<Order> processed = orders
    .map(order -> {
        auditService.recordAttempt(order); // side effect already occurred
        validateAndEnrich(order);          // may throw exception
        return order;
    })
    .onErrorContinue((error, order) -> logRejected(order, error));
```

If `validateAndEnrich` fails, `recordAttempt` still ran. Do not view `onErrorContinue` as a transaction or compensation mechanism. Separate pure validation from side effects, place transactions at proper boundaries, or design idempotent operations with explicit compensation steps.

### The Error-Handling Callback Itself Can Fail

The callback passed to `onErrorContinue` should be short, safe, and non-throwing. If logging, sending metrics, or writing to a dead-letter store fails inside that callback, the new error can alter pipeline outcomes or turn into a dropped error depending on context. Never assume errors inside the callback are safely ignored automatically.

If persisting failed records is mandatory, engineer reliability into the dead-letter path itself. Incrementing a counter alone may fail audit requirements; conversely, calling blocking storage directly inside the callback can stall signal-emitting threads.

## `onErrorContinue` Is Not Equivalent to `onErrorResume`

The two operators differ in scope and purpose:

| Operator | Role | Recovery Scope |
|---|---|---|
| `onErrorContinue` | Lets compatible upstream operators skip a failing element during `onNext` processing and continue | Single element at supporting operators; scope propagates backward upstream |
| `onErrorResume` | Switches to a fallback Publisher when a Publisher emits an error | Replaces the remainder of the failed Publisher |
| `onErrorMap` | Transforms one exception type into another | Remains a terminal error, only changes exception type or semantics |
| `doOnError` | Observes errors, logs, or records metrics | Does not recover; error keeps propagating downstream |
| `onErrorComplete` | Turns an error into normal completion | Ends the current stream without continuing to trailing source items |

Example showing `onErrorResume` placed after a parsing chain cannot automatically resume after the failed item:

```java
Flux.just("10", "bad", "30")
    .map(Integer::parseInt)
    .onErrorResume(NumberFormatException.class, error -> Flux.empty());
```

Once `"bad"` errors, the upstream Publisher has terminated. `onErrorResume` replaces the rest with an empty Flux; `"30"` is never processed. To recover per element, create an inner Publisher per element and place `onErrorResume` inside that inner Publisher.

## Clearer Alternative: Local Recovery in `flatMap` or `concatMap`

In many cases, a clearer and safer approach is isolating each element's work:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> parsed = Flux.just("10", "bad", "30")
    .concatMap(raw ->
        Mono.fromCallable(() -> Integer.parseInt(raw))
            .onErrorResume(NumberFormatException.class, error -> {
                recordInvalidInput(raw, error);
                return Mono.empty();
            })
    );
```

Each element spawns its own `Mono`. If parsing succeeds, the Mono emits an integer. If parsing fails, `onErrorResume` inside the Mono turns that error into `Mono.empty()`. `concatMap` moves on to subscribe to the next element's inner Publisher while preserving input order.

If items are independent and can run concurrently, use `flatMap` with a suitable concurrency bound:

```java
Flux<Integer> parsed = Flux.just("10", "bad", "30")
    .flatMap(raw ->
        Mono.fromCallable(() -> Integer.parseInt(raw))
            .onErrorResume(NumberFormatException.class, error -> Mono.empty()),
        8
    );
```

`flatMap` can emit results in inner Publisher completion order rather than input order. The `8` parameter limits how many inner Publishers run concurrently; pick a limit matching the actual resource footprint. If order is mandatory, prefer `concatMap` or an order-preserving operator.

The benefit of local recovery is that its scope is immediately visible inside the mapper. Readers can see exactly which element is attempted, which error types are handled, and what fallback Publisher is returned. This also avoids implicitly reconfiguring unrelated upstream operators.

## When Might `onErrorContinue` Still Be Considered?

`onErrorContinue` can be useful in a short, localized pipeline where:

- The error arises in an operator verified to support continuation strategy.
- The error pertains only to the current element, not a terminal source failure.
- Skipping elements is acceptable under business rules.
- The callback can record errors safely without hard-to-control side effects.
- The hook scope is narrow, readable, and tested.

Even then, document why skipping elements is valid and confirm the chosen operator supports this behavior. When a pipeline grows across many operators, multiple sources, or reusable library modules, local recovery is usually easier to maintain.

## Testing Actual Limitations and Behavior

Do not test only that a pipeline completes. Verify which elements are skipped, which errors still propagate, and whether subsequent elements continue processing.

### Testing Supporting Operators and Hook Placement

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class OnErrorContinueTest {
    @Test
    void continuesForInvalidElementInMap() {
        Flux<Integer> result = Flux.just("1", "bad", "3")
            .map(Integer::parseInt)
            .onErrorContinue(NumberFormatException.class,
                (error, value) -> { /* record rejected value */ });

        StepVerifier.create(result)
            .expectNext(1, 3)
            .verifyComplete();
    }

    @Test
    void hookBeforeMapDoesNotConfigureDownstreamMap() {
        Flux<Integer> result = Flux.just("1", "bad", "3")
            .onErrorContinue(NumberFormatException.class,
                (error, value) -> { /* hook is upstream of map */ })
            .map(Integer::parseInt);

        StepVerifier.create(result)
            .expectNext(1)
            .expectError(NumberFormatException.class)
            .verify();
    }
}
```

The first test confirms `map` supports continuation strategy in that configuration position. The second test confirms a hook placed before `map` does not configure the downstream operator. Run such tests against the exact Reactor version used in your application.

### Testing Source Terminal Errors

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> sourceFailure = Flux.concat(
    Flux.just(1, 2),
    Flux.error(new IllegalStateException("source disconnected"))
).onErrorContinue((error, value) -> recordSkipped(value, error));

StepVerifier.create(sourceFailure)
    .expectNext(1, 2)
    .expectError(IllegalStateException.class)
    .verify();
```

The source emits a terminal error. There is no specific `onNext` item failing inside an operator to skip, so `onErrorContinue` does not turn a source failure into normal completion.

### Testing Local Recovery

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

Flux<Integer> perElement = Flux.just("1", "bad", "3")
    .concatMap(raw -> Mono.fromCallable(() -> Integer.parseInt(raw))
        .onErrorResume(NumberFormatException.class, error -> Mono.empty()));

StepVerifier.create(perElement)
    .expectNext(1, 3)
    .verifyComplete();
```

This test confirms the generally more controllable alternative: errors are handled inside the Publisher corresponding to the failed element, and the outer source keeps emitting remaining elements.

## Checklist When Reviewing Code Using `onErrorContinue`

Before approving a pipeline containing `onErrorContinue`, answer these questions:

1. In which operator is the exception thrown, and while processing which element?
2. Does that operator support continuation mode in the project's Reactor version?
3. Is the hook placed downstream of the failing operator to target the right scope?
4. Can expected data errors be distinguished from programming or infrastructure errors?
5. Will skipped items lose required data or break business invariants?
6. Have any side effects already executed before the exception was thrown that require compensation?
7. Is the error callback thread-safe, non-blocking, and non-throwing?
8. Are metrics, logs, or dead-letter paths present to track skipped item counts?
9. Are there tests for element errors, source terminal errors, hook placement, and subsequent items?

If any of these cannot be answered clearly, switch to local recovery inside inner Publishers or let errors propagate according to application policy.

## Common Design Mistakes

**Treating `onErrorContinue` as a catch-all.** It does not handle every error type and cannot convert terminal signals into skippable elements.

**Placing the hook before the failing operator.** Hooks do not configure downstream operators. Chain placement defines the scope of effect.

**Assuming every operator supports it.** Only compatible operators can skip an element and continue. Check API docs and test on your actual Reactor version.

**Using the hook over a wide scope.** The strategy can affect upstream operators across a pipeline segment or shared library, making refactoring unpredictable.

**Skipping errors without evaluating side effects.** Dropping an item does not roll back service calls, writes, or operations executed before the exception.

**Swallowing infrastructure errors as data errors.** Handle only business-approved exception types; connection drops, timeouts, or invalid system state usually need separate strategies.

**Not testing placement and error types.** A test asserting only pipeline completion does not prove critical errors still propagate properly.

## Self-Check

1. What kind of errors does `onErrorContinue` handle, and why cannot it turn `Flux.error(...)` into a normally continuing stream?
2. Why does a hook placed after `map` affect `map`, whereas a hook placed before `map` does not?
3. What determines whether an operator can participate in `onErrorContinue`'s strategy?
4. What risks arise if an `onErrorContinue` callback handles both data errors and infrastructure errors?
5. Why does skipping an element not equal rolling back side effects?
6. When is recovery via `onErrorResume` inside `flatMap` or `concatMap` easier to control?
7. What tests are needed to prove the hook does not swallow source terminal errors?

`onErrorContinue` is a specialized tool for errors raised while a compatible operator processes a single element. When tightly scoped and explicitly tested, it can be useful; when you need a clearer, localized, and more predictable recovery policy, place `onErrorResume` inside the per-element Publisher.

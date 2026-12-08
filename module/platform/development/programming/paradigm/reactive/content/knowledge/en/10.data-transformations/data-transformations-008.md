# Distinguishing Data Transformation from Side-Effect Observation

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` pipelines describe how data flows through asynchronous processing steps under the `Publisher–Subscriber` contract. A pipeline often needs both to transform data to produce business results and to log, record metrics, or monitor the subscription lifecycle. These two groups of work serve different purposes: **transformation operators produce a new output data stream**, whereas **side-effect observation operators monitor signals without intending to alter the elements passing through**.

Clearly distinguishing the two groups makes pipelines easier to read, test, and predict. It also avoids mistakes such as logging and accidentally altering data, calling an external service with a detached subscription, or treating error observation as if it had recovered from the error.

## 1. Two Different Purposes in One Pipeline

Consider an order stream. The application needs to discard invalid orders, normalize order IDs, and count the number of orders passing through the pipeline. These operations play different roles:

- `filter` decides which elements continue downstream.
- `map` produces a normalized value from the input element.
- `doOnNext` observes an element passing through a position, for example to log or increment a metric counter.

```java
Flux<Order> acceptedOrders = orderSource()
    .filter(Order::isValid)
    .map(Order::normalize)
    .doOnNext(order -> metrics.increment("orders.accepted"));
```

`filter` and `map` determine the data that downstream receives. `doOnNext` performs an observational action when an element passes through; it does not return a new `Order` and does not replace the element in the stream.

You can visualize the pipeline as follows:

```text
Publisher<Order>
      |
      v
   filter       -- decides whether to keep or drop the element
      |
      v
    map         -- creates the transformed output value
      |
      v
  doOnNext      -- observes, logs, or records metrics
      |
      v
  Subscriber
```

A simple rule of thumb is: if the question is "what data will downstream receive?", look for transformation operators. If the question is "what just happened?", consider observation operators.

## 2. Transformation Operators Change the Data Stream

Transformation operators receive signals from upstream and define the data or signal flow that downstream will observe. Some commonly used operators:

| Operator | Role | Effect on Data |
|---|---|---|
| `map` | Maps each element to another value | Changes element type or content |
| `filter` | Evaluates a condition for each element | Drops elements that do not meet the condition |
| `flatMap` | Maps each element to a Publisher and merges results | One input can produce zero, one, or many outputs; results may interleave |
| `concatMap` | Maps each element to a Publisher and concatenates results in order | Preserves order across inner Publishers |
| `switchMap` | Switches to the latest Publisher, cancelling the previous one | Older results may be cancelled when new input arrives |
| `distinct` | Removes duplicate elements by comparison rules | Downstream does not receive duplicate elements |
| `scan` | Accumulates state across elements | Emits accumulated state after each step |

Example with `map` and `filter`:

```java
Flux<String> normalizedIds = Flux.just(" ord-01 ", "", " ord-02 ")
    .map(String::trim)
    .filter(id -> !id.isEmpty())
    .map(String::toUpperCase);
```

Downstream receives `ORD-01` and `ORD-02`. The operators clearly define how data is converted from input to output. Reordering `filter` and `map` can change the result when the transformation affects the filter condition.

With `flatMap`, asynchronous work becomes part of the stream:

```java
Flux<OrderView> views = orderSource()
    .flatMap(order -> customerClient.findById(order.customerId())
        .map(customer -> OrderView.from(order, customer)));
```

Each order is mapped to a `Mono<Customer>`, then builds an `OrderView` once customer data is ready. The result of the asynchronous operation participates in the same pipeline, so downstream can receive errors, cancel the subscription, and regulate demand across that stream. The output order of `flatMap` does not necessarily match the input order of orders; if sequential ordering is needed, consider `concatMap`.

## 3. Observation Operators Record What Happens

The `doOn...` operators in Reactor let you attach callbacks to the pipeline's lifecycle and signals. They are typically used for logging, metrics, tracing, debugging, or updating observational state.

| Operator | Callback Timing | Downstream Data |
|---|---|---|
| `doOnSubscribe` | When receiving a `Subscription` from upstream | Does not alter elements |
| `doOnRequest` | When downstream requests demand | Does not alter elements |
| `doOnNext` | When an element passes the operator's position | Remains the same element |
| `doOnComplete` | When upstream completes normally | Does not alter completion signal |
| `doOnError` | When upstream emits an error | Does not automatically recover from error |
| `doOnCancel` | When the subscription is cancelled | Does not turn cancellation into completion |
| `doFinally` | When the stream terminates via complete, error, or cancel | Observes the final signal type |
| `doOnEach` | When any signal passes the operator's position | Does not alter the signal |

Example:

```java
Flux<Order> orders = orderSource()
    .doOnSubscribe(subscription -> log.info("Order stream subscribed"))
    .doOnRequest(n -> log.debug("Order demand: {}", n))
    .doOnNext(order -> log.info("Received order {}", order.id()))
    .doOnError(error -> log.error("Order stream failed", error))
    .doFinally(signal -> log.info("Order stream ended: {}", signal));
```

These callbacks do not create a new `Order`, do not filter elements, and do not replace an error signal with another result. They observe events occurring at their position in the pipeline.

### `doOnNext` is not `map`

The following two expressions have different purposes:

```java
Flux<Order> transformed = orderSource()
    .map(order -> order.withStatus("RECEIVED"));

Flux<Order> observed = orderSource()
    .doOnNext(order -> log.info("Received {}", order.id()));
```

In `transformed`, the mapper function returns an `Order` for downstream to receive. In `observed`, the callback returns `void`; downstream continues receiving the exact element emitted from upstream.

Do not use `map` just to log and return the original element unchanged:

```java
// Works, but misrepresents the purpose of the processing step.
Flux<Order> awkward = orderSource()
    .map(order -> {
        log.info("Received {}", order.id());
        return order;
    });
```

Use `doOnNext` for observational actions. When reading the code, others will know that step is not intended to transform data.

## 4. Operator Position Determines What Is Observed

An observation callback sees signals at the position where it is placed. Therefore, placing the same `doOnNext` before or after `map` observes different values:

```java
Flux<Integer> values = Flux.just("10", "20")
    .doOnNext(raw -> log.info("Raw value: {}", raw))
    .map(Integer::parseInt)
    .doOnNext(parsed -> log.info("Parsed value: {}", parsed));
```

The first callback receives strings (`"10"`, `"20"`); the second callback receives integers (`10`, `20`). Both observe the stream at two different stages.

The same applies to errors. A `doOnError` placed before `onErrorResume` observes the original error. Placed after `onErrorResume`, it only observes errors that continue propagating downstream after the recovery step (if any):

```java
Mono<Profile> profile = loadProfile(userId)
    .doOnError(error -> log.warn("Original lookup failed", error))
    .onErrorResume(error -> loadGuestProfile())
    .doOnError(error -> log.error("Fallback also failed", error));
```

If `loadProfile` fails but `loadGuestProfile` succeeds, the first callback runs while the second does not. If the fallback also fails, the second callback observes the fallback error. Where an observation operator is placed is part of the pipeline's semantics.

## 5. Observing Errors Differs from Handling or Recovering Errors

`doOnError` is an observation callback. It is suited for logging, incrementing error counters, or emitting diagnostic info. It does not turn a failing stream into a succeeding stream.

```java
Mono<Profile> observed = loadProfile(userId)
    .doOnError(error -> metrics.increment("profile.lookup.errors"));
```

If `loadProfile` emits `onError`, `observed` still terminates with that error. To choose an alternative result, use an error-handling operator:

```java
Mono<Profile> recovered = loadProfile(userId)
    .doOnError(error -> log.warn("Lookup failed", error))
    .onErrorResume(error -> loadGuestProfile());
```

`onErrorResume` receives the error and returns another Publisher to continue the pipeline. This is behavior that alters the signal flow, unlike observation. Similarly, `onErrorReturn` can emit a fallback value, and `retry` can resubscribe to the source according to a retry policy.

Do not swallow errors just to log if the business logic needs to know the operation failed. If you decide to recover, express that decision with a dedicated operator and test the outcome when both the primary source and fallback source fail.

## 6. Asynchronous Side-Effect Tasks Must Participate in the Pipeline

A common mistake is calling an asynchronous API inside `doOnNext` and subscribing manually:

```java
// Avoid: creates a subscription detached from the main pipeline.
Flux<Order> detached = orderSource()
    .doOnNext(order -> auditClient.record(order).subscribe());
```

The inner subscription is not managed by the main subscription. The outer pipeline may complete while the audit operation is still running; audit errors may not propagate downstream; cancelling the outer pipeline does not necessarily cancel the audit work either.

If an asynchronous operation is part of the business flow, compose that Publisher using `flatMap`, `concatMap`, or an appropriate operator:

```java
Flux<Order> audited = orderSource()
    .concatMap(order ->
        auditClient.record(order)
            .thenReturn(order)
    );
```

Here, each audit operation participates in the pipeline. `concatMap` preserves processing order; if auditing fails, the stream fails by default. If auditing is best-effort and failures must not break the order stream, express that policy explicitly:

```java
Flux<Order> auditedBestEffort = orderSource()
    .concatMap(order ->
        auditClient.record(order)
            .doOnError(error -> log.warn("Audit failed for {}", order.id(), error))
            .onErrorResume(error -> Mono.empty())
            .thenReturn(order)
    );
```

In this example, the audit error is observed and then ignored so processing continues with the order. That is an intentional business decision: the pipeline still emits the order even if auditing fails. Consider whether losing audit records is acceptable or whether retries, routing to another queue, or failing is required.

## 7. Observation Callbacks Can Still Affect the Pipeline If They Throw

Although `doOn...` operators are not meant to transform elements, callbacks are still application code and can throw exceptions. Reactor can turn exceptions thrown by callbacks into error signals according to the operator's contract. Therefore, do not place failure-prone operations or complex business logic inside observation callbacks.

For example, if a custom logger or metrics recorder can throw an exception, recording an observation risks terminating the business stream. Callbacks should be short, low-risk, and free of blocking I/O. For secondary operations that can fail, decide explicitly whether their failure should affect the main stream and represent them with an appropriate Publisher and handling operator.

An observation callback should also avoid directly mutating a mutable object being emitted. If `doOnNext` modifies the element's state, downstream receives the same object reference and sees the mutated state. This creates hidden side effects, which are especially hard to control when an object is shared across multiple subscribers. Prefer immutable data and use `map` to create a new value when changes are needed.

## 8. `doOnSuccess`, `doOnComplete`, and `doFinally`

Termination callbacks have distinct semantics, especially when working with `Mono`:

| Operator | Applies To | When Does It Run? | Callback Value |
|---|---|---|---|
| `doOnSuccess` | `Mono` | When the `Mono` completes successfully, with or without an element | The emitted value; `null` if empty |
| `doOnComplete` | `Flux` | When the `Flux` completes normally | No element value |
| `doOnError` | `Mono` and `Flux` | When the stream terminates with an error | `Throwable` |
| `doFinally` | `Mono` and `Flux` | After complete, error, or cancel | `SignalType` |

Example:

```java
Mono<Customer> customer = findCustomer(id)
    .doOnSuccess(value -> {
        if (value == null) {
            log.info("Customer not found");
        } else {
            log.info("Customer found: {}", value.id());
        }
    })
    .doFinally(signal -> log.info("Lookup ended: {}", signal));
```

With `Mono.empty()`, `doOnSuccess` still runs and receives `null`. That does not mean the Publisher emitted a `null` element; Reactive Streams forbids `null` as an `onNext` element. `doFinally` also runs when a subscriber cancels, making it suitable for recording lifecycle completion or cleaning up resources under appropriate rules.

## 9. Testing Transformations and Observations Separately

A test should verify both the data output and the number of times an observation callback is invoked. Do not merely check that a log appeared and infer that the transformation is correct.

Example testing `map` and `doOnNext`:

```java
AtomicInteger observed = new AtomicInteger();

Flux<Integer> pipeline = Flux.just("2", "4", "6")
    .map(Integer::parseInt)
    .doOnNext(value -> observed.incrementAndGet());

StepVerifier.create(pipeline)
    .expectNext(2, 4, 6)
    .verifyComplete();

assertEquals(3, observed.get());
```

`StepVerifier` verifies that the data received downstream consists of integers `2`, `4`, `6`. The counter verifies that the callback was invoked three times. Two assertions check two separate responsibilities.

You can verify that `doOnError` observes an error without recovering from it:

```java
AtomicInteger errorSignals = new AtomicInteger();

Mono<String> pipeline = Mono.<String>error(new IllegalStateException("failed"))
    .doOnError(error -> errorSignals.incrementAndGet());

StepVerifier.create(pipeline)
    .expectErrorMessage("failed")
    .verify();

assertEquals(1, errorSignals.get());
```

If you want to test recovery, verify the fallback output downstream:

```java
Mono<String> recovered = Mono.<String>error(new IllegalStateException("failed"))
    .doOnError(error -> log.warn("Observed failure", error))
    .onErrorReturn("fallback");

StepVerifier.create(recovered)
    .expectNext("fallback")
    .verifyComplete();
```

## 10. Operator Selection Guide

| Need | Recommended | Avoid |
|---|---|---|
| Convert one value into another value | `map` | `doOnNext` mutating the object in place |
| Drop elements not meeting a condition | `filter` | Observation callback with stateful flag to skip elements |
| Call an asynchronous Publisher per element | `flatMap`, `concatMap`, `switchMap` depending on semantics | Calling `.subscribe()` inside `doOnNext` |
| Log an element | `doOnNext` | `map` just to log and return the original element |
| Count signals or record metrics | `doOnNext`, `doOnRequest`, `doOnError`, `doFinally` | Altering data just to create measurement hooks |
| Recover when an error occurs | `onErrorResume`, `onErrorReturn`, `retry` | Using only `doOnError` and expecting the error to vanish |
| Clean up on complete, error, or cancel | `doFinally` or appropriate resource management API | Using only `doOnComplete` |

When designing a pipeline, let transformation operators clearly describe the business data flowing through the system. Place observation callbacks near the signals to monitor and keep them concise. If an asynchronous task produces a result or error that must be managed, bring that task's Publisher into the pipeline. This organization clarifies which data is produced, which events are merely recorded, and which errors can affect the final outcome.

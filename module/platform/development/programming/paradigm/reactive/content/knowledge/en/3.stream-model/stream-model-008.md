# Stream Model

## Declarative Nature, Laziness, and When Side Effects Occur

In the **REACTIVE_PROGRAMMING** module, we learn to build applications around asynchronous event streams, the Publisher–Subscriber contract, and backpressure of Reactive Streams. With Reactor, `Mono` and `Flux` allow describing a processing chain using composable operators. To use this model properly, it is necessary to understand three closely related characteristics: **declarativity**, **laziness**, and **when side effects actually occur**.

A reactive pipeline is usually created before it runs. Calls such as `map`, `filter`, and `flatMap` describe how data will be transformed when there is an appropriate subscription and demand. Therefore, seeing a `Mono` or `Flux` expression initialized does not mean the work inside has already executed. However, Java still evaluates ordinary expressions immediately at method-call time; not everything written next to a Publisher automatically becomes lazy.

### Learning objectives

After this lesson, you will be able to:

- Explain declarativity in reactive pipelines and distinguish the assembly stage from the execution stage.
- Distinguish immediate Java expression evaluation from deferred execution inside a Publisher.
- Identify side effects occurring during assembly, subscription, demand, signal delivery, or subscription cancellation.
- Choose between `Mono.just`, `Mono.fromSupplier`, `Mono.defer`, and appropriate operators.
- Place observation side effects in the right locations and express asynchronous business tasks within a Publisher chain.
- Recognize the impact of multiple subscriptions, retry, cache, stream sharing, and cancellation.

## 1. Declarativity: describing what to do

In imperative programming, we usually write statements in execution order:

~~~java
Order order = repository.findById(orderId);
if (order != null && order.isValid()) {
    inventory.reserve(order);
    payment.authorize(order);
}
~~~

The code directly shows the steps to run. Method calls execute as control flow passes through them.

In reactive programming, we typically describe how a value or signal will flow through processing steps:

~~~java
Mono<Order> workflow = repository.findById(orderId)
    .filter(Order::isValid)
    .flatMap(order ->
        inventory.reserve(order)
            .then(payment.authorize(order))
            .thenReturn(order)
    );
~~~

This expression describes a workflow: fetch the order, keep only valid orders, reserve inventory, then authorize payment and re-emit the order when the chain completes. Operators define the relationships between steps. Execution is driven by subscription and Subscriber demand.

Declarativity makes it possible to read processing flows by data structure and signals, composing asynchronous operations without manually managing nested callbacks. It also gives Reactor the opportunity to coordinate subscription, demand, cancellation, and signals under the Reactive Streams contract.

Declarativity does not mean a program has no side effects. Reading databases, submitting payments, logging, or updating metrics can all be side effects. The key is representing that work inside the pipeline so start time, results, errors, and cancellation can be managed together.

## 2. Three milestones to distinguish

When working with Reactor, separate at least these three milestones:

1. **Assembly:** the application calls Publisher factory methods and operators to build the pipeline.
2. **Subscription:** a Subscriber subscribes to a Publisher; the processing chain begins setting up signal emission.
3. **Signals and demand:** the Subscriber requests elements via `request(n)`; signals such as `onNext`, `onComplete`, and `onError` propagate through the pipeline per the contract.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant P as Publisher / pipeline
    participant S as Subscriber
    A->>P: Create Mono / Flux and operators
    Note over A,P: Assembly: describe pipeline
    A->>S: Subscribe
    S->>P: onSubscribe
    Note over P,S: Subscription established
    S->>P: request(n)
    P-->>S: onNext(...)
    P-->>S: onComplete or onError
~~~

| Milestone | What happens? | Side-effect example |
|---|---|---|
| Assembly | Creates Publisher and chains operators | Calling a Java function to compute the argument for `Mono.just` |
| Subscription | Subscriber subscribes; deferred sources may be created | Initializing a query session inside `defer`, recording start |
| Demand | Subscriber requests a number of elements | Source produces elements on demand |
| Signal | Value, error, or completion travels through the pipeline | Recording results in `doOnNext`, handling errors in `doOnError` |
| Cancellation | Subscriber cancels receiving further signals | Releasing resources, stopping work that can still be stopped |

This is a conceptual model for identifying timing. Exact details depend on the type of Publisher and source operator. For instance, one source may emit synchronously during subscribe after demand is sent; another source may emit signals asynchronously later. Do not infer threads or execution timing solely from the fact that a pipeline has been assembled.

## 3. Laziness and Java expression evaluation

Publisher laziness means work described by a source can be deferred until subscription or demand depending on the source's implementation. That does not change Java's expression evaluation rules.

### `just`: an already-computed value

~~~java
Profile profile = loadProfile(userId);
Mono<Profile> source = Mono.just(profile);
~~~

`loadProfile(userId)` is called immediately when the first line executes. `Mono.just` takes an existing value and emits that value to the Subscriber. If written compactly:

~~~java
Mono<Profile> source = Mono.just(loadProfile(userId));
~~~

then `loadProfile(userId)` still executes during assembly, before any subscription exists.

The same happens with `Flux.just`:

~~~java
Flux<String> names = Flux.just(loadName(1), loadName(2));
~~~

Both `loadName` calls are evaluated to build the arguments for `Flux.just`. The Publisher does not defer those Java calls.

### `fromSupplier` and `fromCallable`: deferring function invocation

When wanting to defer fetching a value, a function can be passed:

~~~java
Mono<Profile> source =
    Mono.fromSupplier(() -> loadProfile(userId));
~~~

The supplier function is invoked by Reactor when the source executes according to subscription and demand. Thus, `loadProfile` does not run while assembling the pipeline. `Mono.fromCallable` likewise represents a computation that can return a value or throw an exception:

~~~java
Mono<Profile> source =
    Mono.fromCallable(() -> loadProfileFromLegacySystem(userId));
~~~

Exceptions thrown from the callable are turned into an `onError` signal of the Publisher. If the callable performs blocking I/O, deferring it does not automatically make it non-blocking; isolate the blocking task on an appropriate scheduler, such as `subscribeOn(Schedulers.boundedElastic())`, and set timeouts as needed.

### `defer`: creating a Publisher per subscription

Use `defer` when creating the Publisher itself also needs to be deferred or a new source needs to be created for each Subscriber:

~~~java
Mono<Profile> source =
    Mono.defer(() -> profileRepository.findById(userId));
~~~

The `defer` supplier function is called when a subscription arrives. The Publisher returned from the supplier then participates in the processing chain. If two Subscribers subscribe separately, the supplier is called for each subscription, so each time can create a fresh query or source.

Quick comparison:

| Source creation | When is value / Publisher created? | When appropriate? |
|---|---|---|
| `Mono.just(value)` | Argument `value` is evaluated before the call | Value is already available and can be reused |
| `Mono.fromSupplier(fn)` | Calls function to get value when source executes | A synchronous computation that needs deferral |
| `Mono.fromCallable(fn)` | Calls callable when source executes; errors become `onError` | Computation that may throw an exception |
| `Mono.defer(fn)` | Calls function to create a Publisher per subscription | Need to create a fresh source or pick a source at subscribe time |
| `Flux.defer(fn)` | Creates a Flux per subscription | Multi-element source that varies per subscription |

For example, if a list is read from memory when creating the pipeline:

~~~java
List<String> initial = loadNames();
Flux<String> fixed = Flux.fromIterable(initial);
~~~

the list is loaded immediately during assembly and reused across Subscribers. If a fresh list needs to be read on every subscription:

~~~java
Flux<String> refreshed =
    Flux.defer(() -> Flux.fromIterable(loadNames()));
~~~

The `loadNames()` function is only called when subscribed and is called again for subsequent subscriptions.

## 4. Where do side effects occur?

A side effect is an action that observes or modifies state outside pure data transformation. Examples include logging, incrementing counters, writing to a database, sending notifications, calling a payment service, or mutating in-memory state.

When reading a pipeline, ask: does the side effect lie in an eagerly evaluated Java expression, inside a source supplier, inside a signal-receiving callback, or inside an inner Publisher composed by an operator?

### Side effects during assembly

~~~java
Mono<Receipt> receipt = Mono.just(paymentClient.chargeNow(request));
~~~

Suppose `chargeNow` is a synchronous call returning `Receipt`. This call executes right when building the expression. If this is a payment-charging operation, merely creating the `receipt` variable can already initiate the transaction. If the pipeline is never subscribed to or is discarded, the action has already occurred while the reactive result has not been consumed.

How to defer and bring the operation into the pipeline:

~~~java
Mono<Receipt> receipt =
    Mono.defer(() -> paymentClient.charge(request));
~~~

Suppose `charge` returns `Mono<Receipt>`; `defer` calls the method upon subscription and chains the returned Publisher into the stream.

### Observation side effects using `doOn...` operators

Reactor provides callback operators for observing lifecycle and signals:

| Operator | Callback timing | Typical use |
|---|---|---|
| `doOnSubscribe` | When subscribed | Recording start, attaching tracing |
| `doOnRequest` | When demand is requested | Observing demand sent |
| `doOnNext` | When an element is emitted | Logging or recording metrics for an element |
| `doOnSuccess` | When Mono completes successfully, including empty | Observing Mono outcome |
| `doOnError` | When an error passes the operator's position | Recording errors |
| `doOnComplete` | When Flux completes successfully | Recording Flux completion |
| `doFinally` | When terminating with complete, error, or cancel | Ending timing measurements, releasing observation resources |

Example:

~~~java
Mono<Profile> profile = profileRepository.findById(userId)
    .doOnSubscribe(subscription -> metrics.recordStarted())
    .doOnNext(value -> log.debug("Loaded profile {}", value.id()))
    .doOnError(error -> metrics.recordFailure(error))
    .doFinally(signal -> metrics.recordFinished(signal));
~~~

These callbacks do not replace the value or Publisher in the pipeline; they observe processing. Note that `Mono`'s `doOnSuccess` can receive `null` when the Mono completes without emitting a value. If you only want to observe an actually emitted element, `doOnNext` usually expresses the intent more clearly.

### Asynchronous business tasks should be composed into the stream

Suppose after receiving an order, the application needs to reserve inventory and execute payment. Do not launch an inner Publisher inside an observation callback and ignore it:

~~~java
// Avoid: the Publisher returned from reserve is not composed into the workflow.
orders.findById(orderId)
    .doOnNext(order -> inventory.reserve(order));
~~~

If `reserve` returns `Mono<Void>`, the snippet above creates the Publisher and discards it; the task may never run because there is no subscription to the inner Publisher. The right way to express this is composing asynchronous tasks using `flatMap`, `then`, or an appropriate operator:

~~~java
Mono<Order> workflow = orders.findById(orderId)
    .filter(Order::isValid)
    .flatMap(order ->
        inventory.reserve(order)
            .then(payment.authorize(order))
            .thenReturn(order)
    )
    .doOnNext(order -> log.info("Order {} authorized", order.id()))
    .doOnError(error -> log.warn("Order workflow failed", error));
~~~

In this pipeline, `flatMap` combines the inner Publisher returned by the business operation. `then` waits for the preceding Publisher to complete before continuing to the next Publisher. Errors from inventory reservation or payment flow through the `onError` channel, enabling the caller to handle errors, timeouts, or retries according to policy.

`doOnNext` fits observations like logging and metrics. For business side effects with asynchronous results, return a Publisher and compose it into the pipeline so ordering, errors, and cancellation are managed properly.

## 5. Multiple subscriptions can repeat side effects

A reactive pipeline can be subscribed to multiple times. With cold sources like `defer`, `fromSupplier`, and most repository calls, each subscription typically starts an independent execution. Therefore, side effects in the pipeline can occur multiple times.

~~~java
AtomicInteger counter = new AtomicInteger();

Mono<Integer> sequence =
    Mono.defer(() -> Mono.just(counter.incrementAndGet()));

sequence.subscribe(value -> log.info("First: {}", value));
sequence.subscribe(value -> log.info("Second: {}", value));
~~~

The first subscription receives value 1, and the second subscription receives value 2. The `defer` supplier is called separately for each subscription.

Conversely:

~~~java
Mono<Integer> fixed =
    Mono.just(counter.incrementAndGet());
~~~

`incrementAndGet` runs only once during assembly. Subsequent subscriptions receive that same pre-created value.

### Retry can also re-run side effects

`retry` resubscribes when encountering a matching error. If a service call already produced a side effect remotely but the response was lost, retrying may send that operation again. For operations such as creating orders, charging payments, or sending notifications, this can create duplicate records or transactions.

Design retryable operations with idempotency keys or appropriate deduplication mechanisms. Only retry recoverable errors, cap retry counts, apply backoff, and account for total time budgets. Where `retry` is placed also matters because it decides which segment of the pipeline gets resubscribed.

### Sharing or caching results changes execution behavior

If multiple Subscribers need to share a single result or observe the same source together, Reactor provides mechanisms such as `cache()` or `share()`. They change how the source is subscribed to and how signals are distributed. For example, `cache()` can store emitted signals so later Subscribers receive the cached result without re-executing the source like an ordinary cold Publisher.

~~~java
Mono<Configuration> configuration =
    Mono.defer(configClient::load)
        .cache();
~~~

Here, `defer` creates the source per subscription, while `cache` stores the result according to the operator's caching policy. Therefore, one cannot conclude that adding another Subscriber will invoke the configuration service again. When choosing `cache` or `share`, understand data lifetime, validity window, cached errors, and behavior when no Subscribers remain.

A **hot source** can emit events independently of any individual receiver's subscription. Late Subscribers may miss events emitted earlier unless the source has a storage or replay policy. Thus, cold/hot, cache, and share are decisions about lifecycle and data distribution, not just syntax choices.

## 6. Cancellation and schedulers do not bypass side-effect rules

A Subscriber can cancel a subscription. When cancellation propagates to the source and operators, the pipeline can stop emitting further signals and release resources. However, cancellation does not guarantee undoing a side effect that has already occurred. An HTTP request already sent or a transaction already confirmed by a remote system may not be reversible merely by cancelling the client-side subscription.

Use `doFinally` to observe complete, error, and cancel alike:

~~~java
Mono<Result> result = remoteClient.fetch()
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            metrics.recordCancelled();
        }
    });
~~~

If resources with asynchronous open and close steps must be managed, use lifecycle-managing operators such as `usingWhen` instead of relying on an arbitrary callback. For write operations, clearly define the commit point and how to handle client cancellation after the request has reached the server.

A scheduler determines where a piece of work is executed. `subscribeOn` affects subscription and upstream sources; `publishOn` switches processing of downstream signals to the chosen scheduler. They do not change whether a Java expression was already evaluated during assembly:

~~~java
Mono<Profile> profile =
    Mono.fromCallable(() -> legacyClient.load(userId))
        .subscribeOn(Schedulers.boundedElastic());
~~~

The callable is deferred by the source and executed on a scheduler suitable for blocking work. If replaced with `Mono.just(legacyClient.load(userId))`, the `load` call still happens before the pipeline is created; adding `subscribeOn` afterward cannot move a call that already occurred during assembly back onto the scheduler.

## 7. Testing execution timing

`StepVerifier` in Reactor Test can be used to verify that a pipeline only executes when subscribed and that side effects are invoked the expected number of times.

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<Integer> source =
    Mono.defer(() -> Mono.just(calls.incrementAndGet()));

// Assembly has not called the supplier.
assertThat(calls.get()).isZero();

StepVerifier.create(source)
    .expectNext(1)
    .verifyComplete();

assertThat(calls.get()).isEqualTo(1);

// A second subscription creates a new execution.
StepVerifier.create(source)
    .expectNext(2)
    .verifyComplete();

assertThat(calls.get()).isEqualTo(2);
~~~

The example uses AssertJ for assertions. `StepVerifier.create(...)` subscribes to the Publisher to verify signals; hence the counter increments when the verifier performs the subscription.

A control test can be written to show that `Mono.just` evaluates its argument immediately:

~~~java
AtomicInteger eagerCalls = new AtomicInteger();

Mono<Integer> eager =
    Mono.just(eagerCalls.incrementAndGet());

assertThat(eagerCalls.get()).isEqualTo(1);

StepVerifier.create(eager)
    .expectNext(1)
    .verifyComplete();

assertThat(eagerCalls.get()).isEqualTo(1);
~~~

Additional cases worth testing:

- Whether two independent subscriptions produce two source invocations.
- Whether `retry` re-runs the intended pipeline segment.
- Whether `cache` or `share` produces the source invocation count matching the desired lifecycle.
- Whether cancellation triggers corresponding cleanup and metrics.
- Whether a Publisher completing empty is distinguished from a Publisher emitting a value.
- Whether errors from business side effects propagate to error handling as expected.

## 8. Common misconceptions

- **Creating a `Mono` means the work has run:** assembly usually only builds a pipeline description; eager sources or Java expressions as arguments can still run immediately.
- **`Mono.just(methodCall())` is lazy:** the method is called before `Mono.just` receives the value. Use `fromSupplier`, `fromCallable`, or `defer` depending on the case.
- **Every callback in a pipeline is a reactive task:** `doOnNext` is an observation callback. An asynchronous Publisher returned from the callback is not automatically composed into the chain.
- **A pipeline executes only once:** cold Publishers typically re-run per subscription; retry also creates new subscriptions.
- **Cancelling a subscription undoes side effects:** cancellation can stop remaining work, but does not automatically reverse operations already performed by external systems.
- **Changing schedulers makes an eager call lazy:** schedulers do not change when Java evaluates arguments.
- **Retry is safe for every operation:** write or payment operations can be duplicated if a previous attempt succeeded but the response failed to reach the client.

## 9. Practice exercise

A service creates an order-processing pipeline as follows:

~~~java
Mono<Receipt> receipt =
    Mono.just(paymentClient.charge(request))
        .doOnNext(value -> log.info("Payment result: {}", value.id()));
~~~

This is code to analyze and fix. If `charge` returns `Mono<Receipt>`, the expression also produces `Mono<Mono<Receipt>>`, mismatching the declared `Mono<Receipt>` type. If `charge` returns `Receipt`, the call still occurs immediately during assembly. Both data types and execution timing need to be examined.

Analyze and propose fixes:

1. At which stage does `paymentClient.charge(request)` occur? What happens if the `receipt` variable is created but never subscribed to?
2. If `charge` returns `Mono<Receipt>`, why is `Mono.just` inappropriate here?
3. Rewrite the pipeline so the payment call is only created when there is a subscription.
4. If metrics for start, success, failure, and cancellation need to be recorded, which operators would you place?
5. If the client retries on timeout, how do you avoid charging twice?
6. If two components both subscribe to the pipeline, do you expect payment to run once or twice? What mechanism is needed if business rules require sharing the result?

**Hint:** if `charge` returns `Mono<Receipt>`, consider `Mono.defer(() -> paymentClient.charge(request))`. Use `doOnSubscribe`, `doOnNext`, `doOnError`, and `doFinally` for observation metrics; keep the payment operation inside the Publisher so errors and cancellation follow the chain. Design idempotency for the payment operation before enabling retry or result sharing.

## Conclusion

Declarativity helps describe how data and signals travel through a pipeline; laziness allows deferring source creation or execution until appropriate subscription and demand. However, Java expressions are still evaluated under standard rules, so `Mono.just(methodCall())` can trigger side effects right during assembly. Use `fromSupplier`, `fromCallable`, or `defer` for their intended purposes, place observation callbacks in `doOn...` operators, and compose asynchronous business tasks with `flatMap` or `then`. Once you understand subscription lifecycles, multiple subscriptions, retry, and cancellation, you can build `Mono`/`Flux` pipelines that are predictable, testable, and safer against unintended side effects.

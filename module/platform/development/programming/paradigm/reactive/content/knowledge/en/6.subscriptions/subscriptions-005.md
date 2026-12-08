# Side Effects at Assembly Time and Subscription Time

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` pipelines describe how asynchronous data flows from `Publisher` to `Subscriber`, transformed through operators and regulated by backpressure. For a pipeline to behave correctly, two moments must be distinguished: **assembly** is when the program constructs the operator chain; **subscription** is when a Subscriber connects to the Publisher to start receiving signals.

This distinction is especially important when a pipeline has side effects such as calling APIs, querying databases, generating identifiers, logging, or updating state. A call placed at the wrong time may run even when nobody subscribes, run only once instead of once per subscription, or retain stale data unintentionally.

## 1. Two Phases in the Pipeline Lifecycle

When writing a Reactor expression, Java executes method calls to create Publishers and chain operators. This is the assembly phase. With a cold Publisher, building the pipeline usually does not perform data emission work yet; work starts when a Subscriber subscribes and requests data.

```text
Assembly phase
  Mono/Flux source -> map -> filter -> doOn... -> Resulting Publisher
                         |
                         | not subscribed yet: cold source has not run
                         v
Subscription phase
  Subscriber -> subscribe -> Subscription -> request(n)
                                      |
                                      v
                             source begins emitting signals
                                      |
                       onNext ... onComplete / onError
```

Assembly and subscription can occur far apart in time. A pipeline may be built at application startup, stored in a field, and subscribed to multiple times as requests arrive. Therefore, you must know precisely which statements execute immediately when creating the pipeline and which execute only during the subscription lifecycle.

Note: creating a Publisher does not mean every Java expression inside that statement is deferred. Java evaluates method arguments before calling the method. This is a common reason side effects occur immediately at assembly even though `Mono` or `Flux` is being used.

## 2. Side Effects Occurring at Assembly

Consider the following example:

```java
Mono<String> token = Mono.just(authClient.refreshToken());
```

`authClient.refreshToken()` is an ordinary Java call. It executes immediately when the statement runs in order to produce the argument for `Mono.just`. `Mono.just` holds onto the received value and emits that value to future Subscribers. Therefore:

- The token is refreshed right when the pipeline is assembled.
- If nobody subscribes, the token refresh call has still already happened.
- If the same `Mono` is subscribed to multiple times, Subscribers receive the value created at assembly; `refreshToken()` does not automatically re-run per subscription.

This can be appropriate when you want to capture a fixed value when building the pipeline. However, it is usually wrong when the goal is to call a service per request.

Another example is generating random data or the current timestamp:

```java
Mono<Instant> createdAt = Mono.just(Instant.now());
```

`Instant.now()` is computed immediately at assembly. Every subscription reusing this Publisher will receive the same captured timestamp. If a fresh timestamp per subscription is needed, defer the computation.

Side effects at assembly are not always wrong. Creating an immutable object, normalizing configuration, or constructing operator structure are normal tasks in this phase. What to avoid is accidentally placing I/O operations or state updates in an expression evaluated eagerly at assembly when business logic requires them to run only when someone subscribes.

## 3. Deferring Work to Subscription

Reactor provides lazy data-producing sources to execute work during the subscription lifecycle. Two commonly used tools are `Mono.fromCallable` and `Mono.defer`.

### Using `fromCallable` or `fromSupplier` for a Single Value

When a side effect produces a single value, `Mono.fromCallable` can be used:

```java
Mono<String> token = Mono.fromCallable(authClient::refreshToken);
```

The `refreshToken()` call is held inside a Callable and executes only when the subscription requests data. With such a cold source, each independent subscription invokes the Callable to produce a fresh result.

`Mono.fromSupplier` is also suitable when work is represented by a `Supplier` and does not need to declare checked exceptions:

```java
Mono<Instant> createdAt = Mono.fromSupplier(Instant::now);
```

A Callable can throw checked exceptions; Reactor turns those exceptions into `onError`. If a Callable or Supplier returns `null`, the Mono completes empty rather than emitting a `null` element, because Reactive Streams does not allow `null` as data.

### Using `defer` When a Publisher Must Be Created Per Subscription

If a business method already returns `Mono` or `Flux`, use `defer` to defer calling the Publisher-creating method as well:

```java
Mono<Customer> customer = Mono.defer(
    () -> customerRepository.findById(customerId)
);
```

The function inside `defer` is called upon subscription. The Publisher returned from that function is connected to the corresponding subscription. This is useful when each subscription needs to create a new source, read current state, or choose a processing branch based on runtime data.

With `Flux`, usage is similar:

```java
Flux<Event> events = Flux.defer(
    () -> eventStore.readFrom(checkpointService.currentCheckpoint())
);
```

On each subscription, Reactor invokes the Publisher factory function and obtains the checkpoint at that moment. If `checkpointService.currentCheckpoint()` were written outside `defer`, the checkpoint would be read immediately at assembly.

## 4. Comparing Source Creation Approaches

| Source creation approach | When is the work expression invoked? | Behavior on multiple subscriptions |
|---|---|---|
| `Mono.just(value)` | `value` is evaluated before calling `just`, at assembly | Replays the retained value |
| `Mono.fromCallable(callable)` | When the subscription requests data | Callable is invoked for each independent subscription |
| `Mono.fromSupplier(supplier)` | When the subscription requests data | Supplier is invoked for each independent subscription |
| `Mono.defer(factory)` | Factory is invoked upon subscribe | Creates a Publisher per subscription |
| `Flux.defer(factory)` | Factory is invoked upon subscribe | Creates a Publisher per subscription |

`defer` defers creating the inner Publisher, but does not by itself turn every inner source into a cold source. If the factory always returns the same hot Publisher or an already-shared Publisher, subscriptions still follow that source's semantics.

## 5. Callbacks Observing Subscription Lifecycle and Signals

Not every side effect in a pipeline is source creation work. Reactor has `doOn...` operators to observe lifecycle events. These callbacks are suitable for logging, metrics, tracing, and auxiliary state updates.

```java
Mono<Customer> customer = Mono.defer(
        () -> customerRepository.findById(customerId)
    )
    .doOnSubscribe(subscription -> log.info("Customer lookup subscribed"))
    .doOnNext(value -> log.info("Customer found: {}", value.id()))
    .doOnError(error -> log.error("Customer lookup failed", error))
    .doOnSuccess(value -> log.info("Customer lookup completed"))
    .doFinally(signal -> log.info("Lookup finished: {}", signal));
```

Callbacks trigger according to their corresponding events:

| Operator | Callback timing |
|---|---|
| `doFirst` | When subscription starts, before the subscribe signal is forwarded to the source |
| `doOnSubscribe` | When the operator receives the Subscription from upstream |
| `doOnRequest` | When downstream sends a demand request via the subscription |
| `doOnNext` | When an element passes through the operator's position |
| `doOnComplete` | When upstream completes normally |
| `doOnError` | When upstream emits an error |
| `doFinally` | After the stream terminates or is cancelled; callback receives the termination signal type |

Observation callbacks do not replace data processing. For instance, `doOnError` allows logging an error but does not recover the stream. To replace an error with another result, error-handling operators like `onErrorResume` or `onErrorReturn` are required.

With `Mono`, `doOnSuccess` runs when the Mono completes successfully. The callback parameter is the emitted value, or `null` if the Mono completes empty. `null` here is merely a callback argument representing the absence of an element; Mono does not emit `null` via `onNext`.

`doFinally` is especially useful for releasing resources or recording lifecycle outcomes because it receives completion, error, and cancellation signals alike. If you only use `doOnComplete` or `doOnError`, the case where a Subscriber calls `cancel()` will not be observed by those callbacks.

## 6. A Pipeline Can Be Subscribed to Multiple Times

Every call to `subscribe` creates a new subscription. With a cold source, the source work is usually re-executed for each subscription. Example:

```java
AtomicInteger calls = new AtomicInteger();

Mono<Integer> lazyValue = Mono.fromSupplier(calls::incrementAndGet);

lazyValue.subscribe(value -> log.info("first = {}", value));
lazyValue.subscribe(value -> log.info("second = {}", value));
```

Two independent subscriptions receive `1` and `2` respectively, because the Supplier is invoked again each time. If the source were replaced with `Mono.just(calls.incrementAndGet())`, the counter would increment once at assembly and the same value would be emitted to both subscriptions.

This is a point to consider when a pipeline performs payments, sends emails, creates orders, or updates data. Subscribing twice to a cold source can execute the business operation twice. Control where `subscribe` is called, avoid duplicate subscriptions, and use idempotency mechanisms at business boundaries when appropriate.

Not every Publisher is cold. A hot Publisher can emit data independently of individual Subscribers; sharing or result-caching operators such as `share` and `cache` also alter how subscriptions share a source or results. Therefore, do not assume every `subscribe` re-runs all upstream side effects. Determine the semantics of the source and sharing operators in use.

## 7. Combining Lazy Evaluation with Schedulers

Deferring work and choosing a scheduler are two distinct decisions. `fromCallable` or `defer` decides **when** work is created or executed per subscription. `subscribeOn` and `publishOn` decide **where** part of the work executes in Reactor.

With a legacy client performing blocking I/O, they can be combined as follows:

```java
Mono<Response> response = Mono.fromCallable(
        () -> legacyClient.fetch(requestId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

The Callable defers the call until subscription; `subscribeOn` shifts source execution to a scheduler suited for blocking tasks. Adding `subscribeOn` alone does not make a Java expression that already ran at assembly lazy:

```java
// fetch() still runs immediately when assembling the pipeline.
Mono<Response> wrong = Mono.just(legacyClient.fetch(requestId))
    .subscribeOn(Schedulers.boundedElastic());
```

In the wrong example, `fetch` is evaluated before `Mono.just` is called. The scheduler only affects the subscription of the Publisher created afterward; it cannot retroactively move a call that already happened at assembly onto another thread.

For APIs that are already reactive and non-blocking, prefer using the Publisher returned by the API directly. There is no need to wrap a reactive Publisher inside `fromCallable`; use `defer` if you need to defer invoking the Publisher-producing method.

## 8. Common Mistakes and Fixes

| Symptom | Cause | Resolution |
|---|---|---|
| API is called even when nobody subscribes | Call sits inside the argument of `Mono.just` or `Flux.just` | Use `fromCallable`, `fromSupplier`, or `defer` |
| Multiple Subscribers receive the same stale result | Value was captured at assembly via `just` | Produce the value inside a lazy source if a fresh result per subscription is needed |
| Business operation runs twice | Two independent subscriptions to a cold source | Check subscribe sites, share the source intentionally, or protect business logic with idempotency |
| Blocking task still runs on the assembly-calling thread | Blocking call executed before `subscribeOn` | Place the call inside `fromCallable` and then choose the appropriate scheduler |
| Error is logged yet the pipeline still fails | `doOnError` only observes the error signal | Use `onErrorResume` or a recovery operator when the flow needs to change |

## 9. Testing Execution Timing

You can use `AtomicInteger` to confirm that work has not run at assembly, runs upon subscription, and is re-invoked per subscription:

```java
AtomicInteger executions = new AtomicInteger();

Mono<Integer> source = Mono.fromCallable(executions::incrementAndGet);

assertEquals(0, executions.get()); // assembled only, not subscribed yet

StepVerifier.create(source)
    .expectNext(1)
    .verifyComplete();

assertEquals(1, executions.get());

StepVerifier.create(source)
    .expectNext(2)
    .verifyComplete();

assertEquals(2, executions.get());
```

To test the difference with `Mono.just`, you can produce a value when building the Publisher:

```java
AtomicInteger eagerExecutions = new AtomicInteger();

Mono<Integer> eager = Mono.just(eagerExecutions.incrementAndGet());

assertEquals(1, eagerExecutions.get()); // already ran at assembly

StepVerifier.create(eager)
    .expectNext(1)
    .verifyComplete();

StepVerifier.create(eager)
    .expectNext(1)
    .verifyComplete();

assertEquals(1, eagerExecutions.get());
```

These tests clarify the difference between creating a Publisher and activating a source. In real projects, this can be expanded by checking `doOnSubscribe` callbacks, mock repository invocation counts, behavior on cancel, and verifying the source is not invoked when a subscription requests no data.

## 10. Selection Guidelines

- Use `Mono.just` or `Flux.just` when the value is already available at assembly and replaying that exact value is intentional.
- Use `fromCallable` or `fromSupplier` when a single value needs to be produced per subscription.
- Use `defer` when a Publisher needs to be created or a source chosen per subscription.
- Use `doOn...` to observe signals and lifecycles; use transformation or error-handling operators when pipeline outcomes must change.
- Use an appropriate scheduler for blocking tasks, but place the blocking call inside a lazy source before selecting the scheduler.
- Clearly identify cold, hot, shared, and cached sources before assuming how many times side effects execute.

When inspecting a pipeline, trace which Java expressions evaluate at assembly, which source is created at subscription, and which callbacks run on signals. Distinguishing these three places helps control how often side effects execute, avoid calling services prematurely, and keep the `Publisher–Subscriber` lifecycle predictable.

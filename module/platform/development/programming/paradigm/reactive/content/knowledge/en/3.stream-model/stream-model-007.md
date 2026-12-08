# Pipeline Assembly, Subscription, and Execution

In Reactive Programming, writing operators to construct a pipeline and actually running the pipeline occur at two different times. With Reactor, calls such as `map`, `filter`, `flatMap`, or `timeout` usually assemble a new processing chain. That chain describes how data will be transformed when someone subscribes. Only when a `Subscriber` subscribes to a `Publisher` does signal emission begin; operators are activated according to the data and demand from the subscription.

Three concepts to distinguish are **assembly** (building the pipeline), **subscription** (subscribing to receive), and **execution** (running the work and emitting signals). Understanding this boundary avoids common mistakes such as thinking creating a `Mono` already queried the database, accidentally invoking a task multiple times when there are multiple subscribers, or using `block()` to force an asynchronous pipeline back into a synchronous call.

## 1. Three stages of a pipeline

A Reactor pipeline typically goes through three logical stages:

1. **Assembly:** creates the source publisher and chains operators to describe how processing should work. At this stage, the application usually only builds the processing structure; data is not necessarily read or emitted yet.
2. **Subscription:** a subscriber subscribes to the publisher. The publisher establishes a `Subscription`, the subscriber receives `onSubscribe`, and it can request demand via `request(n)` or cancel via `cancel()`.
3. **Execution:** when subscription and demand allow, the source emits data; operators process signals and forward them downstream. The stream terminates with `onComplete`, `onError`, or may be cancelled before terminating.

```mermaid
flowchart TD
    A[Assembly: create source and chain operators] --> B[Publisher created]
    B --> C[Subscribe: Subscriber subscribes]
    C --> D[onSubscribe and Subscription]
    D --> E[request demand]
    E --> F[Execution: source emits signals]
    F --> G[Operators process and forward]
    G --> H{Outcome}
    H -->|More data| F
    H -->|Complete| I[onComplete]
    H -->|Error| J[onError]
    H -->|Cancel| K[cancel / dispose]
```

This is a conceptual model. A source may emit synchronously right inside the `subscribe` call, or emit asynchronously after I/O, a timer, or another task completes. A scheduler can change the execution thread, but it does not change the distinction between assembly and subscription.

## 2. The assembly stage: describing the pipeline

Assembly is when the application creates publishers and combines them with operators. Each operator usually returns another publisher representing the next processing step.

```java
Flux<Integer> numbers = Flux.range(1, 5);

Flux<String> pipeline = numbers
    .filter(number -> number % 2 == 1)
    .map(number -> "item-" + number)
    .take(2);
```

After the code above, the variable `pipeline` references an assembled processing chain. The `filter`, `map`, and `take` calls have configured how data will flow through the publisher when subscribed. No subscriber has subscribed in this snippet yet, so no elements have been consumed by the pipeline.

When reading code, view operators as steps in a recipe. The recipe can be built ahead of time; applying it to data happens when the publisher is subscribed to. This separates describing the processing flow from when the flow is activated.

### Assembly does not mean every expression is deferred

A point to watch out for is that Java evaluates method arguments before calling a method. Therefore, an expression that produces a value directly during assembly still executes even if the publisher is never subscribed to.

```java
// loadUser(userId) is called immediately when this line is evaluated.
Mono<User> eager = Mono.just(repository.loadUser(userId));

// The repository call is deferred until subscription.
Mono<User> lazy = Mono.fromCallable(() -> repository.loadUser(userId));
```

`Mono.just(...)` takes an already-computed value. If `repository.loadUser` is a blocking call or has side effects, that call has already occurred before `Mono.just` is created. `Mono.fromCallable(...)` takes a `Callable`; Reactor invokes the callable upon subscription, so the work inside is deferred until pipeline execution.

If a new publisher needs to be created for each subscriber, `defer` can be used:

```java
Mono<Instant> timestamp = Mono.defer(() -> Mono.just(Instant.now()));
```

With `defer`, the supplier is invoked as each subscription arrives. If `Mono.just(Instant.now())` were used, the timestamp would be captured once at assembly and subsequent subscribers could observe that same pre-created value. `defer` is useful when a value or publisher needs to depend on subscription time, context, or current state.

Unnecessary side effects should not be placed at assembly time. For example, logging, incrementing counters, or calling external services while constructing a publisher can cause behavior to occur even if the pipeline is never subscribed to. Place reactive-flow work inside lazy sources or appropriate operators, and keep assembly-time code solely for configuring pipeline structure.

## 3. The subscription stage: activating and establishing the contract

Subscription begins when a subscriber subscribes to a publisher. In Reactor, the most common way is calling an overload of `subscribe`:

```java
Flux.range(1, 3)
    .subscribe(value -> System.out.println("Received: " + value));
```

When `subscribe` is called, the subscriber is registered. Reactor establishes the subscription and requests data according to the subscriber's demand. Simple `subscribe` overloads usually request unbounded demand (`Long.MAX_VALUE`), which is suitable for small examples but does not demonstrate element-by-element throttling.

A subscription represents one specific registration. If a cold publisher is subscribed to twice, there will normally be two independent subscriptions and the source may run again for each subscription. Therefore, do not assume a `Mono` or `Flux` variable executes only once.

```java
Mono<String> greeting = Mono.fromSupplier(() -> {
    System.out.println("Creating value for subscriber");
    return "hello";
});

greeting.subscribe(System.out::println);
greeting.subscribe(System.out::println);
```

With this cold publisher, the supplier is typically invoked once per subscription. Running the snippet prints the value-creation message twice. This behavior is meaningful if the source is a query or service call: two subscriptions can mean two calls to the source.

### Commonly used subscribe overloads

Reactor provides multiple overloads to declare callbacks for receiving values, errors, and completion:

```java
Disposable disposable = service.loadEvents()
    .subscribe(
        event -> handle(event),
        error -> logError(error),
        () -> logCompleted()
    );
```

In the example:

- The first callback handles each `onNext` element.
- The second callback handles the `onError` signal.
- The third callback runs when the publisher emits `onComplete`.
- `subscribe` returns a `Disposable` so the caller can request subscription cancellation.

If no error consumer is passed, Reactor still has a default error-handling mechanism, typically logging unhandled errors. In applications, provide an explicit error policy instead of relying on default behavior. The `onComplete` callback only runs on normal completion; it does not run in place of the error callback.

`subscribe` is a terminal operation typically used at the boundary where the application actively owns consumption. In reactive services, it is generally best to return `Mono` or `Flux` so the caller or framework manages the subscription. If a service calls `subscribe()` itself internally, the service has launched a separate execution flow; the caller may no longer control the lifecycle, errors, and cancellation of that work.

## 4. The execution stage: data flows through the pipeline

Once subscription and demand are in place, the source begins emitting signals according to its implementation. Operators receive upstream signals, perform processing, and emit signals downstream. With a synchronous source like `Flux.range`, emission and processing can occur directly on the thread calling `subscribe`.

```java
Flux.range(1, 4)
    .doOnSubscribe(subscription -> System.out.println("Subscribed"))
    .doOnNext(value -> System.out.println("Source emitted: " + value))
    .map(value -> value * 10)
    .doOnNext(value -> System.out.println("After map: " + value))
    .doOnComplete(() -> System.out.println("Source completed"))
    .subscribe(value -> System.out.println("Consumer received: " + value));
```

The example shows hooks observing where signals pass through. `doOnNext` does not modify the value; it only performs a side action when a value signal passes by. `map` is the operator that transforms the value. Hooks are useful for logging or instrumentation, but essential business logic should not be placed in observation hooks because they are not where pipeline transformation results are expressed.

### Observing demand and lifecycle

Hooks such as `doOnSubscribe`, `doOnRequest`, `doOnNext`, `doOnError`, `doOnComplete`, and `doFinally` help observe each part of the lifecycle. Example:

```java
Flux.range(1, 5)
    .doOnSubscribe(s -> log("subscribe"))
    .doOnRequest(n -> log("request=" + n))
    .doOnNext(value -> log("next=" + value))
    .doOnError(error -> log("error=" + error.getMessage()))
    .doOnComplete(() -> log("complete"))
    .doFinally(signal -> log("finally=" + signal))
    .subscribe();
```

`doFinally` observes termination due to completion, error, or cancellation. `doOnComplete` observes only normal completion. When debugging, placing hooks at different positions in the pipeline helps show how far signals traveled and which operators executed.

### Demand determines how much data is requested

A Subscription is not just a switch to turn on the pipeline. It is also the channel for the subscriber to request the number of elements it is ready to receive. The following example requests two elements initially and then requests one more after each processing step:

```java
Flux.range(1, 5)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(2);
        }

        @Override
        protected void hookOnNext(Integer value) {
            process(value);
            request(1);
        }
    });
```

`BaseSubscriber` allows explicit demand control. In real code, consider error handling inside `process`, when to request the next element, and cancellation conditions. Backpressure can throttle the stream when the source participates in the protocol; for sources that do not support demand, adapters still need appropriate buffering or overload policies.

## 5. Synchronous and asynchronous execution

A common misconception is that every reactive pipeline runs asynchronously on another thread. In reality, Reactor does not automatically create a new thread for each operator. A source may emit synchronously right inside `subscribe`, while an I/O or timer source may emit signals later on a library-managed thread.

For example, `Flux.range` typically emits synchronously:

```java
System.out.println("Before subscribe");

Flux.range(1, 2)
    .doOnNext(value -> System.out.println("Value: " + value))
    .subscribe();

System.out.println("After subscribe");
```

With this synchronous source, the values are typically printed between "Before subscribe" and "After subscribe", because signal emission happens right inside the `subscribe` call. This does not contradict the reactive model: reactive describes the protocol and how streams compose, and does not require every source to emit asynchronously.

When thread control is needed, Reactor provides `subscribeOn` and `publishOn`:

```java
Mono<User> user = Mono.fromCallable(() -> legacyRepository.findById(userId))
    .subscribeOn(Schedulers.boundedElastic());

user.publishOn(Schedulers.parallel())
    .map(this::buildView)
    .subscribe(this::render);
```

In the example, the blocking repository call is isolated on `boundedElastic`; the downstream step after `publishOn` is switched to the `parallel` scheduler. This illustrates execution switching positions, not a recommendation that every pipeline needs two schedulers. Switch threads only when there is a reason: isolating blocking work, performing CPU-bound work, or meeting thread-affinity requirements. Switching too often can increase overhead and make observability harder.

`subscribeOn` affects where subscription begins and upstream execution is started. `publishOn` creates a boundary for operators downstream from where it is placed. Both affect execution without changing the fact that the pipeline is assembled beforehand and activated by subscription.

## 6. Subscribing to a publisher multiple times

With a cold publisher, each subscription typically creates a separate execution. This is crucial for sources with side effects such as HTTP calls, database queries, file reads, or data writes.

```java
Mono<User> user = Mono.fromCallable(() -> repository.load(userId));

user.subscribe(this::showHeader);
user.subscribe(this::writeAuditRecord);
```

The two subscribe calls can cause `repository.load(userId)` to be called twice. If a single emitted result needs to be shared, intentionally choose a sharing or caching mechanism, such as `cache()` for an appropriate publisher. However, caching changes semantics: results, errors, or signals are stored according to the operator's policy; expiration, memory, data freshness, and lifecycle must be considered.

A hot publisher can emit data independently of individual subscribers. Late subscribers may receive only elements emitted after they subscribe, unless the publisher has a replay mechanism. Therefore, the number of subscriptions and subscription timing can directly affect the data a consumer observes.

A useful rule of thumb: if a publisher represents an external call, ask "will each subscription execute this call again?". The answer depends on the source and any sharing operators used, not on how many times the publisher variable is declared.

## 7. Other triggering operations and the risk of blocking

Beyond `subscribe`, some terminal operations can also create a subscription to obtain a result differently. For example, `block()` subscribes to the publisher and then blocks the current thread until a result or error arrives:

```java
User user = userRepository.findById(userId).block();
```

`block()` can be convenient in test code, scripts, or controlled imperative boundaries. However, if called inside a reactive pipeline or on an event-loop, it can block critical threads and negate non-blocking benefits. With `Mono`, `block()` returns the value or `null` when the publisher completes empty; errors are thrown to the caller. With `Flux`, variants like `blockFirst` or `blockLast` also create a subscription and block the thread to retrieve an element.

Other operations such as `toFuture()` also subscribe to the publisher to bridge to another abstraction. When using any terminal operation, understand that it can trigger a new execution. Avoid calling `subscribe`, `block`, or `toFuture` multiple times accidentally if the source has side effects or high cost.

In Spring WebFlux applications, controllers/services usually return `Mono` or `Flux`; the framework subscribes and manages the subscription according to the request lifecycle. This keeps orchestration with the framework and allows cancellation when the client disconnects if the component chain supports cancellation propagation.

## 8. Cancelling a subscription and terminating the pipeline

When a caller uses a `subscribe` overload, Reactor returns a `Disposable`. The caller can call `dispose()` when it no longer needs to receive data:

```java
Disposable subscription = eventSource
    .subscribe(this::handleEvent, this::handleError);

// When the component no longer needs to receive events:
subscription.dispose();
```

`dispose()` requests subscription cancellation. It is not synonymous with `onComplete` or `onError`; the subscriber has requested to stop consuming. The source can release resources if it supports cancellation, though an operation already sent to an external system might not be revocable.

When a pipeline completes normally, the publisher emits `onComplete`. When an unrecovered error occurs, the publisher emits `onError`. These are mutually exclusive terminal signals. After a terminal signal, that subscription does not continue emitting `onNext`. When using `onErrorResume` or another recovery operator, an error can be turned into a fallback publisher; downstream then observes the fallback publisher's results and corresponding terminal signal.

Lifecycle management is part of design: determine who creates the subscription, who holds the `Disposable`, who is responsible for cancelling, and what happens when the source completes or errors. For listeners or long-lived event streams, forgetting to dispose can leave work running and retain references to unused components.

## 9. Assembly, subscription, and execution in a complete example

The following example illustrates the three stages in a service looking up an order and creating a display label:

```java
Mono<String> label = Mono.fromCallable(() -> orderRepository.findById(orderId))
    .switchIfEmpty(Mono.error(new OrderNotFoundException(orderId)))
    .map(order -> order.id() + " - " + order.status())
    .doOnSubscribe(s -> log("Subscribing to pipeline"))
    .doOnNext(value -> log("Created label: " + value))
    .doOnError(error -> log("Pipeline error: " + error.getMessage()));

// Assembly is complete; the publisher above has not been triggered yet.

Disposable disposable = label.subscribe(
    value -> display(value),
    error -> displayError(error),
    () -> log("Completed")
);
```

Stage-by-stage breakdown:

1. **Assembly:** `fromCallable`, `switchIfEmpty`, `map`, and the hooks construct the `label` publisher. The repository call is placed inside the callable, so it has not run when the pipeline is built.
2. **Subscription:** `label.subscribe(...)` registers the subscriber and returns a `Disposable`. `doOnSubscribe` observes the subscription as the subscription signal passes the hook's position.
3. **Execution:** the callable is invoked to fetch the order; the value is converted to a label via `map`; `doOnNext` observes the value; the subscriber calls `display`. If the repository yields no result, `switchIfEmpty` switches to the error publisher. If the pipeline completes normally, the completion callback is invoked; if an error occurs, the error consumer is invoked.

The example assumes `orderRepository.findById` returns an `Order` or `null` when not found, and that domain types/logging functions are already declared. `fromCallable` converts a `null` result into an empty publisher so `switchIfEmpty` can handle the not-found case. If the repository is blocking, isolate the callable on an appropriate scheduler, such as `subscribeOn(Schedulers.boundedElastic())`, before using it in an event-loop application. If the caller no longer needs the result, it can dispose the subscription; for framework-managed requests, let the framework coordinate cancellation.

## 10. Common mistakes

- **Thinking declaring a `Mono` already called the source:** assembly usually only builds a pipeline description. Use `fromCallable` or `defer` when work must be deferred until subscription.
- **Putting a blocking call as the argument to `Mono.just`:** Java evaluates that call immediately during assembly. Use `fromCallable` to defer, then isolate blocking work if needed.
- **Assuming a publisher runs only once:** each cold subscription can re-execute the source. Check subscription count and side effects.
- **Calling `subscribe()` in every service layer:** self-created subscriptions cause the caller to lose control over errors and cancellation. Normally return the publisher so the caller can compose it.
- **Assuming `subscribe()` always runs on another thread:** synchronous sources can emit directly on the thread calling subscribe. Use a scheduler when specific execution requirements exist.
- **Omitting the error consumer:** terminal errors need to be handled according to application policy; do not rely solely on default logging.
- **Not retaining the `Disposable` for long-lived streams:** unused components may keep receiving events if not disposed.
- **Using `block()` mid-pipeline:** this operation creates a subscription and blocks the current thread, potentially stalling the event-loop.
- **Putting business logic in `doOnNext`:** observation hooks do not replace transformation operators or composition steps with explicit results.
- **Confusing cancellation with completion:** `dispose()` requests cancellation; it does not emit `onComplete` on behalf of the source.

## 11. How to inspect behavior across the three stages

When a pipeline behaves unexpectedly, check in order:

| Question | Signals to observe |
| --- | --- |
| Does assembly run side effects? | Inspect eagerly evaluated expressions, such as `Mono.just` arguments, versus code inside `defer`/`fromCallable` suppliers |
| Is a subscriber subscribing? | Observe `doOnSubscribe`, the number of `subscribe` calls, and where the framework manages subscriptions |
| How is demand requested? | Observe `doOnRequest` or use `BaseSubscriber` in demand-control examples |
| Which thread does the source run on? | Log thread names at the source and after `publishOn`/`subscribeOn` boundaries |
| Why did the pipeline terminate? | Observe `doOnComplete`, `doOnError`, and `doFinally` |
| Are duplicate subscriptions created? | Count how many times lazy sources are called and inspect terminal operations like `subscribe`, `block`, `toFuture` |
| Is cancellation propagated? | Call `dispose` or interrupt the request in a test environment, then observe the source and resources |

In tests, `StepVerifier` can subscribe to the publisher and verify the signal sequence in a controlled manner. When verifying that assembly does not trigger the source, use a counter or mock to confirm the supplier has not been called before subscription, and then confirm the call count when registering one or more subscribers. There is no need to use `Thread.sleep` to guess execution timing; verify signals or use Reactor's time-testing tools when the pipeline uses timers.

## 12. Takeaways for pipeline design

Treat assembly as where processing is described, subscription as where a specific consumption begins, and execution as the process where the source and operators emit and handle signals. With cold publishers, each subscription can create a new execution; with hot or shared publishers, subscription timing and replay policies determine what data a subscriber observes. Sources can run synchronously or asynchronously; schedulers define execution boundaries, while demand and cancellation control the consumption lifecycle.

In Java applications, compose `Mono`/`Flux` across reactive layers and let the component at the appropriate boundary own the subscription. Defer calls with side effects using lazy sources, avoid `block()` on event-loops, handle errors explicitly, and manage `Disposable` for long-lived streams. When properly distinguishing assembly, subscription, and execution, learners can accurately predict when work starts, why it might run multiple times, and where to observe in order to control a Reactive Programming pipeline.

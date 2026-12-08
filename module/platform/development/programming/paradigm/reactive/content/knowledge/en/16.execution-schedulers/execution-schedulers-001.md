# Which Thread Does a Pipeline Run On Without Switching Schedulers

In the **Execution Schedulers** chapter, this lesson explains the default execution thread of a Reactor pipeline when the application has not used a scheduler-switching operator. The question "which thread does this `map` run on?" cannot be answered merely by looking at the operator. It is necessary to know how the signal source emits and where the subscription begins.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." In Reactor, ordinary operators do not create their own threads. They process signals on the thread delivering signals to them, unless the source or an execution boundary exhibits asynchronous behavior.

## 1. Assembly and subscription are two different moments

A Reactor pipeline typically goes through two phases:

- **Assembly:** the application calls methods such as `Flux.range`, `map`, and `filter` to describe the processing chain. These calls usually construct and compose publishers; they do not mean data is being consumed yet.
- **Subscription:** a subscriber registers with the publisher. The source begins emitting signals according to its implementation and the demand sent by the subscriber.

Example:

```java
Flux<Integer> numbers =
    Flux.range(1, 3)
        .map(value -> value * 10);

System.out.println("Pipeline assembled");

numbers.subscribe(System.out::println);
```

The `map` method is invoked during the assembly phase to build the pipeline. The function inside `map` is only called when the source emits elements during subscription. With a synchronous source like `Flux.range`, elements are emitted directly on the thread calling subscription, so the transformation also runs on that thread.

It is important to distinguish between calling a method to assemble a pipeline and executing the callback that processes each element. This is the foundation for understanding why the same `map` chain can run on different threads when the source changes.

## 2. Synchronous sources usually emit on the thread calling subscribe

Sources such as `Flux.just`, `Flux.range`, and `Mono.just` can emit signals synchronously when a subscriber subscribes and requests data. Without an asynchronous source or a scheduler-switching operator, the thread calling `subscribe()` is typically the thread that executes the emission and processing of those signals.

```java
static void log(String stage) {
    System.out.printf("%s | %s%n",
        stage,
        Thread.currentThread().getName());
}

public static void main(String[] args) {
    log("Before subscribe");

    Flux.range(1, 3)
        .doOnSubscribe(subscription -> log("doOnSubscribe"))
        .map(value -> {
            log("map " + value);
            return value * 10;
        })
        .doOnNext(value -> log("doOnNext " + value))
        .subscribe(value -> log("subscriber " + value));

    log("After subscribe");
}
```

With this synchronous source, the log typically looks like:

```text
Before subscribe | main
doOnSubscribe | main
map 1 | main
doOnNext 10 | main
subscriber 10 | main
map 2 | main
doOnNext 20 | main
subscriber 20 | main
map 3 | main
doOnNext 30 | main
subscriber 30 | main
After subscribe | main
```

The exact thread name depends on the runtime environment; the point to observe is that element-processing callbacks occur on the same thread that called `subscribe()`. A synchronous source emits data right during subscription, so the `subscribe()` call may not return until a finite source finishes emitting.

This does not mean Reactor always uses the `main` thread. If the subscription is performed from another thread, a synchronous source usually emits on that thread.

## 3. Ordinary operators do not switch threads on their own

Operators such as `map`, `filter`, `doOnNext`, `take`, and `handle` process signals as those signals pass through them. By themselves, they do not create a new scheduler.

```java
Flux.range(1, 4)
    .filter(value -> {
        log("filter " + value);
        return value % 2 == 0;
    })
    .map(value -> {
        log("map " + value);
        return "Even number: " + value;
    })
    .doOnNext(value -> log("doOnNext"))
    .subscribe(value -> log("subscriber"));
```

If the source remains the synchronous `Flux.range` and the pipeline has no asynchronous boundary, the callbacks above continue running on the thread emitting the signals. When an element is filtered out by `filter`, downstream does not receive a corresponding `onNext`, but that does not cause the thread to change on its own.

The execution flow can be visualized as follows:

```mermaid
flowchart LR
    A["Thread calling subscribe"] --> B["Flux.range emits onNext"]
    B --> C["filter"]
    C --> D["map"]
    D --> E["doOnNext"]
    E --> F["Subscriber receives value"]
    style A fill:#e8f1ff,stroke:#4777b8,color:#17365d
```

Pipeline-building operators can be chained across many steps, but there is no rule of "one thread per operator". Adding more `map` or `filter` steps does not automatically make work run in parallel.

## 4. The source determines the emitting thread

The "thread calling subscribe" rule holds for many synchronous sources, but does not apply to every publisher. An asynchronous source may emit signals from the thread or scheduler that the source itself uses.

For example, `Flux.interval` emits ticks on Reactor's timer scheduler:

```java
Flux.interval(Duration.ofMillis(500))
    .take(3)
    .map(tick -> {
        log("map tick " + tick);
        return tick;
    })
    .subscribe(tick -> log("subscriber tick " + tick));
```

The interval source schedules ticks on a scheduler dedicated to time-based tasks. Therefore, the `map` callback and the subscriber typically run on the thread emitting the ticks, not the thread that called `subscribe()`.

Similarly, a reactive network client may emit signals on the networking library's event loop. If the pipeline continues with `map` and `filter` without a thread-switching boundary, downstream callbacks usually continue running on the thread emitting signals from the client.

| Source type | Thread typically emitting signals |
|---|---|
| `Flux.range`, `Flux.just` | The thread performing subscription and requesting data |
| `Mono.just` | The thread performing subscription; the value was already captured at assembly |
| `Mono.fromCallable` | The thread performing subscription, if no scheduler switch is configured |
| `Flux.interval`, `Mono.delay` | The time scheduler used by the source |
| Reactive network client | Usually an event loop or a scheduler managed by the client |
| Custom Publisher implementation | According to how the publisher emits signals |

Therefore, when you want to know which thread a callback runs on, trace back to the emitting source and check whether the pipeline has any scheduler-switching boundary.

## 5. Is a value computed at assembly or subscription?

The execution thread also depends on when a computation is invoked. Compare `Mono.just` with `Mono.fromCallable`:

```java
Mono<String> eager =
    Mono.just(loadConfiguration());

Mono<String> lazy =
    Mono.fromCallable(() -> loadConfiguration());
```

With `Mono.just(loadConfiguration())`, Java invokes `loadConfiguration()` immediately when evaluating the argument to create the publisher. The computation takes place at assembly time, on the thread assembling the pipeline. `Mono.just` retains that value to emit to subscribers later.

With `Mono.fromCallable(...)`, the callable is invoked upon subscription. If no scheduler is used to shift execution, the callable runs on the thread performing subscription and requesting data. A publisher can be subscribed to multiple times; the callable is invoked again for each subscription.

You can observe the difference:

```java
static String loadConfiguration() {
    log("Loading configuration");
    return "loaded";
}

log("Starting assembly");

Mono<String> eager =
    Mono.just(loadConfiguration());

Mono<String> lazy =
    Mono.fromCallable(MyService::loadConfiguration);

log("Assembled");

eager.subscribe(value -> log("eager: " + value));
lazy.subscribe(value -> log("lazy: " + value));
```

The log line from `loadConfiguration()` in the eager publisher appears before the "Assembled" line. With the lazy publisher, it appears during subscription.

This point is especially important when the value-producing function is expensive or performs I/O. Deferring until subscription does not mean automatically moving to a background thread; without an appropriate scheduler, the task can still run on the thread calling subscription.

## 6. Subscriber callbacks also run on the signal-emitting thread

For subscribers written using `subscribe` lambdas, the data-receiving callback is typically invoked directly when the publisher forwards `onNext`. If a synchronous source emits on the thread calling subscription, the subscriber callback runs on that thread. If an asynchronous source emits on a scheduler or event loop, the callback typically runs on that emitting thread.

```java
Flux.range(1, 2)
    .map(value -> {
        log("map");
        return value;
    })
    .subscribe(
        value -> log("onNext"),
        error -> log("onError"),
        () -> log("onComplete")
    );
```

With a synchronous source, all three callbacks above are executed during the `subscribe()` call. The `onComplete` callback is invoked after all elements have been emitted. If the source emits an error, the `onError` callback is invoked following the same signal propagation rule.

If the subscriber performs heavy or blocking work directly inside the callback, the signal-emitting thread is held during that time. This is particularly dangerous if that thread is an event loop shared across many connections.

With reactive clients, downstream callbacks may run on the client's event loop. You should not call `block()`, `Thread.sleep()`, or perform blocking I/O inside those callbacks. Blocking work must be placed on an appropriate scheduler at a clearly designed boundary.

## 7. Execution thread and backpressure are related

Reactive Streams allows a subscriber to request a number of elements via demand. With a synchronous source like `Flux.range`, element emission can occur directly on the thread performing subscription or requesting data. The source emits according to demand, while synchronous operators process signals along that delivery path.

For example, a subscriber can request elements one by one:

```java
Flux.range(1, 5)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            log("Subscribed");
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            log("Received " + value);
            request(1);
        }
    });
```

In this example, the subscriber requests one element on each receipt. With a synchronous source, processing and the subsequent request can occur on the same thread executing the signal chain. Backpressure controls the number of elements allowed to be emitted; it does not create new threads or make the pipeline run in parallel.

When the source is asynchronous, coordinating demand and emitting signals may happen through a scheduler or the source's internal mechanism. Even so, backpressure remains a contract about data demand, while the scheduler decides where and how tasks are executed. The two concepts are related but solve two different problems.

## 8. When can the thread change even without seeing subscribeOn?

`subscribeOn` and `publishOn` are not the only things that can cause callbacks to run on a thread different from the one calling subscription. Some sources and operators have their own timers or asynchronous integrations, for example:

- `Flux.interval` and `Mono.delay` emit signals on a time scheduler.
- `delayElements` uses a scheduler to schedule forwarding elements.
- Publishers from network clients may receive data on an event loop.
- Custom Publisher implementations may emit signals from their own executor or thread.

Therefore, "no explicit scheduler switch" only means the pipeline has not added an application-specified scheduler boundary. It does not guarantee that every source runs on the thread calling `subscribe()`.

Conversely, with a synchronous source and a chain of synchronous operators, the execution thread usually does not change. Read the contract and construction of the source to know which case a publisher falls into.

## 9. Observing threads in a pipeline

During learning and debugging, you can log thread names at key points using `Thread.currentThread().getName()`:

```java
Flux.range(1, 3)
    .doOnSubscribe(s -> log("subscribe"))
    .doOnNext(value -> log("upstream " + value))
    .map(value -> {
        log("map " + value);
        return value * 2;
    })
    .doOnNext(value -> log("downstream " + value))
    .subscribe(value -> log("consumer " + value));
```

With a synchronous source, log lines usually share the same thread name. When replacing the source with `Flux.interval`, you can observe the thread name of the time scheduler. This is a direct way to verify execution behavior rather than guessing from operator names.

When logging in a real application, you should also include a request ID or correlation ID to link lines belonging to the same pipeline. Thread names are useful for diagnostics, but you should not use them as business identifiers or assume a specific thread name always exists in every environment.

## 10. Common misconceptions

- **Assuming every operator runs on its own thread.** `map`, `filter`, and `doOnNext` usually run on the thread delivering signals to them.
- **Assuming every pipeline runs on the thread calling subscribe.** This is usually true for synchronous sources, but asynchronous sources may emit from their own scheduler or event loop.
- **Confusing assembly with subscription.** `Mono.just(load())` calls the data-loading function at assembly time; `Mono.fromCallable(...)` calls it on subscribe.
- **Thinking reactive means running in the background.** A reactive pipeline can execute synchronously on the thread calling subscription.
- **Thinking backpressure creates threads automatically.** Demand controls the amount of data requested; the scheduler controls execution.
- **Blocking the event loop in callbacks.** Blocking can hold the signal-emitting thread and slow down other work sharing the event loop.
- **Relying on thread names to decide business logic.** Thread names are diagnostic information, not an application contract.

## 11. Practice exercise

Write two pipelines:

1. The first pipeline uses `Flux.range(1, 3)`, then sequentially calls `doOnNext`, `map`, and a subscriber callback. Log the thread name at each step and explain why they usually run together on the thread calling `subscribe()`.
2. The second pipeline uses `Flux.interval(Duration.ofMillis(300)).take(3)`, then adds `map` and a subscriber callback. Log the thread names and explain why the signal-emitting thread can differ from the thread calling subscription.

Next, compare `Mono.just(load())` with `Mono.fromCallable(this::load)`. Determine the exact moment `load` is called and which thread executes it when there is no scheduler-switching operator.

Finally, explain why a reactive pipeline does not run on a background thread by default, why a `map` operator does not create a thread on its own, and what can happen if a downstream callback performs a blocking operation on an event loop.

When there is no scheduler-switching boundary, trace back to the signal source to determine the execution thread. This is the right way to understand default behavior before learning how to actively control schedulers with `subscribeOn` and `publishOn`.

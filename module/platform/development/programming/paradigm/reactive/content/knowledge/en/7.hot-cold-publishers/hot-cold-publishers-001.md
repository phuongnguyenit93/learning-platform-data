# Cold Publishers: Data and Tasks Created per Subscription

In the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. A foundational concept when working with such streams is the **cold publisher**: a source that begins emitting data when a subscriber subscribes, and each subscription typically receives an independent execution of the source.

This characteristic fits tasks such as reading a record, calling a remote service, iterating over a dataset, or computing a result on demand for each consumer. However, it is important to distinguish two questions: whether the source emits data independently for each subscription, and whether the computation that produces the data runs at assembly time or when the subscription starts. These two properties are related, but they are not synonymous.

## 1. How Does a Cold Publisher Work?

With a cold publisher, creating the Publisher usually only describes the work to be done. When a subscriber subscribes, the source starts executing and emits signals according to the Reactive Streams contract. If a second subscriber joins, the source performs another subscription; that subscriber receives its own sequence of signals.

For example, `Flux.range(1, 3)` describes a stream of three numbers. Each subscriber receives a sequence `1, 2, 3`:

```java
Flux<Integer> numbers = Flux.range(1, 3);

numbers.subscribe(value -> System.out.println("A: " + value));
numbers.subscribe(value -> System.out.println("B: " + value));
```

The observed output looks like:

```text
A: 1
A: 2
A: 3
B: 1
B: 2
B: 3
```

Each subscriber has its own subscription and demand. Subscriber A consumes A's stream; subscriber B starts another consumption run. One subscription completing or being cancelled does not automatically terminate the other subscription.

```mermaid
flowchart TD
    P[Cold Publisher: Flux.range(1, 3)] --> S1[Subscription A]
    P --> S2[Subscription B]
    S1 --> A1[A receives 1, 2, 3]
    S2 --> B1[B receives 1, 2, 3]
```

This is how subscription-level independence should be understood. It does not mean every related Java object is deep-copied. If a Publisher holds a reference to a mutable collection, different subscriptions may read that same collection at different times.

## 2. Common Cold Publishers in Reactor

Reactor provides several ways to create cold publishers. Each suits a different kind of data or task.

| API | Purpose | Main Behavior |
|---|---|---|
| `Mono.just(value)` | Emit an already available value | Captures the value at assembly time; each subscription emits that value |
| `Flux.just(a, b, c)` | Emit several already available values | Captures the input references at assembly time; each subscription replays the sequence |
| `Flux.range(start, count)` | Emit a range of numbers | Generates the number sequence per subscription |
| `Flux.fromIterable(iterable)` | Emit elements from an `Iterable` | Each subscription iterates over the iterable source |
| `Mono.fromSupplier(supplier)` | Produce at most one value using a supplier | Invokes the supplier per subscription; `null` is treated as no value |
| `Mono.fromCallable(callable)` | Wrap a synchronous task that may throw | Executes the callable per subscription; exceptions are propagated as `onError` |
| `Mono.defer(factory)` / `Flux.defer(factory)` | Create a Publisher per subscription | Invokes the factory on subscription and subscribes to the returned Publisher |

`just`, `range`, and `fromIterable` are useful when you already have data or a data structure to emit. `fromCallable` and `fromSupplier` fit when you need to defer a computation returning a single value. `defer` fits when you need to create a whole new Publisher per subscription, such as choosing a source based on state at subscription time.

## 3. Assembling a Publisher Does Not Necessarily Defer Task Execution

A common misconception is assuming that any expression placed inside `Mono.just(...)` is deferred. Java evaluates arguments before invoking a method, so the expression producing the value runs immediately when the Publisher is assembled:

```java
Mono<Account> account = Mono.just(repository.loadAccount(accountId));
```

`repository.loadAccount(accountId)` runs immediately on the line above. `Mono.just` holds the already obtained result and emits that value to each subscriber. The Publisher may emit per subscription, but the query task already completed before any subscriber subscribed.

To defer the task until subscription time, use `fromCallable`:

```java
Mono<Account> account = Mono.fromCallable(
    () -> repository.loadAccount(accountId)
);
```

With this approach, the repository call lives inside the callable and executes when a subscription consumes the source. If two subscribers subscribe, the callable executes for each subscription. If the callable throws an exception, Reactor propagates the error downstream to the subscriber via `onError`.

You can use `defer` if you need to defer creating the Publisher itself:

```java
Mono<Account> account = Mono.defer(
    () -> Mono.just(repository.loadAccount(accountId))
);
```

The supplier passed to `defer` runs per subscription. Each time it runs, it calls the repository and then creates a new `Mono`. If the repository call throws an exception inside the supplier, Reactor turns the exception into an error signal for that corresponding subscription.

Both `fromCallable` and `defer` can produce per-subscription execution behavior, but they serve different purposes: `fromCallable` wraps a task that returns a value; `defer` defers selecting or creating a Publisher. If the task returns a Publisher, you can use `Mono.defer` or `Flux.defer` to avoid creating the source too early.

## 4. Cold Does Not Mean Data Is Always Fresh

Cold describes how a Publisher interacts with subscriptions. It does not guarantee that emitted values are always fresh copies or recomputed.

For example:

```java
Account sharedAccount = repository.loadAccount(accountId);
Mono<Account> account = Mono.just(sharedAccount);
```

The query runs once at assembly time. Every subscription receives the same `sharedAccount` reference. If `Account` is a mutable object, one subscriber can observe mutations performed by another subscriber or another component on the same object.

Meanwhile:

```java
Mono<Account> account = Mono.fromCallable(
    () -> repository.loadAccount(accountId)
);
```

Each subscription calls the repository again. Results may be distinct objects and data may differ if the underlying storage state has changed. However, that still depends on the repository and data source; Reactor does not automatically guarantee a consistent snapshot or create deep copies.

With `Flux.fromIterable`, each subscription iterates over the iterable. If the iterable is a shared collection and the collection is modified between subscriptions, a later subscription may see the updated contents. If you need a stable snapshot, create the snapshot explicitly—for instance, copy the collection before creating the Publisher or build the collection inside `defer` according to business requirements.

| Creation Style | When Does Data-Producing Work Run? | What Does Each Subscription Receive? |
|---|---|---|
| `Mono.just(load())` | At assembly time | The same precomputed value |
| `Mono.fromCallable(this::load)` | When a subscription consumes the source | The result of its own invocation |
| `Mono.defer(() -> Mono.just(load()))` | When the factory runs per subscription | A new Publisher holding that call's result |
| `Mono.just(existingMutableObject)` | No object recreation | The same object reference |

Therefore, when designing a cold publisher, define both the lifecycle of the Publisher and the lifecycle of the data it holds or creates.

## 5. Example: Counting Executions

A counter clearly demonstrates that a task executes once per subscription:

```java
AtomicInteger executions = new AtomicInteger();

Mono<Integer> cold = Mono.fromCallable(executions::incrementAndGet);

cold.subscribe(value -> System.out.println("A: " + value));
cold.subscribe(value -> System.out.println("B: " + value));
```

Output:

```text
A: 1
B: 2
```

The Publisher `cold` is created once, but the callable is invoked twice. This is an example of reusing the same Publisher description across multiple independent subscriptions.

This can be verified with `StepVerifier`:

```java
AtomicInteger executions = new AtomicInteger();
Mono<Integer> cold = Mono.fromCallable(executions::incrementAndGet);

StepVerifier.create(cold)
    .expectNext(1)
    .verifyComplete();

StepVerifier.create(cold)
    .expectNext(2)
    .verifyComplete();

assertEquals(2, executions.get());
```

Each `StepVerifier.create(cold)` creates a new subscription. Because the callable increments the counter, the first result is `1`, and the second is `2`.

## 6. Errors and Retries on Cold Publishers

Because a cold publisher's task is usually executed per subscription, errors are also tied to the corresponding execution. One subscriber may receive an error while another succeeds if the source state or external conditions have changed.

```java
Mono<String> response = Mono.fromCallable(() -> remoteClient.fetch());
```

If `fetch()` throws an exception, that subscription terminates with `onError`. Another subscriber subscribing later calls `fetch()` again. The outcome of the subsequent call depends on the remote system at that execution time.

The `retry` operator resubscribes when the source errors:

```java
Mono<String> response = Mono.fromCallable(() -> remoteClient.fetch())
    .retry(2);
```

`retry(2)` allows up to two resubscriptions after the initial attempt. With a cold publisher, each retry executes the callable again. This is useful when errors are transient, but it can repeat side effects. If `fetch()` actually performs a write, submits a payment, or creates a resource, ensure the operation is idempotent or use a lock/idempotency key before retrying.

If you want to fall back to an alternative source on error, you can use `onErrorResume`:

```java
Mono<Config> config = Mono.fromCallable(configClient::loadRemote)
    .onErrorResume(error -> Mono.fromCallable(configStore::loadLocal));
```

Both the primary source and the fallback source execute per subscription. When the primary source errors, Reactor subscribes to the fallback Publisher. If the fallback source also errors, downstream receives that error.

## 7. Backpressure, Cancellation, and Schedulers

Each subscription to a cold publisher has its own demand. One subscriber requesting an element does not automatically cause another subscriber to receive elements or lose demand. For sources supporting backpressure such as `Flux.range` and `Flux.fromIterable`, the Publisher emits according to the demand requested by each subscription.

```java
Flux<Integer> cold = Flux.range(1, 5);

StepVerifier.create(cold, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

In this example, the subscriber initially requests zero elements. It then requests two elements, requests one more element, and cancels. That subscription stops at the third element. Another subscription to the same `cold` can still start a fresh emission run.

Cancelling a cold subscription cancels the work belonging to that subscription according to the source's capabilities. It does not necessarily cancel another subscription. For synchronous tasks that cannot be interrupted mid-execution, cancellation may not immediately stop already running code; therefore, inspect the cancellation capabilities of the underlying API.

If a synchronous task is blocking, you can offload source execution to an appropriate scheduler:

```java
Mono<Account> account = Mono.fromCallable(
        () -> repository.loadAccount(accountId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`subscribeOn` controls the scheduler for executing the source. Each subscription is still a separate invocation; the scheduler only decides where the work runs. When multiple subscribers subscribe concurrently, multiple executions may run on different workers depending on the scheduler and load. Do not rely on the scheduler to infer completion order across subscriptions.

## 8. When Does a Cold Publisher Become a Shared Source?

A cold publisher can be turned into a shared source using sharing or caching operators. When that happens, multiple subscribers can consume a single upstream execution together or receive stored signals.

**`share()`** shares the upstream subscription among subscribers currently participating in the shared source. Late-joining subscribers may only receive data emitted from the moment they join; they do not automatically receive the full prior history.

```java
Flux<Event> shared = Flux.defer(
        () -> Flux.fromIterable(loadEvents())
    )
    .share();
```

**`cache()`** stores emitted signals and can replay them to subscribers that subscribe later. With `Mono`, this is often useful when you want to share the result of a single load:

```java
Mono<Config> cached = Mono.fromCallable(configClient::load)
    .cache();
```

When using `cache`, understand the retention policy and expiration of the cache, because data can become stale relative to source state. `share` and `cache` change how subscribers coordinate using the source; choose based on requirements for replay, data lifetime, and whether the source needs to be re-executed.

## 9. Common Design Mistakes

| Practice | Issue | Fix |
|---|---|---|
| Calling an expensive task inside `Mono.just(load())` | Task runs immediately at assembly time | Use `fromCallable` or `defer` |
| Assuming every subscription gets a fresh object | `just` can hold the same reference | Create data inside callable/factory or copy explicitly |
| Retrying a non-idempotent write operation | Side effects may repeat multiple times | Design idempotency or a safe retry policy |
| Assuming two subscribers share the same execution | Cold publishers typically execute separately per subscription | Use `share` or `cache` if sharing is actually intended |
| Assuming `share` replays all past data | Late subscribers can miss already emitted items | Use bounded cache/replay if replay is needed |
| Assuming cancellation always stops blocking tasks immediately | Blocking APIs may not support interruption | Use APIs with timeout/cancellation or isolate tasks |

When designing a Publisher, answer three questions: when does the task start, does each subscription execute independently or share results, and to what extent can subscribers control demand/cancellation? These answers help you choose correctly among `just`, `fromCallable`, `defer`, `share`, and `cache`.

Cold publishers form the foundation for pipelines where each consumer needs an independent execution. Understanding the distinction between emitting per subscription and deferring computation prevents queries from running too early, unexpected side effects, and unsafe sharing of mutable data.

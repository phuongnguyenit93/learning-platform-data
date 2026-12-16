# Distinguishing Functional, Asynchronous, Event-Driven, and Reactive Programming

A single piece of code can use lambdas, return a **CompletableFuture**, emit an **event**, and use a **Publisher/Subscriber**. This easily leads learners to think *functional programming (FP)*, *asynchronous programming*, *event-driven architecture*, and *reactive programming* are four names for the same thing. In reality, they answer **different design questions**, though they can combine cleanly inside one application.

For example, **calculateTotal(items)** can be completely pure while running on one thread. A network read can be asynchronous even if its callback mutates a global variable. An event handler can be invoked synchronously right on the emitting thread. A reactive pipeline can execute synchronously if sources and operators introduce no scheduling boundaries. Conversely, one system can combine a **pure core**, **async I/O**, **event messages**, and **backpressured reactive data streams**.

This lesson belongs to the **Concurrency and Parallelism** chapter of the **FUNCTIONAL_PROGRAMMING** module, connecting **pure functions, immutable data, higher-order functions, composition, lazy evaluation, Functor/Monad, and side-effect management** with modern execution models. The goal is naming concepts accurately, understanding real guarantees, and choosing models by business problem rather than lambda syntax.

Examples use **Java 8+** except **java.util.concurrent.Flow** and **SubmissionPublisher** which require **Java 9+**. Code labeled *sketch* illustrates architectural ideas rather than standalone programs.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **FP**, **synchronous/asynchronous**, **concurrency/parallelism**, **event-driven**, and **reactive** by each model's goal.
2. Explain why **lambdas do not mean pure functions**, **Futures do not mean parallel execution**, **events do not mean async**, and **reactive does not mean multi-threaded**.
3. Write pure Java logic and integrate it with **CompletableFuture** without hiding side effects inside the core.
4. Describe event producers, subscribers/handlers, payloads, delivery, and the impact of ordering, retries, and duplicates.
5. Understand a reactive flow with **Publisher**, **Subscriber**, **Subscription**, and **backpressure**, distinguishing it from sequential **Streams** or rate-uncontrolled push callbacks.
6. Analyze lifecycle, failure, timeouts, cancellation, ordering, throughput, and resource management duties of each model.
7. Pick suitable solutions for CPU-bound work, I/O-bound work, UI interaction, event handling, and multi-item streams.
8. Design tests separating pure decision logic from scheduling, event delivery, and I/O failures.

## 1. Four Concepts Lying on Different Axes

Start with the **question each concept answers**:

| Model | Central Question | Hallmarks | Not Automatically Guaranteed |
| --- | --- | --- | --- |
| **Functional programming** | How do we express computation and data changes for easy reasoning? | Pure functions, immutability, higher-order functions, composition | Asynchrony, multiple threads, backpressure |
| **Asynchronous programming** | How do we avoid waiting on the calling thread until work finishes? | Futures, callbacks, promises, completions, continuations | True parallelism, pure functions, infinite streams |
| **Event-driven architecture/programming** | Which components react when an event occurs? | Event producer, dispatcher/broker, consumer, handler | Asynchrony, global ordering, exactly-once |
| **Reactive programming / streams** | How do we model and coordinate data/changes over time? | Value streams, transform operators, subscriptions; demand/backpressure in Reactive Streams | Always multi-threaded, automatic speedup, transactions |

### 1.1. Can Be Both FP and Asynchronous

~~~java
import java.util.concurrent.CompletableFuture;

static int square(int n) {
    return n * n; // Pure within Java integer limits.
}

CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> square(7));
~~~

**square** takes a value and returns a value without reading clocks, networks, or external mutable state. **supplyAsync** describes **how the calculation is scheduled**. Both properties sit on **two orthogonal axes**.

### 1.2. Can Be Event-Driven Yet Still Synchronous

~~~java
import java.util.function.Consumer;

static void emit(String event, Consumer<String> listener) {
    listener.accept(event); // Called immediately on the same call stack.
}

emit("ORDER_CREATED", name -> System.out.println(name));
~~~

**emit** calls the listener **synchronously**. The architecture remains event-driven because processing is triggered by an event. Inferring queues, background threads, or brokers from the word *event* is wrong.

### 1.3. Can Be Reactive Yet Run on a Single Thread

A reactive API can emit values and invoke operators synchronously when no scheduling boundary exists. Only when an appropriate **scheduler/executor/async source** is involved does part of the work shift onto another thread. **Reactive is a model of data streams and temporal relationships**, not a synonym for **parallel()**.

### 1.4. Can Be Asynchronous Yet Have an Impure Callback

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

CompletableFuture<Integer> answer =
    CompletableFuture.supplyAsync(() -> calls.incrementAndGet());
~~~

The callback depends on a shared counter; results vary by state. AtomicInteger makes incrementing atomic per its contract, **without turning the callback into a pure function**.

### 1.5. Mental Diagram

~~~mermaid
flowchart TD
    A["Problem to solve"] --> B{"What kind of problem is it?"}
    B -->|"Reasoning about computation"| C["FP: pure + immutable + compose"]
    B -->|"Waiting on I/O / long tasks"| D["Async: Future + completion"]
    B -->|"Reacting to occurrences"| E["Event-driven: producer → handler"]
    B -->|"Data streams over time"| F["Reactive: Publisher → operators → Subscriber"]
    D --> G["Can be combined"]
    C --> G
    E --> G
    F --> G
    G --> H["Design system with clear effect boundaries"]
~~~

Whenever examining a new API, ask **does it express values, completion schedules, events, or data streams?** Answering that usually matters far more than whether it uses lambdas or fluent chaining.

## 2. Further Distinctions: Synchronous, Asynchronous, Concurrent, and Parallel

Before diving into the four models, separate pairs of terms that are routinely conflated.

### 2.1. Synchronous vs. Asynchronous

**Synchronous**: a call typically returns a result or throws after the call's work completes. The caller thread may have to wait.

**Asynchronous**: a call returns a handle representing **incomplete work** (Future, completion callback, event, subscription...), reporting the outcome later. The caller can proceed with other work.

~~~text
Synchronous:
Caller  --- call read() --- [wait / process] --- get result --- continue

Asynchronous:
Caller  --- start readAsync() --- receive Future --- continue
Worker/event                       ... finishes ... → Future gets result
~~~

Yet **asynchronous programming does not guarantee operations never block**: calling **future.get()** or **join()** on an incomplete Future still blocks the calling thread.

### 2.2. Concurrency vs. Parallelism

- **Concurrency**: the system manages multiple tasks whose progress intervals overlap; they may take turns on a single CPU.
- **Parallelism**: multiple tasks **actually executing simultaneously**, typically on multiple cores or devices.

~~~text
Concurrency on one worker:
Time → A A B B A B A B

Parallelism on two workers:
Worker 1 → A A A A A
Worker 2 → B B B B B
           overlapping time interval
~~~

An HTTP server handling multiple connections can be concurrent even when handlers run on a single-threaded event loop. Matrix multiplication across cores is parallel. A **CompletableFuture** pipeline may run across threads, yet `CompletableFuture` itself does not prove independent work ran simultaneously.

### 2.3. Blocking vs. Non-Blocking Differs From Synchronous/Asynchronous

**Blocking** describes a thread forced to wait (e.g., on I/O, locks, **Future.get**). **Non-blocking** must be read per API/algorithm contract: a callback-based API may return control rapidly while operations inside callbacks still block.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> "OK");

// Callback registered to handle completion:
result.thenAccept(System.out::println);

// join() will wait if the future is not yet complete:
String value = result.join();
~~~

Labeling an entire program "non-blocking" just because it uses Futures is inadequate. Check **I/O sources, executors, callbacks, queues, and wait points**.

### 2.4. Quick Reference Table

| Property | Verification Question |
| --- | --- |
| **Pure** | Do identical inputs yield identical outputs with zero observable side effects? |
| **Immutable** | Can published data be modified through an alias? |
| **Asynchronous** | Can the outcome arrive after the initiating call returns? |
| **Concurrent** | Can the system coordinate multiple tasks making progress together? |
| **Parallel** | Are multiple tasks actually running at the exact same instant? |
| **Event-driven** | Is processing triggered by notifications of events? |
| **Reactive** | Is data structured around streams and subscriptions/operators? |
| **Backpressure** | Does the consumer have a mechanism to signal capacity for more items? |

**No row in this table implies any other.** Keeping them separate avoids pointless debates over tech buzzwords.

## 3. Functional Programming: What Matters Is Functions and Values

In FP, we prioritize expressing logic as **input value → output value**, minimizing reliance on mutable state and separating side effects from easily testable computations.

### 3.1. Example of a Pure Function

~~~java
static long payableCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0L || quantity < 0) {
        throw new IllegalArgumentException("Negative price/quantity");
    }
    return Math.multiplyExact(unitPriceCents, quantity);
}

System.out.println(payableCents(1500L, 3)); // 4500
~~~

Given identical valid arguments, the function returns the same result and mutates no external state. **Math.multiplyExact** also throws on `long` overflow, keeping error policies explicit rather than silently wrapping around.

### 3.2. Distinguishing Lambdas From Pure Functions

~~~java
import java.util.function.Function;

Function<Integer, Integer> pure = x -> x * 2;

int[] state = {0};
Function<Integer, Integer> impure = x -> {
    state[0] += 1;
    return x + state[0];
};
~~~

Both are Java lambdas. Only one neither depends on nor mutates external mutable state. **Lambda syntax is a way to pass behavior**, not a certificate saying "this is pure functional programming."

### 3.3. Immutability Helps Tasks Occurring at Different Times

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Long> source = new ArrayList<>(
    Arrays.asList(1000L, 2000L, 3000L)
);
List<Long> prices = Collections.unmodifiableList(
    new ArrayList<>(source)
);
~~~

If both source and elements are truly immutable, read-only calculations are easy to reason about across threads. **Collections.unmodifiableList(source)** without copying only blocks edits through the view; here we make a structural copy. Copying remains a *shallow copy*, so mutable elements still require handling element aliases.

### 3.4. FP Does Not Dictate Execution Schedule

~~~java
import java.util.List;
import java.util.Arrays;
import java.util.stream.Collectors;

List<Integer> outputs = Arrays.asList(1, 2, 3)
    .stream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
~~~

This is functional-style code yet runs completely **sequentially and synchronously**. Parallel execution requires a dedicated mechanism like **parallelStream** (when suitable), executors, or distributed workers. Even with `parallelStream`, callbacks must satisfy non-interference, statelessness, and valid combiners.

### 3.5. How Does FP Help When Combined With Other Models?

Let:

- **Pure functions** handle business rules (pricing, normalization, validation, state transitions).
- **Immutable value objects** carry data across Futures, events, or pipelines without risk of post-emission mutation.
- **Orchestration layers** handle HTTP, databases, messaging, scheduling, and retries.

A callback triggered by a Future, event, or reactive stream **should still be reasoned about as input → output** when transforming data, while external I/O and timing control uphold separate contracts.

## 4. Asynchronous Programming: Coordinating Incomplete Results

When reading databases, calling APIs, or waiting on devices, the core problem is rarely "how to compute a value" and more often **"what to do while the work is still pending, and how to continue once the result arrives?"**

### 4.1. Future: Representing a Value That Arrives Later

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> profileFuture =
    CompletableFuture.supplyAsync(() -> loadProfile("U-42"));

// Assumes loadProfile(String) is an app-provided method.
// It may execute synchronous blocking I/O inside the background task.
~~~

**CompletableFuture<String>** represents **one completion**: succeeding with a String, or failing with an error. It is **not** a multi-item stream like a Publisher, and stores no history of future profile changes.

**supplyAsync** without an explicit executor typically uses **ForkJoinPool.commonPool** per API rules, with fallbacks if common pool parallelism is insufficient. Never assume this is optimal for **blocking I/O**; an explicitly bounded and monitored executor is usually easier to manage in production.

### 4.2. thenApply: Transforming an Available Result

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> lengthFuture =
    CompletableFuture.completedFuture("Alice")
        .thenApply(String::length);

System.out.println(lengthFuture.join()); // 5
~~~

**thenApply** takes **T → R**, analogous to **map** inside a Future context: once the previous stage succeeds, it applies the transformation to the value.

~~~text
CompletableFuture<String>
        |
        | thenApply(String::length)
        v
CompletableFuture<Integer>
~~~

This may run inline on the calling thread since the future is already complete. **Using thenApply does not automatically spawn a new thread.** Non-*Async* callbacks may run on whichever thread completed the stage or invoked completion; never build logic depending on thread identity.

### 4.3. thenCompose: Chaining Another Future-Returning Operation

Suppose we load an account from a user ID and then load history from that account:

~~~java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> loadAccountId(String userId) {
    return CompletableFuture.completedFuture("ACC-" + userId);
}

static CompletableFuture<Integer> loadTransactionCount(String accountId) {
    return CompletableFuture.completedFuture(accountId.length());
}

CompletableFuture<Integer> count =
    loadAccountId("U-42")
        .thenCompose(Example::loadTransactionCount);
~~~

This assumes the two static methods sit inside class **Example**. They simulate Future-returning APIs; using `completedFuture` proves neither real I/O nor parallelism.

By type:

~~~text
thenApply(f: T -> R):
  CompletableFuture<T> -> CompletableFuture<R>

thenCompose(f: T -> CompletableFuture<R>):
  CompletableFuture<T> -> CompletableFuture<R>

If using thenApply with a Future-returning function:
  CompletableFuture<CompletableFuture<R>>
~~~

**thenCompose** flattens one layer of Future, resembling **flatMap/bind** for contextual structures. This is an intersection of **functional composition** and **async**, not proof that every Future API obeys full Monad laws under all side effects and cancellation scenarios.

### 4.4. thenCombine: Coordinating Two Independent Results

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> price =
    CompletableFuture.supplyAsync(() -> 120);

CompletableFuture<Integer> shipping =
    CompletableFuture.supplyAsync(() -> 30);

CompletableFuture<Integer> total =
    price.thenCombine(shipping, Integer::sum);

System.out.println(total.join()); // 150
~~~

Both tasks **can** progress in overlapping intervals if the executor permits, yet one run does not guarantee occupying two CPU cores simultaneously. **thenCombine** declares a result dependency: compute the sum only once both needed stages succeed.

### 4.5. thenApplyAsync Differs From thenApply in Scheduling Policy

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "hello", executor)
            .thenApplyAsync(String::toUpperCase, executor);

    System.out.println(result.join()); // HELLO
} finally {
    executor.shutdown();
}
~~~

**thenApplyAsync** requires the action to be scheduled asynchronously on the supplied executor. **thenApply** creates no async boundary by default. However, a tiny executor whose tasks **wait on each other** still risks stalls or deadlock; separating threads cannot fix flawed coordination.

### 4.6. Errors and Timeouts Are Part of the Contract

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> response =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("Gateway error");
    });

int fallback = response
    .exceptionally(error -> 0)
    .join();

System.out.println(fallback); // 0
~~~

Choosing fallback `0` here is **valid only if business rules accept `0` on failure**. Never silently turn payment errors or billing errors into `0`. **exceptionally**, **handle**, and **whenComplete** serve different intents: recovering values, handling both branches, or observing completion state.

On Java 8, a caller wait limit can be set:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    Integer value = response.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller stops waiting; underlying work may still be running.
}
~~~

**A `get` timeout** bounds only how long the caller waits; it **does not automatically cancel the underlying work**. Java 9+ adds helpers like **orTimeout/completeOnTimeout**, yet source cancellation/cleanup still depends on the specific library.

### 4.7. Cancellation Does Not Propagate Across the Chain by Default

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> source =
    new CompletableFuture<>();

CompletableFuture<Integer> derived =
        source.thenApply(String::length);

derived.cancel(true);
// Never assume this stopped the I/O source
// or interrupted a thread executing source.
~~~

In `CompletableFuture`, cancellation means **completing the Future in a canceled state**; passing `mayInterruptIfRunning` does not guarantee interrupting a thread in `CompletableFuture`. For real network requests, jobs, or DB queries, use the **underlying resource's own cancel API** and active cancellation propagation rules.

**Conclusion:** async solves **completion scheduling and result coordination**. It does not replace domain models, automatically add backpressure to multi-item streams, or make side effects pure.

## 5. Event-Driven: An Action Triggered by an Event

In an event-driven model, a **producer** signals "something happened," and **handlers/consumers** react according to their responsibilities. The producer need not know specifically who handles the event.

~~~mermaid
flowchart LR
    A["Order service"] -->|"OrderPlaced"| B["Dispatcher / Broker"]
    B --> C["Email handler"]
    B --> D["Inventory handler"]
    B --> E["Analytics handler"]
~~~

### 5.1. An Event Is a Message About What Happened, Not Just a Function Call

A good event typically contains:

- **Event type:** e.g., `OrderPlaced`.
- **Domain ID/key:** `orderId`, `aggregateId`; identifies affected entity.
- **Payload:** data needed to react, ideally an immutable snapshot.
- **Metadata:** `eventId`, timestamp, `schemaVersion`, `correlationId` when needed.

~~~java
import java.time.Instant;
import java.util.Objects;

final class OrderPlaced {
    final String eventId;
    final String orderId;
    final long totalCents;
    final Instant occurredAt;

    OrderPlaced(String eventId, String orderId,
                long totalCents, Instant occurredAt) {
        this.eventId = Objects.requireNonNull(eventId);
        this.orderId = Objects.requireNonNull(orderId);
        this.totalCents = totalCents;
        this.occurredAt = Objects.requireNonNull(occurredAt);
    }
}
~~~

**Instant** and `String` are immutable; this event has final fields. The constructor may still enforce domain checks like non-negative totals or `eventId` uniqueness per app. Having final fields does not automatically mean a broker guarantees exact delivery.

### 5.2. Minimal Synchronous Event Dispatcher

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class EventBus<T> {
    private final List<Consumer<? super T>> listeners =
        new ArrayList<>();

    void subscribe(Consumer<? super T> listener) {
        listeners.add(listener);
    }

    void publish(T event) {
        for (Consumer<? super T> listener : listeners) {
            listener.accept(event);
        }
    }
}

EventBus<String> events = new EventBus<>();
events.subscribe(e -> System.out.println("Logging " + e));
events.subscribe(e -> System.out.println("Notify " + e));

events.publish("ORDER_PLACED");
~~~

This is **synchronous event-driven**: **publish** invokes handlers inline on the calling thread and returns only after handlers finish (or one throws). This minimal implementation is **unsafe under concurrent subscribe/publish** and lacks error isolation: if the first handler throws, subsequent handlers are skipped. Those features require explicit design.

### 5.3. Using an Executor for Asynchronous Dispatch

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(2);

// Sketch: each handler runs as a separate task:
executor.execute(() -> processOrderPlaced(event));

// Application manages executor lifecycle, shutdown,
// error handling, queues, and load limits.
~~~

Offloading handlers to an executor makes **dispatching** asynchronous. Yet event-driven **does not inherently require async**, and **async does not imply an event bus**.

### 5.4. Event-Driven Does Not Mean Using a Broker

Events can originate from:

1. **UI event loops:** clicks, input, timers.
2. **In-process dispatchers:** listeners/observers within one application.
3. **Message brokers:** messages exchanged over network/queues across services.
4. **Domain events:** business decisions producing events, possibly persisted/published after transactions commit.

These mechanisms carry **different contracts** for durability, delivery, ordering, retries, and transactions. Do not lump them under "listeners automatically run in the background."

### 5.5. Delivery, Duplicates, Ordering, and Idempotency

When producers and consumers live in separate processes, address:

| Concern | Questions to Answer |
| --- | --- |
| **Delivery** | Can the broker drop or redeliver messages? Are there acknowledgments? |
| **Ordering** | Is order guaranteed per partition, per key, or unordered? |
| **Duplicates** | Are EventIds tracked to handle redeliveries safely? |
| **Retries** | On handler failure, how many retries, with what backoff/dead-letter queue? |
| **Transactions** | Can DB writes and event publishing diverge? |
| **Schema** | Is the event version backward-compatible with older consumers? |
| **Observability** | How are failures, lag, and request-event traces monitored? |

No general event-driven library guarantees **end-to-end exactly-once effects** across external databases/APIs. Practice typically relies on **idempotent handlers, outbox/inbox patterns, processing locks, transactions, or deduplication**.

### 5.6. Event-Driven Is Not Necessarily Event Sourcing

**Event-driven** only means components react to events. **Event sourcing** stores the **sequence of events as the source of truth** to reconstruct aggregate state. An app emitting `OrderPlaced` while storing `Order` state in a table is **not automatically an event-sourced system**.

### 5.7. Immutable Values Help Event Payloads

If a producer emits a mutable object and keeps editing it, an in-process listener reading later sees mutated payload data. Immutable snapshots or defensive copies keep events faithfully representing **what actually happened**. Across distributed brokers, serialization copies data anyway; schemas and domain invariants must still be defined rather than relying on serialization to prove producer thread safety.

## 6. Reactive Programming: Modeling Change as Streams

**Reactive programming** describes relationships between **data sources emitting multiple values over time**, stream transformation operators, and result consumers. Instead of writing ad-hoc handlers per case, programs compose a pipeline:

~~~text
Value source over time
   |
   | map: transform each value
   v
Transformed stream
   |
   | filter: keep valid values
   v
Filtered stream
   |
   | subscribe: consume values / errors / completion
   v
Subscriber
~~~

In general **reactive programming**, ecosystems offer various flavors: functional reactive programming (FRP), Observables, stream composition, and reactive signals. **Not every API called reactive implements Reactive Streams backpressure.**

### 6.1. Reactive Streams Is a Specific Contract

In **Reactive Streams**, the main components are:

- **Publisher<T>**: emits 0, 1, or many values of type `T`.
- **Subscriber<T>**: receives subscription notifications, items, errors, and completion.
- **Subscription**: link between Publisher and Subscriber; provides **request(n)** to signal demand and **cancel()** to stop receiving.
- **Processor<T,R>** (when needed): both `Subscriber<T>` and `Publisher<R>`, acting as an operator inside a pipeline.

Java 9+ provides corresponding interfaces in **java.util.concurrent.Flow**, modeled after Reactive Streams:

~~~java
import java.util.concurrent.Flow;

Flow.Publisher<Integer> publisher;
Flow.Subscriber<Integer> subscriber;
Flow.Subscription subscription;
Flow.Processor<Integer, String> processor;
~~~

These are **type-illustration declarations**, not initialized objects. **Flow** defines the protocol; it **does not supply a full operator DSL like map/filter/flatMap found in Reactor/RxJava**, nor pick schedulers automatically for publishers.

### 6.2. Data, Error, and Completion Signals

~~~text
Publisher                         Subscriber
    |                                 |
    | --- onSubscribe(subscription) ->|
    |                                 |
    |<------ request(2) --------------|
    |                                 |
    |------------ onNext(A) --------->|
    |------------ onNext(B) --------->|
    |                                 |
    |<------ request(1) --------------|
    |------------ onNext(C) --------->|
    |                                 |
    |---------- onComplete() -------->|  (or onError)
~~~

This illustrates a **successful subscription**. The protocol starts with **onSubscribe**; `onNext` signals obey demand limits; `onError`/`onComplete` are terminal signals with no valid `onNext` permitted afterward. Errors arrive **on the terminal channel**, not as ordinary `T` values (unless an app intentionally wraps errors in a `Result` type within the stream).

Signals delivered to a single Subscriber must be **serialized per contract**, yet do not assume the entire system has one thread or that multiple subscribers observe identical timing.

### 6.3. Backpressure: Consumers Declare Demand

Suppose a producer can emit 100,000 events/sec while a consumer processes only 1,000 events/sec. Unbounded pushing balloons memory endlessly.

**Backpressure** introduces demand-driven coordination:

~~~text
Consumer ---- request(10) ----> Publisher
         <--- up to 10 onNext ---
Consumer processes, then requests more
~~~

**request(n)** declares **cumulative demand** for the subscription; normally `n` must be positive. Compliant publishers never emit **more `onNext` items than remaining demand**. This **does not prove physical sources slowed down**: hot external sources may keep producing, forcing implementations to **buffer, drop, fail, block, or throttle upstream** by policy.

### 6.4. Backpressure Differs From "Running Faster"

Backpressure manages **rate pacing and in-flight buffering**, not an optimization speeding up consumer CPU capacity.

~~~text
Incoming: 10,000 events/sec
Consumer:  1,000 events/sec

No backpressure + unbounded queue:
  backlog grows endlessly

With demand / bounded buffer / admission policy:
  emission rate to consumer is capped per policy

If physical upstream cannot slow down:
  must decide drop / durable spill / fail / scale
~~~

Good designs answer **what happens under sustained overload**, rather than assuming `request(n)` suffices alone.

### 6.5. Reactive Is Not Asynchronous or Parallel by Default

A Publisher can emit items **synchronously** upon subscribe/request; another schedules via an executor. `map`/`filter` operators in reactive libraries are usually just logical transforms; switching schedulers requires the library's explicit scheduling operators.

**No automatic implications:**

~~~text
reactive => parallel      FALSE
reactive => non-blocking  Does not follow if callbacks block
reactive => pure          FALSE
reactive => backpressure  True only for supporting protocols,
                          not every API labeled reactive
~~~

### 6.6. Hot vs. Cold Sources

A common distinction in reactive libraries:

- **Cold source:** each subscription typically triggers its own stream/computation, e.g., re-running a query per subscribe, implementation-dependent.
- **Hot source:** emits independently of whether subscribers have subscribed yet, e.g., live sensors, shared message feeds.

**There is no rule making all Publishers cold or all event buses hot in the exact same way.** Read specific source/operator docs, especially when multiple subscribers, replay, caching, or missed events matter.

### 6.7. Subscriptions Have Lifecycles and Resources

Reactive consumers must define **when to subscribe**, **when to cancel**, **when sources close**, and **what happens on error**. For long-lived subscriptions like WebSockets, notifications, or broker streams, forgetting to cancel leaks resources, delivers stale items, or duplicates listeners.

**cancel()** requests stopping the subscription; it does not roll back executed actions or automatically abort deep I/O work. Check each source's cancellation contract.

## 7. Java 9+ With Flow: A Publisher With Real Demand

**SubmissionPublisher** is a built-in JDK implementation demonstrating Publisher mechanics. It submits items, dispatches signals via an executor, and maintains per-subscriber buffers.

### 7.1. Complete Example: Requesting One Item at a Time

Save in **FlowDemandDemo.java**, requiring **Java 9+**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class FlowDemandDemo {
    public static void main(String[] args) throws Exception {
        final CountDownLatch finished = new CountDownLatch(1);
        final AtomicReference<Throwable> failure =
            new AtomicReference<>();
        final List<Integer> received = new ArrayList<>();

        Flow.Subscriber<Integer> subscriber =
            new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    this.subscription = s;
                    s.request(1); // Request exactly one item.
                }

                @Override
                public void onNext(Integer item) {
                    received.add(item * 2);
                    subscription.request(1); // Request next only after processing.
                }

                @Override
                public void onError(Throwable error) {
                    failure.set(error);
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            };

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<Integer>()) {
            publisher.subscribe(subscriber);
            publisher.submit(1);
            publisher.submit(2);
            publisher.submit(3);
        } // close() signals completion once pending items are processed.

        if (!finished.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Subscriber did not finish");
        }
        if (failure.get() != null) {
            throw new AssertionError("Publisher failed", failure.get());
        }
        if (!received.equals(Arrays.asList(2, 4, 6))) {
            throw new AssertionError("Wrong data: " + received);
        }

        System.out.println(received); // [2, 4, 6]
    }
}
~~~

**Version note:** `Flow` and `SubmissionPublisher` arrived in **Java 9**; try-with-resources on `SubmissionPublisher` works because it implements `AutoCloseable`. `CountDownLatch` prevents `main` from checking `received` before the subscriber finishes; callbacks for the same subscription are serialized per contract.

### 7.2. What Is Reactive vs. FP in This Example?

- **Flow.Subscription.request(1)** demonstrates demand/backpressure.
- **SubmissionPublisher** manages item emission and dispatching.
- Computing **item * 2** is a pure value transform in isolation; yet **onNext** appends to `received` and requests another item, making `onNext` as a whole **side-effecting**.
- **CountDownLatch** coordinates the demo lifecycle, not an automatic reactive wait feature.
- Doubling inside the Subscriber clarifies the contract, **without giving Java Flow built-in map operators**.

### 7.3. Limitations of SubmissionPublisher

**SubmissionPublisher** buffers per subscriber and dispatches via an executor. With **submit**, if a slow subscriber fills the buffer, `submit` **can block** until space frees up per contract. **offer** overloads support policies when items cannot be added promptly, yet do not automatically guarantee durable storage or guaranteed delivery.

Hence using `SubmissionPublisher` does not prove upstream sources are non-blocking. Feeding it from a database or broker still requires configuring **ingestion rates, queue capacities, overflow policies, retries, and resources**.

### 7.4. Limitations of Pure-JDK Flow Pipelines

Java **Stream<T>** and **Flow.Publisher<T>** follow different protocols:

| Property | Stream<T> | Flow.Publisher<T> |
| --- | --- | --- |
| Protocol | Traversal/terminal op, typically pull | Subscribe + signals + demand |
| Cardinality | Finite/infinite; one-shot terminal processing | 0..N items over time across subscriptions |
| Backpressure | No `Subscription.request(n)` | Has `request(n)` per subscription |
| Lifecycle | One-shot; terminal/close for closeable sources | Subscribe, cancel, `onComplete`/`onError` |
| Scheduling | Sequential/parallel per Stream | Depends on Publisher/Processor/executor |
| `map`/`filter` operators | Built into Stream API | `Flow` is just a protocol; DIY or external libraries |

You cannot convert a `Stream` into a `Publisher` by casting. Adaptation requires managing **subscriptions, demand, errors, resources, and emission timing** per contract.

### 7.5. Flow Is Not Equivalent to React/Web UI

In frontend work, "reactive UI" often means **state dependency tracking → UI re-rendering**. In Java, "Reactive Streams" refers to the Publisher/Subscriber/backpressure protocol. They share the spirit of **reacting to changes**, yet scheduling, demand, and lifecycle details **need not match**.

## 8. One Business Rule Viewed Through All Four Models

Suppose a system prices orders, updates a UI, and alerts operations. Let us apply **the same business rule** to see what each model contributes.

### 8.1. FP Core Step: Pricing Without I/O

~~~java
final class OrderInput {
    final String orderId;
    final long unitPriceCents;
    final int quantity;

    OrderInput(String orderId, long unitPriceCents, int quantity) {
        if (orderId == null || orderId.isEmpty() ||
            unitPriceCents < 0L || quantity < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        this.orderId = orderId;
        this.unitPriceCents = unitPriceCents;
        this.quantity = quantity;
    }
}

static long totalCents(OrderInput order) {
    return Math.multiplyExact(order.unitPriceCents, order.quantity);
}
~~~

This is a **value computation**. No Promises, threads, listeners, or Publishers. Same input yields same output; all I/O stays outside.

### 8.2. Async Step: Result Arrives After Loading the Order

~~~java
import java.util.concurrent.CompletableFuture;

// Sketch: fetchOrderAsync supplied by the I/O layer.
CompletableFuture<Long> totalFuture =
    fetchOrderAsync("O-42").thenApply(Models::totalCents);
~~~

This assumes **totalCents** lives on class **Models** and **fetchOrderAsync** returns `CompletableFuture<OrderInput>`. **thenApply** preserves calculation logic; the Future models **when the result will arrive**. It does not represent a stream of recurring price updates.

### 8.3. Event-Driven Step: Notifying When the Order Is Quoted

~~~java
// Sketch:
//
// OrderQuoted event = new OrderQuoted(orderId, total);
// eventDispatcher.publish(event);
//
// Handler 1: update UI.
// Handler 2: write audit log.
// Handler 3: send notification.
~~~

Events let components **react to new results or states**. If the dispatcher is synchronous, handlers run inside `publish`. With a broker, events may arrive late, duplicated, or out of order per contract.

### 8.4. Reactive Step: Stream of Continuous Updates

~~~text
OrderUpdate Publisher
     |
     | map: recompute total from each OrderInput
     v
PriceUpdate Publisher
     |
     | filter: keep orders needing alerts
     v
Alert Publisher
     |
     | Subscription.request(n)
     v
Alert Subscriber
~~~

Here the requirement is no longer a **single** result, but **many update events over time** needing subscription, demand, error, and connection management. Reactive libraries provide `map`/`filter` stream operators, whereas JDK `Flow` provides only the protocol and basic implementations.

### 8.5. One Application Can Combine All Four

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Async I/O: load Order"]
    B --> C["Pure function: calculate price"]
    C --> D["Async persistence: save update"]
    D --> E["Event: OrderQuoted"]
    E --> F["Reactive Publisher: continuous updates"]
    F -->|"demand"| G["UI/analytics Subscriber"]
~~~

**Keep concerns separate:** pricing needs domain correctness; I/O needs completion schedules, timeouts, transactions; events need delivery policies; reactive streams need demand/backpressure policies. Combining models **does not erase responsibility boundaries**.

## 9. Complete Java 8 Program: FP + Async + Event-Driven

The snippet below combines a **pure calculation**, an **async stage**, and a **synchronous event bus**. Save as **ModelsDemo.java**, compiling on Java 8+.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

public final class ModelsDemo {
    static final class OrderInput {
        final String id;
        final long unitPriceCents;
        final int quantity;

        OrderInput(String id, long unitPriceCents, int quantity) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.trim().isEmpty() ||
                unitPriceCents < 0L || quantity < 0) {
                throw new IllegalArgumentException("Bad order");
            }
            this.unitPriceCents = unitPriceCents;
            this.quantity = quantity;
        }
    }

    static final class Quote {
        final String id;
        final long totalCents;

        Quote(String id, long totalCents) {
            this.id = id;
            this.totalCents = totalCents;
        }
    }

    static final class EventBus<T> {
        private final List<Consumer<? super T>> listeners =
            new ArrayList<>();

        void subscribe(Consumer<? super T> listener) {
            listeners.add(Objects.requireNonNull(listener));
        }

        void publish(T event) {
            for (Consumer<? super T> listener : listeners) {
                listener.accept(event);
            }
        }
    }

    // Domain calculation: no network, clock, or external state.
    static Quote calculate(OrderInput input) {
        long total = Math.multiplyExact(
            input.unitPriceCents, input.quantity
        );
        return new Quote(input.id, total);
    }

    // Sample data: runs on executor to illustrate async boundary.
    static OrderInput loadOrder(String id) {
        return new OrderInput(id, 1_500L, 3);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            EventBus<Quote> bus = new EventBus<>();
            AtomicInteger handled = new AtomicInteger();

            bus.subscribe(q -> {
                System.out.println(
                    "Event quote: " + q.id + ", " + q.totalCents
                );
                handled.incrementAndGet();
            });

            CompletableFuture<Void> complete =
                CompletableFuture
                    .supplyAsync(
                        () -> loadOrder("O-42"),
                        executor
                    )
                    .thenApply(ModelsDemo::calculate)
                    .thenAccept(bus::publish);

            complete.join(); // Wait for entire chain including publish.

            if (handled.get() != 1) {
                throw new AssertionError("Wrong event count");
            }

            Quote first = calculate(
                new OrderInput("O-42", 1_500L, 3)
            );
            Quote second = calculate(
                new OrderInput("O-42", 1_500L, 3)
            );
            if (first.totalCents != 4_500L ||
                first.totalCents != second.totalCents) {
                throw new AssertionError("Pure core error");
            }

            System.out.println("PASS");
        } finally {
            executor.shutdown();
        }
    }
}
~~~

### 9.1. Key Boundaries

- **calculate** is the core: takes an effectively immutable `OrderInput`, returns a fresh `Quote`, zero I/O.
- **supplyAsync** is scheduling: puts sample loading on an executor. In real code, `loadOrder` may do blocking I/O; executors need sizing and monitoring.
- **thenApply** expresses transformation after completion, without requesting a separate thread.
- **thenAccept(bus::publish)** is an effect: calls a synchronous event dispatcher from the continuation.
- **complete.join()** sits at the demo boundary awaiting dispatch; never scatter `join` inside callbacks of an event loop or tiny executor.
- **AtomicInteger** here only serves test observation of handled event counts, not pure core calculation.

### 9.2. Why Is This Event Bus Not a Reactive Stream?

`EventBus` lacks **request(n)**, **cancel()**, **onComplete/onError**, or subscriber backpressure policies. If the producer outpaces consumers, the synchronous bus slows down to match handlers; moving to an executor still fails to solve **bounded queues** without added policies.

Nor is it a durable message broker: no persistence, acks, retries, or duplicate handling. It demonstrates **in-process event-driven** mechanics to clarify terms.

### 9.3. If Continuous Update Emission Is Needed

Systems needing **long-lived subscriptions and backpressure** can introduce a `Flow.Publisher` or Reactive Streams library. Then you must define how the adapter **feeding events into the Publisher** handles overflow and whether late subscribers see prior events.

**Lesson:** the exact same `calculate` function can run in a synchronous call, a Future stage, an event handler, or a reactive operator. **The calculation function itself does not dictate the orchestration model.**

## 10. Picking Models by Problem

### 10.1. Purely Computing Over Available Data

Prefer **pure functions + collections/Stream API** when:

- All data is already in memory.
- Output is determined by inputs.
- No I/O waits or long-lived update subscriptions are needed.

~~~java
long total = prices.stream()
    .mapToLong(Long::longValue)
    .sum();
~~~

If CPU parallelism is desired, verify source splittability, stateless callbacks, associative/identity reductions, and real speedups. **Enabling parallel does not change the FP nature of the computation.**

### 10.2. Single I/O Request With One Outcome

**CompletableFuture** or equivalent async APIs usually fit when:

- Sending a request expecting **one result or one error**.
- Chaining continuations and combining independent results.
- Managing timeouts/cancellation at I/O boundaries.

You rarely need a full reactive library just to join two single-value calls. Yet a service built on a reactive web stack may standardize all I/O on single-value Publishers; follow overall system architecture rather than slogans like "Futures are always better."

### 10.3. One Business Action Signaling Many Parties

**Event-driven** fits when:

- `OrderPlaced` triggers email, analytics, and inventory.
- The emitter wants loose coupling from handlers.
- Clear policies exist for delivery, retries, deduplication, and schemas.

Not every event needs a broker. In-process UI events dispatch synchronously; cross-service events need durable contracts.

### 10.4. Multi-Item Streams With Continuous Updates

**Reactive streams** fit when:

- Processing items arriving **over time** with unknown total count.
- Composing multiple stream transform/filter/merge operators.
- Consumers can lag behind producers, needing demand/backpressure.
- Managing subscribe, cancel, complete, and failure in one protocol.

A multi-item reactive pipeline is not a durable message broker. When data must survive crashes, persistence and acks are still required.

### 10.5. Selection Table

| Scenario | Primary Model | Combine When Needed |
| --- | --- | --- |
| Calculate prices, apply tax rules | FP | Async if loading data over network |
| Call two independent APIs and combine | Async + FP | Events when state changes need broadcasting |
| UI button click | Event-driven | Async for long work, FP for state updates |
| Order placed, multiple services react | Event-driven | FP in handlers, async/brokers for delivery |
| Continuous sensor stream, demand-driven | Reactive stream | FP in map/filter, event-driven at source |
| Heavy CPU stats on large in-memory data | FP + parallelism | Async if invoked from UI/services without blocking caller |
| Real-time WebSocket notifications | Event-driven + reactive or async | Backpressure/overflow policy, reconnect, and auth |
| Multi-step payment workflow | Async orchestration + domain logic | Events for status, transactions/outbox and idempotency |

**Recommendation:** analyze **data shape** (single value vs. stream over time), **execution shape** (wait vs. non-wait), **consistency needs** (transactional vs. eventual), and **load profile** before picking frameworks.

## 11. Errors, Cancellation, Ordering, and Resources: Distinct Contracts Per Model

An app can name all four models accurately and still fail under load if **error paths** and **resource lifecycles** go undesigned.

### 11.1. Errors Are Represented Differently

| Model | Where Do Failures Surface? | Decisions Needed |
| --- | --- | --- |
| Synchronous FP | Exceptions or returned `Result`/`Either` | Which errors are domain data vs. bugs? |
| Async/Future | Exceptional completion; handled in continuations | Fallback, retry, timeout? Must source stop? |
| Event-driven | Handler throws, ack/nack, retry/DLQ per broker | Will event redeliver? Are handlers idempotent? |
| Reactive Streams | `onError` terminal signal on subscription | Retry, resubscribe, fallback, or close resources? |

For example, parsing money:

~~~java
static int parsePositiveInt(String text) {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Must be positive");
    }
    return value;
}
~~~

This function can run **synchronously**, inside **thenApply**, inside an **event handler**, or inside a **reactive map operator**. Yet failure propagation differs: synchronous calls throw directly; Futures complete exceptionally; handlers trigger retry policies; reactive pipelines route to `onError`. **The orchestration model determines how errors travel, not the validity condition itself.**

### 11.2. Caller Timeout Differs From Stopping Work

~~~text
Caller starts I/O task  --------->  task running
Caller waits max 2 seconds
       |
       +--- timeout, stop waiting

I/O task may keep running without explicit cancellation.
~~~

With Futures, use `get(timeout)`, `cancel`, or library timeouts. With reactive subscriptions, use `cancel`/`dispose` per implementation. With brokers, a consumer timeout **does not delete the event**; the broker may redeliver per policy.

For complete cancellation management, check:

1. Is a **cancellation token or handle** passed down to the underlying resource?
2. Are **already completed/written results** discarded on cancel?
3. Can the **task actually be interrupted**, or merely marked "unneeded"?
4. Where does **cleanup** (sockets, files, subscriptions, executors, transactions) occur?

### 11.3. Output Ordering Is Not Execution Ordering

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> result = Arrays.asList(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toList());

System.out.println(result); // [2, 4, 6, 8]
~~~

With an ordered `List` and `Collectors.toList`, results keep encounter order even though `map` runs across threads/times. Conversely:

- **CompletableFuture** combining two results via `thenCombine` does not promise they finish in launch order.
- **Event brokers** may guarantee order only **per partition/key**, not globally.
- **Reactive Streams** serialize signals per subscription; merging multiple sources can reorder global emissions depending on the operator.

If business logic demands **order O-1 be processed before O-2**, enforce ordering at the right level: aggregate, partition key, workflow state machine, or order-preserving operator. A sorted output list at the end **cannot undo out-of-order side effects**.

### 11.4. Retries Can Duplicate Side Effects

~~~text
Request sends payment
   |
   | Gateway receives and debits
   v
Response lost / timed out
   |
   | Automatic retry
   v
Gateway may receive request a second time
~~~

Never attach automatic retries to an async/reactive pipeline assuming zero double charges. Critical actions need **idempotency keys, transaction status checks, deduplication, or transactional outboxes**.

**Pure functions** do not guarantee exactly-once execution. They make calculations safe to rerun; I/O side effects still need dedicated policies.

### 11.5. Resources Outlive the Initial Call

An async HTTP request returns a Future while its socket stays open. A reactive subscription can live for minutes or hours. An event bus listener remains registered until unsubscribed. Know:

- **Who creates** executors, connection pools, Publishers, and listeners?
- **Who closes/cancels** them and when?
- **How to avoid backlogs** when consumers go inactive?
- **What timeouts, heartbeats, reconnects, and retry policies exist?**
- **Does app shutdown** wait for critical tasks to finish?

**Immutability helps control data**, yet does not close sockets, threads, or subscriptions for you.

## 12. Backpressure and Queues: Crucial Operational Differences

The gap between push callbacks, message queues, and reactive demand shows sharpest when **consumers lag behind producers**.

### 12.1. Synchronous Observer

~~~java
static void publish(String event, java.util.function.Consumer<String> h) {
    h.accept(event);
}
~~~

If a handler takes 200 ms, the producer calling `publish` blocks for 200 ms too. The system **naturally slows via synchronous calls**, unable to decouple speeds. Synchronous buses work fine when handlers are fast and immediate error propagation is desired.

### 12.2. Unbounded Async Queue

~~~text
Producer ----------> Unbounded Queue ---------> Consumer
  1000/s                                         100/s

Backlog +900 messages/s, growing endlessly.
~~~

Offloading an event bus onto an unbounded-queue executor unblocks the producer temporarily, **trading latency and memory stability instead**. Without capacity caps, system stability worsens.

### 12.3. Bounded Queue and Admission Policies

A bounded queue can choose to:

1. **Block the producer** until space opens, if contract allows.
2. **Reject/fail fast** with an error for the caller to handle.
3. **Drop** per policy (e.g., telemetry sampling under overload).
4. **Coalesce** updates into latest state (e.g., UI redraws).
5. **Spill to durable disk/broker** for later work, within its own limits.

No single policy fits all data. **Payments** must never silently drop like a preview frame; **sensor dashboards** can display the latest reading rather than replaying stale ones.

### 12.4. Reactive Demand

In Reactive Streams, Subscribers call **request(n)** to state demand. Protocol-compliant publishers emit no more than requested, letting consumers pace data **over the subscription**.

Still, if a physical hardware sensor emits unthrottled data, an adapter must queue/buffer/drop or apply policy. Backpressure **does not erase physical speed mismatches**.

### 12.5. Order and Liveness With `request`

A Subscriber requesting too few items and forgetting to request more **starves silently** despite remaining data. Requesting **Long.MAX_VALUE** expresses practically unbounded demand; fine if the consumer handles full load, yet forfeits item-by-item pacing.

~~~java
// Sketch inside Subscriber:
// onSubscribe(s) { s.request(1); }
// onNext(item) {
//     handle(item);
//     subscription.request(1);
// }
~~~

If `onNext` launches async work, calling **request(1) immediately after starting the task** does not reflect completed processing. To bound active work strictly, request more **only upon task completion** or use concurrency-bounded operators.

### 12.6. Reactive Streams Do Not Guarantee Durable Delivery

**request(n)** manages demand, **not persistence, transactions, offset commits, or cross-service redelivery**. When bridging a broker to a reactive Publisher, separate:

~~~text
Reactive request(n): how many more signals can the consumer receive?
Broker ack/commit:   which messages have been durably processed?
~~~

Adapters coordinate both, yet they are not equivalent. An item delivered to `onNext` **does not mean its business side effect committed**.

## 13. Reactive Programming and Reactive Systems Are Not the Same

**Reactive** also appears in distributed architecture. A **reactive system** emphasizes **responsive**, **resilient**, **elastic**, and **message-driven** properties. Meanwhile, **reactive programming** emphasizes **signal/data flows and change propagation**; Reactive Streams emphasizes **asynchronous stream processing with non-blocking backpressure**.

| Term | Focus |
| --- | --- |
| Reactive programming | Modeling transformations and reactions to change |
| Reactive Streams | Publisher/Subscriber/demand protocol and stream processing |
| Reactive system | System-wide operational traits: responsive, resilient, elastic, message-driven |
| Event-driven architecture | Components reacting to events; can form part of a reactive system |
| Async programming | When work completes and continuations run |

Using Reactive Streams in a service **does not automatically make it resilient or elastic**. You still need load management, fault isolation, replication, monitoring, provisioning, deployment, and data policies.

Conversely, a resilient message-driven system can be built using actors, queues, Futures, or other tools without requiring Observable/Flux libraries.

## 14. Testing Properly by Layer Instead of Just "It Runs"

### 14.1. Testing the FP Core

~~~java
static long total(long unitCents, int count) {
    return Math.multiplyExact(unitCents, count);
}

if (total(1500L, 3) != 4500L) {
    throw new AssertionError("Wrong total");
}
~~~

Deterministic checks need no threads, networks, or sleeps. For invariants, also test boundaries, invalid inputs, overflow, and empty inputs.

### 14.2. Testing Futures by Completion State

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> source =
    new CompletableFuture<>();

CompletableFuture<Integer> mapped =
    source.thenApply(n -> n * 2);

source.complete(21);

int result = mapped.get(1, TimeUnit.SECONDS);
if (result != 42) {
    throw new AssertionError("Wrong completion");
}
~~~

Whenever possible, **control Future completion directly** instead of sleeping arbitrary durations. Test exceptional completion, caller timeouts, error propagation, and real source cancellation policies.

### 14.3. Testing Event Handlers

An event-driven test uses a fake bus, registers listeners, publishes events, and asserts **payloads, call counts, and expected business side effects**. For brokers, also test **duplicate delivery, out-of-order events, retries, dead-letter queues**, and disconnects. Do not merely count callback invocations when the real goal is verifying database state.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> observed = new ArrayList<>();
Consumer<String> handler = observed::add;
handler.accept("ORDER-1");

if (!observed.equals(
        java.util.Collections.singletonList("ORDER-1"))) {
    throw new AssertionError("Handler error");
}
~~~

Here the handler is called directly to demonstrate tests independent of external systems. Test real bus dispatch mechanics in a separate integration test.

### 14.4. Testing Reactive Streams by Demand

A Publisher/Subscriber test suite should verify:

- **onSubscribe** precedes `onNext` and terminal signals.
- **Never emit `onNext` beyond demand**.
- **Further `request`** permits subsequent items to arrive.
- **cancel** stops/caps further signals per source contract.
- **onError/onComplete are terminal**, with no valid data signals afterward.
- **Resource cleanup** on success, failure, and cancellation.
- **Slow consumers** do not grow memory unboundedly when bounded policies are advertised.

With reactive libraries, use their **test subscribers / virtual time / test schedulers** rather than `Thread.sleep` expecting fixed execution timing.

### 14.5. Bounded Concurrency Testing

Race conditions may miss the first test run. Use **latches/barriers**, repeated runs, static analysis, and monitoring; never turn "no exceptions thrown" into proof of thread safety. Separate:

- **Correct result values** per domain.
- **Correct effect ordering** when required.
- **No lost or duplicated data** under load.
- **Resource cleanup** on errors and cancellation.
- **No deadlock/starvation** on bounded executors.

### 14.6. Define I/O Boundaries So Tests Need No Network

~~~java
import java.util.concurrent.CompletableFuture;

interface ProfileGateway {
    CompletableFuture<String> loadName(String userId);
}

// Deterministic test double:
ProfileGateway fake = id ->
    CompletableFuture.completedFuture("Alice");
~~~

When the core receives gateways via interfaces, **async workflows** can be tested with immediately completed Futures without real HTTP. For event-driven code, pass a fake **EventSink** recording events; for reactive code, use a **test Publisher** controlling demand and signals. Never make business tests wait on real networks when simply testing value transformations.

## 15. Common Confusions and Anti-Patterns

| Misconception | Why Is It Wrong | Accurate Understanding |
| --- | --- | --- |
| "Using lambdas is pure functional programming" | Lambdas can mutate state or do I/O | Inspect inputs/outputs and side effects |
| "Async is parallel execution" | Async models completion timing | Parallelism requires simultaneous execution |
| "Futures are always non-blocking" | `join`/`get` can block | Avoid waiting on event loops or constrained workers |
| "Event listeners always run on another thread" | Dispatchers can be synchronous | Read the dispatch contract |
| "Event-driven means event sourcing" | Event sourcing persists event logs as source of truth | Two distinct concepts |
| "Reactive always creates separate threads" | Schedulers depend on implementation | Execution context changes only via appropriate operators |
| "Reactive always has backpressure" | Not every Observable/signal supports demand | Separate Reactive Streams from generic reactive labels |
| "Flow is an async Stream API" | `Flow.Publisher` uses subscribe/request | Requires adapters, cannot be cast directly |
| "`request(1)` ensures item finished before next request" | `onNext` might merely launch an async task | Request next only upon actual completion |
| "Backpressure prevents overload automatically" | Physical sources can still outpace | Bounded queues/drop/spill/fail/admission policies |
| "Broker ack equals `request(n)`" | One is durable delivery, one is flow demand | Coordinate both; do not equate them |
| "Pure callbacks ensure exactly-once" | I/O can retry or duplicate | Idempotency/transactions/dedup |
| "Timeout already aborted the HTTP request" | Caller deadline may just stop waiting | Cancel/cap resources at source layer |
| "Concurrent collections ensure business ordering" | Per-op safety is not business ordering | Design ordering by keys/versions |
| "A reactive library replaces resilient architecture" | Protocols do not handle failover/deployment | Design systems, load-test, monitor errors |

### 15.1. Never Nest Blocking Waits Inside Callbacks on the Same Bounded Executor

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService single = Executors.newSingleThreadExecutor();

// AVOID: task on single blocks waiting for another task
// that must also run on single.
//
// single.execute(() -> {
//     CompletableFuture<String> nested =
//         CompletableFuture.supplyAsync(() -> "OK", single);
//     System.out.println(nested.join()); // Risk of deadlock/starvation.
// });
~~~

A single worker blocked on `join` cannot run the nested task queued on that same executor until the worker is freed. **Adding Futures does not add execution capacity**. Use non-blocking continuations, separate pools, or redesign the workflow.

### 15.2. Do Not Mask Exceptions With Fake Valid Fallbacks

~~~java
// Requires extreme caution:
// paymentFuture.exceptionally(error -> PaymentStatus.PAID);
~~~

Turning a gateway error into `PAID` falsely confirms an unverified payment. Fallbacks must express **clear domain meaning**: `UNKNOWN`, `RETRYABLE_FAILURE`, or a typed error; never emit a "success" value just to avoid throwing.

### 15.3. Do Not Treat Event Handlers as Invisible Distributed Transactions

~~~text
OrderSaved event
    |
    +--> Email handler (sent)
    +--> Inventory handler (failed)
~~~

Do not assume handlers automatically roll back together. Cross-service consistency requires appropriate transactions, sagas/compensation, or explicit orchestration; never treat event fan-out as an atomic transaction.

### 15.4. Do Not Turn Every UI Change Into a Message Broker

UI state can update via simple reactive signals or event handlers without distributed brokers, retries, or event sourcing. Adding complex messaging infrastructure just because of the word "reactive" makes apps harder to test and operate.

### 15.5. Do Not Over-Trust Library Parallelism Defaults

Operations like `map`, `flatMap`, `subscribe`, and `thenApply` **can carry different scheduling semantics across libraries**. Inferring threads or order from method names alone is risky. Read **execution contracts**, not just fluent chaining examples.

## 16. Practice Exercises

### Exercise 1 — Classify by Design Axis

Given four scenarios:

1. A function taking two `Money` objects and returning a new `Money` without mutating inputs.
2. An API returning `CompletableFuture<User>` for a data fetch.
3. An `OrderPlaced` event sent to multiple handlers.
4. A stock-price source emitting continuously over a subscription with `request(n)`.

Classify each primary model and explain why **one label cannot describe all four scenarios**.

### Exercise 2 — Are Lambdas Pure FP?

~~~java
AtomicInteger count = new AtomicInteger();

Function<Integer, Integer> f = n -> {
    count.incrementAndGet();
    return n * 2;
};
~~~

Is `f` pure? What does `AtomicInteger` solve, and what does it not solve? Rewrite `f` to take `n` and return a value purely.

### Exercise 3 — Does Asynchronous Mean Parallel?

An I/O task is initiated via a Future and completes on a single-threaded event loop. Can it be called asynchronous? Can we conclude computation ran across multiple cores?

### Exercise 4 — thenApply and thenCompose

Given:

~~~java
CompletableFuture<String> loadName(String userId);
CompletableFuture<Integer> loadScore(String name);
~~~

Assume these methods are already declared APIs. Write a pipeline from `userId` to `CompletableFuture<Integer>`. If `thenApply` were used at step two, what would the result type be?

### Exercise 5 — thenCombine

Given two independent Futures **`priceFuture: CompletableFuture<Integer>`** and **`shippingFuture: CompletableFuture<Integer>`**, write the combination summing both integers. Does it guarantee the two source tasks ran on two separate threads?

### Exercise 6 — Futures and Blocking Waits

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> "OK");

String result = future.join();
~~~

Why can this code still block the caller? What changes if a callback is attached via `thenAccept` instead of waiting immediately?

### Exercise 7 — Deadlock on a Single-Worker Executor

A task running on a single-thread executor calls `join` waiting on a second task submitted to **that exact same executor**. Explain why deadlock/starvation can occur and propose a fix.

### Exercise 8 — Event-Driven Yet Synchronous

Write a minimal dispatcher with two `Consumer<String>` listeners; call `publish` and describe processing order. If the first handler throws, what happens to the second in a direct-call design?

### Exercise 9 — Event-Driven vs. Event Sourcing

An app emits `OrderPlaced` after updating `Order` in a current-state table, without storing an event log as source of truth. Is it event-driven? Should it be considered an event-sourced system?

### Exercise 10 — Mutable Event Payloads

A producer emits a `List<String>` onto an async event bus and immediately adds another item to the list. What might a delayed consumer see? Propose a payload design invariant after emission.

### Exercise 11 — Delivery and Exactly-Once

A broker delivers `OrderPaid` twice because the first consumer processed it yet its acknowledgment was lost. Propose how the consumer ensures goods are not shipped twice. Can pure functions alone solve this?

### Exercise 12 — Demand-Based Backpressure

A Subscriber calls `request(3)`, the Publisher emits three valid `onNext` items, and the Subscriber has not requested more. Per Reactive Streams protocol, may the Publisher emit a fourth `onNext`? May it send `onComplete` when the stream has genuinely ended?

### Exercise 13 — Physical Source Faster Than Consumer

A sensor emits 10,000 events/sec; a consumer handles 500. The Subscriber calls `request(1)` each time. Does subscription demand automatically slow the physical sensor? Propose two strategies: one for telemetry and one for payment events.

### Exercise 14 — Flow vs. Stream

Compare **`Stream<T>.map`** and **`Flow.Publisher<T>`** regarding data delivery, one-shot vs. multi-subscription, backpressure, and scheduling. Can `Stream<T>` be cast to `Flow.Publisher<T>` to gain demand?

### Exercise 15 — Determining Threads

~~~java
CompletableFuture<Integer> f =
    CompletableFuture.completedFuture(10)
        .thenApply(n -> n + 1);
~~~

Can we claim the callback always runs on a background thread? To establish an explicit scheduling boundary, which method and parameter should be used?

### Exercise 16 — Errors in Reactive Streams

A Publisher emits 1, 2, then hits invalid data. Describe the valid signal sequence to the Subscriber: `onSubscribe`, `request`, `onNext`, `onError`. May `onNext(3)` follow `onError` on the same subscription?

### Exercise 17 — Real-Time UI Problem

A user drags a slider 1000 times/sec while the screen renders ~60 frames/sec. Would you process every event, keep the latest value, or use an unbounded queue? Explain why coalescing/debounce/throttle fits better than pushing every update through a durable broker.

### Exercise 18 — Logic Purity Inside Reactive Operators

A reactive pipeline maps **`n -> n * 2`**, then writes to a database inside the Subscriber callback. Can the map transform be pure? Is the whole pipeline pure? What error/retry boundaries are needed around DB writes?

### Exercise 19 — Classifying a Hybrid Architecture

A system has components:

~~~text
HTTP request
  -> async load customer
  -> pure price calculation
  -> save order with optimistic locking
  -> publish OrderCreated
  -> broker
  -> reactive stream of notifications with request(n)
  -> subscribers
~~~

Label FP, async, event-driven, and reactive, and identify **two boundaries** needing consistency/error recovery beyond pure logic.

### Exercise 20 — Designing Time-Independent Tests

A `CompletableFuture` workflow loads data, maps it to a domain value, and emits an event. Propose how to construct **completed Futures**, a **fake event sink**, and **result assertions** without `Thread.sleep`. If there is a long-lived subscription, what assertions on cancel/complete should be added?

### Exercise 21 — One Value or a Stream?

API A returns authentication results for **one login attempt**. API B emits **every GPS location update** during a session. Which fits a single-shot Future and which fits a multi-value Publisher/stream? Why?

### Exercise 22 — Reactive Is Not the Answer to Everything

A module summing 20 integers in memory is rewritten using a reactive framework with schedulers and layered Publishers. What costs appear? When is a sequential Stream or loop more reasonable?

## 17. Suggested Answers and Evaluation Criteria

**Exercise 1.** (1) FP because input → output with no mutation; (2) async because a Future represents a deferred result; (3) event-driven because multiple handlers react to an event; (4) reactive stream with demand because multiple values arrive over time with `Subscription.request`. Labels are non-exclusive: processing logic in all four cases can use pure functions.

**Exercise 2.** The lambda is impure because it mutates `counter`, despite returning `n*2`. `AtomicInteger` makes counter updates thread-safe atomically without eliminating state. Fix:

~~~java
java.util.function.Function<Integer, Integer> f = n -> n * 2;
~~~

If business logic needs request counting, place metric recording at a separate observation boundary instead of confusing it with calculation purity.

**Exercise 3.** Yes, asynchronous because the caller does not wait immediately. You cannot conclude CPU parallelism because a single-threaded event loop can interleave multiple tasks during I/O waits. Async describes completion timing; parallel describes simultaneous execution on multiple resources.

**Exercise 4.** Use **thenCompose**:

~~~java
// Assumes Example class with provided methods:
CompletableFuture<Integer> result =
    loadName("U-42").thenCompose(Example::loadScore);
~~~

Using `thenApply` yields:

~~~java
CompletableFuture<CompletableFuture<Integer>> nested =
    loadName("U-42").thenApply(Example::loadScore);
~~~

`thenCompose` flattens one Future layer. In higher-order terms, it binds `T → Future<R>` onto `Future<T>`.

**Exercise 5.** Use:

~~~java
CompletableFuture<Integer> total =
    priceFuture.thenCombine(shippingFuture, Integer::sum);
~~~

`thenCombine` waits for both results to succeed before combining. It does not guarantee the two Futures run on separate threads; they may even already be completed.

**Exercise 6.** The Future may still be pending when `join` runs, blocking the caller. `thenAccept` registers a continuation callback that can run inline if already completed or on the completing thread. To track completion of the whole chain, keep and await the Future returned by `thenAccept` at an appropriate boundary.

**Exercise 7.** The single worker blocks at `join` while the nested task needs that same worker to run: cyclic dependency prevents progress. Avoid `join` via **thenCompose/continuations**, avoid scheduling nested tasks on the occupied executor, or redesign executors and workflows with proper bounds.

**Exercise 8.** Calling two Consumers sequentially in `publish` is **synchronous**. If the first handler throws and the dispatcher does not catch/isolate errors, the loop aborts and the second handler is skipped. Resilient fan-out requires explicit policies for error isolation, continuation, retries, or reporting.

**Exercise 9.** The app can be **event-driven** because it emits `OrderPlaced` to others. It is **not event-sourced** because the current-state Order table remains the source of truth rather than an event log used to rebuild aggregates.

**Exercise 10.** Consumers may observe items added after publish because the mutable List is shared by reference. Take a snapshot:

~~~java
List<String> frozen =
    java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(original)
    );
~~~

Copy **before publishing** and ensure elements inside are immutable or deep-copied if mutable. An unmodifiable view over `original` without copying is insufficient.

**Exercise 11.** Consumers should identify events by `eventId`/`orderId`, using **idempotent operations** or **inbox/deduplication** so redelivery does not ship twice. External side effects require idempotency keys or state-check protocols. Pure functions make shipping decisions repeatable, **not guaranteeing an I/O action happens only once**.

**Exercise 12.** The Publisher must not emit a fourth `onNext` without demand. **onComplete** may be emitted once the Publisher has genuinely finished all data and prior signals per protocol; terminal signals do not consume demand like `onNext`. Never abuse `onComplete` to silently skip promised data.

**Exercise 13.** Demand only paces the **subscription**, not the physical sensor. For telemetry, use latest-value, coalescing, policy-based dropping, or bounded buffers. For payments, use **durable persistence, backpressure/admission control, retries, and idempotency**, never silent drops.

**Exercise 14.** `Stream<T>` is a pipeline traversal/collection interface with terminal operations. `Flow.Publisher<T>` uses subscribe, subscription, `request(n)`, `onNext`, and terminal signals. They cannot be cast because types and contracts differ; an adapter must manage demand, errors, cancellation, and emission timing.

**Exercise 15.** `thenApply` on `completedFuture` can run synchronously at the call site; never assume a background worker. To schedule explicitly on a chosen executor, use **`thenApplyAsync(function, executor)`**. Choosing an executor still does not make callbacks safe with shared mutable state.

**Exercise 16.** A valid sequence is `onSubscribe(s)`, `request(2)`, `onNext(1)`, `onNext(2)`, `onError(error)`. After `onError`, `onNext(3)` is forbidden on the same subscription per contract. Retrying requires a new subscription/pipeline or an explicit retry operator.

**Exercise 17.** UI usually cares about the **latest state** rendered at display refresh rates, so coalesce/throttle/debounce as appropriate: throttle caps rate, debounce waits for pauses, sampling/latest grabs the newest value. Unbounded queues build stale backlogs. Never apply lossy drop policies to critical data like financial transactions.

**Exercise 18.** **`n -> n * 2`** can be pure, yet `onNext` writing to a database introduces side effects making the overall pipeline impure. Define DB write errors, retries/deduplication, acknowledgments, idempotency, and cancellation; never assume exceptions or `onError` roll back committed records.

**Exercise 19.** Async: loading customer / persisting returns Futures. FP: price calculation. Event-driven: `OrderCreated` + broker. Reactive: notification stream + `request(n)`. Hard boundaries are **save order + publish event** (needs outbox/transaction or recovery rules) and **consumer handling redelivered events** (needs idempotency/dedup). Also address I/O timeouts/cancellation and backlog policies.

**Exercise 20.** Inject a fake gateway returning **`CompletableFuture.completedFuture(domainData)`** or test-controlled Futures; a fake event sink recording events into a test-safe list; wait on the final workflow Future with a timeout and assert domain output and emitted events. For subscriptions, assert `request`/demand, `cancel`, `onComplete`/`onError`, and zero post-terminal signals; avoid guessing with `Thread.sleep`.

**Exercise 21.** A login attempt yields **one outcome or error**, suiting a Future/CompletionStage if async. GPS emits a **stream of positions over time**, suiting a Publisher/subscription or multi-event API, especially for backpressure and cancellation. Choose by **cardinality, lifecycle, and load**, not because an API sounds "modern."

**Exercise 22.** Reactive frameworks add intermediate objects, scheduling, subscription management, async stack traces, and test complexity. Summing 20 in-memory integers is clearer, simpler, and easier to measure with a loop or sequential Stream reduction. Reactive fits when **sources/outputs are genuinely streams or need async coordination**, not to over-abstract trivial math.

## 18. Project Decision Process

### Step 1 — Ask About Data Shape

Is the source **an available value**, **one deferred result**, **an event signal**, or **a multi-item stream over time**? For an in-memory transform, skip executors, brokers, and publishers.

### Step 2 — Ask About Timing

Must the caller keep working during I/O waits? Must independent tasks overlap? Are there ordering dependencies or join points? Choose async/parallel by actual traits without conflating the terms.

### Step 3 — Ask About Side Effects

How do we separate **decisions** from **execution**? Are payloads across threads/events immutable? Do callbacks touch globals or clocks? Can retries duplicate effects?

### Step 4 — Ask About Delivery and Backpressure

What if consumers lag behind producers? May we **drop**, must we **durably queue**, or should we **block/reject**? Broker acknowledgments, HTTP retries, and reactive demand are **distinct** mechanisms and do not replace one another.

### Step 5 — Ask About Cancellation and Termination

Who cancels Futures, subscriptions, and listeners? Who shuts down executors/connections? When callers time out, does underlying work keep running or stop? Enforce timeouts and cleanup at every boundary.

### Step 6 — Design Testing and Observability

Test pure functions without I/O, then Future completions, event dispatch/deduplication, reactive demand/errors/cancellation, and integration tests against real networks/brokers/DBs. Measure **latency, throughput, backlog, error rates, contention, and memory** before concluding one model is faster.

## 19. Key Takeaways: Core Differences

| Question | Short Answer |
| --- | --- |
| What does FP solve? | **Computation modeling and side-effect management**, not thread allocation |
| What does async solve? | **Incomplete results and continuations**, not guaranteed parallelism |
| What does event-driven solve? | **Triggering handling from events**, synchronously or via brokers |
| What does reactive solve? | **Streams of signals/values over time**; Reactive Streams adds demand/backpressure |
| Can event-driven and reactive coexist? | Yes: events can feed a Publisher |
| Are lambdas always pure? | No, lambdas can mutate external state or do I/O |
| Are Futures always non-blocking? | No, `join`/`get` can block |
| Is reactive always multithreaded? | No, schedulers/execution depend on implementation |
| Does backpressure guarantee zero data loss in transactions? | No, persistence/ack/overflow policies are still required |
| Can FP help the other three models? | Yes: pure cores and immutable payloads simplify reasoning, retries, and tests |

### Summary as a Design Flow

~~~mermaid
flowchart TD
    A["New requirement"] --> B{"What shape is the data?"}
    B -->|"Already available"| C["Pure function / Stream / loop"]
    B -->|"One deferred result"| D["Future / async"]
    B -->|"Upon an occurrence"| E["Event handler / broker"]
    B -->|"Multiple values over time"| F["Reactive Publisher / subscription"]
    C --> G["Verify purity and immutable data"]
    D --> H["Timeouts, errors, cancellation, executors"]
    E --> I["Delivery, ordering, retries, idempotency"]
    F --> J["Demand, backpressure, lifecycle"]
    G --> K["Testing + monitoring"]
    H --> K
    I --> K
    J --> K
~~~

**Functional programming is not another version of async, event-driven, or reactive.** It primarily expresses **decisions and transformations** in an easily verifiable way. Asynchrony concerns **completion timing**, event-driven concerns **triggering events**, and reactive concerns **data streams and source-consumer relationships over time**. A sound architecture may combine all four, yet must explicitly specify **responsibilities, scheduling, errors, ordering, backpressure, and side effects** rather than relying on labels.

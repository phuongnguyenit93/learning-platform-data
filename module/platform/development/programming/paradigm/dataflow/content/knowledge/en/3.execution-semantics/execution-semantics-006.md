# Eager, Lazy, and Demand-Driven Execution

In **dataflow programming**, the graph specifies which task depends on data from which other task. However, the same graph can be executed using several strategies: **eager**, **lazy/deferred**, or **demand-driven**. The core difference is **what causes a node to begin processing**: input data just became ready, a request to evaluate a result occurred, or a demand signal arrived from the receiver.

Choosing a strategy affects when work is scheduled, result latency, wasted computation, buffer memory, error handling, and *backpressure*. This lesson belongs to the **Execution Semantics** chapter of the `DATAFLOW_PROGRAMMING` module, focusing on how to interpret and apply these strategies on a dependency graph; Java examples use `CompletableFuture`, `Supplier`, `Stream`, and the Reactive Streams protocol to clarify the differences.

## Learning Objectives

After this lesson, you will be able to:

1. Interpret the three strategies on the **same graph** and determine which nodes run at each point in time.
2. Distinguish between **constructing the graph**, **enabling a node**, **evaluating a result**, and **delivering data to a consumer**.
3. Explain the relationship between eager/lazy/demand-driven and **push/pull**, parallelism, and backpressure.
4. Decide when to use eager, lazy, or demand-driven execution, including when a pipeline has unused branches.
5. Spot pitfalls involving side effects, recomputation, caching, cancellation, errors, and data requests in `CompletableFuture`, Java `Stream`, and Reactive Streams.

## 1. One Graph, Three Execution Styles

Consider a pipeline calculating the total amount of an order:

```mermaid
flowchart LR
    O["Order"] --> V["Validate order"]
    V --> S["Compute subtotal"]
    V --> H["Compute shipping fee"]
    S --> J["Join and sum total"]
    H --> J
    J --> K["Invoice result"]
```

Suppose order `ORD-42` is valid, containing two items priced at `120,000` VND and a shipping fee of `15,000` VND. Two independent branches produce `subtotal = 240000` and `shippingFee = 15000`; the join node produces `total = 255000` when **both required inputs** are available.

The graph describes **data dependencies**, but does not state **who triggers computation**, **when the scheduler runs it**, or **whether the user actually requests the invoice**. Those questions belong to execution semantics.

| Strategy | Signal that typically initiates work | Mental model on the graph |
| --- | --- | --- |
| **Eager** | Node inputs are ready and execution conditions permit | Order arrives → validate → compute both branches → join, even if nobody reads the total yet. |
| **Lazy** | Someone actually evaluates the value to retrieve | Invoice formula can be built upfront; required nodes compute only when total is requested. |
| **Demand-driven** | Consumer requests a result or a quantity of data | Invoice requested → required components requested → processed and returned; can continue per request. |

**No strategy is inherently fastest or best by default.** Effectiveness depends on request frequency, computation cost, cacheability, acceptable latency, capacity, and data transport mechanism.

## 2. Four Events Frequently Conflated

Before comparing strategies, separate four distinct events:

| Event | Meaning | Example |
| --- | --- | --- |
| **Graph construction** | Defining nodes and dependency edges | Writing `a.thenCombine(b, ...)` or building a `stream.map(...)` pipeline. |
| **Node enabled/ready** | Satisfying required data or demand conditions | Both `subtotal` and `shippingFee` are present to join. |
| **Node execution/firing** | Runtime starting or completing computation | Running the addition `240000 + 15000`. |
| **Observation/delivery** | Consumer reading the computed value | `future.join()`, `stream.findFirst()`, `onNext(invoice)`. |

A result **may already be computed before the consumer reads it**. A node **may be enabled yet not yet run by the scheduler**. And calling `join()` **may only wait for a task started earlier**, rather than triggering the entire graph at that moment.

In token-based dataflow models, a node can fire upon receiving enough tokens on its input edges. Yet data readiness is **not the only operational condition**: task concurrency caps, full buffers, or scheduler policies can still make the node wait.

## 3. Eager Execution

### How It Works

In eager execution, once a node's data and firing conditions are ready, the runtime can **schedule processing immediately** without waiting for a final consumer to request the result. Data is often pushed from sources through nodes down the graph, though **eager does not mean every API uses a push protocol**.

```mermaid
sequenceDiagram
    participant Src as Source
    participant A as Validate
    participant B as Subtotal
    participant C as Shipping
    participant J as Join Total
    participant U as Consumer
    Src->>A: Order ORD-42
    A->>B: ValidatedOrder
    A->>C: ValidatedOrder
    B->>J: Subtotal 240000
    C->>J: Shipping 15000
    Note over J: Inputs ready, compute 255000
    U->>J: Read total afterward
    J-->>U: 255000 (already available)
```

In this diagram, branches `B` and `C` **can run concurrently** because they are data-independent. Yet eager strategy **does not guarantee parallelism**: if the scheduler has only one worker, tasks may run sequentially on the same thread. Eager describes **when work is triggered**, while concurrency describes **how resources are allocated**.

### Advantages and Limitations

Common advantages:

- **Fast response once ready:** a consumer arriving later can read an already-computed value.
- **Utilizes idle time and parallelism:** independent branches can start as soon as inputs are ready.
- **Suited for continuous arrivals:** event processing, dashboard updates, ingestion pipelines, or real-time alerts.

Aspects to control:

- **Wasted computation:** may compute shipping fees or whole invoices even when nobody views that result.
- **Growing pending data:** a producer faster than the consumer can swell queues/buffers.
- **Early side effects:** database writes or API calls from eager nodes may occur before the consumer observes the result.
- **Early failures:** a stage can fail even if nobody has read the future or subscribed to the related result path.

### Example with `CompletableFuture`

`CompletableFuture.supplyAsync(...)` **submits the task for execution immediately when called** (subject to when the executor has capacity), rather than waiting until `join()`. Stages like `thenCombine` are wired by dependency: when inputs complete normally, the join stage executes per API rules.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class EagerInvoiceDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> subtotal =
                    CompletableFuture.supplyAsync(() -> 2 * 120_000, pool);
            CompletableFuture<Integer> shipping =
                    CompletableFuture.supplyAsync(() -> 15_000, pool);

            CompletableFuture<Integer> total =
                    subtotal.thenCombine(shipping, Integer::sum);

            // By here, the supplyAsync tasks are already submitted to the executor.
            // total may already be complete, or still waiting on both inputs.
            System.out.println(total.join()); // 255000
        } finally {
            pool.shutdown();
        }
    }
}
```

Here `join()` **waits for and reads the result**; it is not a switch waking up `supplyAsync`. Do not rely on log ordering across threads to conclude which branch ran first, since exact timing is decided by the scheduler. `thenCombine` may run on the thread completing one of the involved futures; if you want executor control over the combining stage, consider `thenCombineAsync(..., pool)`.

## 4. Lazy / Deferred Execution

### How It Works

Lazy execution separates **describing a computation** from **evaluating it**. A graph, expression, or operator chain can be constructed upfront; execution happens only when an operation forces the result (*forcing/terminal operation*).

```text
T0: Create description: total := subtotal(order) + shipping(order)
T1: Inspect only order metadata, do not request total
    => Neither subtotal nor shipping needs to run yet.
T2: Request total
    => Compute required inputs, then combine results.
```

For a graph with multiple branches, if only `subtotal` is requested, **the `shipping` branch need not run**, provided it is not forced by another dependency or an already-triggered side effect.

```mermaid
flowchart LR
    O["Order"] --> V["Validate"]
    V --> S["Subtotal"]
    V -.-> H["Shipping (not needed yet)"]
    S --> R["Request subtotal"]
    H -.-> J["Total (not requested)"]
    S -.-> J
```

Solid lines depict the portion being evaluated when the user **asks only for subtotal**. Dashed lines illustrate dependencies that are defined but do not necessarily need to run. This is an **illustration of a lazy graph**, not automatic behavior of every `CompletableFuture` graph.

### Lazy Does Not Automatically Include Caching

Two strategies are usually distinguished:

1. **Call-by-name / recompute on demand:** the expression can be evaluated multiple times if used multiple times.
2. **Call-by-need / compute once and memoize:** after the first evaluation, the value is saved so subsequent requests reuse it.

In real applications, **memoization/caching** can cut duplicate work, yet increases memory usage and introduces data freshness, cache expiration, concurrent access synchronization, cached-error handling, and source-mutation issues. Hence, clarify the exact semantics rather than assuming "lazy always computes exactly once."

### Example with `Supplier` in Java

`Supplier<T>` describes a computation callable later. Unlike `CompletableFuture.supplyAsync`, creating a `Supplier` **does not submit work to an executor**. The example below runs sequentially and shows `get()` is the trigger point:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public class LazyInvoiceDemo {
    public static void main(String[] args) {
        AtomicInteger evaluations = new AtomicInteger();

        Supplier<Integer> subtotal = () -> {
            evaluations.incrementAndGet();
            return 2 * 120_000;
        };
        Supplier<Integer> shipping = () -> 15_000;
        Supplier<Integer> total = () -> subtotal.get() + shipping.get();

        System.out.println(evaluations.get()); // 0: not evaluated yet
        System.out.println(total.get());        // 255000
        System.out.println(evaluations.get()); // 1
        System.out.println(total.get());        // 255000
        System.out.println(evaluations.get()); // 2: recomputed, not auto-cached
    }
}
```

This illustrates **non-memoized lazy execution**. To compute only once, a dedicated wrapper/memoization mechanism is needed, with thread-safety rules when multiple callers exist. The example uses `AtomicInteger` solely to observe evaluation counts; it does **not** turn `Supplier` into a memoized supplier.

### Java Stream: Intermediate Operations Are Lazy

In Java `Stream`, intermediate operations like `map` and `filter` normally **do not traverse the source** upon declaration. A terminal operation like `findFirst`, `count`, or `toList` initiates evaluation. Some terminal operations can **short-circuit**, requesting only enough from the source to produce the result.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class LazyStreamDemo {
    public static void main(String[] args) {
        AtomicInteger visited = new AtomicInteger();

        IntStream pipeline = IntStream.rangeClosed(1, 5)
                .map(x -> {
                    visited.incrementAndGet();
                    return x * x;
                })
                .filter(square -> square > 8);

        System.out.println(visited.get());            // 0
        System.out.println(pipeline.findFirst());      // OptionalInt[9]
        System.out.println(visited.get());            // 3 (sequential stream)
    }
}
```

`findFirst()` only needs to inspect `1`, `2`, `3` to find the first square greater than `8`, so it skips squaring `4` and `5`. The example uses a **sequential** stream and a counter to illustrate; in production code, avoid relying on side effects inside intermediate operations because optimizations and parallel execution can alter call counts. A stream consumed by a terminal operation **cannot be reused** as the same fresh pipeline.

### When Lazy Helps and When Lazy Hurts

Lazy execution is typically beneficial for expensive computations **that may go unused**, pipelines with optional branches, large datasets, and queries fetching only initial results. However, lazy execution has drawbacks:

- **Latency shifts to read time:** the first caller pays the computation cost.
- **Side effects happen late:** if a node logs, calls a service, or creates records, it will not run until evaluation.
- **Easy to recompute** if used multiple times without memoization.
- **Sensitive to source read timing:** if source data mutates before evaluation, results may differ from values expected at construction time.

With functions having side effects, carefully consider recomputation, ordering, and cancellation; lazy designs are clearest when nodes are *pure transformations* or when side effects are explicitly managed.

## 5. Demand-Driven Execution

### Request Direction vs. Data Direction

In demand-driven execution, **the consumer requests output**, after which the system finds or triggers the upstream computations needed to satisfy the request. A request may be for **one value** or **a number of elements**. In pipelines, request signals usually travel **opposite to data direction**:

```mermaid
flowchart LR
    A["Source"] -->|"data →"| B["Transform"]
    B -->|"data →"| C["Consumer"]
    C -.->|"← demand"| B
    B -.->|"← demand"| A
```

For example: the UI requests a quote for order `ORD-42`, the system demands `subtotal(ORD-42)` and `shipping(ORD-42)`, and then combines them into `total(ORD-42)`. If the UI does not ask, upstream calculations need not trigger; if the UI only wants `subtotal`, the system can omit `shipping` depending on the model.

For **multi-element** streams, demand can also carry a **quantity**: the consumer asks for at most `n` items before continuing. This underpins demand-based backpressure in Reactive Streams.

### Example Timeline with Bounded Demand

```text
Consumer: subscribe
Consumer: request(2)
Publisher: onNext(item-1)
Publisher: onNext(item-2)
          [do not deliver more onNext without additional demand]
Consumer: request(1)
Publisher: onNext(item-3)
Publisher: onComplete()    // when source is exhausted, per protocol
```

This **illustrates one valid progression**, not a promise that the publisher emits data instantaneously after `request`. `request(n)` increases demand for up to `n` corresponding `onNext` signals; it does not force the producer to deliver all `n` items if the source has none yet or has already terminated. Sending `onError` and `onComplete` is governed separately; they are not ordinary data tokens.

### Reactive Streams / Java `Flow`

In `java.util.concurrent.Flow`, the main roles are:

| Component | Responsibility |
| --- | --- |
| `Publisher<T>` | Emits elements of type `T` to subscribers per protocol. |
| `Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, `onComplete`. |
| `Subscription` | Links subscriber and publisher; accepts `request(n)` for demand, `cancel()` to cancel. |
| `Processor<T,R>` | Both input subscriber and output publisher; transforms stream and propagates demand upstream. |

A subscriber that prints only the first three elements can be illustrated as follows:

```java
import java.util.concurrent.Flow;

public class TakeThreeSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Flow.Subscription s) {
        this.subscription = s;
        s.request(1); // Initially need only one element.
    }

    @Override
    public void onNext(Integer item) {
        System.out.println(item);
        received++;
        if (received == 3) {
            subscription.cancel(); // Three elements received.
        } else {
            subscription.request(1); // Only ask for more once done.
        }
    }

    @Override public void onError(Throwable error) {
        error.printStackTrace();
    }

    @Override public void onComplete() {
        System.out.println("Source completed");
    }
}
```

This is a **subscriber definition**, not a standalone program creating a publisher to run. With a protocol-compliant publisher, the subscriber requests and receives at most three `onNext` signals and then cancels the subscription. If the source ends early on its own, the subscriber may receive fewer than three elements and get `onComplete`. If an error occurs, `onError` terminates the stream; once `cancel` is called, do not assume `onComplete` will follow. Production implementations must also consider exceptions inside callbacks and subscriber resource cleanup.

**An important distinction:** `request(n)` bounds **the number of elements delivered to the subscriber per demand**. It **does not automatically guarantee** the producer computes exactly `n` elements or the entire pipeline uses bounded memory. There may be *prefetching*, internal buffers, pre-generated upstream data, or a *hot source* continuously emitting events. Actual backpressure depends on how each operator propagates and regulates demand.

### Are Demand-Driven and Lazy the Same?

The two concepts overlap yet are distinct:

- **Lazy** emphasizes computation **deferred until evaluation is needed**. A `Supplier.get()` can force evaluation of an entire expression once; on its own, it does not represent a demand-allocation or backpressure protocol.
- **Demand-driven** emphasizes **consumer requests steering** production/delivery of results. A publisher may wait for `request`, yet internally prepare data ahead of time or have eager upstream parts.
- A system can **combine** both: build pipelines lazily, subscribe when needed, and then apply batched demand; conversely, part of upstream can be eager while downstream regulates delivery via demand.

## 6. Comparing on a Single Scenario

Suppose a system has nodes `Parse` (10 ms), `Subtotal` (20 ms), `Shipping` (300 ms), and `Join` (5 ms), ignoring other overhead. The UI offers two actions: **view subtotal** and **view total**.

| Scenario | Eager | Lazy | Demand-driven |
| --- | --- | --- | --- |
| Order just arrived, nobody asked for results yet | May start computing both `Subtotal` and `Shipping` | May only store the job description | May emit no upstream requests until consumer demand arrives |
| UI asks only for subtotal | Value may already be ready; `Shipping` may also have run | Only needs `Parse → Subtotal` | Requests along subtotal branch and receives needed data |
| UI asks for total | If branches already finished, `Join` is fast | Begins evaluating needed branches when asked | Propagates demand to both branches, then joins results |
| Data arrives faster than consumption capacity | Needs queue/rate bounds or higher capacity | On-demand work can cut wasted work, yet does not solve every buffer | Can use demand protocol to regulate data delivery |
| Nobody needs the result | May already have spent CPU/I/O | May have spent zero computation cost | May trigger no demand-dependent work |

These timings simply illustrate trade-offs. If `Subtotal` and `Shipping` run in parallel after `Parse`, the path to `Join` has length approximately:

\[
T_{total} \approx T_{parse} + \max(T_{subtotal}, T_{shipping}) + T_{join}
\]

Under these assumptions, that is `10 + max(20, 300) + 5 = 315 ms` **from processing start**, excluding scheduling or network transit. If only one thread exists and both branches run sequentially, total time can be longer. If eager execution finishes everything before the UI asks, **latency from UI request to response** can be very low, at the expense of precomputing upfront. Lazy/demand-driven saves resources on unused branches while shifting part of the cost onto the first request.

## 7. Push, Pull, Eager, Lazy: Distinct Design Axes

In documentation or pipeline design, several terms are often treated like synonyms. They can be separated into independent **axes**:

| Axis | Question | Example |
| --- | --- | --- |
| **Eager ↔ lazy** | Does computation start early on ready data or wait until evaluation is needed? | `supplyAsync` submits early; `Supplier` runs on `get`. |
| **Push ↔ pull** | Does producer proactively send or consumer actively fetch/request data? | Event callback; `Iterator.next()` fetches next element. |
| **Bounded ↔ unbounded** | Does the stream have finite known elements or potentially continue forever? | CSV records; sensor event stream. |
| **Synchronous ↔ asynchronous** | Must caller wait for completion or receive completion later? | Ordinary function; `CompletableFuture`. |
| **Sequential ↔ concurrent** | Can processing runs occur simultaneously? | One worker; multiple workers on an executor. |

For instance, `Iterator` typically **pulls** one element when `next()` is called. A Java `Stream` constructs its pipeline lazily and executes upon a terminal operation; the pipeline can short-circuit without traversing the entire source. A Reactive Streams pipeline uses `request(n)` to manage demand, yet a publisher can have buffers, hot sources, and eager upstream stages. `CompletableFuture` is generally **eager in submitting/propagating tasks as dependencies become ready**, while still exposing an async API to read future results.

## 8. Implications for Scheduling, Tokens, and Backpressure

### Firing Conditions Differ from Scheduling Decisions

In token-based dataflow, an actor can be *enabled* when required tokens are available. With eager execution, the scheduler usually treats this as an opportunity to run. With lazy or demand-driven execution, the runtime may also require **a target result or downstream demand**. In systems with bounded channels, an actor might also have to wait for **output edge capacity**.

```text
Are input tokens sufficient?
        |
        v
Can compute per actor rules? -------- no -------> Wait for data/conditions
        |
       yes
        v
Is required goal or demand present? -- no ------> May defer
        |
       yes, or eager system does not require this
        v
Scheduler and resources ready? ------- no ------> Queue/wait
        |
       yes
        v
  Execute node, update state, and emit results
```

This diagram is a **reasoning framework**, not a mandatory algorithm for every framework. Some runtimes use pure push; some use pull; some spawn dynamic tasks or fuse multiple stages before running. In graphs with feedback cycles, initial seed tokens and scheduling strategies also affect liveness.

### Backpressure Is Not Just Laziness

Suppose a source emits `200 item/s`, while downstream sustains `150 item/s`. If input is unthrottled and buffers are unbounded, backlog grows roughly by:

\[
\Delta q = (200 - 150) \times 60 = 3000\ \text{items in 60 seconds}
\]

Options include bounding queues, slowing producers, using `request(n)`/demand, scaling consumer capacity, or defining explicit drop, retry, or persistence policies. **Laziness** avoids creating data nobody asked for yet, but if the consumer continuously requests faster than processing capacity, the system still risks backlog buildup or overload. **Demand-driven** execution provides a lever to regulate, though you must check whether demand propagates end-to-end or breaks at an intermediate buffer/prefetch.

### Firings and Item Counts Are Not Necessarily One-to-One

In Synchronous Dataflow, one firing can consume two tokens and emit one token; in streaming, `filter` can consume one item and emit none, while `flatMap` can emit many items. Thus, `request(5)`, five `onNext` signals, and five firings **do not necessarily correspond one-to-one**. Clearly specify:

- What is the node's **enabled condition**?
- How many data units does each run **consume and emit**?
- Is demand counted in **elements, batches, or completed results**?
- Who holds **waiting tokens**, what are capacity limits, and what is the delivery order?

## 9. Side Effects, Errors, Cancellation, and Caching

### Side Effects Can Happen at Different Times

Consider a node `chargeCreditCard(order)`. If eager, it may run as soon as order data is valid; if lazy, it may run only when the result is forced; if a lazy expression is called twice without caching, the charge could happen **twice**. This makes placing side effects inside re-evaluatable expressions hazardous.

Safer designs use **explicit execution boundaries** for external operations, retry rules, and business-appropriate idempotency. Memoization can curb recomputation within a single instance, yet **does not replace once-only processing guarantees** across crashes, restarts, or distributed retries.

### When Do Errors Surface?

| Strategy | When errors can occur | How observed |
| --- | --- | --- |
| Eager with futures | Task may have failed before caller calls `join()` | Future holds exceptional completion; `join()` can throw `CompletionException`. |
| Lazy with suppliers | When supplier is called to evaluate | Error can be thrown directly inside `get()`. |
| Reactive Streams | While pipeline is emitting/transforming data | Error is typically delivered via `onError` of the relevant subscription. |

Do not conclude from "haven't read the result yet" that "no error or side effect has occurred." That depends on the strategy and API.

### Cancellation Does Not Always Reverse Work

Cancelling a `Subscription` signals that no more data is needed on that subscription; it does not automatically roll back side effects that already happened. `CompletableFuture.cancel(...)` marks the future cancelled per API rules, yet **does not guarantee halting a running thread**. Lazy helps if work hasn't started yet, but once computation is running, concrete cancellation/resource mechanisms are still needed.

### Caching Affects Results and Data Freshness

Caching saves results so later consumers avoid recomputing, especially when multiple branches share an expensive input. However, caching results derived from changing data can return stale values. If implemented, specify:

- **cache key** (`orderId`, input version, query parameters);
- **time-to-live** or cache invalidation rules;
- whether to cache **errors** or only successes;
- if multiple consumers request concurrently, whether **requests coalesce into one computation**;
- who is responsible for freeing cached data/buffers.

In a dataflow graph, **sharing one logical node** does not automatically ensure a result is computed and cached once for every consumer; that depends on the execution model, cache policy, and graph lifetime.

## 10. Guide to Choosing a Strategy

You do not have to pick just **one** strategy for the whole system. In practice, execution styles are often combined across different graph segments.

| Problem | Often sensible approach | Condition to conclude |
| --- | --- | --- |
| Continuous logs, early error detection | Eager/event-driven for detection stages | Need traffic throttling, resource limits, and error handling. |
| Rarely opened dashboard, CPU-heavy queries | Lazy or on-demand execution | First-open wait time is acceptable; cache if appropriate. |
| Multi-item stream, slow consumer | Demand-driven with backpressure | Demand protocol must be honored across critical stages. |
| Background pre-computation to cut API latency | Eager or precompute with cache | Precompute cost is acceptable; data stays fresh enough. |
| Branching pipeline, user picks only one branch | Per-branch lazy / prune unused branches | No side effects depend on skipped branch; graph supports avoiding evaluation. |
| Single result with two independent async dependencies | `CompletableFuture` with explicit dependencies | Control executors, timeouts, errors, and cancellation. |

When designing, answer questions in order: **which results are truly needed**, **target latency**, **cost of unused branches**, **how fast sources can emit**, **who bounds buffers**, and **whether side effects are repeatable**. These questions usually yield clearer choices than merely looking at API names.

## 11. Self-Check Exercises

**Exercise 1 — Task initiation:** Is the following snippet truly lazy?

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> expensiveCompute());
// ... after a while ...
int result = future.join();
```

**Answer:** **Not lazy in the sense of deferring launch until `join()`.** `supplyAsync` submits the task immediately when called; `join()` waits for and reads the computed or in-progress result. To defer launch, use a `Supplier` so the future is created/submitted only when actually requested.

**Exercise 2 — Skipping branches:** A graph has `Validate → Subtotal`, `Validate → Shipping`, and both feed into `Total`. The UI asks only for `Subtotal`. In a lazy pipeline, which branches may skip running?

**Answer:** Branches **`Shipping` and `Total`** can be skipped because they are not needed for `Subtotal`. This assumes branches have not been triggered independently and carry no mandatory side effects.

**Exercise 3 — Demand:** A consumer calls `request(3)`. Is the publisher forced to emit exactly three items immediately?

**Answer:** **No.** It is a notification of demand for up to three `onNext` signals against unfulfilled demand. The publisher might not have items yet or the source might terminate early. While sending items, the publisher must obey remaining demand and protocol signaling rules.

**Exercise 4 — Caching:** A `Supplier<Integer>` computes a subtotal and is used twice for two fields on screen. Is the computation guaranteed to execute only once?

**Answer:** **No.** `Supplier.get()` can re-execute each time; you must apply memoization or share a computed result if you want single execution. When caching, consider refresh timing and concurrency safety.

**Exercise 5 — Backpressure:** A source emits 200 items/second, downstream handles 150 items/second; the pipeline is built lazily. Is that sufficient basis to conclude it will not overload?

**Answer:** **Not sufficient.** Laziness at construction does not guarantee rate throttling once the pipeline is activated. You must examine demand policies, queue/buffer capacities, source-throttling capability, and concurrency bounds.

## Key Takeaways

- **Eager:** when data and conditions allow, can proactively run even before anyone reads the result.
- **Lazy:** describes computation upfront and evaluates only when forced; **laziness does not automatically guarantee memoization**.
- **Demand-driven:** consumer signals demand and the system computes/delivers data to satisfy it; in streaming, demand can be measured in element counts.
- **Push/pull, sync/async, and sequential/concurrent** are distinct dimensions; do not infer them merely from the words eager or lazy.
- **Backpressure, caching, side effects, error handling, and cancellation** require explicit contracts. Picking the right firing time is only one part of reliable dataflow runtime design.

When looking at a dataflow graph, always ask **which nodes already have data**, **who requests the result**, **who decides when to run**, and **what happens if data arrives faster than it can be processed**. Those four questions help analyze execution semantics when scaling from a simple pipeline to `CompletableFuture`, Reactive Streams, or distributed processing.

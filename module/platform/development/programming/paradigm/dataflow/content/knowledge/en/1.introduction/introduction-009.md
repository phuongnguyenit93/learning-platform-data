# Learning Roadmap from Computation Model to Real-World Programs

## 1. Destination of the Roadmap

**Dataflow Programming** describes a program in terms of **computations** and the **data dependencies** between them. A computation can execute once its required inputs are ready; independent computations have the opportunity to run concurrently. That allows us to progress from a graph-based mathematical model to asynchronous processing pipelines, continuous data streams, and distributed systems.

This is an introductory roadmap for learners who already know variables, functions, data types, and how to write sequential programs. The goal is not memorizing a library, but learning to **turn business requirements into a dependency graph that can be executed, verified, and operated**. Within this module, learners will progressively design pipelines, compose branches, schedule execution, regulate rates with backpressure, organize distributed processing, and implement solutions with Java `CompletableFuture` or the Reactive Streams protocol.

After this lesson, you should be able to answer:

1. Which data triggers a task, and which task is waiting on another?
2. Which branches can run in parallel, and which need result synchronization?
3. When load increases, how does the system bound in-flight work and queued data?
4. When a branch fails, slows down, is canceled, or is retried, does the final result remain correct?
5. What must be observed and tested before considering a pipeline reliable enough to deploy?

## 2. Starting from a Unified Problem

Suppose a quotation service receives a purchase request, needs to validate data, fetch customer tier, product price, and inventory; then calculate the amount and save the quote.

A sequential implementation is easy to understand yet can waste I/O wait time:

```text
validate(request)
customer = loadCustomer(request.customerId)
price    = loadPrice(request.sku)
stock    = loadStock(request.sku)
quote    = calculate(request, customer, price, stock)
receipt  = saveQuote(quote)
```

After `validate`, the three calls `loadCustomer`, `loadPrice`, and `loadStock` do not depend on one another. A dataflow model expresses that fact explicitly:

```mermaid
flowchart TD
    A[Request] --> B[Validate]
    B --> C[Load customer]
    B --> D[Load price]
    B --> E[Load stock]
    C --> F[Join / Calculate quote]
    D --> F
    E --> F
    F --> G[Persist quote]
    G --> H[Receipt]
```

In this graph, `Validate` is the input validation gate; the three data-loading branches can run concurrently; `Join / Calculate quote` runs only once **all** required data is available; `Persist quote` must wait for the calculation result. If inventory is insufficient, the quote calculation fails and must not proceed to persistence. That is a **correctness constraint** expressed by dependency edges, not merely a speedup trick.

Throughout this roadmap, we use two types of problems:

| Problem | Characteristics | Appropriate thinking tools |
|---|---|---|
| Processing a single quote request | Has start/end points; finite data per run | Dependency graph, DAG, `CompletableFuture` |
| Ingesting and processing an order event stream | Source can emit continuously; emission and processing rates differ | Publisher–Subscriber, backpressure, state/windowing, distributed processing |

**Note:** not every dataflow program is a DAG. A single computation without feedback loops is commonly described as a **directed acyclic graph** (DAG). Long-lived streaming systems may include state, feedback loops, and iteration; in those cases, triggering conditions, buffer limits, and termination conditions must be modeled explicitly.

## 3. Layer 1 — Understand the Computation Model Before Picking an API

### 3.1. Nodes, Edges, Data, and Readiness Conditions

Denote a graph as `G = (V, E)`, where:

- `V`: set of processing nodes, such as `Load price` or `Calculate quote`.
- `E`: set of edges carrying data or expressing dependencies from upstream to downstream nodes.
- `Dep(v)`: set of mandatory inputs for node `v` to be triggered.

For an *all-of* task, node `v` triggers only when **all** inputs in `Dep(v)` are ready. An *any-of* task or branch-selection operator follows different rules; never assume every node waits for every incoming edge. When reading a multi-branch graph, ask: "Does this node need all results, the first result, or only results matching a condition?"

Important distinctions:

| Concept | Question to answer | Example |
|---|---|---|
| Data dependency | Which values does a task need to compute correctly? | `calculate` needs `price` and `stock` |
| Control dependency | Which branch is allowed to run after which condition? | Do not call persist quote if validation fails |
| Resource constraint | How many tasks execute concurrently? | At most 16 concurrent calls to pricing service |
| Ordering constraint | Must any operations complete in sequence? | Write transaction record before emitting event referencing that record |

**A dependency edge is not synonymous with a byte stream over the network.** An edge may be implemented as an in-memory value, a `Future`, a message queue, or persisted data. The graph describes **what must happen before what**; the runtime decides **where and when** work actually executes.

### 3.2. Three Foundational Graph Compositions

```text
Sequential (chain):      A ──> B ──> C
Branching (fan-out):           ┌──> B
                         A ──┤
                               └──> C
Merging (fan-in):        B ──┐
                             ├──> D
                         C ──┘
```

- **Chain** when B must use A's output; if B in turn returns an asynchronous task, flatten that relationship to manage errors and completion properly.
- **Fan-out** when the same input result feeds multiple independent computations; consider immutable data sharing, copying, and bounding branch count.
- **Fan-in** when multiple results must be combined; define wait conditions, failed-branch handling, and how to return a result if one branch never finishes.

**First exercise:** redraw the quotation pipeline on paper or in Mermaid. Label the data type on each edge, pick an independent branch, and point out the fan-in node. Then simulate `Load stock` returning an error and state which steps are not allowed to proceed.

## 4. Layer 2 — Turn the Graph into an Asynchronous Pipeline

In Java, `CompletableFuture<T>` represents a computation that will complete with a value `T` or an error. It fits finite graphs for **a single request execution**. Key operators:

| API | Dataflow relationship | Usage example |
|---|---|---|
| `thenApply(fn)` | Synchronous transform once one result arrives | Normalize request, fast calculation |
| `thenCompose(fn)` | Sequential composition when `fn` returns another `CompletionStage` | Call persistence API only after quote is ready |
| `thenCombine(other, fn)` | Combine two branches into one result | Join customer and price |
| `allOf(a, b, ...)` | Wait for all branches to complete | Aggregate results of multiple calls |
| `anyOf(a, b, ...)` | Complete with whichever branch finishes first (success or error) | Race results with clear handling rules |
| `exceptionally` / `handle` | Convert error into fallback value or new result branch | Return fallback quote when policy allows |
| `whenComplete` | Observe result/error without altering success value | Logging, metrics |

`thenApply` does not create a new thread automatically. The next computation may run on the thread that completed the previous task; `*Async` variants use a specified executor or the default executor. Therefore, for blocking I/O, manage **executors and waiting resources**; for very lightweight transforms, do not push every node onto a separate thread.

### 4.1. Complete Java Program: A Quotation Graph

The example below uses Java 17 or higher (due to `record`) and depends only on the JDK. Data-lookup functions are *fake services* returning fixed values to keep focus on dependencies; in real use, replace them with clients having timeouts and connection limits.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DataflowQuoteDemo {
    record Request(String orderId, String customerId, String sku, int quantity) {}
    record Customer(String id, int discountPercent) {}
    record PricedOrder(Request request, Customer customer, long unitPrice) {}
    record Quote(String orderId, long total) {}
    record Receipt(String orderId, long chargedAmount) {}

    static Request validate(Request request) {
        if (request.quantity() <= 0 || request.orderId().isBlank()
                || request.customerId().isBlank() || request.sku().isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        return request;
    }

    static Customer loadCustomer(String customerId) {
        return new Customer(customerId, 10);
    }

    static long loadPrice(String sku) {
        return 120_000L;
    }

    static int loadStock(String sku) {
        return 5;
    }

    static Quote calculate(PricedOrder order, int available) {
        int quantity = order.request().quantity();
        if (quantity > available) {
            throw new IllegalStateException("Insufficient stock");
        }
        long gross = Math.multiplyExact(order.unitPrice(), quantity);
        long net = gross * (100 - order.customer().discountPercent()) / 100;
        return new Quote(order.request().orderId(), net);
    }

    static Receipt save(Quote quote) {
        // Demo: replace with a save operation using an idempotency key in production.
        return new Receipt(quote.orderId(), quote.total());
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(4);
        try {
            Request input = new Request("ORDER-42", "CUST-7", "SKU-9", 2);

            CompletableFuture<Receipt> pipeline =
                CompletableFuture.completedFuture(input)
                    .thenApply(DataflowQuoteDemo::validate)
                    .thenCompose(request -> {
                        // Fan-out: three branches depend only on validated request.
                        CompletableFuture<Customer> customer =
                            CompletableFuture.supplyAsync(
                                () -> loadCustomer(request.customerId()), ioPool);
                        CompletableFuture<Long> price =
                            CompletableFuture.supplyAsync(
                                () -> loadPrice(request.sku()), ioPool);
                        CompletableFuture<Integer> stock =
                            CompletableFuture.supplyAsync(
                                () -> loadStock(request.sku()), ioPool);

                        // Fan-in: compute quote only after all three results arrive.
                        return customer
                            .thenCombine(price,
                                (c, p) -> new PricedOrder(request, c, p))
                            .thenCombine(stock, DataflowQuoteDemo::calculate);
                    })
                    // Chain: persist only after quote calculation succeeds.
                    .thenCompose(quote -> CompletableFuture.supplyAsync(
                        () -> save(quote), ioPool))
                    .orTimeout(5, TimeUnit.SECONDS);

            Receipt result = pipeline.join();
            System.out.println(result);
            // Receipt[orderId=ORDER-42, chargedAmount=216000]
        } finally {
            ioPool.shutdown();
        }
    }
}
```

Name the file `DataflowQuoteDemo.java`, run `javac DataflowQuoteDemo.java`, then `java DataflowQuoteDemo`. The dataflow is:

```text
Request(validated)
       ├─ CompletableFuture<Customer> ─┐
       ├─ CompletableFuture<Long> ──────┼─> Quote ─> Receipt
       └─ CompletableFuture<Integer> ──┘
```

**Read the code by dependency edges, not line order:** the three `supplyAsync` calls are created inside the same callback and can progress concurrently; `thenCombine` waits for values to merge branches; `thenCompose` indicates the next step is also asynchronous. `join()` appears only at **the caller boundary** in `main`; inserting `join()` between branches can accidentally serialize the pipeline or block worker threads.

The example above is intentionally simple. `orTimeout` completes the future with a timeout error but **does not guarantee stopping** running I/O tasks; managing HTTP/database client timeouts, closing resources, cancellation mechanisms, and request-wide deadlines remain necessary for production. Also, `save` has side effects: if a real system retries automatically, you must ensure **idempotency** by request ID to avoid duplicate writes.

### 4.2. Upgrade Practice Exercises

1. Change `loadStock` to return `1` and observe `IllegalStateException` propagating to `pipeline.join()`. Verify that `save` did not run.
2. Add per-branch timing (`System.nanoTime()`) and attach `orderId` to logs; artificially slow one branch in a test harness to observe the critical path.
3. Extract the three data-loading functions into interfaces so you can test with mock values and failures without network dependencies.
4. Add a fallback policy **only** for data permitted to be missing; never turn an inventory failure into a fake valid quote.
5. Move `join()` into the `customer` branch and compare the execution diagram; explain why that is poor design for asynchronous composition.

## 5. Layer 3 — Learn Scheduling, Parallelism, and Resource Limits

A DAG specifies **which tasks can run**, while the scheduler and executor decide **how many tasks actually run simultaneously**. Distinguish three counts: ready tasks (*ready*), currently executing tasks (*running*), and tasks waiting in a queue (*queued*).

- **Concurrency:** multiple tasks making interleaved progress; not necessarily using CPU at the exact same instant.
- **Parallelism:** multiple tasks executing simultaneously on different cores/workers.
- **Asynchrony:** the caller does not block while waiting for a result; an async API may still use blocking I/O threads underneath.

For a graph, let `W` be total execution work across tasks, `S` be the duration along the **longest dependency path** (*critical path/span*), and `P` be the ideal worker count. Completion time has an approximate lower bound:

\[
T_P \geq \max(W/P,\; S)
\]

This is a mental model, not a speed promise: network latency, lock contention, data transfer cost, load skew, and downstream system limits can make real execution take much longer. Adding workers will not help if every branch waits on the same slow database.

When designing a scheduler, consider:

| Question | Risk if ignored | Mitigation |
| --- | --- | --- |
| How many concurrent I/O calls? | Overloading connection pools or target APIs | Bound concurrency per downstream resource |
| Maximum queue size? | Rising RAM and latency, possible OOM | Bounded queue, reject, or throttle source |
| What if one branch blocks for long? | Ties up workers, stalling remaining work | Timeouts, proper thread pools, truly async APIs |
| Are there priority tasks? | Long tasks monopolize workers | Separate pools, quotas, or clear scheduling policies |
| Is fan-out bounded? | One request spawns thousands of tasks at once | Batching, semaphores, branch limits |

**Milestone achieved:** when looking at a pipeline, you can point out the critical path, where parallelism can increase, and where concurrency must be bounded. This bridges logical diagrams to real operations.

## 6. Layer 4 — From a Single Computation to Continuous Data Streams

One `CompletableFuture` typically represents **one final result**; an event stream can produce an unbounded number of items. When a producer emits 10,000 items/second while a consumer processes only 1,000 items/second, pending items grow without throttling. Therefore, the next step of the roadmap is **Reactive Streams and backpressure**.

In the Publisher–Subscriber model:

```mermaid
flowchart LR
    A[Publisher] -- onSubscribe --> B[Subscriber]
    B -- request(n) --> A
    A -- onNext(item), up to requested demand --> B
    A -- onComplete / onError --> B
```

Here `request(n)` is the subscriber's **demand signal**. A Publisher must honor the requested item count per the Reactive Streams contract; when demand is 0, a protocol-compliant publisher must stop emitting `onNext` to that subscriber. Distinguish **backpressure at the subscriber interface** from whether the upstream data source can actually slow down: data from sockets, queues, or external services may keep arriving, requiring bounded buffers or overload policies.

Java provides compatible interfaces in `java.util.concurrent.Flow`: `Publisher`, `Subscriber`, `Subscription`, and `Processor`. The self-contained example below illustrates a subscriber requesting one item at a time:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class DemandDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher = new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    s.request(1); // Request only one initial item.
                }

                @Override
                public void onNext(Integer item) {
                    System.out.println("Received: " + item);
                    subscription.request(1); // Request the next only after finishing.
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Completed");
                    finished.countDown();
                }
            });

            for (int i = 1; i <= 5; i++) {
                publisher.submit(i);
            }
        } // close() emits completion signal after submitted items.

        finished.await(); // Wait for subscriber to receive completion signal.
    }
}
```

`SubmissionPublisher` is a demonstration tool in the JDK: it has an internal buffer, dispatches work to an executor, and `submit` can block when the buffer is full. The snippet demonstrates **subscriber demand**, not that the whole application already throttles external sources. In real applications, decide buffer sizes, publisher/subscriber limits, and what happens when downstream stays slow for extended periods.

### 6.1. Options When Rates Are Imbalanced

| Strategy | Best suited when | Trade-off |
|---|---|---|
| Throttle source / propagate demand | Source can slow down | May affect upstream latency and throughput |
| Bounded buffer | Short bursts of load | Absorbs spikes only within memory limits |
| Batching or concurrency limits | Per-item overhead is high | Adds batching delay or queue wait time |
| Drop / latest / sampling | Business allows dropping data, such as non-critical telemetry | Information loss; unsuitable for financial transactions |
| Retries with backoff | Transient errors, source and sink tolerate retries | Increases traffic and requires duplicate protection |

When designing a stream, always define **ordering** (per source, per key, or best-effort), **processing semantics** (*at-most-once*, *at-least-once*...), termination rules, and error reporting. Backpressure manages rates; it does not by itself solve data loss, duplicates, or transactional integrity.

## 7. Layer 5 — Error Handling, Cancellation, Retries, and State

A clean graph lacking error paths is not yet a complete program. Each dependency edge should have an explicit contract for **values**, **errors**, **deadlines**, and **cancellation**.

| Situation | Decision required | Quotation example |
|---|---|---|
| Validation fails | Stop downstream branches, return input error | Invalid purchase quantity |
| Required data branch fails | Fail fast or return approved fallback | Cannot read stock: do not save quote |
| One branch exceeds deadline | Per-call timeouts and overall deadline | Pricing API slower than service limit |
| User cancels request | Try to release work, avoid new side effects | Do not proceed to save if write hasn't started |
| Retry after network error | Backoff, jitter, error classification, max attempts | Price read can retry; write needs idempotency |
| Data written but response lost | Verify via idempotency key / durable state | Prevent recording quote twice |

Practical guidelines:

- **Do not swallow errors** by substituting meaningless defaults. For example, `stock = 0` can cause wrong business decisions when the truth is "unable to read stock."
- **Do not retry infinitely.** Concurrent retries across layers can amplify load against a struggling dependency.
- **Cancellation does not always interrupt I/O.** You need cancellation contracts at each client or resource-closing mechanisms, not just setting state on a `Future`.
- **Separate pure computations from side effects.** Pure computations are easier to rerun; writing databases, sending emails, or emitting events requires idempotency keys, transactions, or outbox patterns as needed.
- **Stream state** (such as total orders in 5 minutes) requires specifying keys, time windows, state expiration, and late-event behavior.

**Exercise:** extend the pipeline to a `QuoteResult` carrying statuses `SUCCESS`, `VALIDATION_FAILED`, `STOCK_UNAVAILABLE`, `TIMEOUT`, and `DEPENDENCY_FAILED`. Define clear mapping rules between technical and business errors; write tests proving no error branch ever executes `save`.

## 8. Layer 6 — From Single Process to Distributed Dataflow

When tasks span multiple processes or machines, dataflow edges can become network messages. We must address things in-memory models often hide: serialization, network latency, disconnects, duplicates, partitioning, durable state, and load distribution.

```mermaid
flowchart LR
    A[Event source] --> B[Partition by orderId]
    B --> C[Worker group]
    C --> D[(State / Store)]
    C --> E[Result topic]
    C --> F[Dead-letter / Retry policy]
```

A distributed learning path can follow these questions:

1. **Which key to partition by?** `orderId` groups events for the same order onto one processing path; handle *hot keys* and partition-count changes.
2. **Who owns state?** Does the worker keep it in RAM, write to a state store, or update a database? When a worker crashes, where does recovery resume from?
3. **When is processing acknowledged?** Acknowledging before writing risks data loss; acknowledging after writing risks duplicates on reprocessing. Design idempotency or transactional mechanisms accordingly.
4. **What do time windows mean?** Event occurrence time (*event time*) differs from system arrival time (*processing time*); late data can change aggregate metrics.
5. **How does a bottleneck on one worker propagate?** Locate queues, buffers, backpressure points, consumer limits, and load rebalancing behavior.

Do not equate "exactly once" with zero duplicates across every connected system. Exactly-once processing is meaningful only within **the scope of a specific guarantee mechanism** (for example, state and output committed within the same transaction). External side effects usually still require idempotency and outcome verification.

For the quotation app, a natural transition is extracting `Calculate quote` into a worker consuming requests from a queue, computing results by `orderId`, persisting durable state, and publishing `QuoteCreated` events. Every message needs a correlation ID, processing deadline, retry rules, and a destination for permanent failures.

## 9. Layer 7 — Testing and Observing Pipelines

Testing dataflow is not only about verifying return values. You must prove **correct dependencies**, **enforced resource bounds**, and **stability under failures**.

| Test layer | Scenarios | Pass criteria |
|---|---|---|
| Unit per node | Validate, promo calculation, inventory | Correct results for edge cases and bad inputs |
| Graph tests | Slow individual branches, fail individual dependencies | Nodes run only when inputs are complete; `save` never runs on error |
| Concurrency tests | Multiple concurrent requests | Dependency call limits respected; no races on shared state |
| Backpressure tests | Producer faster than consumer | Buffers stay bounded; drop/reject per defined policy |
| Distributed fault tests | Timeouts, duplicates, worker restarts | Business state remains valid; retries/recovery are bounded |
| Load tests | Gradually increase request count or event rate | Measure throughput, p95/p99 latency, memory, queue depth, error rate |

In operations, propagate a **correlation ID** across nodes and collect metrics at least at four points: in-flight tasks, queued tasks, per-stage latency, and error/timeout/retry counts. Streams also need *consumer lag* or the delay between emission time and processing time. Having only an overall latency chart without stage breakdowns makes pinpointing real bottlenecks very hard.

A system that runs fast under a 10-request test does not prove it will hold up at 10,000 requests/second. Load tests must observe **behavior past capacity limits**: does the system degrade gracefully, reject transparently, or accumulate unbounded backlog in memory?

## 10. Milestone-Based Practice Roadmap

No fixed day count is required; advance to the next stage only once you have built a working artifact and can explain your choices.

| Stage | Core focus | Verifiable artifact | Exit criteria |
|---|---|---|---|
| 1. Model | Nodes, edges, dependencies, tokens/readiness, DAG | Graph for a business workflow | Can distinguish chain, fan-out, fan-in, and firing rules |
| 2. Components | Pure functions, immutable data, per-node contracts | Tested sequential pipeline | Each step is independent and testable |
| 3. Asynchronous | `CompletableFuture`, executors, join/composition | Working quotation pipeline | Independent branches run concurrently; errors propagate properly |
| 4. Resources | Scheduler, bounded concurrency, critical path | Simulated I/O benchmark | Has concurrency bounds and latency measurements |
| 5. Continuous streams | `Flow`, demand, buffers, backpressure | Fast/slow producer–subscriber demo | Prevents unbounded backlog growth |
| 6. Reliability | Timeouts, retries, cancellation, idempotency | Fault-injection test suite | No duplicate writes and no swallowed critical errors |
| 7. Distributed | Partitions, messaging, state, delivery semantics | Stateful event-consuming worker | Handles restarts, duplicates, and poison messages |
| 8. Operations | Metrics, tracing, load testing, capacity | Dashboard and load report | Proves operating limits and overload behavior |

### Capstone Project: Scalable Order-Processing Pipeline

**Requirements:** ingest `OrderRequested` events, validate, fetch price and inventory, compute quote, save result, emit `QuoteCreated`. Support concurrent requests, configurable in-flight limits, and simulated slow/failing dependencies.

**Incremental iterations:**

1. **Single-process version:** build the graph with `CompletableFuture`, separating pure stages from side-effect stages. Input carries a fixed `orderId` for easy verification.
2. **Resource-bounded version:** configure executors, bounded queues, or semaphores; measure concurrent task count and per-stage latency.
3. **Event-stream version:** build publisher/subscriber using `Flow`; have the consumer actively call `request(n)` and simulate a producer faster than the consumer.
4. **Fault-tolerant version:** inject failures in `Load price`, `Load stock`, and `Persist`; add deadlines, bounded retry policies, and idempotency keys.
5. **Distributed version (simulated or real):** route requests/results over a message broker, partition by `orderId`, persist state, and test worker restarts mid-processing.

**Suggested acceptance criteria:**

- Identical valid requests return consistent quotes; invalid requests or insufficient stock never produce a saved success record.
- Evidence that the three data-loading branches are not accidentally serialized.
- Concurrency and backlog have explicit bounds; behavior on hitting limits (wait/reject/throttle) is documented.
- Errors/timeouts return structured results; automatic retries or duplicate deliveries do not cause duplicate writes.
- Tests prove correct graph behavior when dependencies fail; p95 latency, throughput, queue depth, and error rate are recorded for at least two load scenarios.
- Documentation specifies event-processing semantics: ordering, retries, acknowledgment timing, and processing-guarantee scope.

## 11. Misconceptions to Avoid Along the Roadmap

**"Dataflow is just drawing lots of boxes and arrows."** A diagram is useful only when every edge carries a clear data/dependency contract and the model translates into testable runtime behavior.

**"Asynchronous means faster."** If there is only one slow dependency or CPU is already saturated, adding tasks/executors can slow the app down due to overhead and contention.

**"Having `CompletableFuture` means having backpressure."** A single future does not manage per-item stream demand. You need in-flight work/queue limits or a demand protocol like Reactive Streams.

**"`request(1)` means the external source stops immediately."** That limits signals sent downstream to the subscriber. Real upstream sources may not support throttling; the system needs matching buffer/reject/drop policies.

**"Adding retries makes the system safe."** Retries can create duplicates and overload a failing dependency. You need error classification, attempt caps, backoff, idempotency, and clear metrics.

**"A valid graph guarantees a correct result."** The graph only expresses dependency structure. Correctness also depends on each node's logic, state, ordering, late data, transactions, and failure behavior.

## 12. Self-Assessment Before Moving to the Next Lesson

Walk through the full process once with a different workflow, such as image processing (decode → independent resize/thumbnail → upload → publish) or data validation (parse → validate multiple rules → aggregate → persist). You are ready to dive deeper into upcoming dataflow topics when you can:

- Draw a graph and explain inputs/outputs, firing conditions, and fan-in/fan-out points for each node.
- Translate a graph into a small asynchronous pipeline without calling `join()` between branches.
- Prove with tests that failure in a mandatory branch blocks downstream side effects.
- Explain why bounded concurrency and backpressure are necessary when sources outpace sinks.
- Choose how to measure throughput, latency, and queue depth, and describe system behavior under overload.
- State the difference between a finite in-memory DAG and a stateful stream running across multiple workers.

**Core learning sequence:** dependency model → pipeline compositions → async execution → scheduling and resource limits → backpressure → error/state handling → distribution → testing and observability. Following this sequence ensures every new library is just another implementation of the same mental model, rather than an isolated set of APIs to memorize.

# Dependency Order vs. Actual Execution Order

## Lesson Objectives

In **Dataflow Programming**, a program is represented as a graph of tasks connected through data. The graph tells us which task **must depend** on the result of which other task. However, the graph usually does not fix a single run schedule for all tasks. Nodes that do not depend on each other can run in various orders, in parallel or interleaved, depending on data readiness, the scheduler, resources, and operational conditions.

This is the core of **execution semantics**: understanding what is guaranteed by dependency relationships, what is merely the artifact of one specific run, and when changing the execution schedule can alter the program's output.

After this lesson, learners can:

- Distinguish **dependency order**, **topological order**, **scheduled order**, and **completion/observed order**.
- Identify nodes that can run concurrently and mandatory synchronization points (joins/barriers).
- Explain why two runs of the same graph can have different log orders, start times, and end times yet both be valid.
- Determine when a node becomes ready in batch and stream pipelines; recognize the effects of backpressure, multiple inputs, and state.
- Design ways to preserve order when necessary, while understanding trade-offs in latency, memory, and parallelism.
- Implement and verify dependency constraints with Java `CompletableFuture`, and relate them to Reactive Streams.

## 1. Dependencies Only Induce a Partial Order

Suppose a system receives a list of orders and processes them according to the graph:

~~~mermaid
flowchart LR
    A["A: read orders"] --> B["B: count valid orders"]
    A --> C["C: sum total amount"]
    B --> D["D: assemble report"]
    C --> D
    D --> E["E: save report"]
~~~

Meaning of the edges:

- A must provide the required data before B and C can process that data.
- D needs results from **both B and C**; D lacks sufficient inputs if either branch has not produced a result.
- E depends on the report from D.
- **There is no dependency edge between B and C**. The graph does not force B to run before C or C to run before B.

If we denote `X ≺ Y` as "Y needs output from X", we have:

~~~text
A ≺ B        A ≺ C
B ≺ D        C ≺ D
D ≺ E
~~~

By transitivity, it follows that `A ≺ D`, `A ≺ E`, `B ≺ E`, `C ≺ E`. Neither `B ≺ C` nor `C ≺ B` follows. Therefore, dependency relationships define a **partial order**, not necessarily a **total order**.

### What Is a Topological Order?

For a **directed acyclic graph (DAG)**, a topological order is a list of nodes such that for every edge `X → Y`, X appears before Y in the list.

Two valid topological orders for the graph above:

~~~text
A, B, C, D, E
A, C, B, D, E
~~~

The order `A, B, D, C, E` is **invalid**, because D appears before C even though D depends on C.

> **Key takeaway:** topological order is a **linear listing** of a DAG's dependencies. It helps with planning and validity checks, but **does not fully describe** an actual run with concurrent tasks.

This property also explains why you do not need to invent a "single canonical order" for independent nodes. Only the specified dependency relationships need to be preserved.

### Do Not Confuse Data Dependency with "Upstream Must Finish Completely"

In a model where **each node produces a single batch/future result**, the downstream node typically starts only after the upstream future completes and publishes its result. In that case, an edge can be viewed as a completion dependency.

But in a **streaming model**, a transform can start processing right after receiving **the first element**, while the source continues emitting subsequent elements. For example:

~~~text
Time               t1           t2           t3           t4
Source         emits x1     emits x2     emits x3      ...
Transform      handles x1   handles x2   handles x3    ...
Sink           gets y1      gets y2      gets y3       ...
~~~

The source and transform can **both be active at the same time**. Dependencies should be understood in terms of **values/tokens/events** and operator firing conditions, not defaulted to when the entire upstream node finishes. In particular, end-of-batch aggregators, full-stream counters, or `collectList` may have to wait for a completion signal before producing a final result.

## 2. Distinguishing Four Types of "Order"

| Concept | Question answered | Defined by | Example |
|---|---|---|---|
| **Dependency order** | Who needs whose data? | Graph edges and operator semantics | D needs B and C |
| **Topological order** | How to list DAG nodes without violating dependencies? | Any valid ordering | A–B–C–D–E |
| **Schedule/start order** | Which task gets a worker to run first? | Runtime, resources, queues, priority | C starts before B |
| **Completion/observed order** | Which result, log, or side effect appears first? | Duration, I/O, latency, collection method | B finishes before C, or vice versa |

Do not deduce completion order from the order in which futures are created, callbacks are registered, or nodes are drawn in a diagram. *Registering* a task differs from the task *starting*, and starting first does not mean finishing first.

Example of two **equally valid** execution schedules for the same graph A → {B, C} → D → E:

| Illustrative interval | Run 1, two workers available | Run 2, constrained resources or I/O delay |
|---|---|---|
| 1 | A provides data | A provides data |
| 2 | B and C start nearly together | C is scheduled first; B still waits for worker |
| 3 | B finishes, C still processing | C finishes; B starts |
| 4 | C finishes | B finishes |
| 5 | D joins B + C | D joins B + C |
| 6 | E writes report | E writes report |

The two runs have different logs, yet both uphold the rule: **D only uses results after B and C produce valid data**, and E writes only after D has the report.

Further distinctions to make:

- **Start order:** B can start before C.
- **Completion order:** C can still finish before B if B does more work or waits on I/O.
- **Log order:** messages from multiple threads can interleave unpredictably; logs alone do not prove dependency relationships unless accompanied by proper identifiers/timestamps.
- **Durable write order:** calling a write function first does not guarantee data is committed first on an external system.

## 3. When Is a Node Considered Ready?

A simple way to model batch tasks:

~~~text
WAITING_INPUT  --(inputs satisfied)-->  READY
READY          --(resources granted)--> RUNNING
RUNNING        --(finished cleanly)-->  SUCCEEDED
RUNNING        --(error)-->             FAILED
READY/RUNNING  --(cancelled)-->         CANCELLED
~~~

**READY** only states that required dependencies are satisfied. It does not guarantee the task runs immediately: threads, CPU, memory, database connections, or execution permissions may be unavailable. Furthermore, a running operation may transition into waiting on I/O and then resume.

For batch graphs, an "all predecessors satisfied" model is often useful; however, **not every multi-input operator uses that rule**.

| Operator/node | When can it emit a result? | Ordering to watch out for |
|---|---|---|
| `map` on stream | When an input element arrives | Depends on whether operator runs sequentially or async/concurrently |
| `merge` | When any upstream has a valid element | Results from multiple branches may interleave |
| `zip` | When a corresponding element exists from **each** upstream | Pairs by position in each stream |
| `combineLatest` | Every upstream has at least one value, then an update arrives | Result uses latest values at processing time |
| `join` by key/window | When elements match the join condition | May need to wait, hold state, and handle late data |
| `reduce` at batch end | Finite batch/stream has completed | Single final aggregated result |
| `thenCombine` of two `CompletableFuture`s | Both futures complete **successfully** | Does not require either future to finish first |
| `anyOf` of `CompletableFuture` | The first future completes, even if failed | Outcome follows completion, not declaration order |

With `thenCombine`, if one future fails, normal combination cannot proceed; how the combined future completes abnormally depends on how input futures finish. In continuous streams, operators can continue emitting results before upstream closes.

### Synchronization at Fan-in Points

~~~mermaid
flowchart TD
    S["Read orders"] --> V["Validate"]
    V --> B["Count valid orders"]
    V --> C["Sum revenue"]
    B --> J["Assemble report: COUNT + TOTAL"]
    C --> J
    J --> K["Write sink"]
~~~

Node J represents a **logical join/barrier** between branches B and C: it must not take the count from batch N and the revenue from batch N+1. Beyond "having enough results," the design must specify a **correlation key** such as batchId, windowId, storeId, or eventId to pair the right data.

In a windowed event stream, "enough" does not merely mean seeing records from both sides; sometimes it requires waiting for a watermark or window-closing condition. Without specifying keys, windows, and closing times, join results can be wrong even when every task runs in dependency order.

## 4. The Scheduler Turns a Partial Order into a Run Schedule

The **scheduler/runtime** decides which ready task gets resources, where it runs, and when. Several factors cause actual schedules to vary:

- **Worker count and concurrency limits:** two independent branches may have to queue if only one worker remains.
- **Task characteristics:** CPU computation, network waits, and database writes behave differently; a long-held worker can delay another branch.
- **Data arrival times:** remote sources may arrive slower than local ones; retries and connection handshakes introduce timing variance.
- **Priority/fairness:** a queue serving multiple pipelines can delay a task even when it is already ready.
- **Partitioning and data locality:** data on another node needs network transfer; workers near the data may be prioritized to cut transfer costs.
- **Backpressure and buffer bounds:** if downstream is not ready for more, upstream may have to pause or throttle work.
- **Errors, cancellations, and retries:** a task rerun after failure has a different completion time than the first attempt; retries can also repeat side effects if not designed safely.

A DAG usually has many valid schedules. Thus, the runtime can optimize for throughput, latency, resources, or priority, provided semantic constraints remain intact.

### Critical Path

To estimate batch latency, we can use the **critical path**: the dependency path with the longest total duration. Suppose:

~~~text
A: 2 ms
B: 5 ms
C: 3 ms
D: 2 ms

Graph: A -> B -> D
        \-> C -/
~~~

With enough workers, ignoring coordination/transfer overhead, and assuming each node runs only after predecessors complete:

- Path `A → B → D`: 2 + 5 + 2 = **9 ms**.
- Path `A → C → D`: 2 + 3 + 2 = **7 ms**.
- Minimum duration in this model is **9 ms**, not the 12 ms sum of all four nodes.

Formula for node v in the batch model:

~~~text
EST(v) = max{ EFT(u) | u is a predecessor of v }
EFT(v) = EST(v) + duration(v)

If no predecessors: EST(v) = 0.
~~~

`EST` is earliest start time, `EFT` is earliest finish time. This formula is **idealized**: if there is only one worker, A, B, C, and D contend for resources and the actual schedule can be longer. If nodes process a stream event-by-event, this whole-node-completion model also fails to capture stage overlap.

Practical implication: adding workers can reduce resource wait time, yet cannot bypass dependencies on the critical path. Optimizing a node on the critical path can have a more direct impact than optimizing an already fast node on a non-determining branch.

## 5. Dependency Validity Does Not Guarantee Deterministic Results

Two schedules satisfying the same DAG can still produce different outputs if independent branches have **shared side effects**, order-dependent computations, or stream merges that do not preserve intended order.

### Stable Result Case

An immutable list of orders is passed in:

~~~text
B = count(validOrders)    // count orders
C = sum(amount)           // sum revenue
D = (B, C)                // combine into two fixed fields
~~~

If B and C are pure, read the same data version, and do not depend on shared mutable state, whether B finishes before C or C before B **does not change** the value of D. The join function places results by name/field rather than by "who returned first."

### Schedule-Dependent Result Case

~~~text
Initially sharedCounter = 0
B: read sharedCounter, add 1, write back
C: read sharedCounter, add 1, write back
~~~

If both tasks read 0 before writing, the final result can be 1 instead of 2. This is a **race condition from unsynchronized shared state updates**; the DAG does not prevent this bug because B and C have no dependency edge between them.

Even if writes are synchronized, if B and C both overwrite a `status` field with different values, a "last writer wins" outcome still depends on who writes last. To get deterministic results, define reconciliation rules, versioning, or business ordering.

Another example: `A - B` differs from `B - A`. If you `merge` results and `reduce` with a non-commutative/non-associative operation, results can change with arrival order. Even floating-point addition can differ slightly due to rounding errors and summation order.

### Four Forms of "Correctness" to Check Separately

| Property | Question | How to verify |
|---|---|---|
| **Dependency correctness** | Do nodes only use ready inputs with matching keys? | Graph structure, future states, correlation data |
| **Result correctness** | Do all valid schedules produce the required result? | Pure functions, commutativity/associativity, state management |
| **Business order correctness** | Must a key/session/sequence number be processed in order? | Key partitioning, event sequences, order-preserving operators |
| **External effect correctness** | Do retries/concurrency cause duplicate writes or wrong commit order? | Idempotency, unique keys, transactions, acks |

Never use log print order from a single test run as sole proof that a program is concurrency-safe.

## 6. Java Example: `CompletableFuture` Expresses Dependencies, Runtime Decides Schedule

The Java 17+ example below creates a data source; two independent transforms `count` and `sum`; a `thenCombine` node to assemble the report; and a sink writing the output. Both computation branches receive data after the source finishes, while **start/finish order between the two branches is not guaranteed**.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutionOrderDemo {
    record Order(String id, long amountCents, boolean paid) {}
    record Summary(long paidCount, long totalCents) {}

    private static void trace(String label) {
        System.out.printf("[%s] %s%n",
            Thread.currentThread().getName(), label);
    }

    public static void main(String[] args) {
        ExecutorService workers = Executors.newFixedThreadPool(3);

        try {
            // Source: produces a batch of data.
            CompletableFuture<List<Order>> source =
                CompletableFuture.supplyAsync(() -> {
                    trace("A: source");
                    return List.of(
                        new Order("o1", 120_000L, true),
                        new Order("o2",  50_000L, false),
                        new Order("o3",  80_000L, true)
                    );
                }, workers);

            // Shared transform; data is available only after A completes.
            CompletableFuture<List<Order>> paidOrders =
                source.thenApplyAsync(orders -> {
                    trace("V: filter paid");
                    return orders.stream().filter(Order::paid).toList();
                }, workers);

            // Fan-out: B and C depend on V, not on each other.
            CompletableFuture<Long> count =
                paidOrders.thenApplyAsync(orders -> {
                    trace("B: count started");
                    long result = orders.size();
                    trace("B: count completed");
                    return result;
                }, workers);

            CompletableFuture<Long> total =
                paidOrders.thenApplyAsync(orders -> {
                    trace("C: sum started");
                    long result = orders.stream()
                        .mapToLong(Order::amountCents).sum();
                    trace("C: sum completed");
                    return result;
                }, workers);

            // Fan-in: D has enough data when both count and total succeed.
            CompletableFuture<Summary> summary =
                count.thenCombine(total, (n, cents) -> {
                    trace("D: join count + total");
                    return new Summary(n, cents);
                });

            // Sink runs after D; final result is awaited via join().
            CompletableFuture<Void> sink =
                summary.thenAcceptAsync(s -> {
                    trace("E: write report");
                    System.out.printf("count=%d, total=%d%n",
                        s.paidCount(), s.totalCents());
                }, workers);

            sink.join();
        } finally {
            workers.shutdown();
        }
    }
}
~~~

**Invariant arithmetic result of the sample data:**

~~~text
count=2, total=200000
~~~

Logs `A`, `V`, `B`, `C`, `D`, `E` reflect the execution schedule of each run. You may see B before C, C before B, or interleaved "started/completed" lines; **never assume a fixed order for B and C**. When execution is very fast, some runs may look sequential even though the code allows concurrency.

A few API rules to keep in mind:

| API | Dependency expressed | Ordering semantics to remember |
|---|---|---|
| `supplyAsync` | Creates independent work on an executor | Scheduled upon call; start time depends on executor |
| `thenApply` | Prior stage result → next transform | Does not necessarily create a new thread; callback may run on completing thread or appropriate caller thread |
| `thenApplyAsync(..., executor)` | Same as above, but submits task to executor | Forces no order relative to independent branches |
| `thenCombine` | Two futures → one result | Waits for both to succeed; does not require B before C |
| `thenCompose` | Chains an async stage depending on prior result | Avoids nested futures; often used for async I/O calls |
| `allOf` | Waits for a set of futures | Does not collect results itself, guarantees no completion order |
| `anyOf` | Uses first completing future | Useful for racing strategies, but does not automatically cancel remaining futures |
| `join` | Waits for future completion and retrieves result | Throws `CompletionException` on abnormal completion; does not dictate branch run schedule |

Note: `thenApply` without the `Async` suffix can run immediately if the prior stage is already complete at registration time. Do not rely on a specific thread for side effects, accessing thread-locals, or ensuring responsiveness. Separate CPU/I/O executors and bound resources in real systems.

### What If We Want to Force Order Between Two Branches?

If business logic demands **B finish before C starts**, add an explicit dependency. For example:

~~~java
CompletableFuture<Long> count = paidOrders.thenApply(orders ->
    (long) orders.size());

// C is no longer a parallel branch: it starts only after B.
CompletableFuture<Long> totalAfterCount =
    count.thenCombine(paidOrders, (n, orders) ->
        orders.stream().mapToLong(Order::amountCents).sum());
~~~

In this example, the sum calculation in `thenCombine` runs only after both count and paidOrders complete. Because count already depends on paidOrders, logically **count completes before the sum calculation begins**. However, this adds a dependency and reduces parallelism; add an edge only when **business logic genuinely requires it**, such as a step needing a state version committed by the prior step.

If you only want output formatted with fields `count, total` in order, you **do not need** to force B to run before C: `new Summary(n, cents)` inside `thenCombine` already places the two inputs by future position.

## 7. Reactive Streams: Event Order vs. Async Task Completion Order

In streams, distinguish:

1. **Source emission order:** e.g., elements 1, 2, 3 in the order of one subscription.
2. **Per-element work execution order:** the task for element 3 may finish before element 1 if tasks run concurrently.
3. **Downstream emission order:** depends on whether the flatten/join operator preserves original order or emits as results become available.
4. **Business event order:** event time or sequenceNumber can differ from the order messages arrived at the system.

In the Reactive Streams protocol, signals delivered to a Subscriber on the same subscription are required to be **serial**, preventing uncontrolled concurrent `onNext` calls on that subscriber. This **does not mean** all async work spawned by the subscriber completes in input order; nor does it mean different publishers, partitions, or subscriptions share a global order.

### flatMap, concatMap, and flatMapSequential

In Project Reactor (the following example requires `reactor-core`), three common operators differ significantly:

| Operator | Inner publisher handling | Output emission order |
|---|---|---|
| `flatMap` | Can subscribe and process multiple inner publishers concurrently | Results may interleave, outer order not preserved |
| `concatMap` | Processes inner publishers sequentially, one by one | Preserves outer order of result groups |
| `flatMapSequential` | Can subscribe/process multiple inners concurrently | Preserves outer order of result groups by buffering early results |

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class OrderingOperatorsDemo {
    public static void main(String[] args) {
        Flux<Integer> input = Flux.just(1, 2, 3);

        // Simulating async calls; earlier elements have longer delay.
        java.util.function.Function<Integer, Mono<Integer>> asyncWork =
            i -> Mono.delay(Duration.ofMillis((4 - i) * 100L))
                     .map(tick -> i * 10);

        System.out.println("flatMap: "
            + input.flatMap(asyncWork).collectList().block());

        System.out.println("concatMap: "
            + input.concatMap(asyncWork).collectList().block());

        System.out.println("flatMapSequential: "
            + input.flatMapSequential(asyncWork).collectList().block());
    }
}
~~~

With the simulated delays, `flatMap` **may** print `[30, 20, 10]` because element 3's result is ready first; that is an illustrative outcome, not a fixed promise about thread scheduling or timing. `concatMap` and `flatMapSequential` produce `[10, 20, 30]` in this example because they maintain outer order. `concatMap` limits concurrency between inner publishers; `flatMapSequential` allows concurrent processing but consumes buffer memory if an earlier inner is slow.

**Note on finite batches vs. infinite streams:** `collectList().block()` is used here only to inspect the result of a finite stream. If the source never terminates, `collectList` may never complete and can exhaust memory. Production code processes streams via subscriptions, sinks, and demand bounds rather than collecting everything into a list.

### Backpressure Is Not Equivalent to Preserving Order

**Backpressure** stipulates that the emitter does not exceed the intake demand signaled by downstream (or applies appropriate runtime buffering/throttling policies). This mechanism controls **how many elements are pending**, but does not automatically turn a concurrent `flatMap` into an input-ordered emitter.

Conversely, forcing a wait on a slow element to preserve order can cause **head-of-line blocking**: elements 2 and 3 are done processing yet must wait for element 1 so the sink sees 1, 2, 3. When a system demands both high throughput and global ordering on a large stream, this is a critical design constraint.

## 8. Forms of Order in Distributed Systems

When a dataflow runs across multiple machines, beyond the scheduler there are network delays, partitioning, system clocks, and retries. Two events appearing at different timestamps on two machines are **insufficient** to deduce causality or true business order.

### Per-Partition Order vs. Global Order

A broker may guarantee message ordering **within each partition** while providing no global ordering across all partitions. If updates for the same account require strict sequence, systems usually partition by `accountId` so events sharing the same key flow through an ordered processing lane; one must still verify broker/runtime rules and retry or rebalancing cases.

~~~mermaid
flowchart LR
    S["Source: transaction events"] --> P["Partition by accountId"]
    P --> A["Worker A: key A"]
    P --> B["Worker B: key B"]
    A --> O["Sink: update balance"]
    B --> O
~~~

Events for account A may require order A1 → A2 → A3, without requiring A2 to run before B1 of account B. **Preserving per-key order** typically scales far better than demanding a single global order across all accounts.

### Event Time, Ingestion Time, and Processing Time

| Time type | Meaning | Example |
|---|---|---|
| **Event time** | Time the event occurred at the business source | Customer pays at 10:00:01 |
| **Ingestion time** | Time the system ingested the event | Broker receives at 10:00:05 |
| **Processing time** | Time a stage processes the event | Worker computes at 10:00:07 |

An event with an earlier event time can still reach the system later due to disconnects or retries. Thus, sorting by worker completion time **cannot replace** event-time processing. In windowed stream processing, **watermarks** convey event-time progress so the runtime can decide when to close or update windows under late-event policies.

### Retries and Writing Results

Suppose a task committed data to a sink, but the response was lost; the runtime treats it as failed and reruns it. **The start order of the retry task** does not indicate whether the prior write effect succeeded. Therefore:

- Attach `eventId`, `attempt`, `partitionId`, `sequenceNumber`, or `windowId` where appropriate to distinguish data from execution attempts.
- Use idempotency keys/upserts/unique constraints to prevent duplicate writes if the same operation replays.
- Distinguish **task completion**, **sink receiving data**, and **sink durably committing data**.
- Only ack the source according to the defined guarantee level; do not assume calling a write API means committed.

A join point may have received results from two "succeeded" tasks, yet cross-system consistency still requires verifying that results belong to the same data version/checkpoint.

## 9. Choosing an Ordering Policy Aligned with Business Needs

| Need | Common design approach | Trade-off |
|---|---|---|
| Pure independent computations, only final result needed | Run in parallel, fan-in via `thenCombine`/`allOf` | Good for throughput; logs lack fixed order |
| B must read state after A commits | Add explicit dependency/transaction or versioning | Reduces parallelism |
| Must preserve input order on async calls | `concatMap` or `flatMapSequential` | `concatMap` limits concurrency; `flatMapSequential` needs buffering |
| Only need order within a single key | Partition by key, process sequentially per key | Hot keys can create bottlenecks |
| No ordering needed, only complete results | `flatMap`, `merge` fit well | Must match by ID/key, not arrival position |
| Aggregate by event time | Window + watermark + late-data policy | Adds latency or late result corrections |
| Multiple sinks must all finish | Wait for all futures/acks, handle per-sink errors | Waiting for all does not equal cross-system atomic commit |

A pragmatic rule: **only add dependency edges when results or side effects genuinely need that order**. Artificial ordering sacrifices concurrency; missing true ordering causes race conditions and wrong results.

## 10. Observing and Testing Actual Execution Order

### What Should Be Logged to Explain a Schedule?

For each task invocation, the system can record:

~~~text
traceId, eventId/batchId, nodeId, partitionId, attempt
readyAt, startedAt, finishedAt, status
inputVersion, outputVersion, workerId
queueWaitMs, executionMs, downstreamWaitMs
~~~

From this, you can separate waiting for data, waiting for a worker, and running time. When measuring durations within the same process, use an appropriate monotonic clock; wall-clock timestamps across machines can drift, so clock synchronization context and correlation IDs are needed for reasoning. A Gantt chart from a trace is helpful, yet **one trace is only one concrete schedule**, not proof the system always runs in that order.

### Scenarios Worth Testing

1. **Reverse independent branches:** intentionally make C finish before B and vice versa; does the report keep the same result?
2. **Reduce workers:** run with one worker, then many workers; does the business result stay identical?
3. **Inject branch failure:** B fails while C succeeds; do D/sink avoid writing bogus results or falsely reporting success?
4. **Increase sink latency:** when sink slows down, are buffers/queues bounded; does source receive backpressure?
5. **Late and duplicate events:** do duplicate `eventId`s or out-of-order timestamps corrupt statistics?
6. **Cancel a task:** are unneeded tasks cancelled, or are resources released appropriately?

When testing for race conditions, use deliberate synchronization such as barriers/latches, deterministic test data, and output invariants. Do not rely solely on `Thread.sleep` to "guarantee" which thread runs first: sleep shifts probabilities, not scheduling contracts.

### Troubleshooting Table for Ordering Bugs

| Symptom | Possibilities to inspect | Direction to fix |
|---|---|---|
| Report misses one branch | Broken join/ack, mismatched batches | Use proper fan-in and correlation keys |
| Output changes across runs | Shared mutable state, invalid reduce, nondeterministic merge | Eliminate races, pick valid operators/ordering |
| One slow item stalls whole sink | Ordered output enforced after async work | Evaluate `concatMap`, `flatMapSequential`, key partitioning |
| Queues grow despite steady source | Slow sink, too many futures, missing demand | Bounded concurrency, backpressure, batching |
| Daily stats change retroactively | Event time differs from arrival time | Windows/watermarks and late-event policies |
| Logs look like "D before B" | Async timestamps/logs or token-vs-node confusion | Trace by `batchId`, `eventId`, phase, and emission rules |

## 11. Practice Exercises

**Exercise 1 — Topological sort.** Given edges `A → C`, `B → C`, `B → D`, `C → E`, `D → E`. Provide **two** valid topological orders and one invalid order. Explain why C and D have no mandatory before/after order.

*Hint:* `A, B, C, D, E` and `B, D, A, C, E` are valid; `A, C, B, D, E` is wrong because C appears before B.

**Exercise 2 — Schedule analysis.** Use graph A → {B, C} → D; A takes 2 ms, B 7 ms, C 4 ms, D 1 ms. Calculate the critical path length given enough workers and ignoring overhead. Then explain why real wall-clock time can be longer without violating any edge.

*Hint:* Path A → B → D takes 2 + 7 + 1 = **10 ms**. Worker waits, network, I/O, and checkpoints can make it longer.

**Exercise 3 — Picking an order-preserving operator.** A source emits requests `r1, r2, r3`. Processing r1 takes 800 ms, r2 takes 100 ms, r3 takes 200 ms. The sink must persist in exact request order. Compare `flatMap`, `concatMap`, and `flatMapSequential` on result, latency, and buffering.

*Hint:* `flatMap` does not guarantee order; `concatMap` keeps order by running one at a time; `flatMapSequential` can compute concurrently yet still waits for r1 before emitting r2/r3 results.

**Exercise 4 — Finding a race condition.** Two nodes B and C both modify object `Balance` after A. D waits for both, then reads the balance. Does the graph have enough edges to ensure addition is recorded properly? Propose a safe design.

*Hint:* Waiting for both to complete does not undo a lost update that already occurred. Either have B/C return pure deltas for D to aggregate, or place updates into a controlled sequential stage/transaction.

**Exercise 5 — Event time.** Three events: e1 (event time 10:00:01, ingested 10:00:08), e2 (10:00:03, ingested 10:00:04), e3 (10:00:02, ingested 10:00:09). List the order by event time and by ingestion time; explain why sorting by processing time is insufficient for aggregating windows by occurrence time.

*Hint:* Event time: **e1, e3, e2**; ingestion time: **e2, e1, e3**.

### Self-Check Questions Before Implementation

- Which dependency relationships are mandatory? Which nodes are independent and runnable concurrently?
- Does "enough data" mean one element, a pair of values, a batch, or the end of a window?
- Does the result remain identical when start/completion order swaps between independent branches?
- When ordering is required, is the scope **global**, **per-key**, **per-partition**, or **per-batch/window**?
- If downstream slows down, can the source throttle? How are queues bounded?
- Can retries/cancellations/sink writes alter business order or create duplicate side effects?
- Do traces capture enough information to separate data wait, worker wait, and actual execution time?

Answering these questions lets you read the **invariant meaning of a graph** and distinguish it from the **mutable run schedule** across executions — an essential skill for designing correct pipelines, schedulers, `CompletableFuture` flows, and Reactive Streams as systems scale in concurrency or distribution.

# Differing Assumptions About Channels, State, and Schedulers

In **dataflow programming**, a program is typically described as a graph: **nodes** represent operators or tasks; **edges** represent data or dependencies between nodes. The exact same visual graph `Source → Transform → Sink` can execute in vastly different ways. One system sends individual items through FIFO queues, another passes a single `Future` result, another requires the receiver to signal demand, and another emits events and manages buffers on its own. Some operators are stateless; others must maintain counters, windows, or lookup tables across many runs.

Therefore, when discussing a **dataflow model**, drawing nodes and edges is not enough. Three groups of assumptions must be specified:

1. **Channels:** in what form is data transmitted, in what order, buffered or not, what happens when full, and how are errors or duplicates handled?
2. **State:** does an operator remember prior data, does state belong to a key or worker, and how is it synchronized and recovered?
3. **Schedulers:** when is a node eligible to run, who decides when it runs, how many nodes can run concurrently, and how many times is a node triggered?

These three groups of assumptions govern **pipeline design, stream joining, backpressure, and distributed execution**, and explain the differences between implementations using `CompletableFuture`, `Flow`/Reactive Streams, batch graphs, and streaming engines.

## 1. Same topology, multiple execution semantics

Consider a transaction monitoring graph:

```mermaid
flowchart LR
    S["Transactions"] --> V["Validate"]
    V --> E["Enrich"]
    E --> G["GroupBy(customerId)"]
    G --> A["Aggregate"]
    A --> K["Write report"]
```

The graph shows the problem's dependency flow, yet leaves many questions open:

- Does `S` emit a **finite set** or an **unbounded event stream**?
- Does `V` run only when an entire batch is ready or process **each item upon arrival**?
- Does edge `V → E` have a **bounded queue**? May the source keep emitting while `E` is slow?
- Do events sharing `customerId` preserve **order**, or can they be parallelized freely?
- Does `Aggregate` sum **the whole set**, **each time window**, or an **incremental running value**?
- If a worker crashes after writing the report but before acknowledging, how will the system rerun?

There is no single answer across all frameworks. Two implementations with the same diagram can still differ in final results, output timing, memory usage, and failure behavior.

**Principle:** every assumption affecting *result correctness* must be part of the processing contract; choices regarding resource allocation must also be made explicit to evaluate performance and operability.

## 2. Key assumptions about data channels

A **channel** is the mechanism connecting a node's output to one or more inputs of another node. A channel may be a simple function call, a one-shot completed future, an in-RAM buffer, a durable queue, or a network stream.

| Assumption axis | Common options | What must be clarified |
| --- | --- | --- |
| Unit of transfer | Single value, batch, token, record stream | Does the node fire once or many times? |
| Transfer mode | Synchronous, asynchronous; push, pull, demand-driven | Must the producer wait for the consumer? |
| Buffering | Unbuffered, bounded, unbounded growth | What happens when downstream slows down? |
| Ordering | Per-channel FIFO, per-key order, or unordered | Can `onNext`/join receive out-of-order data? |
| Distribution | One-to-one, fan-out, broadcast, key-partitioned | Which records reach the worker that needs them? |
| Lifecycle | EOF, `onComplete`, `onError`, cancel, long-lived connection | Distinguish an idle source from a terminated source |
| Reliability | Lossy/duplicable delivery, ACK, durable storage, replay | Can an already-processed record appear again? |
| Locality | In-process or over a network | Are there serialization, network, timeout, partition costs? |

Options in this table are related, yet do not strictly imply one another. For instance, **asynchronous** does not mean **unbounded** buffers; **FIFO** does not mean records are never lost; **ACKs** do not by themselves guarantee each side effect happens only once.

### 2.1. Synchronous vs. asynchronous channels

In a synchronous direct-call mechanism, a producer calls `consumer.accept(value)` and continues only after the call returns. When the consumer slows down, the producer slows down too. This reduces queue needs at that boundary, though it can create deep call stacks and propagate latency.

In an asynchronous mechanism, the producer puts data into a channel and moves on to other work. The consumer can run on a separate executor. This opens opportunities for parallelism, yet requires specifying **queue capacity**, consumer wakeup mechanisms, and behavior when the queue is full.

```text
Synchronous:
Producer -- direct call --> Consumer
Producer proceeds only after Consumer returns

Asynchronous:
Producer --> [buffer/queue] --> Consumer
             ^ bounded?    ^ scheduling?
```

A Java future like `CompletableFuture<T>` typically represents **a single eventual result or error**. It is not equivalent to a multi-element channel. Chains like `thenApply`, `thenCombine`, `thenCompose` declare dependencies among finite results; handling long-lived sources requires a multi-element transmission and throttling mechanism.

### 2.2. Push, pull, and demand

- **Push:** upstream actively pushes elements downstream. Needs a mechanism to avoid emitting beyond actual processing capacity.
- **Pull:** downstream actively requests the next element, such as `Iterator.next()` in synchronous processing.
- **Demand-driven:** downstream announces in advance how much data it can accept; in Reactive Streams, `Subscription.request(n)` increases outstanding demand by up to `n` additional items.

```mermaid
flowchart LR
    subgraph PUSH["Push"]
        P1["Producer"] -->|"data"| C1["Consumer"]
    end
    subgraph DEMAND["Demand-driven"]
        C2["Subscriber"] -->|"request(n)"| P2["Publisher"]
        P2 -->|"onNext"| C2
    end
```

In a compliant Reactive Streams subscription, the publisher must not emit more `onNext` calls than remaining demand. However, a library may **buffer** items elsewhere before reaching the subscriber: demand throttling does not automatically mean every buffer at every layer is bounded.

### 2.3. FIFO, per-key order, and joining

**FIFO on one channel** means items placed in order A, B, C are retrieved in that exact order within the channel's guarantee scope. That **does not create a global order** when multiple producers or independent partitions exist.

Suppose there are two channels:

```text
orders:   O1 --> O2 --> O3
payments: P2 --> P1 --> P3
```

Joining orders with payments by **arrival position** can mistakenly pair `O1` with `P2`. A business join must define a **correlation key**, such as `orderId`, and for streaming also address timeouts, late data, or time windows.

**Channel conclusion:** explicitly state where ordering guarantees apply: entire stream, per partition, per key, per subscription, or no guarantee.

## 3. Bounded channels and readiness conditions

Suppose a `Join(A, B)` node requires one value from each input. One model fires the node once **both tokens** are ready; another joins by key and must wait for multiple async events, or even until a window closes. A node's runnability therefore depends on both its **firing rule** and channel state.

```mermaid
flowchart TD
    A["Channel A"] --> J{"Inputs sufficient per join semantics?"}
    B["Channel B"] --> J
    J -->|"No"| W["Store / wait / timeout per policy"]
    J -->|"Yes"| R["Move task to READY set"]
    R --> X{"Executor has capacity?"}
    X -->|"No"| Q["Wait in scheduling queue"]
    X -->|"Yes"| P["Execute join"]
```

**Ready differs from running:** a node with valid data is not guaranteed to run immediately, as it still waits for CPU, workers, connections, or quota.

**Backpressure differs from starvation:** if downstream is slow and buffers fill, upstream can block due to backpressure; if a channel has data yet the scheduler never gives a task a turn, that is a scheduling fairness problem. Both symptoms slow the pipeline, but their causes differ.

### Quantitative queue example

A source emits **1,200 events/second**; the sink steadily processes **850 events/second**. Without throttling, backlog grows on average by:

\[
\Delta q / \Delta t = 1,200 - 850 = 350 \text{ events/second}.
\]

After 60 seconds of steady load, backlog grows by roughly **21,000 events**. If the channel holds at most 5,000 events and starts empty, it hits capacity in roughly **14.3 seconds** in this simple model with constant input/output rates.

Upon reaching capacity, a channel contract must explicitly specify: **block/wait**, **throttle the source**, **reject**, **drop under controlled rules**, or **spill to a durable queue**. No single option fits all business domains. In financial transactions, arbitrarily dropping events is rarely acceptable; in replaceable telemetry, sampling may fit if approved.

## 4. Assumptions about operator state

A **stateless** operator needs only the current input element to produce an output. A **stateful** operator must remember data across multiple firings.

| State type | Example | Consequence |
| --- | --- | --- |
| Stateless | `map(x -> x * 2)`, `filter(valid)` | Easy to parallelize if free of side effects |
| Task-local state | Count of items a task has read | Switching tasks may require merging or migrating state |
| Keyed state | Total spend per `customerId` | Must route the same key to the owner of its corresponding state |
| Windowed state | Request count per minute | Must define windows, time semantics, and late-arriving data |
| Shared state | Cache or table shared by multiple workers | Needs synchronization, transactions, or consistency rules |
| External state | DB, broker, payment service | Retries/cancellations can cause side effects outside the pipeline |

For a stateless, pure function, identical inputs produce identical outputs; the runtime can retry or distribute work flexibly. For stateful operators, **moving workers** or **re-running** must be paired with proper state recovery or migration.

### 4.1. Keyed state and ownership rules

Suppose we need total purchase amount per customer:

```text
events:
  (C1, 100), (C2, 50), (C1, 70), (C2, 20)

state:
  C1 -> 170
  C2 -> 70
```

A common distribution strategy places all events with the same key onto the same partition:

```text
partition(customerId) = hash(customerId) mod parallelism
```

This lays the groundwork for serializing updates per key. However, it only works if routing protocols, state management, and partition ownership align; sharing a hash **does not automatically make updates safe** if two workers write to the same external state.

When scaling partition counts, many keys move to new owners. The runtime must handle **state migration**, **rebalancing**, and continuity of offsets or in-flight data. If one key receives 80% of traffic, one partition becomes a bottleneck (**hot key**) despite having many workers.

### 4.2. Mutable state, ordering, and determinism

If multiple tasks update `count++` without synchronization, increments can be lost due to race conditions. One of these mechanisms is needed: single-task state ownership, sequential update queues, synchronization/atomics, or transactions.

Even without races, **execution order** can still change results for non-commutative operators:

```text
initial state: x = 10
event A: x = x * 2
event B: x = x + 3

A then B: 23
B then A: 26
```

Thus, promising "parallel processing" does not mean order-invariant results. If business logic requires ordering, state it in the **logical contract** and implement a physical enforcement mechanism, typically at least per key.

### 4.3. Time-based streaming state

In streaming, state often attaches to **windows**: `[10:00, 10:01)`, `[10:01,10:02)`, etc.; data can arrive out of timestamp order. Distinguish:

- **Event time:** when the event actually happened according to source data.
- **Processing time:** when the runtime processes the event.
- **Watermark:** an event-time progress signal per engine semantics; helps decide when to trigger windows.
- **Late event policy:** drop, update outputs, emit retractions/corrections, or wait longer.

Watermarks are not an absolute guarantee that no older data will ever arrive. If a watermark triggers output emission while the system still allows late events, **first emission**, **stopping late-event acceptance**, and **clearing state** can be three separate points in time.

### 4.4. Durable state, checkpoints, and recovery

A task holding state in RAM without checkpoints typically loses data when its process dies. Distributed runtimes can save **checkpoints/snapshots** containing operator state alongside source progress offsets; on restart, they restore and replay data from the point consistent with that snapshot.

```text
offset 100 -> 101 -> 102 -> [checkpoint K] -> 103 -> 104
                          |
                        restart
                          |
                 restore state(K) + replay per contract
```

**Checkpoints do not mean end-to-end exactly-once across external systems.** A sink that successfully executed a money transfer and crashed before acknowledging can cause the same event to re-run. Avoiding duplicate side effects requires coordinating checkpoints/transactions, deduplication keys (idempotency keys), or appropriate write protocols. Correctness here ties together **state**, **replay channels**, and **scheduler retries**.

## 5. Assumptions about the scheduler and node execution timing

The **scheduler** picks eligible tasks; the **executor/worker** actually runs them. A node having ready data does not mean it immediately gets resources.

Common policies:

| Policy | How it works | Fit and limitations |
| --- | --- | --- |
| Static schedule | Schedule can be precomputed, sometimes repeating periodically | Efficient when consumed/emitted counts are known; inflexible for dynamic data |
| Data-driven / demand-ready | Node fires once valid inputs are present | Suits DAGs, event-driven pipelines; requires queues and concurrency management |
| Demand-driven / pull | Upstream computes only when downstream requests data | Saves unrequested work; can increase latency when data is needed |
| Eager / push | Upstream pushes results as soon as ready | Good latency when pipeline is idle; requires backpressure |
| Priority / deadline | Picks high-priority or near-deadline work | Risks starving low-priority tasks |
| Work stealing | Idle workers pull work from other workers' queues | Helps load balance; adds coordination cost and requires attention to locality/state |
| Placement-aware | Prefers running close to data or state | Reduces network traffic; sometimes trades off resource balance |

**Static** vs. **dynamic** describes whether scheduling happens ahead of time or at runtime; **push** vs. **pull** describes how data is requested; **priority** and **work stealing** are resource scheduling techniques. These axes can be combined, not treated as mutually exclusive choices.

### 5.1. Static schedules and token rates

In **Synchronous Dataflow (SDF)**, each firing consumes and produces a **fixed, known** number of tokens on its channels. This enables analyzing production/consumption ratios to find a steady repeating schedule.

For example:

```text
Producer P --(P emits 2 tokens/firing)--> Consumer C
Consumer C: takes 1 token/firing

Balanced schedule: run P once, C twice.
```

Assuming the edge has matching capacity and no other dependencies, this schedule preserves token counts over a cycle. In general SDF graphs, one must also solve balance equations across all edges, verify a valid schedule exists, check for deadlocks, and size buffers. An arbitrary graph does not necessarily admit a finite, consistent static schedule.

### 5.2. Dynamic schedules and node readiness conditions

In dynamic dataflow, production/consumption rates and active branches can depend on data:

```text
Filter:
  1 record in
  0 or 1 record out depending on condition
```

When emitted item counts are variable, full schedules cannot always be precomputed from topology alone. The scheduler must track tokens, dependencies, channels, state, and actual execution capacity.

For multi-input nodes, explicitly choose the **firing condition**: wait for one token from every edge, accept any input, pair by key, or wait for an entire window. Two runtimes can move the same node to `READY` at different times if they define readiness differently.

### 5.3. Fairness, blocking, and deadlock

A scheduler that only prioritizes new work can cause **starvation** on low-priority branches. Production systems typically need priority caps, quotas, or fairness policies.

Deadlocks can occur if:

- A dependency cycle consists solely of nodes waiting on each other without initial tokens/state.
- Two tasks hold resources while waiting for each other's resources.
- A worker in a small pool calls `join()` or `get()` waiting on another task queued in the **same pool** when no free workers remain.
- Bounded channels form a blocking cycle in implementation without a valid schedule or send/receive protocol.

In feedback loops, specify **initial tokens**, loop conditions, or progress mechanisms; the scheduler cannot infer a starting point from a drawing alone.

## 6. Common dataflow models and typical assumptions

The following models are not wholly mutually exclusive replacements for each other. A framework can combine multiple aspects, such as dynamic scheduling, bounded channels, and keyed state.

| Model / approach | Channels and data | State | Scheduling and completion |
| --- | --- | --- | --- |
| **Finite task DAG** | Dependency edges; each task usually yields one finite result | Stateless, or state scoped within a task | Tasks run once required inputs are ready; job completes when required outputs finish |
| **Synchronous Dataflow (SDF)** | Fixed, known token consumption/production rates | Can retain tokens/state across firings | Can statically analyze repeating schedules when graph is valid |
| **Kahn Process Networks (KPN)** | Single-writer/single-reader FIFO channels in standard model; blocking reads, non-blocking writes, theoretically unbounded queues | Each process holds local state | Processes advance as data is read; deterministic outputs under model conditions |
| **Dynamic/token-driven dataflow** | Emitted token counts can depend on data | Can hold per-task or keyed state | Fires dynamically when data conditions are satisfied |
| **Reactive Streams** | Multi-item streams per subscription; `request(n)` expresses demand; terminal signals | Depends on operators/library, not fully defined by protocol | Protocol defines signals and demand flow; executors and parallelism left to implementation |
| **`CompletableFuture` in Java** | Single completion value (or error) per future; chained via completion stages | External state may exist, but future API manages no checkpoints | Continuations trigger when dependencies complete; `Async` variants pick executors |

### 6.1. Caution with the KPN model

**Kahn Process Networks** is a theoretical model in which deterministic processes communicate over FIFO channels, **reads can block** until a token arrives, and **writes are assumed non-blocking** with unbounded channel capacity in the model.

Under model conditions (deterministic processes, proper read/write rules), observed results are deterministic regardless of scheduler interleaving. However, **unbounded** queues are a theoretical assumption; real machines have finite memory. Bounding buffers can affect progress and cause deadlocks if poorly designed. Therefore, one cannot directly transfer all theoretical KPN guarantees to a bounded-queue runtime.

### 6.2. Caution with the Reactive Streams model

Reactive Streams defines a signaling protocol between **Publisher**, **Subscriber**, and **Subscription**. This protocol specifies signal ordering and demand mechanics, yet **does not by itself determine** partitions, worker placement, checkpoints, or exactly-once external writes. Implementing libraries may add operators and their own schedulers.

`CompletableFuture` solves a different problem: dependencies among finite asynchronous results. A chain of futures forms a clear DAG, yet does not provide a `request(n)` mechanism for millions of events merely by chaining `thenApply`.

## 7. Stream joining: wrong assumption choices produce wrong results

Consider a system combining two sources:

```mermaid
flowchart LR
    O["Order events"] --> J["Join"]
    P["Payment events"] --> J
    J --> R["Emit paid order"]
```

Suppose:

```text
Order:   (O1, 100), (O2, 200)
Payment: (O2, paid), (O1, paid)
```

Joining by **arrival position** fails. Joining by **`orderId`** matches business semantics, yet requires managing pending-match state. If O1's payment arrives late, the runtime must know how long to hold state; if both sources are unbounded, it cannot wait forever for every order without timeouts, windows, or TTL policies.

Choices carry direct impact:

| Assumption | What does a wrong choice cause? | Rule that should exist |
| --- | --- | --- |
| Channels and ordering | Pairs O1 with O2's payment | Join by business key, not arrival time |
| State | Loses pending payments on restart | Durable/recoverable state and timeout/TTL |
| Scheduling | Fast branch overflows slow branch's buffer | Bounded buffers, demand/backpressure, and fairness |
| Delivery | Retried payment emits duplicate output | Deduplication or idempotent sink |
| Time | Late payment is dropped unintentionally | Explicit windows, watermarks, and late-event policies |

This example shows clearly: **channels determine how data moves and what guarantees apply; state remembers what has been seen; the scheduler decides when to combine and run computations**.

## 8. Java example: channel with demand and subscriber state

The code below uses `java.util.concurrent.Flow` and `SubmissionPublisher` on Java 17+ to illustrate **an async channel with bounded buffer**, **per-item requests**, and **subscriber local state**. It does not simulate distributed streaming or guarantee exactly-once processing.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ChannelStateSchedulerDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch finished = new CountDownLatch(1);

        try {
            try (SubmissionPublisher<Integer> source =
                     new SubmissionPublisher<>(executor, 8)) {

                source.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;
                    private int sum;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        subscription = s;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer value) {
                        sum += value; // Subscription-local state.
                        System.out.println("received=" + value + ", sum=" + sum);
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable error) {
                        System.err.println("error=" + error);
                        finished.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("completed, total=" + sum);
                        finished.countDown();
                    }
                });

                for (int i = 1; i <= 10; i++) {
                    source.submit(i);
                }

                source.close(); // Emit terminal completion after submitted items.
                if (!finished.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out");
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Save as `ChannelStateSchedulerDemo.java`, compile and run with JDK 17 or later:

```text
javac ChannelStateSchedulerDemo.java
java ChannelStateSchedulerDemo
```

Under normal conditions, the subscriber receives numbers 1 through 10 in the order of **one publisher / one subscription** and prints the final sum **55**.

Analyzing the three groups of assumptions in the program:

1. **Channels:** `SubmissionPublisher` uses async delivery and a per-subscriber buffer. Argument `8` is a suggested capacity; effective capacity may be rounded by the implementation. When the buffer fills and the subscriber falls behind, `submit` can block rather than accumulating data unboundedly. Real applications must still manage ingestion rates at the source layer.
2. **State:** variable `sum` lives inside the subscriber instance and serves only this run's sum. It is not durable across restarts, not partitioned by key, and has no checkpoints.
3. **Scheduling:** a single-thread executor runs async callbacks. `request(1)` bounds how many items the subscriber has currently requested; it does not promise that every part of the application holds only a single item in memory.

`onComplete` signals normal source completion for the subscription. If the subscriber calls `cancel()`, that stops receiving items, which is **not synonymous** with `onComplete`. If a callback throws an error, verify the `onError` path or how the library handles errors; do not assume every exception flows to the sink identically.

### Comparison with `CompletableFuture`

To perform a **single finite sum** based on dependencies, one could use:

```java
CompletableFuture<Integer> left = CompletableFuture.supplyAsync(() -> 20, executor);
CompletableFuture<Integer> right = CompletableFuture.supplyAsync(() -> 35, executor);
CompletableFuture<Integer> total = left.thenCombineAsync(
        right, Integer::sum, executor);
System.out.println(total.join()); // 55
```

Here `left` and `right` are **two one-off results**; `thenCombineAsync` waits for both to succeed and submits the combination step to the executor. There is no long-lived event buffer, no `onNext`, and no demand protocol. This snippet is **illustrative** using a pre-initialized `executor`; lifecycle management of the executor remains the enclosing program's responsibility.

## 9. Distributed execution complicates assumptions further

When nodes run across multiple machines, an edge can turn into network connections, queues, and durable storage. All three groups of assumptions must be examined across the network:

**For channels:** networks can lag, drop, duplicate, or reorder across paths; partitioning, ACKs, retries, and in-flight data bounds must be specified.

**For state:** must know which worker owns state, whether replication/checkpoints exist, partition rebalancing capability, and recovery procedures.

**For schedulers:** must place tasks near data when beneficial, balance load, retry after worker loss, preserve fairness, and respect non-movable sources/tasks.

For instance, scaling workers from 4 to 8 may speed up stateless `map`. Yet if 90% of events share one `customerId`, that customer's keyed state may still live on a single partition; the bottleneck remains. Splitting a hot key is only valid when the aggregation is **associatively combinable** while preserving semantics (e.g., counts within the same window), paired with a result-merging step.

For sinks with side effects, scheduler task retries after network errors can write data twice without idempotency. One cannot deduce **end-to-end exactly-once** solely from transport ACKs or engine checkpoints.

## 10. Assumption selection matrix by system need

| System need | Assumptions to design/verify | Risk if overlooked |
| --- | --- | --- |
| Single-run finite batch | DAG dependencies, EOF sources, sink completion, retry policy | Reporting success while unwritten work remains |
| High-throughput streaming | Bounded channels, demand/backpressure, capped concurrency | OOM, growing backlog, rising latency |
| Per-customer aggregation | Key partitioning, consistent state, hot-key handling | Races or lost/duplicated state data |
| Joining two async streams | Correlation key, buffering/TTL, windows, late events | Mis-pairing, dropped events, unbounded state growth |
| Fixed-cadence source | Can use fixed token-rate model for schedule analysis | Static schedule breaks if actual input rates vary |
| API-calling workflow | Futures/async dependencies, timeouts, I/O pools, idempotency | Deadlocks, thread exhaustion, or duplicate API calls |
| Recoverable distributed processing | Checkpoints, offsets, retries, sink transactions/idempotency | Corrupted state recovery or duplicate emissions |

There is no "strongest" configuration for all problems. For instance, strict global ordering often limits parallelism; keeping every event lossless may require durable queues; early result emission may require retraction/update support for late arrivals.

## 11. How to read a dataflow framework before using it

Read the runtime or library documentation with these questions:

1. **What is the edge unit?** Single value, token, batch, or event stream?
2. **What is channel capacity?** Bounded, unbounded, or configurable?
3. **At what scope is ordering guaranteed?** Subscription, source partition, key, task, or system-wide?
4. **What happens when downstream is slow?** Producer blocks, self-throttles, buffers grow, drops, or errors?
5. **What is the firing trigger?** All inputs ready, single item, demand, watermark, or timer?
6. **Who owns state?** Task, partition, key, shared service; is it synchronized and checkpointed?
7. **What if the job restarts?** Where does replay start, and when is state restored?
8. **How is scheduling done?** Fixed pool, event loop, work stealing, placement-aware, with fairness?
9. **When is it complete?** EOF, `onComplete`, all futures finished, or sink commit succeeded?
10. **What output guarantee holds?** At-most-once, at-least-once, or exactly-once within a stated scope?

Instrument matching metrics: `input_rate`, `output_rate`, `queue_depth`, `backpressure_time`, `scheduler_wait`, `task_run_time`, `state_size`, `checkpoint_duration`, `retry_count`, `late_events`, and `sink_errors` (exact names vary by framework).

## 12. Applied exercises

### Scenario A — Two pipelines, identical topology

Two apps both have `Source → Map → Sink`. App X uses synchronous calls; App Y uses a bounded 1,000-item queue and a dedicated sink executor. When the sink slows to half speed, what happens?

**Suggested answer:** In X, the producer slows down directly along the synchronous call path. In Y, the producer can temporarily run fast while buffers fill, yet once the queue is full the chosen policy applies: wait, drop, reject, or spill durably. Having a queue does not by itself increase sink throughput.

### Scenario B — Keyed counter

Two workers both process `customerId=C1` events, each keeping a local `count` variable. A dashboard reads the count from an arbitrary worker.

**Suggested answer:** The result does not reflect C1's total. Route the same key to a single state owner, or use partial aggregation with a well-defined merge step plus retry/dedup handling.

### Scenario C — Static execution

Node A always emits **3 tokens/firing**, node B consumes **2 tokens/firing**. How many runs of A and B balance token counts on an edge if there are no initial tokens or other dependencies?

**Suggested answer:** Two runs of A emit 6 tokens; three runs of B consume 6 tokens. A balanced firing-count ratio A:B is **2:3**; still verify exact ordering, buffers, and any other edges in the graph.

### Scenario D — Retry after crash

A task successfully sent an invoice-creation request to an API, then crashed before writing its checkpoint. The scheduler reruns the task on recovery.

**Suggested answer:** A duplicate invoice may be created. Use idempotency keys, transactions, or reconciliation per API contract; checkpoints and retries alone do not guarantee once-only side effects.

### Scenario E — Idle stream

A subscriber receives no `onNext` for 10 minutes, yet has not received `onComplete`, `onError`, or cancellation.

**Suggested answer:** The source cannot be assumed finished. It may temporarily have no data, be backpressured, or be waiting for demand; inspect subscription state, sources, metrics, queues, and network health.

## 13. Summary

A dataflow graph describes only part of a program's behavior. **Channels** determine how data moves between nodes and under what bounds or guarantees; **state** determines what information persists across runs and how it recovers; **schedulers** determine which nodes fire, where, and when.

When designing or evaluating a dataflow model, lay these three groups of assumptions side by side. For example, joining two distributed streams by key simultaneously requires channels ensuring proper routing, state to retain waiting items, and a scheduler that fires when join conditions hold. Making these assumptions explicit helps choose properly among finite DAGs, static dataflow, token-driven runtimes, `CompletableFuture`, and Reactive Streams while avoiding ordering bugs, overload, lost state, and duplicate side effects in production.

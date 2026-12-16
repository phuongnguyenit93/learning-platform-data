# Ordering Within a Channel and Ordering Across Multiple Channels

> **Key idea:** In dataflow, a single channel can preserve element order under its contract, yet **multiple independent channels do not automatically form a global order**. A dependency graph specifies only **must-happen-before** relationships; tasks without dependencies may execute or be observed in multiple valid orders.

This lesson belongs to the **Execution Semantics** chapter of **DATAFLOW_PROGRAMMING**. Understanding ordering properly is essential to designing pipelines, stream joins, task scheduling, backpressure, and distributed processing using tools like `CompletableFuture` or Reactive Streams without accidentally corrupting data.

## 1. Opening Scenario: Two Sources Reaching One Join Point

Suppose a system receives two event channels for an order:

- Channel **A – payment**: `A1 = PaymentInitiated`, followed by `A2 = PaymentConfirmed`.
- Channel **B – inventory**: `B1 = StockChecked`, followed by `B2 = StockReserved`.

Within each channel, we expect an order's events to preserve their natural sequence. However, payment and inventory can run concurrently:

~~~mermaid
flowchart LR
    A1["A1: Payment initiated"] --> A2["A2: Payment confirmed"]
    B1["B1: Stock checked"] --> B2["B2: Stock reserved"]
    A2 --> J["Join: order eligible?"]
    B2 --> J
    J --> O["OrderReady"]
~~~

If A and B have no cross-channel dependency edges before the join point, the runtime can observe:

~~~text
Run 1: A1 → A2 → B1 → B2
Run 2: B1 → A1 → B2 → A2
Run 3: A1 → B1 → A2 → B2
~~~

All three sequences satisfy the constraints **A1 before A2** and **B1 before B2**. You cannot infer that A2 always precedes B2 or vice versa merely from branch positions in the diagram.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **emission order**, **delivery order**, **processing start order**, **completion order**, and **output observation order**.
2. State when a channel can preserve FIFO and why asynchronous processing can reorder outputs.
3. Read a dataflow graph as a set of **partial order** relationships.
4. Pick `merge`, `concat`, `zip`, `join`, or a barrier suited to ordering requirements.
5. Design ways to preserve business-meaningful ordering in streaming or distributed systems.

## 2. What Does "Channel" Mean in Dataflow?

A **channel** is a logical link carrying data from a source node's output to a consuming node's input. Depending on the model, a channel can be implemented via queues, streams, mailboxes, network connections, or direct data handoffs.

Example pipeline:

~~~mermaid
flowchart LR
    S["Read order"] -->|"Channel C1: Order"| V["Validate"]
    V -->|"Channel C2: ValidOrder"| P["Calculate price"]
    P -->|"Channel C3: Quote"| O["Emit result"]
~~~

Each edge can carry one element, a multi-element stream, or a completion signal. **There is no universal rule forcing every dataflow system to guarantee FIFO.** Read the contracts of the channel, operators, and runtime.

An element passing through a system typically experiences distinct points in time:

| Term | Question | Automatically matches other timestamps? |
| --- | --- | --- |
| **Emit/publish** | When does the source put the element into the channel? | No |
| **Receive/deliver** | When is the element delivered to the consumer? | No |
| **Start processing** | When is the processing task scheduled to run? | No |
| **Finish processing** | When does the task finish producing the result? | No |
| **Observe output** | When does downstream see the result? | No |

This explains a common fallacy: **"A was received before B, therefore A definitely finishes before B."** That conclusion only holds if the pipeline enforces sequential processing and ordered output publication.

## 3. Ordering Within a Channel: FIFO and Its Conditions

### 3.1. Which Order Does FIFO Promise?

**FIFO** (*First In, First Out*) means elements admitted earlier are emitted earlier **according to a specific observation point and contract**.

If the same producer sequentially writes `x1`, `x2`, `x3` into a FIFO channel, a consumer reading sequentially from that channel observes:

~~~text
Producer: x1 → x2 → x3
                 │
                 ▼
FIFO channel: [x1, x2, x3]
                 │
                 ▼
Consumer: x1 → x2 → x3
~~~

However, clarify that "in" refers to when **the channel accepts** the element, not necessarily when a producer begins calling the send API. With multiple concurrent producers, the channel must pick or record some acceptance order; there is no single "natural" order from the producers' viewpoint.

**Conditions typically requiring verification:**

- **Does the channel specify FIFO?** A FIFO queue differs from independent network paths or systems permitting redelivery/retries.
- **At what scope does order apply?** One subscription, one partition, one business key, or an entire topic?
- **How many producers?** Concurrent writes can establish an acceptance order different from call initiation order.
- **How many consumers?** Multiple workers may receive in FIFO order yet finish processing out of order.
- **Are there async operators or retries?** These can change output order.

**Remember:** channel FIFO is a property of **data admission/delivery**, not automatically a property of end-to-end pipeline completion times.

### 3.2. Received in Order Yet Completed Out of Order

A consumer receives `x1` before `x2` and dispatches both to parallel tasks:

| Element | Arrival time | Processing duration | Completion time |
| --- | ---: | ---: | ---: |
| `x1` | 0 ms | 100 ms | 100 ms |
| `x2` | 10 ms | 10 ms | 20 ms |

If downstream receives results **as soon as tasks complete**, it will observe `x2` before `x1` despite the FIFO input channel.

~~~mermaid
flowchart TD
    I["FIFO input: x1 → x2"] --> F["Fan-out to two tasks"]
    F --> A["x1: 100 ms"]
    F --> B["x2: 10 ms"]
    A --> O["Results by completion time"]
    B --> O
~~~

To preserve output order, process sequentially, use order-preserving operators, or attach a `sequenceNumber` and resequence before emitting. The last option requires a **buffer** to hold early results while waiting for lower sequence numbers.

### 3.3. Signal Ordering in Reactive Streams

In the Reactive Streams protocol, signals to **one `Subscriber` on one `Subscription`** must be emitted **serially (serialized)**, even when multiple threads are involved. `onNext` signals on the same subscription may not overlap concurrently.

This does **not** mean:

- Different subscriptions share a global order.
- Outputs of async transforms always preserve input order.
- All callbacks run on a fixed thread.
- External sources or the whole pipeline automatically guarantee business order.

For example, a `flatMap`-style operator can allow multiple elements to process concurrently and emit results as they finish; whereas a `concatMap`-style operator normally processes and emits in source element order, trading off concurrency to wait on prior inner streams.

## 4. Ordering Across Channels: Only Declared Relationships Exist

Suppose channel A emits `A1, A2` in order and channel B emits `B1, B2`:

~~~text
Channel A: A1 ─────────► A2
Channel B: B1 ─────────► B2
~~~

Without cross-channel constraints, we only know:

- `A1 ≺ A2`
- `B1 ≺ B2`

Here `≺` means **must occur before under the system's guaranteed relation**. We **do not know** whether A1 comes before or after B1, nor whether A2 comes before or after B2.

With four elements across two chains of length two, there are **6 interleavings** preserving each chain's internal order:

~~~text
1. A1 A2 B1 B2
2. A1 B1 A2 B2
3. A1 B1 B2 A2
4. B1 B2 A1 A2
5. B1 A1 B2 A2
6. B1 A1 A2 B2
~~~

An executor or distributed system can realize different interleavings across runs. **Identical input data does not guarantee identical interleaving** without additional coordination mechanisms.

### 4.1. Partial Order

A dataflow graph expresses **dependency constraints**, not necessarily a single sequential list.

If node C requires both A and B's results, we have:

~~~mermaid
flowchart TD
    S["Input data"] --> A["Branch A"]
    S --> B["Branch B"]
    A --> C["Node C"]
    B --> C
~~~

Relationships that must hold:

- `S ≺ A` and `S ≺ B`: without source data, neither branch can process that data.
- `A ≺ C` and `B ≺ C`: C only has both required results after A and B provide their outputs.
- Neither `A ≺ B` nor `B ≺ A` holds unless the model adds edges or extra rules.

For a finite directed acyclic graph (DAG), a **topological order** lists nodes respecting every edge constraint. A DAG can have **multiple valid topological orders**, corresponding to different schedules. It is neither a concrete runtime schedule nor a guarantee of parallel execution.

### 4.2. Causal Ordering (*happens-before*)

In concurrent systems, **happens-before** describes when one event must causally/synchronization-wise precede another.

If A produces data needed by B, A must **supply that data** before B consumes it. If two events have no dependency path or synchronization link, do not impose an ordering between them based merely on wall clocks or observed log order.

Specifically, **a dataflow graph**, **message send/receive order**, and **language memory-model happens-before** are related yet distinct concepts. When sharing state across Java threads, still apply proper synchronization rules; an arrow in a diagram does not replace memory-safety guarantees.

## 5. How Do Multi-Channel Join Points Determine Order?

Merely seeing two arrows pointing into one node is **not enough** to know output order. You must specify the stream-combining operator.

| Operator / coordination | Emission condition | Output ordering to understand |
| --- | --- | --- |
| **Merge** | Element available from any source | Sources interleave by readiness/schedule; no default global order |
| **Concat** | Process prior source completely, then next source | All of source A before source B, per each source's contract |
| **Zip** | Each source has its `i`-th element | Pairs `(Ai, Bi)` by **position**, typically waiting on the slower side |
| **Combine latest** | Each source has at least one value, then either updates | Combines **latest values**; does not match by key |
| **Keyed join** | Records satisfy key and window conditions | Joins by key such as `orderId`; output order depends on conditions and state |
| **All-of / barrier** | All required tasks complete | Unlocks next step once dependencies finish; forces no branch completion order |
| **First completed / race** | One source/task completes | Usually picks whichever finishes first, possibly an error; does not wait for all |

### 5.1. Merge Does Not Guarantee Global Order

~~~mermaid
flowchart LR
    A["A1 → A2"] --> M["MERGE"]
    B["B1 → B2"] --> M
    M --> O["Combined stream"]
~~~

If both sources preserve internal order and the merge operator preserves per-branch order, output can be any of the six interleavings from Section 4. However, **ordering guarantees must be verified against the library/operator**. A source branch already reordered upstream by async processing can feed pre-shuffled results into the merge.

Do not attach "newest event" or "true business order" semantics to post-merge emission order.

### 5.2. Concat Establishes Order Between Sources

If you need to **finish all of A before starting B**, choose sequential concatenation:

~~~text
A:      A1 A2 |
B:             B1 B2 |
Concat: A1 A2 B1 B2 |
~~~

This establishes clear order at the cost of losing concurrency between A and B. If A is an infinite stream that never completes, B may **never get a turn**. Thus `concat` fits only when sequential chaining and source lifecycles are well-defined.

### 5.3. Zip Preserves Positional Order, Not Business Keys

Suppose:

~~~text
Payment:   (order=11, PAID)  (order=12, PAID)
Inventory: (order=12, READY) (order=11, READY)
~~~

Positional `zip` will pair the two streams as:

~~~text
((11, PAID), (12, READY))   ← WRONG order
((12, PAID), (11, READY))   ← WRONG order
~~~

To know when an order is both paid **and** in stock, use **keyed join by `orderId`**, not zip. When joining, completion times for each order can differ: order 12 might become ready before order 11 even though order 11's payment arrived first.

### 5.4. Barriers Constrain Firing Conditions, Not Branch Speeds

~~~mermaid
flowchart LR
    A["Task A"] --> J["Barrier"]
    B["Task B"] --> J
    C["Task C"] --> J
    J --> D["Task D"]
~~~

D fires once its required dependencies are ready. A, B, and C can complete in any order consistent with their own dependencies. D need not know whether A finished before B or vice versa if the combination does not require that order.

## 6. Java 17 Example: Dependency Order with `CompletableFuture`

`CompletableFuture` models **the result of one task**. A `thenApplyAsync` chain has explicit dependencies; independent chains can interleave execution times.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ChannelOrderingDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            // Logical channel A: A2 must wait for A1's result.
            CompletableFuture<Integer> channelA =
                CompletableFuture.supplyAsync(
                    () -> stage("A1", 10), pool)
                .thenApplyAsync(
                    x -> stage("A2", x + 1), pool);

            // Logical channel B: B2 must wait for B1's result.
            CompletableFuture<Integer> channelB =
                CompletableFuture.supplyAsync(
                    () -> stage("B1", 20), pool)
                .thenApplyAsync(
                    x -> stage("B2", x + 2), pool);

            // Join point: waits for results of both chains.
            CompletableFuture<Integer> total =
                channelA.thenCombine(channelB, Integer::sum);

            System.out.println("Total = " + total.join());
            // Always 33 when both chains succeed:
            // A1=10 → A2=11; B1=20 → B2=22; 11+22=33.
        } finally {
            pool.shutdown();
        }
    }

    static int stage(String label, int value) {
        System.out.println(label + " running on "
            + Thread.currentThread().getName());
        return value;
    }
}
~~~

**What is guaranteed in this example:**

- `A1` finishes successfully before **A2** can use A1's value.
- `B1` finishes successfully before **B2** can use B1's value.
- `total` computes only when **both `channelA` and `channelB`** have values.
- There is no mandatory order between **A1 and B1**, **A2 and B1**, or **A2 and B2**. Log line order can change across runs.

`thenCombine` uses the values of **the exact two futures passed in**, giving a stable arithmetic result even when branches finish in different orders. This exemplifies **not forcing unnecessary ordering** when computation can rely on data dependencies.

### 6.1. When Business Logic Truly Requires B After A

If B depends on A's output, add a dependency edge:

~~~java
CompletableFuture<Integer> a =
    CompletableFuture.supplyAsync(() -> stage("A", 10), pool);

CompletableFuture<Integer> b =
    a.thenApplyAsync(valueFromA ->
        stage("B", valueFromA * 2), pool);
~~~

Here `B` always waits for `A` to succeed before firing. This dependency carries business meaning; the trade-off is that B can no longer execute concurrently with A.

### 6.2. `CompletableFuture` Does Not Preserve Order Across Sibling Callbacks

Two independent callbacks registered on the **same** future should not be assumed to execute in **registration order**:

~~~java
CompletableFuture<Integer> source =
    CompletableFuture.supplyAsync(() -> 7, pool);

CompletableFuture<Integer> left =
    source.thenApplyAsync(x -> x + 1, pool);

CompletableFuture<Integer> right =
    source.thenApplyAsync(x -> x * 2, pool);
~~~

Both `left` and `right` depend on `source`, not on each other. To run sequentially, build an explicit dependency chain.

If one branch throws an exception, dependent futures may complete exceptionally; `join()` may throw `CompletionException`. Timeouts, retries, cancellation, and handling still-running tasks must be designed explicitly, not inferred from graph order.

## 7. Reactive Streams Example: `merge`, `concat`, and Order-Preserving Operators

Project Reactor is a reactive programming library with `Flux` (multiple elements) and `Mono` (0 or 1 element). The example below requires the `reactor-core` dependency and corresponding imports:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import java.time.Duration;

Flux<String> a = Flux.just("A1", "A2");
Flux<String> b = Flux.just("B1", "B2");

// Merge: allows interleaving elements from sources.
Flux<String> merged = Flux.merge(a, b);

// Concat: emits all of a before emitting b.
Flux<String> sequential = Flux.concat(a, b);

// Zip: pairs positionally from both sources.
Flux<String> paired =
    Flux.zip(a, b, (x, y) -> x + "/" + y);

// Async tasks can complete out of order.
Flux<Integer> parallelResults =
    Flux.just(1, 2, 3)
        .flatMap(i ->
            Mono.delay(Duration.ofMillis((4 - i) * 40L))
                .map(tick -> i));

// Preserve source order by processing one inner publisher at a time.
Flux<Integer> orderedResults =
    Flux.just(1, 2, 3)
        .concatMap(i ->
            Mono.delay(Duration.ofMillis((4 - i) * 40L))
                .map(tick -> i));
~~~

**How to read this accurately:**

- `sequential` emits `A1, A2, B1, B2` if both sources emit internally in that order and complete normally.
- `paired` produces `A1/B1` then `A2/B2`; the operator knows nothing about `orderId`.
- `merged` combines two streams without assigning them a shared business order. With two synchronous `Flux.just` sources, empirical output may look stable; never treat that as a general guarantee for async sources.
- `flatMap` allows multiple inner tasks to run concurrently, so later elements can emit before earlier ones depending on completion timing.
- `concatMap` waits to process each inner publisher in input order, preserving output order here. This reduces concurrency and can increase wait latency.

These are **pipeline declaration patterns**; `Flux` instances only execute when subscribed to by a consumer. The `Mono.delay` durations create potential out-of-order completion for demonstration, without guaranteeing absolute schedules across every environment.

An intermediate option in Reactor is `flatMapSequential`: it subscribes/processes inner sources concurrently while **emitting results in the order** of outer sources. Maintaining order requires buffering results from branches that finish early.

## 8. Data Ordering in Distributed Systems

### 8.1. Per-Partition Order Does Not Equal System-Wide Order

A partitioned queue/log can guarantee order by **per-partition offset**:

~~~text
Partition P0: event-1 → event-3 → event-6
Partition P1: event-2 → event-4 → event-5
~~~

We have ordering within P0 and within P1, yet cannot deduce whether `event-3` precedes or follows `event-4` in a global order without cross-partition coordination.

To route changes for the **same order** into the same ordered processing lane, partitioning by `orderId` is a common design. Still, verify producer, broker, and consumer guarantees, retries, rebalancing, and async downstream paths. Keyed partitioning **does not automatically preserve** end-to-end order if downstream splits tasks into parallel workers and emits upon completion.

### 8.2. Event Time Differs from Processing Time

Suppose two events are recorded at the source:

| Event | `eventTime` (occurrence time) | Processor arrival time |
| --- | --- | --- |
| `E1` | 10:00:01 | 10:00:05 |
| `E2` | 10:00:02 | 10:00:03 |

The processor **receives E2 before E1**, yet `eventTime(E1) < eventTime(E2)`. When computing by event time, use windows, watermarks, or temporary holding state rather than relying solely on arrival order.

**Watermarks** typically signify event-time progress where the system estimates older data has largely arrived. They help decide when to finalize windows, yet **are not an absolute promise that late data will never arrive**, unless the engine provides stronger guarantees. Lateness tolerances and late-data handling must be defined by the application.

### 8.3. Sequence Numbering and Gap Detection

When business order must be preserved, attach monotonically increasing `sequenceNumber` values **per key**:

~~~text
orderId=42, seq=10  →  accept
orderId=42, seq=12  →  hold temporarily, missing seq=11
orderId=42, seq=11  →  accept, emit seq=11 then seq=12
~~~

Specify:

- **Who assigns sequence numbers?** A mechanism must prevent two producers from issuing duplicate numbers for the same key.
- **Scope of sequence numbers?** Per order, per partition, or per source?
- **How long to wait on gaps?** If `seq=11` never arrives, holding `seq=12` forever causes stalls.
- **Buffer bounds?** Require timeouts, missing-element policies, and backpressure.
- **Can retries send duplicates?** Use deduplication or idempotent handling.

Sequence numbering is a design tool; it does not solve these issues without operational state and policies.

## 9. How Ordering, Backpressure, and Performance Interact

Demanding "all outputs in strict order" can reduce throughput if an earlier element runs slower than later ones (**head-of-line blocking**).

For example, a pipeline with inputs `1, 2, 3`:

~~~text
Task 1: ──────────────────────── done
Task 2: ───── done
Task 3: ─────── done
~~~

If emitting upon completion, downstream may see `2, 3, 1`. If forced to emit in `1, 2, 3` order, the system must buffer 2 and 3 until 1 finishes. Outputs are **ordered**, at the cost of extra latency and buffer memory.

When multiple input channels merge, choose a policy:

| Goal | Possible choice | Trade-off |
| --- | --- | --- |
| Prioritize throughput, no global order needed | Merge and process concurrently | Interleaving across sources is unpredictable |
| Preserve single-channel order | `concatMap`/sequential queue, or resequencing | Waits on slow elements; higher latency |
| Preserve per-key order | Partition by key, one queue per key | Hot keys cause load skew |
| Only need complete data to compute | Keyed join/barrier | Holds waiting state; needs missing-input timeout |
| Sources running at different speeds | Demand/backpressure, bounded buffers | Must tune load limits and overload behavior |

In Reactive Streams, `Subscription.request(n)` expresses **how many more elements may be sent** based on consumer demand—**not** ordering across subscriptions or a rate cap of `n` elements/second. External push sources that cannot slow down on demand alone may need buffers, durable queues, or overload policies.

## 10. Common Pitfalls and Verification Checklist

| Pitfall | Consequence | Design / verification approach |
| --- | --- | --- |
| "FIFO channel means FIFO outputs" | Parallel tasks complete out of order | Separate delivery order from completion/output order |
| "Two arrows into one node share an order" | Results depend on schedule | Document explicit merge/join/barrier contracts |
| Zipping two streams by `orderId` | Mismatches orders on missing/reordered items | Keyed join with window and TTL |
| Relying on callback order of sibling branches | Race conditions, unstable logs | Add real dependencies or assemble results properly |
| Assuming "latest arrived is newest" | Overwrites newer state with stale event | Versioning, sequences, event time, or state machine |
| Enforcing global order everywhere | Bottlenecks, head-of-line stalls | Preserve order per key when business allows |
| Unbounded resequencing buffer | Memory exhaustion on dropped items | Bound buffers, timeouts, load shedding |
| Using cross-machine clocks alone for causality | Wrong conclusions due to clock skew | Use dependencies, sequences, or proper sync |
| Assuming retries keep order everywhere | Duplicates, late records | Rely on transport contracts, dedup, and idempotency |

### Design Checklist

Before picking operators or schedulers, record:

1. Is the required order **emission, delivery, completion, or state-update order**?
2. Does the ordering guarantee apply to **one channel, one key, one partition, or the whole system**?
3. Are there **business dependencies** requiring edges between branches?
4. Does the join point use **merge, concat, zip, latest, keyed join, or barrier**?
5. Can elements be missing, late, duplicated, or out of order?
6. If one element stalls, may subsequent data overtake it?
7. If waiting is required, what are the buffer caps, timeouts, and overload policies?

## 11. Practice Exercise: Enumerating Valid Execution Schedules

Consider two channels:

~~~text
A1 → A2
B1 → B2
~~~

The system adds one causal constraint: **A1 must occur before B2**.

**Tasks:**

1. Draw the dependency graph.
2. List all valid total orders for the four tasks.
3. Explain why logs can differ even when every constraint holds.
4. If you must guarantee `A2` before `B1`, what would you change?

<details>
<summary>Reference Solution</summary>

~~~mermaid
flowchart TD
    A1["A1"] --> A2["A2"]
    B1["B1"] --> B2["B2"]
    A1 --> B2
~~~

The constraints are `A1 ≺ A2`, `B1 ≺ B2`, and `A1 ≺ B2`. There are **5** valid orders:

~~~text
1. A1 A2 B1 B2
2. A1 B1 A2 B2
3. A1 B1 B2 A2
4. B1 A1 A2 B2
5. B1 A1 B2 A2
~~~

The sequence `B1 B2 A1 A2` is invalid because `B2` appears before `A1`.

Runs can differ because the scheduler only needs to pick any node **ready according to dependencies**. To ensure `A2` precedes `B1`, add edge `A2 → B1` or an equivalent synchronization barrier matching business needs. Doing so imposes a stricter sequence and reduces concurrency.

</details>

### Quick Self-Check

1. **Does FIFO in a channel guarantee processing completion order?** No, if processing runs concurrently or publishes results out of order.
2. **Between two independent channels A and B, does A1 or B1 run first?** Undetermined from the graph alone.
3. **Which operator emits all of A before B?** An appropriate form of `concat`/sequential chaining, provided A can terminate.
4. **Why can't `zip` replace a keyed join by `orderId`?** Zip pairs by position; join pairs by correlation key.
5. **Does `thenCombine` force two futures to complete in declaration order?** No. It combines results once both futures are ready.
6. **Why don't watermarks completely eliminate late events?** They are estimates/indicators of event-time progress per engine contract; systems still need late-data policies.

## 12. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **Channel / edge** | Path carrying data or dependencies from one node to another |
| **FIFO** | Preserves admission order of elements within contract scope |
| **Emission order** | Order in which a source emits elements |
| **Delivery order** | Order in which a consumer receives elements |
| **Completion order** | Order in which tasks finish |
| **Partial order** | Set of "must precede" constraints without ordering every pair |
| **Topological order** | A DAG node listing respecting all edges |
| **Happens-before** | Causal/synchronization relation between events |
| **Merge** | Combines elements from multiple streams as they become ready |
| **Concat** | Chains sources sequentially |
| **Keyed join** | Matches records by correlation key |
| **Resequencing** | Reordering outputs based on sequence numbers |
| **Head-of-line blocking** | Slow element stalling subsequent elements |
| **Event time** | Time the event occurred per source data |
| **Processing time** | Time the processor handles/observes the data |
| **Watermark** | Event-time progress indicator for window processing |

## 13. Conclusion

A channel preserves order only when **the channel's and processing steps' contracts** guarantee it; FIFO reception can still yield out-of-order completion if tasks run concurrently. Across multiple channels, dataflow usually defines only a **partial order** via dependencies. Never assume a global order by default.

Sound design identifies **the ordering scope meaningful to business logic**, picks appropriate combining operators, attaches keys or sequence numbers when needed, and bounds waiting state. Understanding these constraints lets you leverage parallelism, backpressure, and distributed execution while preserving data semantics.

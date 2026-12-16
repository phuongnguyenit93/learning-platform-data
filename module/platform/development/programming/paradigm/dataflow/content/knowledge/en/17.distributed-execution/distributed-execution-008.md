# Synchronizing Branches with Different Speeds or Progress

In a dataflow graph, a source is often split into multiple branches for parallel processing. Each branch may call different services, read separate partitions, apply distinct transformations, or maintain separate state. When branches converge at a fan-in operator, their speeds and progress can differ substantially. Branch A may process thousands of events per second while branch B waits on I/O; one partition may have reached event time 10:10 while another is still at 10:04.

**Branch synchronization** defines when and under what rules results from multiple inputs are allowed to combine, emit, or checkpoint. Some problems must wait for every branch to reach the same boundary; some only match events by key/window; others accept the latest known value from each branch. Choosing the wrong semantics can drop data, join mismatched versions, grow buffers without bound, or stall the entire pipeline behind the slowest branch.

This lesson belongs to the **Distributed Execution** chapter of the `DATAFLOW_PROGRAMMING` module. It covers fan-in, barriers, checkpoint alignment, watermark alignment, backpressure, buffering, progress tracking, slow or idle branches, timeouts, and demonstrations in Java 17, `CompletableFuture`, and Reactor.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why branches in the same graph can advance at different speeds.
2. Distinguish synchronization by barrier, by key/window, by latest value, and by quorum.
3. Choose fan-in semantics matching business requirements.
4. Explain how fast branches get buffered while waiting for slow branches.
5. Distinguish checkpoint barriers from event-time watermarks.
6. Describe checkpoint alignment and the impact of unaligned checkpoints.
7. Use backpressure, bounded buffers, and concurrency limits to control skew.
8. Track each input's progress via offsets, sequences, watermarks, or epochs.
9. Handle idle branches, timeouts, failures, retries, and late data.
10. Write Java 17 and Reactor examples demonstrating different fan-in patterns.

## 2. Why Do Branches Have Different Progress?

After a fan-out operation, branches can differ in:

- **Processing speed:** events per second, CPU, or operator throughput.
- **I/O latency:** one branch waits longer on a database/API or broker.
- **Volume:** uneven event counts assigned per partition.
- **Key skew:** a hot key consumes more resources than other keys.
- **Backpressure:** downstream requests less data, slowing upstream down.
- **Errors and retries:** one branch retries while others move ahead.
- **Watermarks:** event timestamps or event-time progress differs across inputs.
- **Resources:** workers, network, disk, and state stores carry uneven load.

~~~mermaid
flowchart LR
    S["Source"] --> F["Fan-out"]
    F --> A["Branch A<br/>fast"]
    F --> B["Branch B<br/>slow I/O"]
    F --> C["Branch C<br/>skewed keys"]
    A --> J["Fan-in"]
    B --> J
    C --> J
    J --> O["Combined output"]
~~~

Suppose A processes 1,000 events/s, B processes 100 events/s, and C processes 500 events/s. If the fan-in requires one result from all three branches for the same batch, B dictates the output rate. While waiting for B, data from A and C can accumulate in buffers.

This is not necessarily a bug. It is a direct consequence of the chosen synchronization semantics. Problems arise when buffers are unbounded, timeout policies are missing, or the pipeline lacks visibility into which branch is lagging.

## 3. Choose Fan-In Semantics Before Choosing Synchronization Mechanisms

Not every fan-in needs to wait for every branch. First define what the output means.

| Fan-In Type | Rule | Example |
| --- | --- | --- |
| **Strict barrier / all-of** | Wait for all required inputs to reach the same boundary | Finalize a daily batch once all three sources arrive |
| **Keyed join** | Match records with the same key and correlation condition | Match order with payment by `orderId` |
| **Window join** | Match events within the same window or time interval | Match clicks and impressions within 5 minutes |
| **Latest-value** | Emit snapshots from each branch's latest known value | Multi-service status dashboard |
| **Quorum** | Wait for a minimum count of inputs | Read from 3 replicas, wait for 2 responses |
| **Merge / interleave** | Emit each event as soon as any branch has data | Merge logs from multiple sources |

### 3.1. Strict Barrier

A barrier establishes a common boundary. An epoch or batch result is emitted only when every required branch has reached that barrier.

This fits cases where branches construct pieces of a single consistent result. For example, a daily report needs orders, payments, and refunds from the same snapshot.

The drawback is that fast branches must wait for slow branches. If one branch never reaches the barrier, the pipeline cannot finish the epoch.

### 3.2. Keyed Join and Window Join

A keyed join does not necessarily wait for an entire branch to finish. It waits for records sharing a key or join condition to appear.

For example, `OrderCreated` with `orderId` `O-7` can join with `PaymentConfirmed` with `orderId` `O-7`. If payment arrives late, order state must be retained until matched or expired by timeout.

A window join pairs events within a time interval. Event time, watermarks, allowed lateness, and state cleanup must be defined.

### 3.3. Latest-Value

For a dashboard, branches may not need to represent the exact same instant. The system only needs the latest known status of each service.

These semantics can emit a snapshot whenever any branch updates, though outputs may mix values from slightly different times. Outputs should include each branch's timestamp/version so consumers understand data freshness.

### 3.4. Quorum

Quorum allows proceeding once a minimum threshold of responses arrives, such as 2 out of 3 replicas. Remaining branches can be ignored or absorbed later to update results.

Quorum fits replicated data or redundant sources. Do not use it for business-critical mandatory branches, such as required audits or payment confirmations.

## 4. Tracking Progress Separately for Each Input

To synchronize accurately, a coordinator needs to know where each branch stands. A progress record may contain:

- `inputId`: identifier of the branch or partition.
- `epoch`: current batch/checkpoint epoch.
- `offset`: read or acknowledged position.
- `sequence`: last applied sequence number.
- `watermark`: event-time progress.
- `lastActivity`: last time the branch emitted a progress signal.
- `status`: active, idle, failed, or completed.

~~~mermaid
flowchart TD
    A["Input A progress"] --> C["Coordinator"]
    B["Input B progress"] --> C
    D["Input C progress"] --> C
    C --> E{"All required inputs<br/>reached target epoch?"}
    E -->|"No"| W["Wait / buffer / apply policy"]
    W --> C
    E -->|"Yes"| F["Release barrier"]
~~~

A progress vector can be represented as:

~~~text
epoch = 12
A: offset=8400, watermark=10:10:00, status=ACTIVE
B: offset=2100, watermark=10:07:00, status=ACTIVE
C: offset=3900, watermark=10:10:00, status=ACTIVE
~~~

If watermark alignment is required, overall progress is typically bounded by the active input with the lowest watermark. If checkpoint barriers are used, the coordinator tracks barriers per input rather than comparing timestamps alone.

Do not use a single `lastUpdated` field to represent every kind of progress. Offsets, sequences, watermarks, and checkpoint epochs have different meanings.

## 5. Barriers and Checkpoint Alignment

Checkpoint barriers mark snapshot boundaries within data streams. For multi-input operators, barriers from all inputs must be coordinated to snapshot state consistently.

### 5.1. Aligned Checkpoints

In the common aligned checkpoint model:

1. An operator receives barrier epoch N from one input.
2. The operator records or marks that input as having reached barrier N.
3. Inputs that have already delivered the barrier may be temporarily blocked at the operator.
4. Remaining inputs keep running until their barrier N arrives.
5. Once all inputs reach the same barrier, the operator snapshots state.
6. The operator forwards the barrier downstream and resumes processing.

~~~mermaid
sequenceDiagram
    participant A as Fast input A
    participant B as Slow input B
    participant J as Two-input operator
    participant S as Snapshot store
    A->>J: Records before barrier N
    A->>J: Barrier N
    Note over J: Hold input A after barrier
    B->>J: More records before barrier N
    B->>J: Barrier N
    J->>S: Snapshot operator state
    J->>A: Release input A
    J->>B: Release input B
    J->>J: Forward barrier N
~~~

While waiting for the slow input, data from fast inputs may queue in channels or buffers. This waiting period is called alignment delay.

### 5.2. Unaligned Checkpoints

Some runtimes support unaligned checkpoints to cut alignment wait times under heavy backpressure or severe input skew. Instead of waiting for every channel to deliver the same barrier before snapshotting, the runtime snapshots in-flight data in channels/buffers alongside operator state.

Advantages:
- Can prevent slow branches from prolonging checkpoint times.
- Helpful when channels hold heavy queued data.

Trade-offs:
- Checkpoints can be larger because in-flight data must be persisted.
- Recovery is more complex and depends on runtime semantics.
- Not all engines or operators support the same mechanism.

Aligned and unaligned are two consistent checkpointing strategies; the choice depends on runtime, load, and storage cost.

### 5.3. Checkpoint Barriers Are Not Watermarks

- **Checkpoint barriers** mark consistent boundaries of state and processing positions.
- **Watermarks** represent event-time progress and determine when windows are eligible to emit results or clean up.

An input may have received checkpoint barrier N while its watermark remains low. Conversely, a watermark may advance far ahead while a checkpoint barrier has not yet arrived. Never substitute one signal for the other.

## 6. Watermark Alignment Across Branches

For operators processing event time across multiple inputs, each input can emit different watermarks. If one branch has reached 10:10 while another is still at 10:04, the operator generally cannot assert that data prior to 10:10 is complete across all inputs.

Across multiple active inputs, the downstream watermark is typically the minimum of active inputs:

\[
W_{out} = \min(W_1, W_2, \ldots, W_n)
\]

This is the standard rule for multi-input event-time operators; exact handling of idle inputs, alignment, and watermark status depends on the framework.

~~~mermaid
flowchart LR
    A["Input A<br/>W=10:10"] --> M["Multi-input operator"]
    B["Input B<br/>W=10:04"] --> M
    C["Input C<br/>W=10:08"] --> M
    M --> O["Output watermark<br/>10:04"]
~~~

### 6.1. Impact of a Slow Branch

If input B's watermark stalls at 10:04:
- Windows ending at 10:05 may not fire on time.
- Event-time cleanup may not execute yet.
- Window state stays retained.
- Buffers or state can grow while other branches keep emitting data.

This is a deliberate consequence of protecting event-time completeness. Advancing the downstream watermark past a slow branch could cause valid later-arriving events to be treated as late or dropped.

### 6.2. Idle Inputs

An input producing no events for a while may be:
- Genuinely out of data.
- Temporarily idle.
- Failed or disconnected.
- Stuck behind a backlog or stalled partition.

If the runtime allows marking an input/partition idle, the combined watermark can ignore that input until it becomes active again. Proper idle timeouts and resumption mechanisms are needed; prematurely marking an active-but-lagging input idle can advance watermarks too early.

### 6.3. Watermark Alignment and Throttling Fast Branches

Some stream runtimes support watermark alignment: throttling fast inputs so input watermarks never drift too far apart. This caps how much data fast branches force into buffers.

Distinguish:
- **Watermark alignment:** pacing event-time progress across sources/inputs.
- **Backpressure:** pacing demand or data transfer rates in general.
- **Checkpoint alignment:** coordinating barriers for consistent snapshots.

They are related yet serve three distinct purposes.

## 7. Backpressure and Buffering While Waiting for Slow Branches

When a fan-in must wait for a slow branch, fast branches can keep emitting data. Without bounds, buffers grow over time and can exhaust memory.

### 7.1. Throttling Strategies

| Strategy | Behavior | When Suitable |
| --- | --- | --- |
| Upstream backpressure | Ask fast branches to slow down | Sources can honor demand |
| Bounded buffer | Cap retained record count/bytes | RAM must be strictly controlled |
| Spill to disk | Write waiting data out to storage | Data must be kept while RAM is limited |
| Drop/coalesce | Discard or fold data by policy | Telemetry/snapshots tolerate dropping intermediates |
| Pause/resume source | Temporarily pause polling or subscriptions | Brokers/APIs support flow control |
| Scale slow branch | Add workers/concurrency within limits | Slow branch is resource-starved |

Not every source supports backpressure. Devices or webhooks may keep pushing even after downstream signals stop. Durable queues, admission control, rate limits, or overflow policies are needed there.

### 7.2. Bounding Buffers by Bytes and Time

Capping record count alone can fail if record sizes vary widely. Consider:
- Maximum record count.
- Maximum buffered bytes.
- Maximum age of queued records.
- Maximum progress skew across inputs.
- Timeouts for barriers or join state.

When buffers fill up, enforce explicit behavior: pause upstream, spill, reject, drop, or fail the pipeline. Never default to unbounded memory allocation until the process hits OOM.

### 7.3. Backpressure Can Propagate Across the Entire Graph

If a sink is slow, demand drops at the fan-in and propagates back to upstream operators. One branch can stall sibling branches if they share a source or scheduler.

Identify the first location where queues begin rising. Scaling only the final branch will not help if the bottleneck sits at the source, network, partition skew, or state store.

## 8. Handling Slow, Idle, Failed, and Timed-Out Branches

A coordinator needs distinct policies for each branch state.

| State | Symptom | Possible Policy |
| --- | --- | --- |
| Slow | Progressing, though slowly | Backpressure, scaling, controlled timeout increases |
| Idle | No events yet still healthy | Mark idle if semantics allow |
| Stalled | No progress despite pending data | Alert, restart, replay, or fail epoch |
| Failed | Reports terminal error | Fail-fast, retry, fallback, or branch isolation |
| Completed | Finite source finished | Close input and process remaining data |
| Timed out | Missed barrier/join deadline | Abort epoch, emit partial result, or transition to error |

### 8.1. Timeout Does Not Equal Completion

If a barrier waits on B for over 30 seconds, the coordinator can:
- Abort the epoch and retry.
- Restart branch B from a checkpoint.
- Emit a partial result if business rules permit.
- Mark the graph failed and clean up.

Never silently drop branch B and declare results complete when the contract requires all inputs.

### 8.2. Retries Must Preserve Epoch and Idempotency

When retrying a slow branch, verify:
- Which offset does the branch resume from?
- Have events already committed at the sink?
- Which barrier/checkpoint epoch is being restored?
- Can previously processed records be replayed?
- Has join state already stored records from fast branches?

Use event IDs, idempotency keys, transactions, or versioned sinks to prevent duplicate side effects. Never mix records from old and new epochs without clear commit rules.

## 9. Joining Branches by Key and Window

For keyed joins, state must retain records arriving from each input. Once all parts arrive, the operator emits the result and cleans up join state according to its lifecycle.

Example:

~~~text
order branch:   O-17 created
payment branch: O-17 confirmed
shipping branch: O-17 dispatched
                         |
                         v
                complete order view
~~~

If payment arrives slowly, the order record must be retained. If shipping never arrives, join state needs a timeout or allowed lateness. If the same event arrives again, deduplicate by event ID before updating join state.

### 9.1. Join State and Cleanup

Join state can be managed by:
- Key and window.
- Deadline waiting for missing parts.
- Count of received inputs.
- Version of each input.
- Seen event IDs for deduplication.

When a join completes, state is not always deleted immediately: retaining it may be needed to accept corrections or block duplicates within a replay window. Cleanup must follow business contracts and retention rules.

### 9.2. Partial Results

If outputs can lack a branch, represent states explicitly:
- `COMPLETE`: all required inputs present.
- `PARTIAL`: missing optional inputs or deadline expired.
- `FAILED`: cannot produce result per policy.
- `PENDING`: still awaiting inputs.

Do not represent missing values with `0` or empty strings if those could be mistaken for real results.

## 10. Java 17: Waiting for All Branches with CompletableFuture

For a finite batch, `CompletableFuture.allOf` serves as a simple barrier: creating an aggregated result only after all required futures finish.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BranchBarrierExample {
    record BranchResult(String branch, long count) {}
    record CombinedResult(long orders, long payments, long refunds) {}

    static BranchResult process(
            String branch,
            long count,
            long delayMillis) {
        try {
            Thread.sleep(delayMillis);
            return new BranchResult(branch, count);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        CompletableFuture<BranchResult> orders =
            CompletableFuture.supplyAsync(
                () -> process("orders", 120, 100), executor);

        CompletableFuture<BranchResult> payments =
            CompletableFuture.supplyAsync(
                () -> process("payments", 115, 700), executor);

        CompletableFuture<BranchResult> refunds =
            CompletableFuture.supplyAsync(
                () -> process("refunds", 5, 250), executor);

        CompletableFuture<Void> barrier =
            CompletableFuture.allOf(orders, payments, refunds);

        CompletableFuture<CombinedResult> combined = barrier.thenApply(ignored ->
            new CombinedResult(
                orders.join().count(),
                payments.join().count(),
                refunds.join().count()
            )
        );

        try {
            CombinedResult result = combined.get(2, TimeUnit.SECONDS);
            System.out.println(result);
        } catch (TimeoutException timeout) {
            orders.cancel(true);
            payments.cancel(true);
            refunds.cancel(true);
            throw timeout;
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
~~~

In this example, the `payments` branch is slower. The barrier finishes only when all three futures finish; only then is `CombinedResult` constructed.

### 10.1. Limitations of allOf

- `allOf` does not synchronize continuous records; it awaits futures representing finite tasks.
- One failed future causes the barrier to complete exceptionally; define fail-fast or per-branch error handling.
- `allOf` does not automatically cancel remaining futures when one branch fails.
- `CompletableFuture.cancel(true)` does not guarantee interrupting a running computation. Tasks must cooperate with interruption or cancellation tokens.
- A `get` timeout only bounds caller wait time; it does not automatically halt all background work.

For continuous streams, use runtime fan-in operators, watermarks, or barrier protocols instead of retaining a future per event forever.

## 11. Reactor: merge, zip, and combineLatest Have Different Semantics

Reactor offers multiple ways to combine publishers. They are not interchangeable.

~~~java
import reactor.core.publisher.Flux;
import java.time.Duration;

public class ReactorFanInExample {
    public static void main(String[] args) {
        Flux<Long> fast = Flux.interval(Duration.ofMillis(100)).take(5);
        Flux<Long> slow = Flux.interval(Duration.ofMillis(300)).take(3);

        System.out.println("MERGE");
        Flux.merge(
            fast.map(value -> "fast:" + value),
            slow.map(value -> "slow:" + value)
        ).doOnNext(System.out::println).blockLast();

        Flux<Long> fastForZip =
            Flux.interval(Duration.ofMillis(100)).take(5);
        Flux<Long> slowForZip =
            Flux.interval(Duration.ofMillis(300)).take(3);

        System.out.println("ZIP");
        Flux.zip(fastForZip, slowForZip,
            (left, right) -> "pair=" + left + "," + right
        ).doOnNext(System.out::println).blockLast();
    }
}
~~~

- `merge` emits elements as they arrive from any branch; it does not pair corresponding elements.
- `zip` waits for one element from each input to form a positional tuple. The fast branch may have to wait for the matching element from the slow branch. `zip` does not join by business key; if one input filters or drops a record, positional alignment breaks. Once one input completes, `zip` also completes and unpaired elements from the remaining input produce no more tuples.
- `combineLatest` waits for each input to emit at least one element, then emits combinations of the latest values whenever any input updates.

`zip` fits when the n-th element of each branch corresponds meaningfully. If pairing by `orderId` or `customerId` is needed, use a keyed join. `merge` fits simply combining independent events. `combineLatest` fits latest-state snapshots, though outputs can combine values produced at different instants.

### 11.1. Buffers and Demand

Fan-in operators must manage demand and queued data. When one branch is slow, fast branches may have prefetched/buffered elements. Reactive Streams supports backpressure, yet adapters to external sources still need pause/resume, poll limits, or durable queues configured.

Never call `collectList` on an unbounded stream just to wait for all branches to finish. An infinite source causes the list to grow indefinitely and never emit a final result.

## 12. Result Consistency When Branches Are at Different Points in Time

A fan-in output should explicitly define whether it represents:
- The same checkpoint epoch.
- The same event-time window.
- The same business version.
- The latest available value from each input.
- A quorum-sized set of responses.

Without defining the boundary, outputs may mix data from before and after an important change.

For example, the inventory branch reports 5 items in stock at version 12; the pricing branch reports a new price at version 13. If results require the same snapshot version, you must wait or re-read one branch so both parts share a version. If only a near-real-time dashboard is needed, version skew can be tolerated provided metadata accompanies the output.

### 12.1. Snapshot Consistency and Barriers

Checkpoint barriers provide consistent boundaries under the runtime's snapshot mechanism. They do not automatically ensure external systems participating in transactions committed synchronously. If a branch calls an external API, transactions, outboxes, idempotency, or appropriate commit protocols are required for accurate recovery.

### 12.2. Do Not Use a Standalone Timestamp as a Global Version

Machine clocks can drift. Timestamps can collide or arrive late. If you need to identify the exact same epoch, use checkpoint IDs, source offsets, sequences, or versions issued by an authoritative system. Event time remains necessary for windowing, yet does not replace snapshot versions.

## 13. Measuring Skew and Bottlenecks

Monitor each input and the fan-in operator individually.

| Metric | Meaning |
| --- | --- |
| Per-input throughput | Record/byte rate of each branch |
| Per-input lag | Delay or offset lag of each branch |
| Watermark per input | Event-time progress of each branch |
| Checkpoint alignment duration | Time spent waiting for slow-input barriers |
| In-flight records/bytes | Data queued at the fan-in |
| Buffer utilization | Buffer occupancy ratio |
| Backpressure time | Time the operator is throttled by downstream |
| Join state size | State awaiting records from other branches |
| Idle/stalled duration | How long a branch stops advancing |
| Timeout/failure count | Number of incomplete barriers/joins |

### 13.1. Distinguishing Slow from Stalled

A branch with low yet steady throughput may merely be slow. A branch with growing backlog and zero progress movement may be stalled. Check rate, lag, watermark, offset, and activity timestamps together; no single metric suffices.

### 13.2. Pinpointing the First Bottleneck

When outputs lag:
1. Compare throughput and progress across inputs.
2. Check whether buffers are growing at the fan-in or already upstream.
3. Inspect CPU, I/O, network, and state stores of the slow branch.
4. Check for key skew and partition distributions.
5. Identify which operator first triggers backpressure.
6. Choose scaling, rebalancing, rate limiting, or partial-output policies based on root cause.

## 14. Common Design Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Fan-in hangs forever | One input never delivers a barrier or never terminates | Timeouts, health checks, retries, or fail epoch |
| Continuous buffer growth | Fast branches keep running while slow branch stalls | Backpressure, bounded buffers, spill, or pause source |
| Windows never emit results | Slow input watermark holds back output watermark | Investigate idle partitions and watermark lag |
| Long checkpoints | Barrier alignment waits on slow input | Optimize bottleneck or consider unaligned checkpoints |
| Mismatched record pairing | Using `merge` when keyed join/`zip` is required | Pick the right fan-in semantics |
| Version-mixed snapshots | Branches belong to different epochs | Barriers, version guards, or re-reads |
| Quorum skips mandatory branch | Applying quorum against business contract | Classify required vs. optional inputs |
| Retries cause duplicate results | Non-idempotent sink | Event IDs, transactions, or idempotency keys |
| Marking idle too early | Silent branch excluded from watermark calculation | Appropriate idle timeouts and resume policies |
| Memory growth from `collectList` | Collecting an unbounded stream | Windows, bounded buffers, or incremental aggregation |

## 15. Practice Exercise

An order reconciliation pipeline has three branches:

- `orders`: emits order events.
- `payments`: confirms payments.
- `inventory`: confirms stock reservations.

The three branches join by `orderId`. `orders` runs fastest; `payments` is slower due to external service calls; `inventory` occasionally goes idle.

Requirements:

1. Explain why `merge` is insufficient to produce a complete order state.
2. Choose fan-in semantics to pair the three events sharing `orderId`.
3. Design a timeout if payment does not arrive within 30 seconds.
4. Define how to represent `PENDING`, `COMPLETE`, `PARTIAL`, and `FAILED` states.
5. If `inventory` is idle, explain why that branch cannot automatically be assumed to have confirmed reservation.
6. Describe how bounded buffers/backpressure prevent `orders` from accumulating without bound.
7. If a checkpoint barrier from `orders` arrives before `payments`, describe how aligned checkpointing waits.
8. If the `payments` watermark lags behind the other two branches, how does the downstream watermark behave?
9. Propose metrics to distinguish slow `payments` from stalled `payments`.
10. Write an example using `CompletableFuture` to await three branches and a Reactor example contrasting `merge` vs. `zip`.

### Reference Hints

- Use a keyed join on `orderId`; `merge` only interleaves events and does not correlate records for the same order.
- Retain join state until all three events arrive or the 30-second deadline expires.
- On timeout, emit partial/pending state per policy or fail the order; never assume payment/inventory succeeded.
- An idle input does not mean the input finished or confirmed a business action.
- Bound queues by records/bytes and propagate backpressure if sources support it; otherwise use durable queues/admission control.
- Aligned checkpoints hold inputs whose barriers arrived at the boundary and wait for remaining inputs.
- For active inputs, output watermarks are typically capped by the lowest watermark; idle branches are only skipped if the runtime confirms idleness by policy.
- Monitor throughput, lag, watermarks, offset progress, idle duration, and buffer utilization.
- `CompletableFuture.allOf` fits finite batches; Reactor `merge`/`zip`/`combineLatest` have distinct semantics.

## 16. Takeaways

- Fan-in requires explicit semantics: all-of, keyed/window join, latest-value, quorum, or merge.
- Fast branches may need buffering while waiting on slow branches; buffers require bounds and overflow policies.
- Checkpoint barriers coordinate consistent snapshots; watermarks track event-time progress.
- Aligned checkpoints wait for barriers on all inputs; unaligned checkpoints can persist in-flight data.
- A multi-input operator's output watermark is typically bounded by the slowest active input.
- Idle, slow, stalled, failed, and completed are distinct states.
- Backpressure, watermark alignment, and checkpoint alignment solve related yet distinct problems.
- Timeouts do not prove a branch finished; partial outputs must be tagged explicitly.
- Retries and recovery need epochs, offsets, versions, and idempotency to avoid mismatched joins or duplicate commits.
- Measuring per-input progress pinpoints bottlenecks and explains why a fan-in is waiting.

When designing multi-branch graphs, specify **what outputs wait for, which signal each branch uses to report progress, where fast-branch data is held, and what happens when a branch slows down or never arrives**. Those decisions keep pipelines semantically sound while controlling latency and resource usage.

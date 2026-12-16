# Finite Graph Completion and Operating Non-Terminating Streams

In **dataflow programming**, a task fires once its input data or dependencies are ready. Nodes connect into a graph, letting pipelines process in parallel, join results, and pass data onward. Yet there is a crucial question of **execution semantics**: *when is the system considered finished?*

For a **graph processing a finite dataset**, we expect a point where all work ends. For a **data stream with no known endpoint**, the program may keep waiting for and processing events for days or months; staying "running" is completely normal. A pipeline sitting idle because no new event arrived **does not mean** the pipeline has finished.

This lesson distinguishes completion conditions, source-end signals, node states, errors, cancellation, backpressure, windows/watermarks, and checkpoints. We illustrate representing a finite computation with Java `CompletableFuture` and the lifecycle of a long-running stream with Java's `Flow` interfaces (from the Reactive Streams family).

## 1. Distinguishing Three Commonly Confused Concepts

A **finite graph** has finitely many nodes/edges; **finite data** has finitely many input elements; **finite execution** is a run with a defined termination condition. These three properties are not identical.

| Question | Example | Consequence |
| --- | --- | --- |
| How many nodes does the graph have? | `Source → Parse → Filter → Sink`: four nodes | Topology can be finite |
| How many elements does the source send? | A 10,000-line file; or a Kafka topic receiving continuous records | Source can be bounded or unbounded |
| When does the run end? | After reading the file and writing all results; or upon stop command | Termination belongs to execution semantics |

A topology with just four nodes can still run indefinitely if the source continuously publishes events. Conversely, a streaming pipeline can ingest a **finite source** and finish upon receiving valid completion signals. **Never infer finite runtime duration merely from the graph being a DAG (directed acyclic graph).**

In the examples below, "finite batch" means *bounded inputs with a determinable completion point*; "continuous stream" means *inputs can keep arriving with no known end time*. Both may use similar operators yet need different lifecycle rules.

## 2. When Does a Finite Dataflow Run Truly Complete?

Suppose a revenue reporting workflow includes:

```mermaid
flowchart LR
    A["Read order file"] --> C["Normalize"]
    B["Read refund file"] --> D["Reconcile"]
    C --> D
    D --> E["Sum totals"]
    E --> F["Write report"]
```

Both sources A and B hold finite data. One node can finish its own work before downstream nodes, yet the report only completes when **all required dependencies are processed** and writing the report is confirmed per the sink's contract.

For a single-run DAG model, a run can be considered **succeeded** when all of these hold simultaneously:

1. Required input sources have finished reading all data or emitted equivalent end signals.
2. Required tasks along paths from sources to outputs have completed **successfully**, or were validly skipped per branch rules.
3. No related data or tasks remain queued, running, or pending emission to downstream operators.
4. Required outputs have been received/written at the specified confirmation level; e.g., the write returned success. If durable transactions are required, the contract must mandate matching confirmation.
5. The coordinator confirms the overall run's successful terminal state.

**Attention:** a source finishing reads is **insufficient** to declare the graph finished. Data may still sit in queues, tasks may still compute, network buffers may not have flushed, or sinks may not have finished writing.

```mermaid
flowchart TD
    I["Source still has data?"] -->|Yes| P["Keep emitting and processing"]
    I -->|No / End-of-input| W["Wait for remaining data to process"]
    W --> R{"All required tasks and outputs done?"}
    R -->|Not yet| W
    R -->|Yes| F{"Any unhandled errors?"}
    F -->|Yes| X["FAILED / abnormal end"]
    F -->|No| D["SUCCEEDED / completed"]
```

This is a conceptual model. Real frameworks may use stage boundaries, barriers, sink commits, state management, and custom error semantics.

### One Node Completing Differs from the Whole Graph Completing

At time \(t_1\), A finished reading its file while B is still reading. At \(t_2\), A and B finished yet D is still reconciling. At \(t_3\), E returned its result yet F is still writing. Only when F returns a success confirmation and no required work remains is the whole run considered complete under this contract.

For multi-input nodes, completion rules must be explicit. A **join** may still hold state awaiting matching records or need *end-of-input* signals from one/all branches to know no further inputs will arrive. A whole-dataset **aggregate** usually cannot emit the final sum until it knows the input set has ended.

### Finite Execution States

| State | Meaning |
| --- | --- |
| `CREATED` | Run is defined but not yet started |
| `RUNNING` | Ingesting data, scheduling, or processing |
| `DRAINING` | Stopped accepting new data and processing remaining backlog, if supported |
| `SUCCEEDED` | All required outputs completed normally |
| `FAILED` | Cannot reach a successful outcome per error policy |
| `CANCELLED` | Stopped by request or cancellation policy |

State names are not standardized across all frameworks. In particular, `DRAINING` is an operationally useful phase, not a mandatory state in every runtime.

## 3. End Signals and Pipeline Draining

In **push** models, a source can emit data and then signal **end-of-stream/end-of-input**. In **pull** models, an operator keeps requesting items until the source returns "no more items." In Reactive Streams, `onComplete()` is the terminal signal sent by a `Publisher` when the source finishes normally.

**End of data** must be distinguished from **no data currently available**. For example, an API returning an empty list during one poll does not mean new records will never arrive; reading a file to EOF can finish a snapshot read, whereas an actively appended file follows a different contract.

A batch run usually passes through two logical phases:

```text
1. ACCEPT + PROCESS:
   Source emits data -> queue -> operators -> sink

2. END INPUT + DRAIN:
   Source signals end of data
   -> finish processing all queued/in-flight elements
   -> finalize stateful aggregates/joins
   -> write/commit outputs
   -> finish successfully
```

Do not confuse **an empty queue at an instant** with **completion**: producers may still be running, timers waiting, callbacks pending, or workers yet to emit data. In distributed graphs, detecting completion must also account for in-flight messages and worker states; "every worker is currently idle" alone does not prove the whole system has finished.

If a graph contains **feedback cycles**, the runtime needs explicit initialization rules and stopping criteria, such as iterating until error falls below a threshold or hitting a max iteration count. This condition cannot be deduced simply from no node being "ready"; a cycle can deadlock due to missing seed tokens.

## 4. Java Example: Completing a Finite DAG with `CompletableFuture`

The example below declares two independent output branches after a final calculation, marking completion only once **both sink branches** succeed. Code targets Java 17+.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FiniteGraphCompletionDemo {
    record Order(String id, long subtotal) {}

    static Order fetchOrder() {
        return new Order("ORD-17", 100_000);
    }

    static long calculateTotal(Order order) {
        if (order.subtotal() < 0) {
            throw new IllegalArgumentException("Negative value");
        }
        return order.subtotal() * 110 / 100;
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(2);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Order> source = CompletableFuture.supplyAsync(
                    FiniteGraphCompletionDemo::fetchOrder, ioPool);

            CompletableFuture<Long> total = source.thenApplyAsync(
                    FiniteGraphCompletionDemo::calculateTotal, cpuPool);

            CompletableFuture<Void> report = total.thenAcceptAsync(
                    value -> System.out.println("report=" + value), ioPool);

            CompletableFuture<Void> audit = total.thenAcceptAsync(
                    value -> System.out.println("audit=" + value), ioPool);

            // Completes only after both terminal branches succeed.
            CompletableFuture<Void> done = CompletableFuture.allOf(
                    report, audit);
            done.join();
            System.out.println("DAG SUCCEEDED");
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
```

Save as `FiniteGraphCompletionDemo.java`; run `javac FiniteGraphCompletionDemo.java` and `java FiniteGraphCompletionDemo`. One valid output:

```text
report=110000
audit=110000
DAG SUCCEEDED
```

The order of `report` and `audit` lines may flip because two independent branches run in parallel. However, `DAG SUCCEEDED` prints only after `allOf(...).join()` completes normally. If either branch finishes abnormally, `done` completes abnormally too and `join()` throws `CompletionException`; in that case the success message is not printed.

Distinguish guarantee levels:

- `thenApplyAsync` only schedules the next calculation once the prior future has a successful value; it performs no business validation outside the passed function.
- `allOf` represents a **synchronization barrier** across futures; it holds no aggregated result and does not turn two sink actions into a single transaction.
- `println` illustrates a trivial sink. For databases or payment systems, define concrete write confirmations, retry handling, and idempotency if business logic demands.
- `join()` blocks the calling thread. Avoid calling `join()` to wait on tasks queued inside the exact same tiny thread pool, as this can cause starvation or deadlock.

The **completion unit** here is one finite computation across a fixed set of futures. It is not the default way to organize an endless event source.

## 5. Non-Terminating Streams: The Graph Stays Alive When Idle

Consider a monitoring system:

```mermaid
flowchart LR
    S["Sensor events<br/>continuous"] --> P["Parse"]
    P --> V["Validate"]
    V --> W["1-minute window"]
    W --> A["Compute average"]
    A --> O["Dashboard / Alert"]
```

A source might emit many events per second, pause for several minutes, and resume. The runtime must keep subscriptions alive, retain window state, stay ready for new data, and enforce resource limits over long durations.

**Having no new results** can carry at least three distinct meanings:

1. The source currently has no events; the pipeline remains valid and continues waiting.
2. Events arrived, yet an operator is waiting for enough data, elapsed time, or window conditions before emitting.
3. The system is stalled, disconnected, or failed. Metrics and error policies are required to tell these apart.

Therefore, never transition to `SUCCEEDED` just because no records appeared for a while. For an intrinsically **unbounded** source, natural stopping happens only if the source closes, a completion contract is satisfied, or an external stop condition occurs.

### Common Streaming States

| State | Interpretation for streaming |
| --- | --- |
| `STARTING` | Creating subscriptions, connecting sources, loading or restoring state |
| `RUNNING` | Receiving and processing data, including temporary idle intervals |
| `BACKPRESSURED` | Downstream cannot keep up; upstream must throttle or wait |
| `PAUSED` | Temporarily paused intake/push per runtime support |
| `DRAINING/STOPPING` | Stopped taking new inputs, processing backlog, then freeing resources |
| `CANCELLED` | Subscription/run cancelled |
| `FAILED` | Encountered unhandled or unrecoverable error |
| `COMPLETED` | Meaningful only if the source genuinely supports normal termination per contract |

These names are conceptual: Java `Flow` does not define all these states at the runtime level.

## 6. Reactive Streams Lifecycle: `onNext`, `onComplete`, `onError`, `cancel`

The `java.util.concurrent.Flow` interfaces follow the Publisher–Subscriber model:

- `Publisher` supplies data items.
- `Subscriber` receives a `Subscription` via `onSubscribe`.
- Subscriber calls `request(n)` to signal demand for up to `n` more items, added cumulatively to remaining demand.
- `onNext(item)` delivers one data item, **not** a completion notice.
- `onComplete()` is the source's **normal termination** notice, whereas `onError(Throwable)` is **error termination**.
- `Subscription.cancel()` informs the publisher the subscriber no longer wants data; cancelling does not mean the publisher sent `onComplete()`.

```mermaid
stateDiagram-v2
    [*] --> Subscribed: onSubscribe
    Subscribed --> Receiving: request(n)
    Receiving --> Receiving: onNext / request more
    Receiving --> Completed: onComplete
    Receiving --> Failed: onError
    Subscribed --> Cancelled: cancel
    Receiving --> Cancelled: cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

For a valid subscription, `onError` and `onComplete` are **terminal signals**; after either signal, no valid `onNext` can occur on that subscription. A source without a natural end may never call `onComplete`, unless closed or switched to a bounded mode.

**Important detail:** `cancel()` does not guarantee immediate termination of all work, I/O, or items already in transit. Depending on the library and timing races, in-flight items may still exist. The runtime needs resource-closing policies and handling for in-progress data.

## 7. Java Example: Running a Long-Lived Stream and Proactively Cancelling

The example below creates a continuous event publisher using `SubmissionPublisher`. The subscriber requests **one event at a time** and calls `cancel()` after handling five events. The emission loop includes a safety timeout so the demo always exits cleanly.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class StreamLifecycleDemo {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch cancelled = new CountDownLatch(1);

        try (SubmissionPublisher<Long> source = new SubmissionPublisher<>()) {
            source.subscribe(new Flow.Subscriber<Long>() {
                private Flow.Subscription subscription;
                private int received;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    subscription = s;
                    subscription.request(1);
                }

                @Override
                public void onNext(Long item) {
                    System.out.println("event=" + item);
                    received++;
                    if (received == 5) {
                        subscription.cancel(); // Consumer-initiated stop.
                        cancelled.countDown();
                    } else {
                        subscription.request(1);
                    }
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    cancelled.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("source completed");
                    cancelled.countDown();
                }
            });

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(5);
            long sequence = 0;

            while (cancelled.getCount() > 0
                    && System.nanoTime() < deadline) {
                source.submit(++sequence);
                Thread.sleep(30);
            }

            if (cancelled.getCount() > 0) {
                throw new IllegalStateException("Timed out waiting for cancel");
            }
        }
    }
}
```

Save as `StreamLifecycleDemo.java`, run with JDK 17+. Under normal conditions, the program prints `event=1` through `event=5`. Do not expect `source completed` on this path: the subscriber actively **cancelled the subscription**, rather than waiting for the source to signal end of data.

In real systems, a source can run indefinitely until receiving an operator signal or application shutdown. The five-element cap and timeout here simply keep the demo bounded instead of running forever. `SubmissionPublisher` illustrates basic protocol mechanics; it **does not by itself build a distributed streaming engine**, manage checkpoints, or provide exactly-once guarantees.

To illustrate **normal completion** instead of cancellation, design a publisher emitting finitely many elements and calling `close()` while the subscriber stays subscribed without calling `cancel()`. Once emitted items are delivered per contract, the subscriber can receive `onComplete()`.

## 8. Windows and Watermarks: Local Completion Inside Unbounded Streams

An unbounded stream can still yield **finite outputs**. For instance, from temperature events, compute one-minute averages:

```text
... event(10:00:01), event(10:00:12), event(10:00:54),
    event(10:01:05), event(10:01:28), ...

Window A: [10:00, 10:01)
Window B: [10:01, 10:02)
Window C: [10:02, 10:03)
...
```

**Closing a window** does not equal **closing the whole stream**. The runtime can emit results for Window A and keep processing Windows B, C, ... while the same graph remains `RUNNING`.

### Distinguishing Three Time Concepts

| Concept | Meaning |
| --- | --- |
| **Event time** | Time the event occurred per record timestamp |
| **Processing time** | Time the runtime actually processes the event |
| **Watermark** | Signal indicating event-time progress; used to decide which windows can trigger/close per policy |

Suppose data arrives out of order: a record with event time `10:00:58` might arrive **after** record `10:01:10`. Closing the window by wall clock right upon seeing `10:01:10` can miss data from the prior minute.

In event-time streaming systems, watermarks estimate that data prior to a timestamp has been sufficiently seen to trigger window evaluation. Yet a watermark is **not absolute proof** that no late event will ever arrive; systems must define how to handle *late events*: drop, update results, emit corrections, or route to a side stream.

For example, a system has window `[10:00,10:01)` and a policy triggering once the watermark passes the window end. When that mark is reached, the system emits the window result while the stream keeps running. If late data is allowed for a grace period, **initial result firing**, **accepting supplemental records**, and **purging window state** can be three separate milestones.

For bounded sources, some engines advance a final/max watermark when the source finishes to flush remaining open windows; details depend on the framework.

## 9. Backpressure: Keeping Long-Running Streams Operable

Suppose `Source` emits **1,000 events/second**, while `Sink` only writes **700 events/second**. Unchecked, waiting events grow on average by **300 events/second**. After 60 seconds the backlog can grow by roughly **18,000 events** (ignoring variance and caps).

A finite batch might temporarily tolerate a growing queue until input ends if resources suffice. For an unbounded stream, endlessly growing backlogs cause memory exhaustion, timeouts, rising latency, and eventual pipeline instability.

Common policies:

| Solution | How it handles load | Notes |
| --- | --- | --- |
| `request(n)` / demand | Subscriber sends demand signals back toward source | Requires publisher compliance; does not auto-scale workers |
| Bounded buffer | Caps pending records | When full, must block, reject, drop, or offload per contract |
| Concurrency limits | Caps in-flight tasks/I/O | Protects memory, connections, and external systems |
| Throttle / pause source | Slows or pauses ingestion | Not all external sources support throttling |
| Partitioning / more workers | Scales parallel throughput | Depends on data independence and key skew |
| Durable queues | Absorbs spikes and supports replay | Adds I/O cost, latency, and retention management |

**Demand differs from completion.** A subscriber may temporarily refrain from calling `request(n)` because it is busy; this does not mean it called `cancel()` or received `onComplete()`. Likewise, in push-only systems, an empty buffer is not a completion signal.

With `CompletableFuture`, creating one future per event without capping uncompleted futures still allows memory and executor queues to grow unchecked. Futures express async dependencies nicely for bounded tasks; streaming additionally requires flow control, resource caps, and subscription lifecycles.

## 10. Checkpoints, Recovery, and Graceful Stops

For a finite batch, failure may rerun a job or subset of tasks; rerun rules depend on the engine. For continuous streaming, losing state on restart can corrupt counts, windows, or source read positions.

A stateful runtime typically maintains:

- **Source position/offset:** how far reading has progressed.
- **Operator state:** counters, key sets, windows, join buffers.
- **Timers and watermark state:** scheduled time points to trigger processing.
- **Sink state/transactions:** written or pending-commit data.

A **checkpoint** is a consistent state snapshot at a system-defined point to enable recovery. A successful checkpoint is **not** a signal that the whole pipeline finished. The stream continues running right after taking the checkpoint.

Example event stream:

```text
event 101 -> event 102 -> [checkpoint K] -> event 103 -> ...
                         ^ state used for recovery

Restart:
  restore state K
  resume receiving/replaying data from position consistent with K
```

Some systems support **stop with savepoint**, **drain**, or waiting for final writes to finish for controlled shutdown. Exact names and guarantees depend on the engine.

### Errors, Retries, and Result Correctness

Never mark a job `SUCCEEDED` if a sink reported an unhandled failure. If the system retries after a crash, a write might have succeeded without being acknowledged; rerunning risks duplicate writes. *At-most-once*, *at-least-once*, and *exactly-once* guarantees must be designed end-to-end across sources, state, checkpoints, and sinks.

For example, if a dataflow step sends invoices or payments, use **idempotency keys**, transactions, or reconciliation before retrying when appropriate. Calling `onComplete()` or a future succeeding does not automatically ensure external side effects happened once.

## 11. Completion, Failure, and Cancellation: Three Non-Equivalent Outcomes

| Outcome | Finite batch | Continuous streaming |
| --- | --- | --- |
| **Normal completion** | All required outputs succeeded; no work left | Source ended per contract and remaining items drained |
| **Error** | A task/sink failed; job cannot succeed per policy | Subscription/job errored or unrecoverable; may restart per policy |
| **Cancellation** | User or system requested abandoning remaining work | Subscriber stopped intake or runtime shut down; release resources |
| **Graceful stop** | May stop after finishing accepted items, per contract | Stop new intake, drain pending items, snapshot/commit if supported |

In distributed systems, cancellation and graceful stops take time because tasks are running, messages are in flight, and sink writes await confirmation. Calling `cancel` does not mean every thread or I/O call halts instantly. Separate **stop requested** from **all workers stopped and resources freed**.

### A General Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running
    Running --> Running: data arrives / idle / awaiting demand
    Running --> Draining: end-of-input or graceful stop request
    Draining --> Succeeded: processed and committed cleanly
    Running --> Failed: unrecoverable error
    Draining --> Failed: unrecoverable error
    Running --> Cancelled: cancelled
    Draining --> Cancelled: cancelled
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

For streams lacking a natural endpoint, the `Running → Draining → Succeeded` path occurs only if a valid termination condition or stop policy permits declaring completion. Many streaming engines label user-requested stops `CANCELLED` or `STOPPED` rather than `SUCCEEDED`.

## 12. Monitoring Pipeline Liveness in Operations

Systems need different metrics for finite batches versus streaming:

| Observation | Finite batch | Long-running streaming |
| --- | --- | --- |
| Source progress | Records/files read out of expected total | Offsets, ingress rate, time since latest record |
| Processing progress | Pending, running, completed tasks | Ingress/egress rates, active tasks, latency |
| Backlog | Items remaining before finish | Queue depth, consumer lag, buffer occupancy |
| Sync points | Are stages, joins, and final sinks done? | Window triggers, watermarks, barriers, checkpoints |
| Outcomes / incidents | `SUCCEEDED`, `FAILED`, `CANCELLED` | `RUNNING`, `BACKPRESSURED`, `RESTARTING`, `STOPPED` |
| Correctness | Verify total output counts and writes | Check duplicates/drops, late events, state across restarts |

A source silent for several minutes may be normal for a sparse-event app; for a high-throughput transaction app, the same silence may indicate an outage. Never judge completion from "no data" alone. Cross-check source health, subscriptions, heartbeats, watermarks, queues, errors, and resources.

When a system reports `RUNNING` yet produces no outputs, diagnose in order: **does the source have data → has data reached operators → what condition is the operator waiting on → is downstream backpressured → is the sink failing or blocked**.

## 13. Case Studies

### Case A — Batch Reporting

Pipeline: `ReadLogs → Parse → GroupByService → Count → WriteReport`. The source finished reading 20 GB of logs; all reader workers reported done. However, `WriteReport` is retrying due to a database error.

**Question:** Can we mark the run `SUCCEEDED` yet?

**Suggested answer:** Not yet. Source completion proves only no new input remains; a required sink has not confirmed a successful write. Per policy, the job must continue bounded retries or transition to `FAILED`.

### Case B — Streaming Idle for 10 Minutes

Pipeline: `MQ → Validate → Alert` emits no alerts for 10 minutes, while the MQ connection stays open, the subscription is active, and no errors occurred.

**Question:** Can the pipeline close itself?

**Suggested answer:** Insufficient grounds. Zero outputs may reflect no source events or no events matching alert conditions. Inspect source health and operational contracts; idleness itself is not a completion signal.

### Case C — Window Already Emitted Results

A pipeline counts requests per minute. It emitted results for `[10:00,10:01)`, yet keeps receiving events timestamped `10:01:20`.

**Question:** Has the job finished?

**Suggested answer:** No. That was only the output of **one window**; the stream and subsequent windows continue. Define a late-events policy if older timestamps arrive past the watermark.

### Case D — Consumer Stops Mid-Stream

A subscriber calls `cancel()` after 1,000 items; the producer still holds items in its buffer.

**Question:** Does `cancel` mean the producer emitted `onComplete` and all tasks ended?

**Suggested answer:** No. Cancellation expresses that the consumer no longer has demand; in-flight tasks and buffered records follow library mechanics and system shutdown policies. Track resource cleanup separately.

## 14. Key Takeaways When Designing Dataflow

1. **Identify the unit of termination:** finishing a task, stage, window, batch, or whole run?
2. **Identify bounded vs. unbounded sources:** is there real EOF/end-of-input, or merely an idle interval?
3. **Define the output contract:** which outputs are mandatory and what write confirmation defines success?
4. **Separate outcomes:** completion, failure, cancellation, and graceful stop have distinct semantics.
5. **Design traffic regulation:** cap queues and in-flight tasks so streams can run long-term.
6. **Define windows/event time:** watermarks and window closures do not end the entire streaming job.
7. **Prepare for recovery:** checkpoints enable recovery; checkpoints are not completion notices.
8. **Observe the runtime:** monitor states, backlogs, latency, errors, watermarks, and sink progress instead of looking only at CPU or log messages.

**Conclusion:** in finite dataflow, completion rests on **all required dependencies and outputs**, not simply when sources stop sending. In non-terminating dataflow, the system sustains **processing lifecycles and flow control** until a valid stop event occurs; individual items, windows, or checkpoints can complete while the whole stream keeps running. Understanding this distinction helps build pipelines with deterministic results, stall resistance, and safe recovery.

# Distinguishing Missing Data, Resource Bottlenecks, and Deadlocks

When a dataflow fails to produce expected results, external symptoms often look identical: outputs arrive slowly, record counts drop, one branch stops advancing, or the entire pipeline appears frozen. Yet the root causes can differ dramatically. Records might never reach the source, be filtered/rejected, sit in a queue, get dropped, wait on a watermark, block on a dependency, saturate CPU/I/O, or stall because workers wait on each other in a deadlock.

Misdiagnosing the category leads to harmful fixes. Adding workers will not fix a lock-ordering deadlock; increasing queue capacity will not fix a source emitting no records; retrying will not fix a starved consumer; and restarting the pipeline may destroy the evidence needed to identify the root cause.

This lesson belongs to the **Debugging and Observability** chapter of the `DATAFLOW_PROGRAMMING` module and focuses on three failure categories: **missing data**, **resource bottlenecks**, and **deadlocks**. We will use throughput, queue lag, watermarks, utilization, thread states, traces, and data lineage to distinguish them, then apply a diagnostic workflow from source to sink.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish records never produced, intentionally dropped, delayed, and queued.
2. Use input/output rates, queue depth, lag, watermarks, and traces to isolate the stage causing missing data.
3. Identify resource bottlenecks across CPU, memory/GC, thread pools, network, disk, and downstream dependencies.
4. Distinguish intentional backpressure from queue buildup, starvation, and deadlock.
5. Identify deadlocks, livelocks, and thread starvation from thread dumps and graph progress.
6. Design correlation IDs, counters, traces, and health indicators to trace records.
7. Perform ordered triage, gathering evidence before mutating the system.
8. Select appropriate mitigations and verify pipeline recovery.

## 1. Three Symptom Categories to Distinguish

An example pipeline:

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> F["Filter"]
    F --> Q["Queue"]
    Q --> T["Transform"]
    T --> J["Join / enrich"]
    J --> K["Sink"]
```

If the sink receives fewer records than the source, there are at least three major hypotheses:

| Category | What Is Happening | Typical Symptoms |
| --- | --- | --- |
| **Missing data** | Records were not emitted, were rejected, dropped, unmatched, or not yet ready to emit | Input/output count mismatch, rising rejections/drops, stalled watermark, or rising source lag. |
| **Resource bottleneck** | Work exists but runs slowly because CPU, memory, threads, I/O, or dependencies lack capacity | Rising queue depth/lag, rising latency, high utilization or wait times. |
| **Deadlock** | Part of the graph cannot progress because tasks wait on conditions held by the graph itself | Unchanging queues, workers in WAITING/BLOCKED states, zero progress despite idle resources. |

All three can appear simultaneously. For instance, a sink deadlock fills queues; full queues exert backpressure onto the source; the source stops reading, leading operators to suspect data loss. Identify the first point losing progress rather than looking only at end-of-pipeline symptoms.

### Operational Definitions

- **Data gap (missing data):** an expected record fails to appear at a boundary or output per contract. Determine whether it has not arrived, was rejected, dropped, deduplicated, delayed, or truly lost.
- **Resource bottleneck:** processing rate is capped by a finite-capacity resource. Work still progresses, but slower than arrival rate or SLA.
- **Deadlock:** a set of tasks cannot proceed because each waits for a condition that another task in the same set cannot produce.
- **Starvation:** a task repeatedly fails to acquire needed CPU, workers, locks, or quota even though progress occurs elsewhere in the system.
- **Livelock:** tasks stay active and change state without making useful progress, e.g., synchronized retries or two branches repeatedly yielding resources to each other.

## 2. Pinpointing Which Boundary Loses Data

Do not start by asking "why is the sink missing records?" Partition the graph into measurable boundaries and find the first boundary where record counts or identities diverge.

### Count Records per Stage

At each stage, record at minimum:

- `records_in_total`: records entering the stage.
- `records_out_total`: records leaving the stage.
- `records_rejected_total`: records rejected by validation/business rules.
- `records_dropped_total`: records dropped due to overflow, timeout, or policy.
- `records_failed_total`: records encountering processing errors.
- `records_late_total`: records arriving late under event-time policy.
- `records_deduplicated_total`: records eliminated by idempotency/deduplication.

Counters must share consistent definitions and time windows. If an operator fans out one input into many outputs or aggregates many inputs into one output, you cannot expect `records_in == records_out`; compare against the transformation contract instead.

```mermaid
flowchart TD
    A["Source: 10,000 events"] --> B["Validate: 9,980 accepted"]
    B --> C["Filter: 7,500 forwarded"]
    C --> D["Transform: 7,500 outputs"]
    D --> E["Sink: 7,490 committed"]
    B -.-> R["20 rejected"]
    C -.-> X["2,480 filtered by rule"]
    E -.-> F["10 failed / pending"]
```

In this example, discrepancies are accounted for if rejections, filtering, and sink failures are accurately counted. If the sink shows only 7,490 records with no counters explaining the missing 10, that is a data gap to investigate.

### Use Event IDs to Trace Specific Records

Counters catch aggregate discrepancies but do not identify which record vanished. Every important event needs a stable `eventId` throughout the graph. Logs/traces at boundaries record the event ID along with stage, outcome, and correlation ID.

```text
eventId=evt-8f2a stage=source outcome=emitted
eventId=evt-8f2a stage=validate outcome=accepted
eventId=evt-8f2a stage=transform outcome=completed
eventId=evt-8f2a stage=sink outcome=committed
```

If an event fans out across branches, add `branch` or `consumer` to differentiate them. Never use event IDs as metric labels since cardinality would grow per record; keep IDs in logs/traces.

### Distinguish Not Arrived, Dropped, and Delayed

| Case | How to Check | Interpretation |
| --- | --- | --- |
| Source has not read record | Offset/sequence, source lag, ingestion logs | Record has not entered the graph; check upstream, partition assignment, and source polling. |
| Validation reject | Rejection counter and error reason by schema/field | Record reached the boundary but failed validation. |
| Intentional filter | Predicate decision/reason and filter count | Not data loss if rule matches contract. |
| Deduplication dropped duplicate | Event ID/key and dedup state | Verify true duplicate vs. key collision. |
| Held in queue | Queue depth, oldest age, and consumer progress | Record is not lost; waiting to be processed. |
| Late event | Event timestamp, watermark, and late counter | Record arrived after window emitted or dropped by policy. |
| Sink uncommitted | In-flight writes, transaction state, ack/offset | Record may be processed but not durably persisted. |
| Sink committed but invisible to queries | Commit log, read replica lag, query filters/caches | Check consistency and read path. |

A record should only be labeled "lost" after ruling out pending, filtered, rejected, deduplicated, late, and committed-but-not-visible states.

### Reconcile by Key/Partition/Sequence

Total counts can match even when some keys are missing and others are duplicated. For ordered or partitioned streams, check gaps by key/partition/sequence:

```text
partition=3 key=account-42 sequence=101
partition=3 key=account-42 sequence=102
partition=3 key=account-42 sequence=104  # sequence 103 not seen yet
```

A sequence gap is a signal to investigate, not proof of record loss: event 103 may be in-flight or delayed. Conclude only after checking watermarks/offsets and delivery guarantees.

### Event Time and Watermarks

In windowed processing, outputs may not be emitted even though records have arrived. Watermarks estimate event-time progress and tell the runtime when a window is ready to close.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Window operator
    participant K as Sink
    S->>W: event time 10:02
    S->>W: event time 10:01
    Note over W: Watermark still at 10:00
    W-->>K: Window not emitted yet
    S->>W: watermark 10:05
    W->>K: Emit eligible window
```

If the watermark stalls, windows retain state and outputs stall. Check idle source partitions, out-of-order events, watermark strategy, allowed lateness, and clock skew. Do not increase sink timeouts when the root cause is a stalled event-time watermark.

## 3. Using Throughput and Queue Lag to Locate Bottlenecks

For each stage, measure input rate `λ`, output/processing rate `μ`, queue depth `q`, and oldest waiting record age. This baseline signal set separates source starvation from lagging consumers.

| Observation | Possibility | Check Next |
| --- | --- | --- |
| Low input rate, empty queue, low upstream | Source/upstream not emitting data | Source schedules, offsets, partitions, upstream health. |
| Normal input rate, low output rate, growing queue | Stage congested or blocked | CPU, I/O, executors, dependency latency, lock waits. |
| Both input and output rates low, empty queue | No demand or graph inactive | Subscription demand, source polling, graph lifecycle. |
| High output rate, low sink commit rate | Sink/ack path bottlenecked | Database/broker latency, transactions, connection pools. |
| Queue spikes then drains with bursts | Bursty load, consumer catches up | Peak capacity, batch size, and buffer budget. |
| Queue unchanged, workers inactive | Possible deadlock, paused state, or zero demand | Thread dumps, subscription state, scheduler state. |

### Little's Law for Estimating Latency

In a steady-state system, Little's Law states:

\[
L = \lambda W
\]

Where `L` is average work in the system, `λ` is average throughput, and `W` is average residence time. For example, 200 events/sec with 1,000 events in-flight on average corresponds to roughly 5 seconds of residence time, assuming stability and matching measurement boundaries.

If backlog grows continuously, the system is not in steady state; do not use Little's Law as an exact predictor during such phases. Instead, monitor backlog growth rate and oldest event age.

### Queue Growth

If arrival rate `λ` exceeds service rate `μ`, backlog grows approximately at:

\[
\frac{dq}{dt} = \lambda - \mu
\]

With queue capacity `C` and current backlog `q₀`, estimated time until full under relatively steady rates is:

\[
t_{full} \approx \frac{C-q_0}{\lambda-\mu}, \quad \lambda > \mu
\]

For example, a source emitting 800 records/sec into a stage processing 500 records/sec with 60,000 slots left builds backlog at 300 records/sec and fills in roughly 200 seconds if rates hold. This serves as an early warning to throttle or scale capacity in the right place.

## 4. Identifying Resource Bottlenecks

A resource bottleneck happens when a resource caps a stage's throughput. The pipeline still makes progress—output counters rise slowly—while queues/lags tend to climb if arrivals outpace service rate.

### CPU-Bound

Symptoms:

- Process or container CPU utilization remains persistently high.
- Many runnable threads, rising CPU time, growing stage queues.
- Latency rises with input rate and drops when lowering concurrency or workload.
- Profiles show time concentrated in serialization, compression, regex, parsing, aggregation, or transformations.

How to check:

1. Compare process/container CPU against host CPU and cgroup quotas; containers may be throttled even when host CPU has headroom.
2. Measure CPU time per stage/operator if supported by the runtime.
3. Use sampling profilers to pinpoint hot methods and allocation pressure.
4. Check whether parallelism exceeds useful cores/quota.
5. Compare throughput while adjusting batch size or concurrency in a test environment.

Adding workers does not always improve throughput. Once CPU is saturated, extra workers increase context switching, contention, and GC, degrading latency further.

### Memory Pressure and GC

Symptoms:

- Heap occupancy stays high or climbs steadily after each GC cycle.
- Long GC pauses, high allocation rates, increasing old-generation/promotion pressure.
- Large queues/buffers, or state/window/join caches growing over time.
- Latency spikes coinciding with GC; possible `OutOfMemoryError`.

Check object retention sources:

- Unbounded queues or oversized buffers.
- Incorrect window/state TTLs or unexecuted state cleanup.
- Joins holding unmatched sides without retention/timeout policies.
- Unbounded caches, static collections, or subscribers retaining references.
- Batches buffering full payloads instead of streaming incrementally.

Increasing heap only delays failure if objects are retained without bounds. Find retention sources, queue growth, and state lifetimes first; only then tune heap, buffers, or TTLs.

### Thread Pool Starvation

Symptoms:

- Executor queue grows while all workers are busy or blocked.
- New tasks fail to start even with low CPU utilization.
- Workers wait on futures/locks/I/O that must run on the very same executor to complete.
- Latency scales with in-flight task count; some tasks never start.

Starvation example: a single-worker fixed thread pool where a parent task calls `join()` on a child task submitted to that same pool. The lone worker blocks, leaving the child stuck in the queue with no thread to run it.

```java
ExecutorService pool = Executors.newFixedThreadPool(1);

CompletableFuture<Integer> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Integer> child = CompletableFuture.supplyAsync(() -> 42, pool);
    return child.join(); // may occupy the worker waiting for the child
}, pool);
```

The parent holds the only worker while waiting; the child sits in the queue unable to run. Avoid blocking waits inside an executor required to run dependencies; compose asynchronously with `thenCompose`/`thenApply` or isolate into separate executors.

### I/O and Downstream Dependencies

A stage can consume minimal CPU yet crawl due to network, database, filesystem, or remote API bottlenecks.

| Resource | Signals | Checks |
| --- | --- | --- |
| Database | Query latency, lock waits, exhausted connection pool | Slow queries, indexes, transaction durations, pool active/pending counts. |
| Network | RTT, retransmits, timeouts, pending sockets | Network metrics, DNS, TLS, connection reuse, and service mesh. |
| Disk/object storage | I/O wait, queue depth, write latency | Device saturation, fsync, throughput, and throttling. |
| HTTP dependency | Request latency, 429/5xx, in-flight count | Rate limits, retry storms, timeouts, and connection pools. |
| Broker | Consumer lag, fetch latency, partition skew | Partition assignment, broker health, fetch/commit rates. |

If a stage performs blocking I/O on a pool shared with CPU transforms, workers stay pinned waiting on the network. Isolating pools or using non-blocking APIs improves isolation; still bound concurrency to avoid flooding dependencies.

### Lock Contention

Symptoms:

- Many threads in `BLOCKED` state on the same monitor.
- Low CPU alongside low throughput.
- Repeated thread dumps showing multiple stacks waiting on the same lock.
- Latency rises as worker count increases due to critical-section contention.

Fixes include narrowing synchronized scopes, partitioning state by key, using appropriate concurrent structures, or serializing state mutations via actors/partitions. Never blindly swap locks for concurrent collections if invariants require multi-field atomicity.

### Distinguishing Bottlenecks from Deadlocks

Bottlenecks still show forward progress: some tasks complete and counters/offsets advance, just slowly. Deadlocks freeze a set of tasks in a wait cycle. If a stage has very low yet steadily rising throughput, inspect resources/queues first; if progress stays zero over an extended time and waiting threads form a dependency cycle, investigate deadlock.

## 5. Identifying Deadlocks, Starvation, and Livelocks

### Deadlock

Deadlock happens when tasks form a wait cycle: each task holds a resource or condition needed by another, and none can proceed to release what it holds.

Four classic conditions typically appear together:

1. **Mutual exclusion:** a resource can be held by only one task at a time.
2. **Hold and wait:** a task holds one resource while waiting for another.
3. **No preemption:** resources cannot be safely forcibly reclaimed.
4. **Circular wait:** a circular wait dependency exists among tasks/resources.

```mermaid
flowchart LR
    A["Task A holds Lock 1"] -->|"waits for"| L2["Lock 2"]
    B["Task B holds Lock 2"] -->|"waits for"| L1["Lock 1"]
    L1 -. "held by" .-> A
    L2 -. "held by" .-> B
```

Example of two threads acquiring two monitors in opposite orders:

```java
import java.util.concurrent.CountDownLatch;

public class LockOrderDeadlockDemo {
    private static final Object lockA = new Object();
    private static final Object lockB = new Object();
    private static final CountDownLatch bothInsideFirstLock = new CountDownLatch(2);

    private static void awaitBothThreads() {
        try {
            bothInsideFirstLock.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    public static void main(String[] args) {
        Thread first = new Thread(() -> {
            synchronized (lockA) {
                bothInsideFirstLock.countDown();
                awaitBothThreads();
                synchronized (lockB) {
                    System.out.println("first completed");
                }
            }
        }, "lock-order-first");

        Thread second = new Thread(() -> {
            synchronized (lockB) {
                bothInsideFirstLock.countDown();
                awaitBothThreads();
                synchronized (lockA) {
                    System.out.println("second completed");
                }
            }
        }, "lock-order-second");

        first.start();
        second.start();
    }
}
```

The latch guarantees both threads hold their initial lock before attempting the second lock, making the circular wait reproducible. Run this demo only in an isolated test process since the two threads will not terminate on their own.

Prevention:

- Establish a global lock order and always acquire locks in that order.
- Minimize concurrent lock holdings; never invoke callbacks/I/O while holding locks.
- Use timeouts/`tryLock` when lock failure can be handled cleanly, without treating timeouts as fixes for broken invariants.
- Prefer explicit partition/actor ownership over multi-threaded mutation of shared state.
- For multi-level resources, design explicit acquire/release and cancellation protocols.

### Deadlocks in Graphs and Bounded Queues

Deadlocks do not stem solely from `synchronized`. A dataflow graph can deadlock when stages hold items/resources while waiting for another queue to free capacity.

For example, stage A holds a slot in queue A while waiting to write to queue B; stage B holds a slot in queue B while waiting to write to queue A. If both queues fill and neither stage can consume to free a slot, the graph halts.

```mermaid
flowchart LR
    QA["Queue A full"] --> A["Stage A waits for B"]
    A --> QB["Queue B full"]
    QB --> B["Stage B waits for A"]
    B --> QA
```

In graphs with feedback loops, define initial tokens/capacity and consume/produce ordering. Backpressure protocols must let stages drain inputs before waiting on outputs when design demands it; holding resources while awaiting downstream capacity risks circular waits.

### Starvation

Starvation happens when a task goes without needed resources for long periods while other tasks keep executing. Common causes:

- One group of tasks monopolizes workers/locks; lower-priority tasks never run.
- One hot partition consumes most capacity, starving other partitions.
- FIFO executor queues keep slow/blocked tasks at the head, delaying lightweight tasks behind them.
- Unfairly shared rate limiters/semaphores.

Symptoms include ongoing aggregate throughput while one partition/task makes no progress. Track progress per partition/key and task wait times, not just graph-wide throughput.

### Livelock

Livelock occurs when tasks stay busy and change states without achieving results. For example, two workers repeatedly detect conflicts, roll back, and retry in lockstep; or two branches continuously yield resources and retry synchronously.

Symptoms:

- CPU and attempt counters rise while commit/progress counters stay flat.
- High retry rates cycling on the same keys/events.
- Tasks are not motionless like in a deadlock, yet useful output is near zero.

Mitigations include exponential backoff with jitter, retry budgets, attempt caps, partitioning contention, and poison-event detection. Unbounded retries are not a recovery policy.

## 6. Metrics, Logs, and Traces to Distinguish Causes

No single metric suffices for diagnosis. Combine counters, gauges, histograms, structured logs, and distributed traces to see work volume, wait time, and progress state together.

### Per-Stage Metrics

| Metric | Type | Answers |
| --- | --- | --- |
| `records_in_total{stage}` | Counter | How many records entered the stage? |
| `records_out_total{stage}` | Counter | How many records left the stage? |
| `records_rejected_total{stage,reason}` | Counter | How many records were rejected and why? |
| `records_dropped_total{stage,reason}` | Counter | How many records were dropped? |
| `stage_processing_seconds{stage}` | Histogram | How long does processing each record/batch take? |
| `stage_queue_depth{stage}` | Gauge | How many records are waiting? |
| `stage_oldest_item_age_seconds{stage}` | Gauge/Histogram | How long has the oldest waiting record waited? |
| `stage_in_flight{stage}` | Gauge | How many tasks are active/waiting? |
| `stage_utilization{stage}` | Gauge | How much worker/slot capacity is in use? |
| `source_lag{source,partition}` | Gauge | How far behind the head is the source? |
| `watermark_lag_seconds{operator}` | Gauge | How far behind processing time is event time? |

Counters grow monotonically and reset with process lifecycles; rates are computed over time windows. Gauges represent current state. Histograms show latency distributions; averages alone miss tail latencies.

### Resource Metrics

Monitor at least:

- CPU utilization, throttled time, and runnable thread count.
- Heap used/committed, allocation rate, GC pauses, and GC frequency.
- Executor active threads, queue size, completed task rate, and rejected task count.
- Lock contention, blocked/waiting thread counts, and monitor wait time.
- Network RTT, socket errors, retransmits, and pending connections.
- Disk I/O wait, queue depth, read/write latency, and storage throttling.
- Database pool active/idle/pending counts, query latency, and lock wait.

### Structured Logging

Useful logs carry stable fields:

```json
{
  "eventId": "evt-8f2a",
  "correlationId": "req-71c9",
  "stage": "inventory-enrich",
  "partition": 3,
  "sequence": 104,
  "outcome": "rejected",
  "reason": "missing-product-id",
  "schemaVersion": "order-v2"
}
```

Do not log full payloads if they contain sensitive data. Log essential fields, error codes, schema versions, and correlation IDs; apply redaction or hashing when correlation requires it.

### Distributed Tracing

Traces follow a request/event across stages. Each span should record stage, operator, partition, outcome, and dependency calls; child spans separate processing time from queue wait or remote service wait.

```mermaid
flowchart LR
    A["source span"] --> B["validate span"]
    B --> C["queue wait span"]
    C --> D["transform span"]
    D --> E["database write span"]
```

If a trace breaks between stages, inspect context propagation across executors, message headers, and async callbacks. Not every record requires a full trace; sample by error, latency, or small percentage while retaining correlation IDs for incident tracing.

### Metric Cardinality

Never use `eventId`, `orderId`, `customerId`, raw URLs, or exception messages as metric labels. They create massive cardinality and overload metrics backends. Use bounded labels like `stage`, `branch`, `outcome`, `error_type`, `partition_group`; keep granular IDs in logs/traces.

## 7. Thread Dumps and Deadlock Diagnosis in Java

A thread dump snapshots thread states at a point in time. Taking multiple dumps a few seconds apart distinguishes slow-but-advancing tasks from tasks frozen on the exact same stack.

### Common Thread States

| State | Typical Meaning | What to Check Next |
| --- | --- | --- |
| `RUNNABLE` | Running or ready to run; in Java may include waiting on native I/O | CPU time, stacks, syscalls/native waits, and profiling. |
| `BLOCKED` | Waiting for a monitor lock to enter a synchronized block/method | Which thread holds the lock, lock order, and lock dependency chain. |
| `WAITING` | Waiting indefinitely on a condition such as `join`, `wait`, `park` | Who will signal/unpark/complete that condition? |
| `TIMED_WAITING` | Waiting with a timeout such as sleep, timed wait, or timed park | Does the timeout actually lead to progress/recovery? |

A `WAITING` thread is not automatically deadlocked; normal workers wait on queues or futures. Trace the dependency and check whether another scheduler can complete the task.

### Capturing Thread Dumps

On the JVM, use `jcmd <pid> Thread.print` or `jstack <pid>` to capture thread dumps. Inside containers, ensure you target the right PID/namespace and have attach permissions. Capture at least two or three dumps several seconds apart during an incident; keep timestamps and correlate with metrics/traces.

### Detecting Monitor Deadlocks with ThreadMXBean

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockProbe {
    public static void reportDeadlocks() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No monitor/synchronizer deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.err.println(info);
        }
    }
}
```

`findDeadlockedThreads()` detects deadlocks involving monitors and ownable synchronizers visible to the JVM. It does not detect every logical deadlock across graphs, queue protocols, or distributed dependencies. Therefore, a `null` result does not prove the graph is deadlock-free.

### Reading Thread Dumps

1. Look for `Found one Java-level deadlock` or deadlock detector output.
2. Identify thread IDs/names, stack traces, and held/awaited monitors/locks.
3. Draw a wait-for graph: which task holds which resource and waits on which resource.
4. Compare across multiple dumps: are stacks and lock owners frozen?
5. Map thread names to executors/stages/partitions to locate the relevant operators.
6. Check whether essential workers are blocked inside `join`, `get`, synchronous callbacks, or I/O.

Prefix thread names by pool/stage, e.g., `df-inventory-3`, `df-sink-1`, to map dumps back to the graph rapidly. Avoid generic names like `pool-1-thread-4` when running multiple executors.

## 8. Instrumenting Stages to Track Where Records Go

A stage should record outcomes across a finite set of states. Do not merely increment `processed` when a handler finishes; separate accepted, filtered, rejected, failed, and emitted counts for meaningful reconciliation.

### Java Example with LongAdder

```java
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Predicate;

public class StageCounters<T> {
    private final LongAdder input = new LongAdder();
    private final LongAdder accepted = new LongAdder();
    private final LongAdder filtered = new LongAdder();
    private final LongAdder rejected = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder output = new LongAdder();

    public boolean process(T item, Predicate<T> valid, Predicate<T> keep) {
        input.increment();
        try {
            if (!valid.test(item)) {
                rejected.increment();
                return false;
            }
            accepted.increment();
            if (!keep.test(item)) {
                filtered.increment();
                return false;
            }
            output.increment();
            return true;
        } catch (RuntimeException error) {
            failed.increment();
            throw error;
        }
    }

    public String snapshot() {
        return "input=" + input.sum()
                + ", accepted=" + accepted.sum()
                + ", filtered=" + filtered.sum()
                + ", rejected=" + rejected.sum()
                + ", failed=" + failed.sum()
                + ", output=" + output.sum();
    }
}
```

This is simple illustrative instrumentation. In real systems, the metrics backend manages counter lifecycles and stage labels; define outcomes so retries or repeated callbacks do not double-count. With fan-out, output count can exceed input; with aggregation, output count can be smaller than input.

### Reconciling by Event Identity

For pipelines requiring zero event loss, reconcile sets of event IDs across boundaries or use sequence/offset ranges. Reconciliation typically runs in batches/windows to avoid holding all IDs in memory. On mismatches, export missing/duplicate ID lists to a secure diagnostic store rather than creating per-ID metric labels.

Under at-least-once delivery, an event may appear multiple times; checking counts alone misleads. Use event IDs and idempotency keys to distinguish missing items from duplicates.

## 9. Triage Workflow: From Symptoms to Root Cause

Follow this sequence when dashboards report dropping output, rising lag, or stalled pipelines.

### Step 1: Confirm Incident Scope

- Does the issue affect the whole graph, one stage, one partition, one key, or one sink?
- When did it start? Does it coincide with a deployment, config/schema change, traffic spike, or dependency incident?
- Is missing data confined to a time range, event type, or key group?
- Does it affect correctness/data loss or only latency/SLA?

### Step 2: Inspect the Source and Inputs

- Is the source emitting/reading records? How are offsets, sequences, partition assignments, and source lag changing?
- Are upstream producers seeing errors, throttling, or authentication failures?
- Are events held by poll intervals, watermarks, source idle detection, or paused connectors?

### Step 3: Find the First Boundary with a Mismatch

- Compare per-stage input/output/reject/drop/fail counters.
- Trace event IDs/sequences through logs/traces.
- Verify filter/dedup/window semantics before concluding data loss.
- If outputs are uncommitted, check in-flight transactions and acknowledgements.

### Step 4: Check for Backlog

- Are queue depth and oldest item age rising?
- Does input rate exceed service rate?
- Do consumers have demand, or are subscribers cancelled/paused?
- Is backpressure propagating upstream to the source as designed?

### Step 5: Inspect Resources

- Is CPU saturated/throttled?
- Are heap/GC spiking; are queues/state growing?
- What are executor active workers, queue sizes, and rejected tasks?
- Are there many `BLOCKED`/`WAITING` threads, pending connection pool acquisitions, or high I/O wait?
- Are dependency latency/timeouts/429s/5xxs climbing?

### Step 6: Distinguish Deadlock from Starvation

- Are progress counters completely frozen or advancing slowly?
- Do multiple thread dumps show identical stacks/lock waits?
- Is there a wait-for cycle across locks, queues, futures, or bounded buffers?
- Are some tasks starved of workers/partitions while other tasks continue running?

### Step 7: Mitigate Safely

- Throttle the source or tighten admission when queues near capacity.
- Restore dependencies, scale the bottlenecked resource, or optimize stage cost.
- Fix lock ordering, blocking waits, or queue cycles; do not merely restart to mask symptoms.
- Quarantine poison records or route to a DLQ per policy instead of retrying infinitely.
- Capture offsets/checkpoints before replaying; verify idempotency to prevent duplicate side effects.

### Step 8: Verify Recovery

- Queues/lags drain and oldest item age returns to normal.
- Input/output rates balance per the transformation contract.
- No abnormal rejects/drops or deadlock signatures remain.
- Affected records are replayed/reconciled and sink commits succeed.
- Observe long enough to confirm backlogs do not climb back up.

## 10. Effective Dashboards and Alerts

Dashboards should mirror the graph from source → stage → sink, showing both throughput and forward progress. A dashboard showing only aggregate CPU/Memory cannot detect data gaps or deadlocks.

### Dashboard Layout

1. **Graph overview:** input/output rates, end-to-end latency, error/drop rates, and health state.
2. **Stage detail:** per-stage throughput, processing latency p50/p95/p99, queue depth, oldest age, and in-flight counts.
3. **Source/sink:** source lag/offsets, sink commit rate, retries, transaction failures, and connector health.
4. **Resources:** CPU/throttling, heap/GC, executor saturation, thread states, network, disk, and connection pools.
5. **Event-time:** watermark lag, late event count, window state size, and idle partitions.
6. **Trace/log links:** drill-downs from stage/partition/error into traces and event identities.

### Symptom-Based Alerts

| Alert | Suggested Condition | Meaning to Investigate |
| --- | --- | --- |
| Input/output gap | Output falls below expected ratio across multiple windows | Filters/rejects/drops, stage failures, or sink commit lag. |
| Queue age high | Oldest item age breaches SLA | Slow consumer or unresponsive dependency. |
| Source lag rising | Lag climbs continuously over multiple windows | Graph cannot keep up with source or source partition lost consumer. |
| No progress | In/out counters flat while source has data | Deadlock, paused/cancelled subscription, or worker starvation. |
| GC pressure | Pause times/heap occupancy exceed thresholds persistently | Allocation/retention or growing queues/state. |
| Executor saturation | Queue/rejected tasks rise and active workers hit max | Pool too small, blocking tasks, or task deadlock. |
| Late event spike | Late/drop counters spike abruptly | Watermark strategy, clock skew, or upstream disorder. |

Combine alert durations with multiple signals to reduce false positives. For instance, `CPU > 90%` alone does not prove an incident if throughput/latency meet SLA; conversely, low CPU does not prove health if all workers are deadlocked.

### SLOs for Dataflows

SLOs should reflect user impact or data contracts:

- Fraction of valid events committed within deadline.
- End-to-end event latency percentiles.
- Allowed rejection/drop ratio per reason code.
- Source lag or event-time watermark lag targets.
- Recovery time after dependency outages.

Never define an SLO purely as "process is alive." A graph can pass health checks while processing zero events.

## 11. Scenarios and Diagnostic Reasoning

### Scenario A: Sink Missing Records While Queues Are Empty

Observations:

- Source rate is normal.
- `validate.records_rejected_total` rises.
- Filter rate climbs sharply after a config change.
- Queue depth and stage latencies are normal.

Reasoning: records entered the graph but were rejected/filtered before hitting the queues. Compare the new rules/schema version against payload fixtures; trace event IDs to confirm. Do not add workers since there is no backlog to process.

### Scenario B: Queue Growing, Low CPU, Pending Database Pool

Observations:

- Transform input rate exceeds output rate.
- Queue age climbs steadily.
- CPU is low, GC is normal.
- Pending database connection pool waits rise alongside high query latency.

Reasoning: the bottleneck is in I/O/database, not CPU. Inspect slow queries, transactions/locks, pool capacity, and downstream health. Increasing the thread pool could fire even more concurrent queries and overload the database further; raise concurrency only after confirming database headroom.

### Scenario C: Queue Frozen, Workers WAITING, Zero Progress

Observations:

- Source has data and queues are non-empty.
- Output counters are flat.
- Executor workers are all `WAITING` inside `CompletableFuture.join()`.
- Child tasks sit in the same executor's queue.

Reasoning: thread starvation caused by workers waiting on child tasks in the same pool. Refactor the chain to asynchronous composition (`thenCompose`) or establish proper executor/task ownership. Increasing pool size may mask symptoms without fixing the blocking model; under deep task nesting, the pool can still exhaust.

### Scenario D: Thread Dump Reports Circular Lock Wait

Observations:

- Two workers are `BLOCKED` on two different monitors.
- Dumps show thread A holding lock X waiting on Y; thread B holding Y waiting on X.
- Progress counters are frozen.

Reasoning: genuine deadlock. Stop/recover per runbook to restore service while preserving dumps/logs as evidence, then fix lock ordering and add concurrency tests. Restarting provides only temporary relief; without code changes, the deadlock can recur.

## 12. Backpressure: Protective Signal or Bottleneck Symptom?

Backpressure throttles producers when consumers cannot keep pace. It can be intentional, healthy behavior rather than a bug. However, sustained backpressure can signal a congested downstream stage or a nearly full queue.

### Healthy Backpressure

- Consumers lower demand when buffers/in-flight reach limits.
- Producers slow down or pause emissions per protocol.
- Queues do not grow past configured capacity.
- Latency may rise while memory stays bounded and the system continues making progress.
- Once consumers catch up, demand rises and backlogs drain.

### Bottleneck-Driven Backpressure

- One stage consistently processes slower than arrival rate.
- Queue age and source lag climb.
- Downstream dependency latency or resource saturation signals appear.
- Throughput may remain positive yet sit below incoming load.

### Deadlock-Driven Backpressure

- Demand stays zero or queues stay full with no consumer freeing slots.
- Workers hold inputs/resources while awaiting output capacity.
- Progress counters freeze and the wait-for graph forms a dependency cycle.
- Raising capacity only delays deadlock if the circular wait remains.

| Observation | Healthy Backpressure | Bottleneck | Deadlock |
| --- | --- | --- | --- |
| Queue | Bounded, fluctuates with load | Climbs persistently or hugs capacity | Usually full/frozen at capacity |
| Progress | Continues | Slow but advancing | Zero within the stuck task set |
| Resources | Headroom exists or consumer intentionally throttles | One resource/dependency saturated | CPU may be low; tasks wait cyclically |
| Recovery when load drops | Usually fast | Once resource/dependency frees up | Does not self-recover while cycle exists |

### Monitor Demand and Cancellation

With Reactive Streams/Flow, track requested items, emitted items, and outstanding demand per subscriber. Flat demand may mean a slow subscriber, a paused/cancelled subscription, or a blocked callback. Do not infer deadlock purely from `request(0)` or zero demand; inspect subscriber lifecycle and forward progress.

## 13. Checkpoints, Replays, and Post-Incident Reconciliation

After fixing a bug, you must determine which records were processed and which need replay. Checkpoints/offsets are meaningful only when consistency boundaries across source state, operator state, and sink commits are clear.

### Recovery Questions

- What is the latest committed source offset/checkpoint?
- Is operator/window/join state snapshotted consistently with source offsets?
- Did the sink commit records before the source offset was committed?
- Which events can be replayed, and from which partition/sequence?
- Is the sink idempotent by event ID or business key?
- Can replay run concurrently with live traffic while preserving ordering?

If the sink commits before the source checkpoint, a crash can cause events to replay and create duplicates; sink idempotency prevents duplicate side effects. If source offsets commit before sink commits, crashes can lose events. Use appropriate connector/runtime transactions or outbox/inbox patterns to define consistency.

### Post-Recovery Reconciliation

1. Snapshot current offsets/checkpoints and the affected time window.
2. Identify committed, pending, rejected, dropped, and duplicate records.
3. Replay exact partition/sequence ranges; avoid blindly replaying entire topics unnecessarily.
4. Monitor sink idempotency, duplicate counters, and output counts.
5. Reconcile business totals and key-level sequences before closing the incident.

### Do Not Destroy Evidence Too Early

Before restarting, scaling, clearing queues, or resetting offsets, capture thread dumps, queue/lag metrics, error logs, trace IDs, and checkpoints/offsets. Such actions can erase state needed to find root cause or cause data loss.

## 14. Diagnostic Mistakes

| Mistake | Why It Is Wrong | Better Practice |
| --- | --- | --- |
| Concluding data loss from sink count alone | Records may be filtered, rejected, deduplicated, late, or pending | Trace first diverging boundary and outcome counters. |
| Looking only at CPU utilization | I/O waits, lock waits, queues, and deadlocks happen under low CPU | Combine resources, queues, progress, and thread states. |
| Adding workers whenever lag rises | May increase contention or overload downstream | Identify the limiting stage/resource before scaling. |
| Raising queue capacity unboundedly | Only delays overload and increases memory pressure | Use bounded buffers, admission control, and overflow policies. |
| Restarting before collecting evidence | Thread/queue/offset state vanishes | Capture dumps, metrics, logs, traces, and checkpoints first. |
| Labeling every `WAITING` thread a deadlock | Healthy workers wait on inputs or completions | Build a wait-for graph and check progress across intervals. |
| Retrying unboundedly | Can cause livelocks/retry storms and duplicate effects | Use retry budgets, backoff+jitter, idempotency, and DLQs. |
| Measuring only average latency | Hides tail latency and hot partitions | Use p50/p95/p99 histograms and per-partition-group metrics. |
| Putting event IDs in metric labels | Cardinality explodes | Put IDs in logs/traces; keep bounded labels in metrics. |
| Clearing queues/resetting offsets to "clean up" | Can turn backlog into data loss | Reconcile, snapshot, and replay within controlled ranges. |

## 15. Operational Checklist for Abnormal Pipelines

**Diagnosing Data**

- [ ] Identify affected event IDs, keys, partitions, sequences, and time ranges.
- [ ] Check source offsets/lag and upstream emissions.
- [ ] Reconcile input/output/reject/filter/drop/fail/dedup/late counts per stage.
- [ ] Inspect queue depth, oldest item age, in-flight counts, and sink commits.
- [ ] Verify event-time watermarks and allowed lateness if windowed.

**Diagnosing Resources**

- [ ] Check CPU quotas/throttling, runnable threads, and stage processing latency.
- [ ] Check heap, allocations, GC pauses, queue/state retention, and OOM signals.
- [ ] Check executor active/queued/rejected tasks and blocking waits.
- [ ] Check lock contention, database/network/disk, and connection pools.
- [ ] Compare arrival rate against service rate to quantify backlog growth.

**Diagnosing Deadlocks**

- [ ] Verify whether progress counters are frozen or advancing slowly.
- [ ] Capture multiple thread dumps and locate lock owners/waiters.
- [ ] Check `join`/`get`, synchronous callbacks, bounded queues, and circular waits.
- [ ] Distinguish deadlocks from starvation, paused/cancelled subscribers, and livelocks.

**Recovery and Verification**

- [ ] Collect logs/traces/thread dumps/metrics/checkpoints before destructive actions.
- [ ] Apply fixes targeting the true bottleneck; throttle admission if queues near capacity.
- [ ] Replay bounded ranges with idempotency; never commit offsets prematurely.
- [ ] Verify queues/lag drain, throughput balances, and output reconciliation passes.
- [ ] Document root cause, trigger, impact scope, and preventive actions.

## 16. Self-Check Exercises

**Question 1.** Source rate is normal and queues are empty, yet sink count is low and reject counter rises. What should you check first?

**Answer:** Validation/schema/business rules at the first boundary; inspect event IDs and rejection reasons. Do not add workers when no backlog exists.

**Question 2.** Queues grow steadily, input rate exceeds output rate, and pending database pool counts climb. Which category is most likely?

**Answer:** A resource bottleneck in the database/I/O or connection pool; inspect query latency, locks, pool limits, and dependency capacity.

**Question 3.** CPU is low, queues stay unchanged, and workers wait on each other across two locks. What might this be?

**Answer:** Deadlock; build a wait-for graph from thread dumps to pinpoint the circular wait.

**Question 4.** Why can we not conclude a record is lost simply because the sink has not seen it?

**Answer:** The record may still sit in queues/in-flight, be late per watermark, await commit, have been filtered/rejected, or reside behind a lagging sink read replica.

**Question 5.** With `λ = 900 records/s` and `μ = 600 records/s`, roughly how fast does backlog grow per second?

**Answer:** Roughly 300 records/s if rates stay relatively steady.

**Question 6.** What does Little's Law `L = λW` help estimate?

**Answer:** Average work in the system equals average throughput times average residence time under steady-state conditions.

**Question 7.** Does a thread in `WAITING` state prove a deadlock?

**Answer:** No. It may be normally waiting on a queue or future; determine the dependency and check progress/wait-for cycles.

**Question 8.** Two tasks retry conflicts continuously, CPU and attempt counters climb, yet commits stay flat. What phenomenon is this?

**Answer:** Likely livelock or a retry storm; apply backoff with jitter, retry budgets, and contention reduction.

**Question 9.** Why can increasing a thread pool make a pipeline slower?

**Answer:** CPU/context switching, lock contention, downstream overload, and concurrent in-flight requests may rise; locate the bottleneck before scaling.

**Question 10.** Before restarting a deadlocked pipeline, what evidence should be saved?

**Answer:** Multiple thread dumps over time, queue/lag metrics, logs/traces, event IDs, source offsets/checkpoints, and sink commit status.

## Key Takeaways

- **Missing data** must be traced to the first diverging boundary: not yet arrived, rejected, filtered, dropped, deduplicated, late, pending, or committed.
- **Resource bottlenecks** usually preserve forward progress while queues/lags/latencies rise; pinpoint whether CPU, memory/GC, executors, locks, network, disk, or dependencies cap throughput.
- **Deadlocks** are wait cycles unable to advance on their own; use thread dumps and wait-for graphs to locate lock/queue/future dependency cycles.
- **Starvation** occurs when a task lacks resources despite ongoing system progress; **livelock** is continuous activity yielding no useful progress.
- Measure input/output/reject/drop/fail counts, queue depth/age, source lag, watermarks, in-flight counts, and sink commits per stage/partition.
- Combine metrics with event IDs in logs and distributed traces; avoid high-cardinality metric labels.
- Backpressure can be healthy protection; distinguish it from prolonged bottlenecks and deadlocks via progress, queues, and wait states.
- Before restarting, clearing queues, or resetting offsets, collect evidence; recover with controlled replays and idempotency.
- Verify recovery through throughput, queues/lag, output reconciliation, and business invariants rather than process health alone.

When a pipeline exhibits anomalies, determine **which boundary stops records, which stage falls behind, and which tasks wait on what conditions**. These three questions separate data gaps, resource bottlenecks, and deadlocks, guiding evidence-based fixes and verified data recovery.

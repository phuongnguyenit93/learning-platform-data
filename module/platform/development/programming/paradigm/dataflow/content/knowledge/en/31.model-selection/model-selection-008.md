# Considering Ordering, Time, Recovery, and Resource Requirements

## Lesson Objectives

When selecting an execution model for a dataflow system, throughput is not the sole criterion. A pipeline can process very quickly yet still be wrong if it completes events out of business order, closes windows too early, creates duplicate side effects on replay, or holds too much pending data. Conversely, forcing the entire pipeline to run sequentially keeps ordering simple, but wastes resources and fails throughput targets.

This lesson presents a method to select an execution model from four groups of requirements:

1. **Ordering:** is global, per-key, per-partition, or unordered execution required?
2. **Time:** does processing follow processing time, event time, deadlines, windows, or periodic schedules?
3. **Recovery:** when failures occur, how much data can be lost, how is replay handled, and are side effects applied once per contract?
4. **Resources:** what are the budgets for CPU, memory, queues, state, network, disk, and concurrency?

After this lesson, learners will be able to:

- Translate business requirements into testable ordering, time, recovery, and resource contracts.
- Distinguish mandatory hard constraints from optimization goals.
- Choose among batch, micro-batch, `CompletableFuture` DAG, Reactive Streams, actor/mailbox, and distributed stream processing.
- Identify costs of serialization, reorder buffers, watermarks, checkpoints, and replay.
- Design bounded concurrency, backpressure, and state retention within budget.
- Select appropriate idempotency, checkpoint, transaction, and replay strategies.
- Evaluate trade-offs using a decision matrix and realistic workloads.
- Test ordering, time, recovery, and resource bounds before deployment.

## 1. Start from the Operational Contract

The dataflow model describes dependencies between processing steps. The execution model determines how dependencies are scheduled, parallelized, stateful, and recovered. The same logical graph can run as a batch job, futures, reactive streams, or a distributed stream processor; each choice introduces distinct trade-offs.

~~~mermaid
flowchart TD
    R["Business requirements"] --> O["Ordering contract"]
    R --> T["Time contract"]
    R --> F["Recovery contract"]
    R --> C["Resource budget"]
    O --> G["Hard constraints"]
    T --> G
    F --> G
    C --> G
    G --> M["Select execution model"]
    M --> V["Testing and benchmarking"]
    V --> D["Deploy / adjust"]
~~~

### 1.1. Hard Constraints and Optimization Goals

A hard constraint is a condition the system must uphold. Examples:

- All updates for the same account must be applied in sequence-number order.
- Notifications must never be emitted before payment commits.
- Valid events within a 30-minute window must have a chance to join even if arriving late.
- After a restart, acknowledged events must not be lost.
- Worker memory must not exceed 2 GiB.

An optimization goal is something we want to improve, but can trade off within contract limits:

- Increase throughput.
- Reduce p99 latency.
- Reduce compute or network cost.
- Increase parallelism.
- Reduce checkpoint duration.

Never use benchmark scores to compensate for violating a hard constraint. A model that cannot maintain mandatory ordering or meet the recovery contract must be disqualified before scoring throughput.

### 1.2. Input Questionnaire Table

| Group | Questions That Must Be Answered |
|---|---|
| Ordering | Global, per-key, per-partition, causal, or unordered? |
| Time | Event time or processing time? Deadlines? Windows? Allowed lateness? |
| Recovery | RPO/RTO? Replayable source? Checkpoints? Idempotent sink? |
| Resources | CPU, heap, disk, network, concurrency, and queue budgets? |
| Load | Average/peak input rate? Burst duration? Key skew? Record size? |
| Output | Append-only, update/retract, or materialized state? |

If these questions cannot be answered yet, architectural choices still rest on assumptions.

## 2. Ordering Requirements: What Must Come First?

Not every pipeline requires global ordering. Define the exact ordering scope to avoid over-serializing or corrupting state.

### 2.1. Ordering Types

| Type | Contract | Example |
|---|---|---|
| Global order | All records follow a single sequence | Single-stream ledger, ordered migrations |
| Per-key order | Records with the same key preserve order; different keys run in parallel | Account, order, device updates |
| Per-partition order | Ordering preserved only within a source partition | Partitioned log consumer |
| Causal order | Preserves causal relationships among dependent events | Created before Paid, Paid before Shipped |
| Unordered | Results may complete in any order | Independent image resizing, independent enrichment |
| Deterministic output order | Process in parallel but emit results in a defined sequence | File export requiring stable ordering |

### 2.2. Global Order Has a Cost

Preserving global order typically requires a single sequencer or single execution lane. It creates a serialization point, limits parallelism, and can cause head-of-line blocking: one slow event holds back all subsequent events.

Choose global order only when consumers or business rules genuinely require it. If each customer is independent, per-customer ordering usually scales far better.

### 2.3. Per-Key Ordering

Partitioning by key routes all events for the same entity to the same logical owner:

~~~mermaid
flowchart LR
    S["Input events"] --> P["Partition by accountId"]
    P --> A["Account A: sequential"]
    P --> B["Account B: sequential"]
    P --> C["Account C: sequential"]
    A --> O["Output"]
    B --> O
    C --> O
~~~

Different keys can run concurrently. Within the same key, execute sequentially or use a sequence gate. Define key normalization, null keys, hash stability, and rescaling behavior.

### 2.4. Ordering and Concurrency Are Not Mutually Exclusive

A stage can run many keys in parallel while executing sequentially within each key. This is often the right balance for stateful dataflow:

- Parallelism across keys.
- Serialization within a key.
- Explicit state ownership.
- No need to reorder the entire stream.

If the same key is processed by multiple workers without coordination, state updates can race or complete out of order.

### 2.5. Reorder Buffers

When work completes out of order yet output must be ordered, attach a sequence number before processing. A reorder buffer holds completed results until the next sequence number appears.

This buffer needs:

- Maximum record count and byte size.
- Timeout or gap policy when a sequence is missing.
- Backpressure when the buffer fills.
- Metrics for oldest pending sequence and reorder wait.
- Recovery state if results completed but were not yet emitted.

Never deploy an unbounded reorder buffer: one stalled task can cause all subsequent results to pile up.

## 3. Java 17: Sequential per Key, Parallel Across Keys

The following example chains tasks for the same key onto a `CompletableFuture` chain. Each key has its own tail; different keys share an executor to run in parallel.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public final class PerKeySerialExecutor<K> {
    private final Executor executor;
    private final Map<K, CompletableFuture<Void>> tails = new HashMap<>();

    public PerKeySerialExecutor(Executor executor) {
        this.executor = Objects.requireNonNull(executor);
    }

    public synchronized CompletionStage<Void> submit(
            K key,
            Runnable task) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(task);

        CompletableFuture<Void> previousTail = tails.getOrDefault(
            key,
            CompletableFuture.completedFuture(null)
        );

        CompletableFuture<Void> execution = previousTail
            .thenRunAsync(task, executor);
        tails.put(key, execution);
        execution.whenComplete((ignored, failure) -> {
            if (failure == null) {
                synchronized (PerKeySerialExecutor.this) {
                    if (tails.get(key) == execution) {
                        tails.remove(key);
                    }
                }
            }
        });
        return execution;
    }

    public synchronized void resumeAfterRecovery(K key) {
        Objects.requireNonNull(key);
        CompletableFuture<Void> failedTail = tails.get(key);
        if (failedTail == null) {
            return;
        }
        if (!failedTail.isCompletedExceptionally()) {
            throw new IllegalStateException(
                "Key can only resume after its failed tail has completed"
            );
        }
        tails.remove(key);
    }
}
~~~

This code enforces order according to the sequence in which `submit` calls are accepted for each key. If multiple threads call `submit` concurrently, monitor lock acquisition order does not necessarily match source sequence order. When the source has sequence numbers, verify sequences before submitting or partition the source by key.

The example chooses fail-closed behavior: if a key's task fails, its tail remains in an exceptional state and subsequent tasks for that key do not execute. Callers must observe the `CompletionStage` so failed events are not acknowledged. Only after pausing the source, handling/replaying uncommitted events, and confirming prior futures completed should `resumeAfterRecovery` be called to reopen the key. Do not call this method merely to ignore errors; state must be recovered first.

This example uses an in-memory map without bounding active keys. Production requires bounded admission, key cleanup, timeouts, bounded executor queues, and durable recovery. Do not treat this snippet as a complete keyed state backend.

## 4. Time Requirements: When Did an Event Happen?

Dataflow can operate under different notions of time. Choosing wrong time semantics leads to subtle bugs: valid events dropped, windows closed prematurely, or deadlines missed.

### 4.1. Processing Time

Processing time is when a worker executes an event. Suitable when:

- Decisions rely on system receipt/processing time.
- Request or retry timeouts.
- Cache TTLs and operational housekeeping.
- Latency reflects worker wall-clock execution time.

Processing time is easy to implement, yet results vary with load, network delays, and scheduler timing.

### 4.2. Event Time

Event time is the timestamp attached to an event at its source. Suitable for:

- Reporting by business occurrence time.
- Windowed aggregations.
- Joining two streams over a time interval.
- Analyzing late or out-of-order events.

Event-time processing requires watermarks or a completeness policy to decide when windows can close and state can be cleaned up.

### 4.3. Deadlines and Timers

A deadline is the point by which an operation must finish or be considered overdue. Distinguish:

- Caller timeout: caller stops waiting.
- Task cancellation: the computation itself is asked to stop.
- Dependency timeout: HTTP/database operation is time-bounded.
- Business deadline: event must be processed before a business cutoff.

Cancelling a `CompletableFuture` does not guarantee underlying tasks automatically stop. Propagate cancellation to clients or tasks, close resources, and determine outcomes if a remote operation already committed.

### 4.4. Watermarks and Late Data

A watermark represents event-time progress according to runtime/source policy. It is not a mathematical proof that no older event will ever arrive. Allowed lateness and late-data policies determine whether events arriving after the watermark update results, route to a side output, or are rejected.

With multiple inputs, the combined watermark is typically governed by the slowest input. Idle partitions, clock skew, or source lag can stall watermarks and hold state longer than expected.

### 4.5. Comparing Time Models

| Requirement | Appropriate Mechanism | Risks to Manage |
|---|---|---|
| API timeout | Processing-time timeout | Remote call may keep running after caller times out |
| Report by business day | Event-time window | Late events and watermarks |
| Match order with payment within 30 minutes | Event-time interval join | Join state and cleanup |
| Retry after transient error | Backoff timer | Retry storms and overall deadline |
| Expire cache after 10 minutes | TTL/clock policy | Clock jumps and invalidation |
| Cron reconciliation | Scheduled batch | Job overlap and missed runs |

## 5. Recovery Requirements: When Failures Happen, What Is Preserved?

Recovery is more than restarting a process. You must verify whether received data, updated state, committed outputs, and acknowledged offsets remain consistent.

### 5.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum data loss tolerable after an incident.
- **RTO (Recovery Time Objective):** target time to restore service.

Near-zero RPO typically requires durable inputs and appropriate checkpoints/transactions. Low RTO requires fast state restoration, sensible checkpoint intervals, parallel recovery, and automation. Both objectives can increase storage, network, and compute costs.

### 5.2. Replay from a Durable Log

A durable log source allows re-reading events after a committed offset. Replay helps when:

- A process crashes before committing state.
- A consumer needs to rebuild a materialized view.
- New logic versions are deployed and require backfilling.
- Results must be reconciled against an authoritative data source.

Replay requires idempotent handlers or sinks with transactions/deduplication. Replaying an event that already sent an email or charged a payment can duplicate side effects.

### 5.3. Checkpoints

A checkpoint persists a consistent snapshot of source positions and operator state. On restore, the runtime resumes from that snapshot and replays inputs after the checkpoint.

Checkpoints are correct only when state and source positions represent a consistent cut. External side effects require dedicated transaction or idempotency protocols.

~~~mermaid
sequenceDiagram
    participant S as Source
    participant O as Operator state
    participant K as Checkpoint
    participant D as Durable sink
    S->>O: Event e1
    O->>D: Commit output e1
    S->>K: Source position
    O->>K: State snapshot
    Note over S,K: Snapshot must represent the same consistent cut
    S->>O: Event e2
    Note over O,D: Crash and restore may replay e2
~~~

### 5.4. Delivery and Effect Semantics

| Semantics | Meaning | Requirements |
|---|---|---|
| At-most-once | Events may be lost; no retries that cause duplicates | Early ACK or ignore errors; accept loss |
| At-least-once | Events are redelivered until acknowledged | Idempotent handler/sink or deduplication |
| Exactly-once processing | Runtime controls state/input replay within checkpoint scope | Checkpoints and source integration |
| Exactly-once effect | External effect is observed once per contract | Transactional sink, idempotency key, or outbox/inbox |

Exactly-once processing does not automatically turn an external API into an exactly-once effect. Calling a payment API and crashing before writing a checkpoint can cause replay to call the API again. Only an idempotency key or transaction at the target system resolves that boundary.

### 5.5. State Migration and Schema Versioning

When deploying new versions, old state may need conversion:

- Version serialized state schemas.
- Default values for new fields.
- Key/partition mapping when changing parallelism.
- Rollback compatibility.
- Retention for tombstones and deduplication markers.

Never delete state or change key formats without a savepoint/migration plan and restore testing.

## 6. Resource Budgets: How Much Can the System Sustain?

Model selection requires budgeting the entire pipeline, not just CPU.

| Resource | Question | Control Mechanism |
|---|---|---|
| CPU | Are transforms CPU-bound or blocking? | Worker pools, parallelism, CPU quotas |
| Heap | How much do records, objects, and in-flight futures consume? | Max record size, bounded queues, batch limits |
| Queues | How long can bursts last before filling up? | Backpressure, admission control |
| State | How do key/window/join states grow? | Semantic TTLs, state budgets, eviction policies |
| Disk | How much do checkpoints, spills, and compaction need? | Quotas, retention, capacity alerts |
| Network | How much shuffling, fan-out, and remote calls occur? | Partitioning, batching, concurrency limits |
| Threads | How long do blocking tasks occupy workers? | Dedicated bounded pools, timeouts |
| Connections | How many requests can downstream handle? | Connection pools, semaphores, rate limits |

### 6.1. Little's Law and In-Flight Work

For a stable system:

\[
L = \lambda \times W
\]

Where \(L\) is the average number of items in the system, \(\lambda\) is throughput (records/second), and \(W\) is average residence time from entry to completion (seconds).

Example: 2,000 requests/second with an average completion time of 0.2 seconds:

\[
L = 2{,}000 \times 0.2 = 400
\]

The pipeline holds roughly 400 in-flight requests on average. If latency doubles at constant input rate, in-flight count also doubles without admission control.

### 6.2. Estimating Queue Memory

Estimating queue payload memory:

\[
M_{queue} \approx Q \times S_{retained}
\]

\(Q\) is capacity in records and \(S_{retained}\) is actual retained bytes per record, including object graphs, wrappers, callbacks, and metadata when stored on heap.

Example: queue of 10,000 tasks, each retaining an average of 32 KiB:

\[
M_{queue} \approx 10{,}000 \times 32\,\text{KiB} \approx 312.5\,\text{MiB}
\]

This excludes thread stacks, executor bookkeeping, operator state, GC overhead, and response buffers. Queue capacity must fit within the total heap budget.

### 6.3. Bursts and Time to Queue Saturation

If arrival rate \(\lambda\) exceeds service rate \(\mu\), the queue grows at approximately \(\lambda - \mu\). Time until a queue of capacity \(Q\) fills:

\[
T_{full} \approx \frac{Q}{\lambda-\mu}
\]

Example: arrival 5,000 records/s, processing 4,000 records/s, queue capacity 60,000 records:

\[
T_{full} \approx \frac{60{,}000}{1{,}000}=60\text{ seconds}
\]

Queues absorb bursts only for this duration. For long-term stability, reduce arrivals, increase service capacity, or apply backpressure/admission policies.

### 6.4. State Retention

For state growing with rate and retention:

\[
N_{state} \approx \lambda \times T_{retention}
\]

Longer windows, larger allowed lateness, or stalled watermarks all grow state. Choosing event-time semantics must be paired with state budgets and late-data policies.

## 7. Comparing Execution Models

The matrix below serves to screen options. Specific runtimes may have different semantics; verify documentation and configuration for the chosen implementation.

| Model | Typical Ordering | Time Model | Recovery | Resource Behavior |
|---|---|---|---|---|
| Sequential / batch | Loop order or explicit sort | Batch time, processing time | Rerun batch, per-job checkpoints | Easy to bound; holding batches can consume memory |
| Micro-batch | Ordered within batch; across batches per commit | Periodic processing time, can carry event time | Per-batch commit/checkpoint | Bursty per batch, batch-wait latency |
| `CompletableFuture` DAG | No completion order guarantee; explicit dependencies | Deadlines/timeouts and processing time | Custom replay/state/sink design | Needs bounded executors and in-flight limits |
| Reactive Streams | Follows demand signals; order depends on publisher/operator | Processing time; event time needs operators/runtime | Depends on source, processor, and sink | Backpressure via `request(n)` |
| Actor / mailbox | Usually sequential within one actor/mailbox | Timers and processing time; event time needs custom logic | Mailbox/state persistence framework-dependent | Needs bounded mailboxes and supervision |
| Distributed stream processor | Usually per-key/partition, can reorder across partitions | Event time, watermarks, windows | Checkpoints, replay, and state backends | Distributed state/queues/network/disk |
| Synchronous Dataflow | Follows known token rates and schedules | Logical steps/cycles | Runtime-dependent; deterministic state/schedule | Predictable when rates/static graph hold |
| Kahn Process Network | FIFO channels, processes read/write tokens | Token order; timing depends on runtime | Must add persistence/checkpoints | Unbounded channels in classical model; implementations need bounds |

### 7.1. Sequential or Batch

Choose when:

- Inputs can be grouped into finite sets.
- Throughput fits one or a few workers.
- Ease of reruns and reconciliation matters more than low latency.
- Maintenance windows or periodic schedules exist.

Pros: ordering and recovery are straightforward. Cons: batch-level latency, long runtimes, and potential need to re-read large datasets.

### 7.2. CompletableFuture DAG

Choose when:

- A request must merge results from multiple asynchronous dependencies.
- The graph is relatively small and expressible via stages.
- Fan-out/fan-in, timeouts, and composition are needed.
- Executors, cancellation, and error propagation can be managed directly.

Futures do not automatically provide durable stream state, watermarks, or replay. Those require separate source and persistence layers.

### 7.3. Reactive Streams

Choose when:

- Producers and consumers run at different speeds.
- Demand and backpressure must propagate through a pipeline.
- Data arrives continuously and consumers process via operator chains.
- In-flight elements must be bounded.

Reactive Streams defines Publisher/Subscriber and demand protocols; it does not provide distributed checkpoints, exactly-once sinks, or event-time windows on its own.

### 7.4. Actors and Mailboxes

Choose when:

- State belongs to a specific entity/actor.
- Per-mailbox message ordering suffices.
- Many independent entities run in parallel.
- Actor-level supervision and isolation help manage failures.

Mailboxes must have bounds or full-queue policies. Persistence, replay, and delivery guarantees depend on framework and configuration.

### 7.5. Distributed Stream Processor

Choose when:

- Inputs are continuous and large.
- Event-time windows/joins, watermarks, and stateful processing are needed.
- Key partitioning and multi-worker scaling are needed.
- Runtime checkpoints, replay, state restoration, and observability are needed.

Costs include cluster operations, state backends, network shuffles, checkpoint storage, and schema/state migrations.

### 7.6. Synchronous Dataflow and Kahn Process Networks

SDF fits when actor production/consumption rates are known upfront, enabling static calculation of schedules and buffer sizes. KPN fits when processes communicate via FIFO channels and dependencies are represented by token flows; however, unbounded channels in the classical model may not translate directly to resource-constrained production.

If rates vary with input or involve unpredictable external I/O, verify whether static scheduling assumptions still hold or whether a dynamic runtime is required.

## 8. Decision Matrix: Selecting by Hard Constraints

The matrix below helps shortlist models for prototyping. Suitability ratings are initial guidance, not a substitute for verifying semantics.

| Primary Need | Model to Evaluate First | Additional Requirements |
|---|---|---|
| Strict global order, finite input | Sequential/batch or single partition | Durable inputs and per-batch checkpoints |
| Per-key order, many independent keys | Keyed actors or partitioned stream processor | Stable keys, state ownership, and rescaling |
| Fan-out/fan-in within one request | `CompletableFuture` DAG | Bounded executors, timeouts, cancellation |
| Continuous flow with demand/backpressure | Reactive Streams | Durable source/sink if recovery is needed |
| Event-time windows/joins and late data | Distributed stream processor | Watermarks, allowed lateness, state budgets |
| Fixed rates, static graph | Synchronous Dataflow | Validate production/consumption rates |
| Process pipeline over FIFO channels | Kahn Process Network | Bounded channels and deadlock analysis |
| Replay and stateful recovery critical | Durable log + checkpointed stream runtime | Idempotent/transactional effects |
| Tightly constrained resources | Bounded batch or bounded streaming | Explicit queues, state, and record-size limits |

### 8.1. Decision Sequence

1. Eliminate models that cannot meet the ordering contract.
2. Eliminate models that cannot express the required time semantics.
3. Eliminate models that cannot meet RPO/RTO and effect semantics.
4. Eliminate configurations exceeding resource budgets.
5. Benchmark remaining candidates on representative workloads.

This order avoids picking a fast runtime only to build custom layers afterward to patch missing semantics.

## 9. Combining Models When a Pipeline Has Diverse Stages

A system does not have to use a single execution model. Example:

~~~mermaid
flowchart LR
    B["Durable event log"] --> S["Distributed stream processor"]
    S --> K["Per-key stateful stage"]
    K --> R["Reactive bounded connector"]
    R --> F["CompletableFuture remote enrichment"]
    F --> T["Transactional sink / outbox"]
    T --> B
~~~

- Durable log preserves replayability.
- Distributed stream processor manages partitions, state, and event time.
- Reactive connector propagates demand to protect downstream.
- `CompletableFuture` orchestrates a group of independent remote calls.
- Transactional sink/outbox protects external effects.

At every boundary, define ownership of ordering, timeouts, retries, cancellation, and ACKs. Never let two layers retry without an idempotency key, as nested retries can multiply call counts.

## 10. Scenario 1 — Preserving Per-Account Update Order

A ledger system receives continuous debits/credits. Two events for the same account must apply in sequence-number order; different accounts can run in parallel.

### Requirements

- Per-account ordering.
- Zero sequence gaps accepted.
- Acknowledged events must recover after restarts.
- No single hot account may exhaust memory.

### Selection

Keyed partitions or per-account actors are top candidates. Partition sources by `accountId`, or use a sequence gate in the operator. State and offsets must checkpoint consistently.

Fanning out all events via `CompletableFuture` without per-key sequencing does not fit. A multi-threaded executor could complete sequence 12 before sequence 11.

### Testing

- Send sequences 10, 12, 11 and verify the gap policy.
- Send parallel updates across many accounts and verify per-account ordering.
- Crash after state update but before ACK.
- Restore and replay to prove debits/credits are not double-applied.

## 11. Scenario 2 — Time-Based Event Joining

A delivery platform joins `PickupScanned` and `Delivered` by `shipmentId`. Events can arrive late due to offline devices. Business rules allow joining events within a time window with a late-data policy.

### Requirements

- Event-time semantics.
- Interval join by `shipmentId`.
- 10-minute allowed lateness.
- Bounded state cleanup.
- Corrections supported by sink or late events routed separately.

### Selection

A distributed stream processor with event time, watermarks, and a state backend fits better than plain `CompletableFuture` chains. Futures work for remote enrichment of a single shipment, but do not replace watermarks and persistent join state.

### Testing

- In-order and out-of-order events.
- Events arriving before and after watermarks.
- Idle partitions resuming activity.
- Worker restarts while join state remains unmatched.
- State growth when one side stops emitting.

## 12. Scenario 3 — Short-Deadline Fan-Out API

An API must call inventory, pricing, and eligibility in parallel and merge them into a quote. Each dependency has its own timeout, and the request has an overall deadline.

### Requirements

- Return results only when mandatory dependencies finish or the deadline expires.
- Completion order does not matter.
- Cancelled requests propagate cancellation to dependencies where possible.
- Concurrent requests and connections are bounded.

### Selection

`CompletableFuture` DAG fits fan-out/fan-in well. Use bounded `ThreadPoolExecutor`s or async clients with bounded connection pools, timeouts, bulkheads, and cancellation.

If inventory updates continuously and needs multi-stage backpressure, Reactive Streams can drive ingestion pipelines; there is no need to turn a simple request fan-out into a distributed stream job.

### Testing

- One slow dependency, one failing dependency.
- Caller cancels before remote calls complete.
- Full executor/connection pools.
- Timeout occurring after a remote service already committed.
- Retries causing no duplicate side effects.

## 13. Scenario 4 — Rerunnable Periodic Batch Processing

A nightly report reads the previous day's data, computes totals, and writes files. Sub-second results are unnecessary; rerunnability and reconciliation are required.

### Selection

Sequential batch or parallel batch fits well. Partition by key/file for parallel processing if aggregates are mergeable. Write outputs to temporary/versioned paths and publish atomically on job completion.

If considering streaming solely to process a finite batch, justify that operational and state runtime costs beat batch.

### Testing

- Rerunning the same input snapshot yields the same output.
- Crashing mid-partition and resuming.
- Inputs changing while the job runs.
- Publishing outputs twice.
- Empty partitions and abnormally large partitions.

## 14. Scenario 5 — Devices Emitting Telemetry at Variable Rates

Thousands of devices emit telemetry. Consumers may slow down due to downstream storage. Memory must be bounded and no single device may monopolize resources.

### Selection

Reactive Streams or distributed streaming with bounded buffers, per-device partitioning, demand propagation, and per-tenant/device quotas. Pair with a durable broker if replay is needed.

Define a loss policy: which telemetry can be sampled/dropped versus strictly retained. Do not apply one drop policy to every event type.

### Testing

- Bursts exceeding service rate.
- Downstream stops reading.
- A single device emitting at abnormal rates.
- Full buffers and source pausing.
- Broker retention filling or consumer lag rising.

## 15. Scoring Options After Passing Hard Gates

When multiple options satisfy the contract, score them for comparison. Use a 1–5 scale where 5 best fits the workload. System owners must assign weights.

Example weights:

| Criterion | Illustrative Weight |
|---|---:|
| Ordering support | 25% |
| Time semantics | 20% |
| Recovery/effect guarantees | 25% |
| Resource efficiency | 20% |
| Operational complexity | 10% |

Total score:

\[
Score = \sum_i weight_i \times rating_i
\]

Never use scores to rationalize a violated hard constraint. If a system requires event-time joins and a candidate lacks required watermark/state semantics, that candidate is disqualified regardless of high throughput.

### Scoring Example

Suppose a pipeline needs per-key order, event-time windows, checkpoints/replay, and memory limits. Two remaining candidates are:

- Candidate A: `CompletableFuture` service with a custom durable log.
- Candidate B: Distributed stream processor with keyed state and an event-time runtime.

A may be simpler for request fan-out, yet requires custom windowing, watermarks, and state recovery. B aligns better with streaming semantics, yet carries higher operational cost. Benchmark both and assess the team's operational readiness before deciding.

## 16. Anti-Patterns in Model Selection

| Anti-pattern | Why It Causes Issues | Mitigation |
|---|---|---|
| Choosing solely by throughput benchmarks | Can violate ordering/time/recovery | Apply hard gates before benchmarking |
| Global ordering for all keys | Creates bottlenecks and head-of-line blocking | Use per-key order if business allows |
| Futures for every event stream | Lacks built-in durable state/watermarks | Choose a stream runtime when those semantics are needed |
| Assuming Reactive Streams means exactly-once | Demand is not transactions/recovery | Add durable sources and idempotent sinks |
| Assuming checkpoints mean exactly-once side effects | External APIs sit outside checkpoints | Use transactions/outbox/idempotency |
| Unbounded queues to absorb bursts | Unbounded backlog and heap growth | Bounded queues and backpressure |
| Short TTLs to shrink state | Can evict still-valid data | Align TTLs with time contracts |
| Adding workers to fix slowness | Can worsen contention/downstream overload | Measure bottlenecks, enforce concurrency quotas |
| Retrying at multiple layers | Retry storms and duplicates | Single retry owner, budgets, and idempotency |
| Ignoring state migration | Upgrades/rescales lose or corrupt state | Versioned state and restore tests |
| Choosing actors with unbounded mailboxes | One slow actor queues unbounded messages | Bounded mailboxes and overflow policies |
| Using SDF when rates are unstable | Static schedules become invalid | Use dynamic scheduling or another model |

## 17. Selection and Verification Process

Follow this sequence:

1. List pipeline events, entity keys, and dependencies.
2. Write ordering contracts for each stage.
3. Select time semantics and define windows, deadlines, watermarks, and lateness.
4. Define RPO/RTO, source replay, checkpoints, and external effect guarantees.
5. Measure workload: average/peak rates, bursts, record sizes, key skew, and latency.
6. Budget queues, in-flight work, state, heap, disk, network, and connections.
7. Eliminate candidates failing hard gates.
8. Build small prototypes for remaining candidates.
9. Run correctness tests before performance benchmarks.
10. Benchmark representative workloads and fault scenarios.
11. Test checkpoint/restore, rescaling, backpressure, and overload.
12. Roll out via canary, monitor invariants, and prepare rollback.

### Mandatory Test Suite

| Category | Tests |
|---|---|
| Ordering | Reordered inputs, duplicates, concurrent same-key updates, missing sequences |
| Time | Late events, watermark stalls, idle partitions, timeouts, clock skew |
| Recovery | Crashes before/after commit, replay, checkpoint restore, state migration |
| Resources | Full queues, state limits, hot keys, downstream slowdowns, disk quotas |
| Side effects | Retries after commit, timeouts with unknown outcome, idempotency keys |
| Performance | Peak load, sustained load, bursts, p99 latency, GC and checkpoint durations |

## 18. Metrics to Verify the Chosen Model Remains Suitable

### Ordering

- Sequence gaps and out-of-order counts.
- Per-key queue depth.
- Reorder buffer size and oldest wait time.
- Head-of-line blocking duration.

### Time

- Event-time lag.
- Watermark lag per input/partition.
- Late event and dropped/side-output counts.
- Deadline timeout and cancellation counts.

### Recovery

- Checkpoint duration/size/failures.
- Replay lag and recovery duration.
- Duplicate effects / deduplication hits.
- Outbox age and pending count.
- Restore failures and state migration duration.

### Resources

- CPU utilization and saturation.
- Heap usage, allocation rate, and GC pauses.
- Queue records/bytes and rejections.
- In-flight requests and connection usage.
- State bytes, disk usage, and checkpoint storage.
- Network shuffles, retries, and downstream saturation.

Metrics must map to SLOs and thresholds. Low CPU alone does not prove a healthy pipeline if queues, state, or event-time lag are growing.

## 19. Decision Checklist

### Ordering

- [ ] Determined global, per-key, per-partition, causal, or unordered requirements?
- [ ] Sequence numbers or stable keys present where needed?
- [ ] Reorder buffers bounded with gap policies?
- [ ] Does rescaling preserve state ownership and ordering?

### Time

- [ ] Distinguished event time from processing time?
- [ ] Do deadlines, timeouts, and cancellation have clear semantics?
- [ ] Are windows/intervals/watermarks/allowed lateness defined?
- [ ] Are idle-partition and late-event policies defined?

### Recovery

- [ ] Are concrete RPO/RTO targets set?
- [ ] Does the source support durable replay?
- [ ] Do checkpoints capture consistent source positions and operator state?
- [ ] Do sinks support transactions or idempotency for side effects?
- [ ] Are state schema migrations and tombstone retention accounted for?

### Resources

- [ ] Are queues bounded by both record count and bytes?
- [ ] Does in-flight work have a concurrency budget?
- [ ] Does state have retention policies and maximum size limits?
- [ ] Do disk/checkpoint/network/connection pools have quotas?
- [ ] Does backpressure propagate to sources or admission boundaries?

### Operations

- [ ] Are correctness tests in place for ordering/time/replay/overflow?
- [ ] Do benchmarks include peak loads and skew?
- [ ] Can metrics detect contract violations?
- [ ] Are canary and rollback criteria established?

## 20. Applied Exercises

### Exercise 1 — Ordering Contract

A pipeline processes 10 million accounts. Events for the same account must stay ordered, while different accounts are independent. Select partitioning and scheduling strategies; explain why global order wastes resources.

### Exercise 2 — Event Time or Processing Time?

A dashboard displays revenue by transaction origination date, yet the API must respond within 200 ms. Separate which stages need event-time streams versus low-latency queries.

### Exercise 3 — Recovery

A worker writes output to an external API and crashes before checkpointing. Describe how replay causes duplicates and design idempotency/outbox mechanisms to protect effects.

### Exercise 4 — Queue Budget

Input is 6,000 records/s, service rate is 5,000 records/s, and queue capacity is 30,000 records. Calculate how long until the queue fills if rates remain constant. List actions to take before saturation.

### Exercise 5 — Model Selection

A request calls three independent services, needs results within 300 ms, and retains no long-term state. Compare a `CompletableFuture` DAG against a distributed stream processor.

### Exercise 6 — Streaming Recovery

A pipeline requires a 15-minute event-time interval join, 5-minute allowed lateness, and 30-second checkpoints. Identify needed runtime capabilities and state/resource metrics to track.

### Exercise 7 — Mailbox Overflow

An actor processing one key slows down while producers keep sending. Propose a bounded mailbox policy and explain when pausing, rejecting, or dead-lettering fits.

### Exercise 8 — Static Dataflow

An audio graph has fixed production/consumption rates. Explain when SDF can compute buffer sizes statically and what changes if a node introduces unpredictable I/O latency.

## 21. Summary

Selecting a dataflow execution model begins with the semantics that must be protected. Ordering dictates serialization boundaries; time semantics dictate windows, timers, and cleanup timing; recovery contracts dictate durable sources, checkpoints, replay, and idempotent effects; resource budgets dictate queues, concurrency, state, and backpressure.

Batch, `CompletableFuture`, Reactive Streams, actors, distributed stream processors, SDF, and KPN address different facets of the problem. Eliminate candidates that violate hard constraints first, then benchmark the remaining options on representative workloads and failure scenarios. The right model is one that honors contracts within resource and operational costs your system can sustain.

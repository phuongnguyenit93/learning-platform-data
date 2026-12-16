# Choosing Finite DAGs, Feedback Networks, or Continuous Streams

> **Project Objective:** Classify a problem by dependency graph topology and data lifecycle, then select an appropriate execution model. You will design three options for three workloads: a finite DAG to complete a processing run, a feedback network to iterate through dependent states, and a continuous stream to process events with no natural end. The exercise concludes with a justified architectural decision, diagrams, data contracts, state strategy, backpressure, and a test plan.

This lesson belongs to the **Model Selection** chapter of the **DATAFLOW_PROGRAMMING** module. The module focuses on dataflow programming, where tasks execute according to data flow and dependencies represented as graphs; topics include pipelines, stream merging, scheduling, backpressure, distributed processing, and implementations using `CompletableFuture` or Reactive Streams.

## 1. The Problem to Solve

An operational analytics platform receives data from many devices. The engineering team has three requirements:

1. Every night, process a finite dataset to produce a reconciliation report.
2. Calibrate alert thresholds by iterating among an estimator, validator, and tuner until convergence or reaching a loop limit.
3. During operating hours, ingest continuous telemetry, aggregate over time windows, and emit alerts when anomalies occur.

All three requirements process data, yet they have different lifecycles and dependency structures. You should not pick a single execution model merely because all three can be written with callbacks or stream APIs.

~~~mermaid
flowchart TD
    A["Analyze workload"] --> B{"Does data have an end?"}
    B -->|"Yes, a finite set"| C["Finite DAG"]
    B -->|"No, arrives continuously"| D["Continuous stream"]
    A --> E{"Are there dependencies back to earlier steps?"}
    E -->|"Yes"| F["Feedback network"]
    E -->|"No"| G["DAG topology"]
    C --> H["Choose scheduler and execution plan"]
    D --> I["Choose window, state, watermark, backpressure"]
    F --> J["Choose initial state/token and stop condition"]
~~~

## 2. Two Axes to Distinguish Before Choosing a Model

A common misconception is treating DAGs, feedback networks, and continuous streams as three mutually exclusive categories on a single axis. In practice, at least two questions must be separated:

- **Topology:** does the dependency graph contain cycles?
- **Lifecycle:** is the input a finite set with an endpoint or a continuous source?

| Topology and Lifecycle | Example | Description |
| --- | --- | --- |
| DAG + finite | Batch reconciliation | Acyclic graph; a run terminates once all data finishes |
| DAG + continuous | Telemetry pipeline | Each event passes through an acyclic graph, though the source may emit indefinitely |
| Cyclic + finite | Iterative solver with loop limit | Has feedback, yet stops upon convergence or max iterations |
| Cyclic + continuous | Feedback control loop | Processing loop continues over time while receiving new data |

Thus, a continuous stream does not mean the graph must have cycles. A streaming pipeline is typically still an acyclic operator DAG: source → parse → filter → window → aggregate → sink. Conversely, a feedback network is a topology with backward edges, regardless of whether its lifecycle is finite or continuous.

This lesson compares the three primary archetypes corresponding to the requirements: finite DAGs, feedback networks, and continuous streams. In real implementations, they can be combined in a multi-layered architecture.

## 3. Model 1: Finite DAG

A DAG is a directed acyclic graph: a directed graph with no cycles. Each node represents a computation or task; edges represent output data needed by downstream tasks.

A task can start once all mandatory dependencies have completed. Independent branches can run in parallel. Because the graph has no cycles, nodes can be ordered topologically.

~~~mermaid
flowchart LR
    S["Read partitions"] --> V["Validate"]
    S --> D["Deduplicate"]
    V --> J["Join"]
    D --> J
    J --> A["Aggregate"]
    A --> R["Build report"]
    R --> K["Publish report"]
~~~

### 3.1. When Is a Finite DAG Suitable?

- Inputs are finite or bounded by a clear boundary such as a batch, file set, or request.
- Work can be described via dependent steps.
- No node needs to wait on outputs from its own downstream branch.
- There is a clear completion condition.
- Results are typically committed when the graph or a subgraph finishes.
- Retries are needed at task, stage, or partition granularity.
- Scheduling can rely on topological order and dependency readiness.

Example: read three partitions, validate, deduplicate, join, aggregate, and write a report. Join must wait for both Validate and Deduplicate; those two branches can run in parallel.

### 3.2. Benefits

- Dependencies are straightforward to validate and schedule.
- Easy to determine which nodes can run in parallel.
- Failure propagation can be tied to individual nodes.
- Intermediate results can be cached or checkpointed per task.
- Clear termination point and commit boundary.

### 3.3. Limitations

- Cannot directly represent a cyclic dependency within the same graph.
- If iteration is required, an external loop controller, workflow loop, or separate feedback model is needed.
- A finite DAG does not natively handle unbounded event sources; inputs must be divided into batches/windows or kept open per runner semantics.
- Large graphs may need operator fusion, partitioning, and data-movement optimization.

### 3.4. CompletableFuture Example

`CompletableFuture` fits well for expressing dependencies among discrete results. Two branches, validate and deduplicate, can run independently; the join step waits for both.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);

CompletableFuture<ValidatedRows> validation =
    CompletableFuture.supplyAsync(
        () -> validate(readPartitions()),
        executor
    );

CompletableFuture<UniqueRows> deduplication =
    CompletableFuture.supplyAsync(
        () -> deduplicate(readPartitions()),
        executor
    );

CompletableFuture<JoinedRows> joined =
    validation.thenCombine(
        deduplication,
        this::join
    );

CompletableFuture<Report> report =
    joined.thenApply(this::aggregateAndBuildReport);

CompletableFuture<Void> published =
    report.thenAccept(this::publish);
~~~

Dependency graph:

~~~mermaid
flowchart LR
    V["validate"] --> J["join"]
    D["deduplicate"] --> J
    J --> A["aggregate"]
    A --> P["publish"]
~~~

The example illustrates a dependency graph for a finite run. In real applications, you must define the executor, timeouts, exception handling, cancellation, retries, and commit semantics. Specifically, `publish` is a side effect and needs idempotency if the task can be retried.

## 4. Model 2: Feedback Network

A feedback network has at least one dependency path pointing back to an earlier node. An output from the current iteration becomes an input for the next iteration.

Threshold calibration example:
- Estimator computes thresholds from current data.
- Validator checks error.
- Tuner adjusts parameters and feeds them back to Estimator.
- The loop stops when error is sufficiently small or an iteration limit is reached.

~~~mermaid
flowchart LR
    E["Estimator"] --> V["Validator"]
    V --> T["Tuner"]
    T --> E
    V --> D{"Converged?"}
    D -->|"Yes"| O["Accept result"]
    D -->|"No"| T
~~~

### 4.1. Signs a Problem Needs Feedback

- Results from a later step affect parameters or inputs of an earlier step.
- Iteration is needed until convergence, stability, or a stopping condition is met.
- State accumulates across iterations.
- A node cannot be expressed as a single independent DAG run without a loop controller.
- Initial state and progress conditions must be clearly defined.

Other examples: iterative graph algorithms, control loops, iterative solvers, propagation in dependency networks, or workflows requiring feedback from a verification step.

### 4.2. Initial Tokens and Liveness

In a cyclic dataflow model, a feedback edge may need an initial token or state for the cycle to start. If every actor waits for a token from the next actor while none holds an initial token, the graph deadlocks immediately upon startup.

In Synchronous Dataflow (SDF), each firing has fixed production/consumption rates. The repetition vector describes how many times each actor must fire in a balanced cycle. Initial marking determines whether a schedule can start.

Example cycle A → B → C → A:
- A consumes 1 token from C and produces 1 token to B.
- B consumes 1 token from A and produces 1 token to C.
- C consumes 1 token from B and produces 1 token to A.
- Edge C → A holds one initial token.

With 1:1 rates, the minimal repetition vector is (1,1,1). The initial token allows A to fire and start the cycle.

### 4.3. Stopping Conditions Are Part of Semantics

A finite feedback loop needs explicit stopping conditions:
- Error below epsilon.
- No significant further change.
- Maximum iteration count reached.
- Deadline expired.
- Cancellation signal received.
- No remaining tokens or actionable work.

Do not let loops run indefinitely merely because convergence state was left undefined. Enforce iteration caps and timeouts, and monitor iteration counts, progress metrics, state size, and failures.

### 4.4. Distinguishing SDF and Kahn Process Networks

Feedback network is a broad topological description; not every feedback network is SDF.

| Model | Characteristics |
| --- | --- |
| SDF | Fixed production/consumption rates per firing; supports repetition vector and static schedule analysis |
| CSDF | Rates vary cyclically according to known phases |
| Kahn Process Network | Processes communicate via FIFOs; reads can block; the idealized model typically assumes unbounded channels |
| Dynamic dataflow | Rates or graph depend on data/runtime conditions |

When using bounded buffers in a real runtime, analyze capacity and blocking behavior; do not infer all guarantees directly from an idealized FIFO model.

### 4.5. When Should You Avoid a Feedback Network?

- Work only needs to run once along acyclic dependencies.
- The loop is actually just bounded retries for a single task.
- No state or result feeds back to an earlier step.
- It is better expressed as workflow orchestration with an explicit loop.
- Cycles complicate liveness, capacity, and debugging without delivering benefits.

## 5. Model 3: Continuous Stream

A continuous stream is a data source that can emit over long periods with no natural end to the overall job. Each event flows through operators and is processed as it arrives.

~~~mermaid
flowchart LR
    S["Telemetry source"] --> P["Parse"]
    P --> F["Filter"]
    F --> W["Event-time window"]
    W --> A["Aggregate"]
    A --> R["Alert rules"]
    R --> K["Dashboard / sink"]
~~~

The operator graph in this example is still a DAG. Continuity comes from the lifecycle of the input and job, not from a backward edge in the graph.

### 5.1. Signs You Need a Continuous Stream

- Events arrive continuously and must be processed as data appears.
- Low freshness or low latency is required.
- You cannot wait for the entire dataset to finish.
- Windowing by event time or processing time is required.
- Late events, duplicates, and replay must be handled.
- Long-lived checkpoints/state are required.
- Producers and consumers operate at different speeds, requiring backpressure or buffering.

### 5.2. Windows and State

Continuous sources often require partitioning data into windows:
- Tumbling window: fixed, non-overlapping intervals.
- Sliding window: overlapping intervals.
- Session window: groups events by periods of activity and inactivity gaps.

Keyed/windowed aggregations retain state until the window emits and is cleaned up according to allowed lateness, triggers, and runner policies.

Never keep an unbounded global map for all keys. You need TTLs or window cleanup, cardinality bounds, an appropriate state backend, and checkpoints.

### 5.3. Event Time and Watermarks

Event time is when an event occurred at the source. Processing time is when the system processes the event. A watermark is an estimate of event-time progress indicating the system believes most events prior to that timestamp have arrived.

Watermarks help windows decide when to emit results, but do not strictly guarantee no further late events will arrive. Allowed lateness, late-data handling, and triggers must be defined.

### 5.4. Backpressure and Bounded Capacity

When producers outpace consumers:
- Queues can grow.
- Event age increases.
- Memory holds more payloads.
- Latency rises.
- Eventually the system rejects, drops, or runs out of resources.

A stream runtime needs demand/backpressure or an explicit bounded-buffer/admission-control policy. Unbounded buffers merely delay when overload becomes visible.

Reactive Streams expresses demand between `Publisher` and `Subscriber` via `request(n)`. Distributed streaming frameworks may provide their own backpressure, checkpoint, and state mechanisms; verify the semantics of your chosen runner.

### 5.5. When Should You Avoid a Continuous Stream?

- Inputs form a finite set processable in a batch.
- There is no low-freshness or event-by-event requirement.
- Operational costs of a long-running job exceed its benefits.
- Windows/state/checkpoints are unnecessary.
- A finite DAG or batch schedule satisfies the SLA more simply.

## 6. Comparing the Three Archetypes

| Criterion | Finite DAG | Feedback Network | Continuous Stream |
| --- | --- | --- | --- |
| Topology | Acyclic | Cyclic | Usually an operator DAG, though not mandatory |
| Input lifecycle | Finite | Finite or continuous | Usually has no natural end |
| Progress condition | Dependencies complete | Feedback tokens/state ready | Events arrive and demand/capacity allow |
| Termination condition | All tasks finish | Convergence, iteration limit, or business condition | Shutdown/cancel or termination policy |
| State | Usually per task/partition | Cross-iteration state | Keyed/windowed state |
| Scheduling | Topological readiness | Enabled actors and token availability | Event scheduling, partitions, watermarks |
| Buffering | Per edge/task | FIFOs between actors | Queues/buffers between operators |
| Backpressure | Per task queue/admission | Per FIFO capacity and actor blocking | Per demand, buffers, and source control |
| Replay | Task/partition | Token/state checkpoint or replay | Offsets/checkpoints and event replay |
| Latency | After dependencies are ready | Per feedback iteration | Event-to-output latency |
| Best fit | Batches/reports/build graphs | Iterations/control/solvers | Telemetry/CDC/event processing |

Do not treat the table as rigid law. For instance, a continuous stream has a DAG topology; a feedback control loop can run continuously; a DAG workflow can be re-triggered hourly.

## 7. Model Selection Process

Apply these questions in order:

1. **Does the input have a boundary?** If a run processes a finite set, consider a DAG.
2. **Are there backward dependencies?** If a later step's output becomes an earlier step's input, consider feedback or loop orchestration.
3. **Must events be processed as they arrive?** If continuous freshness is needed, consider stream processing.
4. **Are event time, windows, and state needed?** If yes, you need a stream runtime or an equivalent design with managed lifecycles.
5. **Is there a convergence/stopping condition?** If using feedback, define it explicitly.
6. **Can all data be buffered?** If not, streaming/incremental processing is required.
7. **Can the source replay or pause?** This affects backpressure and recovery.
8. **What latency, throughput, and consistency are needed?** Set SLOs before choosing an engine.
9. **Who owns state and side effects?** Choose managed state, database transactions, or sink contracts.
10. **Can operations manage the runtime?** Account for checkpoints, monitoring, scaling, and incident response.

~~~mermaid
flowchart TD
    A["Start from workload"] --> B{"Need iteration because output feeds back to input?"}
    B -->|"Yes"| C["Feedback network / workflow loop"]
    B -->|"No"| D{"Continuous input needing freshness?"}
    D -->|"Yes"| E["Continuous stream"]
    D -->|"No"| F["Finite DAG"]
    C --> G["Define initial state, progress and stop condition"]
    E --> H["Define window, watermark, state and backpressure"]
    F --> I["Define dependencies, topological schedule and commit"]
~~~

## 8. Sample Problem A: End-of-Day Reconciliation

Requirements:
- Source consists of transaction files for a closed day.
- Each file has a finite number of records.
- Validation and deduplication can run in parallel.
- Join requires both branches.
- The report is published after aggregation completes.
- If a partition fails, retry that partition.

**Selection:** finite DAG.

Rationale:
- Input has a daily boundary.
- Clear dependencies.
- No continuous events needed.
- No feedback dependencies.
- Clear completion and commit point.

Design:

~~~mermaid
flowchart LR
    A["Read files"] --> B["Validate"]
    A --> C["Deduplicate"]
    B --> D["Join"]
    C --> D
    D --> E["Aggregate"]
    E --> F["Publish report"]
~~~

Points to define:
- Partition keys and idempotent outputs.
- Retry boundaries.
- When the report is considered committed.
- Whether partial results may be published.
- How to detect late-arriving files after the batch closes.

If files can arrive late, you need a batch-closing rule or a correction workflow; do not silently turn a finite DAG into an unbounded stream.

## 9. Sample Problem B: Threshold Calibration with Feedback

Requirements:
- Estimator computes a threshold from data.
- Validator measures error.
- Tuner adjusts the threshold.
- The new threshold feeds back to Estimator.
- Stop when error is less than epsilon or after 20 iterations.
- History of each iteration must be recorded for audit.

**Selection:** feedback network or workflow loop with explicit state.

Design:

~~~mermaid
flowchart LR
    E["Estimate"] --> V["Validate error"]
    V --> D{"error < epsilon?"}
    D -->|"Yes"| A["Accept"]
    D -->|"No"| T["Tune threshold"]
    T --> E
    D -->|"iteration = 20"| F["Stop with limit"]
~~~

Points to define:
- Initial threshold.
- State including iteration, threshold, and error.
- Progress metric.
- Stopping conditions and timeouts.
- Handling non-converging loops.
- Persisting history to recover after restarts.
- Concurrency limits if multiple devices calibrate independently.

If each device has private state, partition by device key. If the algorithm has fixed rates and actors communicate with tokens, SDF may fit; if step counts or rates vary based on results, a workflow or dynamic dataflow usually expresses it more clearly.

## 10. Sample Problem C: Continuous Telemetry

Requirements:
- Devices emit telemetry continuously.
- Alerts must fire within a few seconds.
- Aggregate per device in one-minute event-time windows.
- Tolerate events arriving up to two minutes late.
- Recovery from checkpoints is required.
- When the sink is slow, queues must not grow unboundedly.

**Selection:** continuous stream.

Design:

~~~mermaid
flowchart LR
    S["Device source"] --> P["Parse / validate"]
    P --> K["Key by device"]
    K --> W["1-minute event-time window"]
    W --> A["Aggregate"]
    A --> L["Late-data handling"]
    L --> O["Alert / storage"]
~~~

Points to define:
- Event schema, event ID, and event timestamp.
- Watermark strategy.
- Two-minute allowed lateness.
- State TTL and cleanup.
- Checkpoint interval and recovery point.
- Source offsets/replay.
- Backpressure, queue capacity, and sink rate limits.
- Idempotent sink or deduplication.

A stream pipeline can be represented by an operator DAG. It must still manage unbounded lifecycles, state, and recovery over time.

## 11. Checking Selection with a Scoring Matrix

For each workload, score fitness from 0–2:
- 0: unsuitable or requires major workarounds.
- 1: feasible, but with notable trade-offs.
- 2: naturally aligns with semantics.

| Criterion | Finite DAG | Feedback | Continuous Stream |
| --- | ---: | ---: | ---: |
| Finite, bounded input | 2 | 1 | 0 |
| Acyclic dependencies | 2 | 0 | 2 |
| Output feeds back to input | 0 | 2 | 0–1 |
| Needs iteration to convergence | 0–1 | 2 | 0–1 |
| Continuous event arrival | 0–1 | 1 | 2 |
| Event-time windows | 0–1 | 0–1 | 2 |
| Needs state across events/iterations | 1 | 2 | 2 |
| Needs full-job completion then commit | 2 | 1 | 0 |
| Needs continuous demand/backpressure | 1 | 1–2 | 2 |

Scores only aid discussion. Do not sum scores mechanically to choose; a mandatory requirement such as event-time windows or feedback dependencies can decide the architecture even if the total score is lower.

## 12. Operational Trade-Offs to Evaluate

### 12.1. Latency

- Finite DAG: final results may wait for dependencies or the whole batch.
- Feedback: latency accumulates across iterations; cap iteration counts.
- Continuous stream: can emit results early, though queues, windows, and watermarks add delay.

### 12.2. Memory and State

- DAG: memory depends on in-flight tasks, shuffles, and intermediate results.
- Feedback: memory/state depends on token counts, buffers, iteration history, and actor state.
- Stream: state depends on active keys, windows, allowed lateness, timers, and backlog.

### 12.3. Failure and Recovery

- DAG: retry tasks/partitions and commit outputs per stage.
- Feedback: checkpoint loop state, iteration count, and token markings.
- Stream: checkpoint source offsets, operator state, and sink transactions/idempotency.

### 12.4. Scale

- DAG: scales across independent partitions/tasks.
- Feedback: scales across actors/partitions, though cycles and ordering can limit parallelism.
- Stream: scales across partitions/keys; hot keys and state migration can limit scale.

## 13. Common Model Selection Mistakes

1. Choosing continuous streaming for finite batch files with no freshness requirement.
2. Using a pure DAG to model cyclic dependencies while hiding the loop inside callbacks.
3. Using a feedback network when the problem only needs bounded retries.
4. Assuming streams must have backward graph edges.
5. Assuming a DAG graph cannot process unbounded data.
6. Omitting initial tokens/state, preventing feedback loops from starting.
7. Failing to define convergence conditions or iteration limits.
8. Using unbounded queues to absorb sustained overload.
9. Failing to configure watermarks/allowed lateness for event-time windows.
10. Failing to define replay, duplicates, and idempotency.
11. Choosing an engine by popularity instead of lifecycle, state, and SLOs.
12. Conflating topology, scheduling, and delivery semantics into a single decision.

## 14. Hybrid Design: Combining All Three Models at the Right Boundaries

A large system can use:
- A finite DAG for nightly reconciliation.
- A feedback loop for per-device calibration.
- A continuous stream for telemetry ingestion.
- A finite DAG triggered per window to build reports.
- A feedback workflow triggered by events from the stream.

~~~mermaid
flowchart TD
    S["Continuous telemetry stream"] --> W["Window aggregation"]
    W --> E["Anomaly event"]
    E --> F["Feedback calibration workflow"]
    F --> C["Updated threshold"]
    C --> S
    D["Nightly finite DAG"] --> R["Daily report"]
    W --> D
~~~

A hybrid diagram must explicitly document boundaries:
- Stream emits anomaly events.
- Feedback workflow updates thresholds.
- New thresholds are published as versioned configurations/events.
- Stream operators apply the new threshold by version.
- Nightly DAG reads closed data to generate reports.

Do not connect graphs with merely decorative arrows. Define schemas, versions, ordering, ownership, retries, and consistency at each boundary.

## 15. Pre-Lockdown Architecture Checklist

### Data and Lifecycle
- [ ] Is the input finite or continuous?
- [ ] Is there a boundary to close batches/windows?
- [ ] Can events arrive late or be replayed?
- [ ] Must full history be kept or only current aggregates?

### Topology and Dependencies
- [ ] Does the graph genuinely contain cycles or merely multiple branches?
- [ ] Which outputs feed back into which inputs?
- [ ] If feedback exists, what is the initial state/token?
- [ ] Are stopping/convergence conditions defined?

### Runtime and Capacity
- [ ] Which scheduler satisfies dependencies?
- [ ] Do queues/buffers have bounded capacity?
- [ ] Where does backpressure propagate back to the source?
- [ ] Does state have keys, windows, TTLs, and cleanup?
- [ ] Is there a checkpoint, replay, and recovery plan?

### Correctness and Operations
- [ ] What is the ordering contract?
- [ ] How are duplicates handled?
- [ ] Are side effects idempotent?
- [ ] What are the throughput, latency, freshness, and recovery SLOs?
- [ ] Are metrics in place to detect backlog, watermark lag, and state growth?

## 16. Comprehensive Capstone Exercise

A device platform has three workloads:

**Workload A – Daily Report**
- Data closes at 00:00.
- There are 12 file partitions.
- Validation and deduplication run independently.
- Join and aggregation require results from both branches.
- The report publishes once after all partitions finish.

**Workload B – Threshold Calibration**
- Each device has an initial threshold.
- Estimator → Validator → Tuner → Estimator.
- Stop when error is below 0.01 or after 15 iterations.
- Iteration history must be stored for auditing and resuming.

**Workload C – Online Monitoring**
- Events arrive continuously.
- Alerts must be emitted within 3 seconds.
- Aggregate per device in 1-minute event-time windows.
- Tolerate 90 seconds of late events.
- The sink may be slow for several minutes.
- Memory must not grow unboundedly.

Complete the following requirements:

1. Select the primary model for A, B, and C.
2. Draw the graph for each workload and label nodes/edges.
3. For A, identify topological dependencies and the commit point.
4. For B, identify initial state, progress metric, stop condition, and recovery state.
5. For C, identify keys, windows, watermarks, allowed lateness, and state cleanup.
6. Identify which boundaries require backpressure or bounded queues.
7. Choose retry and idempotency strategies for each sink.
8. Propose operational metrics for throughput, latency, backlog, iterations, and watermark lag.
9. State conditions that would require revising the initial choices.
10. Propose a hybrid architecture if all three workloads share a source or storage.

<details>
<summary>Solution Hints</summary>

- **A:** Finite DAG. Read 12 partitions; validate and deduplicate run in parallel; join waits for both; aggregate then publish. Commit after all partitions and outputs are verified. Retry per partition with idempotent output.
- **B:** Feedback network or workflow loop with explicit state. Persist threshold, iteration, error, and version. Stop when error is below 0.01 or iteration reaches 15. Checkpoint state to resume; if non-convergent, emit failure/needs-review state.
- **C:** Continuous stream. Key by device; 1-minute event-time tumbling window; watermarks tracking source progress; 90-second allowed lateness; cleanup once window and lateness policies complete. Slow sink requires bounded buffers, demand/backpressure, source retention, or durable backlog.
- **Hybrid:** Stream emits anomaly events; events trigger feedback calibration; new thresholds are published with versions for the stream to apply. Nightly DAG reads closed snapshots/windows to build reports. Each boundary needs schema, version, ordering, idempotency, and replay contracts.

</details>

### Self-Check Questions

1. **What is a DAG?** A directed acyclic graph, a directed graph with no cycles.
2. **Why are DAGs easy to schedule?** Dependency readiness and topological order can be determined.
3. **What does a feedback network need to start?** Initial tokens or initial state matching the dependency cycle.
4. **Which model does the repetition vector belong to?** SDF, where production/consumption rates are fixed per firing.
5. **Must a continuous stream have a cyclic graph?** No; the operator topology can typically be a DAG.
6. **What are watermarks used for?** Estimating event-time progress to manage windows and late data.
7. **What does backpressure solve?** Regulating producers according to downstream capacity.
8. **Why are unbounded queues dangerous?** They turn overload into unbounded memory growth and rising latency.
9. **When is keyed/windowed state needed?** When aggregations or logic depend on entities and time.
10. **Can the three models be combined?** Yes, provided boundaries, state ownership, and delivery contracts are clear.

## 17. Key Terminology

| Term | Meaning |
| --- | --- |
| **DAG** | Directed acyclic graph, a directed graph without cycles |
| **Topological order** | Node ordering that respects DAG dependencies |
| **Finite workload** | A set of work with boundaries and a completion point |
| **Feedback network** | A graph with dependencies looping back to earlier nodes/actors |
| **Initial marking** | Initial token counts on FIFO edges |
| **Repetition vector** | Number of actor firings in a balanced SDF cycle |
| **SDF** | Dataflow with fixed production/consumption rates per firing |
| **KPN** | Kahn Process Network, processes communicating over FIFOs |
| **Continuous stream** | An event flow that can arrive continuously with no natural end |
| **Window** | Grouping events by time intervals or activity sessions |
| **Event time** | Timestamp when an event occurred at its source |
| **Watermark** | Estimate of event-time progress |
| **Allowed lateness** | Grace period for late events after a window's end |
| **Backpressure** | Regulating upstream according to downstream capacity |
| **Checkpoint** | Snapshot of state/offsets for recovery |
| **Idempotency** | Repeated execution without producing incorrect duplicate side effects |
| **Hybrid architecture** | Architecture combining multiple execution models across clear boundaries |

## 18. Conclusion

Model selection starts from the dependency graph and data lifecycle. Finite DAGs fit bounded input sets, acyclic dependencies, and clear commit points. Feedback networks fit when outputs of a step become inputs to an earlier step, requiring initial state/tokens and progress/stopping conditions. Continuous streams fit continuously arriving events requiring freshness, windows, state, watermarks, replay, and backpressure.

The two axes—topology and lifecycle—must be evaluated separately: a stream can run on a DAG; a feedback loop can be finite or continuous. Large systems often combine all three models. Sound decisions specify dependencies, state ownership, capacity, failure/recovery, ordering, and SLOs at every boundary rather than just picking a framework name.

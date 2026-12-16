# Identifying Whether the Problem Lies in Data Dependencies or Business Orchestration

When designing a processing system, the first question should not be “which thread, future, or framework should we use?”. You need to determine **what decides when the next step is allowed to run**. If a computation can run only when its input data is ready, data dependencies are usually central to the problem. If the next step depends on business state, decisions, approvals, or confirmed side effects, business orchestration is usually central.

Both kinds of dependencies can coexist. An order processing workflow may need business orchestration to verify payment, reserve inventory, and wait for approval; inside each step, calculating prices, aggregating inventory, or building reports can be modeled as a dataflow graph. Choosing the right boundary makes the system easier to parallelize, recover, and govern at the business level.

This lesson belongs to the **Model Selection** chapter of the `DATAFLOW_PROGRAMMING` module. It helps you distinguish data dependencies from business control dependencies, choose between batch/stream and appropriate execution models, and combine dataflow with workflow/state machines when a problem requires both.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish data dependencies from business control dependencies.
2. Identify graphs that can run in parallel versus processes that must wait for business decisions.
3. Choose among dataflow, imperative orchestration, workflow/state machine, and hybrid models.
4. Distinguish batch/stream, synchronous/asynchronous, and reactive/actor approaches based on load characteristics.
5. Determine where to use `CompletableFuture` or Reactive Streams and recognize their limitations.
6. Design boundaries between pure computations, side effects, and orchestration steps.
7. Evaluate ordering, state, retry, idempotency, compensation, and observability.
8. Apply a requirements- and evidence-based model selection process.

## 1. Two Different Questions That Govern Execution Flow

### Data Dependencies

A task needs results from other tasks before it can compute. For example, `total = subtotal + tax`: the total calculation runs only when both subtotal and tax are available. If two branches are independent, they can run in parallel and then converge at an aggregation node.

```mermaid
flowchart LR
    A["Read order lines"] --> B["Calculate subtotal"]
    A --> C["Calculate tax"]
    B --> D["Calculate total"]
    C --> D
    D --> E["Build invoice"]
```

In this graph, edges represent data or the readiness condition of results. The scheduler can run B and C concurrently; D runs only after both inputs have completed.

### Business Orchestration

A step must wait for a business decision or state, even when technical data is already available. For example, payment is captured only after inventory reservation is confirmed; if reservation fails, the authorization must be voided or inventory released.

```mermaid
flowchart TD
    A["Receive order"] --> B["Authorize payment"]
    B --> C{"Payment approved?"}
    C -->|"No"| X["Reject order"]
    C -->|"Yes"| D["Reserve inventory"]
    D --> E{"Reservation confirmed?"}
    E -->|"No"| F["Void authorization"]
    E -->|"Yes"| G["Capture payment"]
    G --> H["Confirm order"]
```

The steps here are governed by state and business rules. They have external side effects, failure branches, and compensating actions. Simply “having payment data available” does not automatically permit running every subsequent step.

### The Diagnostic Question

Ask: **If all input data were available right now, would the next step be allowed to run?**

- If yes, and it only depends on the results of previous computations/transformations, it is usually a data dependency.
- If no, because it requires approval, domain state, policy, a deadline, or side-effect confirmation, it is a business control dependency.
- If it depends on both, a hybrid model is usually appropriate: the workflow decides when a computation is allowed to start; dataflow determines how the internal computations execute according to data dependencies.

## 2. Signs a Problem Leans Toward Dataflow

Dataflow is usually a good fit when the core of the problem has these characteristics:

- Inputs and outputs of each step can be clearly described by schemas/types.
- Dependencies are mainly “need results A and B before computing C”.
- Many independent branches can execute in parallel.
- Transformation steps are relatively pure, deterministic, or can be made idempotent.
- The pipeline can be represented as a DAG or a graph with well-defined state/feedback.
- Throughput, latency, buffering, backpressure, and partitioning are key concerns.
- New data can trigger incremental recomputation or continuous processing.
- Records need to be traced across stages to see where they were read, transformed, filtered, or written.

Example: reading sales files, normalizing schemas, filtering out invalid records, summing by store/day, joining with exchange-rate tables, and writing results. If each step is determined by data availability, a graph models dependencies naturally.

### Dataflow Does Not Mean Every Node Is Pure

A real-world graph can have source/sink I/O, but side effects should be kept at clear boundaries. Intermediate transformation stages should depend as little as possible on external state so they are easy to retry, parallelize, and test. When a node has side effects, idempotency, commit, and failure semantics must be defined.

## 3. Signs a Problem Leans Toward Business Orchestration

Workflow or state-machine orchestration is usually a good fit when:

- Steps represent named business states with controlled state transitions.
- A step is allowed to run only after an approval, policy decision, or confirmation from an external system.
- The process involves human-in-the-loop, SLAs, deadlines, escalation, or scheduled appointments.
- Compensation is needed when a prior side effect cannot be rolled back via a standard transaction.
- The process spans minutes, hours, or days, or survives restarts and deployments.
- Pause/resume, cancellation, manual retry, or per-case exception handling is required.
- Audits must answer who approved, which steps completed, and why a state transition occurred.

Example: opening an account requires identity verification, risk checks, approval, account creation, and sending notifications. Even if steps receive sufficient data, execution order and authorization remain constrained by business state and human/system decisions.

### Orchestration Is Not Necessarily Strictly Sequential

A workflow can launch multiple branches in parallel, wait for all or one branch to succeed, set timeouts, and select compensations. The difference is that a workflow preserves the business meaning of steps and transition decisions; it is not merely a computation scheduler over a DAG.

## 4. Comparison Matrix

| Criterion | Data-oriented Dataflow | Business-oriented Orchestration |
| --- | --- | --- |
| Step execution condition | Input/dependency is ready | Business state, policy, approval, or event occurred |
| Modeling unit | Record, batch, partition, window, operator | Process, case, order, task, state transition |
| Primary relationships | DAG, stream edge, join, feedback | Transition, branch, wait, timeout, compensation |
| Parallelism | Natural across independent nodes/partitions | Can be parallel, but decided by the workflow |
| State | Operator/window/key state | Business process state and transition history |
| Side effects | Usually concentrated at source/sink boundaries | Often a direct part of each business step |
| Failure | Retry/replay/checkpoint, invalid record handling | Per-step retry, compensation, escalation, manual recovery |
| Time | Throughput, event time, watermark, processing latency | Deadline, SLA, timer, business calendar |
| Observability | Record lineage, stage metrics, queue/lag | Process history, actor, decision, state transition |
| Best fit | ETL, stream analytics, graph computation, incremental updates | Order lifecycle, approvals, onboarding, fulfillment, case management |

Neither column is universally better. Choose based on the type of dependency that governs correctness and system progress.

## 5. Model Selection Decision Tree

Use the decision tree below as an initial filter:

```mermaid
flowchart TD
    A["Describe triggers and conditions for running the next step"] --> B{"Mainly waiting for input data?"}
    B -->|"Yes"| C{"Many independent computations / continuous stream?"}
    C -->|"Yes"| D["Dataflow graph"]
    C -->|"No"| E["Imperative function / simple pipeline"]
    B -->|"No"| F{"Mainly waiting for state, decision, or approval?"}
    F -->|"Yes"| G["Workflow / state machine"]
    F -->|"Unclear / both"| H["Separate boundaries and design hybrid"]
    D --> I{"Finite or continuous data?"}
    I -->|"Finite"| J["Batch DAG"]
    I -->|"Continuous"| K["Streaming / reactive dataflow"]
    E --> L["Measure complexity; upgrade when dependencies grow"]
    G --> L
    H --> L
```

### Counterfactual Check

Try removing one factor and observe correctness:

- If swapping the execution order of two independent computations leaves the result unchanged, they can be parallel dataflow branches.
- If running payment capture before reservation confirmation breaks business rules, that is a control dependency.
- If dropping late events produces wrong aggregates, the graph needs clear event-time/window semantics.
- If restarting between two steps causes the process to forget an approved state, durable workflow state is required.

### Choose the Simplest Model That Meets Requirements

Do not build a distributed workflow engine for a computation consisting of three sequential pure functions. Likewise, do not cram a multi-day process with approvals and compensation into an in-memory chain of futures. Start with the simplest model that satisfies durability, correctness, scale, and recovery; add mechanisms only when concrete requirements demand them.

## 6. Example: Data Analytics Pipeline

A revenue reporting pipeline can be modeled naturally with dataflow:

```mermaid
flowchart LR
    S["Sales events"] --> V["Validate / normalize"]
    V --> J["Enrich"]
    P["Product catalog"] --> J
    J --> G["Group by store/day"]
    X["Exchange rates"] --> R["Convert currency"]
    G --> R
    R --> A["Aggregate report"]
    A --> K["Publish report"]
```

The primary dependencies are data-driven: aggregation needs normalized and grouped events; enrichment needs the catalog; conversion needs exchange rates. If catalog/rate snapshots are clearly versioned, the graph can run independent branches in parallel and then join.

### Batch or Stream?

- If the report runs nightly over a closed dataset, a batch DAG is usually easier to replay and verify results.
- If a dashboard requires continuous updates, a streaming dataflow fits better; event time, watermarks, late events, and state retention must be defined.
- If data arrives in micro-batches every few minutes, micro-batching can balance latency against operational cost.

### When to Add Orchestration?

If the report is published only after a manager approves it, approval is a business step. The workflow holds the `PENDING_APPROVAL` state, deadline, and actor; the dataflow computes the report and returns an artifact/reference to the workflow. After approval, the workflow triggers the publish sink.

## 7. Example: Order Lifecycle

An order involves inventory checks, payment, fraud checks, shipping, and notifications. Some tasks can run in parallel, but capture/confirm decisions depend on policy and state.

### Decomposing into Two Layers

**Dataflow layer:**

- Calculate totals and taxes from order lines.
- Calculate shipping fees from address/dimensions.
- Evaluate risk signals from independent features.
- Aggregate availability by SKU/warehouse.
- Build an order summary from branch results.

**Business orchestration layer:**

- Verify whether the order is valid to submit.
- Wait for the fraud decision and payment authorization.
- Decide to reserve inventory, capture payment, and confirm the order according to policy.
- If a step fails, execute the corresponding compensation.
- Send notifications after the final state is committed.

### Hybrid Diagram

```mermaid
flowchart TD
    A["Order submitted"] --> W["Workflow: validate transition"]
    W --> D["Dataflow: price, tax, shipping, risk features"]
    D --> R["Workflow: evaluate policy"]
    R --> P{"Allowed to proceed?"}
    P -->|"No"| X["Reject / manual review"]
    P -->|"Yes"| A1["Authorize payment"]
    A1 --> I["Reserve inventory"]
    I --> C{"Reservation confirmed?"}
    C -->|"No"| U["Void authorization / release holds"]
    C -->|"Yes"| F["Capture payment"]
    F --> Z["Confirm order"]
```

The key boundary: the dataflow returns computation results with a version/correlation ID; the workflow makes decisions and persists state transitions. Do not let the dataflow automatically capture payment simply because a computation node finished.

## 8. Batch, Stream, and Event-Triggered Processing

After identifying data dependencies, choose how data enters the graph:

| Processing Style | Characteristics | When Suitable | What Must Be Managed |
| --- | --- | --- | --- |
| Batch | Finite dataset with clear start and end | ETL, periodic reports, backfills | Partitioning, retry, checkpointing, output commit. |
| Micro-batch | Groups data into small batches on schedule/trigger | Near-real-time analytics, bulk APIs | Batch interval, flush, duplicates across batches. |
| Stream | Continuous events with no natural end | Telemetry, clickstream, fraud signals | Backpressure, watermarks, state TTL, late events. |
| Event-triggered workflow | Events trigger process/state transitions | Order lifecycle, approvals, incident response | Durable state, deduplication, timers, retry, compensation. |

Batch and stream are ways of processing data; workflow is a way of managing business progress. A workflow can launch a batch job or stream query, and a stream can emit events that drive workflow state transitions.

### Questions When Choosing Batch vs. Stream

- Is the input finite and can a snapshot be defined?
- Are final results needed or continuous updates?
- Do late or out-of-order events matter?
- Is replay from offsets/checkpoints possible?
- How long must state be retained and by which clock is it cleaned up?
- Is the latency budget lower than a reasonable batch cycle?
- Is backpressure to producers required?

## 9. Synchronous or Asynchronous?

Data dependencies do not require asynchronous execution. If a graph is small, inputs are available, and concurrency is unnecessary, sequential function calls are usually easier to understand and fast enough. Async helps when independent branches can overlap or I/O has latency; it adds complexity around lifecycle, cancellation, and error propagation.

| Execution Style | Best Fit | Trade-offs |
| --- | --- | --- |
| Synchronous call | Small, in-process pipelines with low overhead | Simple; caller holds stack during execution. |
| Async future | A request with a few independent branches/fan-out | Composition, error handling, and cancellation must be explicit. |
| Reactive Streams | Continuous streams where demand/backpressure matters | Learning curve, operator semantics, and debugging are more complex. |
| Distributed graph | Nodes run across processes/machines or need scale/fault isolation | Serialization, network failures, consistency, and operational cost. |

Do not choose async just to be “faster”. If CPU-bound work is small, scheduling overhead can exceed parallelism gains. If I/O-bound, limit concurrency according to downstream capacity.

## 10. Choosing a Specific Programming Model

“Dataflow” describes how dependencies are represented; underneath, different execution models can be used. Choose based on graph characteristics, not just API syntax.

| Model | Focus | Use When | Watch Out For |
| --- | --- | --- | --- |
| Imperative pipeline | Code calls steps in sequence | Short chains, few branches, more readable than a general graph | Growing dependencies make nested conditions and blocking hard to manage. |
| DAG / task graph | Explicit dependency nodes and edges | Many independent branches, join/fan-in, scheduling | Cycles, node failures, graph versioning, and side effects. |
| `CompletableFuture` | Completion dependencies within one process | Moderate fan-out/fan-in, async I/O, and Java composition | Not a durable workflow; in-memory futures are lost if the process dies. |
| Reactive Streams / `Flow` | Publisher-subscriber with demand | Continuous streams needing backpressure | Buffers, request protocol, cancellation, and operator semantics. |
| Actor model | Actors own state and exchange messages | Many independent stateful entities, message-driven concurrency | Message ordering, mailbox growth, supervision, and delivery semantics. |
| Workflow / state machine | Business state and transitions | Approvals, timers, compensation, long-running processes | Should not be used to replace every pure computation in a graph. |
| Distributed dataflow | Graph distributed across partitions/nodes | Large datasets, continuous processing, scale-out | Network, serialization, checkpoint consistency, partition skew. |

### Actors Are Not Dataflow

An actor typically receives messages and updates its own state; messages can carry data, but an actor mailbox does not automatically form a complete DAG dependency structure. Actors fit when ownership and state isolation are central. Dataflow fits when data relationships between computations are central. You can use actors to manage partitions/workers and dataflow inside an actor.

### Workflows Are Not DAG Schedulers

A DAG scheduler typically cares about which nodes have enough inputs to run. A workflow/state machine cares about business states, valid transitions, timers, actors, and compensation. A workflow may contain a dependency graph, but business semantics must be persisted and validated separately.

## 11. Java Example: Expressing Data Dependencies with CompletableFuture

Suppose a report needs to fetch sales and exchange rates independently, then combine them to calculate revenue in a target currency. The future model clearly expresses the two branches and convergence point:

```java
import java.math.BigDecimal;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class RevenueDataflow {
    record Sales(BigDecimal amount, String currency) {}
    record Rate(BigDecimal value, String targetCurrency) {}
    record Report(BigDecimal convertedAmount, String currency) {}

    static CompletableFuture<Report> buildReport(
            Executor ioExecutor,
            Executor cpuExecutor) {
        CompletableFuture<Sales> sales = CompletableFuture.supplyAsync(
                RevenueDataflow::loadSales, ioExecutor);
        CompletableFuture<Rate> rate = CompletableFuture.supplyAsync(
                RevenueDataflow::loadRate, ioExecutor);

        return sales.thenCombineAsync(rate, (s, r) -> {
            BigDecimal converted = s.amount().multiply(r.value());
            return new Report(converted, r.targetCurrency());
        }, cpuExecutor);
    }

    static Sales loadSales() {
        return new Sales(new BigDecimal("1250.00"), "USD");
    }

    static Rate loadRate() {
        return new Rate(new BigDecimal("25.4"), "VND");
    }
}
```

The two load calls do not depend on each other so they can run in parallel. `thenCombineAsync` runs only when both results are ready and performs the computation on `cpuExecutor`. In a real-world example, you must validate currency pairs, rate timestamps/versions, rounding rules, and failure policies before publishing the report.

### When Are Futures Not Enough?

If the process restarts, in-memory futures do not automatically recover state. If resuming after hours or days is required, durable workflow/process state or persistent job metadata is needed. If a stream runs continuously with demand/backpressure, Reactive Streams or a stream processor fits better than a list of futures.

## 12. Java Example: Business Orchestration with State Transitions

For orders, the condition to capture payment is that inventory reservation is confirmed. Transitions can be expressed explicitly:

```java
enum OrderState {
    SUBMITTED, PAYMENT_AUTHORIZED, INVENTORY_RESERVED,
    PAYMENT_CAPTURED, CONFIRMED, REJECTED, COMPENSATING
}

record OrderProcess(String orderId, OrderState state) {}

final class OrderTransitions {
    static OrderProcess reservationSucceeded(OrderProcess order) {
        if (order.state() != OrderState.PAYMENT_AUTHORIZED) {
            throw new IllegalStateException("Reservation is not expected now");
        }
        return new OrderProcess(order.orderId(), OrderState.INVENTORY_RESERVED);
    }

    static OrderProcess paymentCaptured(OrderProcess order) {
        if (order.state() != OrderState.INVENTORY_RESERVED) {
            throw new IllegalStateException("Inventory must be reserved first");
        }
        return new OrderProcess(order.orderId(), OrderState.PAYMENT_CAPTURED);
    }

    static OrderProcess confirmed(OrderProcess order) {
        if (order.state() != OrderState.PAYMENT_CAPTURED) {
            throw new IllegalStateException("Payment must be captured first");
        }
        return new OrderProcess(order.orderId(), OrderState.CONFIRMED);
    }
}
```

This is an illustrative domain core, not a durable workflow engine. Production requires persisting transitions and versions, handling duplicate events, timeouts, retries, concurrent updates, and side effects. The state machine prevents invalid transitions; the orchestrator is responsible for invoking reservation/capture and recording results.

## 13. Designing the Boundary Between Dataflow and Workflow

When combining both models, you must define the contract between them.

### Workflow Invoking Dataflow

The workflow sends an input snapshot or versioned reference to the graph. The dataflow returns the result, status, correlation ID, and lineage reference. The workflow decides the next business step based on verified results.

### Dataflow Emitting Business Events

The graph can emit `RiskScoreCalculated` or `InventoryProjectionUpdated`; the workflow receives the event and transitions state if the version/correlation matches the waiting process. Computed events should not automatically trigger sensitive business side effects without passing through a policy boundary.

### Recommended Boundary Contract

| Field / Contract | Role |
| --- | --- |
| `processId` / `correlationId` | Links graph execution to the business process. |
| `inputVersion` / `snapshotId` | Indicates which data snapshot the graph computed over. |
| `schemaVersion` | Manages contract changes between workflow and graph. |
| `resultStatus` | SUCCESS, PARTIAL, REJECTED, or FAILED with clear semantics. |
| `idempotencyKey` | Prevents duplicate side effects when the workflow retries. |
| `completedAt` / deadline | Evaluates freshness and SLAs. |
| `lineageRef` | Traces sources/stages without embedding sensitive payloads. |

The workflow must know which results are stale or partial; the dataflow must know which input snapshot/version is requested. Otherwise, the workflow may make decisions on stale results or the graph may overwrite results of a newer process.

## 14. Side Effects, Transactions, and Compensation

This is a critical criterion when selecting a model. Dataflow can recompute a node; a business workflow may already have transferred money, placed an order, or sent a notification. Not every action can be safely re-executed.

### Step Classification

- **Pure computation:** same input/version yields same output; relatively safe to retry/recompute.
- **Read-only I/O:** reads catalogs/rates/services; requires snapshot consistency, timeouts, and cache freshness definitions.
- **Idempotent write:** writes by key/version/upsert; retries do not create additional logical side effects.
- **Non-idempotent side effect:** charging payment, sending email/SMS, creating shipment; requires an idempotency key or receiver-side deduplication.
- **Compensatable action:** has a compensating business action such as voiding authorization or releasing a reservation.
- **Irreversible action:** cannot be fully rolled back; requires explicit policy, approval, and audit.

### Transaction Boundaries

A database transaction can protect multiple updates within the same resource, but it does not automatically span databases, brokers, payment gateways, and email providers. If a graph commits to a sink and crashes before acknowledging the source, events can be replayed. You need idempotent sinks, transactional outbox/inbox patterns, or appropriate connector guarantees.

### Sagas and Compensation

Multi-service processes often use sagas: each step commits its own side effect; if a subsequent step fails, the workflow runs compensations according to policy. Compensation is a new business action, not turning back time. For instance, a refund does not erase the fact that the customer saw the initial transaction.

Dataflow should return computation results and clear side-effect statuses; the workflow owns compensation decisions, timeouts, and overall progress.

## 15. Ordering, State, and Consistency

A graph can process in parallel if semantics allow. If business invariants require ordering, that ordering must be expressed explicitly.

### When Ordering Is Needed

- Per-key ordering: preserves sequence for the same account/order/device while allowing different keys to run in parallel.
- Global ordering: use only when business invariants truly require it; it usually limits throughput.
- Event-time ordering: uses watermarks/allowed lateness to determine when results can be considered complete.
- Command ordering: the workflow checks state version before accepting a new command.

### State Ownership

Keyed state is usually partitioned by key; the same key must be processed consistently or protected by appropriate versioning, locking, or serialization. Workflow state is usually tied to a process ID and requires durable persistence, optimistic concurrency, or single-writer ownership.

### Snapshot Consistency

A dataflow joining multiple sources must know which snapshot/version each source is read from. If source A is read at 10:00 and source B at 10:05, results may mix two different business states. When this affects correctness, use snapshot barriers, versioned inputs, or an appropriate watermark/consistency protocol.

## 16. Failure and Recovery by Model

| Scenario | Dataflow Concern | Workflow Concern |
| --- | --- | --- |
| Transient node failure | Retry node/partition, replay input, checkpoint | Retry step within deadline and attempt budget. |
| Permanently invalid record | Reject / side output / DLQ | Transition process to rejected / manual review. |
| Process restart | Restore graph/operator state, replay offsets | Restore durable process state and timers. |
| Duplicate event | Deduplicate by event ID/sequence | Idempotent transition by process/version. |
| Partial completion | Identify which nodes/sinks have committed | Track which steps succeeded and which compensations are needed. |
| Downstream outage | Backpressure, bounded queues, circuit breaker | Pause/escalate, apply deadline policy, and resume. |
| Schema change | Version schemas/operator state and migrate | Version process contracts and handle in-flight cases. |

### Retry Does Not Mean Repeating the Entire Graph

If a pure computation node fails, that node can be retried from saved inputs. If a sink committed but the acknowledgement was lost, replay may create duplicates; idempotency is required. If a business step already charged money, a retry must not charge again merely because the workflow failed to record the result.

### Durable Execution

`CompletableFuture` stores completion state in JVM memory. It does not automatically recover after a process crash. For long-running processes, persist state transitions, commands/results, timers, and idempotency keys durably; for stream graphs, persist checkpoints, source offsets, and operator state according to runtime consistency guarantees.

## 17. Scale and Operations

Choose the model based on load shape and operational requirements:

| Need | Model Direction | Metrics to Track |
| --- | --- | --- |
| Many independent records, finite data | Batch DAG / parallel dataflow | Throughput, stage duration, skew, commit. |
| Continuous events, low latency | Streaming / reactive dataflow | Lag, watermark, backpressure, state size, p99. |
| Many long-running business processes | Durable workflow / state machine | Active processes, step age, timer lag, retry/compensation. |
| Many independent stateful entities | Actor / partitioned state | Mailbox depth, hot keys, message lag, restart count. |
| Single request with a few async dependencies | CompletableFuture composition | In-flight count, executor queue, dependency latency, timeout. |

### Operational Complexity Is a Criterion

Distributed graphs provide scale-out but add network partitions, serialization, checkpoint coordination, schema rollouts, and partition rebalancing. Workflow engines provide durable state/timers but add persistence, versioning, and operational ownership. Choose them only when reliability, scale, or durability requirements justify those costs.

### Observability by Model

- Dataflow: graph/stage ID, partition, event ID reference, queue age, throughput, watermark, retries, and sink commits.
- Workflow: process ID, current state, transition history, actor/decision, timers, deadlines, compensation, and manual intervention.
- Hybrid: correlation ID linking workflow history with graph executions; do not copy raw payloads into traces/logs.

## 18. Common Model Selection Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using dataflow for the entire order lifecycle | Business states, approvals, and compensations get hidden in nodes/callbacks | Let workflow own process state; dataflow handles computations. |
| Using workflow for every record transformation | Numerous small processes/tasks, persistence and orchestration overhead | Use batch/stream graphs for transforms and aggregations. |
| Treating every dependency as sequential | Misses parallelism across independent branches | Draw a DAG and identify fan-out/fan-in opportunities. |
| Treating every step with data as allowed to run | Violates policies or business transitions | Check control dependencies and state invariants. |
| Using `CompletableFuture` as a durable workflow | Process restart loses in-memory state | Persist process state or use a durable job/workflow mechanism. |
| Using async solely to go faster | Increases scheduling overhead, complexity, and debugging difficulty | Measure bottlenecks; sync may suffice for small graphs. |
| Putting side effects in pure nodes without idempotency | Replay/retry can charge, send, or write repeatedly | Isolate sink boundaries and use idempotency/outbox. |
| Ignoring ordering/state ownership | Races, stale results, and broken invariants | Partition by key, version state, and serialize where needed. |
| Using streaming when input is actually finite and periodic | Unnecessary state and monitoring complexity | Use a batch DAG if the latency budget allows. |
| Using batch for events needing continuous response | Batch wait latency is too high | Use streaming or micro-batching. |
| Splitting a graph into distributed services prematurely | Network/serialization/ops costs outweigh benefits | Start in-process and scale out based on measured bottlenecks. |
| Failing to version contracts between workflow and graph | Workflow makes decisions from stale results or old schemas | Version input snapshots, schemas, and results. |

## 19. Model Selection Process

Apply in order to avoid starting from a framework:

1. **Describe the goal:** does the system produce data results or drive a business process to a terminal state?
2. **List triggers:** incoming records, batch start, timers, commands, approvals, or external events?
3. **Draw dependencies:** which edges mean “output needed”, and which mean “state transition allowed”?
4. **Separate pure computation and side effects:** identify which nodes can be recomputed and which actions require idempotency/compensation.
5. **Evaluate lifetime:** millisecond/second requests, continuous streams, or multi-hour/multi-day processes?
6. **Choose data movement:** batch, micro-batch, stream, or event-triggered workflow.
7. **Choose execution model:** synchronous functions, DAG/futures, Reactive Streams, actors, or durable workflows.
8. **Define correctness:** ordering, snapshot consistency, state ownership, duplicates, and delivery guarantees.
9. **Define failure handling:** retry scope, timeouts, cancellation, DLQ, compensation, and restart recovery.
10. **Set operational budget:** throughput, p95/p99 latency, memory, queues, concurrency, persistence, and team ownership.
11. **Design hybrid boundaries:** workflow sends versioned inputs; graph returns results/versions/lineage; workflow decides transitions.
12. **Test representative workloads:** measure latency, throughput, failure recovery, and operational complexity before scaling up.

### Artifacts Needed Before Implementation

- Dependency graph or state-transition diagram.
- Ownership table: which dataflow operator owns which state; which workflow owns which business state.
- Input/output schemas and versioning policy.
- Side-effect inventory with idempotency/compensation strategies.
- Failure/recovery matrix.
- SLOs and metrics for graphs/processes.
- Contract between workflow and dataflow if using a hybrid approach.

## 20. Decision Checklist

**Dependency Classification**

- [ ] Determined whether the execution condition for the next step is data readiness or a business decision.
- [ ] Distinguished data edges, control transitions, and side-effect dependencies.
- [ ] Identified independent branches that can run in parallel.
- [ ] Identified steps requiring approvals, timers, human actions, or compensation.

**Processing Selection**

- [ ] Classified input as finite/continuous to choose batch, micro-batch, or stream.
- [ ] Selected sync/async based on actual latency and concurrency.
- [ ] Selected DAG, Reactive Streams, actors, or workflows based on required state/durability.
- [ ] Avoided using in-memory futures for processes that must survive restarts.

**Correctness Guarantees**

- [ ] Ordering, key partitioning, and snapshot/version semantics are clear.
- [ ] Pure computations are separated from side effects where appropriate.
- [ ] Sinks/writes have idempotency or transaction guarantees.
- [ ] Retries/cancellations/timeouts do not repeat unintended side effects.
- [ ] Compensation and manual recovery are defined for business processes.

**Operations**

- [ ] Appropriate queue/backpressure/concurrency limits are in place.
- [ ] Checkpoints/replay or durable process state meet requirements.
- [ ] Appropriate metrics, trace/correlation IDs, and process history are available.
- [ ] The team can operate the chosen persistence, scheduler, broker, and failure modes.

## 21. Model Selection Scenarios

| Problem | Starting Model | Rationale |
| --- | --- | --- |
| Calculate invoice total from line items, taxes, and fees | In-process DAG / CompletableFuture if I/O branches are independent | Dependencies are computation results; no durable process needed. |
| Nightly large-file ETL | Batch dataflow | Finite input, needs partitioning/retry/checkpointing and output commit. |
| Fraud detection from continuous transactions | Streaming dataflow | Needs event time, state/windows, low latency, and backpressure. |
| Multi-level loan approval | Workflow / state machine | Dominated by approvals, actors, deadlines, audits, and manual escalation. |
| Multi-service order fulfillment | Hybrid workflow + dataflow | Workflow owns lifecycle; graph calculates price/risk/availability. |
| Managing millions of independent sessions | Actors or partitioned state + stream | Keyed state ownership and message/event processing. |

## 22. Self-Check Exercises

**Question 1.** Two computations fetch data from two independent sources and then combine results to compute a total. What is the primary dependency type?

**Answer:** Data dependency. The two branches can run in parallel; the aggregation node waits for both results.

**Question 2.** The system may capture payment only after inventory reservation is confirmed. What type of dependency is this?

**Answer:** Business control dependency. The capture decision depends on the reservation business state, not merely data availability.

**Question 3.** A pipeline processes finite files nightly and can replay from partitions. Which model is usually suitable?

**Answer:** Batch dataflow/DAG because inputs are finite and dependencies are primarily transforms/joins/aggregations.

**Question 4.** A dashboard needs continuous updates and must tolerate late events. What model should be considered?

**Answer:** Streaming dataflow; event time, watermarks, allowed lateness, state TTL, and backpressure are needed.

**Question 5.** Why is `CompletableFuture` insufficient for a multi-day application review process?

**Answer:** Completion state resides in process memory and does not automatically recover after restarts; the process requires durable business state, timers, and audits.

**Question 6.** How does the Actor model differ in focus from a dataflow graph?

**Answer:** Actors focus on state ownership and message passing; dataflow focuses on dependencies between data/results of computations.

**Question 7.** When should workflow be combined with dataflow?

**Answer:** When a business process has approvals/state transitions/compensation, while certain internal steps are independent computations that can run as a graph.

**Question 8.** If a sink succeeds in writing but the source acknowledgement is lost, what can happen?

**Answer:** Records can be replayed and written twice; an idempotent sink, transaction/outbox, or appropriate delivery guarantee is needed.

**Question 9.** Should a distributed graph be used immediately whenever two nodes run in parallel?

**Answer:** No. An in-process DAG/future may suffice; distribute only when measured scale, fault isolation, or resource boundaries require it.

**Question 10.** What is the shortest question to distinguish a data dependency from a business control dependency?

**Answer:** If all data is ready, is the next step allowed to run immediately? If it still has to wait for an approval/state/policy, it is a control dependency.

## Key Takeaways

- Data dependencies answer “which data results are needed to compute the next step?”. Business control dependencies answer “which state/decision permits the next step to happen?”.
- Dataflow fits transforms, joins, aggregations, graph computations, batches, and streams with clear data dependencies.
- Workflows/state machines fit long-running processes, approvals, timers, audits, side effects, and compensation.
- Batch/stream are data processing approaches; workflows manage business progress. They can be combined.
- `CompletableFuture` expresses completion dependencies within a process; it does not provide durable workflow state on its own.
- Reactive Streams are useful when continuous demand/backpressure matters; actors are useful when state ownership/message passing is central.
- Separate pure computation from side effects; use idempotency, outbox/inbox, or compensation according to semantics.
- Version inputs/outputs and preserve ordering and snapshot consistency where business invariants require them.
- Choose the simplest model that meets correctness, scale, durability, and operability requirements.
- In hybrid designs, the workflow owns business state; dataflow owns graph computation and data-processing state; the contract needs correlation, versioning, and lineage.

Start by drawing two separate things: the **data graph** and **business state transitions**. If an edge simply says “this result is needed”, put it in dataflow. If an edge says “allowed only after this state/decision is confirmed”, put it in the workflow. Clear boundaries enable parallelization while preserving business rules.

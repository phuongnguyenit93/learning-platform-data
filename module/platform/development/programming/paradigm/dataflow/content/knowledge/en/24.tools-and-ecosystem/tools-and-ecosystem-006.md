# Apache Flink: Operator Graphs, State, and Stream Processing

## 1. Apache Flink in Dataflow Programming

**Apache Flink** is a distributed engine for stateful data processing over bounded or unbounded streams. A Flink program describes data flowing through sources, transformations, and sinks. The runtime distributes operators into parallel tasks, managing data exchange, state, checkpoints, and failure recovery.

Flink fits problems such as:

- Processing continuous events from message brokers.
- Computing aggregations by key or time window.
- Detecting anomalies and handling near-real-time events.
- Enriching streams with reference data or external services.
- Building CDC, ETL, and streaming analytics pipelines.
- Handling batch/bounded inputs with the same processing API model.

In Dataflow Programming, Flink clearly exhibits three layers:

1. **Graph definition:** declaring sources, operators, edges, keys, windows, and sinks.
2. **Execution plan:** determining parallelism, partitioning, operator chaining, and task placement.
3. **Runtime:** executing tasks, transferring records, and managing state, checkpoints, backpressure, and recovery.

```mermaid
flowchart LR
    S["Source<br/>Kafka / file / API"] --> O1["Parse / Validate"]
    O1 --> O2["KeyBy / Partition"]
    O2 --> O3["Stateful operator<br/>Window / Aggregate"]
    O3 --> O4["Enrich / Transform"]
    O4 --> K["Sink<br/>Database / Lake / Topic"]
```

Flink is not merely a callback library for chaining functions. It is a distributed runtime capable of scheduling, transferring data between tasks, persisting consistent state, and recovering jobs.

## 2. Overall Flink Architecture

A Flink application typically comprises two main component groups:

| Component | Responsibility |
| --- | --- |
| JobManager | Coordinates jobs, schedules tasks, manages checkpoints, and tracks execution state. |
| TaskManager | Provisions execution resources and runs job tasks. |
| Task slot | Logical resource unit for running tasks on a TaskManager. |
| Job graph / Execution graph | Represents topology and tasks to execute. |
| State backend | Manages how operator state is stored and accessed. |
| Checkpoint storage | Stores durable checkpoint snapshots for recovery. |

### 2.1. JobManager

The JobManager accepts jobs, builds execution plans, distributes tasks to TaskManagers, and coordinates the job lifecycle. Internal JobManager components may be divided by role, such as job coordination, resource scheduling, and checkpoint coordination.

In high-availability (HA) deployments, coordination metadata can recover if a JobManager fails. HA does not replace job checkpoints; the two mechanisms address different failure classes.

### 2.2. TaskManager

TaskManagers execute operator subtasks, exchange records with other tasks, and manage execution resources such as network buffers, memory, and slots. A TaskManager can host multiple task slots based on configuration.

### 2.3. Task Slots and Slot Sharing

A task slot is a logical unit of resource allocation. Flink allows operators from the same job to share slots via slot sharing groups. This avoids requiring a dedicated slot for every single operator in a pipeline.

A slot is not synonymous with one CPU core or a separate OS process. Slot counts, memory, CPU, and task counts must be tuned based on actual workload.

## 3. From DataStream API to Execution Graph

When writing a program with the DataStream API, the developer declares operations on a `DataStream`. These calls construct a pipeline description; data is not necessarily processed at the moment each transformation is invoked.

A high-level view of the compilation steps:

```mermaid
flowchart TB
    API["DataStream / Table API / SQL"] --> SG["StreamGraph"]
    SG --> JG["JobGraph"]
    JG --> EG["ExecutionGraph"]
    EG --> T["Parallel task instances"]
    T --> R["Distributed runtime"]
```

- **API graph:** logical description declared by the program.
- **StreamGraph:** represents stream transformations, operators, and edges.
- **JobGraph:** represents job vertices after appropriate optimizations/chaining.
- **ExecutionGraph:** describes concrete execution vertices/subtasks by parallelism.

Internal names and details can change across versions, yet the core idea remains that the logical graph is compiled into a physical topology before running.

### 3.1. Sources, Transformations, and Sinks

| Group | Role | Examples |
| --- | --- | --- |
| Source | Reads input data. | Kafka source, file source, bounded source. |
| Transformation | Transforms or routes data. | `map`, `flatMap`, `filter`, `keyBy`, `window`, `process`. |
| Sink | Writes output. | Kafka sink, filesystem, JDBC, lakehouse tables. |

A `DataStream` is a handle representing a logical stream in the graph. It is not an in-memory materialized collection like a `List`.

### 3.2. Jobs Execute Only When Submitted

In a traditional DataStream application, calling `execute` on `StreamExecutionEnvironment` submits the job to the runtime. A program can construct multiple graph branches and submit them as supported by the API.

This separates declaring the topology from running the job. It also means graph errors may be caught during planning/submission or at runtime, depending on validation type.

## 4. Operator Graphs and Edges

An operator is a logical processing unit such as `map`, `filter`, `process`, `window`, or `sink`. Edges connect one operator's output to another operator's input.

Example:

```text
Source
  -> map(parse)
  -> filter(valid)
  -> keyBy(customerId)
  -> process(updateState)
  -> sink(write)
```

The graph must define:

- Record types passing through each node.
- Dependencies between nodes.
- Partitioning strategy on edges.
- Operator parallelism.
- Ordering or key affinity, if any.
- Operator state and time semantics.

### 4.1. An Operator Does Not Equal One Task

An operator with parallelism 4 is deployed as four subtasks. Each subtask processes a portion of the data. When upstream and downstream operators have different parallelism, the runtime establishes an appropriate data exchange topology.

### 4.2. Operator Chaining

Flink can chain compatible operators into a single task to reduce record-passing and scheduling overhead. For example, `map -> filter -> flatMap` can be chained when chaining conditions hold.

Chaining reduces serialization/network overhead between operators inside the same task, though it also affects observability, profiling, and resource allocation. Do not disable chaining globally without measuring the benefit.

### 4.3. Chaining Is Not Partitioning

Chaining combines operators into a task execution unit. Partitioning decides which subtask receives each record. A `keyBy` typically introduces a network/shuffle boundary when subtasks must exchange data.

## 5. Partitioning and Parallelism

Flink distributes data using partitioners. Partitioning choices affect correctness, load balance, and network traffic.

| Mechanism | Behavior |
| --- | --- |
| forward | Transfers records to corresponding subtasks, typically when topology aligns. |
| rebalance | Round-robin distribution to balance records. |
| rescale | Distributes across subsets of subtasks with narrower exchange scope where topology allows. |
| shuffle | Random distribution. |
| broadcast | Sends copies to every downstream subtask. |
| global | Sends all records to a single subtask. |
| keyBy | Hash partitions by key so identical keys land in the same logical keyed partition. |

### 5.1. keyBy

`keyBy` is essential before keyed state, keyed process functions, or keyed windows. It ensures records sharing the same key route to the same key group/subtask under current partitioning.

Example:

```java
DataStream<OrderEvent> events = ...;

KeyedStream<OrderEvent, String> byCustomer =
        events.keyBy(event -> event.customerId);
```

After `keyBy`, a stateful operator can maintain dedicated state per `customerId`.

### 5.2. Parallelism

Parallelism determines the number of subtasks for an operator or job. Increasing parallelism can increase throughput when sources and downstream systems have capacity, but also increases:

- Task counts and scheduling overhead.
- Network connections and buffers.
- State partitions and checkpoint metadata.
- Pressure on external systems.

Parallelism does not always equal CPU core count. Measure CPU, busy time, backpressure, throughput, and latency.

### 5.3. Max Parallelism and Key Groups

Keyed state is divided into key groups to support distribution and rescaling. Max parallelism determines the maximum number of key groups and compatibility when changing parallelism. Plan max parallelism early because changing it later can affect state restore/rescale compatibility.

### 5.4. Data Skew

If one key dominates the data, one subtask can become overloaded while others sit idle. For mergeable aggregations, local pre-aggregation or salting can reduce skew. For state requiring strict per-key ordering, do not split a key arbitrarily without preserving business invariants.

## 6. Event Time, Processing Time, and Ingestion Time

Flink supports distinct notions of time:

| Time Semantics | Meaning | Use Case |
| --- | --- | --- |
| Event time | When the event actually occurred per the record's timestamp. | Business-time accurate analytics. |
| Processing time | When the operator processes the record. | Tasks needing low latency and tolerating processing-time dependence. |
| Ingestion time | When the record enters Flink's source/operator under corresponding semantics. | Analyzing ingestion timing. |

Event time is usually critical in distributed systems because events can arrive late, out of order, or via replay.

### 6.1. Timestamp Assigners

Sources or transformations can assign record timestamps based on an `eventTime` field. Timestamps must use a consistent unit and convention—typically epoch milliseconds in standard timestamp APIs.

### 6.2. Watermarks

A watermark signals event-time progress. It indicates the runtime believes events with timestamps less than or equal to a given threshold have mostly arrived under the source/generator's assumptions.

A watermark is not an absolute guarantee that no late event will ever arrive. It is an operational assumption based on the out-of-order bound selected by the application.

### 6.3. Watermarks Across Multiple Inputs

For multi-input operators, event-time progress is typically governed by the slowest input. If one partition stops emitting, the overall watermark can stall. Sources may need to mark partitions idle so active partitions can continue advancing the watermark.

### 6.4. Watermark Alignment

In pipelines with multiple source partitions, watermark alignment prevents one input from racing too far ahead of another, which would bloat buffered state. Exact configuration depends on the source connector and Flink version.

## 7. Windows and Time-Based Processing

Windows group records into buckets for computations over time intervals or conditions.

| Window Type | Description | Example |
| --- | --- | --- |
| Tumbling | Fixed-size, non-overlapping windows. | One report per minute. |
| Sliding | Moving windows that can overlap. | 5-minute total updated every 1 minute. |
| Session | Grouped by inactivity gaps between events. | User visit sessions. |
| Global | Single logical window without natural time boundaries. | Requires custom trigger to emit results. |

### 7.1. Keyed Windows

`keyBy` before `window` creates separate windows per key. Example per-customer revenue every minute:

```java
events
    .keyBy(event -> event.customerId)
    .window(TumblingEventTimeWindows.of(Time.minutes(1)))
    .aggregate(new RevenueAggregate());
```

This shows the API structure; `RevenueAggregate` must implement `AggregateFunction` matching the input, accumulator, and output types.

### 7.2. Triggers and Allowed Lateness

Triggers determine when a window emits results. Allowed lateness allows events arriving after the watermark to still be processed for an additional period, depending on window policy.

Events arriving even later can be routed to a side output for separate handling. Clarify whether the sink accepts corrections/updates or strictly appends outputs.

### 7.3. Windows Do Not Automatically Manage All State Retention

Windows hold internal state and require cleanup upon completion per policy. Using `GlobalWindow` or a custom trigger that never fires/cleans up can cause state to grow indefinitely.

## 8. Stateful Stream Processing

One of Flink's strengths is stateful operators. An operator can retain information across events rather than transforming each record in isolation.

Common state types:

| State Type | Purpose |
| --- | --- |
| ValueState | Stores a single value per key. |
| ListState | Stores a list of values per key. |
| MapState | Stores a map scoped by outer key and state key. |
| ReducingState | Combines values via a `ReduceFunction`. |
| AggregatingState | Combines values via an `AggregateFunction`. |
| BroadcastState | Distributes state/configuration across subtasks. |
| Operator state | State attached to an operator subtask, not necessarily keyed. |

### 8.1. Keyed State

Keyed state is available only after partitioning a stream by key. Flink manages state by key groups and exposes the state API inside keyed operators.

For example, `ValueState` can store each customer's running revenue total. When a new event arrives, the operator reads state, updates it, and emits the result.

### 8.2. Operator State

Operator state binds to a subtask rather than a business key. It is useful for source readers, split enumerators, or operators maintaining partition/offset lists.

### 8.3. Broadcast State

Broadcast state distributes rule/configuration streams to all subtasks processing the main data stream. For example, a stream of blacklist updates can be broadcast so every task checks incoming events.

### 8.4. State TTL

State TTL configures a time-to-live for state entries to bound memory and expire stale data. TTL semantics depend on update behavior, visibility, and the state backend. Do not treat TTL as a strict business retention guarantee for every domain; understand cleanup timing and its effect on state queries.

### 8.5. State Backend and Checkpoint Storage

The state backend controls how state is managed and accessed during processing and snapshotting. Checkpoint storage persists checkpoint data durably. The two concepts are related, not identical.

## 9. Checkpoints and Consistent Recovery

A checkpoint is a consistent snapshot of state and source progress positions at a logical point in time. When a job fails, Flink can restore from the latest checkpoint and resume.

```mermaid
flowchart LR
    S["Source position"] --> B["Checkpoint barrier"]
    B --> O1["Operator state A"]
    O1 --> O2["Operator state B"]
    O2 --> K["Sink state / commit"]
    K --> C["Completed checkpoint"]
```

### 9.1. Checkpoint Barriers

Barriers are injected into the stream and flow through operators. When a barrier arrives, the operator snapshots state so that state and source offsets represent a consistent point.

### 9.2. Aligned Checkpoints

For multi-input operators, an aligned checkpoint waits for barriers from all required inputs before snapshotting. This keeps snapshots clean, yet can stall if inputs are skewed or under heavy backpressure.

### 9.3. Unaligned Checkpoints

Unaligned checkpoints also snapshot in-flight data inside network buffers to reduce alignment delays under certain backpressure scenarios. In exchange, checkpoints may grow larger and increase storage/restore costs.

### 9.4. Checkpoint Interval and Timeout

Short intervals reduce how much data must be replayed on failure, at the expense of higher snapshotting overhead. Timeouts that are too short cause repeated checkpoint failures; timeouts that are too long leave recovery points stale and lengthen recovery times.

### 9.5. Exactly-Once Requires End-to-End Support

Flink can guarantee exactly-once state consistency through checkpoints and replay. For end-to-end exactly-once outputs, sources must support replay/offset coordination and sinks must provide appropriate transactional or idempotent semantics.

Exactly-once does not mean every event is physically processed only once. During recovery, events may be reprocessed; checkpoint/commit coordination ensures observable results under the contract are not duplicated.

## 10. Checkpoints vs. Savepoints

These two mechanisms serve different purposes:

| Criterion | Checkpoint | Savepoint |
| --- | --- | --- |
| Purpose | Automatic recovery when a job fails. | Lifecycle management: upgrades, migrations, stop/resume. |
| Trigger | Typically automatic by interval or policy. | Typically triggered by an operator or application. |
| Nature | Optimized for periodic recovery. | Deliberate snapshot for managing changes. |
| Lifecycle | Managed by runtime per retention policy. | Operators manage lifecycle and compatibility. |

### 10.1. Upgrading from a Savepoint

Typical workflow:

1. Trigger a savepoint.
2. Stop the job via the appropriate mechanism.
3. Deploy the new application version.
4. Restore from the savepoint.
5. Verify operator state mapping and source offsets.
6. Verify the sink produces no duplicates or gaps.

### 10.2. Operator UIDs and State Compatibility

Assigning stable UIDs to stateful operators lets the runtime map old state to new operators. Changing topology, serializers, state schemas, or max parallelism can break state restoration. Test upgrades against a copy of a savepoint before production.

## 11. Failure Recovery and Restart Strategies

When a task fails, Flink can restart the job or affected failover region according to the restart strategy and topology. Upon restart, state restores from a checkpoint/savepoint and sources resume from snapshotted positions.

Common strategies:

- Fixed-delay restart.
- Failure-rate restart.
- No-restart / fail-fast.

### 11.1. Restarting Does Not Fix Logic Bugs

If a record deterministically causes an operator to throw an exception, restarting replays the same record and fails repeatedly. Distinguish transient infrastructure failures from poison records. Poison records may need a side output/DLQ or a controlled skip policy.

### 11.2. External Side Effects

If an operator calls an external API and fails before checkpointing, a retry may call the API again. Use idempotency keys, transactional sinks, or outbox/inbox patterns depending on the system.

### 11.3. High Availability

HA recovers the control plane / JobManager coordination. Checkpoints recover data processing state. Production deployments usually require both along with durable storage and monitoring.

## 12. Source and Sink Connectors

Flink connectors integrate the engine with external systems. Connectors require clear semantics for splits, offsets, checkpoints, serialization, and commits.

| System | Common Role |
| --- | --- |
| Apache Kafka | Stream source/sink, offsets, and transactional delivery. |
| Filesystem / Object storage | Bounded file reading or part-file/commit-protocol writing. |
| JDBC / databases | Reading tables or writing records; watch batching and idempotency. |
| Iceberg / Hudi / Paimon | Writing lakehouse tables and managing snapshots/commits. |
| CDC connectors | Capturing database change events into pipelines. |
| Search / index stores | Sinks serving queries or analytics. |

Not all connectors offer the same delivery guarantees. Check the specific connector/version for checkpoint integration, transaction support, retries, and sink commit protocols.

### 12.1. Source Splits and Readers

Sources can divide input into splits, such as topic partitions or file splits. An enumerator assigns splits to source readers. Parallelism and split assignment affect throughput and recovery.

### 12.2. Sink Commits

A transactional sink typically stages output during a checkpoint and commits once the checkpoint completes. If a sink only appends directly without transactions or idempotency, you cannot infer end-to-end exactly-once from Flink checkpoints alone.

## 13. DataStream API, Table API, and SQL

Flink offers multiple API layers:

| API | When Appropriate |
| --- | --- |
| DataStream API | Need fine control over operators, state, event time, and custom processing. |
| Table API | Expressing tabular operations with schema-aware APIs. |
| Flink SQL | Declaring queries, joins, aggregations, and sinks in SQL. |
| PyFlink | Using Python for supported workloads/APIs. |

Table API/SQL can be compiled by the planner into optimized execution plans. DataStream API fits imperative logic or custom `ProcessFunction`s. APIs can be combined in the same ecosystem depending on version compatibility.

### 13.1. When to Use ProcessFunction?

`ProcessFunction` / `KeyedProcessFunction` allows:

- Accessing timestamps and timers.
- Reading/updating keyed state.
- Emitting side outputs.
- Implementing custom event-driven logic.

Avoid custom process functions for simple maps or filters where built-in declarative APIs are clearer and easier to optimize.

## 14. Async I/O and Enrichment

Pipelines often call external services to enrich records. Sequential blocking API calls inside an operator degrade throughput and increase backpressure.

Flink provides an async I/O pattern allowing multiple in-flight requests:

```text
Input record
  -> issue async request
  -> hold correlation/context
  -> collect response
  -> emit enriched record
```

Decisions to make:

- Ordered vs. unordered wait.
- Per-request timeout.
- Maximum in-flight request capacity.
- Retries/backoff.
- Error routing.
- Cancellation during task shutdown.
- How to preserve event ordering if required.

Async I/O does not mean issuing unbounded concurrent requests. Bound capacity based on downstream limits and memory.

## 15. Backpressure in Flink

The Flink runtime transfers data between tasks over a network stack and buffers. When downstream slows down, buffers fill up and upstream stalls or slows emission. Pressure can propagate backward through the pipeline.

Backpressure in Flink is a runtime/network flow-control mechanism; it does not mean every DataStream operator directly calls `Flow.Subscription.request(n)`.

### 15.1. Signs of Backpressure

- Source throughput drops even while data is available.
- High busy time on a downstream operator.
- Rising backpressured time upstream.
- High network buffer or output buffer utilization.
- Prolonged checkpoint alignment.
- Rising end-to-end latency.

### 15.2. Locating the Bottleneck

Find the operator with the lowest throughput or the first downstream operator not backpressured (where backpressure originates). Inspect:

- CPU-bound transformations.
- Blocking I/O.
- Hot keys/skew.
- Slow sink commits.
- Heavy network shuffles.
- CPU-intensive serialization.
- State backend latency.

Do not blindly increase source parallelism when the bottleneck is the sink or a hot key.

## 16. Deployment and Operations

Flink can run on standalone clusters, Kubernetes, or integrated cluster managers. Packaging and job submission depend on deployment mode and version.

Operational decisions to clarify:

- Application cluster vs. session cluster.
- JobManager/TaskManager replicas and resources.
- Task slots, CPU, memory, and network memory.
- Checkpoint/savepoint storage.
- HA metadata storage.
- Connector dependencies and classpath.
- Secret/configuration injection.
- Logging, metrics, and alerting.

### 16.1. Application Mode vs. Session Mode

In application deployment, an application/job is packaged and deployed with its own dedicated cluster/job lifecycle. Session deployment lets multiple jobs share a running cluster. The two models trade off isolation, resource utilization, startup, and operations.

### 16.2. Resource Sizing

Do not pick slot counts solely from operator counts. Account for parallelism, chaining, state size, network buffers, managed memory, heap/off-heap, and external dependencies. Monitor actual utilization after deployment.

## 17. Observability and Debugging

Flink's Web UI and metrics expose job topology, task states, checkpoints, backpressure, and throughput.

Indicators to monitor:

| Category | Metrics / Observations |
| --- | --- |
| Throughput | Records in/out, bytes in/out, source lag. |
| Latency | End-to-end latency, operator latency, watermark lag. |
| Backpressure | Busy/backpressured/idle time, buffer usage. |
| State | State size, access latency, TTL cleanup. |
| Checkpoints | Duration, alignment time, size, failure count. |
| Recovery | Restart count, recovery duration, failed tasks. |
| Sinks | Commit latency, retries, rejected records. |

### 17.1. Slow Checkpoints

Slow checkpoints can result from large state, slow backend/storage, alignment waiting on skewed inputs, network congestion, or slow sink commits. Inspect the checkpoint breakdown rather than merely lengthening intervals.

### 17.2. Stalled Watermarks

Watermarks can be held back by idle source partitions, invalid event timestamps, overly large out-of-order bounds, or a slow input. Inspect watermarks per source/operator and configure idle detection policies.

### 17.3. Repeated Job Restarts

Check root exceptions, restart history, poison records, resource exhaustion, checkpoint restore failures, and connector timeouts. High restart counts signal an underlying issue that must be diagnosed.

## 18. Performance Tuning

Flink optimization should start from topology and runtime metrics:

1. Choose well-distributed partition keys.
2. Use local aggregation before shuffling when associative/combinable.
3. Reduce unnecessary records/bytes via early filtering and projection.
4. Use operator chaining where appropriate.
5. Avoid blocking I/O in main operators.
6. Cap in-flight async requests.
7. Choose state representations and backends suited to access patterns.
8. Tune checkpoint intervals/timeouts to state size and recovery objectives.
9. Control serialization and object allocation overhead.
10. Measure sink throughput and commit latency.

### 18.1. State Size

Growing state enlarges checkpoints and slows recovery. Configure appropriate TTLs, window cleanup, compaction, or retention. Never drop state merely to save memory if business logic depends on it.

### 18.2. Key Skew

Measure record counts and processing times per subtask/key. For sums/counts, pre-aggregate or salt keys. For stateful sequences requiring ordering, salting can alter semantics and requires explicit merge design.

### 18.3. Checkpoint Trade-Offs

Too-frequent checkpoints increase overhead; too-infrequent checkpoints increase replay work after failures. Choose intervals based on latency, state size, source throughput, and recovery time objectives.

## 19. Java Example: Keyed State and Event-Time Source

The example below reads `OrderEvent`s, assigns event timestamps, partitions by `customerId`, and maintains running `amountCents` totals using `ValueState`. This is a DataStream API skeleton; check exact dependencies and method signatures against your target Flink release.

Java 17+ code, saved as `CustomerTotalsJob.java`:

```java
import java.time.Duration;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.state.ValueState;
import org.apache.flink.api.common.state.ValueStateDescriptor;
import org.apache.flink.configuration.Configuration;
import org.apache.flink.streaming.api.CheckpointingMode;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.KeyedProcessFunction;
import org.apache.flink.util.Collector;

public final class CustomerTotalsJob {
    public static class OrderEvent {
        public String customerId;
        public long amountCents;
        public long eventTimeMillis;

        public OrderEvent() {}

        public OrderEvent(
                String customerId,
                long amountCents,
                long eventTimeMillis) {
            this.customerId = customerId;
            this.amountCents = amountCents;
            this.eventTimeMillis = eventTimeMillis;
        }
    }

    public static class CustomerTotal {
        public String customerId;
        public long totalCents;

        public CustomerTotal() {}

        public CustomerTotal(String customerId, long totalCents) {
            this.customerId = customerId;
            this.totalCents = totalCents;
        }

        @Override
        public String toString() {
            return customerId + " -> " + totalCents;
        }
    }

    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env =
                StreamExecutionEnvironment.getExecutionEnvironment();

        env.enableCheckpointing(10_000);
        env.getCheckpointConfig().setCheckpointingMode(
                CheckpointingMode.EXACTLY_ONCE);
        env.getCheckpointConfig().setCheckpointTimeout(60_000);

        DataStream<OrderEvent> source = env.fromElements(
                new OrderEvent("c-1", 1_000, 1_000L),
                new OrderEvent("c-2", 2_500, 2_000L),
                new OrderEvent("c-1", 3_000, 3_000L)
        );

        DataStream<OrderEvent> timed = source
                .assignTimestampsAndWatermarks(
                        WatermarkStrategy
                                .<OrderEvent>forBoundedOutOfOrderness(
                                        Duration.ofSeconds(5))
                                .withTimestampAssigner(
                                        (event, previous) ->
                                                event.eventTimeMillis)
                );

        DataStream<CustomerTotal> totals = timed
                .keyBy(event -> event.customerId)
                .process(new KeyedProcessFunction<
                        String, OrderEvent, CustomerTotal>() {
                    private transient ValueState<Long> totalState;

                    @Override
                    public void open(Configuration parameters)
                            throws Exception {
                        ValueStateDescriptor<Long> descriptor =
                                new ValueStateDescriptor<>(
                                        "customer-total-cents",
                                        Long.class);
                        totalState =
                                getRuntimeContext().getState(descriptor);
                    }

                    @Override
                    public void processElement(
                            OrderEvent event,
                            Context context,
                            Collector<CustomerTotal> out)
                            throws Exception {
                        Long current = totalState.value();
                        long updated =
                                (current == null ? 0L : current)
                                        + event.amountCents;
                        totalState.update(updated);
                        out.collect(new CustomerTotal(
                                context.getCurrentKey(), updated));
                    }
                });

        totals.print();
        env.execute("customer-totals");
    }
}
```

Processing flow:

1. Create `StreamExecutionEnvironment`.
2. Enable checkpointing and set checkpointing mode.
3. Read `OrderEvent`s from the illustrative source.
4. Assign timestamps and watermarks from `eventTimeMillis`.
5. `keyBy` `customerId` so events for the same customer route to the same keyed partition.
6. `KeyedProcessFunction` reads and updates `ValueState` per key.
7. Emit the running total and write to the print sink.

### 19.1. Version and Production Notes

- DataStream, checkpointing, and lifecycle APIs can change across releases; verify against the exact dependency/version in use before compiling.
- The example uses bounded `fromElements` to illustrate the graph; checkpoints matter primarily for long-running jobs with replayable sources.
- The example assigns event time and watermarks to demonstrate time metadata; the `ValueState` sum updates on arrival and is not yet a windowed or event-time-timer aggregation.
- Accumulated state has no TTL or window, so it persists across the key's state lifetime; production requires a retention policy if key cardinality grows.
- Exactly-once state checkpoints do not automatically make every sink exactly-once. Sinks need appropriate connector/transaction semantics.
- The snippet omits checkpoint storage, restart strategy, connector credentials, and deployment resources.

## 20. Testing Flink Jobs

Test across multiple layers:

| Layer | Goal |
| --- | --- |
| Operator unit tests | Verify `map`/`filter`/`process` logic and state transitions. |
| Harness/operator tests | Verify timers, watermarks, keyed state, and side outputs. |
| Topology tests | Verify source -> transformation -> sink and partitioning. |
| Connector integration tests | Verify Kafka/database/lakehouse with real semantics. |
| Recovery tests | Kill tasks/jobs and verify checkpoint restoration. |
| Rescale/upgrade tests | Change parallelism or code version and restore from savepoint. |
| Load/soak tests | Measure sustained throughput, latency, state growth, and backpressure. |

### 20.1. Testing Event Time

Inject out-of-order events, emit watermarks, and verify window outputs/late events according to policy. Do not test solely with records arriving in increasing timestamp order.

### 20.2. Testing Checkpoint Recovery

Record expected outputs, inject controlled failures, restart from checkpoints, and verify no lost or duplicated results under the chosen delivery guarantee.

### 20.3. Testing State Migration

Change serializers, state descriptors, or operator topology and test restoring from a savepoint in a test environment. Do not wait until production to discover state incompatibility.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `DataStream` as an in-memory collection | Misunderstanding execution and lifecycle. | Treat `DataStream` as a logical graph handle. |
| Using `keyBy` arbitrarily | Heavy shuffles or skew. | Choose keys by semantics and measure distribution. |
| Increasing parallelism without measuring | More overhead, state/network cost, and sink pressure. | Profile bottlenecks before scaling. |
| Using processing time when event time is required | Windows depend on processing speed instead of event occurrence. | Assign accurate timestamps and watermarks. |
| Overly optimistic watermark generator | Delayed events treated as late. | Set appropriate out-of-order bounds and late policies. |
| State without retention | Unbounded state growth over time. | Configure TTL/window cleanup and monitor state size. |
| Assuming checkpoints guarantee sink exactly-once | Outputs may duplicate on replay. | Use transactional/idempotent sinks. |
| Neglecting operator UIDs/state compatibility | Savepoints fail to restore on upgrades. | Keep stable UIDs and test migrations. |
| Blocking I/O inside operators | Spreading backpressure and lower throughput. | Use bounded async I/O or proper connectors. |
| Looking only at source throughput | Missing downstream bottlenecks. | Monitor the whole graph and find the first backpressured operator. |
| Using unbounded queues to hide slowness | Unbounded memory and latency growth. | Bounded buffers and flow control. |
| Not testing failures and recovery | Jobs lose or duplicate output on restarts. | Fault injection and recovery testing. |

## 22. Workflow for Designing and Operating a Flink Pipeline

### Step 1 — Define the Workload

Clarify bounded/unbounded nature, data rates, schemas, keys, ordering, event time, latency, and delivery requirements.

### Step 2 — Choose APIs and Connectors

Select DataStream for custom operators/state, Table/SQL for declarative queries, and connectors with matching source/sink semantics.

### Step 3 — Draw the Logical Operator Graph

List sources, transformations, `keyBy`, windows/process functions, and sinks. Document schema/cardinality at every edge.

### Step 4 — Design Partitioning and Parallelism

Choose keys, partitioners, parallelism, max parallelism, and slot sharing. Check key skew and downstream capacity.

### Step 5 — Define Time Semantics

Select event time vs. processing time, timestamp assigners, watermarks, idleness, windows, and late-event policies.

### Step 6 — Design State

Choose keyed/operator/broadcast state, serializers, TTLs, state backend, and migration strategies.

### Step 7 — Design Reliability

Select checkpoint intervals, storage, timeouts, restart strategies, source replay, and sink transactions/idempotency.

### Step 8 — Optimize Topology

Evaluate operator chaining, shuffles, local aggregation, async I/O, serialization, and resource profiles.

### Step 9 — Deploy and Observe

Deploy under an appropriate application/session model; monitor throughput, latency, watermarks, backpressure, state, checkpoints, and restarts.

### Step 10 — Operational Testing

Test late events, skew, slow sinks, checkpoint failures, restarts, rescaling, savepoint restores, and upgrades.

## 23. Self-Assessment Exercises

**Exercise A — Graph.** Is a Flink `DataStream` a `List` holding all records?

**Hint:** No. It is a handle representing a logical stream in the graph; data is processed by the runtime when the job runs.

**Exercise B — keyBy.** Why is `keyBy` required before using keyed state?

**Hint:** `keyBy` partitions records by key so records with the same key are processed by the same keyed partition/subtask.

**Exercise C — Chaining.** What overhead does operator chaining reduce? Does it replace partitioning?

**Hint:** It reduces scheduling/serialization overhead between compatible operators; it does not replace shuffles or key partitioning.

**Exercise D — Event Time.** Does a watermark of 12:00 guarantee that no event with timestamp 11:59 can arrive later?

**Hint:** Not absolutely. A watermark reflects progress under assumptions; late events can still arrive and are governed by allowed lateness/side-output policies.

**Exercise E — State.** How does per-customer `ValueState` differ from operator state?

**Hint:** `ValueState` is keyed state isolated per key; operator state is scoped to a subtask/operator instance.

**Exercise F — Exactly-Once.** Is an exactly-once checkpoint sufficient to guarantee a database sink has no duplicates?

**Hint:** No. The sink must support transactions or idempotency and coordinate with checkpoints/commits.

**Exercise G — Backpressure.** Source throughput drops even though the source still has data. What should be checked first?

**Hint:** Locate the first downstream operator causing backpressure, and check busy time, sink latency, skew, network, and state backend.

**Exercise H — Upgrades.** Why should you preserve operator UIDs and test restoring a savepoint before upgrading versions?

**Hint:** The runtime needs to map old state to new operators; topology/schema changes can make state incompatible.

## 24. Key Takeaways

**Apache Flink turns a dataflow program into a distributed operator graph, then executes that graph with partitioning, state, time semantics, and recovery.** DataStream/Table/SQL describe logic; the planner produces physical topology; JobManager and TaskManagers coordinate and execute tasks.

To build reliable, stable pipelines, design keys/parallelism, watermarks/windows, state/TTL, checkpoints/savepoints, and sink delivery semantics together. Checkpoints do not automatically make sinks exactly-once; backpressure does not replace partitioning; operator chaining does not replace `keyBy`. Measure the entire graph, test failures/rescaling/upgrades, and choose connectors matching the guarantees your application requires.

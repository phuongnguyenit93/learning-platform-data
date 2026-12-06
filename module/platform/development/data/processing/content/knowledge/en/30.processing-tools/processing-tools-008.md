# Architectural Scope Comparison Between Apache Flink and Apache Spark

A data processing pipeline may need to normalize CSV records at end of day, aggregate hourly sales, or detect anomalies seconds after an event occurs. Both **Apache Flink** and **Apache Spark** can execute data processing across multiple machines, offering APIs to transform, filter, join, and aggregate data. However, the two systems differ in **primary execution model, state handling, task orchestration, and trade-offs when processing continuous streams**.

In the **DATA_PROCESSING** module, learners have encountered Java Collections, the Stream API, batching, streaming, joins, grouping, load throttling, and result verification. This lesson belongs to the **Processing Tools** chapter and focuses on the architectural question: *when should you use Flink, when should you use Spark, and what must you verify before picking either?*

> **Principle:** Flink is not only for streaming, and Spark is not only for batch. Flink processes both finite (*bounded*) and infinite (*unbounded*) data. Spark provides both batch via Spark SQL/DataFrame and streaming via **Structured Streaming**. No single option is best for every workload.

## 1. Core Scope of the Two Systems

| Aspect | Apache Flink | Apache Spark |
| --- | --- | --- |
| Processing orientation | Stateful stream processing engine; supports bounded and unbounded data in one model. | General-purpose distributed compute engine; strong in batch/SQL, also includes Structured Streaming. |
| Typical execution model | Runs continuous pipelines, processing arriving events and updating long-lived state. | Executes batch jobs via DAG/stages; Structured Streaming typically runs consecutive **micro-batches**. |
| Primary APIs | DataStream API, Table API, and Flink SQL. | DataFrame/Dataset, Spark SQL, Structured Streaming, low-level RDD API. |
| Streaming state | Keyed/operator state, timers, checkpoints/savepoints, watermarks; state is central. | Stateful aggregations/joins in Structured Streaming; state store, watermarks, and query checkpoints. |
| Event time | Event time and watermarks are foundational concepts for continuous processing. | Event time and watermarks exist in Structured Streaming, with semantics tied to operators and output modes. |
| Job scheduling | Subtasks process streams through operators; supports batch execution for bounded sources. | Driver plans jobs, stages, and tasks; micro-batches trigger new processing rounds in default streaming. |
| Structured data optimization | Flink Table/SQL has optimizers and runtimes suited to tabular or streaming data. | Spark SQL has the Catalyst optimizer, supporting execution optimizations and Adaptive Query Execution for many batch queries. |
| Latency | Typically suited for continuous updates and fast per-event response. | Batch focuses on throughput; Structured Streaming latency depends on triggers, data, state, and sinks. |
| Common ecosystem | Event-time streaming, stateful computation, CDC, continuous enrichment. | Large-scale batch ETL, SQL, data lake/lakehouse, analytics, and Spark libraries. |
| Output guarantees | Depends on checkpoints, source replayability, and sink commit/idempotency capabilities. | Depends on checkpoints, sources and sinks, output modes, and write semantics; not exactly-once for every sink by default. |

This table states **architectural orientation**, not which system is always faster. Actual completion time depends on machine count, record size, key skew, joins, network latency, checkpoint configuration, sources/sinks, and library versions.

## 2. Bounded, Unbounded, Batch, and Streaming Are Distinct Axes

**Bounded data** is a dataset with a defined end: a CSV file, a table snapshot, or yesterday's data partition.

**Unbounded data** is a continuously arriving event source: a Kafka topic, a CDC change stream, or user interaction events. The source has no natural end, even though an application can stop processing.

**Batch processing** typically processes a finite input set and finishes after producing results.

**Streaming processing** processes data as it arrives, often maintaining state and computing continuously by events or windows.

These two axes are related but not identical. A streaming engine can read bounded sources and terminate, while a micro-batch engine can process unbounded sources in small data slices.

| Input / Purpose | Flink | Spark |
| --- | --- | --- |
| Multi-GB CSV processed once | Can use batch execution on bounded source or Table/SQL. | Can use Spark SQL/DataFrame batch, configured to finish. |
| Continuous Kafka needing event-time aggregation | DataStream/Table/SQL with watermarks, state, checkpoints. | Structured Streaming with watermarks, state store, and checkpoints. |
| Data in memory of one Java process | Usually does not need a cluster engine. | Usually does not need a cluster engine. |
| Joining streaming data with lookup table | Define temporal/lookup/broadcast/join and state management strategy. | Can use stream-static joins or supported Structured Streaming joins; check per-join limits. |
| Interactive queries on lakehouse data | Can use SQL within suitable scope. | Spark SQL is commonly chosen for batch SQL/ETL in data lake ecosystems. |

**Java Stream API** is a data transformation mechanism inside a Java app; calling `collection.stream()` does not turn a computation into a distributed job. With Spark/Flink, Java code usually defines transformations; the engine handles data distribution, scheduling, network exchange, and recovery.

## 3. Flink Execution Architecture: Operators, Subtasks, and Continuous Pipelines

A Flink application is typically represented as an operator graph: source → map/filter → keyBy → window/aggregate → sink. Flink turns the graph into parallel execution units (*subtasks*) and streams records across data connections.

```mermaid
flowchart LR
    SRC[(Kafka / File / CDC)] --> S[Source operator]
    S --> F[Map / Filter]
    F --> K[Partition by key]
    K --> W[Window / Aggregate]
    W --> OUT[(Sink)]
    JM[JobManager<br/>Coordination and checkpoints] -. manages .-> S
    JM -. manages .-> W
    TM1[TaskManager A<br/>Task slots / subtasks] -. executes .-> F
    TM2[TaskManager B<br/>Task slots / subtasks] -. executes .-> W
    JM -. writes checkpoint .-> CP[(Checkpoint storage)]
```

Main components:

- **JobManager** handles job coordination, execution scheduling, recovery, and checkpoint coordination; exact structure varies by deployment mode.
- **TaskManager** executes subtasks. A **Task slot** is a resource allocation mechanism for sharing work on a TaskManager; one slot does not necessarily map 1:1 to a single CPU core or thread.
- **Parallelism** defines the concurrency of an operator/job within resource limits. When using `keyBy`, events with the same key route to the same logical partition for per-key state management.
- **Operator chaining** can fuse multiple operators into one task to reduce exchange overhead, whereas partition/shuffle boundaries transfer data between subtasks.
- **Checkpoints** periodically capture consistent state for recovery; **savepoints** are managed state snapshots for operations like stopping, upgrading, or migrating jobs under proper procedures.

### Implications for Streaming Pipelines

As data continues arriving, a Flink job keeps operators running long-term. A record can flow through processing steps as soon as it arrives rather than waiting for an entire input set to be batched.

For key-based or windowed aggregations, Flink maintains **keyed state** and uses watermarks/timers to decide when an event-time result can be emitted. Maintaining continuous state enables complex problems, but adds responsibility for state size management, checkpoints, TTLs, and late-event handling.

**Backpressure** arises when downstream operators process slower than incoming data rates. This pressure can propagate upstream; monitor task busyness, throughput, checkpoint latency, and source backlog. Backpressure throttles flow during processing, but does not replace broker/queue capacity planning and data retention policies.

## 4. Spark Execution Architecture: Driver, Executor, DAG, Stages, and Tasks

Spark splits work into distributed computations. For batch SQL/DataFrames, an action such as writing data triggers query planning; Spark divides work into **jobs**, **stages** separated by data exchange boundaries (*shuffles*), and **tasks** operating on data partitions.

```mermaid
flowchart TD
    APP[Spark application] --> D[Driver<br/>SparkSession / query plan]
    D --> C[Cluster manager<br/>Standalone / YARN / Kubernetes]
    C --> E1[Executor A<br/>Tasks / cache]
    C --> E2[Executor B<br/>Tasks / cache]
    IN[(Files / Table / Kafka)] --> E1
    IN --> E2
    E1 <-->|Shuffle data| E2
    E1 --> OUT[(Files / Tables / Sink)]
    E2 --> OUT
    D -. monitors progress .-> E1
    D -. monitors progress .-> E2
```

Concepts:

- **Driver** holds application logic, builds/coordinates execution plans, and collects status from executors.
- **Cluster manager** allocates resources; Spark supports deployment options such as Standalone, YARN, and Kubernetes.
- **Executor** is a process executing tasks and optionally caching or holding shuffle data.
- **Partition** is the chunk of data processed by one task in a stage; partition count affects parallelism and per-task workload size.
- **Shuffle** redistributes data across nodes for operations like `groupBy` or key joins; typically expensive in CPU, network, memory, and I/O.

In default **Structured Streaming**, Spark runs a continuous query by processing new data in **consecutive micro-batches**. Table-like plans apply to each batch of arriving data, integrating state and checkpoints for stateful queries.

Some Spark versions offer alternative streaming execution modes with specific feature scopes; never assume all operators, connectors, and guarantees behave identically to micro-batch. In production, verify the exact Spark version and supported execution mode.

### Why Does Spark Commonly Fit Large ETL and SQL?

Spark SQL/DataFrames express reads, filters, normalizations, joins, aggregations, and writes as optimizable plans. For many SQL operations on bounded datasets, the system leverages statistics, query optimization, partition management, AQE where applicable, and columnar formats like Parquet.

This does not mean Flink cannot run batch jobs. Flink also offers batch execution and Table/SQL, so compare based on workload, connectors, version-specific optimizations, infrastructure operations, and team skills.

## 5. One Problem, Two Pipeline Organizations

Suppose a system receives:

- Order events from Kafka with `orderId`, `customerId`, `eventTime`, and `amount`.
- A customer table for data enrichment.
- A requirement to aggregate total amounts per customer in 5-minute windows.
- Plus an end-of-day job to reconcile written data.

### Approach with Flink

```mermaid
flowchart LR
    K[(Kafka orders)] --> R[Stream read]
    R --> V[Normalize / validate]
    V --> T[Timestamp / Watermark]
    T --> J[Join / Enrichment]
    J --> G[Keyed window / aggregate]
    G --> S[(Output sink)]
    CP[(Checkpoint state + offsets)] -. recovers .-> G
```

A Flink job can run continuously, applying event-time semantics and managing keyed state across windows. If sources/sinks meet required conditions, checkpoints restore progress and state after failures. The end-of-day job can be a separate batch job, or another system can read outputs for reconciliation.

### Approach with Spark

```mermaid
flowchart LR
    K[(Kafka orders)] --> SS[Structured Streaming]
    SS --> MB[Micro-batch / State store]
    MB --> OUT[(Lakehouse / DB)]
    OUT --> B[End-of-day Spark SQL batch]
    B --> A[Join / Aggregate / Reconcile]
    A --> REP[(Reconciliation report)]
    C[(Query checkpoint)] -. recovers .-> MB
```

Structured Streaming can process events in micro-batches and write to target tables; batch Spark SQL later reads stored data to join, aggregate, and reconcile. If streaming requires state, Spark uses state stores and watermarks according to supported operators.

**These two diagrams are illustrative options**, not rigid mandates. In practice, both Flink and Spark can combine batch and streaming. Decisions hinge mainly on SLAs, state costs, data consumption patterns, connectors, and existing infrastructure.

## 6. Event Time, Watermarks, and Data Windows

Distributed systems do not necessarily receive events in the chronological order they occurred. An event generated at 10:01 may arrive after a 10:04 event due to network or producer delays.

- **Event time:** when the event occurred according to the data timestamp field.
- **Processing time:** when the system executes processing for the event.
- **Watermark:** signal of event-time progress allowing the engine to estimate when windowed state can be finalized/released.

Example 10:00–10:05 amount window:

```text
Event A: eventTime=10:01, received at 10:01
Event B: eventTime=10:04, received at 10:04
Event C: eventTime=10:02, received at 10:07 (arrives late)

Event-time window: [10:00, 10:05)
Once sufficient watermark progress arrives, the system can emit results.
Handling C depends on the late-event acceptance policy.
```

### How Does Flink Handle It?

With DataStream, developers typically assign timestamps/watermarks, partition by key, and use stateful windows/operators. Flink supports timers, keyed state, and late-event mechanisms; specifics such as allowed lateness and side outputs depend on the exact API/window.

Architecturally, consider **key cardinality**, watermark strategies for idle partitions, state bounds, and cleanup timing. Without advancing watermarks, event-time windows may fail to emit timely results or retain state indefinitely.

### How Does Spark Handle It?

Structured Streaming provides `withWatermark` paired with supported aggregations/joins, letting the engine bound late data and manage state. Output modes like append/update/complete have distinct semantics and operator support scopes.

**A watermark is not an alarm clock guaranteeing every late event under the threshold is accepted or every event past the threshold is dropped at an exact instant.** How watermarks advance, multiple input streams, output modes, and trigger timing all affect outcomes. Test with out-of-order data in a realistic environment.

## 7. State, Checkpoints, and Failure Recovery

A stateless pipeline might only map/filter individual records. However, grouping by user, windowing, deduplication, or stream-stream joins typically require **state** to remember prior events.

| Topic | Flink | Spark Structured Streaming |
| --- | --- | --- |
| State | Managed keyed/operator state; specialized state types and timers via API. | State store for stateful streaming operators; storage mechanism and format depend on version/config. |
| Progress persistence | Consistent checkpoints of job state; can tie source positions and sink progress. | Query checkpoint containing recovery info such as offsets, metadata, commits, and operator state. |
| Recovery | Restore state from suitable checkpoint/savepoint and resume from replayable source. | Restart query from compatible checkpoint and suitable data source. |
| Upgrades/changes | Savepoints and state/operator ID/schema compatibility must be managed. | Changing state schemas, query plans, output modes, or sources/sinks can invalidate checkpoints. |
| Oversized state | Checkpoint pressure, memory/disk usage, state backend, and recovery time. | State store pressure, shuffles, micro-batch duration, and checkpoint size. |

### Checkpoints Differ from Business Commits

A successful checkpoint means the engine recorded consistent state **under its own contract**. It does not automatically turn an external API call or an arbitrary file write into an atomic transaction.

For instance, a pipeline writing records to a payment system:

1. Sends write request; target system receives and commits.
2. Network fails before the engine confirms success.
3. Engine recovers and may resend the same record.

If the sink lacks compatible transactional guarantees or idempotent operations, **duplicate writes** can occur. Therefore, end-to-end guarantees depend simultaneously on:

- Replayable sources with accurate position saving/recovery.
- Engine state and checkpoints.
- Sinks with compatible semantics such as transactional writes, deduplication, or idempotency keys.
- External side-effect behavior, retries, and reconciliation requirements.

Both Flink and Spark provide reliability mechanisms, but never claim **exactly-once across arbitrary destinations** without verifying connectors and deployment conditions.

## 8. Join Problems and State Retention Costs

Common join patterns in data processing:

| Join Type | Example | What to Control |
| --- | --- | --- |
| Batch–batch | Join yesterday's sales and customer tables. | Shuffles, key skew, partitions, table sizes, join strategy. |
| Stream–static | Order events joined with product catalog table. | How lookup table refreshes, caching, and version consistency. |
| Stream–stream | Pair order events with later payment events. | Join time bounds, watermarks, late events, state volume, and TTL. |
| Temporal / versioned lookup | Join event with customer state valid at business event time. | Version history access and connector/API semantics. |

For batch–batch, Spark SQL and Flink Table/SQL can both execute distributed joins. Measure I/O, shuffles, and memory rather than relying on framework reputation.

For stream–stream, both must retain records that might still match in the future. Without time conditions or state cleanup policies, retained state can grow unboundedly. Flink offers rich state/timer primitives; Structured Streaming offers stateful joins with corresponding watermark bounds and restrictions. **Never assume identical SQL join syntax carries identical semantics, state behavior, and recovery across both systems.**

### Skew and Key Partitioning

If 90% of events share the same `customerId`, one logical partition can become a bottleneck regardless of whether Flink or Spark is used. Adding executors/tasks does not automatically split work tied to a single hot key. Design pre-aggregation, salting where valid, alternative partition keys, or state architecture adjustments.

## 9. Java Examples: Illustrating Programming Style Differences

To see programming differences, consider reading a list of transactions, filtering negative values, and normalizing customer names. These two examples emphasize **bounded batch** scope, not benchmarking.

### 9.1. Flink DataStream on a Bounded Dataset

Example using the DataStream API in batch mode for a finite source. Minimal code requiring Flink dependencies matching your target version:

```java
import java.util.Locale;

import org.apache.flink.api.common.RuntimeExecutionMode;
import org.apache.flink.streaming.api.datastream.DataStream;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;

public class FlinkBoundedExample {
    public static void main(String[] args) throws Exception {
        StreamExecutionEnvironment env =
                StreamExecutionEnvironment.getExecutionEnvironment();

        env.setRuntimeMode(RuntimeExecutionMode.BATCH);

        DataStream<String> rows = env.fromElements(
                "  Ha Noi  ", "  Hue  ", "  Da Nang  ");

        rows.map(value -> value.trim().toUpperCase(Locale.ROOT))
                .filter(value -> !value.isBlank())
                .print();

        env.execute("flink-bounded-normalization");
    }
}
```

This example uses `fromElements`, not a file/Kafka connector, and configures no keyed state. The goal is to demonstrate **Flink can also run bounded sources and finish Jobs**. When scaling to large data, select proper sources/sinks and configure parallelism, checkpoints, and state storage.

### 9.2. Spark DataFrame Batch

The Spark Java API expresses structured data transformations as plans:

```java
import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

public class SparkBatchExample {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
                .appName("spark-batch-sales")
                .getOrCreate();

        try {
            Dataset<Row> sales = spark.read()
                    .option("header", "true")
                    .option("inferSchema", "true")
                    .csv("/data/sales.csv");

            Dataset<Row> totals = sales
                    .filter(col("amount").geq(0))
                    .groupBy("region")
                    .agg(sum("amount").alias("total_amount"));

            totals.write()
                    .mode("overwrite")
                    .parquet("/data/output/sales-by-region");
        } finally {
            spark.stop();
        }
    }
}
```

Data is assumed to have `amount` and `region` columns; in real pipelines, declare schemas explicitly instead of relying long-term on `inferSchema`, and define malformed-row handling and output verification. Spark creates SQL/DataFrame plans, distributes tasks, and executes grouping automatically without requiring developers to build an `ExecutorService` per record.

### 9.3. Structured Streaming Query Sketch

Given Kafka events decoded into a DataFrame with timestamp `eventTime`, `customerId`, and `amount`, a Java query can be structured as:

```java
// Assumes "events" is a streaming Dataset<Row> with an appropriate schema.
Dataset<Row> totals = events
        .withWatermark("eventTime", "10 minutes")
        .groupBy(
                org.apache.spark.sql.functions.window(
                        col("eventTime"), "5 minutes"),
                col("customerId"))
        .agg(sum("amount").alias("total_amount"));

StreamingQuery query = totals.writeStream()
        .outputMode("append")
        .format("parquet")
        .option("path", "/data/window-totals")
        .option("checkpointLocation", "/checkpoints/window-totals")
        .start();

query.awaitTermination();
```

This is an **illustrative snippet** inside a Spark Structured Streaming app that already defines `events`, imports, and query shutdown handling, not a standalone program. `append` mode for watermarked aggregations emits results once a window is considered finalized by query semantics; actual latency depends on watermarks, triggers, data rate, and state. Use durable checkpoint storage and never blindly reuse checkpoint paths across incompatible query structures.

In Flink, a similar problem can be built using timestamps/watermarks, `keyBy`, windows, and state; the architectural difference lies in how operators retain and flow state within a continuous job. Both require explicit late-event handling and safe output writes.

## 10. Performance, Latency, Resources, and Scalability

There is no fixed specification table claiming "Flink is N times faster than Spark". Comparisons require **the same workload** and proper measurements.

| Measurement Criterion | How to Measure | Why Needed |
| --- | --- | --- |
| End-to-end latency | Source timestamp → readable output at sink, p50/p95/p99 stats. | Distinguishes near-real-time processing from periodic batching. |
| Throughput | Records/second or bytes/second at input and output. | Determines ability to keep pace with sources. |
| Backlog / input lag | Kafka read lag or queued data volume. | Detects downstream falling behind. |
| Checkpoint duration | Time to snapshot/persist state and failure frequency. | Assesses recovery cost and stateful pipeline health. |
| State size | Bytes, active key count, state growth rate. | Predicts resource needs and restart duration. |
| CPU / memory / disk / network | Resource load, spill, shuffle, GC. | Locates bottlenecks and optimizes cost. |
| Correctness | Received, filtered, written, late, duplicate counts, and reconciliation totals. | Prevents trading accuracy for raw throughput. |
| Recovery time | Duration from worker failure until outputs stabilize again. | Evaluates operational resilience after outages. |

When benchmarking, hold schemas, data sizes, key distributions, join definitions, watermark/late-data policies, cluster resources, and sink types constant. If one pipeline includes checkpoints and strict validation while the other omits them, latency comparisons are no longer fair.

### Load Throttling and Operational Cost

- **Flink:** monitor operator backpressure, read/write sources, parallelism, checkpoints, and state backends. When a sink slows down, the continuous pipeline can experience backpressure.
- **Spark:** monitor micro-batch duration, input rows, scheduling delay, state operators, shuffles, and storage. If each micro-batch processes slower than new arrivals, backlog grows.
- **Both:** DB/API connection limits, small-file counts, record sizes, partition skew, and sink scalability are frequently the true real-world bottlenecks.

## 11. Deployment, Operations, and Upgrades

Both Flink and Spark run on cluster managers such as Kubernetes or similar infrastructure, but **job lifecycle models** must match workload nature:

| Operation | Long-Running Flink Streaming Job | Spark Batch / Structured Streaming |
| --- | --- | --- |
| Start | Deploy pipeline with source, sink, checkpoint, and state configuration. | Submit batch job or launch streaming query from application. |
| End | Bounded jobs finish; streaming jobs normally run until stopped. | Batch finishes; Structured Streaming queries run continuously until stopped. |
| Monitoring | Job status, operator metrics, backpressure, checkpoints/savepoints. | Driver/executor metrics, stages/tasks, StreamingQueryProgress, query checkpoints. |
| Code updates | Manage state schemas, operator IDs/UIDs, restore from savepoints when appropriate. | Manage Structured Streaming checkpoint and state schema compatibility; batch jobs redeploy easily due to bounded runs. |
| Recovery | Restart strategies and suitable checkpoints; replayable sources/sinks. | Task retries, app retries; Structured Streaming recovers from compatible checkpoints. |
| Resource management | Parallelism, slots, memory/state backends, checkpoint storage. | Executor counts/cores/memory, partitions, shuffles, state stores, storage. |

Separate **job restartability** from **post-restart data correctness**. For example, a job that recovers to RUNNING status may still require reconciliation if a sink wrote duplicates outside a transaction.

Major version upgrades require reviewing framework, connector, serializer, state, and checkpoint release notes. There is no guarantee any arbitrary old checkpoint/savepoint can be opened by a newer version.

## 12. How to Choose Flink or Spark for a Specific Requirement

Before selecting a tool, document the business questions:

1. **Are data sources bounded or continuous?** End-of-day files, table snapshots, or unbounded event streams?
2. **What latency is required?** Results needed in seconds, minutes, or ready by the next morning?
3. **Is there complex keyed state and event time?** Two-stream joins, timers, deduplication, late events, watermarks, or long windows?
4. **What infrastructure does the team already run?** Lakehouse, Spark SQL, Flink, Kafka, connectors, orchestration, observability?
5. **What do sources/sinks guarantee?** Replay, checkpoints, transactions, idempotency, retries, rate limits?
6. **Is data skewed?** Do a few hot keys dominate traffic?
7. **What are operational and verification needs?** SLAs, alerting, recovery testing, and result accuracy reporting?

### Suggested Decision Table

| Scenario | Priority PoC Direction | Reason |
| --- | --- | --- |
| End-of-day ETL/SQL over large datasets, data lake already uses Spark | **Spark batch** | Leverages Spark SQL, data lake ecosystem, and existing batch workflows. |
| Continuous event stream with complex state, event time, and low latency requirements | **Flink streaming** | Stateful streaming model and continuous operators often fit granular design/control well. |
| Moderate streaming aggregations; organization already operates Spark well | **Spark Structured Streaming** | Leverages DataFrame/SQL and Spark monitoring; validate latency/state against SLAs. |
| Bounded jobs needing shared Table/SQL expressions with Flink streaming | **Flink bounded/batch** | Reuses Flink engine and skills if connectors/features fit. |
| Small data processing inside a single Java app | **Java Collections/Stream API** | Easier to maintain without distributed compute overhead. |
| Problem needing both real-time streaming and heavy batch ETL | **Possible Flink + Spark combo** | One engine handles events, the other batch/analytics; manage schemas, lineage, and integration cost. |

These recommendations are **starting points for a proof of concept**, not absolute rules. If real-world requirements diverge from assumptions, choices can flip.

### What Should a Proof of Concept Prove?

Test with **the same data sample and the same business rules**:

- Filter invalid records, normalize fields, join enrichment data, and compute windowed totals.
- Inject out-of-order, late, and duplicate events, source disconnects, and slow sinks.
- Crash a worker mid-run, restart, and measure duplicated or lost records.
- Monitor latency, throughput, state size, backlog, and infrastructure cost.
- Reconcile output against reference results from a small verifiable batch.

After testing, record p95/p99 latency, throughput, recovery time, connector caveats, and data quality. This provides far more reliable evidence than generic performance claims.

## 13. Common Misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Spark only does batch." | **False.** | Spark Structured Streaming processes continuous sources, defaulting to micro-batch. |
| "Flink is only for streaming." | **False.** | Flink supports bounded/batch execution and Table/SQL. |
| "Micro-batch is not streaming." | **Inaccurate.** | It is a streaming execution model with distinct trade-offs in latency and scheduling. |
| "With watermarks, events cannot be lost or late." | **False.** | Watermarks track event-time progress; late-event semantics depend on operators and policies. |
| "Checkpoints guarantee exactly-once on every sink." | **False.** | Sources, connectors, replayability, commits, and idempotency determine end-to-end guarantees. |
| "Adding executors/tasks speeds up every join." | **False.** | Skew, shuffles, source/sink bottlenecks, state, and resources limit scalability. |
| "One SQL query yields identical results on every streaming engine." | **Cannot be assumed.** | Join support, windows, state, late-event handling, and output modes differ. |
| "Choosing a framework gives result verification." | **False.** | Business rules, quality checks, reconciliation, and custom error handling remain required. |

## 14. Practice Questions

**Scenario A.** An enterprise ingests invoice data once nightly, joins with a product catalog, and writes Parquet to a data lake. The team already runs Spark SQL. Which tool is a sensible initial choice?

**Hint:** Spark batch is practical to try first given its fit for bounded SQL/ETL and existing infrastructure — not because Flink cannot run batch.

**Scenario B.** A system receives continuous click events, wants to detect anomalous user sequences within seconds, and needs state recovery on restart. Which capabilities should be examined closely?

**Hint:** Compare stateful processing, event-time/timers, latency, checkpoints, and long-term operations. Flink is a strong candidate to test; Structured Streaming should also be evaluated against actual APIs and SLAs.

**Scenario C.** Both Flink and Spark read the same Kafka event. An external payment system received two update requests when the job restarted. Is this definitely an engine checkpoint bug?

**Hint:** Not necessarily. Inspect the connector, sink commit operations, and idempotency. Non-transactional external side effects can repeat even when the engine restores its own state accurately.

**Scenario D.** A stream-stream join holds ever-growing state because no maximum wait window was specified. Is adding RAM a fundamental fix?

**Hint:** No. Define join/event-time bounds, watermarks, or business TTLs, limit state retention, and reconcile late records. Adding RAM merely delays resource exhaustion.

**Remember:** Both Flink and Spark are distributed data processing engines, yet **Flink places stateful stream processing at the architectural core**, while **Spark excels at distributed batch/SQL computation and extends into Structured Streaming**. Tool selection must rely on bounded/unbounded nature, latency SLAs, state, connectors, recoverability, operational cost, and result correctness. For DATA_PROCESSING, Java Collections/Stream API remain foundational for understanding transformations; Flink or Spark supply the mechanisms to run them over distributed architectures and manage execution lifecycles.

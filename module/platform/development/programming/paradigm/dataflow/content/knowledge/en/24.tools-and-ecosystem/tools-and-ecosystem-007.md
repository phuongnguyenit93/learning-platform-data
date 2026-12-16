# Apache Spark: Dependency Graphs and Distributed Execution Plans

## Learning Objectives

After this lesson, learners can:

- Explain how Apache Spark represents dependencies in RDD lineage.
- Distinguish narrow dependencies from wide dependencies, and identify shuffle boundaries.
- Describe the relationships between jobs, stages, tasks, partitions, driver, and executors.
- Explain the roles of the DAG Scheduler and TaskScheduler in distributed execution.
- Distinguish RDD lineage from DataFrame/SQL logical plans and physical plans.
- Describe how Catalyst analyzes, optimizes, and selects physical operators.
- Understand how Adaptive Query Execution (AQE) adjusts plans using runtime statistics.
- Analyze the impact of partitioning, shuffling, data skew, join strategies, and caching.
- Use the Java RDD API and DataFrame API to inspect execution plans.
- Read the Spark UI and explain plans to identify pipeline bottlenecks.

In **Dataflow Programming**, work is described as nodes and dependencies between them. Apache Spark applies this perspective to build distributed data processing plans: data is divided into partitions, transformations create dependencies, and the runtime schedules tasks across executors. Spark can optimize and execute pipelines stage by stage, while recovering partial work via lineage or intermediate storage mechanisms.

When using Spark, distinguish between two planning layers. With the RDD API, Spark tracks lineage and dependencies between RDDs. With the DataFrame/SQL API, Spark constructs a logical plan, optimizes it using Catalyst, and chooses a physical plan. Both ultimately execute distributedly via jobs, stages, and tasks, though their representation and optimization differ.

The core insight is that **the graph describes data relationships; the scheduler divides work into stages/tasks and distributes them to executors**. A single line of Java code does not map directly to one task or one thread. Partition counts, dependencies, shuffles, physical operators, and cluster resources determine the actual execution shape.

## 1. Spark in Distributed Processing Architecture

A Spark application typically comprises the following components:

- **Driver:** runs the control program, creates `SparkSession`/`SparkContext`, builds plans, and coordinates jobs.
- **Cluster manager:** allocates resources to the application, such as Standalone, YARN, or Kubernetes; local mode uses local processes according to configuration.
- **Executor:** a worker process that runs tasks, holds cached/shuffle data, and reports status to the driver.
- **Task:** the unit of work sent to an executor, typically processing one partition of a stage.
- **Partition:** a logical chunk of data processed by one task in a stage.

```mermaid
flowchart TD
    APP["Driver application"] --> DAG["DAG Scheduler"]
    DAG --> TASK["Task Scheduler"]
    TASK --> CLUSTER["Cluster manager"]
    CLUSTER --> E1["Executor 1"]
    CLUSTER --> E2["Executor 2"]
    E1 --> T1["Tasks / partitions"]
    E2 --> T2["Tasks / partitions"]
    T1 --> SHUFFLE["Shuffle data"]
    T2 --> SHUFFLE
    SHUFFLE --> NEXT["Downstream stage"]
```

The driver analyzes transformations and creates jobs when an action is encountered. The DAG Scheduler splits a job into stages based on dependencies, especially shuffle boundaries. `TaskScheduler` distributes tasks to executors based on resources and locality policies. Executors run tasks and exchange data with other executors when shuffling is needed.

### 1.1. The Driver Does Not Process All Data

The driver coordinates execution and holds necessary metadata. Large datasets are normally read, transformed, and written on executors. Calling `collect()` pulls all results back to the driver; do this only for small results because the driver has its own memory limit.

### 1.2. Executors Are Processes; Tasks Are Units of Work

An executor process can run multiple tasks concurrently depending on allocated cores and configuration. A task is not synonymous with an executor or a long-lived thread. Tasks are scheduled to process specific partitions.

### 1.3. Cluster Manager vs. Spark Scheduler

The cluster manager allocates executor resources to the application. The Spark scheduler decides which tasks run on allocated executors. The two layers play distinct roles: the cluster manager provisions process resources; Spark distributes work inside the application.

## 2. RDD Lineage and Dependency Graphs

RDD (Resilient Distributed Dataset) is an immutable distributed data abstraction under the transformation model. An RDD is split into partitions and can be created from a data source or another RDD.

Each transformation such as `map`, `filter`, `flatMap`, `union`, or `reduceByKey` produces a new RDD and records dependencies on upstream RDDs. Spark uses lineage to know how to recompute partitions when needed.

Example:

```mermaid
flowchart LR
    A["Source RDD"] --> B["map"]
    B --> C["filter"]
    C --> D["mapToPair"]
    D --> E["reduceByKey"]
    E --> F["collect / save"]
```

Lineage expresses a logical dependency chain. It does not mean every transformation spawns a separate process or task. Spark can pipeline narrow transformations within the same stage.

### 2.1. Transformations Are Lazy

Transformations such as `map`, `filter`, and `reduceByKey` do not necessarily execute when called. They construct the plan/lineage. Actions such as `count`, `collect`, `saveAsTextFile`, or `write` trigger Spark to compute results.

Lazy evaluation lets Spark inspect the full chain of operations before execution and optimize or pipeline transformations.

### 2.2. Actions Trigger Jobs

An action requesting results from an RDD initiates a job. Each action can launch a separate job, even when sharing an RDD lineage. If multiple actions reuse an expensive intermediate result, `persist`/`cache` avoids recomputation after the first materialization.

### 2.3. Lineage and Fault Recovery

RDD lineage describes how to recompute data. If a partition is lost, Spark can recompute that partition from upstream dependencies rather than rerunning the entire application from scratch. This relies on the data source and upstream dependencies remaining available.

Lineage does not replace checkpointing or durable storage in all cases. For very long lineages or hard-to-replay sources, checkpointing can truncate lineage and persist a durable snapshot per configuration.

## 3. Narrow Dependencies vs. Wide Dependencies

A key concept in RDD graphs is the dependency pattern between upstream and downstream partitions.

### 3.1. Narrow Dependency

A narrow dependency occurs when each downstream partition depends on a small, deterministic number of upstream partitions. Examples:

- `map`: each output partition depends on the corresponding input partition.
- `filter`: each output partition is derived from the corresponding input partition.
- `mapPartitions`: processes each partition independently.

Spark can pipeline multiple narrow transformations in the same stage because no global data exchange across partitions is required.

```mermaid
flowchart LR
    P1["Parent P1"] --> C1["Child C1"]
    P2["Parent P2"] --> C2["Child C2"]
    P3["Parent P3"] --> C3["Child C3"]
```

### 3.2. Wide Dependency

A wide dependency occurs when a downstream partition may require data from multiple upstream partitions. Transformations such as `reduceByKey`, `groupByKey`, `repartition`, and certain joins typically introduce shuffle dependencies.

```mermaid
flowchart LR
    P1["Parent P1"] --> C1["Child C1"]
    P1 --> C2["Child C2"]
    P2["Parent P2"] --> C1
    P2 --> C2
    P3["Parent P3"] --> C1
    P3 --> C2
```

Downstream partitions require redistributed data from multiple upstream partitions. Spark must write and fetch shuffle data via local disk/network depending on paths and configuration.

### 3.3. Shuffling Is an Expensive Boundary

Shuffling may involve:

- Serializing records.
- Partitioning records by partitioner/key.
- Writing shuffle output to local storage.
- Fetching blocks from other executors.
- Deserializing, sorting, or aggregating on the reduce side.
- Spilling to disk when memory is insufficient.

Shuffling typically creates a stage boundary in RDD execution. It incurs network, disk, CPU, and memory overhead; excessive shuffling can significantly slow down jobs.

### 3.4. Not All Joins Are Identical

An RDD join may require shuffling both sides if partitioning does not align. If one side is small enough to broadcast, a different join strategy can avoid a large shuffle. In DataFrame/SQL, Catalyst may select broadcast hash join or sort-merge join based on statistics, configuration, and execution feasibility.

Never draw conclusions solely from an operation's name. Inspect partitioners, the physical plan, and the Spark UI.

## 4. From Lineage to Jobs, Stages, and Tasks

Spark translates the logical graph into execution units:

| Unit | Meaning |
| --- | --- |
| Job | Work initiated by an action |
| Stage | A group of tasks that can run without waiting on an upstream shuffle dependency |
| Task | A single execution of a stage over one partition |
| Partition | The slice of data processed by a task |

```mermaid
flowchart TD
    ACTION["Action: save / collect"] --> JOB["Job"]
    JOB --> STAGE1["Stage 1"]
    STAGE1 --> TASKS1["Tasks for input partitions"]
    TASKS1 --> SHUFFLE["Shuffle boundary"]
    SHUFFLE --> STAGE2["Stage 2"]
    STAGE2 --> TASKS2["Tasks for reduce partitions"]
    TASKS2 --> OUTPUT["Output"]
```

### 4.1. DAG Scheduler

The DAG Scheduler analyzes job dependencies and splits them into stages. For RDDs, shuffle dependencies are the primary boundary requiring downstream stages to wait for upstream shuffle outputs.

The scheduler also tracks stage status, handles task/stage failures, and reschedules work as needed when possible.

### 4.2. TaskScheduler

`TaskScheduler` receives a stage's task set and distributes tasks to executors. It considers resources, data locality, and executor health. Tasks wait if the cluster lacks slots or executors are busy.

### 4.3. Tasks Typically Map to Partitions

In a typical stage, Spark creates tasks for the partitions to process. If a stage has 200 partitions, it may launch roughly 200 tasks for that stage; concurrent task execution is bounded by available resource slots.

### 4.4. Stage Count Does Not Equal Transformation Count

Multiple narrow transformations can be pipelined into a single stage. One shuffle-inducing transformation creates a stage boundary. Therefore, you cannot count `map`/`filter` calls in code to infer the number of stages.

### 4.5. Retries and Speculative Execution

Failed tasks can be retried according to Spark policy. Under certain configurations/workloads, speculative execution launches duplicate attempts of slow tasks to reduce tail latency. Consequently, task code must not perform uncoordinated or non-idempotent external side effects.

## 5. Java RDD API: Observing Narrow and Wide Dependencies

The example below builds an RDD, applies narrow transformations, and uses `reduceByKey` to aggregate by key:

```java
import java.util.Arrays;
import java.util.List;

import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaPairRDD;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;
import scala.Tuple2;

public class RddDependencyDemo {
    public static void main(String[] args) {
        SparkConf conf = new SparkConf()
            .setAppName("RddDependencyDemo")
            .setMaster("local[*]");

        JavaSparkContext sc = new JavaSparkContext(conf);
        try {
            JavaRDD<Integer> source = sc.parallelize(
                Arrays.asList(1, 2, 3, 4, 5, 6, 7, 8),
                4
            );

            JavaRDD<Integer> doubled =
                source.map(value -> value * 2);

            JavaRDD<Integer> filtered =
                doubled.filter(value -> value >= 8);

            JavaPairRDD<Integer, Integer> keyed =
                filtered.mapToPair(value ->
                    new Tuple2<>(value % 3, value)
                );

            // reduceByKey generally introduces a shuffle dependency.
            JavaPairRDD<Integer, Integer> totals =
                keyed.reduceByKey(Integer::sum);

            List<Tuple2<Integer, Integer>> result = totals.collect();
            result.forEach(System.out::println);
        } finally {
            sc.close();
        }
    }
}
```

Run the example in an environment with the Spark Java API and corresponding dependencies:

```bash
spark-submit --class RddDependencyDemo --master local[*] application.jar
```

The `collect` result is a small list of per-key sums; element ordering is not guaranteed without explicit sorting.

### 5.1. Reading the Example's Graph

- `parallelize` creates a source RDD with four partitions.
- `map` and `filter` are narrow transformations.
- `mapToPair` also processes each corresponding partition independently.
- `reduceByKey` groups values sharing the same key; it generally introduces a shuffle dependency.
- `collect` is an action that triggers the job and pulls results back to the driver.

### 5.2. Why Must collect Be Used Cautiously?

`collect()` pulls the entire dataset back to the driver. With large datasets, the driver can run out of heap space or trigger heavy network transfers. In production pipelines, write to distributed storage or use appropriate actions/aggregations rather than collecting everything.

## 6. DataFrame and Spark SQL: From Logical Plan to Physical Plan

A DataFrame is `Dataset<Row>` in Java. Instead of specifying low-level RDD operations, users declare operations over schemas and columns. Spark can analyze expressions and optimize the plan.

High-level pipeline:

1. Parse the query or build DataFrame expressions.
2. Analyze and resolve tables, columns, and types.
3. Produce the analyzed logical plan.
4. Catalyst applies optimization rules to produce the optimized logical plan.
5. The planner selects a physical plan.
6. The runtime executes physical operators over partitioned data.

```mermaid
flowchart TD
    CODE["DataFrame / SQL code"] --> PARSE["Parsed logical plan"]
    PARSE --> ANALYZE["Analysis and resolution"]
    ANALYZE --> OPT["Catalyst optimization"]
    OPT --> PHYS["Physical plan selection"]
    PHYS --> AQE["Adaptive optimization at runtime"]
    AQE --> EXEC["Stages and tasks on executors"]
```

### 6.1. Logical Plan

The logical plan describes the query's meaning: which sources to read, which filters to apply, which columns to select, and how to group/join. It does not yet prescribe specific physical algorithms.

### 6.2. Catalyst Optimization

Catalyst can apply optimizations such as:

- Predicate pushdown: pushing filters closer to data sources when supported by connectors.
- Projection pruning: reading only required columns.
- Constant folding: pre-evaluating constant expressions.
- Expression simplification: reducing equivalent expressions.
- Reordering or selecting join strategies when sufficient statistics and conditions exist.

Optimization capabilities depend on the data source, schema, statistics, expressions, and Spark version.

### 6.3. Physical Plan

The physical plan chooses execution operators, such as:

- File scan or data source scan.
- `Filter`, `Project`.
- `HashAggregate` or `SortAggregate`.
- `BroadcastHashJoin` or `SortMergeJoin`.
- `Exchange` to redistribute partitions.
- `Sort` to order data.

The physical plan shows which operators Spark intends to execute. Certain decisions may still change at runtime once more statistics are collected.

### 6.4. explain()

You can inspect plans using:

```java
Dataset<Row> result = orders
    .filter(col("status").equalTo("PAID"))
    .groupBy("region")
    .agg(sum("amount").alias("total_amount"));

result.explain(true);
```

`explain(true)` prints the extended plan, covering logical and physical stages depending on the Spark version. When analyzing, look for:

- Are filters pushed down?
- Are unnecessary columns being read?
- Are there `Exchange`/shuffle nodes?
- Which join strategy was chosen?
- Are there expensive sorts or aggregations?
- Are there signs of partition skew?

Do not treat `explain` output as an absolute promise of runtime task counts; AQE and runtime conditions can alter the plan.

## 7. Adaptive Query Execution

Adaptive Query Execution (AQE) enables Spark to adjust certain physical plan decisions using runtime statistics, typically after part of a shuffle stage finishes.

Common capabilities include:

- Coalescing shuffle partitions to avoid too many tiny partitions.
- Handling skewed join partitions by splitting skewed partitions.
- Switching certain join strategies when runtime statistics reveal a better alternative.

### 7.1. Why Is AQE Needed?

Initial plans rely on information available before reading all data. Statistics may be missing or fail to reflect actual distributions. By observing shuffle sizes and partition sizes, Spark can adapt to reduce small-task overhead or mitigate skew.

### 7.2. AQE Is Not Magic

AQE does not eliminate shuffle costs already incurred, does not automatically fix every form of data skew, and does not guarantee every plan runs faster. Effectiveness depends on workload, statistics, configuration, and Spark version.

### 7.3. Verifying the Runtime Plan

When AQE is enabled, the physical plan can show an adaptive plan alongside initial and final states. Cross-check `explain` output, the Spark UI, and event logs after running a job to understand the final executed plan.

## 8. Shuffling, Partitioning, and Data Skew

Shuffling occurs when data must be redistributed across partitions. It is often one of the largest costs in a Spark job.

### 8.1. Partitioning

Partitioning determines which partition holds each record. For key-value data, hash partitioning routes matching keys to the same partition for aggregations and joins.

Too few partitions cause oversized tasks and underutilized parallelism. Too many partitions create numerous tiny tasks, scheduling overhead, and small-file proliferation.

### 8.2. repartition vs. coalesce

- `repartition` typically performs a shuffle to redistribute data and can increase or decrease partition counts.
- `coalesce` typically reduces partition counts by combining partitions without a full shuffle unless explicitly requested.

Do not use `coalesce` to increase partition counts. When you need to increase partitions or rebalance data, choose `repartition` or an appropriate partitioning strategy.

### 8.3. Data Skew

Data skew occurs when a few keys/partitions contain far more data than others. For instance, an `"unknown"` key appearing in 40% of records causes the task handling that hot partition to become a straggler while other tasks finish early.

Mitigations include:

- Handling or filtering special keys separately.
- Salting keys for associative/combinable aggregations.
- Pre-aggregating before shuffling.
- Broadcasting small tables when appropriate.
- Enabling AQE skew join optimization.
- Changing the partition key or data distribution.

Salting cannot be applied blindly to every join or aggregation; it requires a subsequent merge step and semantic verification.

### 8.4. Broadcast Joins

If one side of a join is small enough to send to executors, a broadcast join avoids shuffling the larger dataset. However, the broadcast table must fit in executor memory; broadcasting an overly large table can trigger memory pressure or executor failures.

## 9. Caching, Persistence, and Checkpointing

Spark may recompute lineage when multiple actions reuse an intermediate result. `persist`/`cache` keeps computed data in memory or storage for reuse.

### 9.1. When Should You Cache?

Caching helps when:

- An RDD/DataFrame is reused multiple times.
- Recomputation cost is high.
- The dataset fits within the memory/storage budget.
- The pipeline runs iterative algorithms across multiple passes.

Do not cache just because a DataFrame was created. Caching single-use data increases memory pressure and evicts more useful cached blocks.

### 9.2. Persistence Levels

RDD persistence levels control whether data is stored in memory, memory-and-disk, or disk per API and version. DataFrame caching uses Spark SQL's default storage semantics. Choose storage levels based on dataset size, recomputation cost, and executor resources.

### 9.3. Checkpointing

Checkpointing writes intermediate data durably and truncates long lineages. It helps when lineages grow too deep or recovery costs are high. Checkpointing requires configured storage and incurs materialization/write overhead.

Caching optimizes reuse during a run; checkpointing provides durability and lineage truncation. The two mechanisms are not interchangeable.

## 10. Reading the Spark UI to Understand Execution Graphs

The Spark UI is essential for comparing plans against actual runtime behavior. Key tabs to check:

| Tab | Questions |
| --- | --- |
| Jobs | Which actions triggered jobs, and which jobs are slow? |
| Stages | Which stages have heavy shuffle read/write or task skew? |
| Tasks | Are there abnormally slow tasks, spills, or high GC? |
| SQL | Which physical plan/operators are executing? |
| Storage | Is cached/persisted data materialized and retained? |
| Executors | Which executors lack memory, are busy, or disconnected? |
| Environment | Which runtime configurations are in effect? |

### 10.1. Signs of Expensive Shuffles

- Large shuffle read/write volumes.
- Rising fetch wait times.
- High disk spill.
- Post-shuffle stages with many slow tasks.
- Saturated network throughput.

### 10.2. Signs of Skew

If most tasks finish quickly while a few drag on much longer, inspect input sizes, shuffle reads, spills, and key distributions. Median duration may look normal while p99 task duration spikes.

### 10.3. Signs of Over-Partitioning (Tiny Partitions)

Many very short tasks, high scheduler overhead, and numerous tiny output files indicate partitions are too small. Tune partition counts to data volume and cluster resources.

## 11. Java DataFrame API: Inspecting Logical and Physical Plans

The example below reads order data, filters paid transactions, groups by region, and sums `amount`:

```java
import static org.apache.spark.sql.functions.col;
import static org.apache.spark.sql.functions.sum;

import org.apache.spark.sql.Dataset;
import org.apache.spark.sql.Row;
import org.apache.spark.sql.SparkSession;

public class DataFramePlanDemo {
    public static void main(String[] args) {
        SparkSession spark = SparkSession.builder()
            .appName("DataFramePlanDemo")
            .master("local[*]")
            .getOrCreate();

        try {
            Dataset<Row> orders = spark.read()
                .parquet("data/orders");

            Dataset<Row> regionalTotals = orders
                .filter(col("status").equalTo("PAID"))
                .groupBy("region")
                .agg(sum("amount").alias("total_amount"));

            // Inspect parsed/analyzed/optimized logical and physical plans.
            regionalTotals.explain(true);

            // The write is an action and triggers execution.
            regionalTotals.write()
                .mode("overwrite")
                .parquet("output/regional-totals");
        } finally {
            spark.stop();
        }
    }
}
```

Run in an environment packaged with Spark dependencies:

```bash
spark-submit --class DataFramePlanDemo --master local[*] application.jar
```

### 11.1. Reading the Plan

The filter on `status` can be pushed down to the file scan if the data source supports predicate pushdown. Projection pruning avoids reading unused columns. `groupBy`/aggregation typically requires redistributing data by `region`, so the physical plan will likely include an `Exchange`.

Exact plans depend on file format, schema, statistics, configuration, and Spark version. Always inspect the actual plan.

### 11.2. explain Does Not Run Like an Action

`explain` prints the plan for inspection. Actions such as `write`, `count`, or `collect` actually execute the job. To understand runtime behavior, compare pre-run `explain` output with post-run Spark UI metrics.

## 12. Plan Optimization Principles

1. Reduce data early using pushdown-friendly filters.
2. Select only necessary columns to reduce I/O and shuffle payloads.
3. Reduce data before shuffling via pre-aggregation when semantics allow.
4. Size partition counts to data volume and cluster slots.
5. Check for skew before adding executors.
6. Use broadcast joins when one table is small and memory allows.
7. Cache results reused multiple times—do not cache every stage.
8. Watch spill and executor memory during large aggregations/sorts.
9. Enable AQE when appropriate and verify the final plan.
10. Avoid calling `collect` on large datasets to the driver.
11. Avoid UDFs when built-in SQL/DataFrame expressions can express the logic, as UDFs can restrict optimizer passes.
12. Measure throughput, task duration, shuffles, GC, and p95/p99 rather than relying on a single wall-clock run.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating each transformation as a stage | Misestimating stage count | Inspect dependencies and shuffle boundaries |
| Treating each partition as an executor | Misunderstanding parallelism | Tasks run on executor slots; one executor runs many tasks |
| Assuming transformations execute immediately | Misunderstanding lazy evaluation | Identify which action triggers the job |
| Calling `collect` on large data | Driver runs out of memory | Write distributed output or aggregate first |
| Ignoring shuffles | Unexpected network/disk cost | Watch wide dependencies and `Exchange` |
| Increasing partitions indefinitely | Tiny tasks, scheduler overhead, small files | Measure partition sizes and task durations |
| Reducing partitions too aggressively | Huge tasks, insufficient parallelism | Tune partition count to workload |
| Ignoring data skew | A few straggler tasks drag out the job | Salting, pre-aggregation, AQE, or partition strategies |
| Caching every DataFrame | Memory pressure and evictions | Cache only on reuse and inspect Storage |
| Confusing caching with checkpointing | Deep lineages or missing durability | Choose the mechanism matching the goal |
| Trusting the initial plan as final | Missing AQE/runtime changes | Inspect the final adaptive plan and Spark UI |
| Non-idempotent side effects in tasks | Retries/speculation create duplicates | Idempotent sinks, transactions, or commit protocols |
| Using UDFs for every calculation | Lost optimization opportunities | Prefer built-in expressions whenever possible |

## 14. Workflow for Analyzing a Spark Job

1. **Identify the action:** find which action triggers the job and produces output.
2. **Read lineage or logical plan:** identify sources, transformations, joins, and aggregations.
3. **Locate dependencies:** distinguish narrow from wide; mark shuffles.
4. **Inspect the stage graph:** see which stages wait on upstream shuffle stages.
5. **Check partitions:** partition counts, sizes, and key distributions.
6. **Read the physical plan:** look for `Exchange`, join strategies, scans, sorts, and aggregations.
7. **Check AQE:** inspect adaptive plans and runtime changes.
8. **Open the Spark UI:** compare task durations, shuffles, spills, GC, and executor utilization.
9. **Find skew/stragglers:** inspect p50/p95/p99 and task input sizes.
10. **Propose targeted changes:** pushdowns, projections, partitioning, broadcasts, or pre-aggregations.
11. **Re-benchmark:** keep inputs and semantics identical.
12. **Verify correctness:** check outputs, duplicate/lost records, and retry side effects.

## 15. Practice Exercises

### Exercise 1: Narrow or Wide?

Classify the following transformations in typical usage:

1. `map`.
2. `filter`.
3. `mapPartitions`.
4. `reduceByKey`.
5. `groupByKey`.
6. `repartition`.

### Exercise 2: Stage Boundaries

An RDD graph consists of `source -> map -> filter -> mapToPair -> reduceByKey -> map -> save`.

1. Which transformation typically triggers a shuffle?
2. Why can `map`/`filter` before `reduceByKey` run in the same stage?
3. Which action triggers the job?

### Exercise 3: Jobs, Stages, and Tasks

An action processes an RDD with 80 input partitions and a shuffle into 20 output partitions.

1. Roughly how many tasks can the pre-shuffle stage have?
2. Roughly how many tasks can the post-shuffle stage have?
3. Why might all 100 tasks not run simultaneously?

### Exercise 4: collect

A DataFrame has 200 million rows and the code calls `collect()`.

1. Where is the data sent?
2. What is the main risk?
3. Propose a safer way to write the output.

### Exercise 5: DataFrame Plan

A query reads 30 columns, filters by `status`, selects only `region` and `amount`, and groups by `region`.

1. How can predicate pushdown help?
2. How does projection pruning help?
3. Why might the aggregation insert an `Exchange`?

### Exercise 6: Data Skew

One key accounts for 45% of records in `reduceByKey`; one task runs far slower than all others.

1. What is this a symptom of?
2. List three mitigation strategies.
3. Why might merely adding executors fail to solve it completely?

### Exercise 7: Caching and Checkpointing

A DataFrame is consumed by four actions; its lineage is also deep and expensive to recompute.

1. How can `cache`/`persist` help?
2. What different goal does `checkpoint` serve?
3. Which resources must be evaluated?

### Exercise 8: AQE

An initial plan has many tiny shuffle partitions and a skewed join partition.

1. What can AQE adjust?
2. Why inspect the final plan?
3. Does AQE eliminate all shuffle cost?

### Reference Answers

- **Exercise 1:** `map`, `filter`, and `mapPartitions` are typically narrow; `reduceByKey`, `groupByKey`, and `repartition` are typically wide because they gather/redistribute data across partitions.
- **Exercise 2:** `reduceByKey` typically causes a shuffle. `map`/`filter`/`mapToPair` are narrow and can be pipelined in one stage. `save` is the action that initiates the job.
- **Exercise 3:** The pre-shuffle stage can have around 80 tasks; the post-shuffle stage around 20 tasks matching its partition count. Concurrent task execution depends on executor slots, CPU, and resources.
- **Exercise 4:** `collect` pulls results to the driver. The driver can run out of heap or trigger excessive network transfer. Write distributed output, aggregate first, or collect only a small sample.
- **Exercise 5:** Predicate pushdown reduces rows read from the source if supported by the connector. Projection pruning reduces columns read. Aggregating by `region` requires grouping matching keys, typically needing an `Exchange`/shuffle.
- **Exercise 6:** This is data skew. Options include salting keys and merging, pre-aggregating, handling the hot key separately, broadcasting a small table, or using AQE skew optimization. Adding executors does not automatically split a hot partition while the key/partitioning strategy remains unchanged.
- **Exercise 7:** `cache`/`persist` avoids recomputing results across multiple actions. `checkpoint` writes durable snapshots and truncates lineage. Evaluate executor memory/disk, storage paths, cache eviction, and read/write overhead.
- **Exercise 8:** AQE can coalesce shuffle partitions, split skewed partitions, and switch join strategies using runtime statistics. The final plan reveals actual runtime adjustments. AQE does not remove shuffle costs already paid and does not guarantee every job runs faster.

## Summary

Apache Spark expresses distributed processing through dependency graphs. For RDDs, lineage links RDDs together; narrow dependencies can generally be pipelined in the same stage, while wide dependencies generally require shuffles and introduce stage boundaries. Actions trigger jobs; the DAG Scheduler splits stages; and `TaskScheduler` distributes partition-processing tasks to executors. For DataFrame/SQL, Catalyst analyzes and optimizes logical plans before selecting physical plans; AQE can adapt certain decisions when runtime statistics arrive. Performance depends on partitioning, shuffles, skew, join strategies, caching, and executor resources. To understand a job, inspect its lineage/plan, locate `Exchange` nodes and stages, and cross-check the Spark UI for slow tasks, spills, shuffles, and memory pressure. Never infer task counts or parallelism from lines of code; rely on partitions, the scheduler, and actual resources.

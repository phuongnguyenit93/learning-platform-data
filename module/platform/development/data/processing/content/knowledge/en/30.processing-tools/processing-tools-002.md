# Distinguishing `parallelStream` from a Distributed Processing Engine

## 1. Same Problem, Two Different Execution Scales

In the **DATA_PROCESSING** module, learners build pipelines for **normalization → filtering → transformation → joining → grouping → aggregation** using Java Collections and the Stream API, while distinguishing between **batch**, **streaming**, and **distributed** processing. A common design question is: *"I am already using `parallelStream()` to run across multiple CPU cores; do I need Apache Spark when data grows large?"*

Both technologies can execute data transformations in parallel, but their **parallelism scope** and **operational mechanisms** differ:

- **`parallelStream()`**: The parallel API of Java Stream within **a single JVM process**, primarily utilizing CPU cores on **a single machine**.
- **Apache Spark**: A distributed data processing system. A Spark application can be split into multiple **partitions**, assigned to **executors** running across **multiple machines**; in a `local[*]` environment, Spark can also run on a single machine for development and testing.

This lesson uses **Apache Spark with the Java RDD API** as a representative distributed processing tool for direct comparison with the Java Stream API. This is not a claim that Spark is the mandatory choice for every large pipeline: databases, SQL engines, streaming systems, or other tools may also be suitable depending on requirements.

**Learning objectives:**

1. Understand how `parallelStream` parallelizes inside the JVM and where its limits lie.
2. Understand Spark concepts: driver, executor, partition, transformation, action, shuffle, and failure recovery.
3. Write two versions of regional revenue aggregation and compare the results.
4. Analyze I/O, memory, network transfer, correctness, error handling, and latency costs.
5. Choose execution approaches for batch, streaming, and distributed processing based on measured evidence.

## 2. How Does `parallelStream()` Work?

`parallelStream()` creates a parallel-processing Java Stream from a `Collection`. Similarly, a regular Stream can call `parallel()`. The data source is split into smaller parts when possible, operations run in parallel, and results are combined by the terminal operation.

```java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<String> regions = Arrays.asList("HN", "HCM", "DN", "HN");

List<String> normalized = regions.parallelStream()
        .map(String::trim)
        .map(String::toUpperCase)
        .collect(Collectors.toList());
```

In the snippet above:

- `parallelStream()` requests the pipeline to run in parallel mode when possible.
- The `map` steps are **intermediate operations**, typically evaluated *lazily*.
- `collect(...)` is the **terminal operation** that triggers execution.
- All elements and threads still belong to the **same JVM application**, sharing the process heap and resources.

Parallel Java Streams typically use workers from `ForkJoinPool.commonPool()`; execution details depend on the JDK, Stream source, and calling context. `parallelStream()` **does not automatically form a cluster, send elements over a network, or save checkpoints**.

```mermaid
flowchart TD
    A["Collection / Stream source in JVM"] --> B["Spliterator splits data"]
    B --> W1["Worker CPU 1"]
    B --> W2["Worker CPU 2"]
    B --> W3["Worker CPU n"]
    W1 --> R["Terminal operation / combine results"]
    W2 --> R
    W3 --> R
    R --> O["Result in the same JVM"]
```

**Strengths:** concise code, close to sequential Stream style; useful for CPU-bound pure transformations on data already in memory. **Limitations:** work remains bound by the CPU, RAM, and lifecycle of a single process. Multiple threads do not turn a 4 GB heap into cluster-wide memory.

## 3. How Does Apache Spark Distribute Work?

Spark organizes an application around these components:

- **Driver**: creates the Spark application, describes transformations, schedules, and coordinates job execution.
- **Executor**: a process that executes tasks on partitions and holds intermediate data/results according to Spark's mechanisms.
- **Partition**: the unit of data division for parallel processing. A distributed dataset typically consists of many partitions.
- **Transformation**: describes how to transform data, such as `map`, `filter`, `reduceByKey`. For RDDs, transformations are usually **lazy**.
- **Action**: triggers execution and returns or writes results, e.g., `count()`, `collect()`, `collectAsMap()`, or `saveAsTextFile(...)`.
- **Shuffle**: redistribution of data across partitions, often involving network transfer, serialization, and possibly disk reads/writes. Key-based aggregations like `reduceByKey` typically require a shuffle.

```mermaid
flowchart TB
    D["Driver: describes job and schedules"] --> E1["Executor machine A"]
    D --> E2["Executor machine B"]
    D --> E3["Executor machine C"]
    I[("Distributed data source")] --> P1["Partition 1"]
    I --> P2["Partition 2"]
    I --> P3["Partition 3"]
    P1 --> E1
    P2 --> E2
    P3 --> E3
    E1 --> S["Shuffle / aggregate by key"]
    E2 --> S
    E3 --> S
    S --> O["Distributed output or small data to driver"]
```

A Spark application is typically deployed via a cluster manager such as Spark Standalone, YARN, or Kubernetes; specific configuration depends on the environment. When running with `--master "local[*]"`, Spark simulates the processing flow using threads on the local machine; **running Spark locally does not prove the workload is distributed across multiple machines**.

Spark can **retry failed tasks** and with RDDs can **recompute partitions from lineage** in many cases. This increases fault tolerance compared to a single-process Java Stream, but **it does not guarantee every job will succeed, nor does it automatically guarantee end-to-end exactly-once writes**. Actual behavior also depends on sources, sinks, retry configurations, checkpoints, and task side effects.

## 4. Technical Comparison Table

| Criterion | Java `parallelStream()` | Apache Spark |
| --- | --- | --- |
| **Execution scope** | Threads within a single JVM | Tasks across multiple executors; can span multiple machines |
| **Typical goal** | Speed up in-memory computation on one machine | Large batch processing, analytics, and multi-partition aggregation |
| **Input data** | Collection, array, Java Stream source | Distributed filesystem, object storage, database, partitioned datasets |
| **Memory** | Mainly the heap of a single JVM | Memory across multiple executors; still bounded per executor |
| **Scheduling** | Parallel execution mechanism of Java Stream/ForkJoin | Spark driver schedules jobs, stages, and tasks |
| **Data exchange** | Shared in-process memory | Serialization, shuffle, network or disk transfer between partitions |
| **Failure recovery** | No built-in distributed retry/lineage system | Task retry and lineage/checkpoint depending on API and configuration |
| **Startup overhead** | Low when JVM and Collection already exist | Additional overhead for creating SparkContext, scheduling, executors, shuffle |
| **Output** | Usually returned in the same JVM | Can store results distributedly; collect to driver only when small enough |
| **Element ordering** | Can preserve encounter order with certain terminal operations, at extra cost | Distributed data should not be assumed to have a global order |
| **Continuous / windowed processing** | Does not natively support watermarks, state/checkpoints, or backpressure | Spark Structured Streaming provides APIs and mechanisms for state, windows, and checkpoints |
| **Deployment complexity** | Low, used directly inside a Java application | Higher: dependencies, configuration, cluster, monitoring, sources/sinks |

**Both approaches can be slow** if chosen poorly. For a few thousand elements, the splitting and merging overhead of `parallelStream` can outweigh its benefits. For data that fits in one machine's RAM, Spark's coordination and shuffle overhead can increase total runtime rather than reduce it.

## 5. Common Problem: Revenue Aggregation by Region

Given CSV transaction data:

```csv
region,amount
HN,120000
HCM,80000
HN,250000
DN,45000
HCM,70000
DN,5000
```

Business requirements:

1. Skip the header line and empty lines.
2. Normalize the region: trim whitespace and convert to uppercase.
3. Parse the money string into a `long` integer.
4. Group by region and sum revenue.
5. Do not allow silent errors when the sum overflows `long`.

Expected canonical output:

| Region | Record Count | Total Revenue (VND) |
| --- | ---: | ---: |
| HN | 2 | 370.000 |
| HCM | 2 | 150.000 |
| DN | 2 | 50.000 |
| **Total** | **6** | **570.000** |

Aggregation is only correct when using the same parsing rules and the same error-record handling; running in parallel or distributed **does not automatically improve input data quality**.

## 6. Solution A: `parallelStream()` on a Single JVM

The following Java 8+ example uses a list of CSV lines already in memory. We use `Collectors.groupingByConcurrent` to group records from the parallel Stream by region, and `Collectors.reducing` with `Math.addExact` to sum revenue with overflow checking.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public final class ParallelSales {
    static final class Sale {
        final String region;
        final long amount;

        Sale(String region, long amount) {
            this.region = region;
            this.amount = amount;
        }
    }

    static Sale parse(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid CSV line: " + line);
        }
        String region = parts[0].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(parts[1].trim());
        return new Sale(region, amount);
    }

    public static void main(String[] args) {
        List<String> lines = Arrays.asList(
                "region,amount",
                "HN,120000", "HCM,80000",
                "HN,250000", "DN,45000",
                "HCM,70000", "DN,5000"
        );

        ConcurrentMap<String, Long> totalByRegion = lines.parallelStream()
                .map(String::trim)
                .filter(line -> !line.isEmpty())
                .filter(line -> !line.equalsIgnoreCase("region,amount"))
                .map(ParallelSales::parse)
                .collect(Collectors.groupingByConcurrent(
                        sale -> sale.region,
                        Collectors.reducing(
                                0L, sale -> sale.amount, Math::addExact)
                ));

        // TreeMap is only for printing in key order for easy verification.
        System.out.println(new TreeMap<>(totalByRegion));
        // {DN=50000, HCM=150000, HN=370000}
    }
}
```

### Explanation and Limitations

- The input data is already in `List<String>`. If obtained via `Files.readAllLines(...)`, the entire file must be loaded into RAM before computation begins; this is unsuitable for very large files.
- `map` and `filter` express **normalization, filtering, and transformation**. The computations here are independent and do not mutate external state.
- `groupingByConcurrent(...)` uses a concurrent accumulation container. The result is a `ConcurrentMap<String, Long>`; key order is not guaranteed, so `TreeMap` is used when printing.
- `reducing(0L, mapper, Math::addExact)` detects when an addition step exceeds `long` bounds. This is chosen to demonstrate the verification requirement; `summingLong` is shorter but does not automatically check for overflow. For monetary amounts with decimals, consider an appropriate model such as `BigDecimal`.
- One should not conclude `groupingByConcurrent` is always faster than `groupingBy`: with very few keys and many elements, multiple threads contending on the same keys can become a bottleneck.

Without a clear performance requirement, you can start with `lines.stream()` and measure before switching to `lines.parallelStream()`. For few records, the sequential version is usually sufficient and easier to follow.

## 7. Solution B: Apache Spark with the Java RDD API

The following example uses the **Spark Java API**. The code is written to run via `spark-submit` in an environment with Spark and compatible libraries installed. The driver reads the **data path supplied by the user**; in a multi-machine cluster, the path must be accessible from the executors (e.g., an HDFS path or properly configured object storage).

```java
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

import org.apache.spark.SparkConf;
import org.apache.spark.api.java.JavaPairRDD;
import org.apache.spark.api.java.JavaRDD;
import org.apache.spark.api.java.JavaSparkContext;

import scala.Tuple2;

public final class DistributedSales {
    static Tuple2<String, Long> parse(String line) {
        String[] parts = line.split(",", -1);
        if (parts.length != 2 || parts[0].trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid CSV line: " + line);
        }
        String region = parts[0].trim().toUpperCase(Locale.ROOT);
        long amount = Long.parseLong(parts[1].trim());
        return new Tuple2<>(region, amount);
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: DistributedSales <input-csv-uri>");
            return;
        }

        SparkConf config = new SparkConf().setAppName("SalesByRegion");
        JavaSparkContext context = new JavaSparkContext(config);
        try {
            JavaRDD<String> lines = context.textFile(args[0]);

            JavaPairRDD<String, Long> byRegion = lines
                    .map(String::trim)
                    .filter(line -> !line.isEmpty())
                    .filter(line -> !line.equalsIgnoreCase("region,amount"))
                    .mapToPair(DistributedSales::parse)
                    .reduceByKey((a, b) -> Math.addExact(a, b));

            // Only suitable if the number of region keys is small enough to fit in the driver.
            Map<String, Long> summary = byRegion.collectAsMap();
            System.out.println(new TreeMap<>(summary));
            // {DN=50000, HCM=150000, HN=370000}
        } finally {
            context.close();
        }
    }
}
```

**Illustrative run command:** package the class with compatible Spark dependencies and run with the Spark tool:

```bash
spark-submit --class DistributedSales --master "local[*]" \
  distributed-sales.jar data/sales.csv
```

The `local[*]` mode uses the local machine to test the pipeline. In production deployment, choose an appropriate cluster manager and use a shared data URI readable by executors. The path `data/sales.csv` is only an example for local mode.

### Why Can the Spark Version Be Distributed?

1. `context.textFile(...)` creates an RDD of lines from the data source, which Spark splits into partitions.
2. `map` and `filter` only describe transformations, which can execute on multiple executors.
3. `mapToPair` creates `(region, revenue)` pairs.
4. `reduceByKey` combines values with the same key. Spark can perform local combining on each partition and then execute a **shuffle** to bring data of the same key to the appropriate aggregation tasks.
5. `collectAsMap` is an action that triggers the job and transfers the map result **back to the driver**.

If there are millions of group keys, `collectAsMap` can exhaust driver memory. In that case, you should **write results by partition to a data store** instead of collecting everything into a single `Map` on the driver, e.g., building an output write path using RDD/DataFrame and an appropriate sink.

In Spark, `reduceByKey` involves key-based grouping and shuffling. It is not completely equivalent to calling `HashMap.merge` in a JVM; network and serialization costs can be substantial. In return, data can be processed with a total volume exceeding the limits of a single machine.

## 8. What Steps Do the Two Pipelines Go Through?

```mermaid
flowchart LR
    subgraph JVM["parallelStream - single JVM"]
        A1["List<Sale> in heap"] --> A2["Split work across threads"]
        A2 --> A3["filter / map"]
        A3 --> A4["Collector in JVM"]
    end
    subgraph SPARK["Spark - multiple partitions / executors"]
        B1["Shared data source"] --> B2["Multiple partitions"]
        B2 --> B3["filter / map on executors"]
        B3 --> B4["shuffle, reduceByKey"]
        B4 --> B5["Save output or collect to driver"]
    end
```

Key distinctions:

- In `parallelStream`, splitting is usually based on the Java source's `Spliterator`; data, memory, and results belong to a single JVM.
- In Spark, data is or can be split into partitions; tasks run on executors, potentially on different machines. **Wide transformation** steps like `reduceByKey` can create stage boundaries due to shuffling.
- Spark requires scheduling, data transfer, and memory management across multiple processes; these costs do not appear in the same way in `parallelStream`.
- Both require designing **pure** transformation functions, avoiding dependence on execution order or side effects.

In particular, `parallelStream` running multiple threads is **not** distributed processing. Likewise, running Spark in `local[*]` mode is **not** proof that an application is using multiple machines.

## 9. Important Differences in Errors and Consistency

### 9.1. Errors in a Single JVM

In `parallelStream`, if one element causes a `NumberFormatException` or transformation logic throws an exception, the terminal operation can fail. Java Stream has no distributed checkpoint/lineage mechanism to automatically re-run the failed portion of data. The application must define the policy: reject the batch, record failed records, continue after validation, or re-run everything.

### 9.2. Errors in Spark

Spark can retry failed tasks and reconstruct partitions from lineage. However:

- A **deterministically** corrupted record can still cause repeated task failures; retrying does not turn invalid data into valid data.
- If a task calls an external API or writes data with **side effects**, task retries can repeat side effects. Never assume side effects like sending emails, writing to a DB, or crediting balances are *exactly once* by default.
- State and checkpoints in **Structured Streaming** have their own rules; end-to-end guarantees depend on sources, sinks, configurations, and duplicate handling.
- Driver failures, resource exhaustion, data access permission errors, or environment corruption can fail the entire job.

**Practical rule:** `map` / `filter` / `reduceByKey` functions should not depend on external mutable state. When writing results, design retries, idempotency, and appropriate record keys according to business semantics.

### 9.3. Ordering and Determinism of Aggregation

Parallel execution can change **processing order**. In the revenue example, non-overflowing integer addition is associative, so the valid result does not depend on whether HN is combined earlier or later. For floating-point numbers, changing addition order can introduce rounding differences. For non-associative combinations, such as subtraction or string concatenation in an indeterminate order, results can change.

Do not rely on default `Map.toString()` output to infer group ordering. If the final output requires a display order, sort at the report export step; in Spark, achieving a global order requires paying the cost of distributed sorting or sorting only after collecting a small result to the driver.

## 10. When Can a Distributed Tool Be Slower?

"Distributed" does not mean "faster" in every situation. Consider the costs:

| Situation | Consequence | Consideration |
| --- | --- | --- |
| Small data, simple computation | Spark job creation, scheduling, and data transfer overhead can dominate work | Prefer sequential Stream or `parallelStream` if benefits are measured |
| Data larger than one machine's RAM | Java Stream over fully loaded data can exhaust heap | Consider Spark, chunked batching, or out-of-core tools depending on the problem |
| Grouping by very few keys with huge record counts | Update contention in JVM; shuffle and skew in Spark | Measure and choose combining strategy, partitioning, local aggregation |
| Joining large datasets by key | Network data transfer volume can be very high | Choose partitioning, broadcast join when appropriate, monitor shuffle and skew |
| Skewed keys (*data skew*) | A few partitions take much longer than the rest | Analyze key distribution and adjust partitioning/aggregation |
| Data from rate-limited APIs | Multiple workers easily exceed source limits | Limit concurrent requests, retry with backoff, throttle load |
| Fast per-event results needed | Batch Spark is unsuitable for very low latency requirements | Consider Structured Streaming or a dedicated streaming engine |

**A note on CPU and I/O:** `parallelStream` is usually better suited for computation over data already in RAM. Running many blocking I/O calls on the common pool can occupy workers and affect other tasks. For asynchronous Java, use explicit executors and bound concurrent I/O when needed; for Spark, configure partition/task parallelism and external source limits.

## 11. Batch, Streaming, State, and Time Windows

Processing requirements matter more than technology names:

### Bounded Batch

If you have a list of tens of thousands of transactions already loaded in memory and each transaction requires heavy CPU checks, sequential Java Stream or `parallelStream` is easy to implement. If the source is a very large dataset partitioned on shared storage, Spark batch excels at multi-machine execution organization, distributed reads/writes, and task recovery.

### Continuous Streaming

`parallelStream` **does not natively provide** event-time windows, watermarks, state checkpoints, late-event policies, or backpressure. Building a streaming pipeline in Java manually requires adding infrastructure to manage those elements.

**Spark Structured Streaming** supports stream processing at a higher level than the RDD API, including stateful aggregations and windows, checkpoints, and built-in sources/sinks. Latency and accuracy guarantees depend on processing mode and configuration. One should not assume every Spark Streaming configuration guarantees *exactly once* to every destination sink.

### Distributed Joins and State

A large join may need to bring records with the same key to the same processing location; in Spark, this can trigger a shuffle. In streaming, when two sources arrive at different times, you must decide **how long to retain join state**, how to handle late events, and when old state can be evicted. These needs go far beyond the basic capabilities of `parallelStream`.

## 12. Verifying Results Between the Two Execution Approaches

Both programs in sections 6 and 7 must produce the same logical map:

```text
DN  ->  50000
HCM -> 150000
HN  -> 370000
Total -> 570000
```

For stricter verification, apply the same dataset and business rules to both:

1. **Sequential baseline:** compute the sum using a loop or sequential `stream()` on a small dataset and reconcile against both parallel approaches.
2. **Normalization:** test keys `"hn"`, `" HN "`, and `"HN"` to ensure they land in the same group.
3. **Corrupt data:** test invalid numbers, lines with missing columns, empty lines, and headers appearing in unexpected positions; align error reporting or rejection policies.
4. **Numeric boundaries:** test cases where sums risk overflowing `long`; use numeric representations or addition meeting requirements.
5. **Determinism:** vary Java thread counts, Spark partition counts, and line order, then verify the map by values rather than print order.
6. **Full verification:** compare valid record counts, rejected record counts, total amounts, and lists of failed files/partitions.
7. **Re-runs:** simulate partial failures and verify output is neither missing nor duplicated upon retry, especially for external system writes.

Only compare speed once **business results are equivalent**. A fast processor that drops records or double-counts after retries fails the pipeline objective.

### Meaningful Performance Measurement

Keep the same data and comparable resources across each test; warm up the JVM when necessary, run multiple iterations, and account for caching:

| Metric | `parallelStream` | Spark |
| --- | --- | --- |
| Throughput | Records/second within the process | Records/second across the job or cluster |
| Duration | Source read, processing, result collection | Startup, source read, stages, shuffle, sink write |
| Resources | CPU, heap, GC, common pool | Executor CPU/RAM, tasks, shuffle read/write, network |
| Bottlenecks | Lock contention, blocking tasks, GC | Skew, shuffle, partitions too large/small, source limits |
| Quality | Error records, aggregated results | Error records, retries, aggregated results, checkpoints if needed |

Increasing partitions does not scale indefinitely: too few partitions lose parallelism, while too many partitions add task and scheduling overhead. Similarly, increasing Java threads beyond core count does not automatically make CPU-bound work run faster.

## 13. Tool Selection Rules for DATA_PROCESSING Pipelines

| Decision Question | Selection Direction |
| --- | --- |
| Data fits in one machine's RAM and CPU, simple logic? | Prefer sequential Java Stream, measure before using `parallelStream` |
| Data resides on one machine but too large to load all at once? | Look at chunked reading, external aggregation, or a distributed engine if operational cost is justified |
| Compute/memory volume exceeds a single JVM's capacity? | Consider Apache Spark or an equivalent distributed platform |
| Source and sink are mostly DB, task is just SQL aggregation? | Check pushing computation down to the DB before moving data |
| Many key-based joins, grouping, and large partition reads/writes? | Spark has a distributed processing ecosystem; evaluate shuffle, skew, and data structure |
| Continuous event source needing windows/state/watermarks? | Evaluate Structured Streaming or a dedicated streaming engine |
| Strict requirements on latency, duplicates, and external writes? | Design SLAs, retry/idempotency, resource limits, and choose an engine matching the actual model |

An applicable decision-making process:

1. **Define business logic:** filtering, normalization, aggregation, joining, or stateful statistics over time?
2. **Determine data scale:** total volume, arrival rate, distinct key count, key distribution, and data storage location.
3. **Define objectives:** batch or streaming, throughput, latency, consistency, and recovery capability.
4. **Create a simple baseline:** run single-threaded Java, measure, then test `parallelStream` when work is genuinely CPU-bound.
5. **Estimate distributed costs:** partition count, shuffle, network, administration overhead, monitoring, and output data.
6. **Measure on representative data:** compare both runtime and result correctness before choosing a solution.

**Remember:** `parallelStream` is **parallelism within a single JVM**; Apache Spark can **distribute data and work across multiple executors/machines**. The difference lies in the execution model, data management, error handling, and resources — not merely in the number of concurrent threads. Choose tools based on scale, data source type, latency tolerance, and result verifiability.

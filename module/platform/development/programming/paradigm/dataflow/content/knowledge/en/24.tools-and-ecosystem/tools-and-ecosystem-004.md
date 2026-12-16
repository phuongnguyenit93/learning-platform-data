# Apache Beam: Pipeline Model, PCollection, and Runners

> **Key Takeaway:** Apache Beam decouples the data processing programming model from the execution engine. Developers describe a pipeline graph using transforms over PCollections; a runner executes that graph on environments such as DirectRunner, Flink, Spark, or Google Cloud Dataflow. A PCollection represents distributed data, which may be bounded or unbounded; transforms describe how to read, filter, transform, group, and write data. Understanding the boundary between the logical model and the runner helps you design pipelines that are testable, scalable, and portable with minimal coupling.

This lesson belongs to the **Tools and Ecosystem** chapter of the **DATAFLOW_PROGRAMMING** module. It connects Apache Beam to the dataflow model: sources, graphs, operators, keys, windows, schedulers, and sinks. The focus is on understanding Pipeline, PCollection, PTransform, and runners; distinguishing bounded from unbounded data; mastering common transforms; understanding coders, windowing, and shuffling; and choosing an appropriate runner for operational requirements.

## 1. What Problem Does Apache Beam Solve?

A data system often needs to read from multiple sources, normalize, filter, join, aggregate, and write to multiple sinks. If processing logic is tightly coupled to one specific engine, moving from local execution to a cluster or switching platforms can force teams to rewrite large parts of their code.

Apache Beam provides a unified programming model for describing batch and streaming pipelines. Pipelines are written using SDKs such as Java, Python, or Go; a runner implements execution on a specific engine or service.

Example order-processing pipeline:

~~~mermaid
flowchart LR
    S["Source<br/>Orders"] --> V["Validate"]
    V --> F["Filter valid"]
    F --> E["Enrich customer"]
    E --> G["Group / aggregate"]
    G --> K["Sink<br/>Warehouse"]
~~~

The graph above describes data relationships. It does not yet specify which machine each operator runs on, how many workers exist, or which service executes shuffles. Those execution decisions belong to the runner and pipeline configuration.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between the Beam programming model and a runner.
2. Describe the roles of Pipeline, PCollection, and PTransform.
3. Distinguish bounded and unbounded PCollections.
4. Choose appropriate transforms among ParDo, GroupByKey, Combine, and Window.
5. Understand coders, serialization, keys, and shuffling.
6. Select DirectRunner, FlinkRunner, SparkRunner, or DataflowRunner based on requirements.
7. Test pipelines and evaluate portability before deployment.

## 2. Programming Model: Describing Data and Transformations

Beam represents a pipeline as a directed graph. Nodes are transforms; edges carry PCollections from one transform to the next.

A pipeline typically consists of:
- **Source / Read:** creates a PCollection from a data source.
- **Transform:** transforms one or more PCollections.
- **Sink / Write:** writes results to a target system.
- **Runner:** executes the graph.
- **Pipeline options:** configures the runner and runtime environment.

In the Java SDK, key components include:

| Component | Role |
| --- | --- |
| Pipeline | Top-level processing graph |
| PCollection<T> | Distributed dataset of elements of type T |
| PTransform<Input, Output> | Transformation taking an input and producing an output |
| DoFn | Element-processing function used inside ParDo |
| PBegin / PDone | Types representing the start or end of a transform |
| PipelineOptions | Configuration for the pipeline and runner |
| Runner | Engine or service executing the graph |

### 2.1. Graph Construction vs. Graph Execution

Calling `apply` constructs the graph:

~~~java
Pipeline pipeline = Pipeline.create(options);

PCollection<String> lines =
    pipeline.apply("ReadLines", TextIO.read().from(inputPath));

PCollection<String> normalized =
    lines.apply("Normalize", MapElements.into(TypeDescriptors.strings())
        .via(line -> line.trim().toLowerCase(Locale.ROOT)));
~~~

At this point, the pipeline has not necessarily read the file or processed data. The SDK records the source and transforms into the graph. Execution starts when calling:

~~~java
PipelineResult result = pipeline.run();
~~~

Depending on the runner, `run` may return once the job is submitted or as execution starts. For batch jobs, you can wait for completion with `waitUntilFinish`; for long-running streaming jobs, this call waits until the job terminates.

### 2.2. Why Is Separating Graph and Execution Useful?

- Logic structure can be validated before running.
- The same pipeline logic can run across multiple compatible runners.
- Runners can optimize the graph and schedule it for the target environment.
- Environment configuration does not pollute individual transforms.
- Transforms can be tested on small datasets before running at scale.

## 3. What Is a PCollection?

`PCollection` is Beam's core data abstraction. It represents a distributed collection of elements that transforms can read and produce.

A PCollection:
- Has an element type, such as `String`, `Order`, or `KV<String, Long>`.
- Can be bounded or unbounded.
- Can be partitioned across multiple workers.
- Is not a Java `List` and should not be assumed to fit in a single process's memory.
- Does not guarantee a total ordering like a `List`.
- Has a coder to serialize and deserialize elements.
- Carries a windowing strategy and associated event-time metadata.

~~~mermaid
flowchart TD
    P["PCollection<Order>"] --> A["Worker 1<br/>subset"]
    P --> B["Worker 2<br/>subset"]
    P --> C["Worker 3<br/>subset"]
    A --> T["PTransform"]
    B --> T
    C --> T
    T --> O["PCollection<Summary>"]
~~~

A PCollection is immutable in the programming model: transforms produce new PCollections rather than mutating inputs in place. This allows runners to partition data, parallelize execution, and optimize the graph.

### 3.1. Do Not Treat a PCollection Like a Local Collection

Do not:
- Iterate over a PCollection with a `for` loop like a `List`.
- Hold an entire PCollection in a Java variable expecting direct element access.
- Rely on global record ordering.
- Use mutable JVM-process variables to coordinate state across workers.

Use transforms to express distributed processing. If you need small outputs for verification in tests, use test utilities or intentionally materialize to an appropriate sink.

## 4. Bounded and Unbounded PCollections

Beam supports two primary kinds of data:

| Kind | Meaning | Examples |
| --- | --- | --- |
| **Bounded** | Finite size with a defined end | Files in object storage, snapshot tables |
| **Unbounded** | Continuously receives elements over time | Kafka topics, Pub/Sub subscriptions, event streams |

Bounded data is typically processed as batch. Unbounded data is typically processed continuously and requires semantics for event time, windows, watermarks, and triggers.

A PCollection is not necessarily processed physically the same way on every runner. Yet boundedness is part of the data model so the pipeline and runner know whether a source terminates.

### 4.1. Bounded Pipeline

Example reading a file and counting lines:

~~~java
PCollection<String> lines =
    pipeline.apply("Read", TextIO.read().from(inputPath));

PCollection<Long> lineCount =
    lines.apply("CountLines", Count.globally());
~~~

A finite source terminates, so a global aggregation can be emitted once the runner finishes processing all data.

### 4.2. Unbounded Pipeline

A streaming source may never end. To aggregate over time, you cannot simply wait for the entire PCollection to finish.

You must define:
- Where event timestamps come from.
- Which windows group events.
- How watermarks track event-time progress.
- When triggers emit results.
- How late events are handled.
- How long state is retained and when it is cleaned up.

Do not use a default global aggregation on an unbounded input expecting periodic outputs. Define windows and triggers suited to your goal.

## 5. PTransform: Describing a Processing Step

A `PTransform` accepts an input and produces an output. A transform may be a single simple operation or a composite subgraph of multiple transforms.

Common transforms:

| Transform | Role | Example |
| --- | --- | --- |
| Create | Builds a PCollection from in-memory data | Test data or small config |
| MapElements | Maps one element to one element | `Order` to `OrderSummary` |
| FlatMapElements | Maps one element to zero or more elements | Splitting lines into words |
| Filter | Keeps elements matching a predicate | Keeping only valid orders |
| ParDo | Custom per-element processing, can emit multiple outputs | Validate/enrich |
| GroupByKey | Groups values by key | Events per customer |
| Combine | Aggregates data | Sum/count/min/max |
| Window | Divides data into time windows | Total revenue every 5 minutes |
| Flatten | Merges multiple PCollections of the same type | Combining compatible sources |
| CoGroupByKey | Joins multiple PCollections by key | Joining multiple KV streams |

### 5.1. ParDo and DoFn

`ParDo` executes a `DoFn` across elements of a PCollection. Each invocation can emit zero, one, or many outputs.

~~~java
PCollection<Order> validOrders =
    orders.apply("ValidateOrders", ParDo.of(
        new DoFn<Order, Order>() {
            @ProcessElement
            public void processElement(@Element Order order,
                                       OutputReceiver<Order> out) {
                if (order.id() != null && order.totalCents() >= 0) {
                    out.output(order);
                }
            }
        }
    ));
~~~

`DoFn` fits when logic is more complex than a simple map or filter. Tagged outputs can route invalid records to a separate branch instead of failing the whole pipeline.

### 5.2. Transforms Can Be Composite

A high-level transform can combine several steps: parse, validate, normalize, and enrich. Packaging them into a composite `PTransform` keeps the graph readable and reusable.

Avoid creating a giant `DoFn` that does everything. Separating responsibilities makes each piece easier to observe, test, and optimize.

## 6. Key-Value Data and GroupByKey

Beam commonly uses `KV<K, V>` when grouping or aggregating by key.

Example:

~~~java
PCollection<KV<String, Long>> storeAmounts =
    payments.apply("ToStoreAmount", MapElements
        .into(TypeDescriptors.kvs(
            TypeDescriptors.strings(),
            TypeDescriptors.longs()))
        .via(payment -> KV.of(payment.storeId(), payment.amountCents())));
~~~

`GroupByKey` groups values sharing the same key:

~~~java
PCollection<KV<String, Iterable<Long>>> grouped =
    storeAmounts.apply("GroupByStore", GroupByKey.create());
~~~

After `GroupByKey`, each key has an `Iterable` containing its grouped values. Runners typically perform data exchange/shuffling to bring elements with the same key together.

### 6.1. Shuffling Is an Expensive Boundary

Shuffling may require:
- Serializing keys and values.
- Sending data over the network.
- Spilling to disk.
- Redistributing data by key.
- Synchronizing across workers.

Therefore:
- Filter early before shuffling when semantics allow.
- Keep only fields needed downstream.
- Avoid excessive key cardinality or severe skew.
- Prefer `Combine` when aggregating instead of materializing full `Iterable`s.
- Monitor bytes shuffled and hot keys.

### 6.2. Key Coders Must Be Deterministic

Keys are serialized for shuffling and comparison. A coder must produce a consistent representation for equal keys. Do not use mutable objects or inconsistent equality/hash implementations as keys.

For `KV`, Beam requires coders for both key and value; the SDK infers them in many cases, though custom types may require explicit coder registration.

## 7. Combine: Aggregating Without Materializing Full Groups

When the goal is a sum or count, you usually do not need to materialize an entire `Iterable` after `GroupByKey`. `Combine` lets the runner accumulate partial results and merge them.

Example counting payments per store:

~~~java
PCollection<KV<String, Long>> paymentCounts =
    storeAmounts.apply("CountByStore", Count.perKey());
~~~

Example summing revenue:

~~~java
PCollection<KV<String, Long>> revenue =
    storeAmounts.apply("RevenueByStore",
        Sum.longsPerKey());
~~~

Runners can execute partial combines locally on workers before shuffling partial results, reducing network traffic.

### 7.1. Requirements for CombineFn

A combine operation should define:
- An accumulator representing a partial result.
- `addInput` to incorporate an input element.
- `mergeAccumulators` to combine partial accumulators.
- `extractOutput` to produce the final result.

Merging must obey the aggregation's mathematical semantics. For integer sums, watch for overflow; for averages, maintain both sum and count rather than taking an unweighted average of partial averages.

## 8. Windowing for Streaming Data

Windowing divides an unbounded PCollection into finite groups by time or sessions.

Common window types:

| Window | Partitioning | Use Case |
| --- | --- | --- |
| Fixed | Fixed-size, non-overlapping intervals | Revenue every 5 minutes |
| Sliding | Fixed-size intervals that can overlap | Event count over 10 minutes updated every minute |
| Session | Groups events separated by inactivity gaps | User activity sessions |

Example fixed window:

~~~java
PCollection<Payment> windowed =
    payments.apply("FiveMinuteWindows",
        Window.into(FixedWindows.of(Duration.standardMinutes(5))));
~~~

The Beam Java SDK uses Joda `Duration` in standard windowing APIs. Verify imports and SDK version when integrating into a project.

### 8.1. Event Time vs. Processing Time

- **Event time:** when the event actually occurred according to the timestamp attached to the event.
- **Processing time:** when the system processes the event.
- **Ingestion time:** when the event entered the ingestion system.

If events arrive late due to network delays or producer retries, processing time differs from event time. Event-time windowing ensures results reflect business time rather than worker arrival time.

### 8.2. Watermarks, Triggers, and Allowed Lateness

A watermark estimates event-time progress. It helps the runner decide when a window is likely complete enough to emit results according to its trigger.

Triggers specify when panes/results are emitted. Allowed lateness defines how long the system continues accepting late events after the watermark passes the end of a window.

These choices affect:
- Whether results can be updated multiple times.
- Whether late events emit additional panes or are dropped.
- How long state is retained.
- Whether the sink must support updates/retractions.

Windows alone do not guarantee accurate results if source timestamps are wrong or the watermark strategy is unsuitable.

## 9. Coders and Serialization

Runners transmit elements over the network, store them in state, or checkpoint them. Thus Beam needs coders to serialize and deserialize data types.

Common coders:
- `StringUtf8Coder` for `String`.
- `VarLongCoder` for `long`.
- `KvCoder` for `KV`.
- `SerializableCoder` for certain Java `Serializable` types.
- Schema-aware coders for schema-defined types.

Do not assume Java serialization is always a good default. Explicit coders typically help:
- Control data format.
- Reduce serialization overhead.
- Ensure deterministic key encoding.
- Avoid class-version mismatches across workers.
- Support schema evolution more cleanly.

### 9.1. Type Inference and Coder Inference

The Beam SDK attempts to infer types and coders from transforms and type descriptors. When generics are erased or custom classes are used, specify coders explicitly via `setCoder` or register an appropriate coder.

If a coder is incompatible with the runtime data type, the pipeline may fail at construction, serialization, or execution time.

## 10. Side Inputs and Side Outputs

Not all data flows exclusively through the main input and output.

- **Side input:** small auxiliary data or windowed lookup data, such as a configuration table or mapping.
- **Side output:** an additional output branch from a `ParDo`, such as invalid records or events requiring manual inspection.

Side inputs are useful when looking up a small dataset while processing the main input. If a side input is large, materializing and distributing it to workers can consume excessive memory and network bandwidth; consider a join or lookup service instead.

Side outputs separate valid and invalid streams:

~~~mermaid
flowchart TD
    I["Input records"] --> P["ParDo validate"]
    P -->|valid| V["Main PCollection"]
    P -->|invalid| E["Error side output"]
    V --> S["Business processing"]
    E --> D["Dead-letter sink"]
~~~

## 11. I/O Connectors: Reading and Writing Data

The Beam SDK provides IO transforms to connect with data sources and sinks. Examples:
- `TextIO` for text files.
- `AvroIO` for Avro.
- `FileIO` for file matching and processing.
- `KafkaIO` for Kafka.
- `PubsubIO` for Google Cloud Pub/Sub.
- JDBC or corresponding database connectors as supported by the SDK/connector.

Choose I/O based on source semantics:
- Bounded files vs. unbounded message streams.
- Replay/offset support.
- Where timestamps and watermarks originate.
- Whether the source can split for parallel reading.
- Whether the sink supports append, upsert, or transactions.
- Whether the connector supports exactly-once or only at-least-once under specific conditions.

A connector's name does not guarantee delivery semantics by itself. Read the contract of both the connector and the runner in use, especially regarding retries and side effects.

## 12. What Is a Runner?

A runner is the implementation that executes a Beam pipeline. It takes the logical graph and translates it into an execution plan on a specific environment.

Common runners:

| Runner | Environment | When Appropriate |
| --- | --- | --- |
| DirectRunner | Local JVM | Development, debugging, and small tests |
| DataflowRunner | Google Cloud Dataflow | Managed batch/stream processing on GCP |
| FlinkRunner | Apache Flink | Running Beam on a Flink cluster |
| SparkRunner | Apache Spark | Running Beam on a Spark runtime |
| Portable runner endpoint | Runtimes supporting Beam portability | Deploying via job service / SDK harness |

Support for transforms, state, timers, triggers, connectors, and portability varies across runners and versions. Never assume a pipeline running on `DirectRunner` behaves identically on every production runner.

### 12.1. DirectRunner

`DirectRunner` is useful for:
- Verifying pipeline logic.
- Running small JVM tests.
- Debugging transforms and coders.
- Experimenting with sample data.

`DirectRunner` is not a production benchmark. It may differ in parallelism, resource isolation, shuffling, and failure behavior compared to distributed runners.

### 12.2. DataflowRunner

`DataflowRunner` submits pipelines to Google Cloud Dataflow. The service manages workers, autoscaling, monitoring, and execution infrastructure according to supported configuration.

Configure parameters such as project, region, staging location, temp location, worker settings, and service permissions. These are runner deployment details and should not be hard-coded into transform logic.

### 12.3. FlinkRunner and SparkRunner

These runners map the Beam graph onto a Flink or Spark runtime. They fit organizations already operating those clusters or wanting to use existing infrastructure.

Verify:
- Beam SDK and runner versions.
- Engine version.
- Supported transforms and capabilities.
- Checkpoint/recovery semantics.
- State backend and windowing behavior.
- Deployment artifacts and dependencies.
- Integrated metrics and logging.

## 13. PipelineOptions and Environment Configuration

`PipelineOptions` decouples configuration from processing logic. Options can specify the runner, project, region, staging/temp locations, streaming mode, or custom application parameters.

Example:

~~~java
PipelineOptions options = PipelineOptionsFactory.create();
options.setRunner(DirectRunner.class);

Pipeline pipeline = Pipeline.create(options);
~~~

In production, arguments are typically passed via the command line and bound to a custom options interface. Never place raw secrets or credentials directly in source code or logs.

Manage configurations per environment:
- Local development.
- Integration tests.
- Staging.
- Production.

The same graph can run with different options, though runner capabilities and real resources must be validated.

## 14. Complete Java Example: WordCount

The example below reads a text file, splits words, counts occurrences, and writes results. Add Beam SDK core, `DirectRunner`, and related dependencies to your Maven/Gradle project before running.

~~~java
import java.util.Arrays;
import java.util.Locale;

import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.io.TextIO;
import org.apache.beam.sdk.options.PipelineOptions;
import org.apache.beam.sdk.options.PipelineOptionsFactory;
import org.apache.beam.sdk.runners.PipelineRunner;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.Filter;
import org.apache.beam.sdk.transforms.FlatMapElements;
import org.apache.beam.sdk.transforms.MapElements;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import org.apache.beam.sdk.values.TypeDescriptors;
import org.apache.beam.runners.direct.DirectRunner;

public class WordCount {
    public static void main(String[] args) {
        String input = args[0];
        String outputPrefix = args[1];

        PipelineOptions options = PipelineOptionsFactory.create();
        options.setRunner(DirectRunner.class);

        Pipeline pipeline = Pipeline.create(options);

        PCollection<String> lines =
            pipeline.apply("ReadLines", TextIO.read().from(input));

        PCollection<String> words = lines
            .apply("ExtractWords",
                FlatMapElements.into(TypeDescriptors.strings())
                    .via((String line) ->
                        Arrays.asList(
                            line.toLowerCase(Locale.ROOT).split("\\W+")
                        )
                    ))
            .apply("KeepNonEmpty", Filter.by(word -> !word.isBlank()));

        PCollection<KV<String, Long>> counts = words
            .apply("CountWords", Count.perElement());

        counts
            .apply("FormatCounts",
                MapElements.into(TypeDescriptors.strings())
                    .via(kv -> kv.getKey() + ": " + kv.getValue()))
            .apply("WriteCounts", TextIO.write().to(outputPrefix));

        pipeline.run().waitUntilFinish();
    }
}
~~~

Logical graph:

~~~mermaid
flowchart LR
    R["TextIO.read"] --> F["FlatMapElements<br/>split words"]
    F --> V["Filter<br/>non-empty"]
    V --> C["Count.perElement"]
    C --> M["MapElements<br/>format"]
    M --> W["TextIO.write"]
~~~

Key points:
1. `TextIO` creates a PCollection from files.
2. `FlatMapElements` changes granularity from lines to words.
3. `Filter` removes empty tokens.
4. `Count.perElement` groups by word and counts.
5. `MapElements` formats the output.
6. `TextIO.write` writes sharded output files created by the runner.

Output usually consists of one or more shard files with the configured prefix; do not assume a single file is always produced. In production, the runner is normally selected via command-line options or deployment configuration rather than hard-coding `DirectRunner` in source.

## 15. How Do Runners Optimize the Graph?

A Beam pipeline is a logical graph. A runner can:
- Fuse adjacent transforms to reduce overhead.
- Split stages at boundaries requiring shuffles or materialization.
- Split sources into bundles/partitions.
- Schedule bundles onto workers.
- Retry failed bundles according to runner semantics.
- Manage state, timers, checkpoints, and watermarks.
- Adjust parallelism based on resources/capacity.

Fusion reduces serialization and scheduling overhead between transforms in the same stage. However, do not rely on specific fusion boundaries for side effects or ordering. The runner is free to optimize the physical plan within Beam semantics.

`GroupByKey` usually introduces a boundary requiring data exchange by key. Watch network usage, skew, and state size at these boundaries.

## 16. Determinism, Side Effects, and Retries

Distributed runners may re-execute bundles or tasks when a worker fails. Therefore, `DoFn`s must be designed to handle retries safely.

Principles:
- Do not rely on global processing order.
- Do not use static variables or mutable singletons for distributed state.
- Do not assume each element is invoked strictly once across all failure scenarios.
- Make side effects idempotent or use sinks/connectors with appropriate commit semantics.
- Use event IDs or idempotency keys to prevent duplicate writes.
- Avoid generating random or time-dependent values if outputs must be reproducible, unless attached to the input.

The Beam model and runners offer varying guarantees depending on sources, sinks, and connectors. End-to-end exactly-once does not happen automatically just because a pipeline is written in Beam; inspect the full data path.

## 17. State and Timers in Keyed Processing

Some pipelines must keep state across multiple events with the same key, such as tracking retry counts or session state.

Beam supports stateful processing and timers inside a `DoFn` scoped by key/window. When using them, define:
- Which key owns the state.
- Which window the state belongs to.
- State schema and coder.
- Whether timers use event time or processing time.
- Cleanup and TTL.
- Behavior when late events arrive.
- Runner capabilities and recovery semantics.

A stateful `DoFn` is not a place to store unbounded data indefinitely. State must be bounded by key/window with a clear lifecycle. For associative aggregations, `Combine` is usually simpler and more efficient.

## 18. Testing Pipelines

Pipelines can be tested at several layers:

- Unit tests for standalone parse/normalize functions.
- Transform tests using small PCollections.
- Pipeline tests using `TestPipeline` and `PAssert` to check outputs.
- Streaming tests using `TestStream` for controlled event and watermark emission.
- Integration tests against real connectors/sources/sinks or compatible environments.
- Runner validation on the exact production runner before release.

Example output assertion:

~~~java
PCollection<String> output =
    input.apply("Uppercase", MapElements.into(TypeDescriptors.strings())
        .via(String::toUpperCase));

PAssert.that(output).containsInAnyOrder("A", "B", "C");
~~~

PCollections have no default total order, so tests should typically assert contents without relying on order. Assert ordering only when the pipeline contract explicitly guarantees it.

## 19. Observability and Operations

When running on distributed runners, observe both the graph and the infrastructure:

- Element counts at each transform's input/output.
- Processing time and throughput.
- Bundle sizes and retry counts.
- Shuffle bytes and hot keys.
- Worker CPU, memory, and autoscaling.
- Backlog, watermark lag, and event age.
- State size and checkpoint duration.
- Sink latency, write failures, and duplicates.
- Error/DLQ counts.
- Job status and recovery duration.

Do not look solely at total job duration. A transform with an abnormal output/input ratio, a hot key, or a slow sink may be the real bottleneck.

## 20. Choosing a Runner Based on Requirements

Before picking a runner, answer:

1. Is the pipeline batch or streaming?
2. Does data reside in the cloud, an on-prem cluster, or locally?
3. Are autoscaling and managed operations required?
4. Are the needed connectors and transforms supported by the runner?
5. Are there state, timers, custom window triggers, or large side inputs?
6. What are the network, IAM, data residency, and cost controls?
7. Does the team already operate Flink/Spark, or prefer a managed service?
8. Can integration tests run on the target runner?

Practical rule of thumb:
- Use `DirectRunner` for local development and small logic tests.
- Use `DataflowRunner` when a managed service on Google Cloud is desired.
- Use `FlinkRunner` or `SparkRunner` when targeting those cluster engines and capabilities match.
- Choose by feature support, operational model, and cost—not single-benchmark speed alone.

## 21. Common Mistakes When Designing Beam Pipelines

### 21.1. Treating PCollection as a List

A PCollection is distributed data without arbitrary local random-access APIs. Process it with transforms.

### 21.2. Assuming the Pipeline Executes Immediately on Apply

`apply` builds the graph. `Pipeline.run` starts execution.

### 21.3. Ignoring Boundedness

Unbounded inputs require appropriate windowing/triggers for aggregations to emit periodic results.

### 21.4. Using GroupByKey When Only Sum or Count Is Needed

Materializing the full `Iterable` wastes memory and shuffle bandwidth. Prefer `Combine` when semantics allow.

### 21.5. Key Skew

A single key receiving most of the data creates a hot worker. Monitor key distributions and consider sharding/partial aggregation when mergeable.

### 21.6. Relying on Processing Order

Runners execute distributedly and may retry. Do not assume records are processed in source order.

### 21.7. Assuming DirectRunner Proves Production Behavior

`DirectRunner` is valuable for testing but does not fully replicate cluster execution, shuffling, autoscaling, checkpointing, or failure behaviors of production runners.

### 21.8. Assuming Every Runner Supports Every Feature

Verify SDK, runner, connector, and state/window feature compatibility before deploying.

## 22. Workflow for Building a Beam Pipeline

1. **Define input/output contracts:** schema, boundedness, timestamps, and delivery guarantees.
2. **Choose source/sink I/O:** connectors, replay, and commit semantics.
3. **Design the graph:** small transforms with clear responsibilities.
4. **Choose keys:** stable join/grouping keys avoiding skew.
5. **Choose windows/triggers:** when processing unbounded data.
6. **Define coders/schemas:** serialization and schema evolution.
7. **Design retries/idempotency:** handle bundle retries and side effects.
8. **Write unit/transform tests:** verify logic on small datasets.
9. **Run on DirectRunner:** verify basic graph execution.
10. **Verify on target runner:** connectors, state, triggers, and deployment.
11. **Measure performance:** shuffle, workers, state, throughput, and latency.
12. **Deploy with observability:** alerts, backlog, watermarks, retries, and sink failures.

Every pipeline should document its runner, options, sources/sinks, keys, windows, coders, delivery semantics, and replay procedures.

## 23. Practice Exercise: Building a Word-Count Pipeline

A system ingests logs from both a batch file and a streaming topic. Both must:
- Lowercase text.
- Split words.
- Drop empty tokens.
- Count occurrences per word.
- For batch, write final results when the source finishes.
- For streaming, emit results in 5-minute windows accepting 2-minute late events.

Design the pipeline and answer:

1. Can the normalize/split/filter transforms be shared across both sources?
2. How do the file and topic PCollections differ in boundedness?
3. Why does streaming counting require windowing?
4. Should you use `Count.perElement` or `GroupByKey` and count manually?
5. Should event timestamps come from log fields or ingest time?
6. How do watermarks and allowed lateness affect results?
7. Which coders fit `String` and `KV<String, Long>`?
8. What can `DirectRunner` verify, and what can it not prove?
9. Which features must the production runner support?
10. Which metrics help detect hot words or slow sinks?

<details>
<summary>Suggested Solution</summary>

The normalize/split/filter transforms can be reused because they describe runner-independent logic. The file is a bounded PCollection; the topic is typically unbounded. Streaming counting requires windows to produce finite results per time interval. `Count.perElement` directly expresses counting and gives the runner opportunities to combine; `GroupByKey` is needed only when processing all values per key together.

Event time should come from the business timestamp inside the log if trustworthy; ingest time fits when business questions concern system arrival time. Watermarks estimate event-time progress; allowed lateness enables updating results after a window emits. Use `StringUtf8Coder` and an appropriate `KV` coder, or let the SDK infer them safely. `DirectRunner` verifies core logic; integration/runner validation is needed for connectors, shuffles, state, autoscaling, and failure behavior. Monitor key frequency, hot keys, shuffle bytes, watermark lag, sink latency, and retries.

</details>

### Self-Check Questions

1. **What is a Pipeline?** A logical graph of sources, transforms, and sinks.
2. **What is a PCollection?** A distributed collection of elements, bounded or unbounded.
3. **What does a PTransform do?** Transforms one or more PCollections into outputs.
4. **What is the role of Pipeline.run?** Submits the graph to a runner for execution.
5. **What does a Runner decide?** How the graph is scheduled and executed on a specific environment.
6. **What costs can GroupByKey incur?** Shuffle, serialization, network, and state.
7. **When should you use Combine?** When partial results can be aggregated and merged with valid semantics.
8. **Why do unbounded aggregations require windows?** To bound data scopes and determine when results emit.
9. **What is the role of a Coder?** Serializes and deserializes elements and keys.
10. **Does DirectRunner replace production runner testing?** No; testing on the target runner is still required.

## 24. Key Terms

| Term | Meaning |
| --- | --- |
| **Apache Beam** | Unified programming model for batch and streaming data processing |
| **Pipeline** | Logical processing graph |
| **PCollection** | Distributed dataset |
| **PTransform** | Data transformation operation |
| **DoFn** | Element-processing function in ParDo |
| **Runner** | Engine/service executing a Beam graph |
| **Bounded** | Finite dataset with a defined end |
| **Unbounded** | Continuous dataset with no fixed end |
| **Coder** | Mechanism for serializing/deserializing data |
| **GroupByKey** | Groups values by key |
| **Combine** | Aggregates data using partial accumulators |
| **Shuffle** | Exchanging data across workers by key |
| **Window** | Grouping data by time intervals or sessions |
| **Watermark** | Estimate of event-time progress |
| **Trigger** | Rule governing when a window emits results |
| **Allowed lateness** | Duration for accepting late-arriving events |
| **DirectRunner** | Local runner for development and testing |
| **DataflowRunner** | Runner for Google Cloud Dataflow |
| **FlinkRunner / SparkRunner** | Runners executing on Apache Flink or Spark |

## 25. Conclusion

Apache Beam lets you describe pipelines as logical graphs relatively independent of the execution engine. Pipelines wire sources, PTransforms, and sinks; PCollections represent bounded or unbounded distributed data; and runners translate the graph into work on specific environments.

To design sound pipelines, understand boundedness, keys, coders, shuffling, windows, watermarks, and source/sink semantics. Choose runners based on environment, feature support, operability, and cost. Use `DirectRunner` for development and logic tests, then validate on the production runner. Properly separating the logical model from execution makes pipelines easier to test, scale, and operate while keeping data semantics explicit.

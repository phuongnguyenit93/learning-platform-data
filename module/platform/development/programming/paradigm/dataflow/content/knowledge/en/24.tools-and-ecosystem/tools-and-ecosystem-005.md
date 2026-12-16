# Distinguishing the Dataflow Model from Google Cloud Dataflow Service

The term “dataflow” can refer to a program design paradigm, a data programming model, or the name of a cloud service. These three concepts are related, yet not synonymous.

The **dataflow programming paradigm** is a way of representing computation as nodes and data flows between them. **Apache Beam** is a programming model and set of SDKs for describing batch or streaming pipelines in a portable way. **Google Cloud Dataflow** is a Google Cloud managed service for executing Apache Beam pipelines, providing a runner and cloud operational infrastructure.

Calling every pipeline running on Google Cloud Dataflow “the dataflow model” confuses architectural concepts, programming APIs, and execution products. Distinguishing them properly helps you choose the right frameworks, runners, deployment platforms, and operational practices.

This lesson belongs to the **Tools and Ecosystem** chapter of the DATAFLOW_PROGRAMMING module. It explains the three conceptual layers, the relationship between Beam and the Dataflow service, batch/stream processing, event time, windowing, execution graphs, operations, security, cost, and a Java example.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the dataflow programming paradigm in terms of graph nodes, edges, and dependencies.
2. Distinguish the general paradigm from frameworks, SDKs, runners, and cloud services.
3. Describe Apache Beam's role in building portable pipelines.
4. Explain how Google Cloud Dataflow executes Beam pipelines as a managed service.
5. Distinguish `PCollection`, `PTransform`, `DoFn`, `Pipeline`, and `Runner`.
6. Recognize bounded data and unbounded data in batch/stream processing.
7. Explain event time, processing time, windows, triggers, watermarks, and late data.
8. Understand why a Beam logical graph does not necessarily map one-to-one to workers or processes.
9. Choose when to use `DirectRunner` for development and when to use a cloud runner for deployment.
10. Evaluate trade-offs in portability, operations, performance, cost, and lock-in.
11. Build a Java Beam example capable of running with the Dataflow runner.
12. Identify requirements for IAM, networking, staging, monitoring, and job lifecycle.

## 2. Three Conceptual Layers to Distinguish

These three layers frequently appear together:

| Layer | Concept | Question It Answers |
| --- | --- | --- |
| Programming paradigm | Dataflow programming | How is a program modeled and executed according to data relationships? |
| Programming model/framework | Apache Beam | Which API does a developer use to describe sources, transforms, windows, and sinks? |
| Managed execution service | Google Cloud Dataflow | Where is the pipeline deployed, provisioned, executed, and monitored? |

### 2.1. The Dataflow Programming Paradigm

Dataflow is a way of representing a program as a graph:
- Nodes represent computations, operators, or stages.
- Edges represent data transmitted between nodes.
- Dependencies express which node needs data from which other node.
- The runtime schedules nodes when inputs are ready and resources permit.

This model can run inside one process, across multiple threads, or on a distributed cluster. It does not require running in the cloud, nor does it require using Apache Beam.

Example order-processing pipeline:

~~~mermaid
flowchart LR
    S["Read orders"] --> V["Validate"]
    V --> E["Enrich customer"]
    E --> A["Aggregate by store"]
    A --> W["Write report"]
~~~

The graph above describes data flow and dependencies. It can be implemented with Java Streams, `CompletableFuture`, Reactive Streams, Apache Beam, or another dataflow framework, depending on required semantics and operational needs.

### 2.2. Apache Beam

Apache Beam provides a unified programming model for describing batch and streaming pipelines:
- `Pipeline` is the top-level processing graph.
- `PCollection` represents a finite or infinite dataset.
- `PTransform` transforms a `PCollection`.
- `DoFn` defines per-element processing logic.
- Windows, triggers, and watermarks describe how time-based data is handled.
- `Runner` executes the pipeline on a specific runtime.

The Beam SDK is the tool developers use to write pipelines. Beam is not synonymous with a specific cluster or cloud service.

### 2.3. Google Cloud Dataflow

Google Cloud Dataflow is a managed service for executing Apache Beam pipelines on Google Cloud infrastructure. The service handles many operational tasks such as:
- Accepting and launching jobs.
- Provisioning and managing workers.
- Coordinating distributed execution.
- Adjusting resources based on configuration and autoscaling capabilities.
- Tracking job status, metrics, and logs.
- Supporting both batch and streaming workflows.

The Dataflow service is one place to run Beam pipelines. It is neither the definition of the dataflow paradigm nor another name for Apache Beam.

## 3. Architecture from Code to Running Service

A Beam pipeline is described in code, turned into a logical graph, and handed to a runner. If `DataflowRunner` is selected, the graph is submitted to Google Cloud Dataflow for execution.

~~~mermaid
flowchart TD
    A["Java application code"] --> B["Apache Beam SDK"]
    B --> C["Pipeline graph<br/>PCollection + PTransform"]
    C --> R{"Selected runner"}
    R --> D["DirectRunner<br/>local execution"]
    R --> F["Flink / Spark runner"]
    R --> G["DataflowRunner"]
    G --> S["Google Cloud Dataflow service"]
    S --> W["Managed workers"]
    W --> O["External sinks"]
~~~

Distinguish clearly:
- Code is how the developer describes the pipeline.
- The Beam graph is the pipeline's logical model.
- The runner translates the graph into an execution plan tailored to the engine.
- The Dataflow service operates jobs and workers in the cloud.

One transform in code does not necessarily become a separate process or worker. The runner can optimize the graph, fuse compatible transforms, and split stages at shuffles or other required boundaries.

## 4. Apache Beam and Google Cloud Dataflow Are Not One Product

| Criterion | Apache Beam | Google Cloud Dataflow |
| --- | --- | --- |
| Nature | Open-source programming model and SDK | Managed cloud service/runner |
| Role | Describes pipelines | Executes and operates pipelines |
| Developer API | Java, Python, Go SDKs and Beam abstractions | Uses Beam SDK alongside Dataflow runner configuration |
| Runtime | Does not prescribe a single engine | Execution infrastructure managed by Google Cloud |
| Portability | Runs across compatible runners | Beam pipelines executed using `DataflowRunner` |
| Infrastructure | Depends on runner | Workers and resources on Google Cloud |
| Operations | Depends on selected runner | Built-in job management, monitoring, and autoscaling |
| Lock-in | Model aims for portability, though connectors and features may vary | Coupled to Google Cloud services, IAM, storage, networking, and integrations |

### 4.1. Where Can Beam Run?

A Beam pipeline can be executed by multiple runners:
- `DirectRunner` serves local development and testing; it does not fully represent production distributed performance or semantics.
- Flink Runner uses Apache Flink as the execution engine.
- Spark Runner uses Apache Spark as the execution engine.
- Dataflow Runner submits the pipeline to Google Cloud Dataflow.

Not all runners support every capability, connector, or feature identically. Check capability matrices and SDK/runner versions before relying on a specific feature.

### 4.2. The Dataflow Service Does Not Replace the Beam SDK

Developers must still describe:
- Sources and sinks.
- Transform logic.
- Keys and grouping.
- Windows and triggers.
- Error handling.
- Schemas and serialization.

Dataflow manages the execution environment and job operations. It does not infer business meaning from data or automatically design a correct pipeline.

## 5. Key Abstractions in Apache Beam

| Abstraction | Meaning | Example |
| --- | --- | --- |
| Pipeline | Overall processing graph | Order processing |
| PCollection<T> | Dataset processed through the graph | `PCollection<Order>` |
| PTransform | Transformation from input to output | `ParDo`, `GroupByKey`, `Count` |
| DoFn | Element processing logic inside `ParDo` | `ValidateOrderFn` |
| PBegin/PDone | Start or end boundary of a transform | Read/write boundary |
| PipelineOptions | Configuration for creating and running a pipeline | Project, region, runner |
| Runner | Component that executes the graph | `DirectRunner`, `DataflowRunner` |

### 5.1. PCollection Is Not a List

`PCollection` is a distributed abstraction and should not be treated like an in-memory collection inside a single JVM.

A `PCollection` may:
- Be split into multiple bundles/partitions.
- Be processed across multiple workers.
- Contain bounded or unbounded data.
- Carry a windowing strategy and coder/schema.
- Be materialized or streamed across stages depending on the runner.

Avoid iterating through an entire `PCollection` with a `List` mindset if doing so requires pulling all data into one process. Use distributed transforms such as `Combine`, `GroupByKey`, or `ParDo`.

### 5.2. PTransform Expresses a Transformation

A `PTransform` takes an input abstraction and produces an output abstraction. A pipeline typically chains multiple transforms:

~~~mermaid
flowchart LR
    A["PCollection<Order>"] --> B["Filter valid"]
    B --> C["Map to store key"]
    C --> D["Combine per key"]
    D --> E["PCollection<StoreTotal>"]
    E --> F["Write sink"]
~~~

The logical graph lets the runner analyze dependencies and optimize execution. Developers should express transforms with clear semantics and avoid unmanaged hidden side effects.

## 6. Bounded and Unbounded Data

Beam distinguishes finite and infinite data:

- **Bounded PCollection:** has a finite set of elements, such as a closed CSV file or a historical dataset.
- **Unbounded PCollection:** data continues arriving over time, such as messages from Pub/Sub or events from Kafka.

| Aspect | Bounded | Unbounded |
| --- | --- | --- |
| Source completion | Determinable | Not necessarily bounded |
| Common model | Batch | Streaming |
| Output | Finalizable once input completes | Updatable per window/trigger |
| Challenges | Throughput, shuffle, memory, skew | Event time, watermarks, late data, state, and backpressure |
| Example | Analyzing yesterday's order file | Counting incoming orders in real time |

Batch and streaming are not two entirely separate programming paradigms in Beam. The same model describes both bounded and unbounded collections, even though semantics and operations differ.

## 7. Windowing and Event Time in Streaming

With streaming data, the question is not only when an event was received, but also which business timestamp it belongs to.

Concepts:
- **Event time:** when the event actually occurred according to its event timestamp.
- **Processing time:** when the system processes the event.
- **Window:** groups events by a time interval or rule.
- **Watermark:** an estimate of event-time completion progress.
- **Trigger:** the rule for emitting window results.
- **Late data:** events arriving after the system has passed the relevant event-time threshold.

For example, a dashboard counts orders per minute. An order occurs at 10:02 but reaches the system at 10:05:
- Grouped by processing time, the order falls into minute 10:05.
- Grouped by event time, the order belongs to window 10:02.
- Watermarks and allowed lateness decide to what extent late events are accepted and update results.

~~~mermaid
flowchart TD
    E["Incoming events"] --> T["Assign event timestamps"]
    T --> W["Window by event time"]
    W --> M["Watermark / trigger"]
    M --> A["Aggregate window"]
    A --> S["Emit result or update"]
    L["Late event"] --> W
~~~

### 7.1. Fixed, Sliding, and Session Windows

- Fixed window: divides time into non-overlapping intervals, e.g., every minute.
- Sliding window: overlapping intervals, e.g., 5 minutes sliding every minute.
- Session window: groups events based on inactivity gaps between events of the same key.

Choose windows based on the business question. The same event can appear in multiple sliding windows, affecting aggregation counts and cost.

### 7.2. A Watermark Is Not an Exact Clock

A watermark is an estimate of source or runtime event-time progress. It does not strictly guarantee that all events before that timestamp have arrived. Late events can still arrive depending on the source and policy.

If results need corrections, the sink must support updates/upserts or delta representations. Do not write every trigger firing as a brand-new row without a merge strategy, or totals may be double-counted.

## 8. Keys, Grouping, Shuffling, and Aggregation

A pipeline often groups data by key, such as total revenue per store. In Beam, data can be represented as `KV<K, V>` and processed with `GroupByKey` or `Combine`.

- `GroupByKey` collects values sharing the same key.
- `CombinePerKey` aggregates by key and lets the runner perform partial combining when the operation's contract permits.
- Shuffling may transfer data over the network to bring matching keys to the same processing location.

~~~mermaid
flowchart LR
    A["Worker A<br/>store-1: 10, 20"] --> C["Local partial combine"]
    B["Worker B<br/>store-1: 30"] --> D["Local partial combine"]
    C --> X["Shuffle by key"]
    D --> X
    X --> R["Final combine"]
    R --> O["store-1: 60"]
~~~

When designing a `CombineFn`, ensure accumulators merge according to the contract. If a calculation is order-dependent or non-associative, partial states cannot be split and merged arbitrarily.

### 8.1. The Dataflow Service and Shuffling

In a distributed job, shuffling is a resource-intensive boundary because data must be redistributed by key or partition. Runners can optimize partial aggregation, fusion, and stage boundaries, yet developers still must watch:
- Key cardinality.
- Hot keys and skew.
- Accumulator size.
- Shuffle bytes.
- Worker CPU/memory.
- Downstream wait times.

Not every transform triggers a network shuffle. Inspect the execution graph and job metrics to observe actual boundaries.

## 9. Java Example: Word Count with Apache Beam

The batch example below:
1. Reads a text file.
2. Splits lines into words.
3. Counts occurrences of each word.
4. Writes results.

~~~java
import java.util.Locale;

import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.io.TextIO;
import org.apache.beam.sdk.options.PipelineOptionsFactory;
import org.apache.beam.sdk.options.PipelineOptions;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.DoFn;
import org.apache.beam.sdk.transforms.MapElements;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.values.PCollection;
import org.apache.beam.sdk.values.TypeDescriptors;

public class BeamWordCount {
    static class Tokenize extends DoFn<String, String> {
        @ProcessElement
        public void process(
                @Element String line,
                OutputReceiver<String> output) {

            for (String word :
                    line.toLowerCase(Locale.ROOT).split("\\W+")) {
                if (!word.isBlank()) {
                    output.output(word);
                }
            }
        }
    }

    public static void main(String[] args) {
        PipelineOptions options =
            PipelineOptionsFactory.fromArgs(args)
                .withValidation()
                .as(PipelineOptions.class);

        Pipeline pipeline = Pipeline.create(options);

        PCollection<String> lines = pipeline.apply(
            "Read input",
            TextIO.read().from("gs://BUCKET/input.txt")
        );

        PCollection<String> words = lines.apply(
            "Tokenize lines",
            ParDo.of(new Tokenize())
        );

        PCollection<String> counts = words
            .apply("Count each word", Count.perElement())
            .apply(
                "Format counts",
                MapElements.into(TypeDescriptors.strings())
                    .via(kv -> kv.getKey() + ": " + kv.getValue())
            );

        counts.apply(
            "Write output",
            TextIO.write()
                .to("gs://BUCKET/output/word-count")
                .withSuffix(".txt")
        );

        pipeline.run();
    }
}
~~~

This is a Beam pipeline; it is not bound to a specific runner yet. The runner is chosen via `PipelineOptions` or deployment configuration. To run on Google Cloud Dataflow, use `DataflowRunner` and `DataflowPipelineOptions`.

### 9.1. Selecting DataflowRunner

Minimum configuration typically includes:
- Project ID.
- Region.
- Temporary/staging location on Cloud Storage.
- Runner class.
- Required IAM permissions for the job execution account.

Example runner configuration:

~~~java
import org.apache.beam.runners.dataflow.DataflowRunner;
import org.apache.beam.runners.dataflow.options.DataflowPipelineOptions;
import org.apache.beam.sdk.Pipeline;
import org.apache.beam.sdk.options.PipelineOptionsFactory;

DataflowPipelineOptions options =
    PipelineOptionsFactory.fromArgs(args)
        .withValidation()
        .as(DataflowPipelineOptions.class);

options.setRunner(DataflowRunner.class);
options.setProject("PROJECT_ID");
options.setRegion("REGION");
options.setTempLocation("gs://BUCKET/dataflow-temp");

Pipeline pipeline = Pipeline.create(options);
// Declare transforms on pipeline.
pipeline.run();
~~~

Bucket name, project, and region are environment values to be supplied. Never commit credentials into source code. Dataflow jobs use service accounts and IAM permissions to access sources, sinks, staging, and related resources.

### 9.2. Running Locally with DirectRunner

During development, you can use `DirectRunner` to verify pipeline logic on small data. Switch the runner to `DirectRunner` and use local files or test sources.

`DirectRunner` is useful for:
- Verifying transform logic.
- Unit testing `DoFn` and `CombineFn`.
- Catching basic schema/coder issues.
- Running small pipelines during development.

`DirectRunner` does not prove that the pipeline will exhibit identical performance, scaling, shuffling behavior, or runtime semantics on the Dataflow service. Integration tests and trial jobs in an appropriate cloud environment are necessary.

## 10. Streaming Pipeline with Pub/Sub and Windows

A streaming example might read messages from Pub/Sub, parse them into timestamped events, group by window, and count occurrences.

~~~java
import org.apache.beam.sdk.io.gcp.pubsub.PubsubIO;
import org.apache.beam.sdk.transforms.Count;
import org.apache.beam.sdk.transforms.ParDo;
import org.apache.beam.sdk.transforms.WithKeys;
import org.apache.beam.sdk.transforms.windowing.FixedWindows;
import org.apache.beam.sdk.transforms.windowing.Window;
import org.apache.beam.sdk.values.KV;
import org.apache.beam.sdk.values.PCollection;
import org.joda.time.Duration;

PCollection<String> messages = pipeline.apply(
    "Read events",
    PubsubIO.readStrings()
        .fromSubscription(
            "projects/PROJECT_ID/subscriptions/orders-sub"
        )
);

PCollection<OrderEvent> events = messages.apply(
    "Parse events",
    ParDo.of(new ParseOrderEvent())
);

PCollection<KV<String, Long>> countsPerMinute = events
    .apply(
        "Window by event time",
        Window.into(
            FixedWindows.of(Duration.standardMinutes(1))
        )
    )
    .apply(
        "Key by store",
        WithKeys.of((OrderEvent event) -> event.storeId())
    )
    .apply("Count by store", Count.perKey());
~~~

This example illustrates the transforms; in a real application you must define `OrderEvent`, `ParseOrderEvent`, a timestamp policy, and a sink. `ParseOrderEvent` must emit `OrderEvent` with the event timestamp extracted from the payload (e.g., via `outputWithTimestamp`) before windowing. Otherwise, windowing may use a default timestamp unsuitable for business logic. `Count.perKey` counts events per store within each window; to compute total revenue, map to `KV<storeId, amount>` and use `Combine.perKey` with an appropriate addition function.

### 10.1. Triggers and Allowed Lateness

A window alone does not fully determine when results are emitted. Triggers specify when panes emit; allowed lateness defines how long the system continues accepting late-arriving events for windows past the watermark.

A dashboard might emit early results and update them as late events arrive. A financial report might require a stricter data cutoff policy and an explicit correction workflow.

### 10.2. Streaming State and Timers

Some operations keep per-key state or set timers. State has a lifecycle and cost:
- State size grows with high key cardinality.
- TTL/cleanup must match business requirements.
- Event-time timers and processing-time timers have different semantics.
- Rescaling and recovery require saving/restoring state.
- Late data can update state after prior emissions.

Do not keep state forever simply because the source is unbounded.

## 11. From Beam Graph to Execution Graph

The Beam graph is a logical model. The runner may optimize it into an execution graph different from the initial code structure.

Optimizations may include:
- Fusion: merging transforms that can run within the same stage.
- Partial aggregation: local combining before shuffling.
- Parallelization: splitting bundles and distributing across workers.
- Shuffling: repartitioning data by key.
- Scheduling: scheduling stages based on dependencies and resources.

Therefore:
- One transform does not necessarily correspond to one worker.
- One worker may execute multiple fused transforms.
- One stage may span multiple workers.
- The number of nodes in code does not tell you the exact process count or network cost.

When investigating performance, inspect the runner's execution/job graph and metrics instead of inferring from lines of code.

## 12. How Does Google Cloud Dataflow Manage Jobs?

At a high level, the job lifecycle consists of:

1. The developer creates a Beam pipeline and configures the Dataflow runner.
2. The client validates options, packages dependencies, and submits the job.
3. The Dataflow service receives the job and prepares the execution environment.
4. Workers are provisioned according to configuration and autoscaling policies.
5. The runner distributes bundles/stages to workers.
6. Workers read sources, execute transforms, and write sinks.
7. The service collects status, metrics, and logs, and coordinates lifecycle.
8. The job completes, fails, drains, or is canceled upon request.

~~~mermaid
sequenceDiagram
    participant App as Beam application
    participant API as Dataflow service
    participant W as Managed workers
    participant S as Source / Sink
    App->>API: Submit pipeline graph
    API->>API: Validate and prepare job
    API->>W: Provision and schedule
    W->>S: Read input
    W->>W: Execute transforms
    W->>S: Write output
    W-->>API: Progress and metrics
    API-->>App: Job status
~~~

Exact steps depend on job type, runner configuration, connectors, and Dataflow features used. This model distinguishes responsibilities of the Beam application from those of the execution service.

## 13. Autoscaling and Resource Management

Dataflow can adjust worker counts based on workload and autoscaling settings. This helps adapt to throughput changes, though it does not eliminate source limits, sink limits, or hot keys.

Influencing factors include:
- Number and size of bundles.
- Worker CPU and memory.
- Transform parallelism.
- Shuffle volume.
- Key skew.
- Throughput of Pub/Sub, BigQuery, databases, or APIs.
- Quota and network limits.
- Worker startup and scaling lag.

### 13.1. Autoscaling Does Not Fix Hot Keys

If one key dominates the data and all records for that key pass through a single aggregation state, adding workers cannot split work under those semantics. Salting, two-stage aggregation, or redesigning partition keys may be required when the operation is mergeable.

### 13.2. Scale Sources and Sinks Alongside the Pipeline

Workers may process faster than the source supplies data or the sink accepts output. In that case, the bottleneck lies outside the workers. Monitor lag, retries, throttling, and throughput on each connector.

Do not continually scale up workers when a database is already hitting connection or quota limits; doing so can worsen downstream load.

## 14. Reliability, Retries, and Side Effects

A distributed pipeline can experience:
- Worker restarts.
- Network timeouts.
- Source redelivery.
- Temporarily unavailable sinks.
- Bundle retries.
- Job updates or drains.
- Duplicate events.

Therefore, transforms should avoid uncontrolled side effects. If a `DoFn` calls a payment API, retries can trigger duplicate business actions.

Design approaches:
- Use stable idempotency keys.
- Write outputs using upserts or appropriate transactions.
- Separate validation and computation from side effects.
- Route failed records to a dead-letter path when business rules permit.
- Define retry policies and maximum attempt limits.
- Monitor duplicates, retries, and sink failures.

Do not infer end-to-end exactly-once solely because a runner supports a given processing guarantee. Sources, transforms, sinks, and external side effects each have their own semantics. Verify the actual guarantee across the entire data path.

## 15. Testing and Developing Pipelines

Test in multiple layers:

| Test Type | Goal |
| --- | --- |
| DoFn unit test | Verify processing logic for individual records |
| CombineFn unit test | Verify accumulators and merging |
| Pipeline test | Verify transform chains with small datasets |
| Window/trigger test | Verify event time, late data, and panes |
| Serialization/coder test | Verify schemas and encode/decode behavior |
| Integration test | Verify real sources/sinks or emulators |
| Runner test | Validate the pipeline on the target runner |
| Load test | Measure throughput, latency, skew, and resources |

`DirectRunner` supports fast feedback loops but does not replace integration testing on Dataflow. Issues such as IAM, quotas, networking, worker startup, shuffling, and autoscaling can only be thoroughly validated in a near-production environment.

### 15.1. Testing CombineFn Correctness

When a `CombineFn` is split partially and merged in varying orders, verify:
- Identity accumulator.
- Merging two accumulators.
- Merging across different groupings.
- Result consistency with the contract.
- Overflow and precision.
- Empty input.

### 15.2. Testing Late Data

Generate events with old event timestamps but recent processing times. Verify watermarks, triggers, allowed lateness, and sink updates. Do not test solely with events arriving in monotonic timestamp order.

## 16. Monitoring and Operations

A Dataflow job needs observability at both the pipeline and individual transform levels.

Key metric groups:
- Job state and worker count.
- Element throughput.
- System lag or data freshness.
- Processing latency.
- CPU/memory utilization.
- Shuffle bytes and shuffle time.
- Bundle processing time.
- Failed/retried bundles.
- User counters and distributions.
- Source backlog and sink throttling.

Logs should include job ID, transform name, safe key/partition context, and correlation ID. Avoid logging full sensitive payloads or secrets.

### 16.1. Finding Bottlenecks via the Graph

When a pipeline slows down:
1. Identify stages with high processing time or backlog.
2. Check whether the source is supplying data fast enough.
3. Check shuffling and skew.
4. Check worker CPU/memory.
5. Check sink throttling.
6. Check retries, exceptions, and hot keys.
7. Change one factor at a time and re-measure.

Do not assume adding workers is the first fix. The bottleneck may be a non-parallelizable transform or an external system.

## 17. Security and Access Permissions

A Dataflow job often accesses several resources:
- Cloud Storage for staging/temp or files.
- Pub/Sub for streaming sources/sinks.
- BigQuery or storage/databases for output.
- Artifact/container registries or dependency locations.
- Networks/VPCs and private endpoints.

Distinguish between:
- The identity of the user submitting the job.
- The service account workers run under.
- Read/write permissions on sources/sinks.
- Permissions to read artifacts and write staging/temp.
- Permissions to manage jobs and view logs/metrics.

Apply least privilege, use dedicated service accounts, manage secrets via a secret manager, and avoid storing raw credentials in `PipelineOptions` or source code.

## 18. Costs and Trade-Offs of Google Cloud Dataflow

A managed service reduces cluster administration overhead, but does not eliminate infrastructure costs.

Cost factors can include:
- Worker compute and runtime duration.
- Memory/CPU configuration.
- Shuffle and data movement.
- Staging/temp storage.
- Streaming-specific resources or engine options.
- Network transfer.
- Logging, monitoring, and source/sink services.
- Idle jobs or workers held longer than needed.

### 18.1. When Is Dataflow a Good Fit?

- Batch or streaming pipelines needing distributed execution.
- Organizations already on Google Cloud integrating with Pub/Sub, BigQuery, and Cloud Storage.
- Wanting to reduce the burden of self-managing clusters/workers.
- Needing managed autoscaling and job monitoring.
- Wanting Beam's portable model alongside Dataflow as the production runner.

### 18.2. When to Consider Alternatives?

- Small workloads that run simply inside a single application.
- Organizations requiring deep control over the runtime/cluster that already operate Flink or Spark.
- Pipelines depending on connectors or features available only on another runner.
- Latency, network topology, or deployment requirements incompatible with a managed service.
- Managed service pricing does not fit the workload or usage pattern.

Evaluate based on workload, operational skills, portability, feature support, latency, throughput, security, and total cost. Do not choose a product simply because its name matches an architectural concept.

## 19. Comparison Table: Dataflow Paradigm, Beam, and Cloud Dataflow

| Question | Dataflow Paradigm | Apache Beam | Google Cloud Dataflow |
| --- | --- | --- | --- |
| What is it? | Design/execution paradigm | Programming model and SDK | Managed execution service |
| Is it a cloud product? | No | Not necessarily | Yes |
| Does it have a Java API? | No single API | Has Beam Java SDK | Uses Beam SDK with Dataflow runner |
| Does it have a graph? | Yes, conceptually | Has a pipeline graph | Executes the runner-planned graph |
| Batch/stream? | Depends on system | Bounded/unbounded model | Supports batch and streaming pipelines |
| Manages workers? | Decided by runtime | Decided by runner | Managed service |
| Can it run locally? | Yes | `DirectRunner` | Not the goal of the managed service |
| Portability? | Product-independent | Multiple runners, though features vary | Tied to Google Cloud runtime and integrations |

## 20. Common Misconceptions

| Misconception | Reality | Correction |
| --- | --- | --- |
| The dataflow paradigm is Google Cloud Dataflow | One is a paradigm, the other is a service | Separate architecture from product |
| Beam and Dataflow are the same thing | Beam describes pipelines; Dataflow runs them | Separate SDK from runner |
| Every Beam pipeline runs identically everywhere | Runner capabilities and semantics can differ | Check the capability matrix |
| `PCollection` is a `List` | `PCollection` is a distributed bounded/unbounded abstraction | Use distributed transforms |
| One transform equals one worker | Runners may fuse and optimize the graph | Inspect the execution graph |
| Autoscaling always solves slowness | Hot keys, sink throttling, and source lag can still bottleneck | Identify the actual bottleneck |
| Event time equals processing time | Events can arrive late or out of order | Use timestamps, watermarks, and window policies |
| Retries mean no duplicates | External side effects can be invoked again | Idempotency and transactions |
| `DirectRunner` proves production behavior | Local runner does not fully simulate distributed execution | Integration/load test on the target runner |
| Managed services need no operations | Still require IAM, monitoring, quotas, cost, and schema management | Establish operational ownership |

## 21. Practice Exercise

An e-commerce platform receives `OrderCreated` events from Pub/Sub and needs to compute per-store revenue every minute and write results to BigQuery. The development team is considering Java Beam and Google Cloud Dataflow.

Requirements:

1. Explain which parts of the solution belong to the dataflow paradigm, Apache Beam, and Cloud Dataflow.
2. Draw the graph from the Pub/Sub source through parsing, validation, event-time windowing, and aggregation to the BigQuery sink.
3. Determine whether the `PCollection` is bounded or unbounded.
4. Select the event timestamp and explain the difference between event time and processing time.
5. Design an appropriate 1-minute fixed window, watermark, trigger, and allowed lateness.
6. Choose between `CombinePerKey` and `GroupByKey` with manual reduction; explain trade-offs.
7. Explain how to handle late-arriving events after the dashboard has already received an initial result.
8. Propose an idempotency/upsert policy at the sink to handle retries.
9. Identify IAM/service account permissions needed for the source, sink, and staging.
10. Propose metrics to detect source backlogs, hot keys, shuffle bottlenecks, and sink throttling.
11. Describe how to run unit tests with `DirectRunner` followed by integration tests on Dataflow.
12. Compare the Dataflow service with Flink runner if the organization wants to self-manage the runtime.

### Reference Hints

- The dataflow paradigm is the data graph; Beam is the SDK/model; Dataflow service is the managed runner on Google Cloud.
- Pub/Sub creates an unbounded `PCollection`; event timestamps must be assigned before windowing.
- A 1-minute window groups by event time; watermarks and allowed lateness govern late-event handling.
- `CombinePerKey` fits mergeable aggregations; `GroupByKey` is needed when processing all values per key together.
- Late events can produce updates/corrections; the sink needs upsert or delta semantics.
- Retries can repeat side effects; use idempotency keys and transactions/upserts.
- IAM requires least privilege for the worker service account and corresponding resources.
- Metrics must track throughput, lag, shuffling, skew, worker resources, retries, and sink latency.
- `DirectRunner` enables fast testing; Dataflow integration tests verify cloud/runtime behavior.
- Flink runner fits when self-managing the engine or infrastructure; compare both operations and feature support.

## 22. Key Takeaways

- The dataflow programming paradigm models computation as graph nodes, edges, and data dependencies.
- Apache Beam is a unified programming model/SDK for batch and streaming pipelines.
- Google Cloud Dataflow is a managed service/runner executing Beam pipelines on Google Cloud.
- Beam pipelines can run on multiple runners; capabilities and semantics may differ.
- `PCollection` is not a `List`; it represents distributed data, bounded or unbounded.
- `PTransform` and `DoFn` describe transformations; the runner creates the execution plan and optimizes the graph.
- Streaming requires event time, processing time, windows, triggers, watermarks, and late-data policies.
- `CombinePerKey`, `GroupByKey`, and shuffling impact performance, memory, and network usage.
- Autoscaling does not automatically solve hot keys, sink throttling, or source bottlenecks.
- Retries and processing guarantees do not automatically make external side effects exactly-once; idempotency/transactions are required.
- `DirectRunner` is useful for local tests, but does not replace integration tests on Dataflow.
- Managed services still require managing IAM, service accounts, networking, quotas, monitoring, and costs.

When selecting technology, clarify **whether you are choosing a programming model, a pipeline-description SDK, or an execution service**. The dataflow paradigm guides thinking about dependencies; Beam provides a portable way to express pipelines; Google Cloud Dataflow provides a managed environment to operate them.

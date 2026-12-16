# Dataflow Languages and Visual Programming Tools

## Lesson Objectives

In **Dataflow Programming**, a program is described in terms of computations and data dependencies. An operator can only execute when its required input data is ready; its output is passed to dependent operators. This representation can appear as a specialized programming language, a visual diagram, an analytics workflow, or a graph-building API.

The dataflow ecosystem is broad. There are synchronous languages such as Lustre, graphical programming environments such as LabVIEW, flow-based tools such as Node-RED and Apache NiFi, analytics workflows such as KNIME and Orange, and distributed APIs/runtimes such as Apache Beam and Apache Flink. They share the core idea of graphs and data flows, yet differ in semantics, scheduling, state, reliability, and deployment environments.

After this lesson, learners can:

- Distinguish between dataflow languages, flow-based models, visual programming tools, and execution runtimes.
- Explain how nodes, ports, wires/edges, and dependencies represent a program.
- Identify semantics such as push/pull, synchronous/asynchronous, batch/stream, and event-time.
- Compare representative ecosystems: Lustre/Signal, LabVIEW, Node-RED, Apache NiFi, KNIME, Orange, Beam, and Flink.
- Choose tools based on data type, latency, throughput, state, backpressure, and deployment.
- Design graphs with clear data types, error branches, state, and operational observability.
- Manage versioning, testing, configuration, credentials, and safe flow deployment.
- Avoid confusing a visual editor, an execution engine, and a data transport protocol.

## 1. What Are Dataflow Languages and Visual Programming?

A dataflow program can be represented as a graph:

\[
G = (V, E)
\]

Where V represents the nodes that perform computations, and E represents the edges that transmit data or express dependencies. A node can be a function, operator, actor, processor, widget, or specialized computational block. An edge can carry records, batches, tensors, events, or intermediate values.

~~~mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> T["Transform"]
    T --> A["Aggregate"]
    A --> O["Output"]
~~~

Instead of specifying instructions one by one in sequential order, the designer describes which computations data must pass through and the dependencies between them. The runtime decides when a node is eligible to run, which nodes can run in parallel, and how data is buffered or forwarded.

### Dataflow Languages

A dataflow language provides formal syntax or rules for describing graphs, dependencies, and execution semantics. The language may:

- Use expressions and connection declarations instead of explicit control loops.
- Describe streams with clocks, events, or tokens.
- Declare nodes, ports, channels, and data types.
- Allow a compiler to analyze dependencies and generate an execution schedule.
- Enforce timing, synchronization, or determinism constraints.

Lustre and Signal are examples of synchronous dataflow languages used to describe reactive systems over time. They are not general-purpose drag-and-drop tools for every kind of workflow.

### Visual Dataflow Programming

Visual programming represents a program as nodes and connections on a canvas. Users drag nodes onto the diagram, configure properties, and wire output ports to input ports. The diagram becomes an intuitive way to create or edit a program.

Example:

~~~mermaid
flowchart TD
    I["Input event"] --> F["Filter valid"]
    F --> M["Map fields"]
    M --> B{"Branch"}
    B --> D["Database"]
    B --> N["Notification"]
~~~

A visual editor helps make data flows and dependency structures visible. However, a neat diagram does not by itself guarantee that the graph has correct semantics, backpressure, or failure recovery.

### Flow-Based Programming

Flow-based programming (FBP) views a program as a network of independent processes communicating by messages over buffered connections. Processes typically have input ports and output ports; a network definition connects the ports into a system.

Some modern tools adopt an approach close to FBP, though they may add event handling, workflow orchestration, or data integration. Not every visual workflow is FBP in the strict academic sense.

### Four Concepts to Distinguish

| Concept | Role | Examples |
|---|---|---|
| Dataflow language/model | Defines how dependencies and semantics are described | Lustre, Signal |
| Visual editor | Interface for creating and editing graphs | LabVIEW, Node-RED editor, KNIME |
| Workflow/flow runtime | Executes nodes, queues, schedules, and state | Node-RED runtime, NiFi runtime |
| Distributed processing API/runtime | Describes and executes graphs across multiple machines | Apache Beam SDK/runners, Apache Flink |

A single product may encompass multiple layers. For example, a tool might include both a visual editor and a runtime. When evaluating tools, ask clearly which part defines the graph, which part executes the graph, and which part stores state.

## 2. How a Visual Dataflow Graph Works

### Nodes and Operators

A node represents a computation or action:

- Reading data from a source.
- Validating a schema or condition.
- Transforming fields.
- Calling an API or querying a database.
- Grouping and aggregating data.
- Writing results or emitting events.

A node should have a single, understandable responsibility. A node that does too many things makes the graph hard to test, observe, and reuse.

### Ports and Types

Ports define the data entering or leaving a node. Ports can have static types, schemas, or contracts checked only at runtime.

For example, a Normalize node might have:

~~~text
Input:
  RawOrder

Output:
  NormalizedOrder
  ValidationError
~~~

If node A's output is incompatible with node B's input, the graph needs an explicit adapter or transformation. You should not rely on implicit type coercion or assumptions about fields.

### Edges, Connections, and Channels

An edge represents a data transfer relationship between two ports. Depending on the runtime, an edge may be:

- A direct call or dependency within the same process.
- An in-memory queue.
- A message channel.
- A network connection.
- A partitioned stream or durable log.

An edge needs a contract covering type, ordering, capacity, delivery, timeouts, and error propagation. Keeping the same node diagram while changing an edge from a synchronous call to a buffered queue can alter concurrency and failure behavior.

### Dependencies and Scheduling

In a data-dependency graph, a node can run when its required inputs are ready. Two nodes with no dependency between them can run concurrently if the runtime and resources allow.

~~~mermaid
flowchart TD
    A["Read A"] --> C["Join"]
    B["Read B"] --> C
    C --> D["Calculate"]
~~~

The Calculate node must wait for both A and B according to Join semantics. However, Read A and Read B can start concurrently.

### State in a Graph

Some nodes do not merely transform each record independently; they also maintain state:

- Counters or accumulators.
- Window aggregations.
- Caches or lookup state.
- Join state between two streams.
- Model or session state.

State requires an owner, key, lifecycle, checkpointing, and recovery rules. A visual editor might display only a single Aggregate node, while the runtime must manage the underlying state.

## 3. Semantics to Check Before Choosing a Tool

A product name or canvas layout does not fully tell you how a program executes. You must examine the following semantics.

### Push and Pull

| Model | How It Works | Examples |
|---|---|---|
| Push | Producer emits data when an event occurs or when ready | Event callbacks, message delivery |
| Pull | Consumer requests the next piece of data | Iterators, demand requests |
| Hybrid | Runtime coordinates push internally and pull/demand at boundaries | Many stream runtimes |

Push reacts quickly to events, but requires control when the producer is faster than the consumer. Pull gives the consumer control over pacing, though it may require polling or a demand protocol.

### Synchronous and Asynchronous

A synchronous node typically completes its call before the caller proceeds. An asynchronous node may return before the operation finishes and signal the result later.

Async does not automatically mean parallel. You need to know which executor, scheduler, and resource pool execute the node.

### Batch and Stream

- Batch processes finite datasets, typically with clear start/end boundaries.
- Stream processes continuous data or data without a predetermined end time.
- Some systems support both, yet semantics for windows, state, replay, and completion still must be declared.

### Event Time and Processing Time

Event time is when an event occurred according to the data's timestamp. Processing time is when the runtime processes the event. With late-arriving data or multiple timezones, these two times can differ.

### Backpressure and Buffering

Determine:

- Do buffers reside on nodes or edges?
- Is capacity bounded by record count, bytes, or both?
- When full, does the producer block, pause, reject, spill, or drop?
- Is consumer demand propagated upstream?
- Are retry queues bounded?

Having many connections in a visual graph does not mean every connection implements proper backpressure. You must read the runtime semantics.

### Delivery and Failure

Check whether the runtime supports—or requires the application to build:

- At-most-once, at-least-once, or transactional semantics.
- Retries, dead-lettering, and replay.
- Checkpointing and state recovery.
- Idempotent sinks.
- Cancellation and graceful shutdown.
- Per-record error routing versus failing the entire graph.

## 4. Synchronous Dataflow Languages: Lustre and Signal

### Lustre

Lustre is a synchronous dataflow language used to describe reactive systems. Programs are modeled as flows of values over a logical clock; computations define relationships between values across time steps.

Characteristics:

- Data is described as synchronous streams.
- Nodes/operations define relationships between streams.
- Clocks and sampling are key parts of the semantics.
- The compiler can analyze determinism and dependencies.
- Suited for control/reactive systems with strict timing and reliability requirements.

Lustre is commonly referenced in the embedded and safety-critical systems ecosystem. It is a language with specialized semantics; it should not be equated with an ordinary drag-and-drop workflow editor.

### Signal

Signal is a synchronous/polychronous dataflow language that allows describing streams with different clocks and synchronization relations. It is useful when a system has multiple activities operating at different rates or timing conditions.

Key concepts include:

- Value streams.
- Clocks and data-presence conditions.
- Synchronization relationships between streams.
- Stream transformations and combinations.

### When Do You Need a Synchronous Dataflow Language?

- Control systems with clear periodic cycles.
- When timing and determinism analysis is required.
- When you want compiler support for dependency checking.
- When timing or ordering errors could cause severe consequences.

If the problem is API orchestration or flexible data integration, a workflow runtime is usually more appropriate than a specialized synchronous language.

## 5. LabVIEW: Graphical Dataflow Programming

**LabVIEW** from National Instruments is a graphical programming environment in which programs are typically built using block diagrams and wires.

### Execution Model

- Functions or subVIs are nodes.
- Wires carry data and represent dependencies.
- A node can execute once all required input data is ready.
- Independent nodes can be executed in parallel by the runtime when conditions permit.
- Shift registers and loops support state across iterations.

### Strengths

- Intuitive for measurement, device control, and instrumentation.
- Integrates hardware, acquisition, and visualization in the same environment.
- Easy to inspect signal flows and dependencies.
- Suited for engineers connecting software to physical devices.

### Points to Watch

- Large graphs can become hard to read if layout and subVIs are not well organized.
- State, race conditions, and timing still require careful design.
- Depends on drivers, hardware, runtime, and environment versions.
- Deterministic real-time behavior must be verified for the exact target and configuration; an ordinary block diagram does not automatically guarantee hard deadlines.

### Usage Example

A temperature measurement system might consist of:

~~~mermaid
flowchart LR
    D["DAQ device"] --> C["Convert voltage to temperature"]
    C --> F["Filter noise"]
    F --> T["Threshold check"]
    T --> V["Display / log"]
    T --> A["Alarm output"]
~~~

Independent computations can be arranged in parallel, but alarming and logging must clearly specify ordering, buffering, and device error handling.

## 6. Node-RED: Flow-Based Programming for Events and Integration

**Node-RED** is a flow-based programming tool with a browser-based editor and a Node.js-based runtime. Users wire nodes into flows to process messages and integrate systems.

### Basic Components

- Nodes receive, process, or emit messages.
- Wires connect one node's output to another node's input.
- Messages are typically JavaScript objects, commonly containing a payload field along with metadata.
- Context can store state scoped to a node, a flow, or more broadly.
- The runtime coordinates nodes and messages.

### Example Flow

~~~mermaid
flowchart LR
    M["MQTT input"] --> P["Parse sensor payload"]
    P --> V["Validate"]
    V -->|valid| C["Convert units"]
    V -->|invalid| E["Error output"]
    C --> R["Route by device"]
    R --> D["Database"]
    R --> A["Alert"]
~~~

### Strengths

- Fast prototyping and integration with APIs, MQTT, HTTP, databases, or devices.
- Flows can be built by wiring nodes instead of writing all the plumbing.
- Easy to observe messages flowing through nodes while debugging.
- Broad ecosystem of nodes for many integrations.

### Points to Watch

- Community nodes vary in quality, maintenance, and security.
- In-memory context or state requires a persistence policy if it must survive restarts.
- Complex flows need version control, testing, and review just like code.
- Credentials should never be placed directly into flow exports or logs.
- You must define behavior when a node is slow, fails, or messages are replayed.

Node-RED suits light-to-medium integration and event-driven automation. If large-scale distributed processing, stateful event-time processing, or strong checkpointing is required, evaluate a dedicated runtime.

## 7. Apache NiFi: Dataflow Automation and Data Provenance

**Apache NiFi** is a platform for automating data flows. Users design flows with processors and connections; the runtime orchestrates FlowFiles through processing steps.

### Components

- **Processor:** ingests, routes, transforms, enriches, or delivers data.
- **FlowFile:** the unit of data moving through a flow, consisting of content and attributes.
- **Connection:** a queue between processors.
- **Controller Service:** a shared service such as connections/configurations for multiple processors.
- **Process Group:** groups a subflow for organization, reuse, and management.
- **Provenance:** the history of processing events for a FlowFile to support lineage tracing.

### Backpressure

Connections can be configured with backpressure thresholds by FlowFile count and/or data size. When a threshold is reached, upstream processors are prevented from emitting more into that connection. This helps prevent unbounded backlogs inside the flow.

### Strengths

- Canvas-based design for data ingestion and routing.
- Queues between processors make buffering boundaries explicit.
- Provenance helps trace data across steps.
- Flows, parameters, and controller services can be managed in groups.
- Supports many source/sink types and integrations.

### Points to Watch

- Queue/backpressure thresholds must be sized for throughput and storage.
- FlowFile provenance and content repositories require proper disk capacity, retention, and operations.
- Clustered deployments require understanding partitioning, load balancing, and node failures.
- Sensitive credentials and parameters must be managed securely.
- Large flows need standardized naming, versioning, and promotion workflows.

NiFi is well suited when the primary problem is ingesting, routing, transforming, and governing data flows across multiple systems.

## 8. KNIME and Orange: Visual Workflows for Data Analytics

### KNIME Analytics Platform

**KNIME** provides a node-based workflow environment for data preparation, analytics, machine learning, and reporting.

Common characteristics:

- Nodes read, clean, join, aggregate, and transform data tables.
- Ports pass data tables, models, or flow variables.
- Components encapsulate sub-workflows for reuse.
- Loops and flow variables support certain workflow control patterns.
- Code nodes or extensions can be combined with visual workflows.

KNIME suits data preparation, analytics, and data science workflows that benefit from visual explainability.

### Orange

**Orange** is a visual environment for data mining and machine learning. Users connect widgets to load data, visualize, train models, and evaluate them.

Widget categories typically include:

- Data: reading, filtering, selecting, and preprocessing data.
- Visualize: charts, distributions, and data inspection.
- Model: learners and algorithms.
- Evaluate: testing and comparing models.

Orange is useful for learning, data exploration, and model experimentation. For production pipelines, examine the automation, versioning, deployment, and data governance capabilities of the target deployment environment.

### Comparing KNIME and Orange

| Criterion | KNIME | Orange |
|---|---|---|
| Focus | Data analytics and data processing workflows | Data mining, visualization, and ML exploration |
| Graph unit | Nodes and ports with multiple data types | Widgets and signal/data connections |
| Audience | Analysts, data scientists, data engineers | Learners, analysts, and data scientists |
| Reuse | Workflows/components and extensions | Widgets/workflows depending on environment |
| Production | Requires evaluating the accompanying deployment platform | Typically requires additional pipeline/deployment tooling for production |

## 9. Distributed Dataflow APIs and Runtimes: Beam and Flink

Not every dataflow tool has a visual editor. Many systems let you program graphs using an API or DSL, after which a runtime distributes work across a cluster.

### Apache Beam

Apache Beam provides a unified programming model for batch and streaming. Pipelines are built from PCollections and transforms; a runner executes the graph on a specific execution engine.

Concepts:

- Pipeline: the processing graph.
- PCollection: a bounded or unbounded dataset.
- PTransform: a data transformation operation.
- Windows and triggers: define how results are grouped and emitted over time.
- Runner: the backend that executes the pipeline.

Beam decouples the programming model from any specific runner. When choosing a runner, verify its capabilities, semantics, state/timer support, and deployment constraints.

### Apache Flink

Apache Flink provides a distributed stream processing runtime with stateful processing, event-time, windows, checkpoints, and recovery mechanisms. The DataStream API describes an operator graph; the runtime schedules and executes the graph on a cluster.

Concepts:

- Source and Sink.
- Transformations such as map, keyBy, process, and window.
- Keyed state and operator state.
- Event time, watermarks, and timers.
- Checkpoints and state recovery.
- Parallelism, partitioning, and network shuffle.

Flink suits stateful stream workloads requiring distributed processing and recovery. In return, operators must understand state backends, checkpoint storage, deployment, networking, and monitoring.

### Beam and Flink Are Not at the Same Layer

Beam primarily defines a pipeline model/API and can run on multiple runners. Flink is an execution engine/runtime with its own APIs; Flink can also act as a runner for Beam. Comparing these two names as peer visual editors creates architectural confusion.

## 10. Ecosystem Comparison Table

| Tool/Language | Graph Representation | Typical Workloads | Points to Evaluate |
|---|---|---|---|
| Lustre | Synchronous dataflow language | Reactive/embedded, control | Clocks, timing, determinism, compiler |
| Signal | Multi-clock dataflow language | Synchronous reactive systems | Clock relations and synchronization |
| LabVIEW | Block diagrams and wires | Instrumentation, test, control | Hardware, drivers, timing, and target |
| Node-RED | Nodes and message wires | Event integration, IoT, automation | Node quality, context, security, scale |
| Apache NiFi | Processors, FlowFiles, connections | Ingestion and data routing | Queues, provenance, clustering, storage |
| KNIME | Workflow nodes/ports | Analytics, ETL, ML workflows | Reproducibility, extensions, deployment |
| Orange | Widgets and signal/data connections | Data mining and ML exploration | Workflow automation and production path |
| Apache Beam | SDK transforms and PCollections | Batch/stream processing | Runner capabilities and portability |
| Apache Flink | DataStream/Table API graphs | Distributed stateful streams | State, checkpoints, event-time, and operations |

No single tool is best for every problem. The right tool depends on semantics, scale, team skills, infrastructure, and data criticality.

## 11. Example: Designing a Telemetry Flow

Requirement: ingest temperature readings from devices, discard invalid records, normalize units, compute a 5-minute average per device, and emit an alert if a threshold is exceeded.

~~~mermaid
flowchart TD
    S["MQTT / device source"] --> D["Decode payload"]
    D --> V{"Validate"}
    V -->|"invalid"| E["Error / quarantine"]
    V -->|"valid"| N["Normalize temperature"]
    N --> K["Key by deviceId"]
    K --> W["5-minute event-time window"]
    W --> A["Average temperature"]
    A --> T{"Above threshold?"}
    T -->|"yes"| L["Alert sink"]
    T -->|"no"| H["Historical store"]
    L --> H
~~~

### Choosing Tools by Purpose

- LabVIEW can fit if data comes from measurement hardware and requires direct hardware integration.
- Node-RED can fit for receiving MQTT, transforming messages, and calling an alert service.
- NiFi can fit for ingesting, routing, and storing telemetry streams from multiple sources.
- KNIME/Orange fit for exploring historical data, visualizing, and experimenting with models.
- Flink fits when you need event-time windows, keyed state, scale-out, and checkpointing for continuous streams.
- Beam fits when you want to describe a runner-independent pipeline and choose a backend that satisfies required capabilities.

A system can combine multiple tools at different layers. For example, Node-RED receives device events, a broker forwards events into Flink, and results are stored for analysis in KNIME. Clearly define schemas, event IDs, timestamps, delivery guarantees, and ownership across layers.

### Graph Contracts

| Component | Contract to Specify |
|---|---|
| Source | Device ID, event ID, event timestamp, schema version |
| Validate | Valid value domain and error classification |
| Normalize | Output unit, precision, and rounding |
| KeyBy | Device ID and partition ownership |
| Window | Event-time, 5-minute size, allowed lateness |
| Aggregate | Average, sample count, and handling of missing samples |
| Alert | Threshold, hysteresis, deduplication, and notification policy |
| Sink | Upsert/append, retention, replay, and idempotency |

Do not just draw nodes. Timestamp, key, window, and output semantics determine business outcomes.

## 12. Tool Selection Criteria

### 1. Workload Type

- Periodic control/embedded: consider synchronous dataflow languages.
- Event/API/IoT integration: consider flow-based integration tools.
- Data ingestion and routing: consider NiFi or an equivalent platform.
- Analytics and ML exploration: consider KNIME or Orange.
- Distributed stream processing: consider Flink or a suitable Beam runner.

### 2. Execution Semantics

Clarify whether the graph uses push or pull, synchronous or asynchronous execution, batch or stream, event time or processing time. Verify ordering, delivery, error, and cancellation semantics.

### 3. State and Recovery

If the graph uses aggregations, joins, or windows, know where state is stored, how it is checkpointed, how it is restored, and whether schema/state migration is supported.

### 4. Backpressure and Overload

Check bounded buffers, demand propagation, pause/resume, spilling, retry queues, and overflow policies. A tool with a visual canvas that lacks backlog control may be unsuitable for high-load streams.

### 5. Scale and Deployment

Evaluate single-process versus cluster execution, partitioning, parallelism, network shuffle, deployment model, upgrades, and rollbacks.

### 6. Observability and Governance

Check metrics, tracing, provenance/lineage, auditing, alerting, access control, secrets, data retention, and change auditing.

### 7. Developer Experience

Evaluate the type system, testability, version control, code review, reuse, documentation, extension ecosystem, and team skills.

### Decision Matrix

| Priority Need | Tool Group to Investigate |
|---|---|
| Deterministic timing and reactive behavior | Lustre/Signal and related toolchains |
| Measurement devices, hardware I/O, and control | LabVIEW |
| IoT, webhooks, and rapid integration | Node-RED |
| Ingestion, routing, and provenance | Apache NiFi |
| Analytics/ETL workflows | KNIME |
| Visual data exploration and ML | Orange |
| Portable batch/stream pipelines | Apache Beam |
| Stateful distributed stream processing | Apache Flink |

This is an initial exploration list. Before deciding, build a proof of concept with workload, data, failures, and deployment close to production.

## 13. From Visual Graphs to a Software Engineering Workflow

Visual programming still requires a disciplined software engineering process.

### Version Control

- Store flow definitions alongside source code and documentation.
- Review changes to nodes, connections, parameters, and schemas.
- Never export credentials or secrets in plaintext.
- Version both graphs and custom nodes/processors.

### Testing

- Unit test transformation logic.
- Contract test between producers and consumers.
- Integration test with real sources/sinks or test containers.
- Test backpressure, full queues, timeouts, and retries.
- Test restarts, checkpoint restores, and replay if supported by the runtime.
- Regression test outputs when the graph changes.

### Promotion and Deployment

Separate development, test/staging, and production. Environment parameters, endpoints, and credentials should be injected from secret/config management. Do not edit production flows directly without saving a version that can be rolled back.

### Observability

Monitor:

- Input/output record counts per node.
- Processing latency and end-to-end latency.
- Queue depth, buffer utilization, and backpressure time.
- Retries, failures, DLQ counts, and duplicate rates.
- State size, checkpoint duration, and recovery time.
- Data lineage/provenance and schema versions.

### Security

- Use least privilege for sources/sinks.
- Manage secrets outside graph exports.
- Mask sensitive data in logs and provenance.
- Audit third-party plugins/nodes and update dependencies.
- Control permissions for editing, deploying, and reading data.

## 14. Common Selection and Usage Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming all node-wire editors share the same semantics | Mispredicting scheduling and failures | Read the runtime's execution model |
| Confusing a visual editor with an engine | Misjudging scalability/recovery | Separate editor, model, and runtime |
| Choosing by node/plugin count | Hard-to-operate graph lacking core capabilities | Start from workload and contracts |
| Not checking backpressure | Unbounded buffer growth and memory pressure | Verify capacity/overflow behavior |
| Not defining event time | Incorrect windows and late-event handling | Timestamp contracts and watermarks |
| Using shared state without clear ownership | Race conditions and nondeterministic results | Keyed state or single owner |
| Not versioning flows | Cannot review or roll back | Git/versioned deployments |
| Using unvetted community plugins | Security and compatibility risks | Review, pin versions, and test |
| Leaving secrets inside flow exports | Credential leaks | Secret managers and parameterization |
| Not testing failures and restarts | Graph works only on the happy path | Fault injection and recovery tests |
| Choosing a distributed runtime for small workloads | Unnecessary operational overhead | Proof of concept and sizing |

## 15. Practice Exercises

### Exercise 1 — Classify the Ecosystem

Classify Lustre, LabVIEW, Node-RED, Apache NiFi, KNIME, Orange, Beam, and Flink across these layers: language/model, visual editor, workflow tool, API, or execution runtime. A product may belong to multiple layers.

### Exercise 2 — Read Semantics

A flow editor has source, map, and sink nodes. List the questions that must be answered regarding push/pull, buffering, ordering, errors, cancellation, and completion before moving to production.

### Exercise 3 — Choose Tools for IoT

Devices emit high-throughput MQTT events requiring 5-minute event-time windows, keyed state, and checkpoints. Compare Node-RED, NiFi, and Flink for each part of the architecture.

### Exercise 4 — Choose Tools for Analytics

An analyst team needs to read CSVs, clean data, join multiple tables, train a model, and compare results. Evaluate KNIME and Orange in terms of workflow, reproducibility, and deployment.

### Exercise 5 — Visual Graph Review

Draw a telemetry graph from source to alert. Attach types/schemas to each port, keys for partitioning, and an error path for invalid records.

### Exercise 6 — Backpressure

A source emits 20,000 events/second, and a sink processes 12,000 events/second. Calculate backlog growth over 30 seconds without flow control. Propose bounded buffers, pause/spill, or scaling consumers.

### Exercise 7 — State and Recovery

A graph contains window aggregations and keyed state. Define checkpointing, retention, late-event policy, and how to restore after a restart.

### Exercise 8 — Proof of Concept

Write a POC plan to compare two tools for the same workload: input data, acceptance criteria, throughput, p95 latency, memory, failure recovery, deployment, and operations.

### Dataflow Tool Selection Checklist

- Is the tool a language, visual editor, workflow runtime, API, or execution engine?
- Are graph semantics for dependencies, scheduling, and concurrency clear?
- Are data types, schemas, ports, and edge contracts checked?
- Is the workload batch, stream, event-driven, or synchronous control?
- Are backpressure, buffer capacity, and overflow policies appropriate?
- Are ordering, keys, event time, and state ownership supported?
- Do error handling, retries, DLQs, checkpoints, and replay meet the contract?
- Are metrics, tracing, lineage/provenance, and auditing available?
- Can flows be versioned, tested, reviewed, promoted, and rolled back?
- Are plugins, credentials, access control, and data retention governed?
- Does the POC use near-production workloads and failures?

Dataflow languages and visual programming tools both represent programs using nodes and data relationships, yet they do not share the same roles or semantics. Distinguish the language describing the graph, the editor used to create it, the runtime executing it, and distributed platforms managing state and recovery. A sound choice starts with requirements for data, time, throughput, backpressure, state, and reliability—only then should you choose a tool with matching semantics and operational model.

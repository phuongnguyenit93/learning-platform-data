# Separating Graph Definition from Execution Mechanism

## 1. Why Separate Graph Definition from Runtime?

In **Dataflow Programming**, a program is represented as a graph of processing nodes and data-transfer edges. A node can read a source, transform records, filter, join, aggregate, or write results. The graph describes which steps data passes through and the dependencies between them.

If the graph description also embeds how it is executed, the program becomes tightly coupled to a specific executor or framework. For instance, the pipeline declaration might directly create thread pools, invoke CompletableFuture, manage queues, or open broker connections. When you want to move the same logic to Reactive Streams or a distributed engine, you have to rewrite the entire graph.

A clean design separates two responsibilities:

- **Graph definition:** declares operators, input/output ports, data types, business configurations, and the connections between them.
- **Execution mechanism:** decides how the graph is scheduled, whether it runs synchronously or asynchronously, and how threads, queues, backpressure, checkpoints, and distribution across workers are managed.

```mermaid
flowchart TB
    D["Graph definition<br/>nodes, ports, edges, contracts"] --> V["Validate / compile"]
    V --> P["Engine-neutral compiled graph"]
    P --> R{"Execution runtime"}
    R --> S["Synchronous runtime"]
    R --> F["CompletableFuture runtime"]
    R --> RS["Reactive Streams runtime"]
    R --> DS["Distributed runtime"]
    S --> O["Same logical result contract"]
    F --> O
    RS --> O
    DS --> O
```

The graph definition focuses on describing **what the program must do**. The runtime is responsible for **how the program is executed**. Consequently, the same graph can run across different mechanisms as long as those runtimes satisfy the same data contracts and semantics.

## 2. Two Conceptual Layers to Distinguish

| Component | Graph Definition | Execution Mechanism |
| --- | --- | --- |
| Node/operator | Processing type and business configuration. | Instance, callback, or task executing the operator. |
| Edge | Data relationship between an output port and an input port. | Queue, channel, subscription, or network connection. |
| Data type | Record schema/contract. | Serialization, deserialization, and memory representation. |
| Key/partition | Logical key and affinity requirements. | Hash partitioner, worker assignment, or routing table. |
| Dependency | Which node needs data from which node. | Scheduler, task graph, and readiness tracking. |
| Error policy | How errors are represented and their handling contract. | Retry loops, supervision, checkpoint/recovery. |
| Parallelism | Logical concurrency constraints or requirements. | Thread pools, event loops, task slots, or worker counts. |
| Backpressure | Desired demand/capacity contract. | `request(n)`, bounded queues, pause/resume, or admission control. |

A graph can declare an operator **normalize-order** accepting **Order** and emitting **NormalizedOrder**. The graph does not need to know which thread, executor, or container the operator runs on.

## 3. What Does a Graph Definition Contain?

A runtime-neutral graph definition typically contains:

1. **Graph identity:** name, ID, version, and management metadata.
2. **Node definitions:** unique ID, operator type, configuration, and schema.
3. **Ports:** input/output ports, data types, and connection cardinality.
4. **Edges:** relationships from one output port to another input port.
5. **Data contracts:** schemas, nullability, keys, ordering, and event-time metadata.
6. **Operator semantics:** deterministic/pure vs. side-effecting, stateful vs. stateless.
7. **Execution constraints:** contract-level requirements for ordering, parallelism, delivery, and resources.

Example order-processing graph:

```mermaid
flowchart LR
    S["Order source"] --> V["Validate order"]
    V --> N["Normalize fields"]
    N --> F["Filter valid orders"]
    F --> A["Aggregate by customer"]
    A --> O["Revenue sink"]
```

The graph definition can declare node **aggregate-by-customer** using key **(tenantId, customerId)**. The runtime can implement this requirement using a keyed executor in-process or a partitioned operator across multiple workers.

### 3.1. Node IDs Must Be Stable Within a Graph Version

Node IDs are used to connect edges, record metrics, track errors, and restore state. Do not use list positions as identities because inserting a node shifts indexes. Use meaningful IDs or stable IDs assigned by the builder.

### 3.2. Edges Should Specify Ports Explicitly

An operator can have multiple inputs/outputs. For example, a filter has two outputs **accepted** and **rejected**; a join has inputs **left** and **right**. Edges should specify **sourceNode.sourcePort -> targetNode.targetPort**, avoiding ambiguous wiring by node ID alone.

### 3.3. Business Configuration vs. Runtime Configuration

**currency=VND**, **minimumAmount=1000**, or **field=customerId** are business/operator configurations. **threadCount=16**, **queueCapacity=500**, **workerPool=fast-io** are runtime configurations. These two groups have different lifecycles and change scopes; do not mix them into a single unnamespaced or schemaless map.

## 4. Logical Graph and Physical Execution Plan

A graph definition typically represents the **logical graph**: the meaning of computations and data relationships. The runtime or planner translates it into a **physical plan**: the concrete execution layout over resources.

Example logical graph:

```text
Source -> Filter(status=ACTIVE) -> GroupBy(customerId) -> Sink
```

A physical plan might look like:

```text
Source task 0..3
  -> local filter on each source task
  -> hash exchange by customerId
  -> aggregate task 0..7
  -> sink writer 0..1
```

The logical graph states that grouping by **customerId** is needed. The physical plan decides partition counts, exchanges, workers, and sink writers.

### 4.1. The Planner Can Optimize Without Mutating the Original Graph

The planner can:

- Push filters/projections down to the source.
- Fuse pure maps/filters into a single stage.
- Choose hash join, broadcast join, or sort-merge join.
- Insert exchanges to co-partition by key.
- Select parallelism based on statistics.
- Insert buffer/checkpoint boundaries when required by the runtime.

These transformations must preserve graph semantics. If an optimizer alters ordering, duplicate behavior, or side effects, it is no longer an equivalent optimization.

### 4.2. A Logical Graph Can Be Reused with Multiple Physical Plans

The same graph can run:

- In unit tests using a synchronous runtime.
- In a single process using an asynchronous executor.
- On Reactive Streams with demand/backpressure.
- On a distributed engine with partitioning and checkpoints.

Portability depends on the graph using only operator contracts supported by all target runtimes. A runtime lacking keyed state or event-time semantics cannot fully execute a graph that requires those capabilities.

## 5. Operator Contracts: Describing Processing Rather Than Execution

Each operator should have a clear contract:

| Property | Question to Answer |
| --- | --- |
| Input/output schema | Which data types are accepted and emitted? |
| Cardinality | Does one input yield 0, 1, or many outputs? |
| Determinism | Do identical inputs and state yield identical outputs? |
| Purity/side effects | Does it read/write external systems? |
| State | Does it retain state across events? Keyed or global? |
| Ordering | Does it require per-key, per-partition, or global ordering? |
| Error | Are errors emitted, routed, or retried per policy? |
| Time | Does it use event time, watermarks, or timers? |
| Resource | Does it have concurrency, memory, or I/O constraints? |

### 5.1. Pure/Stateless Operators

A pure map can be expressed as:

\[
output=f(input)
\]

It reads no external state and causes no side effects. The runtime can execute it concurrently across multiple records if output order is not part of the contract.

### 5.2. Stateful Operators

An aggregate has the form:

\[
(newState,output)=f(oldState,event)
\]

The operator must declare its key/state scope and update rules. The runtime is responsible for provisioning state instances, ensuring ownership, checkpointing, and recovery.

### 5.3. Side-Effecting Operators

A sink writing to a database or calling an API cannot be treated as a pure map. It must declare delivery/idempotency/transaction semantics. If the planner reorders or retries this operator without an appropriate contract, outputs may be written twice or out of order.

### 5.4. Operator Types and Implementations

A graph definition should reference stable operator types, e.g. **map.normalize-order.v1**. The runtime has a registry/factory mapping that type to its implementation. Do not embed lambdas or thread-bound objects inside a graph definition if the graph must be serialized, versioned, or executed across processes.

## 6. Graph Declaration DSL Models

A DSL (Domain-Specific Language) makes graph descriptions concise and readable. A DSL can be:

- A fluent Java builder.
- A YAML/JSON graph specification.
- Annotations or code-based configuration.
- A dedicated declarative language.

Example fluent builder:

```java
GraphDefinition graph = GraphBuilder.named("order-revenue")
    .source("orders", "source.orders")
    .operator("normalize", "map.normalize-order")
    .operator("valid", "filter.valid-order")
    .operator("revenue", "aggregate.by-customer")
    .sink("output", "sink.revenue")
    .connect("orders.out", "normalize.in")
    .connect("normalize.out", "valid.in")
    .connect("valid.accepted", "revenue.in")
    .connect("revenue.out", "output.in")
    .build();
```

This is an illustrative DSL; a concrete builder may offer helper source/sink methods or represent them as regular operators. The DSL only creates a description. Calling **build()** should not spawn threads, open sockets, or start reading data. Execution is a separate operation performed by a runtime receiving the validated graph.

### 6.1. Builders and Immutable Graphs

Builders can be mutable during declaration for convenience. After **build()**, the graph definition should be immutable:

- Node/edge lists cannot be modified accidentally.
- Configurations are copied or stored as immutable values.
- Node IDs are unique.
- Graph version is established.
- The runtime does not write execution state into the definition.

Immutable graphs let multiple runtimes/tests read the same definition safely without contention.

### 6.2. Do Not Put Executors Inside the DSL

A DSL like:

```java
// Mixing graph description with runtime:
map.async(16, Executors.newFixedThreadPool(16), mapper);
```

couples the graph to a specific executor. A convenience DSL for a single runtime may exist, but when portability is the goal, move thread/queue choices into **ExecutionOptions** or a runtime profile.

## 7. Separating Graph Definition, Compiler, and Runtime

An architecture can be structured into distinct components:

```mermaid
flowchart TB
    DSL["Graph DSL / config"] --> DEF["GraphDefinition"]
    DEF --> VAL["Validator"]
    VAL --> OPT["Logical optimizer"]
    OPT --> PLAN["Execution planner"]
    CAP["Runtime capabilities"] --> PLAN
    PLAN --> CP["Compiled / physical plan"]
    CP --> AD["Runtime adapter"]
    AD --> EX["Scheduler / executor"]
    EX --> RES["Execution handle / metrics"]
```

**GraphDefinition** holds structure and semantics. **Validator** verifies graph validity. **Logical optimizer** applies equivalent rewrites. **Execution planner** selects physical layout based on capabilities and statistics. **Runtime adapter** translates the plan into concrete execution mechanisms.

### 7.1. Validator

The validator should verify:

- Unique node IDs.
- Edges point to existing nodes and ports.
- Output schemas are compatible with input schemas.
- No required inputs are left unconnected.
- No cycles exist if the graph requires a DAG.
- Operator types have implementations in the registry.
- Key/partition contracts are compatible across connected operators.
- The runtime supports required semantics.

### 7.2. Compiler/Planner

The compiler can generate topological order, stages, exchanges, and task metadata. The planner should receive explicit capabilities rather than probing runtime types with scattered `if` statements inside the graph definition.

### 7.3. Runtime Adapter

The adapter is responsible for:

- Instantiating operators.
- Wiring input/output channels.
- Scheduling tasks.
- Managing subscriptions/demand or queues.
- Handling cancellation and errors.
- Attaching checkpoints/metrics/tracing.
- Releasing resources upon completion.

## 8. ExecutionOptions and Runtime Capabilities

The graph definition specifies logical requirements; **ExecutionOptions** specifies deployment parameters for a single run. Example:

```java
ExecutionOptions options = new ExecutionOptions(
    8,                    // parallelism
    512,                  // queue capacity
    Duration.ofSeconds(30),
    DeliveryGuarantee.AT_LEAST_ONCE
);
```

A runtime can advertise its capabilities:

| Capability | Meaning |
| --- | --- |
| Async execution | Supports operators running asynchronously. |
| Backpressure | Has demand mechanisms or admission control. |
| Keyed state | Manages state by key/partition. |
| Event-time | Supports timestamps, watermarks, and timers. |
| Checkpoint | Snapshots state and source positions. |
| Distributed exchange | Transfers data across workers/processes. |
| Transactional sink | Commits outputs tied to checkpoints/transactions. |
| Dynamic rescale | Transfers ownership/state when parallelism changes. |

The planner must reject a graph if the runtime lacks a required capability, or require the configurator to explicitly opt into degraded semantics. Never silently run a graph requiring backpressure on a runtime with unbounded queues while claiming equivalent semantics.

## 9. Same Graph, Multiple Execution Mechanisms

### 9.1. Synchronous Runtime

A synchronous runtime invokes operators directly in topological order or as inputs arrive:

```text
record -> operator A -> operator B -> operator C
```

Advantages include easy debugging, clear stack traces, and low scheduling overhead. Disadvantages include a slow operator blocking the whole call path and blocking I/O reducing throughput.

### 9.2. CompletableFuture Runtime

A runtime can express dependencies using futures:

```java
CompletableFuture<Input> source = readAsync();
CompletableFuture<Normalized> normalized =
    source.thenApplyAsync(this::normalize, cpuExecutor);
CompletableFuture<Result> result =
    normalized.thenApplyAsync(this::aggregate, stateExecutor);
```

The graph definition does not need to contain the executors. The runtime adapter selects suitable executors. **thenApply** and **thenApplyAsync** also differ in execution thread semantics; the adapter must choose deliberately.

CompletableFuture fits one-shot dependencies and finite async pipelines. It does not inherently provide demand-based backpressure for unbounded streams; you must bound in-flight futures or use an appropriate stream abstraction.

### 9.3. Reactive Streams Runtime

Reactive Streams models Publisher, Subscriber, Subscription, and demand. The subscriber requests how many items it wants to receive; upstream must not emit beyond granted demand.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(32)
    P-->>S: onNext(item 1..32)
    P-->>S: onComplete()
```

The graph definition can declare edges needing backpressure. The reactive runtime implements this with **request(n)** and subscription lifecycles. The graph does not need to depend on a specific reactive library implementation.

### 9.4. Distributed Runtime

A distributed runtime partitions the graph into tasks/partitions across multiple processes or machines. The adapter implements serialization, exchanges, routing, checkpointing, failure recovery, and rescaling. The graph definition retains logical nodes/edges, while the planner inserts network exchanges and physical stages.

### 9.5. Bounded Compatibility

Having the same graph definition does not mean every runtime produces identical latency, ordering, or failure behavior. Only declared and supported semantics can be treated as equivalent. For example, a simple synchronous runtime may not support event-time watermarks or distributed exactly-once.

## 10. Separating Data Contracts from Transport

An edge in a graph is a logical data relationship. Transport is the physical data-transfer mechanism:

- Direct function call.
- In-memory queue.
- Reactive subscription.
- Shared-memory ring buffer.
- Message broker.
- Network channel.

Do not make operators depend directly on **BlockingQueue**, **Flux**, broker clients, or sockets if the operator only needs records per contract. Adapters translate transport events into operator invocations.

### 10.1. Schemas and Serialization

The graph definition should identify schemas/versions. The runtime chooses serializers compatible with the transport. If the graph runs distributedly, schemas need compatibility rules when producers and consumers deploy different versions.

### 10.2. Delivery Contracts

Edge or sink contracts can specify at-most-once/at-least-once, ordering, and acknowledgements. Implementation mechanisms can vary across runtimes, but they must satisfy the contract or report unsupported capabilities.

### 10.3. Partition Contracts

A graph may require identical keys to route to the same logical partition. The runtime maps logical partitions to workers, shards, or executors. Do not embed concrete machine addresses in the logical graph unless that is truly an intentional topology constraint.

## 11. Managing State and Checkpoints Independently of the Graph

Stateful operators declare state descriptors:

- State name.
- Key type.
- Value schema/version.
- TTL or retention.
- Snapshot/restore contract.
- Migration rules.

The runtime provides the state backend and checkpointing mechanism. For instance, a graph declares an aggregate by **customerId**; a local runtime may use an in-memory map, while a distributed runtime uses a partitioned state store.

A graph definition must not hold live runtime state objects. If live state sits in the definition, the graph is no longer immutable and cannot safely run multiple executions.

### 11.1. Checkpointing Is a Runtime Concern with a Contract

A graph can declare that an operator requires checkpointable state. The runtime decides barriers, snapshot formats, storage, and recovery. When a runtime lacks checkpoint support, the planner must reject durability requirements or explicitly report the limitation.

### 11.2. State Schema Versions

Definition versions and state schema versions can differ. Renaming a node or changing an operator type can affect state identity; migration mappings are needed to restore old checkpoints.

## 12. Errors, Retries, and Cancellation

The graph definition describes error policies at the logical level:

- Fail the graph when an operator fails.
- Route failed records to a side output.
- Retry transient failures within bounds.
- Dead-letter invalid records.
- Allow operators to continue with fallback values if business logic permits.

The runtime implements retry/backoff, supervision, cancellation, and cleanup. When cancelling a graph, propagate cancellation to sources, subscriptions, futures, and pending I/O; do not merely mark the execution handle as cancelled.

### 12.1. Retries Need Idempotency Contracts

If an operator has side effects, retries can write duplicates. The graph definition should specify whether an operator has idempotent outputs or requires transactional sinks/inboxes/outboxes. The runtime cannot automatically make a non-idempotent API exactly-once.

### 12.2. Error Channels

A graph can have a dedicated error output:

```mermaid
flowchart LR
    I["Input"] --> P["Parse"]
    P -->|"valid"| N["Normalize"]
    P -->|"invalid"| E["Error output / DLQ"]
    N --> O["Business sink"]
```

Separating error outputs lets the graph explicitly express which records continue and which require quarantine. The runtime ensures the error sink also has delivery/retry policies.

## 13. Configuration, Environment, and Dependency Injection

Configuration should be split into layers:

| Layer | Examples | Who Manages It? |
| --- | --- | --- |
| Graph config | Operator types, field mappings, filter expressions. | Graph author/configuration service. |
| Business config | Tax rate versions, thresholds, tenant policies. | Domain/application. |
| Runtime config | Parallelism, queue capacities, timeouts, executors. | Deployment/operations. |
| Environment config | Credentials, endpoints, secrets, regions. | Secret/configuration manager. |

Do not embed passwords, tokens, or sensitive connection strings in exportable/serializable graph definitions. Use secret references and inject them when the runtime initializes adapters.

Dependency injection lets the runtime supply implementations:

- **OperatorRegistry** maps operator types to factories.
- **SourceRegistry** creates source connectors.
- **SinkRegistry** creates sink connectors.
- **RuntimeRegistry** selects execution adapters.
- **StateBackendProvider** supplies state backends.

The graph definition stores only type names and non-sensitive configuration; registries and dependency injection supply concrete implementations.

## 14. Versioning and Graph Serialization

If a graph is stored in a repository, database, or sent over a network, its definition needs a schema/version:

```json
{
  "graphId": "order-revenue",
  "version": 3,
  "operators": [
    {
      "id": "normalize",
      "type": "map.normalize-order.v1",
      "config": {
        "trimCustomerId": true
      }
    }
  ],
  "edges": []
}
```

The example above illustrates structure only; a complete graph also needs node/port/schema/edge definitions.

### 14.1. Backward Compatibility

When modifying graph schemas:

- Adding optional fields with defaults is usually easier to keep compatible than changing field types.
- Changing operator types requires mapping or migration.
- Changing operator semantics requires a new version, even if schemas are unchanged.
- Removing nodes/edges may break restoring old checkpoints or saved graphs.

### 14.2. Deterministic Serialization

If graph hashes are used to cache plans or compare versions, serialization must be canonical: field ordering, map keys, numeric representations, and default values must be stable. Arbitrary Java object hashes are not durable graph fingerprints.

### 14.3. Graph Definitions Are Not Execution Snapshots

Definitions describe the program. Execution snapshots store live running state such as offsets, operator state, timers, and in-flight metadata. The two artifacts have different lifecycles; do not merge them into one undifferentiated config file.

## 15. Testing Graphs Independently of Runtimes

Separating definitions from execution enables layered testing:

1. **Definition tests:** are nodes/edges/ports/configs valid?
2. **Validation tests:** are graphs with missing ports, mismatched schemas, or cycles rejected?
3. **Operator unit tests:** are inputs/outputs and state transitions correct?
4. **Logical plan tests:** does the optimizer produce equivalent rewrites?
5. **Runtime contract tests:** do adapters satisfy ordering, error, cancellation, and backpressure?
6. **Integration tests:** how do sources, networks, state backends, and sinks coordinate?
7. **Portability tests:** does the graph preserve the same business semantics across different runtimes?

### 15.1. Testing with a Deterministic Synchronous Runtime

A synchronous runtime executes records in a deterministic order, which is great for logic tests. It does not prove an asynchronous runtime is free of race conditions; add concurrency tests and failure injection for adapters.

### 15.2. Cross-Runtime Contract Tests

The same test suite can run against synchronous, CompletableFuture, and Reactive adapters to verify:

- Identical inputs yield identical logical outputs.
- Errors propagate per contract.
- Cancellation leaves no leaked resources.
- Backpressure never exceeds capacity.
- Retries do not duplicate side effects when contracts require idempotency.

Do not compare output ordering across runtimes unless the graph explicitly declares an ordering guarantee.

## 16. Optimizing Graphs Without Leaking Runtime Details

Optimizers can use metadata and runtime capabilities to build plans. However, logical definitions should continue describing semantics rather than turning into lists of concrete threads/queues.

Common rewrites:

| Rewrite | Condition |
| --- | --- |
| Filter pushdown | Equivalent predicate and source supports it. |
| Projection pushdown | Downstream does not need dropped fields. |
| Map fusion | Pure operators, without changing error/ordering semantics. |
| Local aggregation | Partial aggregates have valid merge functions. |
| Join strategy selection | Statistics and runtime capabilities match. |
| Partition insertion | Key/ordering contracts are preserved. |
| Stage fusion | Does not break checkpoint, backpressure, or isolation boundaries. |

### 16.1. Runtime Capabilities Influence Plans

If a graph requires event-time timers while the runtime lacks event-time support, the planner must not silently substitute processing-time timers. If a graph requires keyed ordering, the runtime must provide partition affinity and serialized updates or report lack of support.

### 16.2. Never Optimize by Changing Semantics

For example, switching from at-least-once to at-most-once can cut retry overhead, yet loses events. That is a delivery contract change, not an equivalent optimization. It must be declared as a separate semantic choice.

## 17. Observing Execution Without Polluting the Graph Definition

Observability typically needs:

- Graph ID and graph version.
- Node/operator ID.
- Execution ID.
- Input/output record and byte counts.
- Processing latency, queue wait, and backpressure duration.
- Error/retry/cancel counts.
- State size and checkpoint duration.
- Runtime name/version and physical plan ID.

The runtime attaches this metadata during execution. There is no need to embed metric registries, loggers, or tracer instances in the graph definition.

### 17.1. Correlation IDs

Each execution can have an execution ID; each event can have an event/correlation ID. These IDs link logs across nodes and workers. Do not use unbounded-cardinality IDs as metric labels if the metrics backend is not suited for them.

### 17.2. Comparing Plans and Runtimes

When performance changes, check:

- Did the graph definition version change?
- Did the optimized/physical plan change?
- Did the runtime or parallelism change?
- Are statistics stale?
- Did workload distribution change?

Separating these identities helps distinguish logic changes from execution changes.

## 18. Java 17 Example: Graph Definition and Runtime Interface

The example below builds a simple graph, validates nodes/edges, and computes topological order. The runtime is injected via an interface; the definition creates no threads or queues.

**Java 17+** code, saved as **GraphSeparationDemo.java**:

```java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletionStage;

public final class GraphSeparationDemo {
    public record OperatorSpec(
            String id, String type, Map<String, String> config) {
        public OperatorSpec {
            Objects.requireNonNull(id);
            Objects.requireNonNull(type);
            config = Map.copyOf(config);
            if (id.isBlank() || type.isBlank()) {
                throw new IllegalArgumentException("Blank operator id/type");
            }
        }
    }

    public record EdgeSpec(
            String fromNode, String fromPort,
            String toNode, String toPort) {}

    public record GraphDefinition(
            String name,
            List<OperatorSpec> operators,
            List<EdgeSpec> edges) {
        public GraphDefinition {
            Objects.requireNonNull(name);
            operators = List.copyOf(operators);
            edges = List.copyOf(edges);
            if (name.isBlank()) {
                throw new IllegalArgumentException("Blank graph name");
            }
        }
    }

    public static final class GraphBuilder {
        private final String name;
        private final Map<String, OperatorSpec> operators =
                new LinkedHashMap<>();
        private final List<EdgeSpec> edges = new ArrayList<>();

        private GraphBuilder(String name) {
            this.name = Objects.requireNonNull(name);
        }

        public static GraphBuilder named(String name) {
            return new GraphBuilder(name);
        }

        public GraphBuilder operator(
                String id, String type, Map<String, String> config) {
            OperatorSpec previous = operators.putIfAbsent(
                    id, new OperatorSpec(id, type, config));
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate operator id: " + id);
            }
            return this;
        }

        public GraphBuilder connect(
                String fromNode, String fromPort,
                String toNode, String toPort) {
            edges.add(new EdgeSpec(fromNode, fromPort, toNode, toPort));
            return this;
        }

        public GraphDefinition build() {
            return new GraphDefinition(
                    name, new ArrayList<>(operators.values()), edges);
        }
    }

    public record CompiledGraph(
            GraphDefinition definition, List<String> topologicalOrder) {
        public CompiledGraph {
            topologicalOrder = List.copyOf(topologicalOrder);
        }
    }

    public static final class GraphCompiler {
        public CompiledGraph compile(GraphDefinition graph) {
            Map<String, OperatorSpec> nodes = new LinkedHashMap<>();
            for (OperatorSpec operator : graph.operators()) {
                if (nodes.putIfAbsent(operator.id(), operator) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate node: " + operator.id());
                }
            }

            Map<String, List<String>> outgoing = new HashMap<>();
            Map<String, Integer> indegree = new LinkedHashMap<>();
            for (String id : nodes.keySet()) {
                outgoing.put(id, new ArrayList<>());
                indegree.put(id, 0);
            }

            for (EdgeSpec edge : graph.edges()) {
                if (!nodes.containsKey(edge.fromNode())
                        || !nodes.containsKey(edge.toNode())) {
                    throw new IllegalArgumentException(
                            "Edge references an unknown node: " + edge);
                }
                outgoing.get(edge.fromNode()).add(edge.toNode());
                indegree.compute(
                        edge.toNode(), (key, value) -> value + 1);
            }

            ArrayDeque<String> ready = new ArrayDeque<>();
            indegree.forEach((id, degree) -> {
                if (degree == 0) {
                    ready.add(id);
                }
            });

            List<String> order = new ArrayList<>();
            while (!ready.isEmpty()) {
                String current = ready.removeFirst();
                order.add(current);
                for (String next : outgoing.get(current)) {
                    int remaining = indegree.compute(
                            next, (key, value) -> value - 1);
                    if (remaining == 0) {
                        ready.addLast(next);
                    }
                }
            }

            if (order.size() != nodes.size()) {
                throw new IllegalArgumentException(
                        "Graph contains a cycle");
            }
            return new CompiledGraph(graph, order);
        }
    }

    public enum DeliveryGuarantee {
        AT_MOST_ONCE, AT_LEAST_ONCE
    }

    public record ExecutionOptions(
            int parallelism,
            int queueCapacity,
            Duration shutdownTimeout,
            DeliveryGuarantee deliveryGuarantee) {
        public ExecutionOptions {
            if (parallelism <= 0 || queueCapacity <= 0) {
                throw new IllegalArgumentException("Invalid capacity");
            }
            Objects.requireNonNull(shutdownTimeout);
            if (shutdownTimeout.isNegative()) {
                throw new IllegalArgumentException("Negative shutdown timeout");
            }
            Objects.requireNonNull(deliveryGuarantee);
        }
    }

    public interface ExecutionHandle {
        CompletionStage<Void> completion();
        void cancel();
    }

    public interface ExecutionRuntime {
        ExecutionHandle execute(
                CompiledGraph graph, ExecutionOptions options);
    }

    public static ExecutionHandle submit(ExecutionRuntime runtime) {
        GraphDefinition graph = GraphBuilder.named("order-revenue")
                .operator("source", "source.orders", Map.of())
                .operator("normalize", "map.normalize-order", Map.of())
                .operator("filter", "filter.valid-order", Map.of())
                .operator("aggregate", "aggregate.by-customer",
                        Map.of("key", "tenantId,customerId"))
                .operator("sink", "sink.revenue", Map.of())
                .connect("source", "out", "normalize", "in")
                .connect("normalize", "out", "filter", "in")
                .connect("filter", "accepted", "aggregate", "in")
                .connect("aggregate", "out", "sink", "in")
                .build();

        CompiledGraph compiled = new GraphCompiler().compile(graph);
        ExecutionOptions options = new ExecutionOptions(
                8, 512, Duration.ofSeconds(30),
                DeliveryGuarantee.AT_LEAST_ONCE);
        return runtime.execute(compiled, options);
    }
}
```

Key points:

- **GraphBuilder** only constructs descriptive data.
- **GraphCompiler** validates nodes/edges and detects cycles.
- **CompiledGraph** holds the definition together with topological order.
- **ExecutionOptions** holds parameters for a single run.
- **ExecutionRuntime** takes the compiled graph and returns an execution handle.
- Runtime implementations can use synchronous calls, CompletableFuture, Reactive Streams, or distributed tasks.

### 18.1. Limitations of the Example

- The example only checks nodes and cycles; production needs port, schema, operator registry, and capability validation.
- Topological order fits DAGs; graphs with feedback/loops need explicit iteration models.
- The code does not yet implement a runtime or source/sink connectors.
- **ExecutionOptions** illustrates common settings; specific runtimes may need custom profiles.
- The example does not yet handle state schema migration, checkpoints, or distributed deployment.

## 19. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Graph definition creates thread pools directly | Logic is coupled to a single runtime. | Move executors into runtime adapters/options. |
| Storing lambdas/closures in serializable graphs | Cannot version or send graphs across processes. | Use operator types and a registry/factory. |
| Mixing business config with thread/queue config | Hard to reuse the graph in other environments. | Separate graph config and execution profiles. |
| Putting live state into graph definitions | Definitions become mutable and hard to run multiple times. | Manage state via runtime/state backends. |
| Edges not specifying ports/schemas | Miswired data or errors surfacing only at runtime. | Declare ports and validate schemas before execution. |
| Treating the logical graph as the physical plan | Worker/exchange details leak into the program. | Separate the planner and runtime adapters. |
| Assuming all runtimes have the same capabilities | Graphs run with silently degraded semantics. | Capability negotiation and fail-fast validation. |
| Reordering side-effecting operators | Alters observable results. | Declare purity/side effects and constrain rewrites. |
| Runtime silently changing delivery guarantees | Outputs can be lost or duplicated. | Preserve delivery semantics in the contract. |
| Not versioning graphs/operators/state | Old checkpoints or saved graphs fail to restore. | Version schemas and define migration policies. |
| Testing only with a synchronous runtime | Misses race, cancellation, and backpressure bugs. | Run contract tests on every adapter. |

## 20. Process for Designing Runtime-Portable Dataflow Programs

### Step 1 — Describe Business Semantics

List inputs/outputs, operators, keys, ordering, time, state, and side effects. Avoid choosing an executor before understanding data contracts.

### Step 2 — Create the Graph Definition

Assign stable node IDs, declare operator types, input/output ports, schemas, and edges. Keep the definition immutable after building.

### Step 3 — Declare Operator Contracts

State stateless/stateful, pure/side-effecting, cardinality, determinism, error, ordering, and idempotency semantics.

### Step 4 — Validate the Graph

Verify nodes/ports/schemas, dependencies, cycles, operator registry entries, and data contracts before initializing resources.

### Step 5 — Produce the Logical Plan

Apply equivalent rewrites such as filter/projection pushdown, map fusion, and join reordering when provably valid.

### Step 6 — Choose a Runtime by Capability

Choose synchronous, CompletableFuture, Reactive Streams, or distributed runtimes based on throughput, latency, backpressure, state, checkpoint, and deployment needs.

### Step 7 — Compile into an Execution Plan

The planner selects parallelism, exchanges, queues, task mappings, and physical operators. Keep the graph definition separate for auditing/versioning.

### Step 8 — Execute and Observe

The runtime instantiates operators, connects channels, and manages cancellation, metrics, tracing, and resource lifecycles.

### Step 9 — Test Contracts and Portability

Run the same test suite across supported runtimes. Verify output semantics, ordering, errors, retries, backpressure, and state recovery.

### Step 10 — Version and Migrate

Version graph/operator/state schemas. When definitions change, determine compatibility and migrations before restoring old executions.

## 21. Self-Assessment Exercises

**Exercise A — Layering.** A graph has node **aggregate-by-customer** with key **(tenantId, customerId)**. Does choosing an 8-thread pool belong to the graph definition or runtime configuration?

**Hint:** The key is part of the graph's semantics/state contract; an 8-thread pool is runtime configuration.

**Exercise B — Portability.** Why does storing **Executors.newFixedThreadPool(8)** directly in the graph definition hurt portability to Reactive Streams?

**Hint:** The definition depends on a concrete Java executor; a reactive runtime requires its own subscriptions/demand and schedulers.

**Exercise C — Logical/Physical Plan.** The graph declares grouping by **customerId**. Which layer owns inserting a hash exchange and choosing 16 partitions?

**Hint:** The physical planner/runtime, because that is how logical grouping is mapped onto concrete resources.

**Exercise D — Operator Contracts.** Why must a sink calling a payment API declare idempotency/side effects?

**Hint:** Retries may re-invoke the API; runtimes and planners must know about side effects to prevent duplicates or unsafe reordering.

**Exercise E — Capabilities.** A graph requires event-time watermarks, but the runtime only supports processing time. What should the planner do?

**Hint:** Reject it or require explicitly approved degraded semantics; never silently replace event time with processing time.

**Exercise F — Validation.** A graph has three nodes, but an edge points to a non-existent node. When should the error surface?

**Hint:** During graph validation/compilation, before the runtime allocates resources or begins processing.

**Exercise G — Testing.** Synchronous runtime tests pass, but the CompletableFuture runtime exhibits a race condition. Why?

**Hint:** A synchronous runtime does not create real concurrency; contract/concurrency tests are needed on asynchronous adapters.

**Exercise H — Versioning.** Operator **aggregate.v1** changes semantics while its output schema stays unchanged. Does the operator need a new version?

**Hint:** Yes. Semantic changes can render old checkpoints, replays, or historical outputs incompatible even with identical schemas.

## 22. Key Takeaways

**Graph definitions describe operators, ports, edges, schemas, and semantics; execution mechanisms decide how scheduling, data transport, concurrency, state, and failures are managed.** Between the two layers may sit a validator, logical optimizer, planner, and runtime adapter.

Keep graph definitions immutable, versionable, and free of threads, queues, sockets, or live state objects. Place executors, parallelism, backpressure implementations, and deployment details into runtime profiles; declare capabilities so the planner knows whether a runtime can satisfy contracts. The same graph can run across multiple runtimes when all honor the committed semantics.

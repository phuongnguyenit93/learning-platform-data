# Managing Configuration, Schemas, and Graph Versions

A dataflow program is not merely a set of connected operators. To be reproducible, safely deployable, and recoverable after failures, the system must also know which configuration describes the graph, which schema that configuration obeys, what data types each node accepts and emits, what format state is stored in, and which version is currently running.

If these concerns are mixed together, a small change such as renaming a field, changing a topic, adding an input, or upgrading an operator version can prevent the graph from starting, cause misread data, or break restoring old checkpoints. Therefore, dataflow program design must manage **configuration, schemas, graph definitions, execution versions, and state versions** separately, while defining compatibility rules across them.

This lesson belongs to the **Program Design** chapter of the `DATAFLOW_PROGRAMMING` module. It covers declarative configuration, schema validation, graph validation, schema evolution, graph identity and fingerprints, state/checkpoint compatibility, rollouts, rollbacks, and a Java 17 example.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish runtime configuration, graph definitions, data schemas, and state schemas.
2. Design declarative configurations with clear defaults, type checking, and precedence rules.
3. Distinguish syntax validation, schema validation, semantic validation, and graph validation.
4. Describe how to validate nodes, ports, edges, data types, and cycles.
5. Explain backward, forward, and full compatibility when schemas change.
6. Plan adding, renaming, or removing fields or changing ports without breaking old consumers.
7. Distinguish graph version, config schema version, event schema version, and checkpoint/state version.
8. Use graph fingerprints to precisely identify a canonicalized definition.
9. Design state and checkpoint migrations when changing operators or topologies.
10. Execute rollouts, canaries, rollbacks, and revision-based configuration audits.

## 2. Information Layers to Manage Separately

A dataflow program typically has multiple layers of information:

| Component | Description | Example |
| --- | --- | --- |
| Runtime configuration | Operational parameters that vary by environment | Parallelism, retries, timeouts |
| Graph definition | Nodes, edges, ports, and dependency relationships | Source → Validate → Sink |
| Configuration schema | Rules for valid config structure and values | `parallelism` is a positive integer |
| Event/data schema | Structure of records flowing through the graph | OrderCreated v2 |
| Operator contract | Operator inputs/outputs, state, and semantics | ValidateOrder accepts Order, emits ValidOrder |
| State/checkpoint schema | Format of recoverable state | AggregateState v3 |
| Deployment revision | A specific released deployment | revision 42 |
| Runtime/build version | Executing engine and library version | dataflow-runtime 2.6 |

These layers are related but cannot share a single version field. For example, changing worker count from 4 to 8 creates a new deployment revision without changing event schemas. Conversely, changing an event structure may require bumping the event schema even when graph topology is unchanged.

### 2.1. Configuration Is Not Input Data

Configuration describes how the program operates; events are the data the program processes. Never store sensitive data or rapidly changing business data inside graph definitions.

Examples:
- Kafka topics, consumer groups, and partition strategies belong in source config.
- `orderId`, `amount`, and `customerId` belong in event schemas.
- Retry counts and timeouts belong in runtime policy.
- Operator names, ports, and edges belong in graph definitions.

Separating them clearly keeps schema validation and version management small and easy to verify.

## 3. Designing Declarative Configuration

Declarative configuration describes the desired state of a graph. The runtime reads the config, validates it, and builds an execution plan. Operators declare sources, operators, sinks, connections, and parameters; the runtime instantiates them according to contract.

A configuration should include:
- A stable graph identifier.
- Configuration schema version.
- Graph version/revision.
- Lists of nodes and edges.
- Runtime settings such as parallelism, checkpointing, retries, and timeouts.
- References to secrets rather than raw secrets.
- Metadata on owner, environment, and release timestamp if needed for auditing.

Condensed YAML example:

~~~yaml
configSchemaVersion: 2

graph:
  id: order-validation
  version: 1.4.0
  revision: 17

  nodes:
    - id: orders-source
      operator: kafka-source
      config:
        topic: orders.v1
        consumerGroup: order-validation
        credentialsRef: secret/orders-kafka

    - id: validate-order
      operator: validate-order
      config:
        rejectUnknownFields: true

    - id: orders-sink
      operator: database-sink
      config:
        table: validated_orders
        credentialsRef: secret/orders-db

  edges:
    - from: orders-source.out
      to: validate-order.in
    - from: validate-order.valid
      to: orders-sink.in

runtime:
  parallelism: 8
  checkpoint:
    enabled: true
    interval: 30s
    mode: exactly-once
  retry:
    maxAttempts: 3
    initialBackoff: 500ms
  shutdown:
    drainTimeout: 20s
~~~

This is an illustrative configuration; exact field names and duration syntax must be defined in the application's schema. The runtime must never guess the unit of a bare number like `30`: it could mean seconds, milliseconds, or record counts.

### 3.1. Defaults and Precedence

A system may receive configuration from multiple layers:

1. Defaults in code or schema.
2. Module-level defaults.
3. Environment-specific overrides.
4. Per-run parameter overrides.
5. Secrets resolved from a secret manager.

Publish the precedence order explicitly. For example, deployment overrides can change module defaults, yet must not override immutable policy-protected fields.

After merging, produce an immutable **configuration snapshot** for each graph revision. All workers in the same revision must use the exact same snapshot, preventing half of the workers from reading an old timeout while the other half reads a new one.

### 3.2. Separating Static vs. Reloadable Configuration

Some changes can take effect while a graph is running:
- Log levels.
- Sampling rates.
- Alert thresholds.
- Certain rate limits with atomic update mechanisms.

Other changes usually require restarts, drains, or migrations:
- Adding/removing nodes or edges.
- Changing partition keys.
- Changing operator types or port contracts.
- Changing state serializers.
- Changing window or checkpoint semantics.

Schemas should mark or document reloadability for every field. Never allow topology hot-reloading by mutating shared objects across workers.

## 4. Schema Validation: Checking Structure Before Running

Schemas define configuration structure and basic constraints. For each field, specify:
- Data type.
- Required or optional.
- Default value.
- Value domain.
- Units.
- Valid enum values.
- Whether unknown fields are accepted.
- Whether it contains a secret or only a secret reference.

Example rules:
- `parallelism` is an integer greater than 0.
- `retry.maxAttempts` is a non-negative integer.
- `checkpoint.interval` is a positive duration if checkpointing is enabled.
- `graph.id` is a non-empty, stable string.
- `node.id` must be unique within the graph.
- `operator` must exist in the registry.
- `credentialsRef` must be a valid reference, never a raw password.

### 4.1. Four Validation Layers

| Layer | Question | Example |
| --- | --- | --- |
| Syntax validation | Can the document be parsed? | Valid YAML/JSON syntax |
| Schema validation | Do fields match types and value domains? | `parallelism` is a positive integer |
| Semantic validation | Do values make sense together? | `exactly-once` requires a sink supporting transactions |
| Graph validation | Do nodes/edges form a valid graph? | Ports exist, types match, no disallowed cycles |

A config that parses cleanly is not guaranteed to run. For instance, `parallelism=8` and `partitionCount=4` might each be individually valid while system policy requires parallelism not to exceed partition limits.

### 4.2. Fail Fast Before Allocating Resources

Finish validation before:
- Opening connections to brokers or databases.
- Creating thread pools.
- Registering consumers.
- Initializing state backends.
- Emitting side effects.

If the config is invalid, return an error naming the exact path and violated rule, such as `runtime.parallelism must be greater than zero`. Do not wait until workers are running to discover a nonexistent port.

### 4.3. Unknown Fields

Two common policies exist:
- **Strict:** reject unknown fields, catching typos and misconfigurations early.
- **Permissive:** ignore unknown fields, allowing older readers to parse newer configs with extra fields.

Strict mode fits version-controlled internal deployments. Permissive mode suits exchange schemas needing forward compatibility. Whichever you choose, apply it consistently and log warnings when ignoring fields so config mistakes are not hidden.

## 5. Validating the Graph: Nodes, Ports, Edges, and Data Types

Graph definitions should be checked like a typed program.

### 5.1. Node Identity and Operator Contracts

Each node should have:
- A unique ID within the graph.
- An operator type or implementation reference.
- Input ports and output ports.
- Schema/type for each port.
- Cardinality: single input, multiple inputs, or optional input.
- State contract if the operator is stateful.
- Node-specific config validated against the operator's schema.

Node IDs must stay stable across deployments if the runtime uses them to key state, metrics, or checkpoints. Arbitrarily renaming a node can make the runtime treat it as a brand-new operator and lose access to old state.

### 5.2. Edge Validation

Each edge must verify:
1. Source and target nodes exist.
2. Output and input ports exist.
3. Data types are compatible.
4. Input cardinality is not violated.
5. No duplicate edges exist unless allowed by the graph contract.
6. Serialization and partitioning boundaries are declared if edges cross networks.
7. Explicit adapters exist when schema or type translation is required.

~~~mermaid
flowchart LR
    S["Source<br/>OrderV1"] -->|"out: OrderV1"| A["Adapter<br/>OrderV1 → OrderV2"]
    A -->|"out: OrderV2"| V["Validator<br/>input: OrderV2"]
    V -->|"valid: ValidOrder"| K["Sink<br/>input: ValidOrder"]
~~~

If an output port emits `OrderV1` while an input port expects `OrderV2`, do not treat the two types as compatible just because their names look similar. Explicit schema compatibility rules or versioned adapters are required.

### 5.3. Cycle Detection

Many dataflow graphs are DAGs and can be topologically sorted for scheduling. A cycle in a DAG graph is usually a configuration bug.

Some systems support feedback loops, iterations, or cyclic dataflows. In those cases, cycles must be declared using dedicated constructs with explicit semantics for state, termination, iteration limits, or watermarks. Never accept arbitrary cycles by default.

~~~mermaid
flowchart TD
    A["Parse config"] --> B["Validate node IDs"]
    B --> C["Validate ports and types"]
    C --> D["Validate cardinality"]
    D --> E["Validate DAG / explicit feedback"]
    E --> F["Build execution plan"]
    F --> G["Allocate resources and run"]
~~~

## 6. Data Schemas and Compatibility

Event schemas evolve over time as products add fields, change types, or restructure records. Producers and consumers may deploy at different times, so compatibility must be defined.

Three common concepts, from the reader's perspective:

- **Backward compatibility:** a newer reader can read data produced by an older writer.
- **Forward compatibility:** an older reader can read data produced by a newer writer.
- **Full compatibility:** both directions are supported.

Exact semantics also depend on schema formats and registries. Do not rely solely on compatibility mode names; verify the rules enforced by your actual registry/serialization format.

### 6.1. Typically Compatible Changes

Examples that are usually compatible when readers/writers obey schema rules:
- Adding an optional field with a valid default.
- Adding metadata that old readers are allowed to ignore.
- Adding a field that does not alter the meaning of existing fields.
- Adding an enum value when consumers have default/unknown handling.

### 6.2. Typically Breaking Changes

- Adding a required field without a default.
- Removing a field still needed by old consumers.
- Renaming a field without an alias or migration.
- Changing integer to string without a conversion contract.
- Changing units from milliseconds to seconds while keeping the same field name.
- Changing semantics of `null`, empty, and missing.
- Adding an enum value when old consumers reject unknown values.

A change can still parse cleanly while breaking business meaning. For instance, keeping `amount` as a decimal while switching from VND to USD without changing schemas or unit metadata.

### 6.3. Missing, Null, and Default

Distinguish:
- Field does not appear.
- Field appears with a `null` value.
- Field appears with a default value.
- Field appears with an empty value.

Consumers may handle all four differently. Defaults must be applied under one uniform rule; never let each operator guess independently.

## 7. Schema Evolution Process

A safe schema change typically follows these steps:

1. Declare the new schema and compatibility rules.
2. Validate the new schema against released schemas.
3. Deploy consumers capable of reading both old and new formats.
4. Switch producers to emit the new format.
5. Monitor old data still present in topics, queues, or storage.
6. Remove old aliases/fields only when no consumers or retained data still need them.
7. Update documentation, registry, and compatibility tests.

~~~mermaid
flowchart LR
    O["Schema v1"] --> C["Consumer supports v1 and v2"]
    C --> P["Producer emits v2"]
    P --> M["Migrate retained data if needed"]
    M --> R["Retire v1 after usage reaches zero"]
~~~

### 7.1. Expand-and-Contract

When changing fields, use the expand-and-contract strategy:
- Expand phase: add the new field while continuing to read the old field.
- Transition phase: producers write the new field; consumers prefer the new field with fallback to the old field.
- Contract phase: after all consumers and stored data have transitioned, remove the old field.

This reduces the need to deploy all producers and consumers simultaneously.

### 7.2. Boundary Adapters

If a source emits an old schema while downstream operators require a new schema, place an explicit adapter at the boundary. Adapters need versions, tests, and metrics for conversion failures.

Avoid silent type coercions inside arbitrary operators, which makes tracing misconverted records hard.

## 8. Graph Versions and Graph Fingerprints

Graph version describes a release of the graph definition. Revision increments with each configuration change. Fingerprint is a hash of the canonicalized graph representation, identifying exact content.

These three values differ:

| Value | Purpose | Must Be Stable? |
| --- | --- | --- |
| `graphId` | Identifies the graph across releases | Stable |
| `graphVersion`/`revision` | Tracks release history | Increments or changes per policy |
| `graphFingerprint` | Identifies exact config content | Identical if canonicalized content is identical |

Example:
- `graphId`: `order-validation`.
- `graphVersion`: `1.4.0`.
- `revision`: `17`.
- `fingerprint`: SHA-256 of the canonical graph definition.

### 8.1. Why Canonicalization Is Needed

Two YAML files can describe the exact same graph with different key orders or formatting. Hashing raw bytes produces different fingerprints even though semantics are identical.

Canonicalization should:
- Sort map keys deterministically.
- Normalize representation of durations, enums, and numbers.
- Materialize defaults before hashing if defaults affect semantics.
- Normalize node/edge ordering when declaration order is meaningless.
- Preserve order where operator contracts depend on order.
- Strip comments and formatting.
- Define which metadata fields do not affect execution.

Never include secret values in fingerprints. Hash secret references/versions or policy references, and protect fingerprints from leaking sensitive configuration details.

### 8.2. Fingerprints Do Not Replace Versions

A fingerprint answers "is this content identical to that content?". A version answers "which release is this and how do changes relate?". Two releases can share a fingerprint if only release metadata changed; a new fingerprint also does not tell you which migration must run.

## 9. Distinguishing Versions Across the Dataflow Lifecycle

A graph can simultaneously involve several versions:

| Version | When It Changes | Primary Impact |
| --- | --- | --- |
| Config schema version | Config structure changes | Parsers/validators and config migrations |
| Graph version | Graph topology or semantics change | Execution plan |
| Event schema version | Records crossing ports change | Producer/consumer compatibility |
| Operator implementation version | Operator code changes | Runtime behavior and state contracts |
| State schema version | State structure changes | Restore/checkpoint migrations |
| Checkpoint format version | Engine changes snapshot format | Ability to read checkpoints |
| Deployment revision | Each config/runtime release | Audit, rollout, rollback |

Do not increment every version on every change. Bump the version corresponding to the modified contract and document compatibility relationships across layers.

### 9.1. Semantic Versioning

When using semantic versioning:
- MAJOR for contract-breaking changes.
- MINOR for backward-compatible feature additions.
- PATCH for bug fixes that do not alter public contracts.

Semantic versions work well for APIs or graph contracts. Monotonically increasing revisions work well for auditing every deployment. Both can be used together as long as their roles are clear.

### 9.2. Operator Versions and State Versions

New operator code can keep the same input/output schemas while changing internal state layout. Conversely, event schemas can change while internal operator state stays unchanged.

Therefore, operators need explicit state schema versions or serializer snapshots. Never infer state restorability from graph version alone.

## 10. State and Checkpoint Compatibility

Checkpoints contain operator state, source offsets, timers, and recovery metadata. When a graph changes, the runtime must determine whether old state can attach to new operators.

Questions:
- Do operator IDs remain stable?
- Did keys or partitioning change?
- Can state serializers read old data?
- Do new operators add or drop state?
- Did window definitions or timer semantics change?
- Can source offsets and sink transactions recover together?

### 10.1. Three Change Scenarios

| Change Type | Typical Handling |
| --- | --- |
| Changes not affecting state | Restore directly once runtime confirms compatibility |
| State schema changes with a mapping | Run migration or transform state |
| Incompatible state semantics | Drain/stop, initialize fresh state, or replay from source |

Never restore a checkpoint merely because a snapshot file exists. The runtime must verify operator identity, state schemas, and checkpoint format.

### 10.2. Keeping Operator Identity Stable

If you rename a node purely to tidy up config, the runtime may fail to map old state to the new node. Separate display names from stable operator IDs.

When genuinely replacing an operator with a different implementation, declare an explicit mapping or migration. Never reuse an ID for an operator with completely different semantics if that causes the runtime to attach incompatible state.

### 10.3. Changing Keys or Partitioning

Changing partition keys can move state to different workers. State must be rescaled/repartitioned under the new key or rebuilt via replay. Simply increasing parallelism is not trivial if the state backend binds state to subtask indexes.

Treat partitioning strategies as part of state contracts and deployment plans.

## 11. Config Migration and State Migration

Config migration converts old configuration documents into new structures. State migration converts persisted runtime data into formats understood by new operators.

These two can occur independently.

Examples:
- Config v1 used `workers`; config v2 uses `parallelism`.
- State v1 stored `total` and `count`; state v2 adds `lastUpdated`.
- Event v1 used `customer`; event v2 splits into `customerId` and `region`.

### 11.1. Config Migration Needs Provenance

A solid migration should:
- Know the input schema version.
- Know the target version.
- Perform deterministic conversions.
- Error out if conversion is impossible.
- Retain original config for auditing.
- Avoid overwriting originals without transaction/version checks.

If `workers` was renamed to `parallelism`, the migration must check whether old `workers` meant the same thing. If semantics changed, write real conversion logic instead of a blind field rename.

### 11.2. State Migration Needs a Recovery Plan

State migration can:
- Run offline before deployment.
- Run lazily/eagerly during checkpoint restore.
- Use adapters reading both old and new state during transition.
- Replay events from an earlier checkpoint/offset into the new graph.

Measure duration, storage footprint, and rollback options. Once state undergoes a one-way conversion, rolling back may require reverse migration or keeping an old checkpoint/savepoint.

## 12. Updating Configuration While the Graph Is Running

Hot reloading can be helpful, provided its semantics are explicit.

A safe update sequence:
1. Receive new config revision.
2. Parse and validate completely.
3. Build an immutable snapshot.
4. Check which fields are reload-eligible.
5. Distribute the snapshot/version to workers.
6. Workers apply it at safe boundaries, such as batch or epoch boundaries.
7. Coordinator confirms all workers applied the same revision.
8. Record audit logs and metrics.

~~~mermaid
sequenceDiagram
    participant C as Config service
    participant M as Coordinator
    participant A as Worker A
    participant B as Worker B
    C->>M: New config revision 18
    M->>M: Parse, validate, classify changes
    M->>A: Apply snapshot 18
    M->>B: Apply snapshot 18
    A-->>M: Applied revision 18
    B-->>M: Applied revision 18
    M-->>C: Revision 18 active
~~~

If one worker fails to apply, the coordinator should retry, roll back the revision, or pause the graph. Never declare a new revision active while workers run mismatched configurations if semantics disallow divergence.

### 12.1. Atomic Snapshots

Never mutate fields in-place inside configuration objects read concurrently by multiple threads. Build a new snapshot, validate it, and swap references atomically or deliver versioned messages.

A task should know which config revision it is executing under. For batches/epochs, hold a fixed revision throughout each unit of work to avoid half-old, half-new execution.

## 13. Secrets and Sensitive Configuration

Graph configs often require credentials for brokers, databases, or APIs. Manage secrets separately:

- Configs store secret references or key names.
- Secret managers enforce read permissions and rotation.
- Logs record only authorized references, never secret values.
- Fingerprints exclude raw secrets.
- Snapshots/config artifacts enforce appropriate access controls.
- Rotation specifies whether clients reload secrets dynamically or reconnect.

Never commit passwords, tokens, or private keys to graph YAML, source control, or error messages. Nor assume a secret reference proves a worker has access; permissions must be verified at runtime.

## 14. Graph Rollout, Canary, and Rollback

Graph changes should pass through a release pipeline:

1. Parse and schema validation.
2. Semantic and graph validation.
3. Operator registry and plugin availability checks.
4. Schema compatibility checks.
5. Execution plan generation and resource estimation.
6. State/checkpoint compatibility checks.
7. Canary or shadow execution if feasible.
8. Revision-based rollout.
9. Monitor errors, throughput, lag, checkpoints, and state.
10. Roll back or pause if thresholds are breached.

~~~mermaid
flowchart TD
    C["Graph config revision"] --> V["Validate schema and graph"]
    V --> S["Check data/state compatibility"]
    S --> P["Build execution plan"]
    P --> K["Canary / shadow"]
    K --> Q{"Health checks pass?"}
    Q -->|"Yes"| R["Roll out revision"]
    Q -->|"No"| B["Rollback or reject"]
    R --> M["Monitor and record revision"]
~~~

### 14.1. Rollback Is More Than Reverting YAML

If the new graph already wrote state or outputs using a new schema, the old graph may not be able to read them. Rollback must consider:
- Which checkpoints/savepoints are still usable?
- Does state need reverse migration?
- Did sinks emit records under a new event schema?
- How far have source offsets committed?
- Can side effects that already occurred be reversed?

An old deployment revision does not automatically revert runtime data to its old state.

### 14.2. Canary and Shadow

Canary runs a subset of traffic or partitions on the new graph, comparing metrics and results against the old graph. Shadow routes a copy of inputs to the new graph without committing real side effects so outputs can be compared.

Ensure shadow runs do not send duplicate emails, process payments, or mutate production business data. Shadow sinks should be disabled or pointed to isolated namespaces.

## 15. Java 17: Typed Configuration and Pre-Run Graph Validation

The example below illustrates two parts:
- `RuntimeConfig` validates operational parameters.
- `GraphDefinition` and `GraphValidator` validate nodes, ports, data types, cardinality, and DAG cycles.

~~~java
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class GraphConfigurationExample {
    record RuntimeConfig(
        int parallelism,
        Duration checkpointInterval,
        Duration shutdownTimeout,
        int maxRetries
    ) {
        RuntimeConfig {
            Objects.requireNonNull(checkpointInterval);
            Objects.requireNonNull(shutdownTimeout);

            if (parallelism < 1) {
                throw new IllegalArgumentException(
                    "parallelism must be positive");
            }
            if (checkpointInterval.isNegative()
                    || checkpointInterval.isZero()) {
                throw new IllegalArgumentException(
                    "checkpointInterval must be positive");
            }
            if (shutdownTimeout.isNegative()
                    || shutdownTimeout.isZero()) {
                throw new IllegalArgumentException(
                    "shutdownTimeout must be positive");
            }
            if (maxRetries < 0) {
                throw new IllegalArgumentException(
                    "maxRetries cannot be negative");
            }
        }
    }

    record NodeSpec(
        String id,
        Map<String, String> inputPorts,
        Map<String, String> outputPorts,
        Set<String> requiredInputs,
        Set<String> multiInputPorts
    ) {
        NodeSpec {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                    "node id cannot be blank");
            }
            inputPorts = Map.copyOf(inputPorts);
            outputPorts = Map.copyOf(outputPorts);
            requiredInputs = Set.copyOf(requiredInputs);
            multiInputPorts = Set.copyOf(multiInputPorts);

            if (!inputPorts.keySet().containsAll(requiredInputs)) {
                throw new IllegalArgumentException(
                    "required input is not declared for node " + id);
            }
            if (!inputPorts.keySet().containsAll(multiInputPorts)) {
                throw new IllegalArgumentException(
                    "multi-input port is not declared for node " + id);
            }
        }
    }

    record Edge(
        String fromNode,
        String fromPort,
        String toNode,
        String toPort
    ) {}

    record GraphDefinition(
        String graphId,
        int configSchemaVersion,
        String graphVersion,
        List<NodeSpec> nodes,
        List<Edge> edges
    ) {
        GraphDefinition {
            if (graphId == null || graphId.isBlank()) {
                throw new IllegalArgumentException(
                    "graphId cannot be blank");
            }
            if (configSchemaVersion != 2) {
                throw new IllegalArgumentException(
                    "unsupported config schema version");
            }
            Objects.requireNonNull(graphVersion);
            nodes = List.copyOf(nodes);
            edges = List.copyOf(edges);
        }
    }

    static final class GraphValidator {
        static List<String> validateAndOrder(GraphDefinition graph) {
            Map<String, NodeSpec> byId = new LinkedHashMap<>();
            for (NodeSpec node : graph.nodes()) {
                if (byId.putIfAbsent(node.id(), node) != null) {
                    throw new IllegalArgumentException(
                        "duplicate node id: " + node.id());
                }
            }

            Map<String, List<String>> outgoing = new HashMap<>();
            Map<String, Integer> indegree = new HashMap<>();
            Map<String, Map<String, Integer>> inputCounts =
                new HashMap<>();

            for (String nodeId : byId.keySet()) {
                outgoing.put(nodeId, new ArrayList<>());
                indegree.put(nodeId, 0);
                inputCounts.put(nodeId, new HashMap<>());
            }

            Set<Edge> uniqueEdges = new HashSet<>();

            for (Edge edge : graph.edges()) {
                if (!uniqueEdges.add(edge)) {
                    throw new IllegalArgumentException(
                        "duplicate edge: " + edge);
                }

                NodeSpec source = byId.get(edge.fromNode());
                NodeSpec target = byId.get(edge.toNode());

                if (source == null || target == null) {
                    throw new IllegalArgumentException(
                        "edge references an unknown node: " + edge);
                }

                String outputType =
                    source.outputPorts().get(edge.fromPort());
                String inputType =
                    target.inputPorts().get(edge.toPort());

                if (outputType == null || inputType == null) {
                    throw new IllegalArgumentException(
                        "edge references an unknown port: " + edge);
                }

                if (!outputType.equals(inputType)) {
                    throw new IllegalArgumentException(
                        "port type mismatch: " + edge);
                }

                Map<String, Integer> counts =
                    inputCounts.get(edge.toNode());
                int count = counts.merge(edge.toPort(), 1, Integer::sum);

                if (count > 1
                        && !target.multiInputPorts().contains(edge.toPort())) {
                    throw new IllegalArgumentException(
                        "input port accepts only one edge: "
                            + edge.toNode() + "." + edge.toPort());
                }

                outgoing.get(edge.fromNode()).add(edge.toNode());
                indegree.merge(edge.toNode(), 1, Integer::sum);
            }

            for (NodeSpec node : byId.values()) {
                Map<String, Integer> counts = inputCounts.get(node.id());
                for (String required : node.requiredInputs()) {
                    if (counts.getOrDefault(required, 0) == 0) {
                        throw new IllegalArgumentException(
                            "missing required input: "
                                + node.id() + "." + required);
                    }
                }
            }

            ArrayDeque<String> ready = new ArrayDeque<>();
            indegree.forEach((nodeId, degree) -> {
                if (degree == 0) {
                    ready.addLast(nodeId);
                }
            });

            List<String> order = new ArrayList<>();
            while (!ready.isEmpty()) {
                String current = ready.removeFirst();
                order.add(current);

                for (String next : outgoing.get(current)) {
                    int remaining = indegree.merge(next, -1, Integer::sum);
                    if (remaining == 0) {
                        ready.addLast(next);
                    }
                }
            }

            if (order.size() != byId.size()) {
                throw new IllegalArgumentException(
                    "cycle detected; declare a supported feedback construct");
            }

            return List.copyOf(order);
        }
    }

    public static void main(String[] args) {
        RuntimeConfig runtime = new RuntimeConfig(
            8,
            Duration.ofSeconds(30),
            Duration.ofSeconds(20),
            3
        );

        NodeSpec source = new NodeSpec(
            "orders-source",
            Map.of(),
            Map.of("out", "OrderV2"),
            Set.of(),
            Set.of()
        );

        NodeSpec validator = new NodeSpec(
            "validate-order",
            Map.of("in", "OrderV2"),
            Map.of("valid", "ValidOrder"),
            Set.of("in"),
            Set.of()
        );

        NodeSpec sink = new NodeSpec(
            "orders-sink",
            Map.of("in", "ValidOrder"),
            Map.of(),
            Set.of("in"),
            Set.of()
        );

        GraphDefinition graph = new GraphDefinition(
            "order-validation",
            2,
            "1.4.0",
            List.of(source, validator, sink),
            List.of(
                new Edge("orders-source", "out",
                         "validate-order", "in"),
                new Edge("validate-order", "valid",
                         "orders-sink", "in")
            )
        );

        List<String> executionOrder =
            GraphValidator.validateAndOrder(graph);

        System.out.println("parallelism=" + runtime.parallelism());
        System.out.println("graphVersion=" + graph.graphVersion());
        System.out.println("executionOrder=" + executionOrder);
    }
}
~~~

Expected output:

~~~text
parallelism=8
graphVersion=1.4.0
executionOrder=[orders-source, validate-order, orders-sink]
~~~

The example uses schema version 2 and validates only DAG graphs. Real runtimes need operator registries, schema registries, adapters, feedback constructs, security policies, and state compatibility checks. Type checking here uses exact type names; real systems may use schema compatibility rules rather than simple string equality.

## 16. Testing Configuration and Versioning

Configurations and graph definitions should be tested before deployment, not just while workers are running.

| Scenario | Verification Needed |
| --- | --- |
| Malformed config syntax | Reports syntax error with location |
| Missing required field | Reports exact config path |
| Out-of-range value | Rejected before resource allocation |
| Unknown field | Handled per strict/permissive policy |
| Duplicate node ID | Graph validation fails |
| Edge points to nonexistent node/port | Graph rejected |
| Incompatible port types | Requires adapter or schema rule |
| Unconnected required input | Graph rejected |
| Cycle outside feedback construct | DAG graph rejected |
| New schema adds optional field | Compatibility test passes per policy |
| Schema changes required field | Compatibility check catches breaking change |
| Restoring old checkpoint | Verifies operator/state compatibility |
| Partial worker failure on config reload | Does not falsely mark revision active |
| Rollback after state migration | Can restore checkpoint or reverse-migrate |

### 16.1. Golden Configs and Compatibility Tests

Save representative released configs as test fixtures. For every schema change:
- Parse old configs with the new reader.
- Test old → new migration.
- Validate the graph after migration.
- Compare execution plans if the change is expected to preserve semantics.
- Test the new config against the chosen strict/permissive policy.

### 16.2. Testing Fingerprints

Create two documents with different formatting yet identical semantics; after canonicalization, their fingerprints must match. Change a field affecting execution and verify the fingerprint changes.

Tests must explicitly define which fields are execution-significant and which are metadata only. Otherwise fingerprints may churn too often or miss meaningful changes.

## 17. Common Design Mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Graph runs in dev but fails in prod | Defaults and overrides not managed uniformly | Snapshot config after resolving precedence |
| Workers run different config revisions | Non-atomic hot reload | Apply immutable snapshots per epoch |
| Config parses cleanly but graph fails to run | Only syntax checked, missing semantic/graph validation | Validate before allocating resources |
| Node fails to recover old state | Node ID renamed or state schema lacks migration | Stable operator IDs and state migrations |
| Consumers break after adding a field | Inappropriate compatibility policy | Test backward/forward compatibility |
| Rollback cannot read checkpoint | State migrated one-way | Keep savepoints and reverse migration plans |
| Fingerprint changes even though graph didn't | Hashing raw YAML bytes directly | Canonicalize before hashing |
| Secrets leaked in logs/config artifacts | Storing raw credentials or printing full config | Use secret references and redaction |
| Unexpected cycles in graph | Missing DAG/feedback construct checks | Cycle validation and explicit loop contracts |
| Meaningless version bumps | Sharing one version across all layers | Separate config, graph, event, operator, and state versions |
| Silent conversions in adapters | Missing versions/metrics/tests | Declare adapters explicitly and track conversions |

## 18. Practice Exercise

An order-processing graph has a Kafka source, `ValidateOrder` operator, `EnrichCustomer` operator, aggregation by `customerId`, and a database sink.

Current versions:
- Config schema version 1.
- Graph version 1.2.0.
- Event schema `OrderV1` with `orderId`, `customerId`, and `amount`.
- Aggregate state version 1 storing `sum` and `count`.
- Parallelism is 4.

Requested changes:
- Add field `currency` to `Order`.
- Rename config `workers` to `parallelism`.
- Increase parallelism to 8.
- Add `FraudCheck` operator before the sink.
- Extend aggregate state to also store `lastUpdated`.
- Deploy the new graph while the old graph is still running.

Answer:

1. Classify each change under config schema, graph topology, event schema, runtime config, or state schema.
2. Propose how to add `currency` so older consumers still process data during transition.
3. Write the `workers → parallelism` migration rule and identify when automatic migration is unsafe.
4. Explain why increasing parallelism may require rescaling state by `customerId`.
5. Specify input/output ports and type contracts for `FraudCheck`.
6. State when graph version or deployment revision should increment.
7. Design the migration from aggregate state version 1 to version 2.
8. Explain how to produce a stable graph fingerprint when YAML key ordering changes.
9. Propose rollout/canary steps and rollback conditions.
10. List compatibility tests to run prior to release.

### Reference Hints

- `currency` is an event schema change; `workers → parallelism` is a config schema migration; adding `FraudCheck` is a graph topology/operator contract change; `lastUpdated` is a state schema change; `parallelism=8` is runtime configuration.
- Add `currency` as optional with an explicit default or add an adapter reading both `OrderV1` and `OrderV2`; never guess currency units.
- If `workers` and `parallelism` share semantics, migration can rename; if `workers` previously meant physical worker count while `parallelism` means subtask count, an explicit mapping is needed.
- Rescaling must redistribute state according to key-group/partition contracts, not merely change thread counts.
- `FraudCheck` accepts `ValidOrder` and emits `ApprovedOrder`/`RejectedOrder` or a clearly contracted union type.
- Graph version changes when public topology/semantics change; deployment revision increments on every release; config schema version increments when config structure changes.
- State migration adds `lastUpdated` with a deterministic default/migration rule; retain old checkpoints for rollback.
- Fingerprints use canonicalized representations after resolving defaults and normalizing execution-significant fields.
- Canaries must avoid duplicate side effects; rollbacks must check checkpoints, sink schemas, and state migrations.
- Compatibility tests cover config migration, event readers/writers, graph ports, state restore, fingerprints, and rollout consistency.

## 19. Key Takeaways

- Runtime config, graph definitions, event schemas, operator contracts, and state schemas are distinct layers.
- Declarative configs require clear defaults, precedence, units, and immutable snapshots.
- Validation includes syntax, schema, semantic, and graph validation; fail fast before opening resources.
- Graphs must validate node IDs, ports, types, cardinality, edges, and cycle/feedback contracts.
- Backward, forward, and full compatibility must be defined from the standpoint of real readers/writers and schema registries.
- Field changes must consider missing, null, default, units, and semantics; expand-and-contract enables phased rollouts.
- `graphId`, `graphVersion`/`revision`, and `graphFingerprint` serve different purposes.
- Config schemas, event schemas, operators, state, checkpoints, and deployments each have separate versions.
- Restoring checkpoints must verify operator identity, state schemas, partitioning, and checkpoint formats.
- Rollbacks must account for state, offsets, sinks, and side effects; merely reverting config is insufficient.
- Secrets should only be referenced via secret managers; never write raw values into configs or fingerprints.
- Runtime updates must apply snapshots consistently across workers per revision/epoch.

When designing a dataflow program, define **which configuration describes the graph, which schema protects data contracts, which versions govern migrations, and which checkpoints can be restored**. Clear boundaries let graphs be validated, deployed, upgraded, and rolled back in a controlled manner.

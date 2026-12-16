# The Boundary Between Reactive Streams Protocol and Dataflow Graph Semantics

## 1. Why Must We Distinguish Protocol and Graph Semantics?

In **Dataflow Programming**, a program is described as a graph of nodes, ports, and edges. Nodes represent processing operations such as map, filter, join, aggregate, or sink. Edges represent data relationships and dependencies between nodes.

**Reactive Streams** define a protocol for asynchronous components to exchange data with backpressure. The protocol standardizes registration, emitting items, requesting demand, reporting errors, completing, and cancelling subscriptions.

These two layers are closely related yet solve two different questions:

- **Reactive Streams protocol:** how do a Publisher and Subscriber exchange signals?
- **Dataflow graph semantics:** what does the data mean, which operators does it pass through, how is it partitioned/ordered/aggregated, and what must results guarantee?

A logical edge can be implemented using a Flow subscription, bounded queue, channel, or network transport. However, having a subscription does not by itself fully describe the meaning of that edge.

```mermaid
flowchart TB
    G["Logical dataflow graph<br/>nodes, ports, edges, semantics"] --> V["Validate graph contracts"]
    V --> P["Physical plan"]
    P --> A["Runtime adapter"]
    A --> R["Reactive Streams protocol"]
    R --> T["Signals, demand, cancellation"]
    T --> X["Transport / scheduler / buffers"]
```

Merely connecting a Publisher to a Subscriber gives us a signal transport path. To have a true dataflow graph, the runtime must also preserve schemas, keys, ordering, event time, state, error policies, and delivery guarantees required by the graph.

## 2. What Does the Reactive Streams Protocol Specify?

Reactive Streams define four roles:

| Component | Role at Protocol Level |
| --- | --- |
| Publisher | Allows Subscribers to register and emits items per demand. |
| Subscriber | Receives subscription, items, and terminal signals. |
| Subscription | Receives request(n) and cancel(). |
| Processor | Acts as both upstream Subscriber and downstream Publisher. |

Java 9+ provides the corresponding interfaces in java.util.concurrent.Flow. The Flow API standardizes the communication shape; it does not itself provide a full set of operators, planners, or distributed runtimes.

### 2.1. Important Guarantees

At the subscription level, the protocol specifies core principles:

- Subscriber receives onSubscribe before any other signal.
- Publisher does not emit more onNext calls than remaining demand.
- Signals to the same Subscriber are serialized; onNext must not be invoked concurrently for the same subscription.
- onNext must not pass null.
- onError and onComplete are terminal signals.
- Requests with non-positive counts violate the protocol and must be signaled as errors.
- cancel asks the Publisher to stop emitting for that subscription.

Demand is the number of items a Subscriber has requested that the Publisher has not yet emitted. Multiple requests accumulate, bounded above by Long.MAX_VALUE.

### 2.2. What the Protocol Does Not Decide

The protocol does not specify:

- Whether an item is an Order, Event, bytes, or a specific domain object.
- Which node must run before which node in a larger graph.
- Which key is used to partition data.
- Whether two items with the same key must preserve order.
- Which timestamp is event time and how watermarks are computed.
- How long an aggregate retains state.
- Whether retries are allowed to create duplicates.
- Whether a sink has committed data durably.
- Whether a Publisher with multiple Subscribers must broadcast or load-share.

These parts belong to graph semantics, operator contracts, or runtime implementations.

## 3. What Does a Dataflow Graph Specify?

A graph definition should describe at least:

1. **Node identity:** stable ID of each operator.
2. **Ports:** input/output ports and data types.
3. **Edges:** source node/port connected to target node/port.
4. **Schema:** record structure, nullability, and schema version.
5. **Cardinality:** one input can produce 0, 1, or many outputs.
6. **Key/partition:** routing rules by key or partition.
7. **Ordering:** unordered, per-key ordered, or globally ordered.
8. **Time semantics:** event time, processing time, watermarks, and windows if applicable.
9. **State contract:** state scope, retention, checkpoints, and restore.
10. **Failure/delivery:** record failures, stream failures, retries, idempotency, and delivery guarantees.

### 3.1. Example Order-Processing Graph

```mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> F["Filter valid orders"]
    F --> K["Partition by customerId"]
    K --> A["Aggregate by customer"]
    A --> O["Revenue sink"]
```

This graph has clear semantics:

- Source emits Order.
- Validate checks schemas and business rules.
- Filter removes invalid orders.
- Partition ensures identical customerIds route under the same rule.
- Aggregate retains state per customer.
- Sink writes revenue results.

Reactive Streams can transport items between operators, yet the protocol does not know customerId is the partition key or that aggregate must maintain keyed state.

## 4. How Can a Logical Edge Map to a Subscription?

In the simplest case, a one-to-one edge can map directly:

```text
Logical edge:
  node-A.output -> node-B.input

Runtime:
  publisher-A.subscribe(subscriber-B)
```

Direct mapping fits when:

- Output schema of A is compatible with input schema of B.
- Cardinality and ordering contracts are compatible.
- No extra partitioning, serialization, or transformation is needed.
- Demand from B can be propagated back to A properly.
- Errors and cancellation can traverse that boundary.

In real runtimes, an edge may need an adapter:

```mermaid
flowchart LR
    A["Operator A"] --> P["Publisher adapter"]
    P --> Q["Bounded channel / exchange"]
    Q --> S["Subscriber adapter"]
    S --> B["Operator B"]
    B -. "request(n)" .-> S
    S -. "demand propagation" .-> P
```

The adapter can handle type conversion, buffers, executors, metrics, tracing, and demand translation. If the edge crosses processes, the adapter must also serialize, send over the network, validate schemas, and handle reconnections.

## 5. A Subscription Is Not Synonymous with Edge Semantics

A Subscription only represents the signaling relationship between a Publisher and a Subscriber. It does not inherently carry all attributes of a logical edge.

| Edge Property | Directly Represented by Protocol? | Who Is Responsible? |
| --- | --- | --- |
| Item-count demand | Yes, request(n). | Subscription/runtime. |
| Cancellation | Yes, cancel(). | Subscription/runtime. |
| Item payload | Yes, via onNext(T). | Data contract/operator. |
| Schema version | No. | Graph contract/serializer. |
| Partition key | No. | Graph planner/partitioner. |
| Per-key ordering | No. | Operator/runtime. |
| Event time/watermark | No. | Time-aware operator/runtime. |
| Stateful aggregation | No. | Operator/state backend. |
| Exactly-once sink commit | No. | Checkpoints/transactions/sink. |
| Retry policy | No. | Runtime/application policy. |

Therefore, do not treat calling subscribe as completing the implementation of a dataflow edge. It only establishes part of the transport protocol.

## 6. Operator Cardinality Affects Demand

Demand is measured in the number of items a Subscriber wants to receive. However, how many inputs are required to produce those outputs depends on the operator.

| Operator | Cardinality Relationship | Consequence for Demand |
| --- | --- | --- |
| Map | 1 input -> 1 output | Nearly 1:1 demand propagation. |
| Filter | 1 input -> 0 or 1 output | May need to read more inputs than output demand. |
| FlatMap | 1 input -> 0..N outputs | Must bound inner subscriptions and total demand. |
| Batch(k) | k inputs -> 1 output | One output requires up to k inputs. |
| Expand | 1 input -> N outputs | One input can consume multiple downstream demand units. |
| Aggregate | N inputs -> one or more outputs | Depends on triggers, windows, or completion. |

### 6.1. Map

With a one-to-one map, if downstream requests 20 outputs, the processor normally needs at most 20 new inputs when no buffer or in-flight items exist.

### 6.2. Filter

Downstream requests 20 outputs. If the first 15 inputs are dropped by the filter, the processor must keep fetching inputs until 20 outputs are found, upstream completes, or an error occurs.

If the filter continuously drops nearly all data, upstream demand can greatly exceed downstream demand. The runtime must bound synchronous drain loops to avoid holding threads too long and coordinate with upstream demand.

### 6.3. FlatMap

One input can spawn an inner Publisher. If 100 inputs spawn inner publishers concurrently and each inner publisher emits rapidly, in-flight items can surge. The processor must bound concurrency, buffers, and demand for each inner subscription.

### 6.4. Batch and Aggregate

A BatchProcessor may need 100 inputs before emitting one batch output. An AggregateProcessor may only emit when a window closes or a watermark advances. A downstream request cannot always be translated directly into the same upstream request.

## 7. Fan-Out: One Node Has Multiple Downstreams

A Publisher can accept multiple subscribe calls, yet the protocol does not require every implementation to broadcast the exact same item to every Subscriber.

Graph fan-out can carry different semantics:

- **Broadcast:** every branch receives a copy of each item.
- **Multicast with replay:** new branches can receive previously emitted data.
- **Load balancing:** each item is delivered to one of the consumers.
- **Branching:** an operator routes items by predicate into a specific branch.

These are distinct semantics, even though all can use Publisher/Subscriber at the protocol layer.

```mermaid
flowchart TB
    P["Source publisher"] --> B["Broadcast operator"]
    B --> S1["Audit subscriber"]
    B --> S2["Analytics subscriber"]
    B --> S3["Notification subscriber"]
```

### 7.1. Backpressure in Fan-Out

When broadcasting to three branches and one branch is slow, the runtime must choose a policy:

- Slow down the entire source to match the slowest branch.
- Maintain separate buffers for each branch.
- Cancel the slow branch when limits are exceeded.
- Discard items according to an allowed drop policy.
- Write the slow branch to a durable queue to decouple rates.

No single choice fits every workload. For example, an audit log may forbid losing events; dashboard telemetry may allow dropping samples; notifications may require retries.

### 7.2. Do Not Share One Subscription Across Multiple Branches

Each Publisher-Subscriber relationship has its own Subscription. If a graph node broadcasts to multiple branches, the runtime manages multiple subscriptions and separate demand, then applies the declared fan-out policy.

## 8. Fan-In: Multiple Upstreams Entering One Operator

A Subscriber per protocol receives one Subscription for one upstream relationship. If a graph has two inputs such as join(left, right), you cannot simply call subscribe from two Publishers into the same Subscriber as if the protocol natively understands two streams.

Fan-in needs a dedicated operator:

```mermaid
flowchart TB
    L["Left publisher"] --> ML["Internal left subscriber"]
    R["Right publisher"] --> MR["Internal right subscriber"]
    ML --> J["Join processor / coordinator"]
    MR --> J
    J --> O["Downstream publisher"]
    O --> S["Subscriber"]
```

The join operator creates separate internal subscribers for each input, manages subscriptions and state for both sides, and emits outputs through one downstream Publisher.

### 8.1. Semantics of Join

The graph must declare:

- Join keys and schemas of both sides.
- Inner, left outer, semi, or anti join.
- How duplicate keys are handled.
- Output ordering guarantees.
- State retention and cleanup.
- For unbounded streams, windows/time bounds to prevent unbounded state growth.

Reactive Streams only transport items and demand. They do not define join operations or state matching.

### 8.2. Combining Two Independent Branches Is Not a Keyed Join

CompletableFuture's thenCombine waits for two futures to finish and combines two values. Stream joins typically match many items arriving over time, potentially requiring keys, windows, watermarks, and state. You cannot replace a stream join with a single combination of two futures when data is unbounded.

## 9. Ordering: Protocol Order vs. Business Order

The protocol requires signals of a single subscription to be serialized. That does not mean the graph already provides all ordering guarantees required by the business domain.

Distinguish:

- **Signal serialization:** never calling multiple onNext concurrently on the same Subscriber.
- **Publisher emission order:** the order of items emitted by a Publisher on a subscription.
- **Source order:** the original data order at the source.
- **Per-key order:** event order for the same key.
- **Global order:** total order of all events across multiple partitions.

A Publisher may emit sequentially while the source was processed in parallel earlier, causing original business order to be lost.

### 9.1. Global Order Is Expensive

Preserving global order during distributed processing may require sequence numbers, reorder buffers, or a single coordinator. This increases memory, latency, and can reduce parallelism.

### 9.2. Per-Key Order Is Usually More Practical

Many applications only need order within the same customerId, accountId, or deviceId. The graph can partition by key and ensure one key is processed sequentially. The protocol knows nothing of this key; partitioners and keyed operators are responsible.

### 9.3. Unordered Enables Optimization Opportunities

If the business domain does not require ordering, the graph can declare unordered. The runtime is permitted to reorder, batch, or combine within semantic bounds. Drop ordering only when downstream truly does not need it.

## 10. Partitioning and Key Affinity

Reactive Streams request(n) counts items; it does not describe partition keys. A dataflow engine usually needs a partition contract to route records:

```text
partition = hash(key) mod partitionCount
```

For example, all events with the same accountId go to the same logical partition to update state sequentially.

### 10.1. Logical Partitions and Workers

The graph should declare logical partitioning such as hash-by-accountId. The physical planner maps partitions to concrete workers, threads, or processes. Avoid hardcoding hostnames into the graph definition unless that is a domain topology constraint.

### 10.2. Repartitioning and Exchanges

When two inputs join by key yet are partitioned by different keys, the runtime may need a shuffle/exchange. An exchange is a physical plan detail, while partition key and join key semantics come from the graph.

### 10.3. Skew

A single key accounting for 80% of records can make one partition hot even while the demand protocol is completely valid. Key distribution statistics, local pre-aggregation, or salting are needed if the computation permits.

## 11. Event Time, Processing Time, and Watermarks

The Reactive Streams protocol has no concept of event time or watermarks. onNext only delivers an item. If the graph must process by event time, timestamps must be carried in an envelope or metadata and understood by the runtime/operators.

Example:

```java
import java.time.Instant;

record EventEnvelope<T>(
        String key,
        Instant eventTime,
        long sequence,
        T payload
) {}
```

This envelope carries:

- key for partitioning or preserving per-key order.
- eventTime for computing windows.
- sequence for detecting duplicates or reordering if needed.
- payload as the business data.

A watermark is metadata indicating that the runtime believes event time has progressed to a certain point per policy. It is not a standard signal in Flow.Subscriber. A runtime can represent watermarks as separate control events or a metadata side channel.

### 11.1. Late Events

The graph needs a policy for late-arriving events:

- Allow updating closed windows within a grace period.
- Route late events to a side output.
- Discard overly late events.
- Reopen windows and emit corrections.

These decisions belong to time/window semantics, not request(n).

## 12. State, Checkpoints, and Delivery Guarantees

The Reactive Streams protocol does not persist operator state. A Processor may keep state in memory, yet the protocol does not define how to checkpoint, restore, or migrate state.

The graph state contract should specify:

- Whether state is global or keyed.
- State schema and version.
- Retention/TTL.
- Snapshot/restore requirements.
- Rescaling or migration rules.

### 12.1. Demand Is Not Durable Acknowledgment

request(10) means the Subscriber is ready to receive up to 10 items per demand. It does not mean those 10 items were processed successfully or committed to a database.

### 12.2. onNext Is Not a Durable Commit

When a Publisher calls onNext, it hands an item to the Subscriber per protocol. If the Subscriber updates memory and the process crashes before the sink commits, the protocol does not automatically recover data.

### 12.3. Exactly-Once Requires Mechanisms Outside the Protocol

End-to-end exactly-once typically requires coordinating source offsets, state checkpoints, transactional sinks, or idempotent writes. Using Flow Publisher/Subscriber alone does not create exactly-once.

### 12.4. Retries Can Create Duplicates

If the runtime replays items after a failure, the Subscriber may see the same event multiple times. The graph needs appropriate idempotency keys, deduplication, or transaction semantics.

## 13. Error Semantics: Stream Errors vs. Record Errors

The protocol has onError as a terminal signal for a subscription. Upon emitting onError, the Publisher ends that subscription.

In a graph, distinguish:

| Error Type | Meaning | Typical Handling |
| --- | --- | --- |
| Stream failure | Source or operator cannot continue the stream. | onError, retry/restart per runtime policy. |
| Record failure | One record is invalid or unprocessable. | Side output, DLQ, skip, or correction. |
| Infrastructure failure | Network, worker, or storage error. | Retry, failover, checkpoint recovery. |
| Business rejection | Record violates business rules. | Normal rejection result or error branch. |

Do not use onError for every validation failure if the graph needs to continue processing other records. Wrap results in Success/Failure data or route errors through a side output.

### 13.1. Retries Are Not Specified by the Protocol

The protocol does not define retry counts, backoff, jitter, or retryable exceptions. The runtime/application must specify policies. Retrying side effects requires idempotency or transactions.

### 13.2. Terminal Signals and Graph Lifecycle

onComplete ends one subscription normally. It does not necessarily mean the whole graph has finished: the graph may have multiple active sources, branches, or windows. The graph coordinator must define global completion conditions.

## 14. Protocol Cancellation vs. Graph Cancellation

Subscription.cancel() cancels a single Publisher-Subscriber relationship. Graph cancellation has a broader scope:

- Cancel source subscriptions.
- Cancel inner subscriptions of flatMap.
- Stop scheduled tasks/timers.
- Stop network exchanges.
- Flush or roll back buffers per policy.
- Release state/resources.
- Prevent sinks from receiving further output.

If one graph branch fails, the coordinator may cancel remaining branches per failure policy. This is graph-level orchestration, not automatically performed by the Flow protocol.

Cancellation is usually best effort. It does not roll back already-committed side effects; if compensation is needed, the graph must define it separately.

## 15. Runtime Adapter: Where the Two Layers Meet

A layered architecture can consist of:

```mermaid
flowchart TB
    GD["Graph definition<br/>node / edge / schema / semantics"] --> VA["Graph validator"]
    VA --> PP["Physical planner"]
    CAP["Runtime capabilities"] --> PP
    PP --> RA["Reactive runtime adapter"]
    RA --> SUB["Flow subscriptions"]
    RA --> BUF["Bounded buffers"]
    RA --> EX["Executor / scheduler"]
    RA --> ST["State / checkpoint adapter"]
    SUB --> OPS["Operator implementations"]
    BUF --> OPS
    EX --> OPS
    ST --> OPS
```

The runtime adapter is where logical contracts turn into concrete protocols and resources. It must:

1. Validate schema/port compatibility.
2. Check whether the runtime has required capabilities.
3. Instantiate operators.
4. Wire Publishers/Subscribers or Processors.
5. Translate demand according to cardinality.
6. Apply partitioning, ordering, and buffer policies.
7. Propagate errors/cancellations per graph policy.
8. Attach metrics, tracing, and lifecycle management.

### 15.1. Capability Negotiation

For example, a graph requires per-key ordering and bounded backpressure. The runtime must prove it has partition affinity and demand control. If the graph requires event-time watermarks while the runtime only supports processing time, the planner must reject it or require the configurator to explicitly accept different semantics.

### 15.2. One Logical Edge Is Not Necessarily One Physical Connection

One logical edge may be split into multiple channels by partition. Conversely, multiple logical edges may share one network connection or multiplexed channel. The logical graph and physical topology are related, not identical.

## 16. Java 17 Example: Declaring an Edge Contract and Wiring Flow

The following example illustrates a graph contract separated from Flow subscriptions. It defines key, ordering, and in-flight limits at the graph layer; the adapter validates and then connects the Publisher to the Subscriber.

Java 17+ code, save as FlowGraphBoundaryDemo.java:

```java
import java.util.Objects;
import java.util.concurrent.Flow;

public final class FlowGraphBoundaryDemo {
    enum Ordering {
        UNORDERED,
        PER_KEY,
        GLOBAL
    }

    enum Partitioning {
        NONE,
        HASH_BY_KEY
    }

    record EdgeContract(
            String edgeId,
            String keyField,
            Partitioning partitioning,
            Ordering ordering,
            int maxInFlight) {
        EdgeContract {
            Objects.requireNonNull(edgeId);
            Objects.requireNonNull(partitioning);
            Objects.requireNonNull(ordering);
            if (edgeId.isBlank() || maxInFlight <= 0) {
                throw new IllegalArgumentException("Invalid edge contract");
            }
            if (partitioning == Partitioning.HASH_BY_KEY
                    && (keyField == null || keyField.isBlank())) {
                throw new IllegalArgumentException(
                        "HASH_BY_KEY requires keyField");
            }
        }
    }

    record RuntimeCapabilities(
            boolean boundedDemand,
            boolean perKeyOrdering,
            boolean globalOrdering,
            boolean keyedPartitioning) {}

    static void validate(
            EdgeContract edge, RuntimeCapabilities capabilities) {
        if (edge.maxInFlight() > 0 && !capabilities.boundedDemand()) {
            throw new IllegalStateException(
                    "Runtime does not support bounded demand");
        }
        if (edge.partitioning() == Partitioning.HASH_BY_KEY
                && !capabilities.keyedPartitioning()) {
            throw new IllegalStateException(
                    "Runtime does not support keyed partitioning");
        }
        if (edge.ordering() == Ordering.PER_KEY
                && !capabilities.perKeyOrdering()) {
            throw new IllegalStateException(
                    "Runtime does not support per-key ordering");
        }
        if (edge.ordering() == Ordering.GLOBAL
                && !capabilities.globalOrdering()) {
            throw new IllegalStateException(
                    "Runtime does not support global ordering");
        }
    }

    static <T> void connectDirectly(
            EdgeContract edge,
            RuntimeCapabilities capabilities,
            Flow.Publisher<T> publisher,
            Flow.Subscriber<T> subscriber) {
        validate(edge, capabilities);

        // Direct subscription only wires the protocol.
        // A production adapter must also enforce key, ordering,
        // buffering and max-in-flight semantics.
        publisher.subscribe(subscriber);
    }
}
```

Points to observe:

- EdgeContract describes logical requirements of an edge.
- RuntimeCapabilities describes runtime capabilities.
- validate rejects the graph when the runtime lacks required capabilities.
- connectDirectly only establishes the Flow subscription.
- The comment in the adapter reminds that subscriptions do not enforce key/order/buffer policies automatically.

### 16.1. Limitations of the Example

- This is a skeleton illustrating architectural boundaries, not a complete Flow runtime.
- maxInFlight must be enforced by actual Subscriber demand and bounded buffers; validate alone does not bound item counts.
- Keyed partitioning and ordering require operator/transport support.
- The example does not yet handle fan-in, fan-out, checkpoints, retries, or distributed exchanges.

## 17. Testing Protocol and Graph Semantics Separately

The two layers need two distinct groups of tests.

### 17.1. Protocol Tests

Verify:

- onSubscribe appears before other signals.
- Never emits beyond demand.
- Invalid requests lead to errors.
- Signals are serialized.
- onError/onComplete are terminal.
- cancel is honored.
- No null emissions.

If implementing a general-purpose Publisher/Processor yourself, use the Reactive Streams TCK or an equivalent contract test suite.

### 17.2. Graph Semantics Tests

Verify:

- Output/input schemas are compatible.
- Filters keep the right records.
- Keys are partitioned properly.
- Per-key ordering is preserved.
- Joins/aggregates produce accurate results.
- Watermarks/windows and late events follow policy.
- State is checkpointed/restored.
- Retries do not multiply side effects beyond contract.
- Sinks commit per declared delivery guarantees.

### 17.3. Adapter Integration Tests

Verify the boundary between the two layers:

- Demand propagates properly across the operator chain.
- Filter/flatMap does not exceed buffers.
- Cancellation reaches sources and inner subscriptions.
- Errors propagate per graph policy.
- Serialization/schema versions are compatible.
- Slow subscribers do not cause unbounded memory growth.

Passing a protocol test does not prove graph semantics are correct. Passing a graph unit test also does not prove the implementation complies with the Reactive Streams protocol.

## 18. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating subscribe as complete edge implementation | Missing keys, schemas, ordering, and lifecycle. | Define edge contracts and adapters. |
| Thinking request(n) is acknowledgment | Confuses demand with successful processing/commit. | Separate demand from acks/checkpoints. |
| Thinking Flow provides exactly-once automatically | Can lose or duplicate outputs on retry/replay. | Use transactions, checkpoints, or idempotency. |
| Connecting two Publishers to one Subscriber to join | Violates single-subscription model per subscriber. | Create a join operator with dedicated internal subscribers. |
| Thinking multiple Subscribers always get copies | Wrong for unicast/load-balancing publishers. | Declare broadcast/multicast semantics. |
| Passing demand 1:1 through a filter | Downstream may receive fewer outputs than needed. | Translate demand by cardinality. |
| Ignoring event time and watermarks | Windows/late events processed wrongly. | Declare time semantics in the graph. |
| Confusing signal serialization with business ordering | Events can arrive out of order by key/source. | Declare ordering and partition contracts. |
| Using unbounded queues as adapters | Memory grows when downstream is slow. | Bounded buffers and demand propagation. |
| Using onError for record rejection | One bad record kills the entire subscription. | Side outputs or result envelopes. |
| Thinking cancel rolls back side effects | Committed data is not undone. | Separate transactions or compensation. |
| Testing only the protocol | Join/window/state logic may still be wrong. | Test protocol, graph, and adapters separately. |

## 19. Process for Designing the Reactive Streams / Dataflow Boundary

### Step 1 — Define Graph Semantics

Declare nodes, ports, schemas, cardinality, keys, ordering, time, state, and failure policies before picking transport.

### Step 2 — Identify Protocol Boundaries

Decide which edges use Flow Publisher/Subscriber and which need dedicated channels, exchanges, or adapters.

### Step 3 — Define Demand Policies

Determine max in-flight, batch size, buffer capacity, and how operators translate demand upstream.

### Step 4 — Define Fan-In/Fan-Out

Choose broadcast, load balancing, merge, join, or branch routing. Document policies when one branch lags.

### Step 5 — Choose Ordering and Partition Contracts

Specify unordered, per-key, or global ordering. Choose partition keys and skew-mitigation strategies.

### Step 6 — Define Time/State Semantics

Choose event time, watermarks, windows, state retention, checkpoints, and restore behavior.

### Step 7 — Define Failure/Delivery Semantics

Distinguish record failures from stream failures; specify retries, idempotency, duplicate handling, and sink commits.

### Step 8 — Check Runtime Capabilities

Ensure the runtime supports all mandatory semantics. Fail fast when required capabilities are missing.

### Step 9 — Implement Adapters

Connect Publishers/Subscribers, manage Processors, buffers, executors, serialization, metrics, and cancellation.

### Step 10 — Test Each Layer

Run protocol tests, graph semantics tests, and adapter integration tests with fast/slow subscribers, errors, cancellations, and skewed workloads.

## 20. Self-Assessment Exercises

**Exercise A — Layer Distinction.** Does request(100) belong to the Reactive Streams protocol or graph semantics?

**Hint:** Protocol. It expresses item-count demand.

**Exercise B — Partition Key.** Which layer owns routing all Orders with the same customerId to one logical partition?

**Hint:** Graph/partition semantics and physical runtime; the Flow protocol has no knowledge of keys.

**Exercise C — Exactly-Once.** Does a Subscriber receiving onNext mean the item is durably committed?

**Hint:** No. The protocol only delivers items; committing requires sink/transaction/checkpoint contracts.

**Exercise D — Fan-In.** Why can two Publishers not arbitrarily call subscribe with the same Subscriber to create a join?

**Hint:** Each protocol Subscriber manages one upstream subscription; a join requires an operator managing multiple separate subscriptions and state matching.

**Exercise E — Filter Demand.** Downstream requests 5 outputs, yet a filter drops the first 20 inputs. What must the Processor do?

**Hint:** Keep pulling inputs within buffer/concurrency bounds until 5 outputs are found or upstream terminates/errors.

**Exercise F — Ordering.** Do serialized onNext signals guarantee events for an accountId remain in source order?

**Hint:** No. Signal serialization only prevents concurrent callbacks; per-key order requires partitioners and ordering contracts.

**Exercise G — Event Time.** Does the Flow API have a standard watermark signal?

**Hint:** No. Event time/watermarks are graph/runtime semantics, which can be carried via envelopes or control channels.

**Exercise H — Testing.** Why is passing the protocol TCK still insufficient to conclude a dataflow graph is correct?

**Hint:** The TCK checks protocol behavior; it does not verify joins, partitioning, ordering, windows, state, or business delivery semantics.

## 21. Key Takeaways

**Reactive Streams is a protocol for exchanging signals and demand; a dataflow graph is a model describing processing meaning and data guarantees.** Publisher, Subscriber, Subscription, and Processor provide an asynchronous transport foundation with backpressure. The graph adds schema, cardinality, keys, ordering, event time, state, errors, and delivery semantics.

A logical edge can use a subscription, yet a subscription does not automatically enforce the edge's full contract. Runtime adapters must translate demand by cardinality, manage fan-in/fan-out, partitioning, buffers, state, cancellation, and errors. Test the protocol, graph semantics, and adapters separately to know precisely what each layer guarantees.

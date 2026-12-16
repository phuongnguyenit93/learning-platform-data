# Key Partitioning, Round-Robin, and Broadcast

## 1. Why Does a Distributed Dataflow Need Routing Strategies?

In **Dataflow Programming**, an operator can run across multiple workers to process data in parallel. When data moves from one operator to another, the runtime must decide which worker or partition each record is sent to. That decision directly impacts state correctness, processing order, load balance, and the volume of data transmitted over the network.

For example, an order-processing pipeline might:

- Receive order events from multiple tenants.
- Compute total revenue per customer.
- Write results to storage partitions.

If every event for the same customer must update the same state, they must be routed to the same partition. If each record is an independent unit of work, we can distribute records in rotation to balance counts. If a worker needs a copy of a small configuration table to process locally, we can broadcast configuration records to all partitions.

Three common strategies are:

1. **Key partitioning:** records with the same key are routed to the same partition.
2. **Round-robin / rebalance:** records are distributed across partitions in turn to balance record counts.
3. **Broadcast:** each record is replicated to all target partitions.

```mermaid
flowchart TB
    S["Source records"] --> R{"Routing strategy"}
    R -->|"Key partitioning"| K["Hash by key"]
    R -->|"Round-robin"| RR["Next partition"]
    R -->|"Broadcast"| BC["Copy to all partitions"]
    K --> P0["Partition 0"]
    K --> P1["Partition 1"]
    K --> P2["Partition 2"]
    RR --> P0
    RR --> P1
    RR --> P2
    BC --> P0
    BC --> P1
    BC --> P2
```

No single strategy is best in all cases. Key partitioning prioritizes affinity and state locality; round-robin prioritizes even distribution of record counts; broadcast prioritizes letting every worker see the same data. Choosing the wrong strategy can produce incorrect results, lose ordering, or multiply network traffic by the number of partitions.

## 2. Concepts to Distinguish

| Concept | Meaning |
| --- | --- |
| **Record/event** | A data element flowing through the graph. |
| **Key** | An identifier value for the logical group a record belongs to, e.g., tenant or account. |
| **Partition** | A logical unit of data that is routed, stored, or processed independently. |
| **Subtask/worker** | A process or task executing a portion of an operator. |
| **Partitioner/router** | The component deciding which partition a record goes to. |
| **Exchange/shuffle** | A data transfer boundary between tasks, potentially across the network. |
| **Parallelism** | The number of tasks that can execute concurrently for an operator. |
| **Fan-out** | One record being sent to multiple destinations. |
| **Skew** | Uneven distribution of load or record counts across partitions. |

Partitions and workers are not necessarily one-to-one. One worker can own multiple partitions; a partition can be moved to another worker during rescaling. A partition is a logical unit for distributing data and state, whereas a worker is an executing resource unit.

### 2.1. Routing Is Part of the Data Contract

A router does not only decide where processing happens. It also affects:

- Which records can access the same state.
- Whether records with the same key can be processed sequentially.
- Whether one record produces one copy or multiple copies.
- Whether downstream needs to merge or deduplicate.
- How data and state are moved when adding workers.

Therefore, changing the partitioner or partition count can change the pipeline's semantics, not merely its performance configuration.

## 3. Key Partitioning

Key partitioning sends all records with the same key to the same partition within a given mapping. A common implementation takes the hash of the key and maps it onto the number of partitions:

\[
partition(k)=\operatorname{floorMod}(hash(k),P)
\]

Where:

- **k** is the partition key.
- **hash(k)** is an agreed-upon hash function.
- **P** is the total number of partitions.
- **floorMod** yields a result in **0..P-1** even when the hash is negative.

Example:

```text
partition = floorMod(hash(tenantId + ":" + customerId), 8)

customer-A -> partition 3
customer-B -> partition 6
customer-A -> partition 3
customer-C -> partition 1
```

Both records for **customer-A** always reach partition 3 under the same mapping, allowing them to update the same keyed state. Other keys can be processed in parallel on other partitions.

### 3.1. When to Use Key Partitioning?

- Summing, counting, or updating state per customer/account/device.
- Processing an event sequence that must preserve ordering per entity.
- Joining two streams on the same business key.
- Distributing data to database shards by key.
- Maintaining per-key local caches or state.

### 3.2. Choosing the Right Partition Key

The partition key must reflect the state scope and business invariants. If a multi-tenant system only uses **customerId** when IDs can collide across tenants, data can get mixed. A composite key **(tenantId, customerId)** is safer in that case.

Avoid choosing a field that has the same value for most records. If every event uses the key **GLOBAL**, all records pile into one partition and parallelism is wasted.

A good key usually:

- Is stable over the state's lifecycle.
- Has a sufficiently diverse distribution.
- Is normalized identically across all producers.
- Has clear semantics with respect to tenant and business scope.
- Does not expose unnecessary sensitive data in routing or logs.

### 3.3. Hash Partitioning Does Not Preserve Global Order

Key partitioning can preserve affinity for the same key. If the source emits sequentially, the partition queue is FIFO, and a single owner processes sequentially, the arrival order of events with the same key can be preserved. However, it does not automatically guarantee:

- Event-time order when events arrive out of order.
- Ordering across multiple concurrent producers.
- Ordering across different keys.
- Global order across the entire graph.

If business logic requires ordering by sequence number or event time, separate sequencing/reordering logic is required. Hashing only decides where processing happens.

## 4. Round-Robin Distribution (Rebalance)

Round-robin distributes records cyclically in turn:

```text
Partition count = 3

Record 1 -> P0
Record 2 -> P1
Record 3 -> P2
Record 4 -> P0
Record 5 -> P1
Record 6 -> P2
...
```

If a single router emits sequentially and partitions are always ready to receive, record counts across partitions differ by at most one record at any prefix of the distribution sequence. With multiple concurrent producers, an atomic counter can dispense unique turns, though downstream completion order may still differ from the turn-assignment order.

### 4.1. When to Use Round-Robin?

- Records can be processed independently without per-key local state.
- You want to divide record counts evenly across workers.
- You want to avoid one partition continuously receiving all data from a single source.
- You want to distribute stateless work before a CPU-intensive step.
- You want to rebalance data after an upstream operator produces a skewed distribution.

### 4.2. Balancing Record Counts Does Not Mean Balancing Cost

Suppose 3 partitions each receive 100 records in turn. If P0's records take 1 ms, P1's take 10 ms, and P2's take 100 ms, the counts are equal while processing times differ drastically.

Round-robin balances **dispatch counts**; it does not measure:

- Record byte size.
- Per-record CPU time.
- Number of I/O accesses.
- Number of outputs a record generates.
- State or resources a record requires.

If processing cost varies widely, consider weighted round-robin, least-loaded scheduling, or work stealing. These approaches require load observation and can sacrifice deterministic record placement.

### 4.3. Round-Robin Breaks Key Affinity

Two events with the same **customerId** can be sent to two different partitions. Therefore, round-robin is unsuitable for updating keyed state directly without an additional synchronization or key-regrouping step.

A pipeline can use round-robin during stateless stages, then shuffle by key before aggregation:

```mermaid
flowchart LR
    S["Source"] --> RR["Round-robin"]
    RR --> W["Stateless parse / validate"]
    W --> H["Shuffle by customerId"]
    H --> A["Keyed aggregate"]
```

## 5. Broadcast: Sending Records to Every Partition

Broadcast creates a logical copy of a record for each target partition. If there are **P** partitions, one input record produces **P** deliveries:

\[
fanout(record)=P
\]

```mermaid
flowchart TB
    E["One config/event"] --> B["Broadcast"]
    B --> P0["Partition 0"]
    B --> P1["Partition 1"]
    B --> P2["Partition 2"]
    B --> P3["Partition 3"]
```

Broadcast is useful when every worker needs the same data for local processing:

- Small reference tables or code catalogs.
- New configurations that apply to all partitions.
- Rule lists or feature flags.
- Control events such as epoch start/end.
- Small dimension data used in a broadcast join.

### 5.1. Broadcast Join

Suppose a very large transaction stream is partitioned by **productId**, while the product table is relatively small. You can broadcast product table updates to all workers. Each worker maintains a local lookup copy and joins transactions belonging to its partition without shuffling the entire transaction stream across the network.

```mermaid
flowchart LR
    F["Large fact stream"] --> K["Partition by productId"]
    K --> P0["Worker 0"]
    K --> P1["Worker 1"]
    D["Small dimension table"] --> B["Broadcast updates"]
    B --> P0
    B --> P1
    P0 --> J0["Local join"]
    P1 --> J1["Local join"]
```

The benefit is avoiding shuffling large data. In return, each worker must hold a copy of the dimension state; dimension updates must be versioned and applied in a consistent order.

### 5.2. Broadcast Is Not Free Multicast

Broadcast adds traffic and state:

- Each input record can generate P transmissions.
- A large payload is replicated to every worker.
- Slow workers can accumulate their own backlogs.
- If every worker emits output for each copy, downstream can receive P identical results.
- Old and new configuration copies can coexist if versions are not managed.

Therefore, broadcast is generally suited for small, infrequently changing data or data with an explicit versioning mechanism. Do not broadcast a large data stream just to avoid designing a partition key.

### 5.3. Broadcast State Needs Version Management

One worker may receive a transaction event before receiving a new dimension update, while another worker has already received that update. If results must be consistent against the same reference version, events need to carry a version or the runtime needs barriers/epochs to synchronize updates.

Example:

```text
dimension version 12 -> broadcast
transaction T1 requires dimension version >= 12
worker 0 has version 12 -> can process T1
worker 1 has version 11 -> must wait or route by policy
```

Broadcast guarantees delivery to every destination according to topology, but it does not automatically guarantee every destination has applied an update before processing subsequent events.

## 6. Comparing the Three Strategies

| Criterion | Key partitioning | Round-robin | Broadcast |
| --- | --- | --- | --- |
| Goal | Keep records with the same key in the same partition. | Distribute turns relatively evenly. | Every partition receives every record. |
| Deliveries per record | Usually 1. | 1. | P. |
| Key affinity | Yes. | No. | Every partition sees the record. |
| Per-key state | Suitable for single-owner. | Needs regrouping/extra synchronization. | Each partition has its own copy of state. |
| Record count balance | Depends on key distribution. | Good by dispatch turn. | Every partition receives the same count. |
| Hot keys | Can create skew. | Can spread evenly but breaks key affinity. | Every partition bears the load of that record. |
| Network cost | One exchange to the owner. | One exchange to the selected partition. | Scales with partition count. |
| Ordering | Can preserve per-key order if runtime supports it. | Does not preserve per-key affinity. | Each target must maintain its own order. |
| Use cases | Aggregation, keyed state, keyed joins. | Stateless work, rebalancing. | Small config/reference data, broadcast joins. |

### 6.1. Questions for Choosing a Router

- Do records with the same key need to read/write the same state? Choose key partitioning.
- Are records independent and need count-based load balancing? Choose round-robin.
- Does every worker need to receive all records to update a local copy? Choose broadcast.

If multiple properties are needed together, stages can be combined: broadcast configuration, round-robin stateless work, then key partition before aggregation.

## 7. Repartitioning, Shuffling, and Exchange Types in a Graph

In a DAG, a router typically sits on an edge connecting two operators. Several exchange types can be distinguished:

| Exchange | Behavior | Purpose |
| --- | --- | --- |
| **Forward/local** | Keeps records on the corresponding path if topology allows. | Avoid network shuffle. |
| **Keyed/hash partition** | Routes by key hash. | Co-locate the same key under one owner. |
| **Rebalance/round-robin** | Distributes in rotation. | Balance record counts. |
| **Broadcast** | Sends a copy to all downstream partitions. | Replicate shared data. |
| **Global/gather** | Sends all records to one task. | Global aggregation or single sink. |

```mermaid
flowchart TB
    S["Upstream operator"] --> F["Forward"]
    S --> H["Hash exchange"]
    S --> R["Rebalance"]
    S --> B["Broadcast"]
    S --> G["Global gather"]
    F --> D1["Corresponding downstream task"]
    H --> D2["Partition by key"]
    R --> D3["Round-robin tasks"]
    B --> D4["All downstream tasks"]
    G --> D5["Single downstream task"]
```

Each exchange has its own costs and semantics. Global gather can create a bottleneck because all records go to one task. Broadcast can create large fan-out. Hash exchange can create skew if keys are uneven. Forward saves network bandwidth but does not rebalance load.

## 8. Hash Functions, Modulo, and Key Stability

A distributed partitioner must produce the same result for the same key within the committed mapping scope. Several common pitfalls exist:

### 8.1. Negative Hashes

In Java, the remainder operator can return a negative number if the left operand is negative. Using it directly:

```java
int partition = key.hashCode() % partitionCount;
```

can yield a negative result that is not a valid partition ID. Use:

```java
int partition = Math.floorMod(key.hashCode(), partitionCount);
```

### 8.2. Unstable Object Hashes

A custom object might use an identity hash or a hash based on mutable fields. If the same key deserializes into two different objects without properly defined equality/hashing, routing becomes inconsistent.

Use immutable keys with consistent `equals`/`hashCode`, or serialize keys into a canonical format and hash those bytes.

### 8.3. Cross-Language Routing

Java, Python, JavaScript, and other runtimes may not use the same hashing algorithm or string serialization. If multiple languages route into the same partition space, specify:

- Encoding (e.g., UTF-8).
- Unicode and case normalization.
- Composite key serialization format.
- Hash algorithm and version.
- Rule for converting the hash to a partition ID.

Do not use runtime-default hashes if the mapping must remain stable across multiple languages or across restarts/versions.

## 9. Skew and Hot Keys

Hash partitioning only distributes evenly when keys have a reasonably balanced distribution and the hash is unbiased. If one key accounts for most of the traffic, all records for that key pile into one partition:

```mermaid
flowchart LR
    S["Events"] --> H["Hash by customerId"]
    H --> P0["P0: 80% traffic"]
    H --> P1["P1: 7%"]
    H --> P2["P2: 7%"]
    H --> P3["P3: 6%"]
```

Adding workers does not necessarily solve a hot key because that key still belongs to a single owner. Approaches include:

- Optimizing the processing of the hot key.
- Separating key-dependent work from key-independent work.
- Local pre-aggregation followed by merging partial results.
- Salting the key into multiple subkeys if the operation is associative.
- Using shared atomic primitives if storage provides suitable semantics.

### 9.1. Salting for Mergeable Aggregations

For example, view counts can split a hot key into multiple shards:

```text
original key: video-7

video-7#0 -> partial count 120
video-7#1 -> partial count 150
video-7#2 -> partial count 110

final reduce: video-7 -> count 380
```

This increases parallelism for the partial aggregation step, though it requires a merge step. It is not suitable if every update must check sequential invariants such as account balances or order state transitions.

### 9.2. Round-Robin Is Not a Universal Hot-Key Fix

Sending a hot key's records to different partitions breaks state locality and per-key ordering. If downstream needs to aggregate by key, you still have to reshuffle by key or use synchronized shared state. That may merely shift the cost to a later stage.

## 10. Changing Partition Counts and Rescaling

With modulo hashing, the mapping depends on P:

\[
partition(k)=floorMod(hash(k),P)
\]

When P changes, many keys can switch partitions. For instance, going from 4 to 5 partitions remaps most keys to different IDs. If state remains in the old partition while new events route to the new partition, state can be split or restart from empty.

Solutions:

- **Virtual partitions:** keep the logical shard count fixed and change the shard-to-worker mapping.
- **Consistent hashing:** reduces the number of keys that move when adding/removing nodes, though migration is still needed for keys whose owner changes.
- **Rendezvous hashing:** picks owners based on hash scores of the key paired with nodes; typically limits remapping on membership changes.
- **State migration/checkpointing:** transfer state and source positions before switching routing.

No hashing algorithm moves state on its own. Hashing only computes the mapping; the runtime must still transfer ownership and synchronize offsets/checkpoints.

### 10.1. Round-Robin When Partition Count Changes

Round-robin does not hash keys, but adding/removing partitions changes the cycle length of the distribution sequence. This causes no issue if records are independent and do not need affinity. If partitions hold state tied to records/keys, changing the cycle alters where records land and requires migration or regrouping.

### 10.2. Broadcast When Partition Count Changes

When parallelism increases, each broadcast record must be sent to more targets. If dimension state must be initialized for new workers, new workers must receive the current snapshot/version before processing fact events that depend on it.

## 11. Ordering, Duplicates, and Delivery Semantics

### 11.1. Ordering

Key partitioning can preserve per-key order if:

- The same key always maps to the same partition.
- The producer emits in the order to be preserved.
- The exchange/queue preserves order in transit.
- A single owner processes sequentially or enforces explicit sequencing.

Round-robin can split two events with the same key across two partitions, so it does not preserve per-key order. Broadcast sends each record to all partitions, so each destination must receive updates in order if replicas update state.

### 11.2. Duplicates and Retries

During network retries or worker recovery, records can be redelivered. Broadcast already multiplies deliveries by P; retries can create additional duplicates. Consumers need event IDs, sequences, or idempotent updates if duplicates affect results.

### 11.3. Exactly-Once Does Not Come from the Router

A partitioner decides where to send data. It does not guarantee a record is processed only once. Exactly-once requires coordinating source offsets, state, checkpoints, and sink transactions/idempotency within the runtime's capabilities.

### 11.4. Broadcast and Duplicate Outputs

If every partition receives an event and each partition emits a result to a shared sink, the sink may receive P similar results. This may be intended when one processed result per partition is required; if only a single global result is desired, gather/deduplicate or design broadcast state purely for lookups without emitting duplicate outputs.

## 12. Backpressure and Queues at Exchange Boundaries

Each exchange can have queues or network buffers. If downstream is slow:

- Key partitioning can fill up one hot partition's queue while other partitions remain idle.
- Round-robin can route new records to partitions with available space if the router has capacity awareness; pure round-robin does not know which worker is slow.
- Broadcast can be bottlenecked by the slowest worker if the source waits for all targets to acknowledge; or separate queues can fill independently and require a partial delivery policy.

Limits should be defined for:

- Queue capacity by record count and bytes.
- In-flight requests/network buffers.
- Send and acknowledgement timeouts.
- Retry policies and dead-letter paths.
- Policies when a partition is unavailable.

For broadcast, you must decide whether a record is considered successfully emitted only when all partitions receive it, when a quorum receives it, or when each partition maintains an independent offset. That decision affects recoverability and data semantics.

## 13. Java 17 Example: Three Basic Routers

The following example implements three ways to choose partitions:

- **byKey:** the same key is deterministically mapped to one partition.
- **roundRobin:** each call selects the next partition.
- **broadcast:** returns the list of all partitions.

**Java 17+** code, saved as **PartitionRoutingDemo.java**:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public final class PartitionRoutingDemo {
    record Event(
            String tenantId,
            String customerId,
            long sequence,
            String payload) {}

    static final class Router {
        private final int partitionCount;
        private final AtomicInteger cursor = new AtomicInteger();

        Router(int partitionCount) {
            if (partitionCount <= 0) {
                throw new IllegalArgumentException(
                        "partitionCount must be positive");
            }
            this.partitionCount = partitionCount;
        }

        int byKey(String key) {
            Objects.requireNonNull(key, "key");
            if (key.isBlank()) {
                throw new IllegalArgumentException("Blank key");
            }
            return Math.floorMod(key.hashCode(), partitionCount);
        }

        int roundRobin() {
            return Math.floorMod(
                    cursor.getAndIncrement(), partitionCount);
        }

        List<Integer> broadcast() {
            return IntStream.range(0, partitionCount)
                    .boxed()
                    .toList();
        }

        int partitionCount() {
            return partitionCount;
        }
    }

    public static void main(String[] args) {
        Router router = new Router(4);

        Event first = new Event(
                "tenant-1", "customer-A", 1, "order-created");
        Event second = new Event(
                "tenant-1", "customer-A", 2, "order-paid");

        String stateKey = first.tenantId() + ":" + first.customerId();
        int firstPartition = router.byKey(stateKey);
        int secondPartition = router.byKey(
                second.tenantId() + ":" + second.customerId());

        System.out.println("same key partitions = "
                + firstPartition + ", " + secondPartition);

        Map<Integer, Integer> counts = new HashMap<>();
        for (int i = 0; i < 10; i++) {
            int partition = router.roundRobin();
            counts.merge(partition, 1, Integer::sum);
        }
        System.out.println("round-robin counts = " + new TreeMap<>(counts));
        System.out.println("broadcast targets = " + router.broadcast());
        System.out.println("partition count = " + router.partitionCount());
    }
}
```

An illustrative output:

```text
same key partitions = 2, 2
round-robin counts = {0=3, 1=3, 2=2, 3=2}
broadcast targets = [0, 1, 2, 3]
partition count = 4
```

The key's partition ID depends on the actual hash; in the example, two events with the same state key always yield the same ID. Round-robin distributes 10 records as 3, 3, 2, 2; counts differ by at most one record. Broadcast returns all four partitions.

### 13.1. What the Example Does Not Implement

- **String.hashCode()** works for a Java demo; multi-language systems or long-lived mappings must specify canonical serialization and a stable hash.
- Atomic round-robin dispenses turns within one process; multiple independent routers have separate cursors and do not automatically achieve exact cluster-wide distribution.
- Round-robin balances record counts, not bytes or processing time.
- Broadcast only lists targets; a real runtime must transmit copies and manage retries, acknowledgements, and backpressure.
- The example does not migrate state when the partition count changes.

## 14. Example: Choosing Strategies in a Sales Pipeline

A pipeline can combine all three strategies:

```mermaid
flowchart TB
    S["Order events"] --> RR["Round-robin"]
    RR --> V["Parse / validate<br/>stateless"]
    V --> H["Partition by tenantId + customerId"]
    H --> A["Revenue aggregate<br/>keyed state"]
    C["Small tax/config updates"] --> B["Broadcast"]
    B --> A
    A --> O["Partitioned output"]
```

Explanation:

1. Round-robin distributes independent parse/validate work to utilize workers.
2. Before updating revenue, events are shuffled by **(tenantId, customerId)** so all events with the same state key go to one owner.
3. Small tax configuration updates are broadcast so every worker can perform local lookups.
4. Aggregate emits keyed results to the corresponding output partitions.

Note that if tax/config updates are versioned, the aggregate must know which version an order event should use. If partitions apply configuration updates at different times, results can differ across workers.

## 15. Monitoring and Evaluating Distribution Quality

To know whether a router is working properly, observe record distribution and costs per partition:

| Metric | Meaning | Signs to Investigate |
| --- | --- | --- |
| Records per partition | Number of records received. | One partition receives far too many or too few. |
| Bytes per partition | Data volume. | Record counts are even, but bytes are heavily skewed. |
| Processing time per partition | Time spent processing. | A partition has persistently high latency. |
| Queue depth/age | Backlog at exchange/worker. | Queue grows continuously. |
| Key cardinality | Number of distinct keys on a partition. | Skewed key distribution. |
| Top key event rate | Traffic of hot keys. | One key accounts for most traffic. |
| Broadcast fan-out | Number of transmissions per record. | Traffic scales up with parallelism. |
| Broadcast lag/version | Replica state freshness. | Workers use different versions. |
| Repartition/migration bytes | Data moved during rescaling. | Rescaling takes too long or causes network spikes. |
| Retry/duplicate count | Number of redeliveries. | Unstable delivery or sink errors. |

A simple balance indicator is the ratio:

\[
skew=\frac{\max(load_i)}{\operatorname{avg}(load_i)}
\]

Where **load_i** can be record count, bytes, or CPU time of partition i. Choose the right quantity to balance; low record-count skew does not imply low CPU skew.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using round-robin for keyed state | Same key lands on multiple workers, causing split state or races. | Shuffle by key before stateful operators. |
| Choosing a low-cardinality key | A few partitions take most of the traffic. | Use a composite key or handle hot keys in line with semantics. |
| Using remainder directly on negative hashes | Partition ID can be negative. | Use `Math.floorMod`. |
| Using differing default hashes across runtimes | Same key maps to different partitions. | Canonical serialization and a versioned stable hash. |
| Assuming round-robin balances CPU | Heavy records still stall workers. | Balance by cost/bytes or use a least-loaded policy. |
| Broadcasting large, continuous data | Network and state grow with partition count. | Partition by key or broadcast small/versioned snapshots. |
| Not versioning broadcast state | Workers process with different configurations. | Versioning, barriers, or event-time effective versions. |
| Changing partition count without migrating state | New events land on partitions lacking state. | Checkpoints, state migration, and routing cutover. |
| Assuming the router guarantees exactly-once | Retries can create duplicates. | Event IDs, idempotency, and transactions/checkpoints. |
| Unbounded exchange queues | Backlog and memory grow without bound. | Bounded queues, backpressure, and overflow policies. |
| Broadcasting output to a sink without deduplication | One event creates multiple duplicate results. | Define fan-out semantics and output keys. |

## 17. Workflow for Choosing and Implementing a Partition Strategy

### Step 1 — Define Target Operator Semantics

Does the operator need per-key state, independent per-record processing, or for every worker to see the same data? This question determines the router.

### Step 2 — Define Keys and Invariants

If keyed stateful, define the complete key, normalization, and tenant scope. Specify required ordering and whether hot keys exist.

### Step 3 — Choose the Routing Strategy

- Keyed/hash for state locality and keyed joins.
- Round-robin/rebalance for stateless work needing turn-based distribution.
- Broadcast for small data needed on every worker.
- Multiple exchanges can be combined within one graph.

### Step 4 — Choose Partition Count and Hash Contract

Specify partition count, hash algorithm, key serialization, and version. If rescaling is needed, consider virtual partitions or consistent/rendezvous hashing with state migration.

### Step 5 — Define Ordering and Delivery

Specify per-key order, duplicates, retries, broadcast acknowledgements, and output semantics. Do not rely on scheduler order if business logic needs explicit sequencing.

### Step 6 — Set Resource Limits

Configure network buffers, queue capacity, broadcast fan-out, state size, and concurrency. Define backpressure/reject/spill behavior when a partition is slow.

### Step 7 — Test the Distribution

Test uniform keys, skewed keys, a single hot key, uneven payload sizes, broadcast updates, and changing worker counts. Measure records, bytes, CPU, queue age, and migration time.

### Step 8 — Test Rescaling and Recovery

Restart workers mid-partition transition, replay records, and verify state is neither lost nor duplicated. For broadcast state, verify new workers receive the right version before processing dependent events.

## 18. Self-Assessment Exercises

**Exercise A — Choosing a router.** A pipeline computes balances by `accountId`. Transactions for the same account must be applied in order. Which strategy should be used?

**Hint:** Key partitioning by the account key, combined with ordering/sequence rules and a single-writer per key or partition.

**Exercise B — Even distribution.** There are 10,000 independent records and 4 partitions. How does round-robin distribute counts if there are no delivery errors?

**Hint:** Each partition receives 2,500 records. When the total is not divisible by 4, counts across partitions differ by at most one.

**Exercise C — Broadcast.** One configuration record is broadcast to 12 partitions. How many logical deliveries occur? What happens if each partition emits the same output to a shared sink?

**Hint:** 12 logical deliveries. The sink may receive 12 similar outputs; define semantics or deduplicate/gather.

**Exercise D — Hot key.** 60% of events share the same key. Why doesn't adding workers make that key's partition faster? When can salting be used?

**Hint:** Key partitioning still routes that key to a single owner. Salting works for partial aggregates with a valid merge operation, such as sum/count; it does not work for state requiring sequential invariants.

**Exercise E — Negative hash.** Why can `key.hashCode() % 8` return a negative partition? How do you fix it in Java?

**Hint:** Java's remainder operator preserves the sign of the left operand. Use `Math.floorMod(key.hashCode(), 8)`.

**Exercise F — Rescaling.** A modulo-4 hash mapping changes to modulo-5. Can you simply update the config and continue?

**Hint:** No, if partitions hold state. Many keys change partitions; migration/checkpointing and routing cutover are required.

**Exercise G — Broadcast dimension.** A small product table is broadcast, but workers update at different times. Why might join results differ? State how to control this.

**Hint:** Workers may use different dimension versions. Use versions/effective times and barriers or require events to wait for the appropriate version.

## 19. Takeaways

**Key partitioning** routes the same key to the same partition to preserve state locality and support per-key ordering when guaranteed by the runtime. **Round-robin** distributes records in rotation to balance counts, but it does not guarantee balanced cost and does not preserve key affinity. **Broadcast** replicates records to all partitions, useful for small shared data, though traffic and state scale with the target count.

In a distributed dataflow, the three strategies can be combined: round-robin for stateless steps, key partitioning before stateful operators, and broadcast for reference/configuration data. Design them alongside hash contracts, ordering, duplicates, backpressure, hot keys, and state migration during rescaling.

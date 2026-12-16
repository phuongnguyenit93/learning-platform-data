# Grouping by Key and Partitioning Data

## 1. The Role of Keys in a Dataflow Graph

In **Dataflow Programming**, each task consumes data from input edges and emits results to other nodes according to dependency relationships. Transformations like `map` and `filter` can usually process each element independently. However, many problems require **grouping related elements together**: summing revenue per customer, counting errors per service, tracking individual device state, or joining two event streams by order ID.

In such cases, a **key** identifies the group of data to be processed together. A **partition** determines which processing unit or state storage slice receives the data. The two operations are closely related yet carry different meanings:

- **Grouping by key:** determines which records belong to the same logical group for shared computation.
- **Partitioning data:** splits records into portions for storage, transport, or parallel processing.

For example, a sales event stream looks like:

```text
{orderId: "O-1", customerId: "A", amount: 120}
{orderId: "O-2", customerId: "B", amount: 200}
{orderId: "O-3", customerId: "A", amount:  80}
{orderId: "O-4", customerId: "C", amount: 300}
```

If the goal is total amount per customer, the right key is `customerId`. After grouping, we obtain `A → 200`, `B → 200`, `C → 300`. If every record with `customerId = A` is routed to the same partition, a single worker can hold A's running total without synchronizing with other workers on every update.

```mermaid
flowchart LR
    I["OrderEvent Stream"] --> K["Extract key customerId"]
    K --> P{"Partition by key"}
    P -->|"partition 0"| W0["Worker 0: keyed state"]
    P -->|"partition 1"| W1["Worker 1: keyed state"]
    P -->|"partition 2"| W2["Worker 2: keyed state"]
    W0 --> O["Aggregated results"]
    W1 --> O
    W2 --> O
```

The crucial requirement is that **the same key is consistently routed to a single state owner at any given time**. That allows multiple keys to execute in parallel while protecting updates that must remain ordered per key.

## 2. Distinguishing `groupBy`, `keyBy`, and `partitionBy`

Operator names vary across libraries, yet they can be distinguished by their **data contracts** and **outputs**.

| Concept | Purpose | Typical Result | Things to Watch |
| --- | --- | --- | --- |
| **`groupBy(key)` on finite sets** | Collects elements sharing the same key into groups. | `Map<Key, List<Value>>` or logical groups. | May retain all data in memory if fully materialized. |
| **`keyBy(key)` on streams** | Tags and routes events by key for stateful processing. | A keyed stream, not necessarily a materialized summary table. | Events arrive continuously with no natural end of group. |
| **`partitionBy(key)` / repartition** | Determines processing destination or storage placement. | `P` physical or logical partitions. | Partition count does not necessarily equal key count or worker count. |
| **`groupByKey` in batch/shuffle** | Moves same-key data together for aggregation/join. | `Key → Values for that key`. | Can trigger network shuffle and buffer many values. |
| **`reduceByKey` / keyed aggregate** | Combines same-key values via accumulation. | `Key → Aggregate`. | Must check associativity/commutativity for distributed aggregation. |

A sound execution chain looks like:

```text
events
  -> map(event -> (customerId, amount))
  -> partitionBy(customerId)
  -> aggregatePerKey(sum)
  -> output(customerId, total)
```

**Grouping** is about the **semantics** of elements sharing a key. **Partitioning** is about **where** elements are processed. A partition usually holds **many keys**. Conversely, during keyed stateful execution, one key normally has only **one owning partition** at a time.

### 2.1. Do Not Treat Batch `groupBy` Like Unbounded Streaming Grouping

For a finite `List<OrderEvent>`, `groupingBy(customerId)` can wait until the entire list is traversed and return groups. For a never-ending sensor stream, "collecting all elements of a key" could consume unbounded memory. A keyed stream normally maintains **incremental state** and emits results per event, periodically, or per **time window**.

For example, "count events for device X every minute" requires defining which window, event time vs. processing time, and when the window is considered complete. The `deviceId` key alone does not answer those questions.

### 2.2. Partitioning Does Not Equal Effective Parallelism

If there are `P = 16` partitions and only `W = 4` workers, each worker typically handles multiple partitions. If there are `W = 32` workers but only 4 partitions carry independent data, fewer than 32 workers have actual work. Furthermore, a **hot key** requiring ordered updates limits parallelism for that key itself, even with idle CPUs on the cluster.

## 3. Choosing Keys to Preserve Semantics

A **good key** must capture which records share dependencies. Before writing a `keySelector` function, answer: "which two elements must share a state instance, a join, or a processing order?"

| Problem | Suggested Key | Why |
| --- | --- | --- |
| Total revenue per customer | `customerId` | All orders of a customer contribute to the same total. |
| Tracking account balance | `accountId` | Changes to one account must coordinate on the same state. |
| Per-device metric windows | `deviceId`, plus window in state | Each device has an independent data series and windows. |
| Error count by service and region | `(serviceId, region)` | Must distinguish the same service across different regions. |
| Join orders with payments | `orderId` | Two event lines should match only when for the same order. |
| Detect duplicate events | `eventId` or canonical identifier | Must define what constitutes "the same event". |

### 3.1. Keys Must Have Stable Semantics

- **Identity:** are empty/null keys allowed? If so, do they form one group or route to an error stream?
- **Normalization:** are `"ACME"` and `"acme"` the same customer? Casing, whitespace, and Unicode rules must be consistent across sources.
- **Versioning:** if key-derivation rules change, will old and new records still route to the same state?
- **Cardinality:** are there many distinct keys or few? A single key carrying 80% of traffic can saturate one partition.
- **Isolation and scope:** `customerId` values might collide across tenants; a composite key `(tenantId, customerId)` is usually safer.

A common mistake is partitioning by `orderId` and later attempting to update **state by `customerId`** without repartitioning: orders for the same customer can then run on different workers and write into separate unmerged local totals.

### 3.2. Distinguish Grouping Key from Event Unique Key

`customerId` indicates **where to update revenue totals**; `eventId` indicates **whether this record is a redelivery**. The two keys serve different purposes. A record redelivered by a broker still carries the same `customerId`, so grouping by `customerId` **does not automatically deduplicate**.

## 4. Common Partitioning Strategies

### 4.1. Hash Partitioning

Pick a partition count `P > 0` and map key `k`:

\[
\operatorname{partition}(k)=\operatorname{floorMod}(\operatorname{hash}(k), P).
\]

With the same hash function, normalization rules, version, and `P`, events sharing a key are directed to the same partition.

```java
static int partitionFor(String key, int partitionCount) {
    if (key == null || partitionCount <= 0) {
        throw new IllegalArgumentException("Invalid key or partition count");
    }
    return Math.floorMod(key.hashCode(), partitionCount);
}
```

`Math.floorMod` avoids negative hashes yielding negative indices. This is an example **inside a single Java program**, not a universal cross-system routing contract: Java, brokers, databases, and other languages can use different hash algorithms or serializations. When routing the same key across multiple components, **define and test a shared partitioning algorithm**.

### 4.2. Range Partitioning

Splits by value ranges, for example:

```text
partition 0: eventTime < 10:00
partition 1: 10:00 <= eventTime < 11:00
partition 2: eventTime >= 11:00
```

Range partitioning is useful for contiguous range queries or time-based storage, yet risks creating a **hot partition** if most new data lands in the latest range. Partitioning by date without sub-partitioning by device can concentrate all current-day traffic onto one point.

### 4.3. Round-Robin and Random

These strategies distribute load evenly overall when records are independent, but **do not route the same key to the same partition**. They fit stateless `map` and `filter` operations or rebalancing stages prior to keyed state. If downstream needs to aggregate by key afterward, an explicit repartition step must be added.

### 4.4. Custom Partitioners, Consistent Hashing, and Virtual Shards

When scaling a cluster, you can use a set of **logical shards** whose count stays more stable than physical worker count, and then map shards onto workers. This decouples **state storage identity** from **current worker placement**.

Consistent hashing generally reduces the number of keys moved when nodes are added/removed compared to naive `hash(key) % nodeCount`, yet **does not guarantee zero state movement**. Verify load balance, version compatibility, and concrete shard assignment policies.

## 5. Grouping and Aggregating: Do Not Retain the Whole Group If Only One Metric Is Needed

Suppose you must sum amounts across one million orders. Building `Map<String, List<Order>>` and storing every order per customer can consume large amounts of memory when only `count` and `sum` are needed.

Instead, **keyed aggregation** keeps a small accumulator per key:

```text
state[customerId] = {count, totalCents}

on OrderEvent e:
  s = state.getOrDefault(e.customerId, {0, 0})
  state[customerId] = {
    count: s.count + 1,
    totalCents: s.totalCents + e.amountCents
  }
```

For sum and count, you can compute **partial aggregates** at the source and merge results:

\[
(\text{count}_1,\text{sum}_1)\ \oplus\
(\text{count}_2,\text{sum}_2)
=
(\text{count}_1+\text{count}_2,\text{sum}_1+\text{sum}_2).
\]

This `\oplus` operation is *associative*, convenient for parallel and distributed execution. When represented using exact non-overflowing integers, the result is also independent of grouping order; with floating-point numbers, **addition order can introduce rounding differences**. Operations like average must store **(sum, count)** and divide after merging; never take the simple average of per-partition averages when partition sizes differ.

Other aggregations may require specialized state structures: min/max, distinct-count, top-K, quantiles, or value lists. Not all have exact merge operations with small state footprints.

## 6. When Must Data Be Shuffled?

In a distributed graph, **shuffle** is the process of transferring data across workers/partitions to bring records that must be processed together to the right place. Example:

```mermaid
flowchart LR
    subgraph input["Input partitioned by file"]
      S0["Input partition 0: A, B, A"]
      S1["Input partition 1: C, A, B"]
    end
    subgraph exchange["Shuffle by customerId"]
      R["Hash routing / network exchange"]
    end
    S0 --> R
    S1 --> R
    R --> T0["State owner: keys assigned to partition 0"]
    R --> T1["State owner: keys assigned to partition 1"]
    R --> T2["State owner: keys assigned to partition 2"]
```

Before shuffle, each file/partition may contain multiple customers; after shuffle, all records with the same `customerId` must reach the same owner for that stage.

Shuffle incurs costs:

1. Reading and serializing intermediate data; may require copying or spilling to disk.
2. Sending data across the network to target partitions.
3. Send/receive buffering, rate control, and connection management.
4. Sorting, grouping, repartitioning, or failure recovery if required by the engine.

Therefore, avoid placing `repartition` between every operator. If the next stage uses **the same key and a compatible partitioner**, the existing partitioning can be preserved. However, prove the data is actually **co-partitioned**: merely having a `customerId` field in two streams is not enough to conclude they share the same partition layout.

### 6.1. Combiner and Pre-Aggregation

For combinable aggregations, you can **pre-aggregate locally at the source**:

```text
worker 0: A -> (count=2, sum=200)
worker 1: A -> (count=1, sum=150)

shuffle two small aggregates
          |
          v
owner A: A -> (count=3, sum=350)
```

This reduces records transmitted over the network, especially when keys repeat frequently per worker. However, a combiner is valid only if the merge operation has the algebraic properties matching desired semantics and no order-dependent side effects.

## 7. Java 17 Example: Keyed Partitioning Followed by Asynchronous Aggregation

The example below uses **`CompletableFuture`** to demonstrate spawning parallel tasks across partitions of a **finite** dataset. It does not emulate every feature of a distributed stream processor.

Goal: each `OrderEvent` has `customerId` and an amount in cents. The same key must land in the same partition; each partition updates its own `Map`; once all tasks complete, the graph merges the aggregates.

```mermaid
flowchart LR
    E["List OrderEvent"] --> P["partitionBy(customerId)"]
    P --> B0["Partition 0 task"]
    P --> B1["Partition 1 task"]
    P --> B2["Partition 2 task"]
    B0 --> A["CompletableFuture.allOf"]
    B1 --> A
    B2 --> A
    A --> M["Merge aggregates"]
    M --> O["Map customerId → Aggregate"]
```

**Java 17+** code, saved as `KeyedPartitionDemo.java`:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class KeyedPartitionDemo {
    record OrderEvent(String eventId, String customerId, long amountCents) {
        OrderEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(customerId, "customerId");
            if (eventId.isBlank() || customerId.isBlank()
                    || amountCents < 0) {
                throw new IllegalArgumentException("Invalid event");
            }
        }
    }

    record Aggregate(String customerId, long count, long totalCents) {}

    static int partitionFor(String key, int count) {
        if (count <= 0) {
            throw new IllegalArgumentException("count must be positive");
        }
        return Math.floorMod(key.hashCode(), count);
    }

    static List<List<OrderEvent>> partitionByCustomer(
            List<OrderEvent> events, int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount <= 0");
        }
        List<List<OrderEvent>> buckets = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            buckets.add(new ArrayList<>());
        }
        for (OrderEvent event : events) {
            Objects.requireNonNull(event, "event");
            buckets.get(partitionFor(event.customerId(), partitionCount))
                    .add(event);
        }
        // Snapshot prevents tasks from reading Lists still modified by caller.
        return buckets.stream().map(List::copyOf).toList();
    }

    static Map<String, Aggregate> aggregateOnePartition(
            List<OrderEvent> events) {
        // One task owns this Map. No shared mutable state.
        Map<String, Aggregate> result = new HashMap<>();
        for (OrderEvent event : events) {
            result.compute(event.customerId(), (key, old) ->
                    old == null
                    ? new Aggregate(key, 1, event.amountCents())
                    : new Aggregate(key,
                            Math.addExact(old.count(), 1),
                            Math.addExact(old.totalCents(),
                                    event.amountCents())));
        }
        return Map.copyOf(result);
    }

    static CompletableFuture<Map<String, Aggregate>> aggregateAsync(
            List<OrderEvent> events, int partitionCount, Executor executor) {
        List<CompletableFuture<Map<String, Aggregate>>> tasks =
                new ArrayList<>();
        for (List<OrderEvent> bucket :
                partitionByCustomer(events, partitionCount)) {
            tasks.add(CompletableFuture.supplyAsync(
                    () -> aggregateOnePartition(bucket), executor));
        }

        CompletableFuture<?>[] futures =
                tasks.toArray(new CompletableFuture<?>[0]);

        return CompletableFuture.allOf(futures).thenApply(ignored -> {
            Map<String, Aggregate> merged = new HashMap<>();
            for (CompletableFuture<Map<String, Aggregate>> task : tasks) {
                // allOf finished: join here does not wait on unfinished tasks.
                for (Map.Entry<String, Aggregate> entry
                        : task.join().entrySet()) {
                    // Each key must have exactly one owning partition.
                    if (merged.putIfAbsent(
                            entry.getKey(), entry.getValue()) != null) {
                        throw new IllegalStateException(
                                "Key appeared in multiple partitions");
                    }
                }
            }
            return Map.copyOf(merged);
        });
    }

    public static void main(String[] args) throws Exception {
        List<OrderEvent> events = List.of(
                new OrderEvent("e1", "A", 500),
                new OrderEvent("e2", "B", 300),
                new OrderEvent("e3", "A", 800),
                new OrderEvent("e4", "C", 700),
                new OrderEvent("e5", "B", 200));

        ExecutorService pool = Executors.newFixedThreadPool(3);
        try {
            Map<String, Aggregate> totals =
                    aggregateAsync(events, 3, pool)
                            .get(2, TimeUnit.SECONDS);
            totals.values().stream()
                    .sorted(Comparator.comparing(Aggregate::customerId))
                    .forEach(System.out::println);
        } finally {
            pool.shutdown();
        }
    }
}
```

Expected output:

```text
Aggregate[customerId=A, count=2, totalCents=1300]
Aggregate[customerId=B, count=2, totalCents=500]
Aggregate[customerId=C, count=1, totalCents=700]
```

### 7.1. Explaining the Task Graph in the Example

1. `partitionByCustomer` traverses the input **once**, placing each event into the bucket matching the hash of `customerId`. `List.copyOf` freezes bucket lists; `OrderEvent`s are records with immutable fields.
2. Each `supplyAsync` processes **one partition** on the executor; the task's mutable `Map` is used solely by that task. Independent partitions can run concurrently.
3. `aggregateOnePartition` computes results for each key in that partition; `Math.addExact` detects integer overflow rather than silently returning a wrong sum.
4. `allOf` is the **fan-in** barrier waiting for all tasks. On normal completion, reading each future inside the callback does not block on unfinished tasks.
5. The merge step asserts each key appears in **one** partition. If the same key appears in multiple partitions, that indicates a routing bug or a change in partitioning contract.

When data is properly partitioned, synchronization locks around each task's private `Map` are unnecessary. That **does not mean** `HashMap` itself is thread-safe if multiple tasks ever mutate it concurrently later.

**Demo limitations:** the program loads the entire dataset into RAM, creates one task per partition, and lacks a backpressure protocol when record counts grow continuously. `CompletableFuture` does not solve checkpoints, state migration, retries/idempotency, durable storage, or hot-key load balancing. `get(timeout)` bounds the caller's **wait time** without automatically cancelling background computation.

### 7.2. How Does One Task per Partition Differ from One Task per Record?

Spawning a new future for every event incurs high scheduler overhead, and concurrent updates to a shared `Map` would require synchronization. Batching events per partition reduces task count and keeps state ownership clear. In real streaming systems, engines typically run long-lived workers, bounded queues, and event loops rather than spawning a fresh future per message.

## 8. Keyed State and Processing Order

A stateful operator commonly stores:

```text
state[key] = lastValue | sum | counter | windowState | sessionState
```

To update the same key properly, ensure **no two tasks write concurrently** to that key's state at the same time, or use synchronization/transactions instead. Assigning the same key to one partition is a **routing condition**, not an automatic guarantee of sequential processing if the runtime lets multiple threads update a partition's state concurrently.

A safe processing flow typically comprises:

```mermaid
flowchart TB
    E["Immutable Event"] --> K["keyBy(deviceId)"]
    K --> O["Key owner mailbox/queue"]
    O --> S["Actor updates state sequentially"]
    S --> V["Result snapshot"]
    V --> D["Downstream"]
```

If events for the same `deviceId` must be processed in generation order, the system must define **which order** is authoritative: broker write order, sequence number order, or event time. Keyed partitioning can preserve order within a partition under specific broker and runtime assumptions; it cannot reconstruct global order across multiple producers or resolve late-arriving records on its own.

### 8.1. Windowed Grouping and Event Time

Suppose we need to count error messages **per device, per minute**; the logical key in state can be:

```text
(deviceId, windowStart)

("device-7", 10:05:00) -> count = 12
("device-7", 10:06:00) -> count =  8
```

The graph can `keyBy(deviceId)` first, and then a window operator maintains windows for that device. When using **event time**, define watermarks, late events, state retention, and whether already-emitted window results may be updated.

A window retaining state indefinitely increases memory usage even if each key sees few events. Therefore, state storage plans require **TTL or cleanup policies** suited to business needs and acceptable latency.

### 8.2. Keyed Joins

To join `OrderCreated` and `PaymentCompleted` by `orderId`, both sources usually must:

- Use the same key representation and normalization.
- Be routed to the same owner or co-partitioned under compatible rules.
- Have a strategy for retaining state while waiting for the matching event.
- Define timeouts/windows and a policy for unmatched records.
- Clarify whether one order has one or many payments, avoiding accidental **N × M** cross-products on duplicate records.

Two graph branches carrying `orderId` on different workers cannot perform a local keyed join without a corresponding exchange or communication step.

## 9. Data Skew: Why Can Many Partitions Still Bottleneck?

**Data skew** occurs when data or workload distributes unevenly across keys/partitions. Hash partitioning usually works well across many keys with fairly uniform frequencies, but it cannot split a **single hot key** into independent keys merely by increasing partition count.

Example: 10,000 events/second arrive at a four-worker system where each worker stably handles about 3,000 events/second. Theoretically, total capacity is 12,000 events/second. However, if **60% of events** belong to `customerId = VIP`, the owner of `VIP` alone receives around **6,000 events/second**, exceeding its 3,000 capacity.

Assuming that worker processes only the VIP stream at 3,000 events/second, the VIP backlog grows by approximately:

\[
(6000-3000)\times 60 = 180\,000
\]

**events after one minute**. This is a minimum estimate under the stated scenario; if the worker also handles other keys, pressure is even higher.

Signals to monitor: per-partition throughput and p95/p99 latency, queue depth, processing time, CPU, state size, straggler task rate, hot-key share, and record skew across partitions.

### 9.1. Skew Mitigation Strategies

| Strategy | When Useful | Trade-offs |
| --- | --- | --- |
| **Increase partition count** | Many independent keys happened to collide unevenly. | Cannot split a single hot key that requires sequential updates. |
| **Add workers, rebalance partitions** | Current worker owns too many different hot partitions. | Does not help if one key alone exceeds a single worker's capacity. |
| **Partial aggregation / combiner** | Associative aggregations like count and sum. | Requires a second-stage merge; verify error/replay semantics. |
| **Key salting** (`key, shardId`) | A hot key can be split into independent sub-keys. | Must merge afterward by original key; unsuitable when strict per-key ordering is required. |
| **Batching** | Many small events continuously updating the same state. | Can increase latency and require buffering. |
| **Optimize state or external lookups** | Bottleneck is database, serializer, or locking. | Must identify the true bottleneck first. |

**Salting** can split counting `VIP` into `(VIP, 0)`, `(VIP, 1)`, ... and sum the partial results. However, it is **unsafe** as a direct replacement for sequential updates to a bank balance, instant limit checks, or tasks requiring strict total ordering per key.

## 10. Backpressure and Memory Management at Partition Boundaries

Routing does not eliminate load: it only moves events to different destinations. If one partition consumes slower than its arrival rate, its buffer can grow even while other partitions sit idle.

In practice, specify:

1. **Bounded queues:** what is the maximum token count in each partition's receive queue?
2. **Demand:** can upstream slow down based on downstream signals?
3. **Overflow policy:** when a queue is full, block the producer, write to a broker, fail, or intentionally drop events?
4. **Key fairness:** can one hot key starve other keys sharing the same partition?
5. **State limits:** when are old keys, finished windows, and unmatched join records evicted?
6. **Failure handling:** if a partition fails, where does retry resume, can events be regenerated, and can side effects duplicate?

**Reactive Streams** provides `request(n)` demand exchange between publisher and subscriber. However, that protocol does not automatically define **keyed partitioning**, state bounds, checkpoints, or inter-partition fairness. A library may implement both, so verify the specific operator semantics.

With **`CompletableFuture`**, creating unbounded futures does not automatically apply backpressure. In Java, you typically must bound in-flight work (semaphores, bounded queues, worker pools with admission control) or use a stream framework that implements those mechanisms.

## 11. Rescaling, State Migration, and Consistency

A simple `hash(key) % P` rule **changes the mapping of many keys whenever `P` changes**. If the system holds `state[key]` on the old partition, changing `P` without migrating state causes keys to appear at new locations with empty state and produce wrong results.

A rescaling workflow might include:

```mermaid
flowchart LR
    A["Snapshot/checkpoint state"] --> B["Compute new partition mapping"]
    B --> C["Migrate state by key/shard"]
    C --> D["Controlled routing switchover"]
    D --> E["Resume consumption and processing"]
```

Ordering, cutover points, and safety guarantees depend on the engine. For systems requiring high accuracy, prevent windows where **two workers simultaneously consider themselves owner of the same key** or events get processed both before and after a mapping change.

Components to design together:

- **State migration:** transfer complete state and metadata, including open windows.
- **Input offsets / checkpoints:** know which records have already been applied to state.
- **Output semantics:** are database writes idempotent or transactional?
- **Ordering and replay:** when events replay, are per-key rules preserved?
- **Routing version:** do producers and consumers agree on the hash/partition algorithm version?

An engine's **exactly-once** applies only within the scope of sources, state, and sinks covered by its contract. An HTTP request or email sent from inside an actor is not automatically guaranteed to execute once merely because `groupByKey` is checkpointed.

## 12. Process for Choosing a Group Key and Partition Strategy

### Step 1 — Identify the Keyed Computation

Sketch inputs, outputs, and state: are you counting, summing, joining, ranking, or updating device state? Should you group by entity, region, session, window, or composite key?

### Step 2 — Define the Key Contract

Write a deterministic key extraction function and test it with nulls, normalization differences, tenants, edge values, and schema versions. If data from multiple sources must be joined, enforce the same key contract.

### Step 3 — Choose Partitioning According to Semantics

Stateless transformations can use round-robin; keyed state needs key affinity; time-range scans can use range partitioning; elastic clusters often need virtual shards or matching migration mechanisms. Never partition on a field just because it is convenient if it does not match the dependency key.

### Step 4 — Estimate Load and Skew

Measure distinct key counts, top keys by frequency, arrival rate per partition, and state footprint. Calculate worker capacity under realistic skew rather than dividing total traffic evenly by partition count.

### Step 5 — Choose Aggregate Type and Retention

If only sum/count is needed, keep incremental state. With windows, define event time, watermarks, TTL, and late-arriving records. With joins, account for memory buffering unmatched records.

### Step 6 — Guard Execution Boundaries

Specify queue bounds, backpressure, retries, checkpoints, idempotency, and state ownership controls during scaling. Monitor queue depth and throughput per partition to catch hidden bottlenecks.

## 13. Self-Assessment Exercises

**Problem A — Choosing a key.** A SaaS system sums traffic per service within each organization. Two organizations may reuse the same `serviceId`. Should the key be `serviceId` or `(organizationId, serviceId)`? Explain what happens if the chosen key is insufficiently specific.

**Suggested answer:** use the composite key `(organizationId, serviceId)`. Using only `serviceId` mixes data across organizations and violates tenant data boundaries.

**Problem B — Computing partitions.** Suppose there are 3 partitions using `Math.floorMod(key.hashCode(), 3)` for single-character Java strings. For `"A"`, `"B"`, `"C"`, `String.hashCode()` values are 65, 66, and 67 respectively. Which partition does each key map to?

**Suggested answer:** `A → 2`, `B → 0`, `C → 1`. This is a mathematical example using the defined Java algorithm; other engines may produce different mappings.

**Problem C — Summing across partitions.** Two workers process pre-shuffle data: worker 1 sees `(A, 3)`, `(B, 5)`, `(A, 7)`; worker 2 sees `(A, 4)`, `(C, 6)`. State the partial sums and final totals.

**Suggested answer:** worker 1: `A=10, B=5`; worker 2: `A=4, C=6`. After shuffle/merge: `A=14, B=5, C=6`. Because addition is associative, pre-aggregation reduces records transferred when the source contains many repeated keys.

**Problem D — Hot key.** A cluster has 8 partitions, each handling at most 1,000 events/second. A single device emits 2,500 events/second. Will increasing to 64 partitions definitely eliminate the backlog?

**Suggested answer:** **no**, if a single key must still belong to one owner and be processed sequentially; that key exceeds the capacity of an independent partition. You must optimize processing, change the aggregation strategy where splitting is valid, or revisit ordering/ownership requirements.

**Problem E — Window.** An event stream has records arriving up to several minutes late; you need counts per `deviceId` in 1-minute windows. Identify at least four elements that must appear in the contract.

**Suggested answer:** device key, event-time window definition, watermark/allowed lateness, state TTL, result-update policy, deduplication, and delivery semantics.

## 14. Key Takeaways

**Grouping by key** determines which data must share state or computation; **partitioning** determines where that computation runs. Keyed routing allows multiple keys to execute in parallel, while requiring **key affinity**, state ownership, and per-key ordering when business logic demands it. Picking the wrong key yields wrong results; imbalanced partitioning degrades throughput even when the cluster has spare CPU.

In real pipelines, what must be ensured is not only `hash(key) % P`, but also **cross-source key contracts**, **shuffle** cost, per-group state size, **window/join** handling, **hot-key** resilience, **backpressure** when one partition lags, and **state migration** on rescaling. `CompletableFuture` can illustrate batch fan-out/fan-in; continuous execution with Reactive Streams or distributed engines additionally requires operational mechanisms to preserve correctness under failures and traffic shifts.

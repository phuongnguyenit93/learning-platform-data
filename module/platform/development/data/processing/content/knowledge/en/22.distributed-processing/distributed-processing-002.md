# Distinguishing Data Partitioning from Increasing Processing Threads

A Java pipeline processes one million payment events. The engineering team wants it to run faster and is considering two changes:

- **Increasing processing threads** from 2 to 8 within the same JVM process.
- **Increasing data partitions/shards** from 2 to 8 to distribute orders by key across more ownership units.

Both changes can affect throughput, yet **they do not solve the same problem**. A thread is an **execution resource**; a partition is a **way of dividing and routing data/state**. Adding threads does not create new partitions, nor does it make a key held by one owner safely updatable by multiple workers automatically. Conversely, adding partitions does not create CPUs, Java threads, network bandwidth, or database write capacity.

This topic sits in the **Distributed Processing** chapter of the **DATA_PROCESSING** module. We will place partitioning decisions inside pipelines of **normalization, filtering, transformation, joining, grouping, and aggregation** using **Java Collections and the Stream API**; from there we examine **batch, streaming, and distributed** models alongside keyed state, time windows, load throttling, checkpoints, failures, and reconciliation.

## 1. The Foundational Question: Dividing Data or Dividing Execution Capacity?

Separate two questions:

1. **Where does this record live and who has authority to mutate related state?** This is a question of **data partitioning, routing keys, and logical ownership**.
2. **How many tasks can execute at the same instant?** This is a question of **threads, executors, processes, CPU cores, and workers**.

| Aspect | Data Partition | Processing Thread |
| --- | --- | --- |
| Nature | Unit of dividing/routing data or state | Unit of instruction execution in a JVM |
| Splitting criteria | Hash key, key range, time, source, partition count | Pool size, scheduler, CPU, I/O |
| Determines | Which partition a record belongs to | Which task is running at a given moment |
| Exists when idle? | Yes; data remains stored by partition | Performs no work without a thread/worker |
| Effect of config change | Can alter routing, locality, ordering, state ownership | Alters concurrency, contention, scheduling, and latency |
| Ordering within a key | Can be preserved with suitable partition/queue/owner design | Multiple threads processing concurrently do not preserve order by default |
| Throughput impact | Creates independent parallel units, bounded by actual load and owner count | Uses available compute capacity, bounded by work and bottlenecks |
| Risks | Skew/hot keys, shuffle, resharding, state migration | Races, lock contention, queue growth, CPU/GC overload |
| Relationship | One partition may be processed sequentially across different threads over time | One thread can process **multiple partitions** sequentially |

In practice, the term **partition** may refer to a **Kafka topic partition**, a **database shard**, a **file partition**, a **partition in a distributed dataset**, or an engine's **keyed state partition**. These types are **not automatically the same unit**: always state which boundary you mean and what it guarantees.

### 1.1. Diagram of Two Independent Axes

```mermaid
flowchart LR
    A["Event source"] --> B{"Route by key"}
    B --> P0["Partition 0"]
    B --> P1["Partition 1"]
    B --> P2["Partition 2"]
    B --> P3["Partition 3"]
    P0 --> W0["Worker task"]
    P1 --> W1["Worker task"]
    P2 --> W2["Worker task"]
    P3 --> W3["Worker task"]
    W0 --> E["Executor with T threads"]
    W1 --> E
    W2 --> E
    W3 --> E
    E --> F["Merge results / sink"]
```

In this illustration there are **4 partitions**, while the executor thread count `T` may be **1, 2, or 4**. When `T=1`, the executor runs the partition tasks one after another. When `T=2`, at most two partition tasks run at once. When `T=8` with only four independent partition tasks, the extra capacity does not invent four more partition tasks.

Note: a streaming engine or broker may decouple **logical partitions** from **task slots**, and execution may rely on asynchronous event loops or coroutines rather than one partition = one Java thread. The diagram is strictly to clarify the two design axes.

## 2. Data Partitioning: Splitting by Identity, Not by Thread

Partitioning maps each record to a subgroup based on a deterministic rule:

```text
partitionId = partitioner(recordKey, partitionCount, partitionerVersion)
```

Example with orders:

```text
businessKey = (tenantId, orderId)

T1/O1, revision 1 --> partition 2
T1/O1, revision 2 --> partition 2
T1/O1, CANCELLED  --> partition 2

T1/O2             --> partition 0
T2/O1             --> partition 3
```

Partition IDs here are illustrative; actual outputs depend on the hash algorithm and key serialization. Two orders with the same `orderId` belonging to different tenants **are not the same business key** if the system is multi-tenant.

### 2.1. Key-Hash Partitioning

A common approach:

```text
partition = floorMod(stableHash(canonicalBusinessKey), P)
```

Advantages:

- Changes sharing the same business key land in the **same logical partition** under the same partitioner and `P`.
- Distributes relatively evenly if keys and the hash function have a suitable distribution.
- Supports keyed state: latest revision, dedup, entity sessions/windows.

Conditions:

- Canonicalize **data types and keys** before hashing: `(tenantId,orderId)` must differ from `orderId` alone.
- Use stable hashing/serialization across languages, processes, and engine versions.
- A **hot key** still lands on one partition; uniform hashing across **key count** does not guarantee uniformity across **event count**.
- Changing `P` usually alters the mapping of many keys; you need a resharding and state-migration plan.

**Never adopt a single application's `Object.hashCode()` as a long-term partitioning contract** for multi-language clusters or rescaling: define a standard partitioner, version it, and manage ownership explicitly.

### 2.2. Range Partitioning

For example, splitting by time range or key range:

```text
Event day < 2026-11-01        -> partition A
2026-11-01 <= day < 2026-12-01 -> partition B
day >= 2026-12-01              -> partition C
```

Range partitioning is convenient for range queries, sort/merge operations, ordered scans, or isolating historical segments. However, if nearly all new events belong to the current month, partition B can become a **hotspot**. Monitor skew and consider finer subranges or hashing within ranges.

With event time, a late event from a previous month must still route to its corresponding partition if the storage contract uses **event time**, rather than placing it into the ingestion month's partition simply because processing time is newer.

### 2.3. Round-Robin, Source Partitions, and Custom Partitioners

Round-robin distributes records cyclically across partitions regardless of key. It can balance **stateless transforms** more evenly in some cases, but **does not keep all revisions of an order in one partition**. Consequently, you must **repartition by business key** before any stage holding keyed state.

If the source is already partitioned by a key, a downstream step can **reuse** that partitioning only when the key, comparator, snapshot, and routing guarantees match that step's requirements. Never assume "it already has broker partitions" makes every join/group correct without a shuffle.

| Partitioning Strategy | Good For | Watch Out For |
| --- | --- | --- |
| Hash by `(tenant,order)` | Latest revision, per-order dedup/state | Hot orders; changing `P` moves state |
| Hash by `(day,tenant,segment)` | Group/window aggregation | Insufficient for per-order revision if groups change |
| Range by event time | Range queries, external sort, retention | Load concentrated on the latest time range |
| Round-robin | Stateless CPU tasks or initial balancing | Loses key locality and per-key order |
| Fixed source partition | Log reading and offset progress | Offsets are meaningful only within a source partition |
| Custom/skew-aware | Partial hot-key handling, workload-based split | Increases merge and recovery complexity |

## 3. Increasing Threads: More Execution Capacity, Same Routing

In Java 17:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
```

This creates an executor with at most **4 worker threads** executing tasks concurrently. It **does not**:

- Create four new source partitions;
- Route revisions by key;
- Protect a `HashMap` from concurrent mutation;
- Guarantee processing order by event time or order revision;
- Increase throughput beyond sink/database capacity;
- Bound the number of tasks waiting in the executor's internal queue.

With `Executors.newFixedThreadPool`, the worker count is bounded, yet **the task queue can grow huge** if the producer keeps calling `submit()` without an in-flight limit. **Do not treat thread count as a proxy for bounded waiting memory.**

### 3.1. Thread vs. Worker, Task, and Process

| Concept | Example | Nature |
| --- | --- | --- |
| **Thread** | `pool-1-thread-2` | Execution thread inside a JVM |
| **Task** | Process partition 3 from offset 100 to 200 | Scheduled unit of work |
| **Worker process/instance** | A JVM running on a host/pod | May host multiple threads and tasks |
| **Task slot** | Engine allowance to run one task | Framework scheduling limit |
| **Partition** | `orders-topic/p2` or keyed shard `p2` | Unit of data and sometimes state/offset |
| **Executor pool** | `newFixedThreadPool(4)` | Where tasks execute |

"Adding 4 workers" means something quite different from "adding 4 threads inside one worker." A new worker JVM has its own heap/connections/GC and must be assigned partitions by the engine; it receives no data on its own without tasks/ownership.

### 3.2. When Does Adding Threads Help?

Adding threads can help when:

- **Many independent tasks** are waiting to run and CPU/I/O is not saturated;
- I/O-bound work can overlap wait times;
- There are enough small partitions/tasks to distribute load;
- Per-record stateless parsing has sufficient input and does not cause excessive contention.

Adding threads helps little or not at all when:

- Only a single keyed task must run sequentially, even on a 32-core machine;
- A hot key funnels most work to one owner;
- The database sink has hit its throughput limit;
- The system spends its time in global locks, synchronized blocks, or GC;
- Extra running tasks merely fill the outbound queue faster;
- State memory is insufficient to permit higher concurrency.

### 3.3. Relationship Between Partition Tasks and Threads

In a model where each partition has one sequentially processed task, the maximum concurrent partition tasks in one JVM is:

```text
concurrentPartitionTasks <= min(
    numberOfRunnablePartitions,
    availableWorkerThreads
)
```

This bound **applies only to the one-sequential-task-per-partition model**. An engine with operator pipelining, async I/O, or subtask splitting may organize execution differently. Even so, the core lesson holds: **execution resources and valid data parallelism must both exist**.

## 4. Choosing Keys by Operation: One Pipeline Needs Multiple Partitionings

A DATA_PROCESSING pipeline may switch among several keys:

```mermaid
flowchart TD
    A["Raw events from multiple source partitions"] --> B["Stateless parse/validate/normalize"]
    B --> C["Repartition by (tenantId,orderId)"]
    C --> D["Latest order state, revision, dedup"]
    D --> E["Produce exactly-once contribution/delta"]
    E --> F["Join/enrichment by customerId or snapshot"]
    F --> G["Repartition by (businessDay,tenantId,segment)"]
    G --> H["Group sum/count, window state"]
    H --> I["Sink upsert, checkpoint, reconcile"]
```

This is a **conceptual structure**, not a mandate that every system must shuffle twice. You can leverage broadcast dimensions or operator chaining, provided **key semantics and state ownership** remain accurate.

### 4.1. Dedup Keys Differ from Group Keys

For example:

```text
eventKey    = (tenantId, eventId)
orderKey    = (tenantId, orderId)
customerKey = (tenantId, customerId)
groupKey    = (businessDay, tenantId, segment)
windowKey   = (windowStart, tenantId, segment)
```

Routing events by `eventId` gathers deliveries of the same event, yet **different revisions with distinct eventIds** for the same order can land in different partitions. You must therefore **repartition by `orderKey`** when maintaining latest order state.

After determining each order's final contribution, orders sharing the same `groupKey` may still reside across different order partitions. To sum revenue accurately, you must **merge partials** or **shuffle by `groupKey`**; you cannot treat each order partition as containing a complete revenue group.

### 4.2. Joins and Enrichment

For large joins between fact and dimension tables, choose among:

- **Partitioned join** by join key: both sides are distributed consistently so matching pairs meet.
- **Broadcast hash join** if the dimension is small enough to fit in every worker's memory and share the same snapshot.
- **Sort-merge join** if the data is appropriately ordered or can be sorted at acceptable cost.
- **Temporal/as-of join** when dimensions change over time: pick the reference record effective at event time.

If a dimension has **3 rows for the same customer key** when the metric defines one segment per customer, resolve uniqueness/as-of semantics before blaming partitioning for "tripled amounts." Join fan-out is a distinct semantic and performance issue.

### 4.3. Event Time and Overlapping Windows

An event at 10:07 can belong to two 10-minute windows sliding every 5 minutes:

```text
[10:00,10:10) and [10:05,10:15)
```

If partitioned by `(tenantId,eventId)`, each event sits in one source partition, yet window membership emits **two `windowKey`s** sent to two different owners. Those are **two valid contributions**, not duplicate delivery.

When an event arrives late due to backlog or worker failure, window membership must rely on **event time**, never shifting to when a scheduler thread ran. Watermarks and allowed lateness govern when window state closes/cleans up, not thread counts.

## 5. Ordering, Ownership, and Key Skew Considerations

### 5.1. Ordering Within a Partition Is Conditional

A broker log may provide offset ordering **within a single partition**, yet it:

- Does not guarantee global ordering across partitions;
- Does not guarantee `eventTime` increases monotonically with offset;
- Does not guarantee async workers will **commit** in arrival order;
- Cannot rescue ordering if producers switch partition keys or use unstable partitioners;
- Cannot fix revision 2 arriving before revision 1 if the upstream source emits them that way.

If an order's latest state depends on revisions, enforce **revision/sequence** as a business rule even when routed to the same partition. For summing independent events, reordering may not affect the result if arithmetic and reducers are suitably associative and commutative.

### 5.2. Key Ownership Requires a Handoff Protocol

A single owner can process a key's events sequentially. When moving a partition from worker A to B, ensure:

1. A stops writing or is **fenced** from committing;
2. Appropriate state and checkpoints are transferred or restored on B;
3. B resumes from the exact source position or performs idempotent replay;
4. The sink does not receive conflicting outputs from A and B;
5. No data range is skipped or applied twice.

Changing `hash(key) mod P` from `P=4` to `P=8` can change the owners of many keys. **Never apply a partition-count change directly in production with live durable keyed state** without a resharding/migration plan.

### 5.3. Uniform Key Hashing Does Not Solve Hot Keys

Suppose there are 1,000 keys, yet `T1/VIP` generates 75% of all transactions. A hash function can distribute the **number of keys** evenly across 8 partitions while the partition holding `T1/VIP` absorbs most of the work.

| Problem | Symptom | Approach |
| --- | --- | --- |
| Hot key | One partition lags heavily while others sit idle | Valid partial aggregation / salting for count/sum |
| High cardinality | Every partition holds too many state keys | Spill, state backend, partitioning, retention |
| Hot range | Almost all events fall into the latest time range | Subdivide ranges or hash within ranges |
| Join skew | One key generates huge `L(k)×R(k)` pairs | Suitable join distribution, inspect fan-out |
| Hot sink row | Many partials contend on one output key | Versioned partials then merge to cut contention |

For **sum/count** over independent events, you can introduce `(groupKey,salt)` and then merge back to `groupKey`. For an order's latest revision, however, random delivery salting splits state for the same order and breaks correctness. Place the split boundary carefully before or after revision resolution and deduplication.

## 6. Data Example: Partitioning by Order, Aggregating by Group

Suppose a source has **20 deliveries**, each carrying `(tenantId,orderId,revision,status,segment,amountVnd,eventTime)`. Contract:

- `orderKey=(tenantId,orderId)` uniquely identifies an order per tenant;
- A higher revision supersedes prior state; a lower revision is **STALE**;
- Identical revision and identical normalized payload is **DUPLICATE**;
- Same revision with differing payload is **CONFLICT** and must be quarantined;
- Records with invalid revision or negative amount are **REJECTED** without overwriting prior valid state;
- Only a **final PAID** status contributes to revenue; `CANCELLED` contributes nothing;
- `businessDay` is determined by event time in `Asia/Ho_Chi_Minh`;
- Partials across order partitions must ultimately merge by `GroupKey=(businessDay,tenantId,segment)`.

| Delivery | Order | Rev | Status | Amount VND | Meaning |
| ---: | --- | ---: | --- | ---: | --- |
| 1 | T1/O1 | 1 | PAID | 100 | Group T1/VIP day 29 |
| 2 | T1/O2 | 1 | PAID | 200 | Group T1/NEW day 28 |
| 3 | T2/O3 | 1 | PAID | 300 | Group T2/TRIAL day 29 |
| 4 | T1/O1 | 2 | PAID | 150 | Updates O1 amount |
| 5 | T1/O4 | 1 | PAID | 80 | Group T1/VIP day 29 |
| 6 | T1/O2 | 2 | PAID | 220 | O2 moves to day 29 |
| 7 | T2/O5 | 1 | PAID | 50 | Group T2/TRIAL day 28 |
| 8 | T1/O4 | 2 | CANCELLED | 80 | Retracts O4 from revenue |
| 9 | T1/O1 | 2 | PAID | 150 | Redelivery with same Instant |
| 10 | T1/O2 | 1 | PAID | 200 | Old revision arriving late |
| 11 | T2/O6 | 1 | PAID | 120 | Group T2/TRIAL day 29 |
| 12 | T1/O7 | 1 | PAID | 75 | Group T1/VIP day 29 |
| 13 | T2/O5 | 2 | PAID | 70 | Updates O5 amount |
| 14 | T1/O8 | 1 | PAID | -10 | Invalid negative amount |
| 15 | T1/O1 | 2 | PAID | 999 | Conflict at same revision |
| 16 | T2/O9 | 1 | CANCELLED | 500 | Valid, non-contributing |
| 17 | T1/O10 | 1 | PAID | 30 | Group T1/NEW day 28 |
| 18 | T2/O11 | 1 | PAID | 90 | Group T2/TRIAL day 29 |
| 19 | T1/O7 | 1 | PAID | 75 | Redelivery with same Instant |
| 20 | T2/O3 | 0 | PAID | 300 | Invalid revision |

After processing all 20 deliveries:

```text
received = 20
appliedChange = 14
duplicate = 2
stale = 1
rejected = 3

20 = 14 + 2 + 1 + 3
currentEntities = 10
paidEntities = 8
cancelledEntities = 2
```

**`appliedChange` counts valid state mutations applied**, not currently PAID orders: one order can apply multiple revisions and end up CANCELLED.

Final revenue summary:

| Day | Tenant | Segment | Count | Sum (VND) |
| --- | --- | --- | ---: | ---: |
| 2026-11-28 | T1 | NEW | 1 | 30 |
| 2026-11-28 | T2 | TRIAL | 1 | 70 |
| 2026-11-29 | T1 | NEW | 1 | 220 |
| 2026-11-29 | T1 | VIP | 2 | 225 |
| 2026-11-29 | T2 | TRIAL | 3 | 510 |
| **Total** | | | **8** | **1,055** |

**The exact same source dataset** will be used to compare: `P=4,T=1`; `P=4,T=3`; and `P=7,T=2`. In the demo, changing partition count simply **re-partitions from scratch over an immutable snapshot**, without simulating live state rescaling. Every configuration must yield **5 groups, 8 PAID orders, totaling 1,055 VND**.

## 7. Java 17: Four or Seven Partitions, One or Multiple Threads

The full example has two computation layers:

1. **Partition raw records by `OrderKey` before creating tasks**; preserve source snapshot arrival order within each partition. Each task manages its partition's `latestOrderState`, classifies revisions, and rejects invalid rows.
2. **Compute partial aggregations** from each partition's final order states by `GroupKey`; a revenue group may appear across multiple partials and must be merged.

Thread count affects only **how many partition tasks execute concurrently**. The program compares `(4 partitions,1 thread)`, `(4,3)`, and `(7,2)` against a **sequential full rebuild** over the same snapshot, then verifies golden per-group counts and sums.

### 7.1. Sample Code Invariants

```text
receivedDeliveries
  = appliedChanges + duplicateDeliveries + staleRevisions + rejected

currentEntities = paidEntities + cancelledEntities
sum(group.count) = paidEntities
sum(group.sum) = sum(amount of latest PAID orders)

for each groupKey in union(distributedKeys, referenceKeys):
    distributed.count = reference.count
    distributed.sum   = reference.sum
```

**Counting `appliedChanges` differs from counting current orders**: `O1` applies revisions 1 and 2 so it counts two changes, yet keeps only one final state. `O4` is PAID then CANCELLED, so it applies twice yet contributes 0 currently.

### 7.2. Standalone Program

Save as `PartitionVsThreadsDemo.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public class PartitionVsThreadsDemo {
    static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    record OrderKey(String tenantId, String orderId) {}
    record Raw(String sourceRef, String tenantId, String orderId,
               long revision, String segment, String status,
               String amountVnd, String eventTime) {}

    record OrderState(OrderKey key, long revision, String segment,
                      String status, BigDecimal amountVnd,
                      Instant eventTime) {}

    record GroupKey(LocalDate day, String tenantId, String segment)
            implements Comparable<GroupKey> {
        @Override
        public int compareTo(GroupKey other) {
            int byDay = day.compareTo(other.day);
            if (byDay != 0) return byDay;
            int byTenant = tenantId.compareTo(other.tenantId);
            return byTenant != 0
                ? byTenant : segment.compareTo(other.segment);
        }
    }

    // Immutable partial sum/count; no shared mutable accumulator.
    record Stats(long count, BigDecimal sum) {
        static Stats zero() {
            return new Stats(0, BigDecimal.ZERO);
        }
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                sum.add(other.sum)
            );
        }
    }

    record PartitionResult(
        Map<OrderKey, OrderState> latest,
        long received, long applied, long duplicate,
        long stale, long rejected
    ) {}

    record RunResult(
        int partitions, int threads,
        Map<OrderKey, OrderState> latest,
        Map<GroupKey, Stats> groups,
        long received, long applied, long duplicate,
        long stale, long rejected
    ) {}

    record Reference(
        Map<OrderKey, OrderState> latest,
        Map<GroupKey, Stats> groups
    ) {}

    static final class DataProblem extends RuntimeException {
        DataProblem(String reason) { super(reason); }
    }

    static String required(String text, String reason) {
        if (text == null || text.isBlank()) {
            throw new DataProblem(reason);
        }
        return text.trim();
    }

    static OrderState normalize(Raw raw) {
        String tenant = required(raw.tenantId(), "MISSING_TENANT");
        String orderId = required(raw.orderId(), "MISSING_ORDER");
        if (raw.revision() <= 0) {
            throw new DataProblem("INVALID_REVISION");
        }
        String segment = required(raw.segment(), "MISSING_SEGMENT")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("NEW", "VIP", "TRIAL").contains(segment)) {
            throw new DataProblem("INVALID_SEGMENT");
        }
        String status = required(raw.status(), "MISSING_STATUS")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new DataProblem("INVALID_STATUS");
        }

        String money = required(raw.amountVnd(), "MISSING_AMOUNT");
        if (!money.matches("[0-9]+")) {
            throw new DataProblem("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(money);
        Instant eventTime;
        try {
            eventTime = OffsetDateTime.parse(
                required(raw.eventTime(), "MISSING_EVENT_TIME")
            ).toInstant();
        } catch (DateTimeParseException ex) {
            throw new DataProblem("INVALID_EVENT_TIME");
        }

        return new OrderState(
            new OrderKey(tenant, orderId), raw.revision(),
            segment, status, amount, eventTime
        );
    }

    static GroupKey groupOf(OrderState state) {
        return new GroupKey(
            state.eventTime().atZone(BUSINESS_ZONE).toLocalDate(),
            state.key().tenantId(), state.segment()
        );
    }

    // For single-JVM demo only; not a durable partitioner
    // across multiple apps or live resharding.
    static int partitionOf(Raw raw, int partitionCount) {
        OrderKey key = new OrderKey(
            required(raw.tenantId(), "ROUTING_TENANT_REQUIRED"),
            required(raw.orderId(), "ROUTING_ORDER_REQUIRED")
        );
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    // Each partition task has one owner for its latest Map, iterating sequentially.
    static PartitionResult processPartition(List<Raw> records) {
        Map<OrderKey, OrderState> latest = new HashMap<>();
        long received = 0;
        long applied = 0;
        long duplicate = 0;
        long stale = 0;
        long rejected = 0;

        for (Raw raw : records) {
            received++;
            OrderState next;
            try {
                next = normalize(raw);
            } catch (DataProblem ex) {
                // Production must write sourceRef + reason to quarantine.
                rejected++;
                continue;
            }

            OrderState old = latest.get(next.key());
            if (old == null) {
                latest.put(next.key(), next);
                applied++;
            } else if (next.revision() < old.revision()) {
                stale++;
            } else if (next.revision() == old.revision()) {
                if (next.equals(old)) {
                    duplicate++;
                } else {
                    // Never pick a same-revision record by arrival order.
                    rejected++; // CONFLICTING_REVISION
                }
            } else {
                latest.put(next.key(), next);
                applied++;
            }
        }
        return new PartitionResult(
            latest, received, applied, duplicate, stale, rejected
        );
    }

    // Compute partial per partition, then merge on the coordinator.
    static Map<GroupKey, Stats> partialGroups(
            Map<OrderKey, OrderState> latest) {
        return latest.values().stream()
            .filter(s -> s.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                PartitionVsThreadsDemo::groupOf,
                TreeMap::new,
                Collectors.reducing(
                    Stats.zero(),
                    s -> new Stats(1, s.amountVnd()),
                    Stats::plus
                )
            ));
    }

    static RunResult execute(
            List<Raw> source, int partitionCount, int threadCount)
            throws Exception {
        if (partitionCount < 1 || threadCount < 1) {
            throw new IllegalArgumentException("INVALID_PARALLELISM");
        }

        List<List<Raw>> buckets = new ArrayList<>();
        for (int i = 0; i < partitionCount; i++) {
            buckets.add(new ArrayList<>());
        }
        // Partition before scheduling; per-key record order is preserved.
        for (Raw raw : source) {
            buckets.get(partitionOf(raw, partitionCount)).add(raw);
        }

        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        List<Future<PartitionResult>> tasks = new ArrayList<>();
        Map<OrderKey, OrderState> mergedLatest = new HashMap<>();
        Map<GroupKey, Stats> mergedGroups = new TreeMap<>();
        long received = 0;
        long applied = 0;
        long duplicate = 0;
        long stale = 0;
        long rejected = 0;

        try {
            // Task count equals partition count, NOT Java thread count.
            for (List<Raw> bucket : buckets) {
                Callable<PartitionResult> work =
                    () -> processPartition(bucket);
                tasks.add(pool.submit(work));
            }
            for (Future<PartitionResult> task : tasks) {
                PartitionResult part = task.get();
                received += part.received();
                applied += part.applied();
                duplicate += part.duplicate();
                stale += part.stale();
                rejected += part.rejected();

                part.latest().forEach((key, state) -> {
                    if (mergedLatest.putIfAbsent(key, state) != null) {
                        throw new IllegalStateException(
                            "ORDER_OWNED_BY_MULTIPLE_PARTITIONS");
                    }
                });
                partialGroups(part.latest()).forEach((key, stats) ->
                    mergedGroups.merge(key, stats, Stats::plus));
            }
        } finally {
            // Finite demo, not a real engine worker lifecycle.
            pool.shutdownNow();
        }
        return new RunResult(
            partitionCount, threadCount, mergedLatest, mergedGroups,
            received, applied, duplicate, stale, rejected
        );
    }

    // Simple oracle: rebuild latest orders from scratch and compute groups
    // in a separate loop without reading partition-local maps.
    static Reference fullRebuild(List<Raw> source) {
        Map<OrderKey, OrderState> latest = new HashMap<>();
        for (Raw raw : source) {
            OrderState next;
            try {
                next = normalize(raw);
            } catch (DataProblem ex) {
                continue;
            }
            OrderState old = latest.get(next.key());
            if (old == null || next.revision() > old.revision()) {
                latest.put(next.key(), next);
            } else if (next.revision() == old.revision()
                       && !next.equals(old)) {
                // Demo keeps prior valid state and quarantines conflicts.
                // Production needs conflict records with sourceRef/reason.
            }
        }
        Map<GroupKey, Stats> groups = new TreeMap<>();
        for (OrderState state : latest.values()) {
            if (state.status().equals("PAID")) {
                groups.merge(
                    groupOf(state),
                    new Stats(1, state.amountVnd()),
                    Stats::plus
                );
            }
        }
        return new Reference(latest, groups);
    }

    static long paidCount(Map<GroupKey, Stats> groups) {
        return groups.values().stream().mapToLong(Stats::count).sum();
    }

    static BigDecimal amountSum(Map<GroupKey, Stats> groups) {
        return groups.values().stream().map(Stats::sum)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    static void assertEquivalent(RunResult run, Reference reference) {
        if (!run.latest().equals(reference.latest())) {
            throw new IllegalStateException(
                "LATEST_ORDER_STATE_MISMATCH");
        }
        Set<GroupKey> allKeys = new TreeSet<>();
        allKeys.addAll(run.groups().keySet());
        allKeys.addAll(reference.groups().keySet());
        for (GroupKey key : allKeys) {
            Stats actual = run.groups().get(key);
            Stats expected = reference.groups().get(key);
            if (actual == null || expected == null
                    || actual.count() != expected.count()
                    || actual.sum().compareTo(expected.sum()) != 0) {
                throw new IllegalStateException(
                    "GROUP_MISMATCH: " + key);
            }
        }
        if (run.received() != run.applied() + run.duplicate()
                    + run.stale() + run.rejected()
                || run.received() != 20 || run.applied() != 14
                || run.duplicate() != 2 || run.stale() != 1
                || run.rejected() != 3
                || run.latest().size() != 10
                || run.groups().size() != 5
                || paidCount(run.groups()) != 8
                || amountSum(run.groups()).compareTo(
                       new BigDecimal("1055")) != 0) {
            throw new IllegalStateException(
                "GOLDEN_INVARIANTS_FAILED");
        }
    }

    static Raw raw(int number, String tenant, String orderId,
                   long revision, String segment, String status,
                   String amount, String time) {
        return new Raw(
            "events#" + number, tenant, orderId,
            revision, segment, status, amount, time
        );
    }

    public static void main(String[] args) throws Exception {
        List<Raw> source = List.of(
            raw(1, "T1", "O1", 1, "VIP", "PAID", "100",
                "2026-11-28T17:05:00Z"),
            raw(2, "T1", "O2", 1, "NEW", "PAID", "200",
                "2026-11-28T16:30:00Z"),
            raw(3, "T2", "O3", 1, "TRIAL", "PAID", "300",
                "2026-11-28T18:00:00Z"),
            raw(4, "T1", "O1", 2, "VIP", "PAID", "150",
                "2026-11-28T17:05:00Z"),
            raw(5, "T1", "O4", 1, "VIP", "PAID", "80",
                "2026-11-28T17:20:00Z"),
            raw(6, "T1", "O2", 2, "NEW", "PAID", "220",
                "2026-11-28T17:35:00Z"),
            raw(7, "T2", "O5", 1, "TRIAL", "PAID", "50",
                "2026-11-28T16:50:00Z"),
            raw(8, "T1", "O4", 2, "VIP", "CANCELLED", "80",
                "2026-11-28T17:20:00Z"),
            // Same Instant as O1 rev2, different offset/status formatting.
            raw(9, "T1", "O1", 2, "vip", " paid ", "150",
                "2026-11-29T00:05:00+07:00"),
            raw(10, "T1", "O2", 1, "NEW", "PAID", "200",
                "2026-11-28T16:30:00Z"),
            raw(11, "T2", "O6", 1, "TRIAL", "PAID", "120",
                "2026-11-28T18:10:00Z"),
            raw(12, "T1", "O7", 1, "VIP", "PAID", "75",
                "2026-11-28T18:30:00Z"),
            raw(13, "T2", "O5", 2, "TRIAL", "PAID", "70",
                "2026-11-28T16:50:00Z"),
            raw(14, "T1", "O8", 1, "VIP", "PAID", "-10",
                "2026-11-28T18:20:00Z"),
            raw(15, "T1", "O1", 2, "VIP", "PAID", "999",
                "2026-11-28T17:05:00Z"),
            raw(16, "T2", "O9", 1, "TRIAL", "CANCELLED", "500",
                "2026-11-28T18:25:00Z"),
            raw(17, "T1", "O10", 1, "NEW", "PAID", "30",
                "2026-11-28T16:00:00Z"),
            raw(18, "T2", "O11", 1, "TRIAL", "PAID", "90",
                "2026-11-28T18:45:00Z"),
            // Duplicate of O7 rev1, same Instant in +07:00.
            raw(19, "T1", "O7", 1, "VIP", "PAID", "75",
                "2026-11-29T01:30:00+07:00"),
            raw(20, "T2", "O3", 0, "TRIAL", "PAID", "300",
                "2026-11-28T18:00:00Z")
        );

        Reference expected = fullRebuild(source);
        int[][] plans = { {4, 1}, {4, 3}, {7, 2} };
        for (int[] plan : plans) {
            RunResult run = execute(source, plan[0], plan[1]);
            assertEquivalent(run, expected);
            System.out.printf(
                "partitions=%d threads=%d received=%d applied=%d "
                + "duplicate=%d stale=%d rejected=%d entities=%d "
                + "groups=%d paid=%d sum=%s%n",
                run.partitions(), run.threads(), run.received(),
                run.applied(), run.duplicate(), run.stale(),
                run.rejected(), run.latest().size(),
                run.groups().size(), paidCount(run.groups()),
                amountSum(run.groups()).toPlainString()
            );
        }

        expected.groups().forEach((key, stats) ->
            System.out.printf(
                "%s | %s | %s | count=%d sum=%s VND%n",
                key.day(), key.tenantId(), key.segment(),
                stats.count(), stats.sum().toPlainString()
            )
        );
        System.out.println("RECONCILIATION=PASS");
    }
}
```

### 7.3. Compiling and Expected Output

When running on a machine with Java 17:

```text
javac PartitionVsThreadsDemo.java
java PartitionVsThreadsDemo
```

```text
partitions=4 threads=1 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
partitions=4 threads=3 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
partitions=7 threads=2 received=20 applied=14 duplicate=2 stale=1 rejected=3 entities=10 groups=5 paid=8 sum=1055
2026-11-28 | T1 | NEW | count=1 sum=30 VND
2026-11-28 | T2 | TRIAL | count=1 sum=70 VND
2026-11-29 | T1 | NEW | count=1 sum=220 VND
2026-11-29 | T1 | VIP | count=2 sum=225 VND
2026-11-29 | T2 | TRIAL | count=3 sum=510 VND
RECONCILIATION=PASS
```

**Explanation of the three runs:**

- `P=4,T=1`: four partition buckets exist, yet only one thread executes the partition tasks at a time. Merging partials is still required because the same `GroupKey` can appear in multiple order partitions.
- `P=4,T=3`: partitioning **does not change** from the first run; three threads allow multiple tasks to run concurrently. All changes for O1 stay in the same bucket, preserving their relative source record order within the bucket.
- `P=7,T=2`: the snapshot is re-partitioned into seven buckets with two threads; new owners **may differ**, yet a full rebuild on the same source version must yield the exact same business results.

The program **does not print each order's partition ID** because that is an implementation detail depending on `OrderKey.hashCode()`; it should never be treated as a cross-system contract. Each partition task processes a local list without sharing a mutable map; results merge on the coordinating thread after `Future.get()` completes.

### 7.4. Intentional Limitations

1. **Not a real cluster or broker:** `ExecutorService` inside one JVM only simulates scheduling. Both the `List` data and partition buckets live in RAM.
2. **Partitioner not for production:** `OrderKey.hashCode()` is for demonstration. Distributed systems must use standardized, stable hashing/serialization/versioning and routing.
3. **Changing `P` rebuilds from scratch:** it does not migrate live state or rebalance actively written partitions; production requires resharding/migration/checkpoints/fencing.
4. **Non-durable state:** the `HashMap` holding latest orders, counters, and final results lives only for the run. Crashes/retries require a state store, source positions, and sink idempotency or transactions.
5. **No byte-level in-flight cap:** `newFixedThreadPool` limits threads without guaranteeing a bounded task queue. The example submits only one task per partition over a small snapshot; production must bound queues, batches, bytes, and state.
6. **Missing malformed routing-key handling:** all sample raw records have `tenantId` and `orderId` for partitioning. Before routing in production, validate the envelope; records missing keys must route safely to audit/quarantine per contract without letting `partitionOf` halt the entire consumer.
7. **No dimension join:** `segment` is already embedded in the raw record to focus on partitions/threads. Real pipelines must pin dimension snapshots and verify join cardinality so reference data never shifts between reconciliation branches.
8. **Full rebuild is not completely independent in business rules:** both paths call `normalize` and `groupOf`, so both would fail together if timezone/segment rules were wrong. Golden tests and independent reference queries are needed to verify critical systems.

## 8. Choosing Partition and Thread Counts Based on Real Resources

No single formula like "`partitions = CPU × 2`" fits every pipeline. The choice depends on workload type, key distribution, per-key ordering, source speed, state size, sink capacity, network shuffle, and checkpoint cost.

### 8.1. A Simple Capacity Model

With one sequential processing task per partition:

```text
P = number of runnable partitions
T = total available worker threads / task slots
parallelTasks <= min(P, T)

longTermThroughput <= min(
    sourceSustainableRate,
    processorSustainableRate,
    downstreamSinkEquivalentRate
)
```

Suppose each partition task handles **2,000 events/s** under uniform distribution and zero contention, while the sink writes at an equivalent rate of only **7,000 events/s**. With `P=4,T=2`, the CPU-estimated processing cap is around 4,000/s. Raising `T` to 4 raises ideal processing capacity to around 8,000/s, yet end-to-end throughput still cannot exceed **7,000/s** unless the sink changes.

These multiplications are **estimates only**, not real measurements. A hot partition may run at only 500/s; more threads may increase contention and GC; a join producing multiple output rows can invalidate naive `events/s` conversions.

### 8.2. Two-Axis Matrix

| Partitions `P` | Threads `T` | Max Concurrent Partition Tasks | Notes |
| ---: | ---: | ---: | --- |
| 2 | 1 | 1 | Data split in two, executed sequentially |
| 2 | 8 | 2 | Six spare threads do not create extra keyed tasks |
| 8 | 2 | 2 | Enough partitions to spread tasks, yet only two run concurrently |
| 8 | 8 | 8 | Up to eight tasks can run in parallel if resources allow |
| 32 | 8 | 8 | Extra waiting partitions; useful for rebalancing or shrinking per-shard state |
| 32 | 64 | 32 | No more than 32 partition tasks run concurrently in this model |

**This table describes only the one-sequential-task-per-partition model.** Systems with internal stateless transforms, async I/O, or subtask splitting may use threads differently. Even then, protect locality and single-owner state at the proper boundaries.

### 8.3. Choosing Partitions Beyond CPU Utilization

Increasing `P` can:

- Give the scheduler more independent units to assign across workers;
- Reduce average state per partition when keys distribute evenly;
- Allow task placement aligned with storage and data locality;
- Increase parallelism opportunities when enough threads/hosts exist;
- Increase metadata, file handles, checkpoint overhead, network/coordination cost, and resharding complexity;
- Fail to help if all events concentrate on **one business key** that still requires single-owner state.

Measure **partitions carrying real load**, keys/partition, top-key frequency, p99 task latency, state bytes, and shard skew. Never pick `P` based solely on total `N`.

### 8.4. Choosing Threads Beyond Maxing Out CPU

Increasing `T` can:

- Utilize multiple cores for CPU-bound parsing, transforms, sorting, and partial aggregation;
- Overlap I/O when source/sink and runtime allow;
- Increase concurrent requests to databases or lookup services;
- Increase allocations, context switches, lock contention, and GC;
- Fill outbound queues faster when the sink is slow.

If the bottleneck is **a hot key**, change the distribution plan for **mergeable operations** or optimize state rather than just adding threads. If the bottleneck is the database, adding processing threads rarely improves final throughput.

## 9. Partitioning and Java Collections / Stream API Steps

### 9.1. `parallelStream()` Does Not Create Durable Partitions

Example on a finite `List`:

```java
var normalized = finiteRawEvents.parallelStream()
    .map(raw -> normalize(raw))
    .toList();
```

This is **parallelizing a transformation** over data chunks split by the Java Stream runtime for tasks. It **does not** create Kafka partitions, store `sourceOffset`, assign long-lived state owners, or deduplicate automatically.

`parallelStream()` can suit **stateless map/filter** operations when the function has no shared-state side effects, the workload is large enough, and overhead is lower than the gain. If `normalize` mutates a shared `HashMap` or requires revision ordering, carelessly using `parallelStream().forEach` is dangerous.

### 9.2. Hash/Group Collectors Can Hold Entire Cardinality in RAM

```java
var grouped = finiteEvents.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Event::group,
        java.util.stream.Collectors.counting()
    )
);
```

In a single JVM, `groupingBy` is an **in-memory grouping** over collections and collectors, not **shuffling data across machines**. If there are one million group keys, the `Map` can demand substantial heap. If data exceeds RAM, use external aggregation, spill, or appropriate distributed keyed state.

`Collectors.groupingByConcurrent` alters how the collector handles concurrent aggregation when semantics allow, yet **does not automatically guarantee** revision ordering, durability, checkpoints, or hot-key relief. Inspect reducer properties and concurrency semantics.

### 9.3. Partial Aggregation Before Shuffle

Suppose each worker holds one million events across only 10 groups. Instead of shuffling every event to aggregate:

```text
Worker A: 1,000,000 events -> 10 partials (count,sum)
Worker B: 1,000,000 events -> 10 partials (count,sum)

Shuffle 20 partials instead of 2,000,000 events,
then merge by GroupKey.
```

This is effective when the merge is **associative** and each partial represents a well-defined source scope. However, if **every event has a unique group key**, partials barely shrink row count while map creation adds overhead.

Exact `sum/count` can merge `(sum,count)`. Averages merge `(sum,count)` and divide at the end. For exact distinct, **never sum** `distinctCount` across shards: a customer can appear in multiple shards. For min/max with retractions removing extrema, retain sufficient state to determine the new extremum.

### 9.4. Never Use Thread Scheduling as a Substitute for Event Ordering

`CompletableFuture.supplyAsync(...)` lets tasks run concurrently. When a task holds order-sensitive state:

```java
// Safe approach: process sequentially within each partition task.
for (RawChange change : partitionRecords) {
    updateLatestState(change);
}
```

Do not change it to:

```java
// Dangerous if updateLatestState mutates the same keyed state unsynchronized.
partitionRecords.parallelStream().forEach(
    this::updateLatestState
);
```

Even with a concurrent map, updating a revision, retracting the old contribution, and adding to a new group may require **multiple atomic operations**. Keep related mutations under one owner or use durable transactions/changelogs with an idempotency policy.

## 10. Partitioning in Batch, Streaming, and Distributed Systems

### 10.1. Bounded Batch: Split Input Set Then Merge

A batch job can split:

```text
Input snapshot S
    -> partition A: records subset A
    -> partition B: records subset B
    -> partition C: records subset C
    -> ...
    -> partial result per partition
    -> deterministic merge over the same snapshot S
```

Correctness conditions:

1. Every record in scope is assigned **once** to an input partition, unless the operation intentionally multiplies contributions.
2. Each partial carries `sourceSnapshot/partitionId/runId/attemptId` and is **committed once**.
3. Aggregations merge properly per contract (e.g., sum/count, not picking an arbitrary first).
4. If joining, all rows sharing a join key must be able to meet, or the dimension must be consistently broadcast.
5. If data must be globally sorted, sorting each partition **is not enough**; use range partitioning and merge with proper comparators/coverage.
6. If data exceeds RAM, use file runs, external merge, or a state backend instead of holding all partitions in a `List`.

Splitting files by byte offset without respecting record boundaries can slice mid-UTF-8 character or mid-JSON line. Parsers need boundary-resync protocols and record-count checks rather than naively slicing by `fileLength/P`.

### 10.2. Streaming: Keyed State Needs Continuous Partition Ownership

In continuous streaming:

- Records arrive by log partition/offset/cursor with no natural end.
- Updates for the same order need the same **logical owner/state**, with revision rules handling out-of-order arrivals.
- Consumers can **slow polling** when queues fill; brokers retain backlog within retention limits.
- When workers rebalance, state and source progress must restore before taking key responsibility.
- Event time and watermarks determine window membership/closure; never move an event into a processing-time window simply because it arrived late.
- Sinks may emit upserts/corrections/retractions; output keys/versions and matching checkpoints are required.
- Quarantine for bad records and infrastructure retry paths must stay functional even when one partition is hot or slow.

One source partition can contain events for many keys. If keyed processing repartitions by `orderKey`, **source partition IDs and state partition IDs do not have to match**. Track both in lineage.

### 10.3. Distributed Systems: Multiple Machines Are Not Just Multiple Threads

In a cluster, data and state can reside across many hosts:

```mermaid
flowchart LR
    S["Source partitions"] --> W1["Worker JVM A"]
    S --> W2["Worker JVM B"]
    S --> W3["Worker JVM C"]
    W1 --> SH["Shuffle/partial merge"]
    W2 --> SH
    W3 --> SH
    SH --> O["Durable sink"]
    W1 <--> C["Checkpoint / metadata"]
    W2 <--> C
    W3 <--> C
```

Distribution adds costs absent from a local `parallelStream()`:

- Serialization/deserialization, network transfer, shuffle, and disk spill;
- Partition ownership synchronization and rescaling;
- Network timeouts and partial failures: worker A succeeds while worker B fails;
- Data locality, replication, and node loss handling;
- Distributed checkpoints and consistent result publication;
- Connection security, quotas/cost, and schema/partitioner version compatibility.

A cluster of 10 machines with 8 threads each has **80 theoretical threads**, yet if there are only 4 keyed partition tasks requiring sequential processing, you cannot magically split them into 80 consistent state owners. Conversely, having 100 partitions with only 2 task slots means only a small fraction runs concurrently while the rest wait in the schedule.

## 11. Backpressure: More Partitions Do Not Make the Sink Faster

Consider:

```text
Source: 15,000 events/s
Processor (at T=4): 12,000 events/s
Sink: writes effective equivalent of 8,000 events/s
```

Increasing partitions from 4 to 16 may balance processor load, yet **the sink still accepts only 8,000/s**. If the source keeps pushing 15,000/s without throttling, backlog grows at roughly:

```text
15,000 - 8,000 = 7,000 events/s
after 60 seconds ≈ 420,000 unfinished events
```

This is end-to-end backlog **converted to a common unit**, not a claim that all 420,000 events sit inside one JVM queue.

### 11.1. Throttling at Each Layer

| Layer | Measure | Invariant to Preserve |
| --- | --- | --- |
| Source poll | Lower `maxRecords`, prefetch, pause partitions | Commit offsets only after safe processing |
| Ingress push | Quotas/flow control, durable inbox, retry contract | Never ack success before durable acceptance per contract |
| Executor/threads | Bounded task queues and max in-flight | Never submit unbounded tasks when downstream slows |
| Keyed state | State backend, TTL/version, partitioning | Never evict state still needed for dedup/corrections |
| Shuffle/partial | Bounded buffers/spill, transfer control | Never duplicate partials or drop task attempts |
| Sink | Batch upserts/transactions, bounded write concurrency | Never double-write when retrying timeouts after commit |

**Increasing `P` can increase queues, connections, files, and checkpoint metadata**, so budget accordingly. When the sink is slow, raising `T` excessively fills outbound buffers faster, raising latency and error rates.

### 11.2. Active Key Count Is Another Memory Dimension

Each keyed partition can retain:

```text
latestStateBytes
dedupVersionBytes
windowStateBytes
pendingJoinBytes
retryQueueBytes
shuffleBufferBytes
```

With many near-unique keys, total state RAM can grow huge even at modest `events/s`. With a single hot key, state RAM may stay small while task/partition CPU saturates. **Never use a single `queueDepth` metric to conclude both problems are solved.**

### 11.3. Hot-Key Mitigation Must Respect the Operation

For `sum/count` after normalization, dedup, and revision resolution:

```text
groupKey=(day,T1,VIP)
  -> (groupKey,salt0): partial sum/count
  -> (groupKey,salt1): partial sum/count
  -> (groupKey,salt2): partial sum/count
  -> merge into groupKey once per partial
```

For latest order state, scattering revisions across different salts is unsafe without a mechanism to re-unify per-order state, as two owners could both think they hold the latest revision. Choose the distribution point **after** per-order responsibility is resolved or use an appropriate consistency protocol.

## 12. Rebalance, Checkpoints, and Partial Failures

An application that only increases threads inside one JVM while keeping `P` fixed can keep routing unchanged. An application that **increases `P`, changes the partitioner, or adds workers owning partitions** must revisit the full question of state ownership.

### 12.1. When a Worker Fails Mid-Stream

Suppose:

```text
Partition p2:
  input offsets [100,150)
  prior state: checkpoint C10

Worker A:
  reads [100,150)
  updates latest orders and computes partial P2_100_150
  writes partial to sink
  crashes before committing offset 150

Worker B:
  assigned p2, restores checkpoint C10
  re-reads [100,150)
```

If the sink blindly executes `UPDATE revenue = revenue + amount` per partial run, P2 gets added **twice**. Having a single owner at any instant **does not prevent** double-counting across retries.

To preserve results:

1. Attach `sourcePartitionId`, range `[startOffset,endOffset)`, `ruleVersion`, and a **stable logical `partialId`** to each partial.
2. Separate `attemptId` (the retry attempt) from `partialId` (the logical contribution counted once).
3. Use **state checkpoints** and recoverable source progress covering the same scope.
4. Publish only **committed** outputs; discard or overwrite staging from failed attempts.
5. Have the sink use **transactional commits** or idempotent upserts/merges by key and version.
6. During rescaling, use **fencing tokens/epochs** so old owners cannot commit after ownership moves.

### 12.2. State and Source Matrix

| Component | What Must Be Pinned? | If Missing? |
| --- | --- | --- |
| Source | Topic/file snapshot, partition, and offset/LSN | Unknown read scope or replay start |
| State | Keyed state snapshot/checkpoint, revision/dedup | Unknown which states were applied |
| Routing | Partitioner version, partition count, owner epoch | Two workers may contend on the same key |
| Partial aggregate | Logical partial ID, attempt, and commit status | Retries may double-count contributions |
| Sink | Output key, version, transaction or idempotency | Re-writing after timeout may double-apply |
| Rule/reference | Schema, normalization, dimension snapshot | Rebuilds may pick different groups |
| Audit | SourceRef, reason, quarantine status | Invalid records may lose traceability |

An **offset** is typically meaningful only within **one source partition**. Never use p0's `maxOffset=500` to conclude p1 has also processed up to 500. Across multiple partitions, an **offset vector / checkpoint** is needed to define the committed boundary.

### 12.3. What Happens When Changing Partition Count

For example, changing `P=4` to `P=7`:

```text
Before: owner = hash(orderKey) mod 4
After:  owner = hash(orderKey) mod 7
```

Many keys change owners. If switched while live data is flowing, a revision update can reach the new owner before state from the old owner is restored. Then:

- Old revisions may be mistaken for new events;
- Dedup state may be missing, causing a delivery to be re-applied;
- The same order may have two different latest states during transition;
- A group's partials may be written both before and after migration.

Therefore a **reshard/rebalance protocol** is required, typically: freeze a source cut, snapshot state with version, stop/fence the old owner, transfer/restore state, switch routing, replay post-cut data idempotently, and reconcile. Exact mechanics depend on the broker/streaming engine/database and cannot be replaced by a single `partitionCount++`.

### 12.4. An Empty Partition Is Not Necessarily a Bug

In the Java example, `partitionCount` can exceed the number of business keys, leaving some buckets empty. This is normal. **Never report missing data merely because a partition is empty**; reconcile against routing rules and the source snapshot.

Similarly, in event-time streaming, a long-idle partition can hold back the overall watermark if the engine lacks idle detection. Marking a partition idle too early risks closing windows before a valid late event arrives. Treat **source idle**, **consumer lag**, **watermarks**, and **partition ownership** as distinct concepts.

## 13. Reconciliation: Different Splits, Identical Results

**What must stay invariant is not each record's partition ID**, since the partitioner can evolve across design versions. What must stay invariant is **business state and final results** for the same source/cutoff/rule/reference.

### 13.1. Compare at Multiple Layers

| Layer | Invariant |
| --- | --- |
| Source | Snapshot/offset vector fully processed, verified by checksum/manifest |
| Routing | Every record with a valid routing key has one logical owner at any point |
| Decision | `received = applied + duplicate + stale + rejected` per policy |
| Keyed state | Each `OrderKey` holds the exact latest revision and normalized payload |
| Partial | No missing or doubly merged logical partial ID |
| Group | Compare union of `GroupKey`, `count`, and `sum`, not just grand total |
| Output | Same output version, same committed state |
| Audit | Invalid records and retries carry `sourceRef/reason` per policy |

Two groups can diverge by **+100** and **-100**, leaving the grand total unchanged. Thus whenever changing `P`/`T`, compare **every group key** against a trusted source rebuild rather than checking only one total number.

### 13.2. Do Not Confuse Valid Contribution Multipliers with Duplicates

If a pipeline involves:

- **Revisions:** newer replaces older; only current state qualifies for the active snapshot.
- **One-to-many joins:** one fact can produce multiple pairs if the contract permits; output count differs from input count.
- **Overlapping sliding windows:** one event can belong to two or more windows, so `sum(window.count)` equals **valid memberships**.
- **Retract/correction:** one logical event can emit a `-old/+new` delta pair, not equivalent to two new transactions.

Define verification formulas per **metric and pipeline stage**. Never enforce `sum(group.count)=received` everywhere, nor assume every output count higher than input count is a duplicate.

### 13.3. Reconcile at the Same Cutoff

```text
sourceSnapshot / sourcePartitionOffsetVector
partitionerVersion / stateCheckpointId
schemaVersion / ruleVersion / joinReferenceVersion
businessZone / windowConfig
outputVersion / commitStatus
```

If the baseline processed up to `p0=100,p1=200` while the candidate reached `p0=100,p1=190`, you cannot blame the difference on a partitioning bug. Bring both branches to **the same source and commit boundary**, or mark `NOT_COMPARABLE` instead of `MISMATCH`.

## 14. Observing Distributed Systems Across Both Axes

Never check only `threads=16` or `partitions=32` and assume efficiency. A useful monitoring dashboard includes:

| Metric | What It Measures | Diagnostic Question |
| --- | --- | --- |
| `configured_partitions` | Configured logical shard count | Are there enough independent work units? |
| `active_partitions` | Partitions with active events/state | Are many partitions empty or ownerless? |
| `assigned_partitions_per_worker` | Ownership balance | Does one worker hold too many partitions? |
| `runnable_tasks / active_threads` | Execution resource utilization | Are threads idle or waiting on CPU/sink? |
| `processor_records_per_second` | Throughput per worker/partition | Which partition runs slowest? |
| `source_lag_per_partition` | Per-partition backlog | Is a hot key lagging one partition? |
| `top_key_frequency_share` | Share of events in hot keys | Is key-count hashing hiding event-count skew? |
| `state_keys / state_bytes_per_partition` | Keyed state footprint | Could one shard hit OOM? |
| `shuffle_records / shuffle_bytes` | Data-movement cost | Does repartitioning cost more than parallelism gains? |
| `partial_aggregation_ratio` | Data reduction before merge | Are shuffle rows actually reduced? |
| `sink_latency_p95/p99` | Final write latency | Is the sink now the bottleneck? |
| `inflight_records/bytes` | Queued/pending tasks | Is the executor queue growing unbounded? |
| `checkpoint_duration/failures` | Durable state persistence health | Does adding partitions slow checkpoints? |
| `rebalance_time / state_migration_bytes` | Ownership-change cost | Does rescaling cause long pauses or duplication? |
| `watermark_lag / late_event_count` | Event-time progress | Do slow partitions stall windows? |
| `reconciliation_mismatch_groups` | Mismatched groups | Were contributions lost or duplicated after config change? |

### 14.1. Quick Diagnostic Guide

| Symptom | Check First |
| --- | --- |
| Threads idle yet throughput low | Are there enough partition tasks? Waiting on sink, locks, or I/O? |
| More threads do not speed up | Low `P`, saturated CPU/sink, contention/GC |
| More partitions do not speed up | Unchanged `T`/task slots, hot keys, shuffle/sink bottleneck |
| One partition lags while others sit idle | Hot key, large payloads, poison events, state restore |
| Count/sum changes when only threads increase | Races, shared mutable state, order-dependent reducer |
| Count/sum changes when `P` changes | Broken routing, missing partial merge, bad migration/replay |
| One group doubles after rebalance | Two owners/attempts both committing or misaligned source progress |
| Windows close slowly after scaling | Watermarks/idle partitions/late policy and state backlog |

## 15. Common Pitfalls

| Pitfall | Why It Is Wrong | Fix |
| --- | --- | --- |
| "Adding threads partitions the data" | Threads do not decide routing/state ownership | Define partitions/keys/owners separately |
| "Adding partitions adds CPUs" | Partitions do not create execution resources | Measure task slots, workers/hosts, and CPU |
| "32 threads will run 32x faster" | Bottlenecks, contention, scheduling, sink | Benchmark end-to-end throughput and latency |
| "4 partitions means max 4 threads pipeline-wide" | Stateless stages can parallelize differently | Analyze each operator individually |
| "Uniform key hashing balances load" | One hot key can dominate events | Measure per-key frequency and partition lag |
| Hash by `eventId` then process latest `orderId` | Revisions of the same order land on different shards | Repartition by order key |
| Use `GroupKey` as owner for latest order | Orders changing day/segment switch owners | Maintain entity state first, emit deltas to groups |
| Sort each partition and assume global sort | No ordering across partitions | Range partition and merge by comparator |
| Local dedup per worker then sum all partials | Cross-partition duplicates survive | Dedup by logical key with consistent state |
| Increase `P` live without migrating state | Ownership flips, losing/duplicating state | Checkpoint reshard, restore, fencing |
| `parallelStream().forEach` mutating shared `HashMap` | Races and lost updates | Immutable partials, collectors, or keyed owners |
| Relying on `ConcurrentHashMap` alone for revisions | Multi-key transactions/orders unprotected | Choose state owners and atomic protocols |
| Summing per-shard distinct counts | One customer can appear in multiple shards | Merge sets/sketches per contract |
| Unbounded executor queues | RAM grows when source outpaces sink | Bounded in-flight, backpressure |
| Commit offset right after poll | Crash before sink loses effects | Align source–state–sink safely |
| Retry partials without IDs | Same batch merged twice | Partial ID/version and attempt commits |
| Comparing only grand total after repartitioning | Group errors can cancel out | Compare union of keys, count/sum, and entity state |

## 16. Practice Exercises

**Exercise 1 — Two axes.** A system has 2 Kafka partitions and one JVM with 8 threads. If each partition is processed sequentially by one task, at most how many partition tasks run concurrently? What changes if threads increase to 16 while keeping 2 partitions?

**Exercise 2 — Adding partitions.** Keep 2 threads and raise data from 2 to 8 partitions. In the one-task-per-partition model, does the maximum concurrent partition task count change? What other benefits can 8 partitions provide?

**Exercise 3 — Routing keys.** A source has `(T1,O5,rev1)` and `(T1,O5,rev2)` with different `eventId`s. Should you partition by `eventId` or `orderId` when selecting latest order state? Why does aggregating by `(day,tenant,segment)` require a separate merge/repartition?

**Exercise 4 — Revisions and groups.** O2 changes from `PAID 200` on day 28 to `PAID 220` on day 29. Describe the updates to day 28 and day 29 groups using incremental retraction; why is simply adding 20 to one group wrong?

**Exercise 5 — Hash skew.** A system has 1,000 order keys and 8 partitions, yet one key accounts for 70% of events. Why can roughly equal key counts per partition still lag one partition? Can you salt a revision sequence of the same order without state coordination?

**Exercise 6 — Joins.** Two fact/dimension sources reside in different partitions. The fact table has 100 rows for customer C1, and the dimension has 3 rows for C1. On an inner join by C1, how many pairs result? Why does increasing threads not reduce the fan-out back to 100 pairs?

**Exercise 7 — Java demo.** Out of 20 deliveries, how many are applied changes, duplicates, stale, and rejected? After selecting final revisions, how many orders remain PAID and what is total revenue? Why must both `(P=4,T=1)` and `(P=7,T=2)` match?

**Exercise 8 — Verifying partial merge.** Partition A has `count=2,sum=300` for group G, and partition B has `count=3,sum=275`. What is final group G? If partial B is re-added after a timeout, what error occurs and what key/idempotency is needed?

**Exercise 9 — Backpressure.** Source emits 15,000 events/s while the sink completes only 8,000/s equivalent. After one minute without throttling, how much backlog accumulates? Does raising threads from 4 to 16 fix the 7,000/s deficit if the sink stays unchanged?

**Exercise 10 — Resharding.** A system stores latest-order state via `hash(orderKey) mod 4` and wants to switch to 7 partitions. List the steps for state snapshot, offset alignment, ownership transfer, fencing, and replay to avoid loss/duplication.

**Exercise 11 — Event time/windows.** An event at 10:07 is processed at 10:20 due to partition lag, with window `W=10 min / S=5 min`. Which windows does the event belong to by event time? Can adding threads legitimately move it to the 10:20 window?

**Exercise 12 — Batch vs. streaming.** In batch, the program reruns with `P=7` from the same source snapshot. Why is that **not equivalent** to a streaming job raising partitions live while state is active? What must be verified before publishing results?

**Exercise 13 — Reconciliation.** After increasing partitions, a candidate produces the same 1,055 VND grand total as the baseline, yet T1/VIP is +100 higher and T2/TRIAL is -100 lower. Which check catches this, and what metadata must be recorded for a fair comparison?

**Self-Check Hints:** Ex 1: max **2 tasks**; adding threads does not increase runnable keyed tasks. Ex 2: max remains **2**, though more partitions aid scheduling/state balance once more resources exist. Ex 3: route by `(tenantId,orderId)` for latest state, then merge by `GroupKey`. Ex 4: retract `(count=1,sum=200)` from day 28 and add `(1,220)` to day 29. Ex 5: hot key still funnels to one owner; never salt revisions arbitrarily. Ex 6: `100×3=300` pairs; it is a join cardinality issue. Ex 7: `20=14+2+1+3`, **8 PAID, total 1,055 VND**. Ex 8: `count=5,sum=575`; partials need logical IDs and commit status. Ex 9: **420,000 events** backlog; adding threads does not raise sink capacity. Ex 10: requires versioned state/checkpoint, source offset vector, owner epoch/fencing, and idempotent replay. Ex 11: belongs to `[10:00,10:10)` and `[10:05,10:15)` by event time; processing time does not alter the definition. Ex 12: rebuilding from a snapshot recomputes a bounded input; streaming must manage live state migration. Ex 13: compare **union of all GroupKeys, count/sum**, latest state, and identical cutoff/rule/reference/output versions.

### Key Takeaways

- **Partitions divide data and state ownership; threads are execution resources.** The two axes interact yet never substitute for each other. One thread can process many partitions; one cluster can have many threads yet very few independent keyed tasks.
- **Choose partition keys by operation:** event key for dedup, order key for revisions, join key for joins, and group/window key for aggregation. A pipeline may need multiple repartition/partial-merge stages.
- **Adding threads helps only when independent work and spare resources exist**; adding partitions helps only when partitioning genuinely unlocks parallelism or balances state. Hot keys, shuffles, and sinks may still remain the bottleneck.
- **When changing the partitioner or partition count of live state**, require checkpoints, ownership transfer, fencing, replay/idempotency, and verification. Never swap in a new `hash(key) mod P` mid-flight while ignoring old state.
- Across **batch, streaming, and distributed systems**, tuning `P/T` must preserve identical logical latest state and `count/sum` across **every group key** on the same source snapshot/cutoff, including corrections, late events, and failure retries.

# Relationship Between Parallelism and Partition Count

In a **DATA_PROCESSING** pipeline, adding CPUs or workers does not mean data will be processed proportionally faster. Utilizing multiple machines depends on **how data is divided into partitions**, **how many independent units of work exist**, and **available execution resources**. A source with only two partitions can leave ten workers idle; conversely, a source with 100 partitions and only four execution slots will run across multiple waves.

This lesson in the **Distributed Processing** chapter explains the relationship between **partition count (`P`)**, **execution parallelism**, and **tasks/workers/slots**, plus when increasing `P` helps or hurts. It applies to normalization, filtering, transformation, grouping, joining, and aggregation using **Java Collections and Stream API**, across batch, micro-batch, and streaming, while addressing state, per-key ordering, watermarks, checkpoints, backpressure, failures, and result verification.

**Core principle:** partition count is one factor determining **exploitable parallelism**, yet it is **not** actual parallelism itself, nor CPU count or worker count. Evaluate **each stage, each source, and each business constraint** before increasing or decreasing partitions.

## 1. Distinguishing Partition, Task, Worker, Slot, and Parallelism

| Concept | Role | Example | Do Not Confuse With |
|---|---|---|---|
| **Partition** | A data slice split by file, range, hash, key, or log partition | `orders/P0`, `hash(customerId) mod 8` | A Java thread permanently pinned to one partition |
| **Task** | A scheduler-assigned unit performing processing work | Read P0, validate, and write partial result | A task always equaling one partition |
| **Worker / process** | Process or node executing tasks | JVM A, JVM B | Each worker running only one task |
| **Execution slot** | Scheduler capacity to run one unit of work at a time | Worker A has 4 slots | A slot equaling one CPU core or one DB connection |
| **Configured parallelism** | Concurrency a stage is configured/permitted to use | Aggregate stage `parallelism=8` | Always having 8 busy tasks |
| **Effective parallelism** | Useful work actually executing concurrently | 5 partitions with data and 8 slots → max 5 partition-exclusive tasks | Speed scaling linearly with this count |
| **Key cardinality** | Number of distinct business keys | 100,000 customer IDs | Having 100,000 unconstrained independent tasks |
| **Partition key** | Rule deciding which group/partition a record belongs to | `(tenantId,accountId)` | Event ID or offset in every problem |

One worker can process **multiple partitions**; one partition can move across **different tasks over time** after rebalances. Depending on the engine, one task may read multiple partitions, or one batch partition may split further into multiple subtasks. Always state the **work unit** and **ownership semantics** before applying formulas involving `P`.

### Typical Example in a Partitioned Broker

With a log partition and a consumer group following a single-owner-at-a-time model, each partition is assigned to at most one active consumer in the group. If a topic has 4 partitions and a group has 10 consumers, **at most 4 consumers** can receive partitions for useful reads; the remaining consumers sit idle for that topic. This observation **does not** mean the entire downstream pipeline can use only 4 CPUs: after reading, data can repartition or fan out to other tasks if ordering, state, and acks remain protected.

## 2. Why Partition Count Can Limit Parallelism

Consider a stage where **each partition requires one exclusive-owner task while processing**:

~~~text
Source: 4 partitions
  P0 --> task T0
  P1 --> task T1
  P2 --> task T2
  P3 --> task T3

There may be 2, 4, or 16 worker slots.
Yet only 4 independent partitions exist in this stage.
~~~

When all four partitions hold data, maximum concurrent partition-exclusive tasks is:

\[
C_{\text{stage}} \le \min(P_{\text{active}},\, S,\, L)
\]

Where:

- `P_active` is the number of partitions **actually holding valid work** at measurement time, not necessarily total configured `P`.
- `S` is available execution slots for the stage.
- `L` represents other limits expressed as equivalent concurrency, such as permitted DB connections or scheduler concurrency caps.
- `C_stage` is **maximum concurrency**, not throughput.

Without a separate cap `L`, this simplifies to:

\[
C_{\text{stage}} \le \min(P_{\text{active}},\,S).
\]

**Condition for this formula:** the stage assigns **one owner/task at a time per partition**, without splitting a partition into concurrent subtasks. If an implementation runs concurrent internal operations within one partition, this bound no longer describes **all** in-flight work, yet ordering, state, and source checkpoints must still be protected.

### Three Configurations and Their Meaning

| Total Partitions | Available Slots | Active Partitions | Max Concurrent Partition-Exclusive Tasks |
|---:|---:|---:|---:|
| 4 | 2 | 4 | 2 |
| 4 | 8 | 4 | 4 |
| 12 | 8 | 5 | 5 |
| 12 | 20 | 12 | 12 |
| 100 | 4 | 100 | 4 |

Do not infer that the last configuration processes **only** four partitions in total across a run. It runs **four partitions concurrently**, and the scheduler runs remaining tasks afterward; in continuous streaming, one worker can own multiple partitions and poll them cyclically.

## 3. One Pipeline Can Have Different Parallelism at Each Stage

Example order-processing DAG:

~~~mermaid
flowchart TD
    S[Source: 4 log partitions] --> V[Parse / validate: 4 source tasks]
    V --> K[Repartition by customerId]
    K --> A[Aggregate: 12 keyed partitions / 8 slots]
    A --> J[Join with dimension state]
    R[Reference state partitions] --> J
    J --> W[Write sink: 4 writer slots]
    W --> C[Coordinated commit and checkpoint]
~~~

Numbers are **illustrative**; engines may pick different task layouts. Key takeaways:

1. **Source stage:** log partition count can cap concurrent reading owners.
2. **Map/validate stage:** may keep source layout, coalesce partitions into tasks, or subdivide compute if data allows.
3. **Repartition/shuffle:** redistributes by keys needed for aggregation/joins, creating a fresh partition scope.
4. **Aggregate stage:** parallelizes across groups/shuffle partitions and slots, yet a **hot key** can still create one slow task.
5. **Join stage:** brings correlated data and state together, or uses broadcasts/external lookups.
6. **Sink stage:** may permit only four active transactions/connections, bottlenecking the entire pipeline.
7. **Checkpoint stage:** coordinates source positions, state, and outputs rather than merely counting finished tasks.

**No single "system-wide parallelism" number describes every stage.** Inspect every DAG edge and every shuffle, barrier, or commit point.

## 4. Worked Calculation: Adding Workers Sometimes Helps Nothing

Suppose a source has **8 partitions** with roughly balanced work, one task owning one partition at a time.

| Worker Slots | Max Useful Source Tasks | Observation |
|---:|---:|---|
| 2 | 2 | Must cycle through 8 partitions |
| 4 | 4 | Can read more partitions concurrently |
| 8 | 8 | Enough slots for every active partition |
| 12 | 8 | At least 4 slots add zero parallelism **at source** |
| 32 | 8 | Does not break a partition-exclusive source limit |

Yet this table **does not** guarantee scaling from 4 to 8 slots doubles throughput. A source capped at 5,000 records/s, a join hitting a DB limited to 10 connections, or a sink writing only 1,000 records/s **will not** speed up with more slots.

### Bottleneck Throughput Model

For a pipeline processing and durably committing results, end-to-end throughput cannot exceed mandatory stages:

\[
T_{\text{end-to-end}}\le
\min(T_{\text{source}}, T_{\text{transform}}, T_{\text{shuffle}},
T_{\text{join}}, T_{\text{sink}}).
\]

Each `T` is sustainable throughput under identical conditions and logical units; they are not fixed constants as concurrency rises because CPU, network, lock, and state contention shift them.

**Running more tasks** raises CPU/RAM/I/O demand, which may lift `T_transform` without adding sink bandwidth. Investing in higher `P` or more workers must start with **bottleneck-identifying metrics**, never guessing from total cluster CPU.

## 5. Uneven Partition Activity: Large `P` Does Not Mean Balance

Suppose eight partitions carry batch event counts as follows:

| Partition | Events |
|---|---:|
| P0 | 1,000 |
| P1 | 900 |
| P2 | 1,100 |
| P3 | 1,000 |
| P4 | 950 |
| P5 | 1,050 |
| P6 | 900 |
| P7 | **92,000** |
| **Total** | **98,900** |

With 8 slots, all 8 partitions run simultaneously, yet **P7 holds over 93% of the work**. After seven light tasks finish, P7 runs alone for a long time.

~~~text
Relative runtime assuming uniform per-record cost:

P0  [##]
P1  [##]
P2  [##]
P3  [##]
P4  [##]
P5  [##]
P6  [##]
P7  [###############################################...]
                                                    ^ tail latency
~~~

This is **partition skew**. In keyed data, a very hot `customerId` or `productId` can flood one partition even when the hash distributes most other keys evenly.

### Why Raising Partition Count Often Fails on Hot Keys

If all events for a customer must route by `customerId` to preserve state/ordering, switching from 8 to 32 partitions still places **all events for that hot customer** into **one** partition under the partitioner. Its partition number may change, yet the hot key remains unsplit.

Mitigation depends on the operation:

- **Keyed serial state:** optimize the owner, improve lookup/state stores, avoid blocking I/O, and enforce versions.
- **Associative aggregations** like count/sum: temporarily salt into `(key,salt)`, aggregate locally, then merge back to the true key—only when semantics allow.
- **Finer grouping dimension:** if business rules are genuinely independent by `(customerId,subAccountId)`, use the fuller key.
- **External state/transactions:** use concurrency-safe mechanisms while proving invariants still hold.
- **Skew-aware scheduling:** split batch data into suitable slices or handle special keys separately.
- **Measure the slowest partition's latency**, not just task averages.

Never randomly hash `eventId` to spread an entity's events if delta ordering for that entity must stay intact.

## 6. Partitioning by Position, Range, Hash, and Business Key

| Strategy | Example | Benefits | Limitations |
|---|---|---|---|
| By file/byte range | Split large file into blocks | Parallel reads over immutable source | Must not split mid-CSV quoted multiline/record |
| By record count | 10,000 records/chunk | Easy to create many batch tasks | Does not keep matching keys together |
| By key range | `id∈[A,M)`, `[M,Z)` | Supports pruning/index seeks | Skew if value distribution is uneven |
| By hash | `hash(key) mod P` | Spreads many keys; easy owner lookup | Changing `P` remaps keys |
| By time | `[00:00,01:00)` | Convenient time-partitioning | Hourly peaks, late data, timezones |
| By broker source | `topic/partition/offset` | Tied to log/read positions and consumer groups | Source partition count caps reading owners |
| By composite business key | `(tenantId,accountId)` | Co-locates entity state | Hot keys and stable encoding requirements |

**Partitions for resource management** and **keys for logical correctness** can differ. A 10,000-line chunk does not keep copies of the same `eventId` together, and an `orderId` partition does not co-locate facts sharing a `region` for regional sums.

### Composite Keys Must Be Unambiguous

Naively joining `tenantId + "|" + orderId` collides if components themselves contain `|`. Use canonical, namespaced, versioned serialization/encoding. In Java, `record OrderKey(String tenantId,String orderId)` separates components in logic, while bytes sent to brokers still need a stable format agreed by all producers.

## 7. Java 17: Simulating Stage Parallelism Limits

The snippet below models only **slot limits of a partition-exclusive stage**—**not** Kafka/Flink/Spark schedulers or partitioners. Put in `PartitionCapacityDemo.java`:

~~~java
import java.util.List;
import java.util.Objects;

public final class PartitionCapacityDemo {

    record OrderKey(String tenantId, String orderId) {
        OrderKey {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(orderId, "orderId");
            if (tenantId.isBlank() || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing key field");
            }
        }
    }

    // Minimum of NON-EMPTY partitions and granted slots.
    static int maxConcurrentPartitionTasks(
            int activePartitions, int availableSlots) {
        if (activePartitions < 0 || availableSlots < 0) {
            throw new IllegalArgumentException("Negative capacity");
        }
        return Math.min(activePartitions, availableSlots);
    }

    // Illustrates hash mapping inside one Java JVM ONLY;
    // NOT a wire-format partitioner for any real broker.
    static int choosePartition(OrderKey key, int partitions) {
        Objects.requireNonNull(key);
        if (partitions <= 0) {
            throw new IllegalArgumentException(
                    "partitions must be positive");
        }
        return Math.floorMod(key.hashCode(), partitions);
    }

    public static void main(String[] args) {
        System.out.println(maxConcurrentPartitionTasks(8, 4));  // 4
        System.out.println(maxConcurrentPartitionTasks(8, 12)); // 8
        System.out.println(maxConcurrentPartitionTasks(5, 12)); // 5

        List<OrderKey> keys = List.of(
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-a", "O-10"),
                new OrderKey("tenant-b", "O-10"),
                new OrderKey("tenant-a", "O-11"));

        for (OrderKey key : keys) {
            System.out.printf("%s -> P%d%n",
                    key, choosePartition(key, 8));
        }

        boolean samePartition =
                choosePartition(keys.get(0), 8)
                == choosePartition(keys.get(1), 8);
        System.out.println("sameKeySamePartition=" + samePartition);
    }
}
~~~

Guaranteed capacity lines in output:

~~~text
4
8
5
...
sameKeySamePartition=true
~~~

Specific partition numbers printed per key depend on `hashCode` values and implementations, so **never hardcode a fixed sequence of partition IDs** as a cross-language/cross-system contract. `Math.floorMod` prevents negative hashes from yielding negative indices.

**Lesson from the example:** identical keys map to the same partition under **one fixed configuration**, yet changing `P`, serializers, partitioners, or namespaces shifts the mapping. Test routing against **real producers** rather than trusting `Object.hashCode()` across languages.

## 8. Increasing Partition Count Does Not Rewrite History

For an already-populated log:

~~~text
Before change:
  key K -> P1 (offsets 100, 101, 102)

After increasing partition count:
  key K -> may route to P5 under new partitioner
  new events -> P5 (offsets 0, 1, ...)
  old events remain in P1 unless migrated/replayed
~~~

If processors build state assuming a key **always** resides on one partition for life, changing `P` breaks that assumption. No `hash(key) mod newP` formula **automatically moves records already written in old logs**.

### Decisions Required Before Increasing `P`

1. **Routing:** which producers run hashes/serializers/partitioners and will they roll out together?
2. **State:** who currently owns keyed state and how will it migrate?
3. **Ordering:** in what business order will old events in P1 and new events in P5 be processed?
4. **Checkpoints:** where do consumers sit in old vs. new partitions?
5. **Historical replay:** how should backfills/reprocessing route without creating dual state owners?
6. **Sink:** do outputs carry idempotent keys/versions to prevent duplicate writes on replay?
7. **Versioned contracts:** is a controlled transition point, dual-read/dual-write, or cutover barrier needed?
8. **Rollback:** if raising `P` fails to improve throughput, what is the recovery path, especially if the broker forbids shrinking `P` directly?

Some engines **rescale state** via checkpoint/savepoint protocols; never assume every broker, stream engine, or custom Java consumer handles this automatically.

### Do Not Confuse More Partitions With Higher Sink Capacity

If a database transaction holds a lock on the same account row, splitting that account's events across more partitions **increases lock contention** rather than speeding writes. A workload with per-key invariants scales throughput via **many independent keys**, not by turning one hot key into concurrent writers.

## 9. Relationship Between Tasks, Partitions, and Execution Waves in Batch

A batch job splits into 24 partition tasks; the stage has 6 execution slots. If tasks have similar durations, the scheduler runs roughly **four waves**:

~~~text
24 tasks / 6 slots ≈ 4 waves

Wave 1: T0..T5
Wave 2: T6..T11
Wave 3: T12..T17
Wave 4: T18..T23
~~~

This is an intuitive model; in reality tasks vary in runtime so waves overlap rather than staying cleanly aligned. Short tasks free slots early, while one skewed task stretches stage runtime beyond expectations.

For independent workloads with `S > 0`, the minimum wave count by **task count alone** is:

\[
\left\lceil \frac{N_{\text{tasks}}}{S} \right\rceil
\]

This formula **is insufficient** to predict wall duration because task sizes, I/O, shuffle/sort, startup overhead, and deadlines vary.

### "Just Create Lots of Partitions" Also Has Costs

- Every partition adds task metadata, files/offsets/ranges, commits, and sometimes isolated state.
- Many tiny partitions cause the **small-file problem**, extra requests, and scheduler overhead.
- High-partition shuffles multiply block/connection metadata, spill, and files.
- Checkpointing thousands of partitions inflates checkpoint time and metadata.
- Rebalancing many partitions moves more state owners.
- Overly tiny partitions make task startup exceed actual processing time.

**The goal is enough work units to utilize slots effectively**, not maximizing partition count.

## 10. Partition Sizing Must Account for Bytes, CPU, State, and Latency

Two partitions each holding **100,000 records** need not cost the same:

- Partition A holds 100-byte JSON records with light filtering.
- Partition B holds 50 KiB JSON records needing deep parsing, enrichment, 1–N joins, and large state.
- Partition C has few records yet all share one hot key needing sequential processing and slow DB queries.
- Partition D receives late data triggering re-updates across many event-time windows.

Measure each partition by:

| Quantity | What to Watch |
|---|---|
| Records/partition | Record count spread |
| Bytes/partition | Real payload size after decode/serialization |
| Processing CPU time | Normalization, filtering, transformation cost |
| State bytes / key cardinality | Memory/disk needed for state |
| Shuffle bytes | Network transfer, spill/sort |
| Sink writes/partition | I/O and transaction pressure |
| Task duration p50/p95/p99 | Skew and tail latency |
| Backlog age and lag | Processing delay, catch-up capacity |
| Checkpoint state/position size | Recovery overhead |
| Recovery time | How long a failed partition takes to rerun |

Never size partitions solely by **average record count** when payload sizes or join fan-outs vary widely. Account for **load and recovery time at the slowest tail**.

## 11. Partition Keys Determine Stateful Operation Correctness

Distributed processing relies on operations like:

- **Dedup:** duplicate event IDs must check the same state scope or a single unique-constrained store.
- **Group by:** all contributions sharing a group key must merge accurately before publishing.
- **Join:** matching join keys must meet, or be served via broadcast/external lookup.
- **Session/window:** events related by key/time must share appropriate state; late events handled cleanly.
- **Latest-state:** newer versions must never be overwritten by older ones on another worker.
- **Checkpoints:** read positions and state/sink commits must align.

Using a random `eventId` as the partition key when tracking `customerId` state scatters a customer's events across workers, leaving incomplete local states.

### Local Aggregation and Global Merge

A regional revenue sum can process **every source chunk independently** to emit partials:

~~~text
Source chunk A: VN=100, SG=25
Source chunk B: VN=50,  SG=75
Source chunk C: SG=20

Global merge:
  VN = 100+50 = 150
  SG = 25+75+20 = 120
~~~

`BigDecimal::add` adds partials in the same currency under an agreed scale policy, provided each event/partial counts **logically once** across retries. For averages, retain `sum+count` instead of summing local averages. For exact distinct, never sum per-partition distinct counts if keys span partitions.

**Repartitioning by `region`** ahead of global reduce sends same-region partials to one owner, though shuffling carries cost; with very few regions, one hot reducer can bottleneck. Balance local combine, shuffle partitions, and real distributions.

## 12. Java 17: Executing Independent Partitions and Merging Partial Results

This example models **a finite batch split into four input partitions**; each task processes one partition using the **Java Stream API** and returns a partial aggregate. Using a **two-slot** pool demonstrates partition count exceeding concurrent slots. Put in `PartitionAggregateDemo.java`:

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.Collectors;

public final class PartitionAggregateDemo {

    record Sale(String eventId, String region, BigDecimal amount) {}

    record Partial(
            int partitionId,
            int inputCount,
            Map<String, BigDecimal> amountByRegion) {}

    static Partial processPartition(
            int partitionId, List<Sale> events) {

        for (Sale event : events) {
            if (event == null
                    || event.eventId() == null
                    || event.eventId().isBlank()
                    || event.region() == null
                    || event.region().isBlank()
                    || event.amount() == null
                    || event.amount().signum() < 0) {
                throw new IllegalArgumentException(
                        "Invalid sale in P" + partitionId);
            }
        }

        Map<String, BigDecimal> local = events.stream()
                .collect(Collectors.groupingBy(
                        Sale::region,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                Sale::amount,
                                BigDecimal::add)));

        return new Partial(
                partitionId, events.size(), Map.copyOf(local));
    }

    static Sale sale(String id, String region, String amount) {
        return new Sale(id, region, new BigDecimal(amount));
    }

    public static void main(String[] args) throws Exception {
        Map<Integer, List<Sale>> partitions = Map.of(
                0, List.of(
                        sale("E1", "VN", "100.00"),
                        sale("E2", "SG", "25.00")),
                1, List.of(
                        sale("E3", "VN", "50.00")),
                2, List.of(
                        sale("E4", "SG", "75.00"),
                        sale("E5", "SG", "20.00")),
                3, List.of()
        );

        // Two worker slots sequentially work through four partition tasks.
        ExecutorService pool = Executors.newFixedThreadPool(2);
        List<Future<Partial>> futures = new ArrayList<>();

        try {
            for (int partitionId : new TreeMap<>(partitions).keySet()) {
                List<Sale> snapshot = partitions.get(partitionId);
                futures.add(pool.submit(
                        () -> processPartition(partitionId, snapshot)));
            }

            Map<String, BigDecimal> totals = new TreeMap<>();
            int inputCount = 0;

            // Wait for each task to succeed; Future.get()
            // propagates task exceptions back to the coordinator.
            for (Future<Partial> task : futures) {
                Partial partial = task.get();
                inputCount += partial.inputCount();
                partial.amountByRegion().forEach(
                        (region, amount) ->
                                totals.merge(
                                        region, amount, BigDecimal::add));
            }

            if (inputCount != 5) {
                throw new IllegalStateException(
                        "Unexpected input count: " + inputCount);
            }

            System.out.println("INPUT_COUNT=" + inputCount);
            System.out.println("TOTALS=" + totals);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Output:

~~~text
INPUT_COUNT=5
TOTALS={SG=120.00, VN=150.00}
~~~

### What the Example Proves and Does Not Prove

- `partitions.size() == 4`, yet the pool has **two worker threads**, so at most two tasks run concurrently.
- Empty Partition 3 still spawns a brief task here; real engines may skip empty tasks when source ranges are known finalized.
- Each task builds a local partial `Map`; no multi-threaded writes touch a shared mutable `HashMap`.
- `Future.get()` makes the coordinator wait for completion and observe failures instead of silently merging incomplete partials.
- Global merging keys by region without assuming input partitions were region-partitioned.
- If one partition fails, the coordinator **lacks** a complete result. Production must define retries/idempotency and never publish a partial subset.
- Code assumes unique `eventId`s across the five facts and an immutable snapshot; cross-partition dedup is **not** implemented here.
- `newFixedThreadPool(2)` limits worker threads yet uses a huge unbounded queue by default; the demo submits only four tasks. Across millions of partition tasks, use bounded admission/in-flight scheduling.
- No broker, checkpoints, or durable sink exist. This illustrates **partition/task/slot relationships and merge rules**, not a production exactly-once implementation.

### What If We Raise the Pool to 8 Threads?

Four partition tasks do not magically become eight independent tasks. Effective stage parallelism remains capped at four tasks—even three with non-empty inputs. To utilize extra slots, you would need a stage design that subdivides work (e.g., byte ranges of an immutable file)—**changing how work is split**, not merely changing thread counts.

## 13. Repartition and Shuffle Change Downstream Stage Parallelism

Suppose facts originally partition by `orderId`, yet must aggregate by `region`:

~~~text
INPUT partitioned by orderId        SHUFFLE partitioned by region

P0: VN, SG, VN    ---\
P1: SG, VN, US    ---->   Q0: VN, VN, VN, ...
P2: VN, US, SG    ---->   Q1: SG, SG, SG, ...
P3: SG, VN, US    ---/    Q2: US, US, US, ...
~~~

The **Map stage** follows source partitions. **Shuffle** moves data or partials to `region` owners. **Reduce** merges all contributions per region before publishing final outputs.

If the source has 32 partitions yet post-shuffle has only **three group keys** (`VN, SG, US`), even with 16 target partitions and 32 slots, **at most three destination partitions** receive mapped keys—fewer if keys hash-collide. One hot region can still dominate CPU.

### Local Combine Shrinks Shuffles

~~~text
Source P0: VN=2, SG=1
Source P1: VN=3, SG=4
Source P2: VN=1, US=2

Local partials -> shuffle by region -> global merge:
VN=6, SG=5, US=2
~~~

Local combine is valid only with semantically compatible merges. `count` and `sum` add partials; `average` merges `sum + count`; exact distinct must not sum local distinct counts. Partials from failed attempts must never combine alongside retry attempts.

## 14. Distributed Joins: Co-Partition, Repartition, and Broadcast

Two sources may partition by different keys:

~~~text
Orders:    partition key=(tenantId,orderId)
Customers: partition key=(tenantId,customerId)
~~~

Joining by customer means matching records do not naturally sit on the same worker.

| Strategy | Idea | Conditions / Trade-offs |
|---|---|---|
| **Repartition** | Re-shard one or both sides by `(tenantId,customerId)` | Network/shuffle and state migration |
| **Co-partition** | Match join key, serializer, partitioner, partition map, and co-location | Verify configuration and versions |
| **Broadcast reference** | Ship small table to all workers | RAM multiplied by worker count; snapshot consistency |
| **External lookup** | Query DB/indexed state store by key | QPS, timeouts, cache freshness |
| **Sort-merge** | Sort both sides then merge | Sort/spill and memory |
| **Temporal join** | Look up reference valid at event time | History, windows, late data, and corrections |

**Equal partition counts alone do not create co-partitioning.** Two sources with `P=8` where one hashes Java objects and the other hashes UTF-8 bytes or omits tenant will route differently.

1–N joins can expand output dramatically over input. Check grain, cardinality, fan-out, null keys, and unmatched policies before aggregating revenue.

## 15. Source Partitions vs. Consumer Groups

Under a single-owner-per-broker-partition model:

~~~text
Topic X: 6 partitions
Group G: 3 consumers

A -> P0, P3
B -> P1, P4
C -> P2, P5

Scale group to 8 members:
  at most 6 members receive partitions of topic X;
  remaining members sit idle for this topic.
~~~

One worker owning two partitions **need not** run two threads; it can multiplex polls or use internal subtasks. If a consumer group subscribes to **multiple topics**, total partitions can exceed topic X's `P` alone.

Adding consumers once every partition has an owner adds no useful reading owners for that topic. If downstream CPU transforms bottleneck, separate processing stages or repartition while preserving ordering, state, acks, and checkpoints.

## 16. One Partition Can Still Drive Concurrent Async Work

Owner P0 can read E10, E11, E12 and dispatch async lookup APIs:

~~~text
P0 owner:
  E10 -> lookup A --------\
  E11 -> lookup B --\      \
  E12 -> lookup C ----\     \
                       completion order might be: E11, E12, E10
~~~

Even with **one partition owner**, multiple I/O operations run in flight. However:

- If events mutate the same account via deltas, applying out-of-version results corrupts state.
- If E12 writes to the sink before E11, checkpoints must not pass E11 while E11 remains uncommitted.
- Bound in-flight counts and retry queues to avoid unbounded memory.
- Independent business keys can execute concurrently without a global lock.

Distinguish **reading owners**, **in-flight operations**, **CPU parallelism**, and **sink commit concurrency**. `min(P_active,S)` governs **partition-exclusive tasks**, not all internal I/O operations.

## 17. Per-Partition Checkpoints and Committed Frontier

A checkpoint may record:

~~~json
{
  "consumerGroup": "sales-aggregator",
  "positions": [
    {"topic": "orders", "partition": 0, "nextOffset": 103},
    {"topic": "orders", "partition": 1, "nextOffset": 211},
    {"topic": "orders", "partition": 2, "nextOffset": 75}
  ]
}
~~~

Each offset belongs to a **topic/partition**; never apply `max=211` across P0/P2, and never compare offsets across partitions to infer event ordering.

On P0, suppose positions before offset 10 are safely committed:

~~~text
offset 10: sink COMMITTED
offset 11: still processing
offset 12: sink COMMITTED

Safe nextOffset checkpoint: 11, not 13.
~~~

Only once 11 is safe can the frontier pass 12. Logs may also have offset gaps from compaction or isolation; frontiers must follow source semantics rather than assuming consecutive offsets.

| Milestone | Meaning |
|---|---|
| Fetched | Broker delivered records |
| Admitted | Placed into worker/queue |
| Processed | Runtime logic executed |
| Sink committed | Required output durably persisted |
| Source checkpointed | Source position saved for recovery |
| Watermark | **Event-time** progress, not offset |

Checkpoints must never outrun incomplete outputs or state. When source and sink reside on separate storage systems, use coordinated transactions/checkpoints or idempotent recovery strategies rather than just calling two APIs sequentially in code.

## 18. Rescaling and Redistributing Keyed State

Some state cannot simply be recreated from scratch when adding workers:

| State | Scope | Risk |
|---|---|---|
| Event dedup | Namespace + event ID | New owner lacks history and double-counts |
| Entity state | `(tenantId,entityId)` | Old version overwrites newer state |
| Window aggregate | `(groupKey,windowId)` | Lost partials or broken late corrections |
| Session state | Key + session interval | Sessions split erroneously |
| Temporal reference | Reference key + valid-time history | Wrong historical lookups |
| Source positions | Topic/partition/group | Offsets reset improperly |
| Result revision | Stable output key | New writer regresses version |

A parallelism-change workflow:

1. Record routing/partitioning versions and source snapshot/log positions.
2. Align a checkpoint/savepoint/barrier consistent with state and sink.
3. Migrate keyed state to new owners; never initialize empty Maps.
4. Fence old owners via epochs/leases/conditional commits.
5. Restore new owners from checkpoint and resume source positions.
6. Handle replays via IDs/versions/idempotency.
7. Reconcile key counts, record counts, aggregates, state bytes, and lag.

Some engines use **virtual partitions / key groups** independent of task count: e.g., 128 key groups split across 8 tasks, then reassigned across 16 tasks without changing key→group hashing. That is an architectural capability of specific engines, **not** built automatically into every Java app or broker.

### Zombie Workers

Worker A may be presumed dead while still writing to the DB as Worker B takes over the partition. Raising worker/partition counts does not block A from writing. Use fencing or conditional updates so two owners cannot simultaneously commit conflicting state.

## 19. Event-Time Windows and Source Partitions Are Two Separate Dimensions

Consider an event:

~~~text
customerId = C7
eventTime  = 10:04:59
region     = VN
sourcePosition = topic/P3/offset=180
~~~

It sits on source partition P3, keyed state C7, tumbling window `[10:00,10:05)`, and group VN. **Changing `P` never changes window membership.** One window gathers events from many source partitions; one partition carries events spanning many windows.

A distributed windowed aggregation typically:

1. Parses/validates/deduplicates source records per partition.
2. Assigns windows by event time and timezone.
3. Repartitions by `(groupKey,windowId)` or combines locally.
4. Merges partials and verifies completeness.
5. Emits per watermark/allowed lateness, supporting corrections if required.
6. Checkpoints window state and source positions consistently.

Slow/idle partitions can hold back global watermarks per engine policy. Never force idle marking prematurely and discard unread events. **Watermarks are not checkpoints**, nor do they make backlogs vanish.

## 20. Backpressure and Memory Budgets When Increasing `P`

~~~text
Source partitions -> fetch buffers -> task queues
                  -> keyed/window state -> shuffle buffers
                  -> sink queues -> retry/DLQ queues
~~~

If each partition/task allocates dedicated buffers, scaling `P` from 16 to 256 raises metadata and RAM usage even when total event rate stays unchanged.

\[
M_{\text{total}}\approx
M_{\text{input}}+M_{\text{in-flight}}+M_{\text{keyed state}}+
M_{\text{shuffle}}+M_{\text{sink queues}}+M_{\text{runtime}}.
\]

`ArrayBlockingQueue<>(1000)` bounds **queued item count** only—not bytes per item, `flatMap` fan-out, or off-queue futures.

If sources read 100,000 records/s while the sink commits 30,000 records/s, raising `P`/consumers often grows backlog faster. Enforce bounded queues/in-flight caps, source backpressure, bounded retries, and retention monitoring.

A hot partition can also starve light partitions in a shared global queue. Per-partition quotas/scheduling help, yet keep a **global cap**: 500 partitions × 10,000 slots each = 5 million theoretical slots.

## 21. Choosing `P` From Target Throughput and Measurements

A **rough initial estimate** measures sustainable throughput of **one realistic partition task** running the full pipeline including sink cost:

- Target throughput `T_target = 4,000 events/s`.
- One partition-exclusive task sustainably processes and **commits** ~`250 events/s` given sufficient data and low skew.
- Source, sink, network, and DB can sustain over 4,000 events/s.
- Sufficient execution slots exist for concurrent tasks.

Ideal model:

\[
P_{\min,\mathrm{ideal}}
=\left\lceil\frac{T_{\mathrm{target}}}
{T_{\mathrm{per-partition}}}\right\rceil
=\left\lceil\frac{4000}{250}\right\rceil=16.
\]

**Never treat `P=16` as a guarantee of 4,000 events/s.** Contention on shared DBs lowers per-task throughput; heavy key skew leaves partitions idle; overloaded sinks keep `T_sink` pinned.

### Process for Selecting `P` and Slot Counts

1. **Define SLAs:** throughput, p95/p99 latency, recovery time, batch deadlines, and stream lag.
2. **Lock correctness contract:** per-key ordering, versions, dedup scope, window/event time, join cardinality, and where sink exactly-once applies.
3. **Measure baseline:** input rate, committed sink rate, CPU, heap, queue wait, partition lag, shuffle bytes, checkpoint duration.
4. **Locate bottlenecks:** source partitions, CPU transforms, network shuffle, keyed state, global reducers, or sink.
5. **Identify splittable units:** file ranges, chunks, key-groups, partitions, or local partials.
6. **Size `P`/slots with headroom** using real load distributions rather than averages alone.
7. **Assess overhead of higher `P`:** task metadata, buffers, files, network connections, state migration, and recovery.
8. **Benchmark multiple configs** against identical snapshots and peak loads; measure **committed** accurate throughput, not just read rates.
9. **Test failures and scaling:** worker loss, rebalances, replays, sink pauses, hot keys, and expired source retention.
10. **Manage versioned rollouts:** update partitioners/serializers/source partitions with rollback and reconciliation plans.

### Too Few vs. Too Many Partitions

| Too Few Partitions | Too Many Partitions |
|---|---|
| Not enough tasks to fill slots | Higher task scheduling and metadata overhead |
| Large partitions take long to retry | Many small files and shuffle blocks |
| One hot partition drives tail latency | Many buffers and state handles |
| Extra workers cannot utilize the source | Complex rebalances and checkpoints |
| Few options to spread load if source allows | High operational overhead relative to data size |

**Aim for enough granularity to spread load and recover cleanly**, not the maximum possible `P`.

## 22. Amdahl's Law: Enough Partitions Still Does Not Scale Linearly

For a fixed workload with serial fraction `s`, even with `N` processing units, ideal speedup is bounded:

\[
\operatorname{Speedup}(N)
\le\frac{1}{s+(1-s)/N}.
\]

At `s=0.2`, as `N` grows large, ideal speedup caps at `1/0.2=5`. This is a **fixed-size workload model**, not a streaming throughput promise. It omits serialization, shuffle, network, GC, coordination, lock contention, and state costs.

In practice:

- Higher `P` can add useful read/map tasks.
- Shuffle can shift the bottleneck to network or disk spill.
- Reducing over a few hot keys can remain nearly serial.
- Sinks often cap concurrent connections/transactions.
- Higher concurrency can worsen contention and **lower** throughput.

Measure **critical paths, tail task durations, and end-to-end committed throughput**, not just map-task times.

## 23. Three Scenarios Driving Scaling Decisions

### A. Starved for Execution Slots

~~~text
P_active = 24
S = 4
Tasks have fairly balanced load
Worker CPU near 100%
Sink has spare headroom
~~~

Scale slots 4→8→12 and measure throughput/latency; plenty of independent partitions already exist, so **do not raise `P` first**. If CPU is not saturated while tasks wait on network, check I/O concurrency instead of blindly adding CPU cores.

### B. Starved for Independent Partitions

~~~text
P_active = 4
S = 16
Four tasks are CPU-bound
Source/sink/network have spare headroom
~~~

Raising slots to 32 does not invent four more source readers. Consider increasing source partitions or **splitting transforms into stages with independent subtasks**. If deltas on the same entity key require strict ordering, never split carelessly and apply versions out of order. Evaluate state migration and checkpoints before changing `P` on live sources.

### C. Many Partitions, Yet Hot Key and Sink Bottleneck

~~~text
P_active = 64
S = 32
P7 receives 70% of traffic
DB sink is near max write capacity
~~~

Raising `P` from 64 to 128 helps neither the hot key nor the sink. Profile P7, optimize per-key state, use local combine where valid, cut redundant writes, scale the sink, or apply downstream backpressure.

**Five decisive questions:** enough active partitions? Enough slots? Any skew/hot keys? Sink headroom remaining? Will changing `P` preserve state/ordering/checkpoints?

## 24. Retries, Commits, and Correctness Do Not Depend Directly on `P`

Suppose a partition task fails:

~~~text
Read event E100
  -> compute aggregate
  -> sink writes +100 successfully
  -> CRASH before checkpoint

Restart from old checkpoint
  -> re-read E100
  -> if sink adds +100 again, total doubles
~~~

Conversely, saving the checkpoint before sink commit risks **dropping** the event on crash without output.

Match the solution to system boundaries: coordinated transactions, idempotent upserts keyed by event/result ID and revision, durable staging + atomic publish, or engine-supported checkpoint/state/sink protocols.

In batch, retrying P3 attempt 1 vs. 2 represents **two attempts over the same partition/chunk**, not two new partitions. Partial aggregates can carry stable keys `(runId,stageId,partitionId,chunkRange,policyVersion)`; the coordinator accepts one valid attempt per protocol to merge logically once.

In multi-source streaming, snapshot/commit positions **per source partition** alongside dedup/window/reference state and sink state. Raising `P` or workers **does not create exactly-once** at external systems automatically.

## 25. Metrics for Diagnosing Parallelism Limits

| Metric | Question |
|---|---|
| `partition_count_configured` | How many partitions are configured? |
| `partition_count_active` | How many partitions hold active work? |
| `task_slots_available` / `task_slots_busy` | How many slots exist and how many are busy? |
| `partition_assignment_count` | How many partitions does each worker own? |
| `task_queue_wait_seconds` | How long do tasks wait for slots? |
| `partition_records_per_second` | Which partition is hot? |
| `partition_bytes_per_second` | Is byte load balanced? |
| `partition_lag_records` | Which partitions carry backlog? |
| `partition_oldest_unprocessed_age_seconds` | How old is the backlog? |
| `task_duration_seconds` | p50/p95/p99 task runtime |
| `partition_skew_ratio` | Max/median or p99/p50 load ratio |
| `shuffle_bytes_total` / `shuffle_spill_bytes_total` | Repartitioning cost |
| `keyed_state_bytes` | Is state huge on hot owners? |
| `state_restore_seconds` | How long do rescales/rebalances take? |
| `checkpoint_duration_seconds` / `checkpoint_failures_total` | Checkpoint cost and failure rate |
| `consumer_group_rebalances_total` | Are assignments thrashing? |
| `sink_committed_records_per_second` | Sustained durably committed throughput |
| `worker_cpu_utilization` / `worker_heap_used_bytes` | CPU/RAM limits |
| `backpressure_seconds_total` | How long was upstream throttled? |
| `result_reconciliation_failures_total` | Did merges/retries corrupt results? |

Never put high-cardinality `customerId`, `orderId`, or `eventId` values into metric labels. Use properly access-controlled logs/traces/audits when investigating hot keys.

### Combined Diagnostics

- **Low busy slots, high lag:** few active partitions, skew, blocked I/O, or scheduling stalls.
- **High busy slots, high lag:** insufficient CPU or sink/downstream bottleneck.
- **High configured `P`, low active `P`:** few keys, skewed spread, or idle sources.
- **Low CPU, high sink write latency:** adding workers is unlikely to help.
- **Checkpoint time jumps after raising `P`:** state/metadata overhead may be eating SLA.
- **Constant rebalances:** unstable scale-out; fix ownership/state handoff.

Never conclude from "the cluster has 20 workers" alone. Watch **active tasks, partition skew, and committed throughput**.

## 26. Test Matrix for Partition Counts and Parallelism

| Test Case | Scenario | Expected Outcome |
|---|---|---|
| `P` exceeds slots | `P=8, S=4` | Max 4 concurrent partition-exclusive tasks |
| Slots exceed `P` | `P=4, S=12` | Does not create 12 source tasks |
| Empty partitions | `P=12, active=5` | Effective concurrency bounded by active work |
| Consumers exceed `P` | `P=4, group=10` | Excess members sit idle for this topic |
| Multiple `P` per worker | `P=8, consumers=2` | Single worker handles multiple partitions |
| One partition fails | P3 FAILED | Never publishes FULL when P3 is mandatory |
| Retried attempt | P3 attempt 1/2 | Exactly one logical partial merged |
| Same key, same config | Account A has many events | Routes stably per partition version |
| Raising `P` | 8→16 | Detects remap and state/order migration |
| Serializer change | Different key bytes | Routing re-verified |
| Multi-tenant | `T1/O7`, `T2/O7` | States never cross-contaminate |
| Hot key | One customer holds 90% traffic | Clear skew; higher `P` does not split key |
| Hash collision | Two keys hit same `P` | Business accuracy preserved despite lower throughput |
| Low key cardinality | 3 regions, reduce `P=16` | Never assume 16 reduce tasks stay busy |
| Local sum / global merge | Partials across `P` | Sum matches sequential reference |
| Partial average | Uneven chunk sizes | Merges sum/count, never averages of averages |
| Exact distinct | Same event ID spans P0/P1 | Local distinct counts never summed |
| Differently keyed join | Orders by `orderId`, customers by `customerId` | Proper repartition/broadcast |
| Co-partition mismatch | Same `P` yet differing hashes | Never assume co-location |
| Out-of-order async offsets | P0: 10/12 done, 11 pending | Next checkpoint never passes 11 |
| Cross-partition offsets | P0/50 and P1/20 | No global ordering inferred |
| Window boundary | Event right at 10:05 | Lands in `[10:05,10:10)` |
| Idle watermark partition | One `P` temporarily silent | Finality/late policy obeys engine rules |
| Rebalance | A → B | Restores state/offsets and fences A |
| Zombie worker | A writes after losing ownership | Conditional writes block corruption |
| Retention expired | Checkpoint older than retained log | Fails / re-snapshots / backfills cleanly |
| Congested sink | Source outpaces sink | Backpressure and bounded queues |
| Overly huge `P` | 10,000 partitions, tiny data | Task/metadata/small-file overhead measured |
| State rescale | 4→8 task owners | Zero lost keyed/window state |
| Empty snapshot | Finalized source with zero records | Empty run completes cleanly per policy |
| Java demo | 5 sales / 4 partitions | `SG=120.00`, `VN=150.00` |
| Varied completion order | Different scheduler interleavings | Identical business results |
| Crash post-sink commit | Replayed event | Zero double-counting |
| Checkpoint before sink | Crash at boundary | Test catches lost output |

### Property-Based Tests and Reconciliation

For a finite snapshot split into **disjoint** partitions:

~~~text
union(partitionRecords) = originalSnapshot (as a multiset)
sum(partitionInputCounts) = originalInputCount
everySourcePosition belongs to exactly one manifest range
repartition does not alter business values
merge(exactlyOneCommittedPartialPerPartition)
    = singleThreadReferenceResult
~~~

If two source rows share an event ID before dedup, verify physical completeness using **source positions / multisets**, not just a `Set` of event IDs that could mask missed or duplicated reads.

## 27. Common Pitfalls

1. **Equating partition count with thread count.** Tasks, owners, and slots are distinct concepts.
2. **Assuming adding workers always boosts throughput.** Active partitions may be scarce or the sink may bottleneck.
3. **Assuming raising `P` splits hot keys.** An entity key can still pin to one owner.
4. **Assuming configured `P` equals active `P`.** Many partitions may sit empty.
5. **Comparing offsets across partitions.** Offsets give no global ordering.
6. **Confusing partition count with distinct key count.** Keys collide into one `P` or keys may be sparse.
7. **Using Java `hashCode` as a cross-system broker wire partitioner.** Encodings and algorithms diverge.
8. **Concatenating composite keys without escaping/namespacing.** Entities collide falsely.
9. **Changing `P` without considering state/ordering.** Old records do not relocate automatically.
10. **Running backfills without partitioner versions.** Replay distribution diverges.
11. **Creating too many tiny partitions.** Bloats task metadata, checkpoints, and small files.
12. **Splitting chunks by row count and assuming local dedup holds.** Duplicates span chunks.
13. **Treating local aggregates as final.** Skipping global merging.
14. **Summing local averages or distinct counts.** Mathematically wrong.
15. **Joining two sources merely because `P` matches.** Keys or serializers may differ.
16. **Async processing then checkpointing fetched offsets.** Skips uncommitted events on crash.
17. **Failing to fence zombie workers.** Old and new owners mutate state together.
18. **Using unbounded queues.** Raising `P` blows up heap.
19. **Raising `P` when the sink is saturated.** Only deepens backlogs and retention risk.
20. **Assigning event-time windows by post-repartition processing time.** Misplaces windows.
21. **Ignoring log retention as lag grows.** Loses replayability.
22. **Storing state by JVM hostname.** State fails to follow partitions on rebalance.
23. **Ignoring join/`flatMap` fan-out.** Output explodes far beyond input.
24. **Treating retry attempts as new partitions.** Double-counts contributions.
25. **Monitoring only average cluster CPU.** Masks skew and tail latency.
26. **Treating ideal speedups as performance guarantees.** Ignores contention and I/O.
27. **Calling a job exactly-once just because it checkpoints.** Requires end-to-end state/sink protocols.
28. **Treating parallelism and `P` as one knob.** They vary independently across stages.

## 28. Checklist for Selecting `P` and Parallelism

- [ ] Identified stages, task units, partition ownership, and splittable work.
- [ ] Measured `P_configured`, `P_active`, slots, and actually concurrent tasks.
- [ ] Located bottlenecks across source, transforms, shuffle, joins, state, and sink.
- [ ] Verified per-key ordering, versioning, dedup, and merge associativity.
- [ ] Partition keys include tenant/namespace with canonical encoding.
- [ ] Quantified cardinality, skew, hot keys, and tail latency.
- [ ] Distinguished single-partition ownership from concurrent async in-flight I/O.
- [ ] Evaluated parallelism separately for source/map/shuffle/join/reduce/sink.
- [ ] Chosen repartition, co-partition, broadcast, or external lookup for joins.
- [ ] Defined valid global merges for sum/count/average/distinct/windows.
- [ ] Measured high-`P` overhead: metadata, buffers, small files, and checkpoints.
- [ ] Batch uses manifests, stable IDs, and idempotent partial commits.
- [ ] Streaming checkpoints per partition, never advancing past safe frontiers.
- [ ] Windows enforce event time, watermarks, allowed lateness, and proper state retention.
- [ ] Migration plan exists when changing `P`: partitioner version, state, cutover, and rollback.
- [ ] Rebalancing restores state and fences zombie owners.
- [ ] Enforced bounded queues, backpressure, and retention monitoring when sinks lag.
- [ ] Tracked active partitions, busy slots, skew, lag, and committed throughput.
- [ ] Tested retries, crashes, duplicates, hot keys, state conflicts, and empty inputs.
- [ ] Reconciled distributed outputs against a sequential reference on the same snapshot.
- [ ] Never claimed higher `P` is better without benchmarking bottlenecks and accuracy.

**Key Takeaway:** Partition count creates **work-divisible data slices**, whereas real parallelism depends on active-data tasks, execution slots, scheduling, skew, state, and per-stage bottlenecks. In a **single-owner-per-partition** stage, concurrency is typically bounded by `min(active partitions, available slots)`, though throughput cannot be read directly from that formula alone. In **DATA_PROCESSING**, proper scaling balances **partition granularity, per-key ordering, shuffle/join/aggregation semantics, backpressure, and checkpoint/sink commits** to preserve exact results across batch, streaming, rebalances, and worker scaling.

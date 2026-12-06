# Partitioning Data by Key, Range, or Other Distribution Strategies

## 1. Why Distribute Data in Distributed Processing?

In the **DATA_PROCESSING** module, data pipelines typically read from files, collections, queries, or event streams, then normalize, filter, transform, deduplicate, join, group, and aggregate using Java Collections, the Stream API, or a distributed batch/streaming engine. A single machine may not have enough CPU, RAM, I/O, or completion-time budget to process the entire source. **Data partitioning** splits a record set into subsets so multiple workers can process them independently or cooperatively.

However, partitioning is not merely dividing record counts evenly. You must preserve **business semantics**:

- If you need total orders by `customerId`, records for the same customer must be **merged accurately**, even across different workers.
- If you need the latest revision of an `orderId`, per-key ordering and state must be protected.
- If you need to process a date range or produce globally sorted files, **range partitioning** can help.
- If you only run an independent per-record transform, **round-robin or load-based distribution** may suffice.
- If one key accounts for 70% of traffic, hashing by key will not automatically balance load regardless of how large the partition count is.

A good partitioning decision must simultaneously address **correctness**, **resources**, **scalability**, **recoverability**, and **data movement cost** (*shuffle*).

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish **logical partition**, **source partition**, **task/worker**, **node**, and **output partition**.
2. Compare **hash/key partitioning**, **range partitioning**, **round-robin**, **random**, **broadcast**, **custom**, and **consistent/rendezvous hashing**.
3. Choose keys suited to grouping, joining, dedup, ordering, CDC, and event-time windows.
4. Design partitioning without losing or duplicating records; know when to **repartition/shuffle**.
5. Understand the impact of skew, hot keys, hot partitions, and changing partition counts at runtime.
6. Write Java 17 examples using `List`, `Map`, `Collectors.groupingBy`, versioned hash functions, and explicit time boundaries.
7. Design partial aggregates, partition-local state, checkpoints, idempotency, and resharding.
8. Measure and test data distribution across batch, streaming, and multi-node clusters.

## 2. Partitioning Has Multiple Levels That Should Not Be Mixed

| Concept | Definition | Example |
| --- | --- | --- |
| **Source partition** | Authoritative segment of the data source | Kafka topic partition 0; file split 10 |
| **Logical processing partition** | Set of records assigned by a distribution function in a stage | `partition(customerId) = 3` |
| **Task** | A unit of work processing one or more partitions | Task processing partitions 3 and 7 |
| **Worker/executor** | Process/thread/container executing tasks | Worker-2 receives task for partition 3 |
| **Physical node** | Host machine/VM/pod providing resources | Node A runs two workers |
| **Output partition** | Result slice written under an output contract | File `date=2026-11-29/part-0003` |
| **Key group / shard** | Logical group of keys movable as a single unit | Shard 11 assigned to worker B |
| **Partition plan version** | Version of the partitioning function and mapping | `hash-v1/P=8` |

A `workerId` is not an immutable record ID. A task may move from worker A to worker B after a rebalance, yet **record keys and identities** must not change. Likewise, a Kafka input partition is not necessarily the partition of a group-by stage or an output file partition.

### 2.1. Questions to Answer Before Partitioning

- Which records must sit under the same key as other records to keep an operation accurate?
- Which ordering must be preserved: source order, per-key order, or global order?
- Are range queries, date filtering, or ordered sorting required?
- How are key count, record size, and per-key processing cost distributed?
- How large is the data, and what is each worker's memory/network ceiling?
- Will workers or partitions be added/removed in the future?
- Can keys/schemas/hashes/normalization change across code versions?
- On retry/resume, can the exact mapping and checkpoints be reproduced?
- Does any operation require an **all-to-all shuffle** or dimension broadcast?

**Key point:** "Distributing work evenly" does not automatically guarantee "correct aggregation." A strategy may balance record counts while breaking co-location for the same key.

## 3. Correctness Invariants

Assume a finite source set of valid *occurrences* and a partition assignment function `p(record)` mapping to a single target partition.

### 3.1. Full Coverage Without Unintended Overlap

If this is a **one-to-one** partitioning:

\[
N_{\text{input occurrences}}
=\sum_{i=0}^{P-1}N_{\text{partition }i}.
\]

Each occurrence must go to **exactly one** partition, neither landing in two partitions nor disappearing. On replay, **attempt** metrics may rise; apply this invariant to the logical occurrence set of the same snapshot/epoch rather than counting every attempt as new data.

Intentional exceptions exist:

- **Broadcast:** each reference record is copied to multiple workers; output copy count exceeds input.
- **Hopping windows:** one event can participate in multiple windows.
- **One-to-many joins or flatMap:** one input can yield multiple outputs.
- **Replication for fault tolerance:** creates multiple physical copies that must not be treated as multiple business events.

Exceptions must define their own invariants rather than forcing a one-to-one formula.

### 3.2. Same Key When Operations Require Locality

With hash partitioning by `customerId`:

\[
key(a)=key(b)\Rightarrow partition(a)=partition(b)
\]

holds **only when** using the same key normalization, same hash version, same `P`, and same partition plan. This sends all records for a key **within the defined input scope** to the same partition.

Yet this is not required for every operation. A sum can split the same key into multiple **partial aggregates** and merge accurately, whereas order-dependent or unique-constraint operations need additional control mechanisms.

### 3.3. A Single Partition Does Not Guarantee Global Ordering

If a source provides `offset` ordering within one Kafka partition, keeping the same key on one task can aid source ordering, yet:

- Multiple source partitions may contain the same business key.
- Parallel workers or async requests may finish out of arrival order.
- Business timestamps (`eventTime`) do not equal offset or processing time.
- Rebalancing may hand the task to another owner; fencing/checkpoints are needed.

Never infer "same worker" means "global order." When order-sensitive, explicitly specify **source vs. revision order**, output write contracts, and replayability.

## 4. Comparing Partitioning Strategies

| Strategy | Rule | Pros | Cons / Caveats |
| --- | --- | --- | --- |
| **Hash by key** | `floorMod(hash(key), P)` | Same key hits same partition; usually fairly uniform for diverse keys | Skew/hot keys; changing P remaps many keys |
| **Range** | Boundaries `[lower,upper)` | Useful for range scans, sorting, partition pruning | Hot ranges; needs quantile estimates and stable bounds |
| **Round-robin** | Cycling 0,1,...,`P-1` | Balances **record count** when per-record cost is uniform | Same key spans partitions; loses local ordering/dedup |
| **Random** | Random destination choice | Simple, breaks key-based concentration | Hard to reproduce on retry; no key locality |
| **Least-loaded/adaptive** | Pick worker based on load | Can reduce dynamic imbalance | Easily breaks key locality; needs feedback and versioning |
| **Consistent hash** | Map keys and virtual nodes on a hash ring | Reduces keys moved when adding/removing nodes vs. modulo in some models | Requires aligned hash ring/weights/version; virtual-node skew |
| **Rendezvous hashing** | Pick node with highest score for key | Clean expression of placement and membership changes | Evaluates score across nodes; needs aligned hash/version/membership |
| **Composite key** | Hash `(tenantId,orderId)` | Reflects multi-field semantics | Serialization/canonicalization must prevent string-concatenation collisions |
| **Custom domain routing** | By region, date, data type, SLA | Optimizes locality, compliance, or cost | Skew, complexity, needs fallback |
| **Broadcast dimension** | Copy reference table to many workers | Avoids shuffling large facts when dimension is small | Consumes RAM; needs snapshot/versioning and consistency |
| **Hybrid hash + range** | Split by day, then hash by key inside | Day pruning plus key-level parallelism | Needs two levels of ownership, plan, and checkpoints |

No strategy is optimal for every goal. A workload may use **range for storage** and **hash for group-by processing**; the two partitioning levels need not match.

## 5. Key-Based Partitioning: Hash Partitioning

A common distribution function:

\[
partition(k)=\operatorname{floorMod}(H(k),P),
\]

where:

- `k`: canonicalized logical key.
- `H`: versioned hash algorithm returning an integer.
- `P > 0`: number of logical partitions.
- `floorMod`: non-negative modulo even when the hash is negative.

### 5.1. When to Use?

Key-hash partitioning fits:

- `groupingBy(customerId)`, sum/count by customer.
- Dedup or latest state by `eventId/orderId`.
- Joining two large sources on the same key when sharing a partition plan.
- Keyed windows `(customerId, windowStart)` when aggregating state per customer.
- Some CDC workloads requiring an entity's state on one owner.

However, **picking the wrong key** breaks locality. For example, order updates must apply by `orderId`; using `customerId` can create huge hot keys, while using `eventId` scatters events of the same order across partitions so per-order state cannot be collected.

### 5.2. Choosing Business Keys Is Not Cosmetic

| Need | Suggested Key | Notes |
| --- | --- | --- |
| Customer total revenue | `(customerId,currency)` or `customerId` depending on state scope | Preserve currency and key normalization |
| Latest order revision | `orderId` | Enforce ordering/version guards |
| Event dedup | `(sourceSystem,eventId)` | Not necessarily the same as orderId |
| User sessionization | `userId` | Needs state, session gap, and late data handling |
| Payment–order join | `orderId` | Both sides use the same canonical key |
| Warehouse report | `warehouseId` | Watch out if one warehouse dominates traffic |
| Window + group aggregation | `(groupKey,windowKey)` if distributing per window | Crossing windows requires a grouping contract |

If you must update **state spanning multiple windows per customer**, partitioning by `(customerId,windowStart)` splits the customer's state. If computing independent windows only, it may be a good optimization. Always start from *state ownership*.

### 5.3. Uniform Across Keys Does Not Mean Uniform Traffic

A good hash spreads **many independent keys** fairly evenly. If 1 customer generates 70% of records, all 70% still route to **one partition** to preserve key locality. Another hash or a larger P will not cure hot keys without changing the compute model (such as mergeable partial aggregates).

### 5.4. Never Rely on Unstable or Cross-Language-Inconsistent Hashes

A hash specification must define:

- How keys serialize to bytes: UTF-8, delimiters/length prefixes, field ordering.
- Unicode normalization, trimming, case folding, and null handling.
- Hash algorithm + seed + version.
- Integer signedness/overflow, modulo or mapping.
- Partition count `P`, membership/ownership version.
- Permitted variation across runtimes/languages.

Never use a custom class's `Object.hashCode()` as a durable partitioning key across JVMs if implementations can change. Java's `String.hashCode()` has a deterministic formula, yet it **is not automatically a shared standard** with Python, Go, or Kafka partitioners; agree on a concrete function.

## 6. Interval-Based Partitioning: Range Partitioning

Given a strictly sorted set of boundaries:

~~~text
bounds = [2026-11-29T17:00:00Z,
          2026-11-30T17:00:00Z]

p0: eventTime < bound[0]
p1: bound[0] <= eventTime < bound[1]
p2: eventTime >= bound[1]
~~~

Keeping a **lower-inclusive, upper-exclusive** convention ensures boundary records belong to **one** partition. For instance, 17:00Z on Nov 29 corresponds to 00:00 on Nov 30 in Vietnam; this is merely an `Instant` range example and does not automatically equal `businessDate` if another cutoff applies.

### 6.1. Benefits of Range Partitioning

- **Partition pruning:** range queries read only relevant partitions.
- **Partial sort:** each partition holds a contiguous range of the sort field; if **each partition is sorted** and ranges do not overlap, concatenating in range order yields globally sorted output.
- **Time-based backfill:** easy to target days/months needing recomputation.
- **Range scans/retention:** storage and period-based deletion are simpler.
- **I/O optimization:** read geographic/numeric ID ranges aligned with storage layout.

Range partitioning governs **membership** only; it does not sort elements inside each partition. Two partitions with valid boundaries but unordered internal rows do not produce a globally sorted list when concatenated.

### 6.2. Boundaries Must Come from the Source Contract

With numeric keys and intervals:

~~~text
p0: id < 1000
p1: 1000 <= id < 2000
p2: id >= 2000
~~~

Record `id=1000` belongs to p1. If two tasks both use `<= 1000`, boundary records can **duplicate**. If one uses `<1000` and the other `>1000`, records can be **dropped**.

Store versioned `bounds`, validate **strict monotonicity**, guard against undefined null/NaN values, and define policies for out-of-range or oversized records.

### 6.3. Range Skew and Uneven Data

If 90% of transactions fall in today and 10% in last month, equal **time widths** do not equalize record counts. You can:

- Use histograms/quantiles to pick boundaries balanced by record count, bytes, or cost.
- Subdivide hot ranges into subranges or add hash buckets.
- Separate range storage from hash processing, shuffling when needed.
- Track actual processing cost rather than record counts alone.

Data-driven quantile partitioning may shift bounds across runs; maintain a **plan version** for safe retry/resume and output reading.

## 7. Round-Robin, Random, and Load-Based Distribution

### 7.1. Round-Robin

~~~text
P = 3
input:  a b c d e f g h
part:   0 1 2 0 1 2 0 1
~~~

Round-robin balances **record count** fairly evenly given one ordered input stream and a single counter. However, if each worker keeps its own counter, if the source is read in a different order, or if multiple independent producers exist, records can route differently across retries.

**Good for:** per-record stateless parse/validate/normalize when key locality is unnecessary. **Unsuitable directly for:** cross-record dedup, keyed joins, or per-order state updates without a subsequent repartition step.

### 7.2. Random Distribution

Random partition choice avoids source-order dependence in some workloads, yet is hard to reproduce on replay. If seeded deterministically from **event identity + plan version**, distribution becomes deterministic (a form of hashing) rather than changing each attempt.

Never rely on `Random.nextInt(P)` seeded by current wall time to assign owners for recoverable state, as restarts will scramble the mapping.

### 7.3. Least-Loaded / Adaptive Routing

A router can send new records to whichever worker has the fewest tasks or lowest CPU. This helps **stateless tasks**, yet if two events for the same customer reach two different workers keeping separate aggregates, results will be wrong without a merge step.

Watch out for **stale feedback** and "herd behavior": many routers see node A lightly loaded and simultaneously flood A. Coordinate in-flight caps, capacity feedback, retries, and circuit breakers.

## 8. Java 17: Three Runnable Partitioning Strategies

The example below uses `List`, `Map`, `Stream API`, `Instant`, and `BigDecimal`. Its goal is to demonstrate **consistent mapping rules within one partition plan**, not to simulate a full cluster or guarantee checkpoints.

Contract:

- `customerId` is canonicalized (trimmed and non-blank); the example uses simple ASCII strings.
- **FNV-1a 32-bit over UTF-8** is an illustrative named/versioned convention; it does not automatically match Kafka/Spark/Flink partitioners.
- `Math.floorMod` keeps partition IDs non-negative even for negative hashes.
- Range boundaries are strictly increasing with `[start,end)` half-open intervals.
- Round-robin uses position in an **already-ordered** input list, without promising stability across workers or differently ordered reads.
- Amounts are in USD to focus on partitioning; `BigDecimal` is used instead of `double` for money.

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class PartitionStrategiesExample {

    record Payment(
        String eventId,
        String customerId,
        Instant occurredAt,
        BigDecimal amount
    ) {}

    static String canonicalKey(Payment p) {
        Objects.requireNonNull(p, "payment");
        if (p.customerId() == null) {
            throw new IllegalArgumentException("Null customerId");
        }
        String key = p.customerId().trim();
        if (key.isEmpty()) {
            throw new IllegalArgumentException("Empty customerId");
        }
        return key;
    }

    // Illustrative FNV-1a 32-bit; Java int overflow
    // is well-defined under 32-bit integer arithmetic.
    static int fnv1a32(String value) {
        int hash = 0x811c9dc5;
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            hash ^= (b & 0xff);
            hash *= 0x01000193;
        }
        return hash;
    }

    static int byKey(Payment p, int partitions) {
        if (partitions <= 0) {
            throw new IllegalArgumentException("partitions > 0");
        }
        return Math.floorMod(
            fnv1a32(canonicalKey(p)), partitions);
    }

    // Strictly increasing bounds. Each bound starts
    // a new partition; records right on a bound belong to the next one.
    static int byRange(Instant timestamp, List<Instant> bounds) {
        Objects.requireNonNull(timestamp, "timestamp");
        Objects.requireNonNull(bounds, "bounds");
        for (int i = 0; i < bounds.size(); i++) {
            Instant bound = Objects.requireNonNull(
                bounds.get(i), "range bound");
            if (i > 0 && !bound.isAfter(bounds.get(i - 1))) {
                throw new IllegalArgumentException(
                    "Bounds must be strictly increasing");
            }
        }
        int index = 0;
        while (index < bounds.size()
                && !timestamp.isBefore(bounds.get(index))) {
            index++;
        }
        return index;
    }

    static <T> Map<Integer, List<T>> partition(
            List<T> input,
            java.util.function.ToIntFunction<T> router) {
        return input.stream().collect(Collectors.groupingBy(
            router::applyAsInt,
            TreeMap::new,
            Collectors.toList()
        ));
    }

    public static void main(String[] args) {
        List<Payment> rows = List.of(
            new Payment("e1", "A",
                Instant.parse("2026-11-29T16:59:59Z"),
                new BigDecimal("10.00")),
            new Payment("e2", "A",
                Instant.parse("2026-11-29T17:00:00Z"),
                new BigDecimal("5.00")),
            new Payment("e3", "B",
                Instant.parse("2026-11-30T16:59:59Z"),
                new BigDecimal("7.50")),
            new Payment("e4", "C",
                Instant.parse("2026-11-30T17:00:00Z"),
                new BigDecimal("3.00")),
            new Payment("e5", "A",
                Instant.parse("2026-11-30T17:00:01Z"),
                new BigDecimal("2.50"))
        );

        Map<Integer, List<Payment>> keyPartitions =
            partition(rows, p -> byKey(p, 3));

        // Same canonical customerId A maps to the same partition.
        int pA = byKey(rows.get(0), 3);
        if (byKey(rows.get(1), 3) != pA
                || byKey(rows.get(4), 3) != pA) {
            throw new AssertionError("Key locality broken");
        }
        System.out.println(keyPartitions.keySet());
        System.out.println("A partition: " + pA);

        List<Instant> bounds = List.of(
            Instant.parse("2026-11-29T17:00:00Z"),
            Instant.parse("2026-11-30T17:00:00Z")
        );
        Map<Integer, List<Payment>> ranges =
            partition(rows, p -> byRange(p.occurredAt(), bounds));
        System.out.println(
            ranges.entrySet().stream()
                .map(e -> e.getKey() + ":" + e.getValue().size())
                .toList()
        );
        // [0:1, 1:2, 2:2]

        int count = 3;
        Map<Integer, List<Payment>> roundRobin =
            IntStream.range(0, rows.size()).boxed()
                .collect(Collectors.groupingBy(
                    i -> Math.floorMod(i, count),
                    TreeMap::new,
                    Collectors.mapping(rows::get,
                        Collectors.toList())
                ));
        System.out.println(
            roundRobin.entrySet().stream()
                .map(e -> e.getKey() + ":" + e.getValue().size())
                .toList()
        );
        // [0:2, 1:2, 2:1]
    }
}
~~~

### 8.1. What the Code Proves and Does Not Prove

The example shows:

1. Key `A` hashes consistently to the same partition while **key and plan remain unchanged**.
2. Range partitioning splits along immutable boundaries: e2 right at 17:00 falls into the next partition.
3. Round-robin balances record count when the input is already an ordered list.
4. `Collectors.groupingBy` builds per-partition lists in RAM—**only sensible for small demo datasets**, not an architecture for unbounded sources.

The example has **no** source checkpoints, network shuffle, real distribution, durable state, or idempotent sinks. For production, use bounded sequential reads/writes, batch/queue controls, and recovery protocols.

### 8.2. Hash Consistency and Unicode

Even though FNV-1a uses stable UTF-8, two visually identical strings can have different Unicode forms, such as precomposed accented characters vs. base + combining marks. If `customerId` is user-supplied text, you may need `Normalizer.normalize(key, Form.NFC)` and a domain case-folding policy. Do not blindly lowercase case-sensitive identifiers if the source defines `AbC` and `abc` as two distinct customers.

For Java/Go/Python services to compute identical partitions, share a **serialization/hash/test-vector contract**. Never assume the name "FNV" alone suffices without aligning signedness, encoding, seed, and modulo.

### 8.3. Composite Keys Must Serialize Unambiguously

Never concatenate carelessly:

~~~text
tenant="AB", order="C" -> "ABC"
tenant="A",  order="BC" -> "ABC"   // encoding collision
~~~

Use length prefixes or a canonical byte format:

~~~text
len(tenant) || UTF8(tenant) || len(order) || UTF8(order)
~~~

Hash collisions can occur in any hash algorithm, yet a **hash collision** only places two different keys in the same partition; it **must never** cause two different keys to be treated as **the same business key** in state. Dedup/grouping code must compare actual keys, not just 32-bit hashes.

## 9. Hash Partitioning: Skew, Hot Keys, and Balance Limits

Suppose 1 million events distribute by `customerId` as follows:

| Customer | Events | Share |
| --- | ---: | ---: |
| A | 700,000 | 70% |
| B | 120,000 | 12% |
| C | 80,000 | 8% |
| Remaining customers | 100,000 | 10% |
| **Total** | **1,000,000** | **100%** |

If partitioned by `customerId` and all of A must run sequentially, **one partition always receives at least 70%** of traffic. Increasing P from 4 to 32 does not scatter A's events across 32 places. Other partitions may sit idle while A is overloaded.

### 9.1. Distinguishing Skew Types

- **Key frequency skew:** one key appears far too often.
- **Size skew:** record counts are similar, yet one partition holds much larger payloads.
- **Compute skew:** some records or keys are more expensive to process.
- **State skew:** one group holds unusually large state despite moderate input rate.
- **Temporal skew:** hot ranges/windows shift by hour or season.
- **Join skew:** one join key has huge fan-out, exploding output.
- **Partitioning skew:** routing function or range bounds funnel many keys to one target.

Do not count `records_per_partition` alone and declare balance; measure bytes, CPU, task duration, state bytes, spill, and network shuffle.

### 9.2. Conditional Hot-Key Salting

If the computation is **SUM/COUNT** splittable into partial aggregates:

1. First deduplicate by event identity over the required scope.
2. For hot customer A, create subkeys `(customerId, saltBucket)`.
3. Distribute subkeys across multiple partitions.
4. Compute partial sum/count per subkey.
5. Merge partials by `customerId` with exact, idempotent addition.

A salt can be computed **deterministically from `eventId`** so replays of the same event hit the same subkey:

\[
salt=\operatorname{floorMod}(H(eventId),S).
\]

Yet salting **does not automatically deduplicate across buckets** if the producer emits two logical duplicates with different `eventId`s. For order-dependent operations or non-mergeable state, never salt blindly and assume correctness.

### 9.3. When Salting Is Unsuitable

- Latest revision requiring strict per-`orderId` ordering needs a version-guarded merge; blind salting breaks state ownership.
- Sessionization with adjacent events may require full session state and late merges.
- A transaction requiring per-customer atomicity cannot be split arbitrarily without a protocol.
- Exact median/percentiles cannot be merged by averaging partial medians.

Prove that the operation is **associative** and partials merge accurately. For `AVG`, retain `(sum,count)` instead of averaging bucket averages of different sizes.

## 10. Consistent Hashing, Rendezvous Hashing, and Changing Worker Counts

Modulo `P` hashing is simple, yet changing P remaps many keys. In stateful pipelines, remapping triggers large **state migration** and risks duplicate or lost processing if two workers concurrently handle the same key.

### 10.1. Consistent Hashing

Consistent hashing maps both keys and nodes/virtual nodes onto a shared hash space, selecting a node via ring rules. When adding/removing nodes, many keys **can retain their old owner** rather than remapping wholesale as modulo does in some setups.

You must still define:

- Hash algorithm, ring construction, and `virtualNodesPerWorker`.
- Membership version and node weights.
- Rebalancing mechanics to preserve order/state.
- Rules for node failures, self-recovery, or mixed-version rollouts.
- Behavior when two coordinators observe different memberships.

The ring tells you **where to route**; it does not migrate state, create transactions, or guarantee exactly-once.

### 10.2. Rendezvous (Highest-Random-Weight) Hashing

Given a set of workers with stable identities:

\[
owner(key)=\arg\max_{node\in Nodes} H(key,node).
\]

Adding a new node primarily attracts keys whose score beats the old node; remaining keys stay put. All participants must share the exact hash and node list. Weighted rendezvous variants need explicit weight formulas to avoid capacity skew.

Never use a node's ephemeral process ID as a durable shard identifier; restarts change IDs and cause mapping thrash.

### 10.3. Decoupling Logical Shards from Physical Workers

A more stable architecture can use:

~~~text
event/customer key
  -> stable logical shard (0..1023)
      -> current owner worker (A/B/C/D)
~~~

When workers scale from 4 to 8, you can **update the shard→worker mapping** without changing key→logical shard. State must still transfer/hand off safely, yet the event partition plan stays intact.

This works well with many key groups, though logical shard count and hash version must still be fixed and recorded in the contract to restore checkpoints.

## 11. Repartition and Shuffle in Pipelines

**Repartition** changes the distribution between two stages; **shuffle** is the cost of exchanging data across workers/partitions to realize the new distribution. Not every `map/filter` requires a shuffle.

~~~mermaid
flowchart LR
    A["Source partitions"] --> B["Parse / normalize"]
    B --> C["Keyed repartition by customerId"]
    C --> D["Group + aggregate local state"]
    D --> E["Partial/final output"]
    F["Order source"] --> G["Repartition by orderId"]
    G --> H["Join/lookup stage"]
    C -.->|"network shuffle when plan changes"| D
~~~

### 11.1. Narrow vs. Wide Dependencies

- **Narrow/local:** `map`, `filter`, and many independent per-record ops can stay within the current partition.
- **Wide/shuffle:** `groupByKey`, some `reduceByKey` ops, `distinct`, large joins, and global sort may require bringing related keys together.

Actual shuffling depends on the framework, input partitioner, optimizer, broadcast thresholds, and intermediate storage. Never claim "every join shuffles both sides" or "every reduce transfers all raw records."

### 11.2. Reducing Shuffle Data via Partial Aggregates

When the operation is mergeable:

~~~text
Worker 1: A -> sum 10.00, count 1
Worker 2: A -> sum 15.00, count 2
Worker 3: B -> sum  7.50, count 1

Shuffle only partials
  A -> sum 25.00, count 3
  B -> sum  7.50, count 1
~~~

Sending partial aggregates instead of raw events cuts network load when keys repeat frequently. However, you need **proper data types** and **partial idempotency**. If a worker retries and the same partial merges twice, totals double.

### 11.3. Costs to Consider

- Network bytes and serialization/deserialization CPU.
- Disk spill and merge-sort when buffers exceed RAM.
- Small tasks, scheduling overhead, and manifests.
- Certain partitions growing much larger than the rest.
- File/object storage data locality and network zones.
- Cost of reading reference dimensions if broadcast.
- Post-repartition checkpoints/snapshots and recovery time.

If increasing partitions improves balance at the cost of creating hundreds of thousands of tiny files, network requests and scheduling overhead may outweigh the gains. Tune and measure per workload.

## 12. Distributed Joins: Co-Partition, Shuffle, and Broadcast

Joins highlight the difference between **load balance** and **putting related data together**. Suppose two sources:

~~~text
Payments: (paymentId, orderId, amount)
Orders:   (orderId, customerId, status)
~~~

To join on `orderId`, both sides must **meet on the same key**, not merely share the same worker count.

### 12.1. Co-Partitioned Join

If both sources are partitioned by `orderId` using the same canonical key, hash algorithm, partition count, and partition plan version, each task can join within its corresponding partition:

~~~text
payment(order-17) -> partition 2
order(order-17)   -> partition 2
~~~

Matching `P=8` alone **is not enough** to infer co-partitioning: if one uses Java `String.hashCode` and the other FNV-1a, the same key can hit different partitions. If incompatible, repartition one or both sides or pick another join strategy.

### 12.2. Shuffle Join

If source A is partitioned by `customerId` and source B by `orderId`:

~~~text
Payments by customerId --\
                           -> repartition by orderId -> join
Orders by orderId --------/
~~~

Repartitioning incurs network shuffle, serialization, spill, and checkpoint costs. You can filter unneeded rows before shuffling or project away unused columns **when join semantics remain unchanged**. Do not push filters carelessly across outer joins: filter placement can alter null/unmatched rows.

### 12.3. Broadcast Join

When a dimension is small and immutable within a snapshot, you can broadcast the `Orders` lookup table to workers processing Payments. This avoids shuffling the large fact table, yet each worker holds a copy in RAM and must manage `dimensionSnapshotId`, update consistency, and invalidation.

Never broadcast unboundedly large dimensions or live-mutating reference tables without snapshots/versions. For effective-time joins, partitioning only decides where data sits; you still must pick the right version with `validFrom <= eventTime < validTo`.

### 12.4. Join Skew

A join key with extreme fan-out can cause **output explosion**. For instance, an `orderId` matching 100,000 rows on one side and 2,000 rows on the other yields 200 million combinations in a true many-to-many join. Hashing by key does not eliminate this cost.

Monitor `join_matches_per_key`, output bytes, and fan-out correctness; never use dedup to mask valid many-to-many results.

## 13. Dedup, Grouping, and State Ownership

### 13.1. Dedup by Event Identity

If each event must be counted once, the authoritative key may be `(sourceSystem,eventId)`. Partitioning by `customerId` does not guarantee all copies of the same `eventId` meet, especially with conflicting payloads or modified `customerId`s.

A pipeline may need:

~~~text
source
 -> repartition by (sourceSystem,eventId)
 -> dedup + conflict handling
 -> repartition by orderId
 -> apply latest order state / join
 -> repartition by (customerId,currency)
 -> aggregate
~~~

Each shuffle has a cost, yet enforces a **different invariant**. If the source already guarantees unique constraints/durable dedup at the same scope, a second global dedup step may be unnecessary; prove the contract first.

### 13.2. Local Grouping Is Not Global Grouping

~~~java
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.counting()));
~~~

This snippet assumes `payments` is finite and `Payment` exposes `customerId()`. In distributed pipelines, per-worker `groupingBy` produces only **partials** for records that worker saw. If the same customer spans multiple partitions, merge partials properly or repartition so one owner gets the full key.

### 13.3. Mergeable vs. Non-Mergeable Operations

- **SUM:** merge partial sums; use `BigDecimal` for financial amounts.
- **COUNT:** merge counts; check overflow where appropriate.
- **AVG:** merge `(sum,count)` and divide at the end; never average batch averages.
- **MIN/MAX:** merge extrema using full comparators and tie-breakers.
- **DISTINCT COUNT:** never sum partial counts when partitions can share elements.
- **Exact MEDIAN:** never take the median of partial medians.
- **FIRST/LAST:** needs defined event order or revisions, not worker completion order.
- **SESSION:** may require merge/retract when sessions span windows or late events bridge gaps.

### 13.4. Key-Group State

A streaming engine may store:

~~~text
key: (customerId, windowStart, currency)
value: {sum, count, dedup metadata, revision}
~~~

State belongs to a logical shard and can move across workers on rebalance. Kafka **source offsets** do not necessarily map 1:1 to key-groups after a shuffle. Checkpoints must capture source progress, state snapshots/timers, and output commits per engine semantics.

## 14. Java 17: Hot-Key Salting and Partial Aggregation

A hot customer with 70% of traffic can still be split into multiple **partial sums** if the operation permits merging. The standalone Java 17 example below deduplicates `eventId` before computing salts, then merges `(sum,count)` by `customerId`. It illustrates logic only and does not implement a real cluster or checkpoints.

~~~java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class SaltedAggregateExample {

    record Payment(
        String eventId, String customerId, BigDecimal amount
    ) {}

    record SaltedKey(String customerId, int salt) {}

    record Summary(long count, BigDecimal total) {
        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total()));
        }
    }

    static int fnv1a32(String value) {
        int hash = 0x811c9dc5;
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            hash ^= (b & 0xff);
            hash *= 0x01000193;
        }
        return hash;
    }

    static int saltFor(String eventId, int buckets) {
        if (buckets <= 0) {
            throw new IllegalArgumentException("buckets > 0");
        }
        return Math.floorMod(fnv1a32(eventId), buckets);
    }

    static Map<String, Summary> aggregate(
            List<Payment> rows, int buckets) {

        Map<String, Payment> seen = new HashMap<>();
        Map<SaltedKey, Summary> partials = new HashMap<>();

        for (Payment p : rows) {
            Objects.requireNonNull(p, "payment");
            if (p.eventId() == null || p.eventId().isBlank()
                    || p.customerId() == null
                    || p.customerId().isBlank()
                    || p.amount() == null
                    || p.amount().scale() != 2
                    || p.amount().signum() < 0) {
                throw new IllegalArgumentException("Invalid payment");
            }

            Payment old = seen.putIfAbsent(p.eventId(), p);
            if (old != null) {
                if (!old.equals(p)) {
                    throw new IllegalStateException(
                        "Same eventId, conflicting payload");
                }
                continue;
            }

            SaltedKey key = new SaltedKey(
                p.customerId(), saltFor(p.eventId(), buckets));
            partials.merge(
                key, new Summary(1L, p.amount()), Summary::merge);
        }

        Map<String, Summary> merged = new HashMap<>();
        for (Map.Entry<SaltedKey, Summary> e :
                partials.entrySet()) {
            merged.merge(
                e.getKey().customerId(),
                e.getValue(),
                Summary::merge);
        }
        return Map.copyOf(merged);
    }

    public static void main(String[] args) {
        List<Payment> rows = List.of(
            new Payment("e1", "A",
                new BigDecimal("10.00")),
            new Payment("e2", "A",
                new BigDecimal("5.00")),
            new Payment("e2", "A",
                new BigDecimal("5.00")), // duplicate
            new Payment("e3", "A",
                new BigDecimal("7.50")),
            new Payment("e4", "B",
                new BigDecimal("3.00"))
        );

        Map<String, Summary> output = aggregate(rows, 4);
        System.out.println(output.get("A"));
        // Summary[count=3, total=22.50]
        System.out.println(output.get("B"));
        // Summary[count=1, total=3.00]

        if (!output.equals(aggregate(rows, 8))) {
            throw new AssertionError("Totals differ by salt count");
        }
    }
}
~~~

### 14.1. Conditions for Valid Salting

- Event-level dedup must hold **across all salt buckets**, not just within each bucket.
- `saltFor(eventId,buckets)` is deterministic so replays of an event keep the same salt under the same plan.
- Subkeys must actually spread across physical workers; if all salts land on one partition, load is not reduced.
- Partial outputs need IDs/versions and idempotent merges so retrying a partial does not double-add.
- `BigDecimal` supports exact decimal addition; with `double`, addition order can affect rounding error.
- The demo keeps `Map<eventId,Payment>` in RAM; production must use a proper dedup state/TTL or unique store.

If the operation requires **per-customer revision ordering**, session state, or atomic transactions, never salt without a proven state/ordering reconciliation mechanism.

### 14.2. Changing Salt Bucket Count

The program's output remains unchanged when switching 4 → 8 buckets, yet the **event→partial owner** mapping changes. In production, plan changes may force state migration and checkpoint updates; invariant sums in the demo do not prove live migration is automatically safe.

## 15. Distributed Batch: File Splits, SQL Ranges, and Snapshots

Batch inputs are finite and can typically build a work-splitting manifest upfront:

~~~text
runId: daily-payment-run-42
inputSnapshotId: payments-s42
partitionPlanVersion: range-v1
parts:
  p0: file-A.csv, [byte0, byte1048576)
  p1: file-A.csv, [byte1048576, byte2097152)
  p2: file-B.csv, [byte0, byte524288)
~~~

This illustrates byte ranges. **Do not split CSVs arbitrarily by byte offset** if records contain quoted newlines or multi-byte UTF-8, as it can slice records mid-row. You need record-resyncing parsers or manifests pointing strictly to verified boundaries. For non-splittable compression formats, check codec and metadata.

### 15.1. SQL Range Partitioning

~~~sql
-- p0, p1, p2 split by numeric key, upper bound exclusive.
SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id < 1000
ORDER BY id;

SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id >= 1000 AND id < 2000
ORDER BY id;

SELECT id, customer_id, amount
FROM payments_snapshot
WHERE id >= 2000
ORDER BY id;
~~~

`id=1000` appears only in p1. If `id` is nullable, these predicates omit null rows—define an explicit branch/policy. `ORDER BY id` yields deterministic ordering if IDs are unique. If the source table mutates concurrently, **snapshot isolation/export/manifest** is also required so all three queries read the same contracted dataset.

### 15.2. Splitting by Bytes vs. Processing Cost

Two partitions with 100,000 rows may differ vastly in runtime if one holds huge JSON, fan-out joins, slow API calls, or hot keys. Measure `partition_bytes`, `task_duration`, `spill`, `cpu`, and `output_fanout`, not just `rowCount`.

### 15.3. Retrying a Partition Within the Same Run

~~~text
run-42:
  p0 -> part-0 committed
  p1 -> attempt-1 timeout, attempt-2 committed
  p2 -> part-2 committed

Final output manifest:
  part-0, part-1-from-attempt-2, part-2
~~~

Never include outputs from **both attempts of p1** as two copies of the same logical partition. The manifest must verify snapshot, plan version, row counts, checksums, and commit markers. Failed attempt outputs are ignored or cleaned up per retention.

### 15.4. Too Few vs. Too Many Partitions

Too few partitions create large tasks that underutilize parallelism or overflow RAM. Too many create scheduling overhead, many small files, network channels, checkpoint metadata, and empty tasks. You can benchmark P as multiples of worker count without treating it as an absolute rule; some platforms fix logical key-groups for state recovery.

## 16. Distributed Streaming: Source Partitions and Keyed State

Streaming may require multiple distinct partitionings within the same pipeline:

~~~text
Kafka payment source partitions
    -> normalize / validate
    -> repartition by (sourceSystem,eventId) to dedup
    -> repartition by orderId to join/order state
    -> repartition by (customerId,currency) for revenue
    -> event-time windows / aggregate
    -> sink partitions / database
~~~

A Kafka source partition is **not automatically** the logical partition of every stage. Repartitioning incurs shuffle/network cost and changes state ownership.

### 16.1. Keys, Partitions, and Ordering in Kafka

- Kafka guarantees offset ordering **within one topic partition**, not globally across all partitions.
- Producers pick partitions by key using strategies dependent on client/config/version.
- Changing partition count can route **new** events of a key to a different partition than older data.
- If multiple source partitions contain the same business key, per-partition offsets do not establish global revision order.
- Event time differs from source offset and processing time: a record at a newer offset can still carry an older `eventTime`.

When increasing Kafka partitions, re-verify key routing, consumer rebalancing, per-key ordering, state locality, and checkpointing rather than merely changing a config number.

### 16.2. Stateful Operators and Checkpoints

Example keyed state:

~~~text
orderId = O17
latestRevision = 7
status = PAID
lastAppliedSourcePosition = (topic, partition, offset)
lastOutputVersion = 3
~~~

When a logical key-group moves from worker A to B, hand off **state snapshots, timer/window metadata, dedup state, source progress, and output versions** per framework contract. A processing key-group may receive post-shuffle events from multiple source partitions; never equate a key-group with one Kafka partition.

### 16.3. Windows, Late Events, and Backpressure

If you only need independent totals by `(customerId,windowStart,currency)`, you can partition by this group key. Sessionization or cross-window state, however, may require keeping all events for a customer on one owner or adding an accurate merge stage.

Watermarks reflect **event-time progress**, not record/partition counts. Slow/idle partitions and late events affect triggers, grace periods, and state TTL. When downstream slows, shuffle buffers and source lag rise; enforce bounded queues, in-flight limits, backpressure, and consistent checkpoints.

## 17. Resharding / Rebalancing: Changing Ownership Without Data Loss

Adding workers, changing partition counts, altering hashes, or splitting hot ranges changes the **key→owner mapping**. For stateful processing, this is a **state and write-authority handoff** problem, not just updating `floorMod`.

### 17.1. A Race Condition Scenario

~~~text
t0  Key A owned by worker-1, latestRevision=17
t1  Coordinator moves A to worker-2
t2  Worker-2 begins receiving revision=18
t3  Worker-1 has not stopped yet, still writes revision=19
t4  Worker-2 restores state only up to revision=17
~~~

If both workers are allowed to write, a stale update can overwrite a newer one even when every hash calculation is right. Fencing/owner generations and version guards are required.

### 17.2. Illustrative Handoff Procedure

1. Lock old/new partition plan versions and the scope of keys/shards moving.
2. Issue a new generation/fencing token blocking stale workers from committing post-cutover.
3. Quiesce or mark committed source progress of the old owner.
4. Snapshot state, timers, dedup metadata, and output versions.
5. Restore state on the new owner; verify checksum/schema/version.
6. Hand off source positions / pending inputs without skipping or mis-replaying.
7. Transfer sink write authority using conditional commits or appropriate transactions.
8. Resume event processing with revision guards/idempotency.
9. Reconcile counts, sums, checkpoints, and latest revisions.
10. Clean up old state only after the retention/recovery horizon passes.

Frameworks often automate savepoints/checkpoints/rebalances; use built-in mechanisms and understand their limits rather than inventing custom handoff protocols unnecessarily.

### 17.3. Shadow Migration and Dual-Write

You can let new workers run **shadow computation** to compare against live results before switching publication. Shadow outputs stay in a separate namespace with no business side effects. **Dual-write** alone is unsafe: two workers updating balances or totals concurrently can double amounts. Leader/epoch coordination and version guards are mandatory.

## 18. Partitioning, Checkpoints, and Idempotency

Partitioning decides **where data goes**, not **whether it is durably committed**.

### 18.1. Crash After Sink Commit

~~~text
Source offset 100
 -> repartition by orderId
 -> task K updates in-RAM state
 -> sink write succeeds
 -> worker crashes before checkpoint
 -> source replays offset 100
~~~

If the sink executes `total = total + amount` without idempotency, replay adds it again. Mitigate via unique event identities, versioned upserts, coordinated source-state-sink transactions, durable ledgers/outboxes, or output manifests with partial IDs. Fencing blocks old owners from writing after rebalance.

### 18.2. Hash Collisions Are Not Duplicates

Two different business keys can collide in hash value or land in the same partition. Dedup must compare **canonical business identities**, never using `hash32` or partition ID as a unique key.

### 18.3. Exactly-Once Has Scope

A framework may guarantee internal checkpoint/state exactly-once, yet an external HTTP endpoint or separate database may lie outside that transaction. Specify end-to-end guarantees across source → shuffle → state → sink, handling ambiguous commits, partial successes, and replays.

### 18.4. One Failed Partition Means the Run Is Incomplete

Batch jobs publish manifests only when all required parts match snapshot/plan versions and reconcile. Streaming checkpoints must capture all relevant source positions; never use topic-wide `maxOffset` to assume every source partition is caught up.

## 19. Measuring Skew, Shuffle, and Choosing Partition Counts

| Metric Group | Examples | Question |
| --- | --- | --- |
| Input | `records_per_partition`, `bytes_per_partition` | Is the input skewed? |
| CPU | `task_duration_p95/p99`, `cpu_seconds` | Which task drags the job? |
| Memory | `state_bytes_by_keygroup`, `heap_peak`, `spill_bytes` | Does hot state exceed RAM? |
| Network | `shuffle_read_bytes`, `shuffle_write_bytes` | How much I/O does repartitioning cost? |
| Join | `join_matches_per_key`, `output_fanout_p99` | Is there a hot join output explosion? |
| Queue | `queue_depth`, `backpressure_duration` | Where is the bottleneck? |
| Source | `consumer_lag_by_partition`, `oldest_offset_age` | Is retention at risk of expiring? |
| Recovery | `checkpoint_duration`, `restore_time` | Does recovery meet RTO? |
| Correctness | `duplicates`, `missing_partitions`, `output_conflicts` | Are outputs lost or duplicated? |
| Routing | `partition_plan_version`, `reshard_count` | Which plan is currently active? |

### 19.1. Count-Based Skew Ratio

\[
SkewRatio=\frac{\max_i N_i}{(\sum_i N_i)/P}.
\]

If 8 partitions average 125,000 records while the heaviest holds 700,000, the count skew ratio is **5.6**. This does not capture CPU skew or memory skew: a partition with fewer records holding huge JSON payloads can still cost more.

### 19.2. Benchmarking to Choose P

1. Fix the snapshot/policy and a representative workload including large payloads and hot keys.
2. Have a single-worker baseline or authoritative source for reconciliation.
3. Test `P=4/8/16/32` where architecture permits.
4. Measure committed throughput, p99 latency, shuffle bytes, spill, memory, and checkpoint time.
5. Fault-inject: worker crash, rebalance, sink timeout, replay, and hot partitions.
6. Reconcile sum/count/join results against the input snapshot, not just task completion.
7. Choose P by SLO, resources, cost, and recoverability, not high CPU utilization alone.
8. For long-lived state, factor in migration cost when changing P.

**P need not equal worker count.** Many logical shards can map onto fewer workers for easier balancing, though too many shards add overhead, metadata, channels, and small files.

## 20. Test Matrix for Partitioning Strategies

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Hash with P=1 | Every record goes to partition 0 |
| T02 | P=0 or negative | Configuration rejected |
| T03 | Hash returns negative int | `floorMod` still yields non-negative ID |
| T04 | Same canonical key / same plan | Same partition |
| T05 | Two distinct keys with hash collision | Not falsely deduplicated |
| T06 | Null/blank key | Rejected/quarantined per policy |
| T07 | Unicode NFC/NFD equivalents per policy | Identical canonical encoding |
| T08 | Java and another language service | Golden hash test vectors match |
| T09 | Composite keys (AB,C) and (A,BC) | Serialization distinguishes them |
| T10 | Range boundary 1000 | `id=1000` belongs to next range |
| T11 | Non-increasing range bounds | Plan rejected |
| T12 | Record with null/out-of-range key | Explicit policy, never silently dropped |
| T13 | EventTime right on 17:00 UTC bound | Belongs to new partition |
| T14 | Round-robin 5 records, P=3 | Distributes 2,2,1 under fixed input order |
| T15 | Round-robin same customer across partitions | Local sum not treated as global sum |
| T16 | Random routing after replay | Not used arbitrarily for state owners |
| T17 | One customer generates 70% of records | Hot key/skew detected |
| T18 | Salted SUM/COUNT hot key | Merged result matches baseline |
| T19 | Change saltBuckets 4→8 | Logical sum/count unchanged; migration verified |
| T20 | AVG from differently sized partials | Merge sum/count instead of average of averages |
| T21 | DISTINCT COUNT with keys spanning partitions | Local distinct counts not summed directly |
| T22 | Global sort via range partitions | Each part sorted and ranges non-overlapping |
| T23 | Co-partitioned join of two sources | Same canonical key/hash/P/version |
| T24 | Same P on two sources but different hashes | Repartition or choose another join plan |
| T25 | Broadcast dimension snapshot change | Version/consistency check enforced |
| T26 | Join hot key with high fan-out | Output/memory bounds measured |
| T27 | Kafka source partitions increased | Do not assume keys keep old owners |
| T28 | Key-group moved between workers | State/timers/source progress restored properly |
| T29 | Stale worker writes after rebalance | Rejected by fencing |
| T30 | Worker crashes after sink commit | Idempotent replay |
| T31 | CSV split hits quoted newline | Record not sliced or lost |
| T32 | SQL range with null ID | Nulls handled per policy |
| T33 | Output part retried twice | Manifest selects one valid copy |
| T34 | Hopping window places event in multiple windows | Reconcile by assignments, not one-to-one |
| T35 | Late event after plan migration | Corrected in proper state/window |
| T36 | Hot partition queue grows | Backpressure and memory budget hold |
| T37 | P too large for small input | Benchmark exposes overhead/small files |
| T38 | Hash algorithm version changes | Old checkpoints not applied to new mapping |
| T39 | Source snapshot changes between attempts | Stop retrying same run or start new run |
| T40 | Partial aggregate retried twice | Partial not merged twice |
| T41 | Tenant/workload routing | Fallbacks, fairness, and quotas enforced |
| T42 | Multi-currency in group | Preserve currency, reconcile separately |
| T43 | Range holds 90% of data | Quantile or hybrid routing |
| T44 | Node holding keyed state fails | Restored from checkpoint/replay |
| T45 | Raise P with shared sink limit | Do not assume unbounded throughput growth |

### 20.1. Coverage Invariants

On a finite snapshot, a **one-to-one** partitioning step must preserve:

\[
N_{\mathrm{input}} = \sum_{p=0}^{P-1}N_p.
\]

When each unique valid event contributes once to a currency's SUM:

\[
\sum_{\mathrm{uniqueValid}} amount
= \sum_{\mathrm{partialGroups}} amount
= \sum_{\mathrm{finalGroups}} amount.
\]

Conditions: same snapshot, same policy, proper money types, no double-merging replayed partials, and no business transforms altering amounts. With broadcasts, flatMaps, one-to-many joins, or hopping windows, define invariants over emission/assignment counts rather than one-to-one.

### 20.2. State Invariants

Beyond counts and sums, verify:

- Every logical key has **one authorized commit owner** per generation per contract.
- Every checkpointed source position is reflected in durable state/output or an allowed error path.
- Never allow two output manifests to commit differing contents for the same logical partition of a run.
- On retry, records with the same business `eventId` trigger no unintended new side effects.
- After resharding, latest revisions and per-key sum/count match the baseline from the authoritative snapshot.

Checking only **grand totals** is insufficient: two missing/duplicated events of equal amount can cancel out in the total while record identities are wrong.

## 21. Distributed Pipeline Design Exercise

A DATA_PROCESSING platform has:

~~~text
Kafka payments + CSV history + Orders CDC
    -> parse / normalize
    -> dedup by (sourceSystem,eventId)
    -> join payment to order by orderId
    -> aggregate by (customerId,currency,businessDate)
    -> write database + Parquet snapshots
~~~

Assumptions:

- 12 million payment events in historical snapshot.
- Kafka has 8 source partitions; 16 logical processing partitions desired.
- One customer generates 55% of records, skewing load by key.
- CDC UPDATE/DELETE, late events, and partial retries after failures occur.
- Reference dimension has ~50,000 rows; outputs must separate USD/EUR cleanly.
- Scale workers from 4 to 8; sink DB has finite capacity.
- Backfill may run concurrently with streaming without losing or doubling money.

**Tasks:**

1. Diagram every repartition point and the key used at dedup, join, and aggregate stages.
2. Why can no single partition key optimize every operation?
3. Define a canonical serializer/hash/P/version with test vectors.
4. Pick range partitioning by `businessDate` with timezone/cutoff and half-open bounds.
5. Design co-partitioned join with Orders; when is the dimension small enough to broadcast?
6. Detect the 55% hot key; propose salting/partial SUM where merging stays valid.
7. Distinguish hash collisions from logical duplicate events.
8. Design source checkpoints by Kafka partitions and state ownership by shards.
9. For CDC UPDATEs moving customer/day, how do you retract old and apply new groups?
10. Split CSV on record boundaries with safe snapshots/manifests and retries.
11. Plan scaling 4→8 workers, state handoff, fencing, and reconciliation.
12. How does increasing Kafka partitions 8→16 impact key routing and ordering?
13. Which skew, shuffle, spill, checkpoint, lag, and output-quality metrics belong on the dashboard?
14. Test crashing after sink commit before checkpoint and retrying a partial output.
15. Reconcile distributed output against an authoritative baseline by `customer/currency/businessDate`.

**Solution Hints:** dedup by event identity, repartition by `orderId` to join if not broadcasting, then repartition by group key to aggregate. For hot customers, split partial SUM/COUNT only when valid merging is proven and dedup holds across buckets. Plan version, source snapshot, source progress, state shard, and output version are distinct identities.

### 21.1. Extended Java Exercises

Building on `PartitionStrategiesExample` and `SaltedAggregateExample`:

1. Generate 10,003 records with 70% belonging to A; measure histograms across P=4/8/16.
2. Try round-robin with local grouping and explain why merging partials is required.
3. Adjust range bounds and test events sitting right on boundaries.
4. Add Unicode NFC canonicalization and test two representations of the same key.
5. Write a length-prefixed composite key encoder with golden vectors.
6. Measure the key remap fraction when changing P.
7. Use 4/8/16 salt buckets and compare SUM/COUNT against the baseline.
8. Simulate retrying a partial output twice; create a `partialId` and idempotency ledger.
9. Map 1,024 logical shards onto workers; change membership without altering key→shard.
10. Persist metadata: `snapshotId`, `partitionPlanVersion`, source ranges, and output manifest.
11. Simulate a stale worker after migration and verify fencing.
12. Reconcile multi-partition results against a single worker on the same source snapshot.

## 22. Pre-Deployment Checklist

- [ ] Distinguished source partition, logical shard, task, worker, physical node, and output partition.
- [ ] Partition keys chosen to match dedup, state, ordering, join, and grouping semantics.
- [ ] Canonical encoding, hash algorithm/seed/P/planVersion, and golden test vectors documented.
- [ ] Range bounds use half-open intervals, handle nulls/out-of-range, and are versioned.
- [ ] Local operations distinguished from operations requiring shuffle, repartition, or broadcast.
- [ ] Two-sided joins have compatible partitioners or explicit shuffle/broadcast plans.
- [ ] Skew monitored by records, bytes, CPU, state, fan-out, and task duration.
- [ ] Salting used only when partial aggregation merges accurately and dedup spans salts.
- [ ] Random/round-robin never implicitly relied upon for state ownership.
- [ ] Partial outputs have versions/idempotent commits; AVG never computed as average-of-averages.
- [ ] Hash/partition IDs never substituted for business identity during dedup.
- [ ] Changing P/hash/membership includes state migration, fencing, checkpoints, and rollback.
- [ ] Source offsets and keyed state tracked independently across shuffles.
- [ ] Batch splits respect record boundaries; snapshots/manifests pinned for retries.
- [ ] Streaming preserves partition ordering, watermarks, state TTL, and backpressure per contract.
- [ ] Sink uses version/unique keys or transactions preventing replay double-apply.
- [ ] Count/sum/join reconciled by key, currency, event-time window, and snapshot.
- [ ] Metrics cover skew, shuffle, spill, consumer lag, checkpoints, and restore time.
- [ ] Tested hot keys, range boundaries, resharding, stale owners, retries, and partial commits.
- [ ] P benchmarked against SLO, resources, committed throughput, and recoverability.

**Conclusion:** Partitioning data by **key, range, or another distribution strategy** decides **where records and state are processed**, not just how counts are split. Key hashing supports state locality but suffers hot keys; range supports range queries/sorts but suffers hot ranges; round-robin suits independent steps; consistent/rendezvous hashing and logical shards ease owner changes yet still need state migration. In DATA_PROCESSING, Java Collections/Stream API model partitioning strategies and partial aggregates cleanly, while distributed batch/streaming systems require shuffles, checkpoints, idempotency, fencing, backpressure, and reconciliation to stay accurate across scaling, retries, and late data.

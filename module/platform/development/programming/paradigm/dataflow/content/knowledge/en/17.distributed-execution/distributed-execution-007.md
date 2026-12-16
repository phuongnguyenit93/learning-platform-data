# Skewed Keys, Hot Partitions, and Work Redistribution

> **Key takeaway:** In distributed dataflow systems, splitting data into multiple partitions does not guarantee load will be split evenly. A handful of keys can generate most of the records, bytes, or processing cost, turning one subtask into a bottleneck while other workers sit idle. Addressing skew requires measuring load per key and partition, choosing an appropriate partitioning strategy, splitting or pre-aggregating hot keys when semantics permit, and redistributing work and state in a controlled manner.

This lesson belongs to the **Distributed Execution** chapter of the **DATAFLOW_PROGRAMMING** module. It connects hot partitions with dataflow graphs, pipelines, scheduling, stream merging, backpressure, and distributed processing. The focus is on identifying data skew, understanding why merely increasing parallelism rarely solves hot keys, and choosing techniques such as local pre-aggregation, key salting, adaptive partitioning, work stealing, or state migration.

## 1. Why Can Partitioning Become Skewed?

An operator can be split into multiple subtasks. Each record is sent to a subtask according to a partition key or exchange strategy. If keys are evenly distributed and processing costs are comparable, load can remain relatively balanced.

However, real-world data often has skewed distributions:

- One large store generates 40% of orders.
- One account has far more transactions than thousands of other accounts.
- One IoT device sends telemetry continuously while many devices stay mostly silent.
- One tenant runs heavy queries or emits periodic bursts.
- One join key appears millions of times across both inputs.

For example, an order aggregation pipeline by `storeId` with 4 partitions:

~~~text
Partition 0:  15,000 records/s
Partition 1:  17,000 records/s
Partition 2:  18,000 records/s
Partition 3:  70,000 records/s  <- hot partition
~~~

Total load is 120,000 records/s, yet partition 3 receives nearly 58% of the data. If each subtask has a capacity of 25,000 records/s, the first three partitions keep up while partition 3 builds a continuous backlog. Overall operator throughput is capped by the hot partition.

~~~mermaid
flowchart LR
    I["Input stream"] --> H["Hash by storeId"]
    H --> P0["P0<br/>15k/s"]
    H --> P1["P1<br/>17k/s"]
    H --> P2["P2<br/>18k/s"]
    H --> P3["P3<br/>70k/s<br/>HOT"]
~~~

### Learning Objectives

After this lesson, you can:

1. Distinguish data skew, hot keys, hot partitions, and resource bottlenecks.
2. Measure load by records, bytes, service time, queue depth, and state size.
3. Explain why hash partitioning does not split a single hot key.
4. Apply local pre-aggregation, salting, and heavy-hitter isolation where appropriate.
5. Choose range partitioning, adaptive partitioning, consistent hashing, or work stealing based on workload type.
6. Safely redistribute keyed state during rescaling, preserving ordering and avoiding duplicate processing.

## 2. Distinguishing Skew, Hot Keys, and Bottlenecks

These concepts are related but not synonymous:

| Concept | Meaning | Symptoms |
| --- | --- | --- |
| **Data skew** | Uneven data distribution across partitions | A few partitions receive far more records/bytes |
| **Hot key** | A key with disproportionately high frequency or processing cost | One customer/store/device dominates total load |
| **Hot partition** | A partition receiving more load or state than other partitions | Queue, CPU, or state spikes on one subtask |
| **Resource bottleneck** | A specific resource limiting throughput | Saturated CPU, memory, disk, network, or connections |
| **Slow task** | A task running slowly due to code, I/O, or errors | High service time despite moderate input rate |

A partition can be hot because it holds many normal keys, or because of just one extremely hot key. There are also cases where record counts are even, yet certain records carry huge payloads or expensive logic, causing uneven CPU load despite nearly equal record counts.

### 2.1. Do Not Measure Record Counts Alone

Good telemetry observes multiple dimensions together:

- Records/s: input and output record rates.
- Bytes/s: actual data volume.
- Service time: processing time per record or batch.
- Queue depth and queue wait time.
- CPU busy, memory, and garbage collection.
- State size and number of owned keys.
- Retry/error rates and downstream call counts.
- Per-subtask backpressure time.

If a partition receives 20% of records but 70% of bytes, the issue may be payload skew. If record/byte counts are balanced while service time is high, look for keys triggering expensive logic or slow downstream dependencies.

## 3. Measuring Load Skew

Let \(L_i\) be the load of partition \(i\), measured in records/s, bytes/s, or CPU-seconds/s. Several simple comparisons help:

**Average load:**

\[
L_{\text{avg}} = \frac{1}{P}\sum_{i=1}^{P} L_i
\]

**Skew ratio:**

\[
R_{\text{skew}} = \frac{\max(L_i)}{L_{\text{avg}}}
\]

If there are 8 partitions with an average load of 10,000 records/s and the busiest partition hits 35,000 records/s, the skew ratio is 3.5. The busiest partition is taking 3.5 times the average load.

**Coefficient of variation (CV):**

\[
CV = \frac{\sigma_L}{L_{\text{avg}}}
\]

A high CV indicates wide dispersion across partitions. There is no universal threshold for all workloads; compare over time and across metric types.

### 3.1. Tracking Key Distribution

Beyond per-partition metrics, identify top keys by records, bytes, or processing cost:

| Key | Records/s | Share |
| --- | ---: | ---: |
| store-A | 42,000 | 35% |
| store-B | 8,000 | 6.7% |
| store-C | 5,000 | 4.2% |
| Remaining stores | 65,000 | 54.1% |

Top-key metrics can produce high cardinality. Do not attach every key as an unbounded metric label, or the monitoring system itself will overload. Use top-K sampling, heavy-hitter sketches, sampled logs, or dashboards queried from separate telemetry.

## 4. Why Does Hash Partitioning Not Solve Hot Keys?

Hash partitioning typically computes:

\[
partition = hash(key) \bmod P
\]

The same key always maps to the same partition as long as the mapping and partition count remain unchanged. This is very useful for maintaining keyed state and ensuring all events for an entity reach the same owner.

However, if `store-A` accounts for 35% of inputs, every event for `store-A` still goes to one partition. Increasing \(P\) from 8 to 32 does not split a single key into four parts; that key still has a single owner.

~~~mermaid
flowchart LR
    A["store-A event 1"] --> H["hash(store-A)"]
    B["store-A event 2"] --> H
    C["store-A event 3"] --> H
    H --> P["One single partition"]
~~~

Hash partitioning spreads **many keys**. It does not split the load of **one key**. Splitting a hot key requires changing the partitioning unit or how computation and state are structured.

## 5. Local Pre-Aggregation: Merging Before Shuffling

If an aggregation can combine partial results, workers can aggregate data locally before sending it over the network.

For example, instead of sending 100,000 transactions for one store to a single partition, each source subtask computes a local total and sends only one partial sum:

~~~mermaid
flowchart LR
    I["Order events"] --> A["Local aggregate 0"]
    I --> B["Local aggregate 1"]
    I --> C["Local aggregate 2"]
    A --> M["Merge by storeId"]
    B --> M
    C --> M
    M --> O["Final total"]
~~~

If each source subtask receives 10,000 events for `store-A`, it can send a single partial sum instead of 10,000 records. Network traffic and final-partition load drop sharply.

This technique suits associative aggregations:

- Sum.
- Count.
- Min/max.
- Forms of average if both sum and count are preserved.
- Histograms or sketches with defined merge functions.

**Do not naively average partial averages.** Preserve both sum and count:

\[
avg = \frac{\sum partialSum}{\sum partialCount}
\]

Operations such as exact distinct count, top-K, or percentiles require specialized data structures and merge rules; you cannot simply merge a plain partial scalar.

### 5.1. When Is Pre-Aggregation Unsuitable?

Do not pre-aggregate if downstream requires every individual event, exact ordering, or per-record side effects. For example, sending an email per transaction cannot be replaced by a partial count.

Also exercise caution when computations depend sequentially on prior state, such as order state transitions or inventory deductions. Pre-merging can destroy event-by-event semantics.

## 6. Key Salting: Splitting a Hot Key into Sub-Shards

**Salting** appends an auxiliary component to the partition key so a single hot key is spread across multiple shards.

Instead of:

~~~text
partitionKey = storeId
~~~

Use:

~~~text
partitionKey = (storeId, salt)
~~~

For example, `store-A` is split across 8 salt buckets:

~~~mermaid
flowchart LR
    I["store-A events"] --> S["Assign salt 0..7"]
    S --> P0["store-A#0"]
    S --> P1["store-A#1"]
    S --> P2["store-A#2"]
    S --> P3["..."]
    S --> P7["store-A#7"]
    P0 --> M["Second-stage merge"]
    P1 --> M
    P2 --> M
    P3 --> M
    P7 --> M
    M --> O["store-A total"]
~~~

Each shard processes a portion of events. Afterward, a merge step strips the salt and aggregates back by the original `storeId`.

### 6.1. Choosing the Salt

Salt can be selected via:

- Hash of the event ID: deterministic across replays.
- Hash of the transaction ID or another well-distributed field.
- Round-robin counter at the producer.
- Random salt if exact assignment reproducibility is not required and appropriate deduplication exists.

Hashing by event ID is usually easier to replay because the same event always enters the same shard. Never derive the salt from a skewed field like `storeId`, as that fails to reduce skew.

If you pick 8 salt buckets yet a huge fraction of events share the same event ID or anomalous hash, distribution can remain skewed. Re-measure load after salting.

### 6.2. Choosing the Shard Count

If a hot key has an arrival rate \(\lambda_h\) and one shard has a target processing capacity \(\mu_s\), the ideal minimum number of shards is:

\[
S \geq \left\lceil \frac{\lambda_h}{\mu_s} \right\rceil
\]

For instance, `store-A` emits 48,000 events/s and the target per shard is at most 8,000 events/s:

\[
S \geq \left\lceil \frac{48000}{8000} \right\rceil = 6
\]

You might choose 8 shards for headroom, factoring in merge, state, and network costs. The formula gives an initial estimate; benchmark with real processing costs.

### 6.3. Trade-Offs of Salting

- Adds a final merge stage.
- Increases state shards and metadata.
- Can break global per-key ordering.
- Joins or updates by key must handle multiple shards.
- If state must be read immediately by original key, you must merge or query across shards.
- Increasing shard counts later may require state migration.

Salting works particularly well for mergeable aggregations. It is not a default solution for every stateful operator.

## 7. Heavy Hitters: Isolating High-Load Keys

If only a few keys are hot, you can identify them and route them through a separate branch:

~~~mermaid
flowchart TD
    I["Input stream"] --> D{"Key in heavy-hitter set?"}
    D -->|No| N["Normal keyed partition"]
    D -->|Yes| H["Hot-key sharding"]
    H --> M["Merge hot-key partials"]
    N --> O["Output"]
    M --> O
~~~

Workflow:

1. Measure top keys by records/s, bytes/s, or processing cost.
2. Define thresholds to classify a key as a heavy hitter.
3. Route hot keys to a branch with salting/pre-aggregation or dedicated resources.
4. Keep the normal processing path for remaining keys.
5. Merge results by original key.
6. Update the heavy-hitter list as workloads shift.

The hot-key list can be generated offline from historical statistics or updated online. If it changes frequently, avoid bouncing a key back and forth between branches, which can fragment state or duplicate writes. Version the routing table with explicit effective times.

## 8. Range Partitioning and Load-Based Partitioning

Hash partitioning distributes keys by hash. Range partitioning divides the key space into intervals:

~~~text
Partition 0: key A ... key F
Partition 1: key G ... key M
Partition 2: key N ... key T
Partition 3: key U ... key Z
~~~

Range partitioning fits sorting, range queries, or ordered data. However, if popular keys cluster within one range, that partition still runs hot.

Boundaries can be chosen using histograms or samples so each range receives roughly equal data volume. When distributions shift, boundaries must be adjusted and data/state may have to move.

Other strategies:

- **Weighted partitioning:** partitions by estimated load weights rather than raw key count.
- **Adaptive partitioning:** the runtime observes load and alters mappings.
- **Virtual partitions:** creates many more logical partitions than physical workers for easier redistribution.
- **Consistent hashing:** cuts the number of keys remapped when node counts change.
- **Work stealing:** idle workers pull independent tasks from busy workers' queues.

No strategy replaces measuring actual load. Ranges balanced by key count can still skew if processing costs differ across keys.

## 9. Consistent Hashing and Virtual Nodes

With standard modulo hashing, changing worker counts from \(P\) to \(P+1\) can remap a huge number of keys:

\[
partition = hash(key) \bmod P
\]

Consistent hashing places workers and keys onto a hash ring. Each key is assigned to the next node clockwise around the ring. When adding or removing a node, typically only a fraction of keys need to move rather than all keys.

**Virtual nodes** give each worker multiple positions on the ring. This distributes keys more evenly when worker counts are small or capacities differ.

~~~mermaid
flowchart LR
    N["Hash ring"] --> V1["Worker A<br/>virtual nodes"]
    N --> V2["Worker B<br/>virtual nodes"]
    N --> V3["Worker C<br/>virtual nodes"]
    K["Key hash"] --> O["Next virtual node clockwise"]
~~~

Consistent hashing is useful when node membership changes frequently, yet has limitations:

- Does not split a single hot key; the same key still maps to one owner.
- Does not guarantee balance by processing cost if keys have uneven loads.
- With large state, remapped keys still require state migration.
- Ring/mapping versions must be managed so producers and consumers never route differently.
- Virtual node counts and weights require tuning and measurement.

Thus, consistent hashing primarily reduces remapping overhead during membership changes; hot-key salting or pre-aggregation solves single keys carrying excessive load.

## 10. Work Stealing and Queue-Based Scheduling

For independent tasks, idle workers can pull work from busy workers' queues. This is **work stealing**.

~~~mermaid
flowchart LR
    A["Worker A<br/>Queue: 100 tasks"] --> S["Shared/steal queue"]
    B["Worker B<br/>Queue: 2 tasks"] --> S
    C["Worker C<br/>Idle"] --> S
    S --> C
~~~

Work stealing is useful when:

- Tasks execute independently.
- Task costs vary widely.
- Keyed state does not need to stay pinned to a fixed worker.
- Tasks can move without violating ordering.

Do not apply work stealing blindly to stateful keyed operators. If a task for `key-A` is stolen by another worker while state remains on the old worker, the runtime must transfer ownership and state or forward requests to the owner. Otherwise, races and corrupt updates occur.

A safe approach is stealing **partition/task units** with clear boundaries, never stealing individual events sharing the same state key.

## 11. Adaptive Repartitioning

Adaptive repartitioning adjusts load splitting based on runtime metrics rather than a static mapping.

A typical cycle:

1. Collect per-partition/key load metrics over a measurement window.
2. Detect skew exceeding thresholds.
3. Identify hot keys, hot ranges, or expensive tasks.
4. Compute a new mapping or shard count.
5. Create a checkpoint/consistent cut.
6. Transfer state or spin up new shards.
7. Update routing and resume processing.
8. Re-measure to confirm skew dropped.

Do not repartition continuously on short-lived fluctuations. Hysteresis prevents endless thrashing:

- Only scale out when skew exceeds thresholds across multiple cycles.
- Only scale down when load stays low long enough.
- Enforce cooldowns between adjustments.
- Bound the volume of state moved per adjustment.
- Maintain a rollback plan if the new mapping degrades throughput or error rates.

Adaptive partitioning requires coordinating the scheduler, routing table, state store, and checkpoints. It is more complex than simply adding workers and should only be adopted when operational benefits justify it.

## 12. Redistributing Keyed State During Rescaling

For keyed state, the partition key determines the state owner. When parallelism or routing changes, some keys move to different subtasks.

Example:

~~~text
Before:
Subtask 0: key-groups 0..31
Subtask 1: key-groups 32..63
Subtask 2: key-groups 64..95
Subtask 3: key-groups 96..127

After scaling to 8:
Each new subtask receives roughly 16 key-groups
~~~

The runtime must transfer the state corresponding to those key-groups, not just change the worker count.

### 12.1. State Migration Workflow

1. Capture a consistent checkpoint of state and source offsets.
2. Determine the mapping of old key-groups to new subtasks.
3. Serialize and transfer state to new owners.
4. Update routing/ownership versions.
5. Restore corresponding source positions.
6. Resume processing and verify no events are lost or applied twice beyond semantics.
7. Clean up old state once migration is verified.

If state migration fails partway, the runtime must know which owner holds write authority. Prevent both old and new workers from processing the same key concurrently without fencing/versioning.

### 12.2. Ordering and In-Flight Messages

When moving a key, messages currently in transit might arrive at either the old or new owner. Draining, barriers, epochs/fencing tokens, or sequence numbers are needed to preserve order and prevent dual state updates.

For systems demanding strict ordering, migration must define an explicit cutover point: which events belong to the old epoch and which belong to the new epoch. You cannot merely update a producer's routing table and assume all in-flight messages magically re-route properly.

## 13. Skew in Joins

Joins can amplify skew far more severely than aggregations. If a key appears \(m\) times in stream A and \(n\) times in stream B, joining by key can produce up to:

\[
m \times n
\]

output pairs for that key, depending on join semantics.

For instance, a `campaignId` appears 100,000 times in A and 50,000 times in B; joining can explode into a massive output volume for that single key. Splitting inputs into many partitions does not eliminate the fundamental number of pairs to construct.

Mitigation approaches:

- Pre-filter and project only needed fields before shuffling.
- Pre-aggregate if join semantics permit.
- Salt the hot key on one or both sides, while replicating the smaller input across salt buckets.
- Isolate heavy hitters onto a separate branch.
- Use a broadcast join when one side is small enough to broadcast safely.
- Set quotas/guardrails for keys exhibiting abnormal join expansion.

Join salting must be designed carefully so every valid pair still meets exactly once. Independently salting both sides without replication or coordinated mapping causes matching records to land in different shards and be missed.

## 14. Java: Local Pre-Aggregation Combined with Salting

The Java 17 example below simulates two-stage revenue aggregation by store. Stage one splits each store across multiple salt shards; stage two merges partial sums back to the original store.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class SaltedAggregation {
    record Order(String storeId, long eventId, long amountCents) {}
    record ShardKey(String storeId, int salt) {}

    static int saltFor(long eventId, int shardCount) {
        return Math.floorMod(Long.hashCode(eventId), shardCount);
    }

    static Map<ShardKey, Long> aggregateLocally(
            List<Order> orders, int shardCount) {
        Map<ShardKey, Long> partials = new HashMap<>();

        for (Order order : orders) {
            int salt = saltFor(order.eventId(), shardCount);
            ShardKey key = new ShardKey(order.storeId(), salt);

            partials.merge(key, order.amountCents(), Long::sum);
        }

        return partials;
    }

    static Map<String, Long> mergeByStore(
            Map<ShardKey, Long> partials) {
        Map<String, Long> totals = new HashMap<>();

        for (var entry : partials.entrySet()) {
            totals.merge(
                entry.getKey().storeId(),
                entry.getValue(),
                Long::sum
            );
        }

        return totals;
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("store-A", 101, 1200),
            new Order("store-A", 102, 800),
            new Order("store-A", 103, 1500),
            new Order("store-B", 104, 500)
        );

        Map<ShardKey, Long> partials =
            aggregateLocally(orders, 8);

        Map<String, Long> totals = mergeByStore(partials);
        System.out.println(totals);
    }
}
~~~

The example assumes each `eventId` is unique and well-distributed. In a cluster, `aggregateLocally` runs on each source partition; partials are shuffled by `(storeId, salt)`, and then the merge stage shuffles by `storeId`.

Notes:

- `amountCents` uses integers to avoid floating-point rounding errors when summing money.
- Sums can overflow `long` if the data domain is huge; production code must check bounds or use suitable numeric types.
- The same event ID always produces the same salt, keeping replay distributions deterministic.
- If per-order processing or ordering is required, event streams cannot be replaced by partial sums.
- The merge stage still needs enough parallelism and can become a bottleneck if shard counts are too low.

## 15. Workflow for Handling a Hot Partition

When a hot partition is detected, proceed in order:

1. **Confirm:** compare records/s, bytes/s, service time, queues, and state across subtasks.
2. **Identify root cause:** top keys, payload sizes, expensive operations, downstream calls, or partition mapping.
3. **Classify semantics:** can the operation merge, do events need ordering, does state need a single owner?
4. **Select technique:** pre-aggregation, salting, heavy-hitter branch, range/adaptive partitioning, or work stealing.
5. **Estimate costs:** network shuffle, state shards, merge stage, memory, and migration.
6. **Plan the rollout:** checkpoints, versioned routing, draining in-flight data, and rollback.
7. **Roll out safely:** canary a subset of keys/partitions before expanding.
8. **Re-measure:** verify skew ratio, queues, latency, throughput, and correctness.
9. **Clean up old paths:** retire old routing or shards once no related state/messages remain.

Do not optimize a single metric blindly. Lowering a hot partition's record count while inflating network bytes or merge CPU may simply move the bottleneck elsewhere.

## 16. Observing and Alerting on Skew

Metrics should carry operator/subtask/partition labels, avoiding labels for every key with unbounded cardinality.

| Metric | What It Detects |
| --- | --- |
| Records/s per subtask | Input count skew |
| Bytes/s per subtask | Payload size skew |
| Service time p50/p95/p99 | Expensive keys or records |
| Queue depth / wait time | Backlog building at a partition |
| Busy/idle/backpressure time | Whether workers are busy or blocked downstream |
| State size per key-group | State concentration |
| Top-K key traffic | Heavy hitters |
| Join output/input ratio | Join explosion |
| Checkpoint size/duration | Large state or heavy migration |
| Rebalance/migration bytes | Redistribution cost |
| Retry/conflict/duplicate rate | Risks during ownership transitions |

Alert when the skew ratio exceeds thresholds over multiple windows, queues climb continuously, or one subtask stays heavily busy while peers sit idle. Base thresholds on SLAs and real capacity.

## 17. Practice Exercise: Handling a Store Traffic Spike

A system receives 160,000 orders/s and aggregates revenue by `storeId` across 8 subtasks. Observed rates:

| Subtask | Input Rate |
| --- | ---: |
| P0 | 14,000/s |
| P1 | 15,000/s |
| P2 | 16,000/s |
| P3 | 13,000/s |
| P4 | 15,000/s |
| P5 | 14,000/s |
| P6 | 13,000/s |
| P7 | 60,000/s |

Top-key analysis shows `store-A` generates 48,000 orders/s. Each subtask safely handles about 25,000 orders/s. Aggregations are sum of revenue and order count; dashboards refresh every second.

Answer:

1. What is P7's skew ratio relative to the average load?
2. Why won't scaling parallelism from 8 to 16 necessarily split `store-A`?
3. How can local pre-aggregation and key salting be applied?
4. With 8 salt shards, what average order/s rate of `store-A` does each shard receive?
5. How must sum and count be merged to compute average order value correctly?
6. If `store-A` moves to a dedicated hot-key branch, how do you avoid double-writing results during the routing table switch?
7. During rescaling, how must state and in-flight messages be handled?

<details>
<summary>Solution Hints</summary>

Average load is 160,000 / 8 = 20,000 orders/s. P7 receives 60,000/s, so the skew ratio is 3.0. Merely increasing parallelism does not split `store-A` because the hash of the same key still points to one partition.

You can locally pre-aggregate by `(storeId, salt)` and then merge back to `storeId`. With 8 shards, `store-A`'s average load is roughly 48,000 / 8 = 6,000 orders/s per shard if distributed evenly. Average order value must be computed from total revenue divided by total order count, not by averaging shard averages.

When switching routing, use versioned mappings and a consistent cutover point; deduplicate by event ID or sequence, drain/fence the old owner, migrate required state, and ensure sink upserts by window/store key. Re-measure throughput, queues, skew, and aggregation accuracy after the switch.

</details>

### Self-Check Questions

1. **Does hash partitioning automatically split a hot key?** No; the same key still maps to one owner under the current mapping.
2. **When is local pre-aggregation effective?** When aggregations are mergeable and downstream does not need individual events.
3. **What does salting change?** It splits one key into multiple sub-shards and adds a merge step back to the original key.
4. **How should averages be merged?** Sum partial sums and partial counts, then divide total sum by total count.
5. **Does consistent hashing solve hot keys?** No; it mainly reduces key remapping when membership changes.
6. **Which tasks suit work stealing?** Independent tasks that can change owners without breaking state or ordering.
7. **What does rescaling a stateful operator require?** Checkpointing, a new mapping, state migration, ownership/fencing, and handling in-flight messages.

## 18. Key Terms

| Term | Meaning |
| --- | --- |
| **Data skew** | Uneven distribution of data or processing cost |
| **Hot key** | A key generating disproportionate load |
| **Hot partition** | A partition receiving more load/state than peers |
| **Heavy hitter** | A key or group of keys representing a large share of traffic |
| **Skew ratio** | Ratio of maximum load to average load |
| **Local pre-aggregation** | Merging data locally before shuffling |
| **Key salting** | Adding a sub-shard component to a key to spread a hot key |
| **Two-stage aggregation** | Aggregating by shard, then merging by original key |
| **Adaptive repartitioning** | Adjusting mappings based on observed load |
| **Consistent hashing** | Key-node mapping that minimizes remaps on membership changes |
| **Virtual node** | Multiple logical positions representing one worker on a hash ring |
| **Work stealing** | Idle workers taking independent tasks from busy workers' queues |
| **State migration** | Moving state to new owners during rescaling |
| **Fencing token** | Version/epoch preventing an old owner from writing after ownership transfers |

## 19. Conclusion

Skew occurs when data or processing cost is unevenly distributed. Hash partitioning keeps the same key on one owner, protecting keyed state semantics, yet it also turns hot keys into hot partitions. Adding workers does not split a hot key on its own; you must understand the computation and pick appropriate techniques.

Local pre-aggregation and two-stage aggregation shrink shuffle volume when aggregations can merge. Salting and heavy-hitter branches spread individual hot keys; range/adaptive partitioning fits shifting distributions; consistent hashing minimizes remapping on node membership changes; work stealing balances independent tasks. For stateful operators, any mapping change must coordinate checkpoints, state migration, ownership, ordering, and in-flight messages.

Measure per subtask, partition, and key group; verify correctness after every change and watch for newly shifted bottlenecks. The goal is distributing work according to real load while preserving exact state and result semantics.

# Choosing Join and Partitioning Strategies

In a dataflow graph, a join is often one of the most resource-intensive operators. It must match records sharing related keys across two streams or datasets, and may need to hold state, sort data, or transfer data over the network. The same logical join can be executed using several different physical strategies; a poor choice can increase shuffling, memory pressure, latency, and load imbalance across workers.

Two decisions must be coordinated:

- **Join strategy** determines the algorithm for matching records, such as nested-loop, hash join, sort-merge, or broadcast join.
- **Partitioning strategy** determines which worker/partition receives each record, such as hash partitioning, range partitioning, broadcast, or co-partitioning.

A good join strategy paired with poor partitioning can still cause heavy network shuffling or hot partitions. Conversely, well-partitioned data paired with an unsuitable join algorithm can waste CPU and memory.

This lesson belongs to the **Graph Optimization** chapter of the **DATAFLOW_PROGRAMMING** module. It covers reading data characteristics, selecting join algorithms, key-based partitioning, handling skew, optimizing joins in streams, and verifying decisions with execution plans and operational metrics.

## 1. Joins in Dataflow Graphs

A join combines two inputs based on a matching condition between records. For example, joining orders with customers on `customerId`:

```mermaid
flowchart LR
    O["Orders"] --> J["Join on customerId"]
    C["Customers"] --> J
    J --> R["Order with customer details"]
```

Given the relations:

```text
Orders(orderId, customerId, amount)
Customers(customerId, name, tier)
```

The join result contains pairs of records sharing the same `customerId`. If one customer has 100 orders, one customer record matches 100 order records. If both sides have many records per key, the join can produce a Cartesian product within each key group.

### Join Cardinality

Suppose key K has `m` records on the left side and `n` records on the right side. An equi-join for that key produces up to:

\[
output_K = m \times n
\]

Example:

```text
Left:
  (K1, L1)
  (K1, L2)
  (K1, L3)

Right:
  (K1, R1)
  (K1, R2)

Join output for K1 = 3 x 2 = 6 rows
```

Thus, output row count can far exceed input row counts. When optimizing joins, inspect record counts, distinct key counts, frequency distributions per key, and expected output cardinality.

### Distinguishing Join Logic

| Join type | Result |
| --- | --- |
| Inner join | Keeps only record pairs matching the condition |
| Left outer join | Keeps all left records; right side is null when unmatched |
| Right outer join | Keeps all right records; left side is null when unmatched |
| Full outer join | Keeps both sides, including unmatched records |
| Semi join | Keeps a left record if at least one matching right record exists |
| Anti join | Keeps a left record if no matching right record exists |

A semi join can avoid materializing all output pairs when only existence checks are needed. An anti join typically needs to know for certain when no more matching records can arrive; for unbounded streams, this requires time bounds or watermarks.

## 2. Factors Determining Join Strategy

Before choosing an algorithm, understand:

| Factor | Question |
| --- | --- |
| Sizes of both sides | Which side is smaller? Does total data fit in memory? |
| Join key | Is it an equi-join? Are keys nullable, composite, or skewed? |
| Cardinality | How many distinct keys? How many records per key? |
| Selectivity | How much data do pre-join filters eliminate? |
| Ordering | Are inputs already sorted by the join key? |
| Partitioning | Do both inputs already share the same partitioning scheme? |
| Network | How many bytes do shuffles or broadcasts transmit? |
| State | How long must the join retain indexes/buffers? |
| Output size | How many records and how wide a payload does the join emit? |
| Latency/SLA | Prioritize throughput, latency, or resource cost? |

Sizes must be measured after filters and projections that can push down before the join. A large table on storage can shrink into a small input after reading only one day of data and a few required columns.

### Conceptual Cost Model

Total join cost can be viewed as:

\[
C_{join} =
C_{cpu} + C_{memory} + C_{network} + C_{spill} + C_{state}
\]

- CPU: hashing, key comparisons, sorting, and constructing outputs;
- Memory: hash tables, sort buffers, join state;
- Network: broadcasting or shuffling between workers;
- Spill: reading/writing temporary data when memory is insufficient;
- State: retaining data for stream joins or late events.

There is no single formula across all runtimes. Cost-based optimizers typically use statistics, cardinality estimates, and cost constants to rank plans. When statistics are stale or data is skewed, the chosen plan may perform poorly in practice.

## 3. Nested-Loop Join

Nested-loop join compares each record of one input against records of the other input:

```text
for each left row:
    for each right row:
        if joinCondition(left, right):
            emit joined row
```

Without an index or effective filter, comparison complexity can approach:

\[
O(|L| \times |R|)
\]

### When Is It Suitable?

- One side is very small;
- Data is already tightly bounded;
- The join condition is non-equi or uses complex predicates;
- Inputs are small enough that building hash tables or sorting is not worth the overhead;
- An index exists on the lookup side.

### Index Nested-Loop Join

If the right side is indexed on the join key, each left record can look up matching records without scanning the entire right side:

```text
for each left row:
    matches = rightIndex.lookup(left.key)
    emit matches
```

Cost depends on lookup count, index structure, and matching record count. This works well when the outer input is small and the inner input has an efficient index. If the outer input is large, repeated lookups can become a bottleneck.

## 4. Hash Join

Hash join suits equi-joins. The algorithm builds a hash table from one side, then uses hashes of the join key to probe matching records on the other side.

```mermaid
flowchart TD
    B["Build input"] --> H["Build hash table by key"]
    P["Probe input"] --> Q["Hash probe key"]
    H --> J["Find matching bucket"]
    Q --> J
    J --> O["Emit joined rows"]
```

Steps:

1. Choose the build side, usually the smaller side after filters and projections.
2. Read the build input and construct a hash table keyed by the join key.
3. Read the probe input.
4. Hash each probe key and look up the corresponding bucket.
5. Compare actual keys to resolve collisions.
6. Emit all matching record pairs.

### Complexity and Limitations

With a well-distributed hash and an in-memory hash table, expected cost is near:

\[
O(|L| + |R| + |output|)
\]

The output term cannot be ignored because a key with many records on both sides can generate many pairs. Hash join also requires memory for the build side and buckets.

If the build side grows too large, the hash table causes memory pressure; the runtime may spill partitions to disk, increasing I/O and latency.

### Grace Hash Join and Partitioned Hash Join

When the full build side does not fit in memory, the runtime can hash-partition both inputs into buckets. Corresponding buckets are processed piece by piece:

```mermaid
flowchart LR
    L["Left input"] --> PL["Hash partition"]
    R["Right input"] --> PR["Hash partition"]
    PL --> L0["L0"]
    PL --> L1["L1"]
    PR --> R0["R0"]
    PR --> R1["R1"]
    L0 --> J0["Hash join 0"]
    R0 --> J0
    L1 --> J1["Hash join 1"]
    R1 --> J1
```

Buckets are sized so each pair fits in memory. If one bucket remains too large due to skew, handle that hot bucket specially or spill further.

### Bloom Filters Assisting Hash Joins

A Bloom filter can compactly represent the key set of the build side as a probabilistic structure. The probe side uses it to discard keys guaranteed not to exist. Bloom filters have false positives but no false negatives when built and queried properly; false positives merely pass a few non-matching keys onward for lookup.

Bloom filters help when the probe side is huge and the non-match rate is high. They do not replace the hash table and do not shrink output for keys that genuinely match.

## 5. Sort-Merge Join

Sort-merge join sorts both inputs by the join key and scans them concurrently to match equal-key groups:

```mermaid
flowchart TD
    L["Left input"] --> SL["Sort by key"]
    R["Right input"] --> SR["Sort by key"]
    SL --> M["Merge sorted streams"]
    SR --> M
    M --> O["Emit matching groups"]
```

If neither input is sorted, cost typically includes:

\[
O(|L|\log|L| + |R|\log|R| + |L| + |R|)
\]

If both inputs are already sorted in the right key order, the merge step is nearly linear:

\[
O(|L| + |R| + |output|)
\]

### When Is It Suitable?

- Inputs are large and neither fits in memory;
- Data is already sorted or can be sorted efficiently;
- Range/ordering semantics are needed;
- Range partitioning already colocated matching keys on the same worker;
- Hash join is constrained by memory or hash skew.

Sort-merge must still process multi-record key groups. With `m` left records and `n` right records for the same key, the operator must still emit `m×n` pairs if full semantics require it.

### Sorting Cost

Sorting can spill to disk on large datasets. If repeated runs re-sort the same dataset, maintaining sorted storage or reusing upstream ordering may pay off. However, sort order must match join collation, null ordering, and key normalization exactly.

## 6. Broadcast Join

Broadcast join sends the entire smaller side to every worker processing the larger side. Each worker retains a copy of the build side and joins locally against its partition of the large side.

```mermaid
flowchart TD
    S["Small relation"] --> B["Broadcast to workers"]
    B --> W1["Worker 1 + large partition 1"]
    B --> W2["Worker 2 + large partition 2"]
    B --> W3["Worker 3 + large partition 3"]
    W1 --> O["Local join outputs"]
    W2 --> O
    W3 --> O
```

For example, a country table of a few hundred rows is broadcast to workers processing hundreds of millions of transactions to attach `countryName`.

### Benefits

- Avoids shuffling the large input;
- Executes joins locally on each worker;
- Fits small dimension tables well;
- Can significantly cut latency compared to repartitioning both sides.

### Risks

- Every worker must hold a copy of the build side in memory;
- Broadcast network traffic scales with worker count;
- A seemingly small table can bloat if filters are skipped or data grows;
- As worker count rises, total distribution and memory cost grows;
- Broadcasting large datasets can saturate the network and cause worker OOMs.

Never choose broadcast based solely on row count. Inspect serialized byte size, required columns, worker count, available memory, and runtime broadcast thresholds.

## 7. Repartition Join and Key-Based Shuffle

If two inputs live across different partitions, the runtime can shuffle both by the same join key. All records sharing a key move to the same logical partition and join locally:

```mermaid
flowchart LR
    L["Left input"] --> HL["Partition by join key"]
    R["Right input"] --> HR["Partition by join key"]
    HL --> P1["Partition 1"]
    HR --> P1
    HL --> P2["Partition 2"]
    HR --> P2
    P1 --> J1["Local join"]
    P2 --> J2["Local join"]
```

This is the standard strategy for distributed hash joins when neither side is small enough to broadcast.

### Shuffle Cost

Shuffling typically requires serializing records, computing partition IDs, buffering and writing network frames, transmitting across the network, deserializing at destination workers, and spilling/backpressuring if downstream is slow.

Network cost can outweigh join CPU. Therefore, before shuffling:

1. Push filters near the source to eliminate unneeded records.
2. Project only columns required for joining and output.
3. Deduplicate if semantics allow.
4. Pick a well-distributed join key.
5. Reuse existing partitioning if compatible.

### When to Repartition Both Sides?

- Both inputs are large;
- Broadcasting is not safe;
- Both sides are not yet co-partitioned;
- The join is an equi-join;
- Data distributes reasonably evenly across keys.

If the join condition is a range or inequality, hash repartitioning on equality keys may not work; range partitioning, sort-merge, or specialized algorithms may be required.

## 8. Co-Partitioning and Local Joins

Two inputs are co-partitioned when identical join key values always reside in the same logical partition on both sides. The runtime can then execute a local join without reshuffling all data.

For co-partitioning to be genuinely compatible, both sides must share:

- Identical join keys or equivalent key expressions;
- Key normalization and serialization rules;
- Hash functions or partitioner semantics;
- Partition counts and key-to-partition mappings;
- Null handling and collation if applicable;
- Compatible partitioning metadata versions.

Matching partition count alone is insufficient. If both sides use different hash functions or key encodings, identical keys can still land on different workers.

### Example

```text
Orders partitioned by hash(customerId), 64 partitions
Payments partitioned by hash(customerId), 64 partitions

For customerId = C-17:
  Orders -> partition 12
  Payments -> partition 12

Join can run locally on partition 12
```

If Payments is partitioned by `paymentId`, related records can sit in different partitions. The runtime must repartition Payments by `customerId` before joining.

### Conditional Partitioning Reuse

Partitioning can survive `map`/`filter` if the operator does not alter the join key and the runtime preserves partitioning metadata. If a `map` transforms the key, prior partitioning becomes invalid. If `filter` only drops records, key-based partitioning generally stays valid.

A good optimizer tracks partitioning properties per node to avoid redundant shuffles. Yet partitioning metadata is only valid if every operator actually upholds that contract.

## 9. Partitioning Strategies

| Strategy | Distribution method | Suitable for | Limitations |
| --- | --- | --- | --- |
| Hash partitioning | Hashes key to select partition | Equi-joins, group-bys, keyed state | Hot keys cause skew; does not preserve order |
| Range partitioning | Splits value domain into ranges | Sort-merge, range queries, ordered processing | Skewed boundaries create uneven partitions |
| Round-robin | Rotates records across partitions | Load balancing when key colocation is unneeded | Same key can spread across partitions |
| Random | Picks partition randomly | Load spreading without deterministic key placement | No guarantee identical keys colocate |
| Broadcast | Replicates data to all partitions | Small dimension/build sides | Costly memory and network on large data |
| Custom partitioning | Business rules or custom routing | Multi-tenancy, locality, hot-key handling | Complex; must maintain compatibility and avoid skew |

### Hash Partitioning

With N partitions:

\[
partition = floorMod(hash(key), N)
\]

Hash partitioning keeps records sharing a key in the same partition, suiting equi-joins and per-key aggregation. Hash quality and key distribution determine load balance.

### Range Partitioning

Range partitioning splits keys along boundaries, for example:

```text
Partition 0: customerId < "D"
Partition 1: "D" <= customerId < "M"
Partition 2: "M" <= customerId < "T"
Partition 3: customerId >= "T"
```

Range partitioning helps when ordering or merging value ranges is needed. However, alphabetical boundaries do not guarantee equal data volumes. Choose boundaries from histograms, samples, or actual statistics.

### Round-Robin and Random

These strategies distribute load without preserving key locality. They suit stateless processing or stages preceding a subsequent repartition. Never use them as final partitioning for keyed joins without inter-partition data exchange.

## 10. Choosing Partition Keys and Partition Counts

Partition keys should mirror the unit of data processed together. For joining orders and payments on `customerId`, partitioning by `customerId` usually makes sense. Picking `orderId` scatters payments belonging to one customer, forcing extra shuffles at join time.

### Key Selection Criteria

- Appears in join or group-by conditions;
- Has sufficient cardinality to spread load;
- Distributes reasonably evenly;
- Remains stable over time with consistent serialization;
- Does not unintentionally expose or concentrate sensitive data;
- Aligns with source/storage locality if beneficial.

Composite keys may be needed—such as `(tenantId, customerId)` if `customerId` is unique only per tenant. Yet adding `tenantId` can break co-partitioning with streams that only carry `customerId`; align key definitions on both sides.

### Partition Count

Too few partitions:

- Underutilizes workers and cores;
- Large partitions create memory pressure;
- One slow task drags out the entire job.

Too many partitions:

- Increases metadata, scheduler, and network connection overhead;
- Spawns many small tasks with high startup cost;
- Multiplies files/buckets and merge overhead;
- May create many empty partitions.

Choose partition counts from real parallelism, data sizes, per-task memory, network throughput, core counts, and skew. No single count fits all workloads.

### Changing Partition Counts

With simple modulo hashing, changing `N` remaps most keys:

\[
hash(key) \bmod N_{old}
\ne
hash(key) \bmod N_{new}
\]

Thus, rescaling may require shuffling or migrating state. Using consistent hashing, virtual buckets, or key groups can reduce state movement, though metadata and ownership handoff protocols are still required.

## 11. Data Skew and Hot Keys

Data skew occurs when record counts or data sizes vary sharply across partitions. A hot key is one or a few keys whose frequency far exceeds the rest.

Example:

```text
Partition 0: 1.2 million rows
Partition 1: 1.1 million rows
Partition 2: 1.3 million rows
Partition 3: 28 million rows  <- hot key concentration
```

Even with 64 workers, a very hot key still funnels into one partition because semantics require matching or updating records sharing a key together.

### Skew Indicators

- One task shows far higher input bytes/records than others;
- One partition finishes slowly while others sit idle;
- Hash buckets or state sizes are heavily lopsided;
- Join output concentrates on a few keys;
- Shuffle read/write distribution is uneven;
- One key dominates histograms.

### Salting Hot Keys

Salting appends an auxiliary component to a key to split hot data across multiple buckets:

```text
Original key: customerId = C-1
Salted keys:
  (C-1, 0)
  (C-1, 1)
  (C-1, 2)
  (C-1, 3)
```

For joins, salting both sides independently causes records with different salts to miss each other. A common approach splits the hot large side across salt buckets, replicates matching records on the small side across all needed salt buckets, and joins on `(key, salt)`. Verify against duplicates and preserve output semantics.

Salting relieves a hot partition yet increases replicated data and can produce duplicates if misapplied. Restrict it to detected hot keys rather than enabling it globally.

### Two-Stage Aggregation

For sum/count, compute partial aggregates per `(key, salt)` first, then merge by the original key:

```mermaid
flowchart LR
    I["Events"] --> P["Partial aggregate by key + salt"]
    P --> R["Repartition by original key"]
    R --> F["Final aggregate by key"]
```

This suits combinable aggregates like sum, count, min/max (with sufficient state), and certain sketches. It does not apply directly to every computation, especially when preserving individual tuples or global ordering is required.

### Range Skew

Range partitioning can also skew when boundaries fail to reflect actual distributions. Use histograms, quantile boundaries, sampling, or adaptive repartitioning to pick better splits. If distributions shift heavily over time, update boundaries carefully.

## 12. Joins in Streaming Dataflows

Batch joins generally have finite inputs and finish upon reading everything. Stream joins receive continuous inputs, so operators must hold state and decide when a record can still match future data.

### Keyed Stream Joins

Two streams are partitioned by the same join key so events sharing a key reach the same operator instance. The operator stores state for both sides:

```mermaid
flowchart LR
    L["Left stream"] --> P1["Partition by key"]
    R["Right stream"] --> P2["Partition by key"]
    P1 --> J["Stateful join"]
    P2 --> J
    J --> O["Joined stream"]
    J <--> S[("Per-key join state")]
```

When a new event arrives on one side, the operator looks up matching events in the opposite side's state, emits outputs, and updates state.

### Windowed Joins and Time Bounds

When joining by key and time, enforce a time condition:

\[
left.time \in [right.time - \Delta_1,\ right.time + \Delta_2]
\]

For instance, joining clicks with impressions within a 5-minute window. Time bounds limit retained state and define which events are allowed to match.

Watermarks and allowed lateness govern when state can be cleaned up. Cleaning up too early drops matches for late events; keeping state too long causes unbounded state growth.

### Stream-Stream and Stream-Table Joins

| Join type | Typical state required | Notes |
| --- | --- | --- |
| Stream-stream | State for both streams keyed by key/window | Needs time bounds, watermarks, and cleanup |
| Stream-table | Reference table state or lookup service | Needs version/as-of semantics defined |
| Table-table changelog join | State for both tables plus retractions/updates | Must handle updates/deletes and changelog consistency |

In a stream-table join, if the dimension table changes, define which version an event sees: latest value, event-time as-of, or synchronized version. Otherwise, replaying the same event later can produce different output.

## 13. Graph Optimization Before and After Joins

Joins are expensive boundaries due to shuffles, state, and output amplification. Pre-join transformations can sharply lower cost:

### Filter Pushdown

Move filters closer to sources to cut records entering shuffles or hash tables:

```text
Less efficient:
  Orders -> Join -> Filter(status = "PAID")

Usually better:
  Orders -> Filter(status = "PAID") -> Join
```

Push filters past joins only when semantics stay intact. For outer joins, moving a post-join filter down to an input can alter unmatched row retention.

### Projection Pushdown

Keep only columns needed for the join and output:

```text
Before:
  orderId, customerId, amount, address, note, rawPayload, auditBlob

After projection:
  customerId, amount
```

Narrower payloads reduce network, memory, and hash table size. If output needs extra columns, keep them on the relevant branch or look them up post-join.

### Join Reordering

With multiple inner joins, the optimizer can reorder joins to shrink intermediate results. Example:

```text
(A join B) join C

may be cheaper as:

(B join C) join A
```

Choices depend on cardinality, selectivity, and cost. For outer joins, semi/anti joins, or side-effecting operations, do not reorder arbitrarily because semantics can change.

### Bloom Filters and Runtime Filtering

If a small side has a limited key set, the runtime can build a Bloom filter and send it to the large side's source/scan to reject non-matching keys early. This cuts bytes read and shuffled. Effectiveness depends on connector filter support and filter transmission cost.

## 14. Cost-Based and Adaptive Join Planning

Optimizers select strategies using statistics:

- Row counts and byte sizes;
- Distinct counts of join keys;
- Null fractions;
- Histograms or frequency distributions;
- Filter selectivity;
- Existing ordering/partitioning;
- Memory and parallelism;
- Network/shuffle cost.

Examples:

| Condition | Commonly considered strategy |
| --- | --- |
| One side very small after filtering | Broadcast hash join |
| Both sides large, equi-join | Repartitioned hash join |
| Large inputs already sorted or co-range-partitioned | Sort-merge join |
| One side small, other side indexed | Index nested-loop join |
| Tiny inputs or non-equi predicates | Nested-loop join |
| Continuous streams by key/window | Stateful keyed/window join |

### Statistics Can Be Wrong

Outdated statistics may fail to reflect new distributions, sudden tenant/key spikes, shifted filter selectivity, changed row sizes from schema/payload updates, or skew introduced after backfills.

Plans built on bad estimates can broadcast an oversized table or pick the wrong build side.

### Adaptive Query Execution

Some runtimes adjust plans once real data is observed:

- Measure partition sizes after shuffles;
- Switch strategies if the build side exceeds thresholds;
- Coalesce small partitions;
- Split skewed partitions;
- Re-optimize joins from runtime statistics.

Adaptive planning is not free. It can introduce extra stages/materializations, and not every runtime supports switching every join type mid-flight.

## 15. Example: Choosing a Strategy from Data Characteristics

Suppose we have:

```text
Orders after filter:
  80 million rows, 12 GB

Customers after projection:
  200 thousand rows, 18 MB

Workers:
  16

Join:
  Orders.customerId = Customers.customerId
```

Broadcast hash join is a strong candidate if 18 MB serialized fits comfortably within each worker's memory budget and the network handles distributing it. Each worker receives a copy of Customers, builds a hash table, and probes its local Orders partition—avoiding shuffling 12 GB of Orders.

If Customers grows to 8 GB, broadcast likely stops fitting. Repartitioned hash join will shuffle both sides by `customerId`, or sort-merge join if inputs are already sorted/partitioned appropriately. Compare network cost, memory, spills, and latency rather than picking by algorithm name.

If one `customerId` accounts for 30% of Orders, hash partitioning can create a hot partition. Address skew explicitly: salting with replication on the dimension side, or a skew-aware plan splitting the hot key. Broadcasting a small dimension does not eliminate a hot key if all orders for that key still run on a single partition.

## 16. Java Example: Key Partitioning and Local Hash Join

The example below illustrates partitioning string keys and performing a hash join within a partition. It does not implement network shuffles or a distributed scheduler.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Locale;

record Order(String orderId, String customerId, long amount) {}
record Customer(String customerId, String name) {}
record JoinedOrder(String orderId, String customerName, long amount) {}

final class JoinPartitioning {
    static String normalizeKey(String customerId) {
        return customerId == null
            ? null
            : customerId.trim().toLowerCase(Locale.ROOT);
    }

    static int partitionFor(String customerId, int partitionCount) {
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be positive");
        }
        String key = normalizeKey(customerId);
        if (key == null) {
            return 0; // Routing only; SQL equi-join still treats NULL as non-matching.
        }
        return Math.floorMod(key.hashCode(), partitionCount);
    }

    static List<JoinedOrder> localHashJoin(
        List<Order> orders,
        List<Customer> customers
    ) {
        Map<String, List<Customer>> build = new HashMap<>();
        for (Customer customer : customers) {
            String key = normalizeKey(customer.customerId());
            if (key == null) {
                continue;
            }
            build.computeIfAbsent(key, ignored -> new ArrayList<>()).add(customer);
        }

        List<JoinedOrder> output = new ArrayList<>();
        for (Order order : orders) {
            String key = normalizeKey(order.customerId());
            if (key == null) {
                continue;
            }
            List<Customer> matches = build.get(key);
            if (matches == null) {
                continue;
            }
            for (Customer customer : matches) {
                output.add(new JoinedOrder(
                    order.orderId(), customer.name(), order.amount()
                ));
            }
        }
        return output;
    }
}
```

Notes:

- Both inputs normalize keys identically. Lowercase only if key comparison semantics are case-insensitive; if keys are case-sensitive, lowercasing alters join results. All normalization must match join equality rules.
- Standard SQL equi-joins do not treat NULL as equal to NULL. Routing nulls to partition 0 does not mean null records join with each other; the join code skips them.
- If there are many null keys, do not funnel them all into partition 0 in production paths; filter them before partitioning or route to a separate null handler to avoid creating a hot partition.
- `String.hashCode()` suffices for a Java example; polyglot systems need stable, versioned partitioners and key encodings consistent across runtimes.
- The build side here is `customers`; if `customers` is larger than `orders`, swap roles or choose another algorithm.
- This code does not handle memory spills, duplicate suppression, outer joins, or network exchanges.

## 17. Reading Execution Plans and Verifying Decisions

An execution plan shows which strategy the optimizer picked and how data moves. Look for:

- Join type and join algorithm;
- Build/probe sides;
- Broadcast exchanges or hash repartitions;
- Sort stages and merges;
- Filters/projections before the join;
- Estimated rows/bytes vs. actual rows/bytes;
- Partition counts, skew, and spills;
- Intermediate output cardinality.

Example illustrative plan:

```text
HashJoin (customerId)
  Build: BroadcastExchange
    Project(customerId, name)
      Filter(active = true)
        Scan(Customers)
  Probe:
    HashPartition(orders.customerId)
      Filter(status = "PAID")
        Scan(Orders)
```

This illustrates a broadcast hash join plan; actual syntax varies by engine. Use `EXPLAIN`/`EXPLAIN ANALYZE` or your runtime's equivalent to verify estimates against actual measurements.

### Post-Execution Metrics

| Metric | What to inspect |
| --- | --- |
| Input rows/bytes per side | Do actual sizes match estimates? |
| Shuffle read/write bytes | Is too much data moving? |
| Broadcast size and time | Is the build side small enough? |
| Hash table size / memory peak | Risk of OOM or spill? |
| Spill bytes | Did the join exceed memory budget? |
| Rows output / input | Unusual output amplification? |
| Partition max/median | Skew or hot partitions? |
| Task duration p50/p95/max | Are a few stragglers dragging out the stage? |
| State size/retention for stream joins | Are cleanup and TTL effective? |

Never conclude a plan is good from one fast run. Test with representative data, realistic concurrency, and workloads featuring skew or backfills.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Broadcasting an oversized table | OOMs, network saturation | Measure byte size post-projection/filter; set thresholds |
| Shuffling both sides when already co-partitioned | Unnecessary network cost | Preserve partitioning properties and check compatibility |
| Partitioning on a non-join key | Matching keys scatter across workers | Repartition by join key or align upstream layout |
| Picking the larger side to build | Bloated hash table and spills | Build from the smaller side after filters/projections |
| Ignoring join cardinality | Output explosion | Estimate key frequencies and many-to-many matches |
| Skewed hash keys | Hot partitions and stragglers | Histograms, salting, or skew-aware plans |
| Using round-robin before keyed joins | Loses key colocation | Repartition by key before joining |
| Guessing range boundaries | Uneven partitions | Sampling/histograms and adaptive boundaries |
| Changing partition counts without migrating state | Wrong key ownership or repeated shuffles | Rescale protocols and versioned partition mappings |
| Incorrectly pushing filters past outer joins | Alters unmatched row semantics | Verify equivalence before rewriting |
| Stream joins without state cleanup | Unbounded state growth | Time bounds, watermarks, TTLs, and late-event policies |
| Relying on estimated rows without measuring actuals | Poor plans under stale statistics | `EXPLAIN ANALYZE` and refresh statistics |

## 19. Self-Check Exercises

**Question 1.** A 20 MB dimension table is joined with a 15 GB fact table across 12 workers. Which strategy should be considered first?

*Answer:* Broadcast hash join if 20 MB post-serialization/filtering fits within memory budgets and broadcast network cost is acceptable. It avoids shuffling the large fact table.

**Question 2.** Two large inputs undergo an equi-join on `customerId` and are not yet co-partitioned. What should be considered?

*Answer:* Repartition/hash-shuffle both sides by `customerId` and perform a local hash join; sort-merge join can also fit if inputs are already sorted or sorting cost is reasonable.

**Question 3.** Why is matching partition count alone insufficient for two inputs to join locally?

*Answer:* They must also share identical join key semantics, normalization, serialization, hash/partitioner logic, and key-to-partition mappings.

**Question 4.** One `customerId` accounts for 40% of orders. What problem does hash partitioning face?

*Answer:* The hot key concentrates on one partition and creates a straggler. You can salt the hot key with small-side replication or use a skew-aware strategy.

**Question 5.** When does sort-merge join outperform hash join?

*Answer:* When inputs are large, already sorted or cheaply sortable, memory cannot hold a hash table, and range/order partitioning fits.

**Question 6.** Why can a post-left-outer-join filter not always be pushed down to the right input?

*Answer:* Doing so can alter how unmatched left rows are retained and change outer join semantics. Equivalence must be proven first.

## Key Takeaways

**Join strategy governs how records match; partitioning strategy governs where data lands.** Nested-loop fits tiny inputs or index lookups; hash join excels for equi-joins when the build side fits in memory; sort-merge suits large sorted or cheaply sortable inputs; broadcast avoids shuffling a large side when the other side is genuinely small; repartition join brings both sides into matching key partitions; co-partitioning enables local joins when partitioners align.

Select join keys from business semantics, measure cardinalities and key distributions, shrink data via filters/projections before shuffling, address hot keys intentionally, and verify execution plans with actual metrics. For stream joins, add time bounds, watermarks, and state cleanup. A sound plan preserves semantics while balancing CPU, memory, network, state, and latency on real workloads.

## 7. Repartition Join and Key-Based Shuffle

If two inputs live across different partitions, the runtime can shuffle both by the same join key. All records sharing a key move to the same logical partition and join locally:

```mermaid
flowchart LR
    L["Left input"] --> HL["Partition by join key"]
    R["Right input"] --> HR["Partition by join key"]
    HL --> P1["Partition 1"]
    HR --> P1
    HL --> P2["Partition 2"]
    HR --> P2
    P1 --> J1["Local join"]
    P2 --> J2["Local join"]
```

This is the standard strategy for distributed hash joins when neither side is small enough to broadcast.

### Shuffle Cost

Shuffling typically requires serializing records, computing partition IDs, buffering and writing network frames, transmitting across the network, deserializing at destination workers, and spilling/backpressuring if downstream is slow.

Network cost can outweigh join CPU. Therefore, before shuffling:

1. Push filters near the source to eliminate unneeded records.
2. Project only columns required for joining and output.
3. Deduplicate if semantics allow.
4. Pick a well-distributed join key.
5. Reuse existing partitioning if compatible.

### When to Repartition Both Sides?

- Both inputs are large;
- Broadcasting is not safe;
- Both sides are not yet co-partitioned;
- The join is an equi-join;
- Data distributes reasonably evenly across keys.

If the join condition is a range or inequality, hash repartitioning on equality keys may not work; range partitioning, sort-merge, or specialized algorithms may be required.

## 8. Co-Partitioning and Local Joins

Two inputs are co-partitioned when identical join key values always reside in the same logical partition on both sides. The runtime can then execute a local join without reshuffling all data.

For co-partitioning to be genuinely compatible, both sides must share:

- Identical join keys or equivalent key expressions;
- Key normalization and serialization rules;
- Hash functions or partitioner semantics;
- Partition counts and key-to-partition mappings;
- Null handling and collation if applicable;
- Compatible partitioning metadata versions.

Matching partition count alone is insufficient. If both sides use different hash functions or key encodings, identical keys can still land on different workers.

### Example

```text
Orders partitioned by hash(customerId), 64 partitions
Payments partitioned by hash(customerId), 64 partitions

For customerId = C-17:
  Orders -> partition 12
  Payments -> partition 12

Join can run locally on partition 12
```

If Payments is partitioned by `paymentId`, related records can sit in different partitions. The runtime must repartition Payments by `customerId` before joining.

### Conditional Partitioning Reuse

Partitioning can survive `map`/`filter` if the operator does not alter the join key and the runtime preserves partitioning metadata. If a `map` transforms the key, prior partitioning becomes invalid. If `filter` only drops records, key-based partitioning generally stays valid.

A good optimizer tracks partitioning properties per node to avoid redundant shuffles. Yet partitioning metadata is only valid if every operator actually upholds that contract.

## 9. Partitioning Strategies

| Strategy | Distribution method | Suitable for | Limitations |
| --- | --- | --- | --- |
| Hash partitioning | Hashes key to select partition | Equi-joins, group-bys, keyed state | Hot keys cause skew; does not preserve order |
| Range partitioning | Splits value domain into ranges | Sort-merge, range queries, ordered processing | Skewed boundaries create uneven partitions |
| Round-robin | Rotates records across partitions | Load balancing when key colocation is unneeded | Same key can spread across partitions |
| Random | Picks partition randomly | Load spreading without deterministic key placement | No guarantee identical keys colocate |
| Broadcast | Replicates data to all partitions | Small dimension/build sides | Costly memory and network on large data |
| Custom partitioning | Business rules or custom routing | Multi-tenancy, locality, hot-key handling | Complex; must maintain compatibility and avoid skew |

### Hash Partitioning

With N partitions:

\[
partition = floorMod(hash(key), N)
\]

Hash partitioning keeps records sharing a key in the same partition, suiting equi-joins and per-key aggregation. Hash quality and key distribution determine load balance.

### Range Partitioning

Range partitioning splits keys along boundaries, for example:

```text
Partition 0: customerId < "D"
Partition 1: "D" <= customerId < "M"
Partition 2: "M" <= customerId < "T"
Partition 3: customerId >= "T"
```

Range partitioning helps when ordering or merging value ranges is needed. However, alphabetical boundaries do not guarantee equal data volumes. Choose boundaries from histograms, samples, or actual statistics.

### Round-Robin and Random

These strategies distribute load without preserving key locality. They suit stateless processing or stages preceding a subsequent repartition. Never use them as final partitioning for keyed joins without inter-partition data exchange.

## 10. Choosing Partition Keys and Partition Counts

Partition keys should mirror the unit of data processed together. For joining orders and payments on `customerId`, partitioning by `customerId` usually makes sense. Picking `orderId` scatters payments belonging to one customer, forcing extra shuffles at join time.

### Key Selection Criteria

- Appears in join or group-by conditions;
- Has sufficient cardinality to spread load;
- Distributes reasonably evenly;
- Remains stable over time with consistent serialization;
- Does not unintentionally expose or concentrate sensitive data;
- Aligns with source/storage locality if beneficial.

Composite keys may be needed—such as `(tenantId, customerId)` if `customerId` is unique only per tenant. Yet adding `tenantId` can break co-partitioning with streams that only carry `customerId`; align key definitions on both sides.

### Partition Count

Too few partitions:

- Underutilizes workers and cores;
- Large partitions create memory pressure;
- One slow task drags out the entire job.

Too many partitions:

- Increases metadata, scheduler, and network connection overhead;
- Spawns many small tasks with high startup cost;
- Multiplies files/buckets and merge overhead;
- May create many empty partitions.

Choose partition counts from real parallelism, data sizes, per-task memory, network throughput, core counts, and skew. No single count fits all workloads.

### Changing Partition Counts

With simple modulo hashing, changing `N` remaps most keys:

\[
hash(key) \bmod N_{old}
\ne
hash(key) \bmod N_{new}
\]

Thus, rescaling may require shuffling or migrating state. Using consistent hashing, virtual buckets, or key groups can reduce state movement, though metadata and ownership handoff protocols are still required.

## 11. Data Skew and Hot Keys

Data skew occurs when record counts or data sizes vary sharply across partitions. A hot key is one or a few keys whose frequency far exceeds the rest.

Example:

```text
Partition 0: 1.2 million rows
Partition 1: 1.1 million rows
Partition 2: 1.3 million rows
Partition 3: 28 million rows  <- hot key concentration
```

Even with 64 workers, a very hot key still funnels into one partition because semantics require matching or updating records sharing a key together.

### Skew Indicators

- One task shows far higher input bytes/records than others;
- One partition finishes slowly while others sit idle;
- Hash buckets or state sizes are heavily lopsided;
- Join output concentrates on a few keys;
- Shuffle read/write distribution is uneven;
- One key dominates histograms.

### Salting Hot Keys

Salting appends an auxiliary component to a key to split hot data across multiple buckets:

```text
Original key: customerId = C-1
Salted keys:
  (C-1, 0)
  (C-1, 1)
  (C-1, 2)
  (C-1, 3)
```

For joins, salting both sides independently causes records with different salts to miss each other. A common approach is:

1. Split the hot large side across multiple salt buckets;
2. Replicate matching records on the small side to all required salt buckets;
3. Join on `(key, salt)`;
4. Verify against duplicates and preserve output semantics.

Salting relieves a hot partition yet increases replicated data and can produce duplicates if misapplied. Restrict it to detected hot keys rather than enabling it globally.

### Two-Stage Aggregation

For sum/count, compute partial aggregates per `(key, salt)` first, then merge by the original key:

```mermaid
flowchart LR
    I["Events"] --> P["Partial aggregate by key + salt"]
    P --> R["Repartition by original key"]
    R --> F["Final aggregate by key"]
```

This suits combinable aggregates like sum, count, min/max (with sufficient state), and certain sketches. It does not apply directly to every computation, especially when preserving individual tuples or global ordering is required.

### Range Skew

Range partitioning can also skew when boundaries fail to reflect actual distributions. Use histograms, quantile boundaries, sampling, or adaptive repartitioning to pick better splits. If distributions shift heavily over time, update boundaries carefully.

## 12. Joins in Streaming Dataflows

Batch joins generally have finite inputs and finish upon reading everything. Stream joins receive continuous inputs, so operators must hold state and decide when a record can still match future data.

### Keyed Stream Joins

Two streams are partitioned by the same join key so events sharing a key reach the same operator instance. The operator stores state for both sides:

```mermaid
flowchart LR
    L["Left stream"] --> P1["Partition by key"]
    R["Right stream"] --> P2["Partition by key"]
    P1 --> J["Stateful join"]
    P2 --> J
    J --> O["Joined stream"]
    J <--> S[("Per-key join state")]
```

When a new event arrives on one side, the operator looks up matching events in the opposite side's state, emits outputs, and updates state.

### Windowed Joins and Time Bounds

When joining by key and time, enforce a time condition:

\[
left.time \in [right.time - \Delta_1,\ right.time + \Delta_2]
\]

For instance, joining clicks with impressions within a 5-minute window. Time bounds limit retained state and define which events are allowed to match.

Watermarks and allowed lateness govern when state can be cleaned up. Cleaning up too early drops matches for late events; keeping state too long causes unbounded state growth.

### Stream-Stream and Stream-Table Joins

| Join type | Typical state required | Notes |
| --- | --- | --- |
| Stream-stream | State for both streams keyed by key/window | Needs time bounds, watermarks, and cleanup |
| Stream-table | Reference table state or lookup service | Needs version/as-of semantics defined |
| Table-table changelog join | State for both tables plus retractions/updates | Must handle updates/deletes and changelog consistency |

In a stream-table join, if the dimension table changes, define which version an event sees: latest value, event-time as-of, or synchronized version. Otherwise, replaying the same event later can produce different output.

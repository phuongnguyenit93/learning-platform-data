# Pushing Processing Near Data When Appropriate

## 1. The Problem: Computation Is Cheap, Moving Data Is Expensive

In the **DATA_PROCESSING** module, learners design pipelines for normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections/Stream API, spanning batch, streaming, and distributed processing. Across multiple machines, execution time is not merely total CPU operations. **Reading from storage, transferring over the network, decoding, shuffling across workers, and writing outputs** can dominate total cost.

Suppose a report requires total revenue and valid order count by `(tenantId, region)` for one day. The source holds **100 million order rows** distributed across multiple partitions. Pulling every row to one machine to filter and `groupBy` ships canceled orders and unused fields over the network. If the source can **filter, project columns, and sum `(sum,count)` at each partition**, only small **local summaries** need to travel to the merge stage.

That is the idea behind **moving processing near data** (*compute near data*, *data locality*, *pushdown*, *map-side aggregation*). "Near" can mean in the same process, on the same node, in the same data partition, inside the database engine, or simply reducing bytes sent over a slow network link. It **does not necessarily** mean running code directly on the machine holding the physical disk.

**Goal:** know which operations can execute locally without **changing semantics**, how to calculate data-transfer cost, when shuffling/broadcasting is mandatory, and why locality optimizations must never compromise correctness, recoverability, or tenant isolation.

### 1.1. Design Questions

Before deciding where to place an operator, answer:

1. **Where does the data live?** Database, object storage, log partition, local cache, or state store?
2. **Which fields/keys does the operation need?** Can filtering/projection/grouping happen before moving data?
3. **Can the operation split by partition and merge?** Or does it require global ordering or transactions?
4. **How much smaller is the local output than the input?** Measure **bytes after serialization/compression**, not row count alone.
5. **Is running near the source expensive?** Will it slow down a database or hurt critical workloads?
6. **Is the result reproducible?** Do partitions share the same snapshot/cut, schema, rule version, keys, and error policy?
7. **What happens on retry or rebalance?** Could an old partial be added a second time?

## 2. Distinguishing Data Locality, Pushdown, and Partitioning

| Concept | Meaning | Example |
| --- | --- | --- |
| **Data locality** | Prefer running where data resides or access is cheap | Task reads a shard on the node holding the block |
| **Predicate pushdown** | Push filter predicates down to the source | `WHERE status='CONFIRMED'` evaluated by the DB/storage reader |
| **Projection pushdown** | Read/transfer only needed columns | Fetch `tenant_id,region,amount_cents` instead of full JSON payloads |
| **Partition pruning** | Skip partitions outside the query scope | Read only the required business-date partition |
| **Map-side combine / partial aggregation** | Aggregate before shuffling | Each worker computes `(sum,count)` by region, then merges |
| **Colocated join** | Both join sides are partitioned compatibly for local matching | Orders and customer snapshots co-sharded by `(tenantId,customerId)` |
| **Broadcast join** | Send small reference table to workers holding large facts | Distribute small region catalog to order-processing workers |
| **Shuffle / repartition** | Transfer data to group related keys at reducers | Repartition by join key or `GroupKey` |
| **Data skipping / statistics** | Use metadata to avoid reading irrelevant blocks | Min/max, bloom filters, column stats when supported by the engine |

These techniques **complement each other** but are not synonymous. For instance, a job may still have to shuffle global `GroupKey` totals, yet **filtering + local aggregation before shuffle** can cut bytes sent dramatically.

Never claim any arbitrary engine always supports every form of pushdown. Actual capability depends on **connector, file format, indexes, query optimizer, source, and engine version**. Reading an entire file and filtering inside a worker is not storage-layer predicate pushdown, even though filtering occurs before merge.

## 3. Cost Model: Avoiding Unnecessary Data Movement

An approximate pipeline time model is:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{scan}}+T_{\mathrm{localCPU}}
+T_{\mathrm{network}}+T_{\mathrm{shuffle}}
+T_{\mathrm{merge}}+T_{\mathrm{sink}}+T_{\mathrm{coordination}}.
\]

Components **can overlap** via pipelined execution engines, so never treat this as an exact physical sum. It helps locate **bottlenecks** instead of looking solely at CPU core counts.

Let:

- `N`: physical input rows;
- `s`: selectivity kept after filtering, `0 ≤ s ≤ 1`;
- `W_full`: average bytes per row when transferred in full;
- `W_projected`: average bytes per row with only required columns;
- `P`: number of partitions;
- `K_p`: distinct group keys present in partition `p`;
- `W_partial`: average bytes per aggregated partial entry.

If every row is centralized before processing, raw network volume is roughly:

\[
B_{\mathrm{raw}}\approx N W_{\mathrm{full}}.
\]

If filtered + projected before transfer:

\[
B_{\mathrm{filtered}}\approx sN W_{\mathrm{projected}}.
\]

If aggregated at the source and only partials are transferred:

\[
B_{\mathrm{partial}}\approx
\left(\sum_{p=1}^{P}K_p\right)W_{\mathrm{partial}}.
\]

These formulas are **estimates at the chosen transfer boundary**, excluding framing, protocol overhead, compression, replication, retries, metadata, or read cost on source nodes. `W_partial > W_projected` is possible because partials carry keys and state; fewer **entries** does not automatically mean fewer **bytes**.

### 3.1. Conditional Quantitative Example

Suppose a snapshot has **10 million rows**, averaging **500 bytes** in full form:

- Moving raw data: roughly **5 GB** (decimal units).
- After filtering **20%** selectivity and projecting to **80 bytes/row**: roughly **160 MB**.
- Across 20 partitions with 100 groups per partition: at most **2,000 partial entries**. At an assumed **200 bytes/entry**, roughly **0.4 MB** of partials.

These are **illustrative hypothetical numbers**, not benchmarks or actual predictions for a specific connector. Measure actual bytes after serialization/compression. To evaluate true ROI, include **source CPU, RAM, spill, and I/O cost**. A heavily loaded OLTP database may be a poor place to push expensive aggregates even if it saves network bytes.

### 3.2. When Does Local Combine Help Little?

If every record has a distinct `GroupKey`, `K_p ≈ N_p`; total partial entries roughly equal retained rows. Building local maps and then merging can **increase memory and CPU** without meaningfully shrinking network traffic.

If a hot group accounts for 80% of input, local combine usually cuts many rows before shuffle. Still, the reducer can face a **hot key**, and upstream joins/state before combine can still bottleneck.

**Decide from measurements:** bytes scanned, bytes read from remote storage, bytes shuffled, row selectivity, cardinality, near-source CPU, spill, p95/p99 task duration, skew, and sink latency.

## 4. Step 1: Reducing Data Read — Partition Pruning

**Partition pruning** skips irrelevant partitions based on partition keys/metadata.

Suppose an orders table is partitioned by `business_date` and `tenant_id`:

~~~text
orders/
  business_date=2026-11-28/tenant_id=A/...
  business_date=2026-11-29/tenant_id=A/...
  business_date=2026-11-29/tenant_id=B/...
  business_date=2026-11-30/tenant_id=A/...
~~~

If a report covers only tenant A on `2026-11-29`, a reader with accurate metadata reads only the matching folder instead of scanning all dates/tenants.

**Correctness condition:** partition keys must follow the exact same business definition and use the right source version. If the business day uses `Asia/Ho_Chi_Minh` while storage partitions by UTC day, reading a single UTC partition drops data around midnight boundaries.

For example, Nov 29, 2026 in Vietnam time spans this UTC interval:

~~~text
[2026-11-28T17:00:00Z,
 2026-11-29T17:00:00Z)
~~~

When storage is partitioned by **UTC day**, you must scan **both Nov 28 and Nov 29 UTC** and filter precisely; never pick only `utc_date=2026-11-29` and assume completeness.

### 4.1. Reading Metadata Instead of Scanning Values

Some systems support skipping via indexes, statistics, or bloom filters. For instance, a block containing only `region=HN` can be skipped for `region=HCM` if metadata is **accurate and valid**. However, a bloom filter only tests **possible existence** (subject to false positives) and must never be used as proof to drop unverified data outside its guarantees.

Not all formats or connectors support pruning; when absent, a query may still scan everything and filter in the compute engine.

## 5. Step 2: Predicate and Projection Pushdown

### 5.1. Predicate Pushdown

When a source supports filtering, request **only rows satisfying source-known conditions**:

~~~sql
SELECT tenant_id, region, amount_cents
FROM orders_snapshot
WHERE business_date = DATE '2026-11-29'
  AND status = 'CONFIRMED';
~~~

The source applies `status='CONFIRMED'` before sending rows. If only 30% of orders are confirmed, this cuts rows sent to the application substantially.

Pushdown is safe **only when filter semantics match** on both sides:

- Are `NULL` and **missing fields** handled identically per the business contract?
- Do string comparisons share **collation, case sensitivity, and Unicode normalization**?
- Are timezone/timestamp conversions consistent?
- Are monetary fields in the same **unit, scale, and currency**?
- Does the filter depend on an upstream **normalization, dedup, join, or latest-revision selection**?

### 5.2. Never Push Filters Before Current-State Resolution If Semantics Break

Suppose one order has two revisions:

~~~text
DH01 v1: status=CONFIRMED, amount=10000
DH01 v2: status=CANCELED,  amount=10000
~~~

If the report asks for **currently CONFIRMED orders**, the right pipeline **picks the authoritative revision first**, then filters by status. Pushing `WHERE status='CONFIRMED'` down to the **raw changelog** discards v2, keeps v1, and resurrects a canceled order.

**Pushdown is valid only if the transformation preserves contract results.** If the source provides a snapshot table with one latest row per order, filtering at the source can be safe; if the source is a multi-revision CDC event log, build current state or use an equivalent mechanism before filtering.

### 5.3. Projection Pushdown

A source row may contain shipping addresses, JSON blobs, descriptions, audit fields, and large metadata. If the report needs only `tenantId`, `region`, `amountCents`, and eligibility fields, **select only the needed columns**.

Yet never prune fields **too early**:

| Downstream Purpose | Fields That Must Be Retained Until That Step Completes |
| --- | --- |
| Event dedup | `sourceId,eventId` or authoritative identity key |
| Latest-revision selection | `entityKey,revision,sourceOrder,tombstone` |
| Dimension join | Full join keys and as-of/version rules |
| Currency conversion | `amount,currency,rateDate/referenceVersion` |
| Event-time windows | `eventTime` and timezone/window policy |
| Audit/reconciliation | `sourcePosition,ruleVersion` or equivalent lineage |

**Premature projection** turns business bugs into unrecoverable data loss. An effective pipeline retains required columns **until after the last step that uses them**, then trims the payload.

## 6. Step 3: Local Aggregation Before Shuffle

When each row in a snapshot is already a **unique observation unit**, many aggregations can run per partition:

\[
Local_p(g)=(\sum_{r\in p,group(r)=g}amount(r),
             \#\{r\in p\mid group(r)=g\})
\]

Then merge:

\[
Global(g)=\bigoplus_{p}Local_p(g)
\]

with:

\[
(s_1,n_1)\oplus(s_2,n_2)=(s_1+s_2,n_1+n_2).
\]

**Sum/count addition has identity `(0,0)` and is associative** when non-overflowing or using exact numeric types. Thus worker count or merge-tree shape can vary while yielding the exact same **business values**.

Never take the **average of local averages**. Keep `(sum,count)`, and compute `sum/count` after merging. When partials have unequal record counts, averaging averages is not the global average.

### 6.1. Crucial Condition: Partitions Must Not Double-Count

If the same order `(tenantId,orderId)` appears on two partitions (via retries, copies, or join fan-out), summing independently on each partition **duplicates it on merge**. Algebraic merge correctness does not replace **selecting one authoritative entity/version**.

One of these mechanisms is required:

1. Input snapshot already guarantees **one row per entity**.
2. Hash repartition by entity key and **dedup/pick max revision** before local aggregation.
3. Changelog provides `before/after` pairs and idempotent deltas with full retraction info.
4. State store / source-sink protocol handles updates with equivalent guarantees.

A hard step like **global dedup** may demand a shuffle even when trying to minimize data movement. **Never sacrifice correctness for "zero shuffle."**

### 6.2. Illustrative SQL Pattern

When a source engine supports semantically valid aggregate pushdown:

~~~sql
SELECT tenant_id, region,
       SUM(amount_cents) AS sum_cents,
       COUNT(*) AS order_count
FROM current_orders
WHERE business_date = DATE '2026-11-29'
  AND status = 'CONFIRMED'
GROUP BY tenant_id, region;
~~~

Here `current_orders` is assumed to be a **current-state table with exactly one row per order**. `COUNT(*)` counts all confirmed orders including zero-amount ones, unlike `COUNT(amount_cents)` when amounts can be `NULL`. If amounts are nullable, specify **filtering vs. treating null as 0** before computing averages.

Never assume SQL automatically executes near storage: the query optimizer may pick a different plan, data may sit in object storage decoupled from compute, or the source may lack aggregate pushdown.

## 7. Hands-On Example: Three Partitions Building a Regional Report

Suppose **one current snapshot** has three physical partitions. Every `(tenantId,orderId)` appears once across the **entire snapshot**, with amounts in **cents**.

| Partition | tenant | orderId | region | amountCents | status |
| --- | --- | --- | --- | ---: | --- |
| P0 | A | DH01 | HCM | 10000 | CONFIRMED |
| P0 | A | DH02 | HCM | 20000 | CANCELED |
| P0 | B | DH01 | HN | 5000 | CONFIRMED |
| P0 | A | DH03 | HCM | 0 | CONFIRMED |
| P1 | A | DH04 | HCM | 7000 | CONFIRMED |
| P1 | B | DH02 | HN | 3000 | CONFIRMED |
| P1 | A | DH05 | DN | 12000 | CONFIRMED |
| P1 | B | DH03 | HN | 4000 | CANCELED |
| P2 | A | DH06 | DN | 8000 | CONFIRMED |
| P2 | B | DH04 | HCM | 6000 | CONFIRMED |
| P2 | A | DH07 | HCM | 1000 | CONFIRMED |
| P2 | B | DH05 | HN | 2000 | CONFIRMED |

There are **12 physical rows**; **10 CONFIRMED orders**; 2 CANCELED orders excluded from the report.

### 7.1. Local Results per Partition

| Partition | GroupKey | Sum | Count |
| --- | --- | ---: | ---: |
| P0 | (A,HCM) | 10000 | 2 |
| P0 | (B,HN) | 5000 | 1 |
| P1 | (A,HCM) | 7000 | 1 |
| P1 | (B,HN) | 3000 | 1 |
| P1 | (A,DN) | 12000 | 1 |
| P2 | (A,DN) | 8000 | 1 |
| P2 | (B,HCM) | 6000 | 1 |
| P2 | (A,HCM) | 1000 | 1 |
| P2 | (B,HN) | 2000 | 1 |

Each worker sends only its partials. For this small dataset:

~~~text
Physical rows read:                     12
Eligible rows after CONFIRMED filter:   10
Local partial entries to merge:          9
Global GroupKeys:                        4
~~~

**Nine partial entries do not guarantee fewer bytes than ten projected rows.** These are **logical unit counts**; measure serialization/compression when assessing network cost. With millions of rows sharing group keys, local combine savings become dramatic.

### 7.2. Final Results

| GroupKey | Sum | Count |
| --- | ---: | ---: |
| (A,DN) | 20000 | 2 |
| (A,HCM) | 18000 | 4 |
| (B,HCM) | 6000 | 1 |
| (B,HN) | 10000 | 3 |
| **Total** | **54000** | **10** |

Order A/DH03 with amount 0 still increments A/HCM `count` by one. Two tenants sharing `orderId=DH01` stay separate thanks to the full entity key.

## 8. Java 17: Simulating Source-Side Filtering, Local Combine, and Safe Merge

The example below uses Java Collections and Stream API inside **a single JVM** to simulate three partitions stored on three different nodes.

- **Baseline:** send all records to a central processor, then filter/aggregate.
- **Near-data:** each partition filters, keeps only required fields, and builds a local `Map<GroupKey,Totals>`; the coordinator merges partials.
- **Idempotent partition merge:** if the same partition resends the **exact same partial**, count it once. If the same partition ID sends **different content**, report a conflict.
- **Coverage:** reject results missing a partition or containing an unexpected partition outside the snapshot.
- **Correctness:** compare near-data results against the baseline and reconcile total amount and order count.

**Demo scope:** data already resides in an in-RAM `List`. "Sending over the network" is measured only by **logical row/entry counts**. There are no RPCs, storage nodes, planners, checkpoints, or real sink transactions. Uniqueness validation uses a snapshot-wide `HashSet` for clarity; in large distributed systems, replace with a **source contract** or an authoritative repartition/dedup stage.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class NearDataAggregationExample {
    private NearDataAggregationExample() {}

    enum Status { CONFIRMED, CANCELED }

    public record Order(
            String tenantId,
            String orderId,
            String region,
            long amountCents,
            Status status) {}

    public record OrderKey(String tenantId, String orderId) {}
    public record GroupKey(String tenantId, String region) {}

    public record Totals(long sumCents, long count) {
        public Totals plus(Totals other) {
            Objects.requireNonNull(other, "other");
            return new Totals(
                    Math.addExact(sumCents, other.sumCents()),
                    Math.addExact(count, other.count()));
        }
    }

    public record Partition(
            String id, List<Order> rows) {
        public Partition {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid part ID");
            }
            rows = List.copyOf(
                    Objects.requireNonNull(rows, "rows"));
        }
    }

    public record Snapshot(
            String id, List<Partition> partitions) {
        public Snapshot {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("Invalid snapshot ID");
            }
            partitions = List.copyOf(
                    Objects.requireNonNull(partitions, "partitions"));
        }
    }

    // Partial is tied to source cut + rule version + part ID.
    public record Partial(
            String snapshotId,
            String ruleVersion,
            String partitionId,
            Map<GroupKey, Totals> grouped,
            long acceptedRows) {
        public Partial {
            grouped = Map.copyOf(
                    Objects.requireNonNull(grouped, "grouped"));
            if (acceptedRows < 0) {
                throw new IllegalArgumentException(
                        "Negative accepted row count");
            }
        }
    }

    private static final Totals ZERO = new Totals(0L, 0L);
    private static final Comparator<GroupKey> GROUP_ORDER =
            Comparator.comparing(GroupKey::tenantId)
                      .thenComparing(GroupKey::region);

    private static void requireText(String s, String field) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing " + field);
        }
    }

    private static void validate(Snapshot snapshot) {
        Objects.requireNonNull(snapshot, "snapshot");
        Set<String> partIds = new HashSet<>();
        Set<OrderKey> orderIds = new HashSet<>();

        for (Partition part : snapshot.partitions()) {
            if (!partIds.add(part.id())) {
                throw new IllegalArgumentException(
                        "Duplicate partition: " + part.id());
            }

            for (Order order : part.rows()) {
                requireText(order.tenantId(), "tenant");
                requireText(order.orderId(), "orderId");
                requireText(order.region(), "region");
                Objects.requireNonNull(order.status(), "status");
                if (order.amountCents() < 0) {
                    throw new IllegalArgumentException(
                            "Negative order amount");
                }

                OrderKey key = new OrderKey(
                        order.tenantId(), order.orderId());
                if (!orderIds.add(key)) {
                    throw new IllegalArgumentException(
                            "Duplicate entity across snapshot: " + key);
                }
            }
        }
    }

    private static boolean eligible(Order order) {
        return order.status() == Status.CONFIRMED;
    }

    private static GroupKey group(Order order) {
        return new GroupKey(
                order.tenantId(), order.region());
    }

    private static SortedMap<GroupKey, Totals> ordered(
            Map<GroupKey, Totals> values) {
        SortedMap<GroupKey, Totals> copy =
                new TreeMap<>(GROUP_ORDER);
        copy.putAll(values);
        return Collections.unmodifiableSortedMap(copy);
    }

    // Equivalent to "bringing all rows to the center".
    public static SortedMap<GroupKey, Totals> centralized(
            Snapshot snapshot) {
        validate(snapshot);

        Map<GroupKey, Totals> values = new HashMap<>();
        for (Partition partition : snapshot.partitions()) {
            for (Order order : partition.rows()) {
                if (!eligible(order)) continue;

                values.merge(
                        group(order),
                        new Totals(order.amountCents(), 1),
                        Totals::plus);
            }
        }
        return ordered(values);
    }

    // A source worker processes one local partition.
    private static Partial localAggregate(
            String snapshotId,
            String ruleVersion,
            Partition partition) {
        Map<GroupKey, Totals> values = partition.rows().stream()
                .filter(NearDataAggregationExample::eligible)
                .collect(Collectors.groupingBy(
                        NearDataAggregationExample::group,
                        HashMap::new,
                        Collectors.reducing(
                                ZERO,
                                order -> new Totals(
                                        order.amountCents(), 1L),
                                Totals::plus)));

        long accepted = values.values().stream()
                .mapToLong(Totals::count)
                .reduce(0L, Math::addExact);

        return new Partial(
                snapshotId, ruleVersion, partition.id(),
                values, accepted);
    }

    public static List<Partial> computeLocal(
            Snapshot snapshot, String ruleVersion) {
        validate(snapshot);
        requireText(ruleVersion, "ruleVersion");

        List<Partial> partials = new ArrayList<>();
        for (Partition partition : snapshot.partitions()) {
            partials.add(localAggregate(
                    snapshot.id(), ruleVersion, partition));
        }
        return List.copyOf(partials);
    }

    // Coordinator receives results that may be resent.
    // Only one partial is accepted per logical partition.
    public static SortedMap<GroupKey, Totals> mergeCommitted(
            String snapshotId,
            String ruleVersion,
            Set<String> expectedPartitions,
            List<Partial> received) {

        requireText(snapshotId, "snapshotId");
        requireText(ruleVersion, "ruleVersion");
        Objects.requireNonNull(expectedPartitions,
                "expectedPartitions");
        Objects.requireNonNull(received, "received");

        Map<String, Partial> committedByPart = new HashMap<>();

        for (Partial part : received) {
            if (!snapshotId.equals(part.snapshotId())
                    || !ruleVersion.equals(part.ruleVersion())
                    || !expectedPartitions.contains(
                            part.partitionId())) {
                throw new IllegalArgumentException(
                        "Unexpected partial: " + part.partitionId());
            }

            Partial previous =
                    committedByPart.putIfAbsent(
                            part.partitionId(), part);
            if (previous != null && !previous.equals(part)) {
                throw new IllegalStateException(
                        "Conflicting partition partial: "
                                + part.partitionId());
            }
        }

        if (!committedByPart.keySet()
                .equals(expectedPartitions)) {
            throw new IllegalStateException(
                    "Missing committed partitions");
        }

        Map<GroupKey, Totals> combined = new HashMap<>();
        for (Partial partial : committedByPart.values()) {
            for (var entry : partial.grouped().entrySet()) {
                combined.merge(
                        entry.getKey(),
                        entry.getValue(),
                        Totals::plus);
            }
        }
        return ordered(combined);
    }

    private static List<Order> sampleP0() {
        return List.of(
                new Order("A","DH01","HCM",10000,
                        Status.CONFIRMED),
                new Order("A","DH02","HCM",20000,
                        Status.CANCELED),
                new Order("B","DH01","HN",5000,
                        Status.CONFIRMED),
                new Order("A","DH03","HCM",0,
                        Status.CONFIRMED));
    }

    private static List<Order> sampleP1() {
        return List.of(
                new Order("A","DH04","HCM",7000,
                        Status.CONFIRMED),
                new Order("B","DH02","HN",3000,
                        Status.CONFIRMED),
                new Order("A","DH05","DN",12000,
                        Status.CONFIRMED),
                new Order("B","DH03","HN",4000,
                        Status.CANCELED));
    }

    private static List<Order> sampleP2() {
        return List.of(
                new Order("A","DH06","DN",8000,
                        Status.CONFIRMED),
                new Order("B","DH04","HCM",6000,
                        Status.CONFIRMED),
                new Order("A","DH07","HCM",1000,
                        Status.CONFIRMED),
                new Order("B","DH05","HN",2000,
                        Status.CONFIRMED));
    }

    public static void main(String[] args) {
        Snapshot snapshot = new Snapshot(
                "orders-cut-2026-11-29-v1",
                List.of(
                        new Partition("P0", sampleP0()),
                        new Partition("P1", sampleP1()),
                        new Partition("P2", sampleP2())));

        var baseline = centralized(snapshot);
        var partials = computeLocal(
                snapshot, "summary-rule-v1");

        Set<String> expected =
                Set.of("P0", "P1", "P2");

        // A P0 retry resends the identical partial.
        List<Partial> delivered = new ArrayList<>(partials);
        delivered.add(partials.get(0));

        var merged = mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                expected, delivered);

        if (!baseline.equals(merged)) {
            throw new AssertionError(
                    "Local aggregation changed result");
        }

        long physical = snapshot.partitions().stream()
                .mapToLong(p -> p.rows().size()).sum();
        long eligible = partials.stream()
                .mapToLong(Partial::acceptedRows).sum();
        long entries = partials.stream()
                .mapToLong(p -> p.grouped().size()).sum();

        Totals all = merged.values().stream()
                .reduce(ZERO, Totals::plus);

        System.out.println("Equivalent="
                + baseline.equals(merged));
        System.out.printf(
                "Rows: raw=%d, eligible=%d, "
                        + "partialEntries=%d, resultGroups=%d%n",
                physical, eligible, entries, merged.size());

        merged.forEach((key, value) ->
                System.out.printf("%s/%s: %s%n",
                        key.tenantId(), key.region(), value));

        System.out.println("ALL=" + all);
        if (physical != 12L || eligible != 10L
                || entries != 9L
                || all.sumCents() != 54000L
                || all.count() != 10L) {
            throw new AssertionError("Reconciliation failed");
        }
    }
}
~~~

### 8.1. Expected Output

~~~text
Equivalent=true
Rows: raw=12, eligible=10, partialEntries=9, resultGroups=4
A/DN: Totals[sumCents=20000, count=2]
A/HCM: Totals[sumCents=18000, count=4]
B/HCM: Totals[sumCents=6000, count=1]
B/HN: Totals[sumCents=10000, count=3]
ALL=Totals[sumCents=54000, count=10]
~~~

**Ordering note:** `TreeMap` uses a comparator on `tenantId` then `region` for stable display. Exactness of `sum/count` **does not depend on partial order** without overflow and duplicate inputs; however, output needs deterministic ordering when used for diffs or line-by-line reproducible reports.

### 8.2. Why This Code Is Not a Distributed Engine

Each `Partition` here is just a `List` object inside the same JVM. There is no network, remote storage, data placement, concurrency, source transactions, checkpoints, or durable sinks. The program demonstrates the **semantics** of filtering/aggregating at partitions and then merging.

`validate` uses a `HashSet<OrderKey>` in one place to detect snapshot-wide duplicates. That is a **reference check**, not a scalable solution for billions of orders. If a real snapshot lacks uniqueness guarantees, you need **repartitioning by `OrderKey`**, dedup state, or a source providing an accurate current-state table.

`mergeCommitted` uses an in-RAM map to **simulate** picking one partial per partition ID. It does not protect against crashes/retries across multiple processes. Production needs a durable registry/commit log, per-attempt staging, and single-partial selection by stable key. Even when values match, an old attempt can still overwrite a newer result version without fencing/versioned publication.

### 8.3. Java Stream API Is Computation, Not a Placement Policy

`Collectors.groupingBy(..., reducing(...))` expresses **how to aggregate**, not an instruction to execute on the node holding data. `parallelStream()` is likewise parallel execution **within one JVM**, creating neither network shuffles nor distributed state across machines.

To genuinely push computation to the source, you need appropriate query plans/connectors, remote execution, or workers co-located near partitions. Inspect the **physical plan** and network metrics rather than judging from Java source alone.

## 9. Pushing Filters Down Before Joins: Watch Semantics

Joins are a prime cause of sudden shuffle spikes. Yet not every filter can move arbitrarily across a join.

### 9.1. Inner Join Example

Suppose we need orders for **tenant A** joined with customers:

~~~sql
SELECT o.order_id, c.tier, o.amount_cents
FROM orders o
JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE o.tenant_id = 'A';
~~~

The predicate `o.tenant_id='A'` depends only on `orders` fields and can filter early on the `orders` branch if source and schema ensure matching semantics. The join key **must include both `tenant_id` and `customer_id`**; omitting tenant could match customers from different tenants who happen to share a `customerId`.

### 9.2. Outer Joins Have Null-Filtering Traps

~~~sql
SELECT o.order_id, c.tier
FROM orders o
LEFT JOIN customers c
  ON o.tenant_id = c.tenant_id
 AND o.customer_id = c.customer_id
WHERE c.tier = 'GOLD';
~~~

`WHERE c.tier='GOLD'` removes **unmatched rows** where `c.tier` becomes `NULL`, effectively turning the query into an inner join under that predicate in many situations. Moving the condition into `ON` or pushing it onto the customer branch can change row counts and the meaning of **unmatched orders**. Optimizers rewrite only when transformations are equivalent under SQL semantics; engineers must never shift predicates manually without verification.

### 9.3. Join First or Aggregate First?

If an order joins with two improperly versioned dimension rows:

~~~text
orders:     DH01, amount=100
dimensions: (customer C, tier=GOLD, v1)
            (customer C, tier=SILVER, v2)
~~~

A 1:N join produces **two rows**, so aggregating after joining can double-count revenue. Lock down grain and `as-of` dimension selection before pushing aggregations or joins.

**Pre-aggregating before a join** can shrink row counts massively, yet is unsafe if join keys or dimension-grouping columns are dropped. For example, a **revenue by customer tier** report cannot collapse everything into `(tenantId,region)` before joining to infer tier: `customerId` has already been lost.

A valid approach when the dimension is unique per customer is pre-aggregating by `(tenantId,customerId,region)`, joining to the dimension, and then merging by `(tenantId,tier,region)`—while still verifying as-of/version and join row counts.

## 10. Choosing Broadcast, Colocated, or Shuffle Join

### 10.1. Colocated Join

Two datasets are **colocated by join key** when rows sharing a join key already sit within a worker's reach without transferring the whole fact table far away.

To safely claim colocation, you typically need:

- The **same canonicalized join key**, e.g., `(tenantId,customerId)`.
- The **same hash/range partitioning, version, and shard count**, or an equivalent placement mapping.
- Data for matching keys actually routed consistently—not merely sharing partition names by coincidence.
- Consistent **snapshot/reference version** rules.
- Local access or acceptably low access cost.

If `orders` is partitioned by `orderId` while `customers` is partitioned by `customerId`, having 16 partitions on each table **does not** make the join colocated. You may still need to shuffle `orders` by `customerId`.

### 10.2. Broadcast Join

Suppose an orders fact table is 100 GB and a region lookup table is 5 MB. With 8 workers needing the lookup table, sending the small table to all workers costs roughly:

\[
8\times 5\ \mathrm{MB}=40\ \mathrm{MB}
\]

as a **rough estimate before compression/protocol**. That can be far cheaper than shuffling most of a 100 GB fact table. This is why broadcast/hybrid joins shine when **dimensions are genuinely small**.

Still check:

- Is the table small **after serialization and in the heap**?
- Does every worker/replica have enough RAM?
- Does the dimension snapshot match the **exact version** of the fact table and match across all workers?
- Could broadcasting leak data across tenants?
- Do frequent dimension updates make broadcast refresh costs too high?

If a dimension grows to gigabytes, broadcasting to hundreds of workers blows up RAM and network; shuffle join or indexed-store lookup becomes more suitable.

### 10.3. Shuffle Join

When data is not colocated and both sides are large, shuffling by the **full join key** is often the **right and necessary choice**, not a design failure.

Local filtering/projection remains valuable **before shuffling** to shrink payloads, provided columns/records needed for join semantics stay intact.

### 10.4. Join Decision Table

| Context | Consider First | Risk |
| --- | --- | --- |
| Large fact, small stable dimension | Broadcast dimension | RAM and snapshot consistency |
| Two large sources with compatible partition keys | Colocated/local join | Mismatched hash/version/placement drops matches |
| Two large sources with different partitioning | Shuffle by join key | Network, skew, spill |
| Fact filtered down to few rows | Filter then join/shuffle | Predicate may depend on dimension fields |
| Dimension needs per-record lookup | Indexed/batched lookup | RPC amplification, rate limits, and latency |
| As-of temporal join | Time-versioned dimension state | Late events, retention, watermarks |
| High fan-out join | Control cardinality/semantics | Record and aggregate multiplication |

## 11. Top-K, DISTINCT, and ORDER BY: What Can Be Pushed Down?

### 11.1. Local Top-K Can Supply Candidates for Global Top-K

To find the **largest K values** over a finite set using a **total stable comparator** with a unique tie-breaker, each partition can keep its **best K candidates** and forward only those to a final K selection. Any item outside a partition's **own top-K** cannot enter the global top-K if the comparator and uniqueness assumptions hold.

However, if the task is "top-K after a fan-out join" or ranking by a **cross-partition aggregated value**, taking top-K before the join/aggregate can be wrong. Execute the steps producing the true ranking score before pruning candidates.

### 11.2. DISTINCT Cannot Simply Sum Per-Partition Distinct Counts

For example:

~~~text
Partition P0: {DH01, DH02}
Partition P1: {DH02, DH03}
Local distinct counts: 2 and 2
Global distinct count: 3, not 4
~~~

You can merge **ID sets** via union or use a mergeable sketch algorithm, trading accuracy for memory. Only when partitions are proven **disjoint by ID** is summing local distinct counts justified.

### 11.3. Global ORDER BY Still Has Cost

Sorting each partition locally does not create **global order**. Producing globally sorted output requires ordered merging of pre-sorted streams, range partitioning, or a global shuffle/sort. Never use worker completion order as a tie-breaker because scheduling changes it across runs.

## 12. Streaming: "Near Data" Also Means Near Keyed State

In streaming, data may not rest inside static files. It flows through brokers, partitions, state stores, and long-lived operators. **Locality** includes placing operators near **keyed state** to avoid shipping the same entity back and forth across the network.

### 12.1. Entity Layer and Aggregation Layer

A stream carrying order revisions can be designed as:

~~~mermaid
flowchart LR
    A["Partitioned changelog"] --> B["Validate, normalize"]
    B --> C["Key by (tenantId,orderId)"]
    C --> D["Entity state: latest revision"]
    D --> E["Emit -old/+new delta"]
    E --> F["Local partial combine if safe"]
    F --> G["Shuffle by (tenantId,region)"]
    G --> H["Aggregate state: sum,count"]
    H --> I["Upsert result + checkpoint"]
~~~

First, all revisions of the same `OrderKey` must reach the owner holding its state, or an equivalent transactional/ordering mechanism. Only after resolving **old and new contributions** can deltas be emitted for summing.

When changing region from HCM → HN, both deltas must commit consistently:

\[
\Delta HCM=(-oldAmount,-1),\qquad
\Delta HN=(+newAmount,+1).
\]

If only one delta commits before the worker dies, regional aggregates become wrong. Placing compute near state cuts remote lookups, yet **does not replace checkpoints and commit boundaries**.

### 12.2. Watermarks and Event Time Are Not Placement Policies

A late event may belong to an already-emitted window. Workers can locally aggregate by `(key,windowStart)`, provided they share **identical event-time definitions, timezones, watermark/lateness policies, and rule versions**.

Never group by **processing time on local nodes** and merge with groups using **event time elsewhere**. Identical input events could land in mismatched windows.

### 12.3. Shrinking Network Does Not Shrink Unbounded Streams

Long-lived map-side combine state can bloat RAM if group cardinality is high or TTL is missing. Bound:

- Active keyed/window state entries.
- Buffer/queue sizes and in-flight requests.
- Retention of dedup/tombstone/state records.
- Checkpoint duration and recovery time.
- Backpressure from slow stages back to sources or brokers.

If producers outpace sinks, cutting shuffle bytes helps yet you still must handle **source lag, output commits, rate limits, and backpressure**. Never maintain an unbounded queue just to avoid shuffling.

## 13. Data Locality in Batch, Object Storage, and Decoupled Compute/Storage

### 13.1. Batch on Nodes Holding Files

When a system actually stores blocks on worker nodes, scheduling tasks near blocks reduces network reads. Yet that node still needs CPU, RAM, I/O, and access permissions; if overloaded, running the task on another node **can be faster** despite remote reads.

A good scheduler balances **data locality delay** against **resource wait time**. Waiting too long for a local slot slows jobs compared to starting immediately on a remote node.

### 13.2. Object Storage: Compute May Not Co-Reside with Storage Nodes

In shared object-storage architectures, workers typically read over the network from a storage service. You can **reduce data read** via columnar projection, partition pruning, compression, predicate pushdown, or caching, yet you cannot arbitrarily run Java UDFs on the physical storage machine.

"Pushdown" is real only when **storage/connectors execute it**. If an engine downloads entire objects to workers and filters there, filtering happens in compute even if the SQL plan looks similar.

Distinguish:

- **Bytes scanned at storage**.
- **Bytes transferred to workers**.
- **Bytes sent during shuffle**.
- **Bytes spilled/written as intermediate state**.
- **Bytes written to sink**.

Sometimes cutting shuffle heavily still requires scanning entire objects; saving shuffle bandwidth does not automatically save storage request costs or total runtime.

### 13.3. Locality Is Not Always Better Than Caching/Broadcasting

If a small lookup table is queried millions of times, broadcasting/caching at workers can be cheaper than millions of RPCs to the source. That is **bringing small data to compute**, instead of bringing compute to large data.

When underlying data changes over time, caches require proper **versions/TTL/invalidation**. Stale caches reading differing versions across workers break join reproducibility even while lowering latency.

## 14. Hidden Costs: Source CPU, Skew, and Access Control

### 14.1. Never Push Heavy Processing onto Overloaded Transactional Sources

An online orders database has strict CPU/I/O quotas. Pushing a complex `GROUP BY` into that DB saves network bytes yet can:

- Spike CPU, memory grants, and temp spill.
- Degrade low-latency business requests.
- Hold transactions/snapshots open longer, pressuring version stores.
- Trigger large scans, cache evictions, or locks depending on the engine.
- Generate too many small queries from workers.

In that case, it is safer to **read a snapshot/replica** into an analytics engine and aggregate near the replica, or accelerate with managed materialized views.

### 14.2. Skew: Hot Nodes Are Another Cost

A partition with 90% of records or a `GroupKey` with 80% of events stalls its task while other nodes sit idle.

Conditional options:

- **Local pre-aggregation** to shrink hot-group rows before shuffle.
- **Temporary repartitioning/salting** with associative merges followed by final combine.
- **Split oversized partitions** to parallelize scans.
- **Adaptive planning** driven by runtime statistics.
- **Concurrency/queue limits** so nodes are not overwhelmed beyond capacity.

Never salt `OrderKey` arbitrarily when revisions of the same entity require ordering. Splitting entity state across multiple owners without authoritative reconciliation causes double-counting.

### 14.3. Security and Data Governance

Projection pushdown aids **data minimization**, yet does not automatically enforce privacy/security. Verify:

- Do workers/engines hold ACL permissions for each tenant, table, and column?
- Are sensitive columns genuinely **excluded from transfer/logs/caches**, rather than dropped after loading?
- Does data carry **geographic/residency** restrictions?
- Does pushdown run within a **trusted boundary**, or move code/UDFs where unauthorized?
- Is snapshot/reference version integrity enforced?

Never gain locality by granting workers broader read access than required. **Correct execution placement must align with security boundaries.**

## 15. Planning: Do Not Optimize One Node While Slowing the Job

Placement decisions should consider the **full path**:

~~~text
Input layout / file format
    -> pruning / scan
    -> validation / dedup / normalization
    -> projection / local combine
    -> join strategy / shuffle
    -> global merge / sort
    -> sink commit / checkpoint
~~~

Optimizing one step can inflate costs downstream:

- Early projection saves network yet drops keys needed for dedup.
- Early aggregation cuts bytes yet drops `customerId` needed for a join.
- Broadcasting a large dimension exhausts worker RAM.
- Colocated join assumes matching partitioning when hash versions actually differ.
- Insisting on locality by waiting on busy nodes slows the whole job.
- Map-side combine across too many groups bloats local memory and spills.
- Caching speeds reads yet lets snapshots drift across retries.

### 15.1. A Verifiable Decision Process

1. **Lock semantics:** grain, business keys, schema, currency/time, rule versions, and validity conditions.
2. **Trace lineage:** sources, snapshots/cuts, join/reference versions, and output grain.
3. **Identify network boundaries:** bytes moving from storage to compute, across workers, and to sinks.
4. **Pick pushdown candidates:** pruning, filtering, projection, partial aggregates, top-K.
5. **Select join strategy:** colocated, broadcast, shuffle, batched indexed lookup.
6. **Model costs and bottlenecks:** selectivity, cardinality, skew, source CPU/I/O, network, heap, GC.
7. **Verify correctness:** optimized plan output must match baseline on identical input/rules.
8. **Inject faults:** partition retries, worker loss, duplicate partials, checkpoints before/after sink, rebalancing.
9. **Measure real performance:** physical plans, bytes, runtime, memory, p95/p99, throughput.
10. **Maintain fallback paths:** when sources lack pushdown, dimensions grow, skew shifts, or connectors degrade.

Never judge solely by wall-clock time on tiny datasets: scheduler overhead can hide network savings of a 100 GB job; conversely, gigabyte savings on paper do not reduce latency if source CPU/I/O is the true bottleneck.

## 16. Retries, Checkpoints, and Partial Aggregation Correctness

### 16.1. Pin Source, Partition, and Rules

A partial meant for merging should carry provenance:

~~~yaml
partial_result:
  job_name: daily-revenue
  logical_run_id: daily-revenue/2026-11-29/cut-01
  input_snapshot_id: orders-cut-2026-11-29-v1
  source_generation: orders-gen-5
  partition_id: P2
  rule_version: summary-rule-v1
  attempt_id: attempt-2
  state:
    - group_key: "A/DN"
      sum_cents: 8000
      count: 1
  committed: true
~~~

This is **illustrative metadata**, not a mandatory schema. Streaming can use source offset ranges and state checkpoints instead of finite partition snapshots.

When retrying the same partition, a new attempt does not create a **new contribution**. Select only one partial per `(snapshotId,partitionId,ruleVersion)`. If two attempts produce differing partials, investigate **input drift, rule drift, or computation bugs**—never add both.

### 16.2. Read Complete Does Not Mean Committed

~~~text
Read partition bytes
    != local result computed
    != partial persisted
    != partial selected/committed
    != all partitions covered
    != output published
    != source progress checkpointed consistently
~~~

If a worker dies after writing its partial yet before scheduler confirmation, the scheduler may rerun it. The merge reducer must include only selected partials by **logical key** and commit protocol. An append-only sink without idempotency can double-write even when local computation is accurate.

### 16.3. Merge Invariants

Let `D` be the eligible records after locking grain and dedup, and `D_p` the subset in partition `p`. Require:

\[
D=\bigcup_p D_p,\qquad
D_p\cap D_q=\varnothing\quad(p\neq q).
\]

For each key `g`:

\[
GlobalCount_g=\sum_p LocalCount_{p,g},
\qquad
GlobalSum_g=\sum_p LocalSum_{p,g}.
\]

And when every eligible record belongs to exactly one group:

\[
\sum_g GlobalCount_g=|D|,
\qquad
\sum_g GlobalSum_g=\sum_{r\in D}amount(r).
\]

These equalities depend on **eligible sets and valid operators** and cannot be proven from final output alone if records were silently dropped upfront. Reconcile manifest/offset coverage, row counts, checksums/lineage, and quality rules.

**Not every aggregation commutes:** source-ordered first/last, session windows, ordered list aggregates, or side effects must preserve **ordering and metadata** to merge accurately.

## 17. Metrics to Prove Data Locality Gains

| Metric | Why Needed |
| --- | --- |
| `input_rows_scanned` / `bytes_scanned` | How much the source must read |
| `partitions_pruned` | Whether irrelevant data was skipped |
| `rows_after_filter` | Predicate selectivity |
| `columns_read` / `projected_bytes` | Whether projection actually cut payload size |
| `local_group_cardinality` | Whether the partial map stays small |
| `partial_entries_emitted` | Entries before shuffle |
| `shuffle_bytes` / `shuffle_records` | Traffic transferred across workers |
| `spill_bytes` / `spill_count` | Whether workers ran out of RAM during local combine/join |
| `network_read_bytes` | Cost of reading remote storage |
| `broadcast_bytes` / `dimension_version` | Broadcast cost and version consistency |
| `skew_ratio` / `slowest_task_time` | Presence of hot partitions/keys |
| `source_cpu/io` | Whether pushdown overloads the source |
| `worker_cpu/gc/heap` | Compute-side resource consumption |
| `end_to_end_latency` / `job_duration` | Whether whole-job runtime actually improved |
| `checkpoint_duration` / `source_lag` | Operational impact on streaming |
| `partial_retry_count` / `duplicate_partials` | Whether retries multiply contributions |
| `output_reconciliation_error` | Whether optimized results match baseline |
| `sink_commit_latency` | Whether a downstream sink erases pushdown gains |

**Fair comparisons:** compare baseline and optimized plans on **identical input snapshots, rule/schema/reference versions, worker counts, and comparable resource budgets**. If a faster plan drops a partition or mis-filters rows, lower latency is **not** success.

## 18. Testing Correctness and Placement Limits

### 18.1. Test Matrix

| Scenario | Expected |
| --- | --- |
| Same snapshot, baseline vs. local-merge | Matching group keys, sums, counts |
| Three sample partitions, 12 rows | Eligible 10, sum 54000, count 10 |
| Order with `amount = 0` | Increments count, sum unchanged |
| Two tenants sharing `orderId` | Tenants never mixed |
| `CANCELED` record in current snapshot | Excluded from `CONFIRMED` results |
| Changelog with v1 CONFIRMED, v2 CANCELED | Filter never pushed before latest selection |
| Duplicate entity across two partitions | Detected/resolved before local sum |
| Empty partition | Emits empty partial while still recording coverage |
| Missing partition at merge | Publication rejected |
| Partial for partition outside manifest | Rejected |
| Retry emits identical partial | Never added twice |
| Same partition ID, differing partial | Flagged as conflict; never picked arbitrarily |
| Differing source snapshots across partials | Merge rejected |
| Differing rule versions across partials | Rejected |
| Change worker count, resplit partitions | Equivalent business results under proper coverage |
| Reorder exact sum/count merges | Equivalent values |
| `long` overflow | Caught via `Math.addExact` |
| Projection pushdown drops dedup keys | Plan rejected |
| Partitioned by UTC day, different business zone | Scans all UTC partitions intersecting the interval |
| Join key missing tenant | Detects fan-out / wrong mixing |
| Multi-version dimension | As-of join and uniqueness verified |
| Broadcast dimension too large | Falls back to shuffle/lookup per resources |
| Colocated join with mismatched hash/schema/partitioner | Never claims colocation; performs repartition |
| Global top-K | Deterministic comparator/tie-breaker and proper candidate merge |
| Hot partition | Measure stragglers, spill, and whole-job duration |
| Worker crash after writing partial | No double-count on retry |
| Streaming rebalance | State and offsets transfer owners consistently |
| Storage lacks pushdown | Fallback plan stays accurate; only performance may differ |
| Per-tenant access restrictions | Disallowed columns or tenants never read/transferred |

### 18.2. Direct Comparison in Java

A test method reusing section 8's snapshot can verify:

~~~java
var baseline =
        NearDataAggregationExample.centralized(snapshot);
var parts =
        NearDataAggregationExample.computeLocal(
                snapshot, "summary-rule-v1");

var merged =
        NearDataAggregationExample.mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                java.util.Set.of("P0", "P1", "P2"), parts);

if (!baseline.equals(merged)) {
    throw new AssertionError(
            "Pushdown/local aggregate changed results");
}

// Resending the same partial is a retry, not a new contribution.
var received = new java.util.ArrayList<>(parts);
received.add(parts.get(0));

var retrySafe =
        NearDataAggregationExample.mergeCommitted(
                snapshot.id(), "summary-rule-v1",
                java.util.Set.of("P0", "P1", "P2"), received);

if (!baseline.equals(retrySafe)) {
    throw new AssertionError(
            "Duplicate partition partial changed result");
}
~~~

This tests **in-RAM values and merge rules**. It does not prove a real source provides immutable snapshots, storage executes pushdown, or sinks support transactions. Add integration tests for physical plans, partition-count changes, crash/replay, versioned references, join errors, and source security.

### 18.3. Property-Based Tests

For aggregations with identity and associative merges:

1. **Partition invariance:** splitting the same `D` into disjoint subsets in different ways yields identical results.
2. **Merge identity:** merging an empty partial leaves the result unchanged.
3. **Merge associativity:** `(A⊕B)⊕C = A⊕(B⊕C)` within valid numeric bounds.
4. **Conservation:** total count equals eligible records; total sum equals eligible amount sum.
5. **Partition-level retry idempotency:** two partial entries with the same logical key never count twice.
6. **No publication on missing source:** any missing partition/snapshot rejects publication.
7. **Join cardinality:** verify fan-out is permitted and never inflates totals falsely.
8. **Input lineage:** every output traces back to its source cut, rule version, and dimension version.

Avoid a common misconception: partial addition **is not idempotent** (`S⊕S ≠ S` when `S ≠ 0`). Thus **selecting one partial** before merging creates retry safety; the addition operator itself does not discard duplicates.

## 19. Practice Exercises with Answers

An enterprise has **100 GB** of order data, an **8 MB** product catalog table, and 16 workers, each with 4 GiB of free heap per policy. Orders are partitioned by `orderId`; the catalog is partitioned by `productId`. The goal is **revenue of current orders by product category**.

**Question 1.** Can we call orders and catalog a colocated join since both have 16 partitions?

**Answer:** **No.** Their partition keys differ (`orderId` vs. `productId`), so rows with the same `productId` span multiple workers. Broadcast the dimension if suitable, repartition the fact table by `productId`, or use another lookup mechanism.

**Question 2.** Roughly how many transfer bytes does broadcasting the 8 MB table to 16 workers take?

**Answer:** Roughly `16×8 MB = 128 MB` as a coarse estimate, **excluding protocol/replication/compression**. Measure deserialized RAM and refresh impact when dimension versions change.

**Question 3.** Can we filter `status='CONFIRMED'` directly on a multi-revision changelog and sum amounts?

**Answer:** **No** if the report queries **current orders**. An older CONFIRMED revision may have a newer CANCELED revision. Resolve authoritative state/revision before filtering.

**Question 4.** Once we have a one-row-per-order snapshot, why project fewer columns?

**Answer:** To cut scan/transfer bytes and memory in downstream steps. Still retain **the join key `productId`, tenant, amount, status, and verification metadata** until after they are used.

**Question 5.** Can we aggregate total revenue by `tenantId` before joining the category catalog?

**Answer:** Not if output requires **category**: grouping by tenant loses product identity. You can pre-aggregate by **`(tenantId,productId)`** if each `productId` joins uniquely to a category at the right snapshot/as-of time, then merge by category after the join.

**Question 6.** A retried partition sends two identical partials. Does sum/count addition automatically deduplicate them?

**Answer:** **No.** Select **one** committed partial for each `(partitionId, sourceCut, ruleVersion)` before merging.

**Question 7.** If filtering cuts rows by 95% while local combine raises storage CPU by 50%, should it be enabled?

**Answer:** **Inconclusive without full measurement.** Measure total job wall-clock time, cost, source CPU/I/O, network, co-located workload SLAs, GC, spill, and sink latency. Optimizations must not overload transactional sources.

**Question 8.** When is shuffling truly necessary?

**Answer:** When key-related data is not colocated and dedup, join, aggregation, or global sort requires it without another placement/index guarantee. Shuffling is a necessary cost when correctness demands it.

**Question 9.** A query reads a business day in Vietnam time while storage partitions by UTC date. Can we scan only the single UTC date sharing that calendar date name?

**Answer:** **No.** Compute the UTC interval for the business day, select every UTC partition **intersecting** that interval, and apply exact timestamp filtering.

**Question 10.** If a source lacks SQL pushdown yet workers filter locally per partition before shuffling, is there still a benefit?

**Answer:** It can **reduce shuffle bytes**, though not necessarily **storage bytes scanned/read**. Measure at the right boundary and describe the mechanism accurately.

## 20. Data Locality Design Checklist

Before choosing where computation executes, verify:

- **Input:** snapshot/source cut, partition keys, immutability, and whether duplicate revisions exist?
- **Output:** grain/`GroupKey`, sum/count, currency, rule version, null handling, and tombstones?
- **Pruning:** can partitions be skipped by key/date without dropping data from timezone or schema drift?
- **Predicate:** could pushing a filter alter semantics across dedup/join/as-of steps?
- **Projection:** are keys/entities/versions/timestamps/lineage kept for all downstream steps?
- **Aggregation:** does merging have an identity, associativity, and no partition double-counting?
- **Join:** is it truly colocated, small enough to broadcast, or must it shuffle by full key?
- **Scale:** what are selectivity, distinct keys, pre/post-compression bytes, and skew?
- **Source:** does storage/DB support pushdown and have spare CPU/I/O?
- **Distribution:** are partition owners, retries, checkpoints, and partial commits consistent?
- **Streaming:** are keyed state, watermarks, TTL, backpressure, and corrections handled?
- **Security:** are sensitive data movements avoided and tenant/residency boundaries enforced?
- **Observability:** have scan/shuffle/spill bytes, CPU, memory, p95/p99, and end-to-end time been measured?
- **Testing:** do baseline and optimized plans match identically on the same snapshot/rules?

**Conclusion:** Pushing processing near data **when appropriate** means **cutting unnecessary data movement while keeping business contracts intact**. Partition pruning, predicate/projection pushdown, local aggregation, and colocated/broadcast joins can lower scans, shuffles, and network pressure. Yet not every filter, join, or aggregate can safely move down: choices depend on **grain, revisions, ordering, join keys, source cuts, cardinality, source CPU/I/O, security, and retry/commit protocols**. In DATA_PROCESSING, a strong Java Collections/Stream API, batch, streaming, or distributed pipeline places **the right calculation at the right boundary**, measures real costs, and proves that performance tuning never alters results.

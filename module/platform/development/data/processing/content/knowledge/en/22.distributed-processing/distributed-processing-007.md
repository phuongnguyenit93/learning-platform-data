# Joining Data by Partitioning or Broadcasting Small Tables to Nodes

In a **DATA_PROCESSING** pipeline, data is typically read from multiple sources, normalized, filtered, transformed, and then **joined** for enrichment before grouping or aggregating. For example, a transaction stream of hundreds of millions of rows must join with a product catalog table to look up categories. On one machine, you can build a `Map<ProductKey, Product>` and query it; across multiple nodes, transaction data and reference tables **do not necessarily reside on the same node**. A join that looks simple in SQL can turn into an expensive **network shuffle**, or it can run locally on each node if the reference table is small enough to **broadcast**.

In the **Distributed Processing** chapter, this lesson focuses on two foundational strategies:

1. **Partitioned / repartition / shuffle hash join:** move records sharing the same join key from both sides to the **same partition/owner**, then join locally.
2. **Broadcast hash join:** replicate a copy of the **small table** to every worker holding the large table, allowing workers to join against large data **in place**.

Learners will distinguish correctness from performance optimization, estimate network and memory costs, handle composite keys, nulls, 1:N/N:M joins, skew, changing reference tables, event time, checkpoints, and distributed failures. The Java 17 example uses **Java Collections and the Stream API** to simulate both strategies inside one JVM; simulation verifies logic yet **must never be called a distributed engine** lacking real network shuffles, schedulers, state backends, and recovery.

> **Principle:** choosing broadcast or shuffle must never alter **the result set for the same snapshot and join contract**. Every optimization must preserve join conditions, match counts, tenant boundaries, null/outer-join semantics, and replay rules.

## 1. Why Multi-Node Joins Are Harder Than Single-Machine Joins

Suppose we have a `Purchases` transaction table and a `Catalog` category table:

```text
Purchases (large)
purchaseId | tenantId | sku   | amountCents
P1         | T1       | SKU-A | 1000
P2         | T1       | SKU-B | 2000
P3         | T1       | SKU-A | 2500
P4         | T2       | SKU-A | 1500
P5         | T1       | SKU-C |  700

Catalog (small, snapshot v1)
tenantId | sku   | category
T1       | SKU-A | BOOK
T1       | SKU-B | OFFICE
T2       | SKU-A | DEVICE
```

Requirement: enrich each purchase with `category` for the **exact tenant and SKU**. Under `LEFT JOIN`, P5 finds no product yet must still appear with `category = null`; under `INNER JOIN`, P5 is excluded.

Inputs may live across three workers:

```text
Worker A: P1, P4
Worker B: P2, P3
Worker C: P5, Catalog v1 table
```

If Worker A looks up only its local reference state, it lacks `T1/SKU-A`, even though that key exists on Worker C. **Absence from local state does not mean absence across the system.** Distributed joins must resolve **data locality** before deciding whether a match exists.

### Sample Result Contract

```sql
SELECT p.purchase_id, p.tenant_id, p.sku,
       p.amount_cents, c.category
FROM purchases AS p
LEFT JOIN catalog AS c
  ON p.tenant_id = c.tenant_id
 AND p.sku = c.sku;
```

| Purchase | Key | Category | Reason |
|---|---|---|---|
| P1 | T1/SKU-A | BOOK | Matched reference for T1 |
| P2 | T1/SKU-B | OFFICE | Matched for T1 |
| P3 | T1/SKU-A | BOOK | Same SKU as P1, yet **independent transaction** |
| P4 | T2/SKU-A | DEVICE | Does not pick T1's BOOK |
| P5 | T1/SKU-C | `null` | `LEFT JOIN` retains unmatched left record |

The result has **5 LEFT JOIN rows** and **4 INNER JOIN rows**. Total `amountCents` across all LEFT JOIN rows is `7,700`, while the 4 matched rows total `7,000`. Both join strategies must return equivalent contents and cardinality; **output row ordering must not be assumed identical**.

## 2. Lock Semantics Before Choosing an Execution Plan

Before optimizing network traffic, confirm:

| Question | What Must Be Declared |
|---|---|
| **What is the join key?** | `(tenantId, sku)`; specify case normalization, trimming, and key version? |
| **Join type?** | INNER, LEFT, RIGHT, FULL, SEMI, ANTI, or temporal/as-of? |
| **Cardinality?** | Does reference have strictly one row per key or allow multiple matches? |
| **Do nulls match?** | Standard SQL equality: `NULL = NULL` must not evaluate to true |
| **Snapshot?** | Which exact Catalog version do all workers use; can live-mutating tables be joined directly? |
| **Time?** | Current category or category effective **at the transaction's event time**? |
| **Output grain?** | One row per purchase, one row per match, or an aggregated result? |
| **Replay and updates?** | Are `purchaseId`/`eventId` stable; do CDC updates/deletes carry revisions? |
| **Data errors?** | How are duplicate dimension keys, missing references, malformed keys, and conflicts handled? |

**Never pick a plan based solely on a table's "small" name.** A dimension with 10,000 rows where each row holds megabytes of JSON can still be too large to broadcast. Conversely, a multi-million-row table filtered down to a few thousand valid keys may fit a broadcast if physical size estimates are accurate and within budget.

### Composite Keys Must Be Namespaced

Here `T1/SKU-A` and `T2/SKU-A` are **two distinct keys**. Hashing/joining by `sku` alone could assign P4 to T1's `BOOK` or produce **two matches** from T1 and T2. Define a canonical key type like `JoinKey(tenantId, sku)`. All workers must apply **identical normalization logic and key fields**, never letting one side uppercase while the other preserves lowercase.

## 3. Partitioned Join: Bringing Both Sides to the Same Owner

**Co-partitioning** means records from both sides sharing the same join key land on the **same logical partition** via a consistent partitioning function.

\[
p(k)=\operatorname{floorMod}(h(k),N)
\]

where `k` is the normalized join key, `h` is the chosen hash function, and `N` is partition count. Each worker handles one or more partitions; logical partition → worker mappings may shift on rescale.

```text
Purchases (multiple nodes)             Catalog (multiple nodes)
       |                                     |
       v                                     v
 hash(tenantId,sku)                     hash(tenantId,sku)
       |                                     |
       +-------------- SHUFFLE --------------+
                      |
       +--------------+--------------+
       |              |              |
   Partition 0     Partition 1    Partition 2
    P, C keys       P, C keys      P, C keys
       |              |              |
    local join      local join     local join
       +--------------+--------------+
                      |
                    output
```

### Core Execution Steps

1. **Normalize and validate keys** on both sides using matching schema, tenant, and collation rules.
2. **Assign partitions with the same function** `p(k)`. If sources are already co-partitioned per contract, skip or reduce shuffling.
3. **Exchange over the network** records not sitting in their target partition.
4. Inside each partition, pick one side to **build a hash index** and use the other side to **probe**.
5. Emit matches per join type; for `LEFT JOIN`, an unmatched left record emits one row with missing right fields.
6. If downstream aggregates by a **different key**, an additional repartition may be required to aggregate accurately.

### Why Partitioning Both Sides by the Same Key Suffices

For any pair `(l,r)` satisfying `key(l)=key(r)=k`, both sides route to the same `p(k)`. Thus **every potential matching pair meets** under one owner, provided no records drop during exchange, hash versions stay fixed mid-run, and key normalization matches.

This does not eliminate **uniqueness/cardinality checks** on the reference table. If three valid catalog records share a key in an N:M join, one purchase can still emit three rows inside that partition.

### When Is Partitioned Join Advantageous?

- Both sides are large, lacking RAM to replicate either side to every worker.
- N:M or outer joins where both sides must track matched/unmatched globally.
- Inputs already share key, partition count, and hashing contract: leverage **co-location** and avoid shuffling.
- Stateful streaming where events on both sides wait for each other by event time.
- Hash indexes can spill or fall back to sort-merge/external joins when one partition exceeds RAM.

**Limitation:** a very hot key **cannot simply be split across partitions** if one worker must see all matching pairs for that key. Handle skew explicitly rather than just adding workers.

## 4. Broadcast Join: Replicating the Small Table to Large-Data Nodes

When `Catalog` is small enough, **the same confirmed snapshot** can be broadcast to all workers processing `Purchases`:

```text
                         Catalog snapshot v1
                                |
                     broadcast / replication
               +----------------+----------------+
               |                |                |
           Worker A         Worker B         Worker C
           Catalog v1       Catalog v1       Catalog v1
           P1, P4           P2, P3           P5
               |                |                |
          local lookup      local lookup     local lookup
               +----------------+----------------+
                                |
                              output
```

Each worker builds a local `Map<JoinKey, CatalogRow>` and probes its local facts. Large fact records **need not repartition by join key** just to look up catalog v1.

### Crucial Conditions

1. **The broadcast table must fit in each worker's memory** after deserialization, hash-index overhead, and co-existing state. Compressed file size does not equal actual Java heap footprint.
2. All workers must receive **the same business-meaningful snapshot/version**. If A uses v1 and B uses v2, identical purchases classify differently depending on the node.
3. Lookup keys must match **intended semantics**. If business allows N:M, never cram the small table into `Map<Key,SingleValue>` and drop valid extra matches.
4. For `LEFT JOIN` with the **large table on the left**, each worker can check its local reference to emit matched or unmatched rows. `RIGHT/FULL JOIN`, however, imposes extra requirements covered in Section 11.
5. Every worker needs error handling when snapshots fail to load, checksums/versions mismatch, keys are missing, or dimensions exceed memory quotas.

### Broadcast Does Not Mean Keeping One Static Reference Forever

If Catalog updates continuously, each broadcast needs a lifecycle: build, validate schema/keys/checksum, publish new version, switch atomically at a contract boundary, and retire old versions once no events require them. Never let tasks silently read "latest reference" at arbitrary times within a single batch snapshot.

### When Is Broadcast Usually Effective?

- Fact is very large; filtered reference is genuinely small.
- Fact spans existing partitions and shuffling it would consume heavy bandwidth.
- Join is primarily **N:1 enrichment**, each fact looking up one unique reference.
- Reference table is static or offers consistently publishable snapshots/versions.
- RAM suffices for **every** replica, even when workers run multiple concurrent jobs.

## 5. Comparing Data-Movement Cost and RAM

Let:

- `F` = fact bytes to process.
- `D` = dimension bytes after filtering and normalization.
- `W` = workers receiving broadcast copies.
- `S` = bytes exchanged if shuffling both sides by key.
- `H(D)` = actual RAM size of deserialized hash index and objects in heap; can exceed `D`.

A rough view of **network cost**:

\[
\text{Partitioned join: } C_{\text{network}}\approx S
\]

\[
\text{Broadcast join: } C_{\text{network}}\approx (W-1)D
\]

The broadcast formula is a **simple model** assuming one copy already exists and `W-1` copies are shipped; actual cost depends on topology, multicast/tree broadcast, caching, placement, compression, and where the snapshot starts. For partitioned join, `S` can approach **0** if already co-partitioned, or approach `F+D` if most records move. Never treat simplified formulas as exact bandwidth guarantees.

### Quantitative Example

Suppose:

| Quantity | Assumed Value |
|---|---|
| Fact `F` | 1 TiB |
| Filtered dimension `D` | 50 MiB |
| Worker count `W` | 16 |
| Extra broadcast copies needed | 15 copies |

Under these simple assumptions, extra dimension bytes sent are roughly `15 × 50 MiB = 750 MiB`. If facts are already distributed across 16 workers, broadcasting avoids shuffling most of the **1 TiB fact**. Yet **each worker** needs RAM for the dimension hash index plus other state. If the deserialized hash index takes 180 MiB/worker, total RAM across 16 replicas is roughly 2,880 MiB; that is an **illustrative estimate**, not a fixed Java overhead ratio.

Conversely, if Fact and Catalog are already **co-partitioned** by `(tenantId,sku)`, shuffle may be tiny while broadcast ships redundant dimension copies. If the filtered dimension swells to 4 GiB, shipping it to 16 workers strains bandwidth, GC, and memory severely.

### Quick Decision Table

| Criterion | Partitioned/Shuffle Join | Broadcast Join |
|---|---|---|
| Data movement | Shuffles records not on target owner | Replicates small table to workers |
| Build-side RAM | Split per partition; can spill | Every worker holds a full hash index |
| Both sides large | Usually preferable | High risk |
| Huge fact, tiny dimension | May waste shuffle bandwidth | Usually effective |
| Both sides co-partitioned | Exploits existing layout | May broadcast unnecessarily |
| Skewed keys | Hot partition/key can stall | Facts stay spread, though lookup/hot keys still need monitoring |
| `LEFT JOIN` fact→dimension N:1 | Supported | Usually straightforward |
| `RIGHT/FULL OUTER JOIN` | Handled directly at key owner | Needs global match-tracking coordination |
| Rapidly changing dimension | Managed via keyed state/changelog | Needs snapshot/version protocol and refresh |
| Failure/restart cost | Shuffle/state may require recovery | Workers may need to reload dimension |

**Optimizers** weigh statistics, post-filter sizes, key distributions, memory budgets, join order, and current state to pick plans. Missing or stale stats can wrongly choose broadcast for huge tables; production needs guards/fallbacks when builds exceed budgets rather than OOMing and losing retry capability.

## 6. Java 17: Simulating Both Strategies Under One Contract

This section presents **a complete, compilable Java 17 class** using the standard library. Inputs are immutable `Purchase` and `Catalog` records; joining uses `JoinKey(tenantId, sku)` to avoid tenant mixing. The Catalog snapshot is identified by `snapshotId="catalog-v1"`.

Two methods:

- `partitionedLeftJoin`: hash-partitions **both fact and catalog** by the same key; each shard builds a local catalog index and probes facts.
- `broadcastLeftJoin`: partitions **only the fact** to split work; for each shard, builds **a full-snapshot catalog index copy**.

Because this runs inside one JVM, shards are **in-RAM `List`s** with no network, distributed ownership, checkpoints, or durability. It demonstrates **result equivalence** on the same snapshot rather than benchmarking real network costs.

### 6.1. Model and Algorithms

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class JoinStrategiesDemo {
    private JoinStrategiesDemo() {}

    record JoinKey(String tenantId, String sku) {
        JoinKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid join key");
            }
        }
    }

    record Purchase(
        String purchaseId, JoinKey key, long amountCents
    ) {
        Purchase {
            if (purchaseId == null || purchaseId.isBlank()
                    || key == null || amountCents < 0) {
                throw new IllegalArgumentException("Invalid purchase");
            }
        }
    }

    record Catalog(
        JoinKey key, String category, String snapshotId
    ) {
        Catalog {
            if (key == null
                    || category == null || category.isBlank()
                    || snapshotId == null || snapshotId.isBlank()) {
                throw new IllegalArgumentException("Invalid catalog");
            }
        }
    }

    // category == null represents an unmatched row in LEFT JOIN.
    record Joined(Purchase purchase, String category) {}

    private static <T> List<List<T>> partition(
            List<T> items,
            int shardCount,
            Function<T, JoinKey> keyOf) {
        if (shardCount <= 0) {
            throw new IllegalArgumentException("Invalid shard count");
        }
        Objects.requireNonNull(items, "items");
        Objects.requireNonNull(keyOf, "keyOf");

        List<List<T>> shards = new ArrayList<>();
        for (int i = 0; i < shardCount; i++) {
            shards.add(new ArrayList<>());
        }
        for (T item : items) {
            JoinKey key = Objects.requireNonNull(
                keyOf.apply(item), "missing join key"
            );
            int owner = Math.floorMod(key.hashCode(), shardCount);
            shards.get(owner).add(item);
        }
        return shards;
    }

    private static Map<JoinKey, Catalog> buildCatalogIndex(
            List<Catalog> rows, String expectedSnapshot) {
        Map<JoinKey, Catalog> index = new HashMap<>();
        for (Catalog row : rows) {
            if (!row.snapshotId().equals(expectedSnapshot)) {
                throw new IllegalStateException(
                    "Mixed catalog snapshots"
                );
            }
            Catalog previous = index.putIfAbsent(row.key(), row);
            if (previous != null) {
                // Never silently pick one of two catalog entries.
                throw new IllegalStateException(
                    "Duplicate catalog key: " + row.key()
                );
            }
        }
        return index;
    }

    private static List<Joined> probeLeft(
            List<Purchase> facts, Map<JoinKey, Catalog> index) {
        List<Joined> results = new ArrayList<>(facts.size());
        for (Purchase purchase : facts) {
            Catalog ref = index.get(purchase.key());
            results.add(new Joined(
                purchase, ref == null ? null : ref.category()
            ));
        }
        return results;
    }

    static List<Joined> partitionedLeftJoin(
            List<Purchase> facts, List<Catalog> dimension,
            int shards, String snapshot) {
        var factShards = partition(facts, shards, Purchase::key);
        var dimShards = partition(dimension, shards, Catalog::key);
        List<Joined> results = new ArrayList<>();
        for (int shard = 0; shard < shards; shard++) {
            var localIndex =
                buildCatalogIndex(dimShards.get(shard), snapshot);
            results.addAll(probeLeft(factShards.get(shard), localIndex));
        }
        return results;
    }

    static List<Joined> broadcastLeftJoin(
            List<Purchase> facts, List<Catalog> dimension,
            int shards, String snapshot) {
        // Shard facts only to split work; do not shuffle dimension.
        var factShards = partition(facts, shards, Purchase::key);
        List<Joined> results = new ArrayList<>();
        for (int shard = 0; shard < shards; shard++) {
            // Each worker builds its own index copy of the same snapshot.
            var replicatedIndex =
                buildCatalogIndex(dimension, snapshot);
            results.addAll(probeLeft(
                factShards.get(shard), replicatedIndex
            ));
        }
        return results;
    }

    private static Map<String, Joined> byPurchaseId(
            List<Joined> rows) {
        // Throws if output duplicates purchaseId under N:1 contract.
        return rows.stream().collect(Collectors.toMap(
            j -> j.purchase().purchaseId(), Function.identity()
        ));
    }

    public static void main(String[] args) {
        List<Purchase> facts = List.of(
            new Purchase("P1", new JoinKey("T1", "SKU-A"), 1000),
            new Purchase("P2", new JoinKey("T1", "SKU-B"), 2000),
            new Purchase("P3", new JoinKey("T1", "SKU-A"), 2500),
            new Purchase("P4", new JoinKey("T2", "SKU-A"), 1500),
            new Purchase("P5", new JoinKey("T1", "SKU-C"), 700)
        );
        List<Catalog> catalog = List.of(
            new Catalog(new JoinKey("T1", "SKU-A"), "BOOK", "catalog-v1"),
            new Catalog(new JoinKey("T1", "SKU-B"), "OFFICE", "catalog-v1"),
            new Catalog(new JoinKey("T2", "SKU-A"), "DEVICE", "catalog-v1")
        );

        List<Joined> shuffled =
            partitionedLeftJoin(facts, catalog, 3, "catalog-v1");
        List<Joined> broadcast =
            broadcastLeftJoin(facts, catalog, 3, "catalog-v1");

        Map<String, Joined> a = byPurchaseId(shuffled);
        Map<String, Joined> b = byPurchaseId(broadcast);
        if (!a.equals(b) || a.size() != 5
                || !"BOOK".equals(a.get("P1").category())
                || !"DEVICE".equals(a.get("P4").category())
                || a.get("P5").category() != null) {
            throw new AssertionError("Join plans disagree");
        }

        long matchedCount = shuffled.stream()
            .filter(j -> j.category() != null).count();
        long leftTotal = shuffled.stream()
            .mapToLong(j -> j.purchase().amountCents())
            .reduce(0L, Math::addExact);
        long matchedTotal = shuffled.stream()
            .filter(j -> j.category() != null)
            .mapToLong(j -> j.purchase().amountCents())
            .reduce(0L, Math::addExact);

        if (matchedCount != 4
                || leftTotal != 7700L
                || matchedTotal != 7000L) {
            throw new AssertionError("Incorrect join totals");
        }
        System.out.println("Both strategies: 5 LEFT JOIN rows");
    }
}
```

### 6.2. Why Is the Example Designed This Way?

1. `JoinKey` combines **tenant and SKU**. Two tenants sharing a SKU route under distinct keys; when broadcasting, lookup also uses the full key.
2. `partition(...)` applies **one** hash function to facts and dimension. Records with the same `JoinKey` land in the same shard. `Math.floorMod` prevents negative indices from negative `hashCode()` values.
3. `buildCatalogIndex` **catches** duplicate dimension keys and mixed snapshots; it **never** silently overwrites via `Map.put`. The example models an **N:1** join.
4. `probeLeft` emits one row per purchase, even without a catalog match; for `INNER JOIN`, rows with `category == null` can be filtered **when matched categories are guaranteed non-null**, as in this contract.
5. `broadcastLeftJoin` builds an index per shard, demonstrating **the cost of replicating small data**. Real engines can cache/broadcast over the network, yet still face memory and version constraints.
6. `byPurchaseId` uses `Collectors.toMap` to detect duplicate `purchaseId` outputs under the one-row-per-purchase grain contract. It avoids direct `List` equality because the two plans can change partition and output ordering.
7. `Math.addExact` turns cent-sum overflow into an explicit error instead of silent financial corruption.

### 6.3. Limitations of the Java Demo

- **Single JVM:** `List<List<T>>` merely mimics partitioning; there is no network transfer, serialization, checkpointing, retry, worker failure, or real source.
- **Static snapshot:** one immutable `catalog-v1`. No dimension updates, CDC, temporal joins, or event-time version lookup.
- **N:1 reference:** duplicate catalog keys cause the demo to fail; N:M requires changing the index type to `Map<Key,List<Catalog>>`.
- **No null join keys:** constructors reject null/blank keys; production must specify `null` handling per SQL or source API instead of coercing null to `"null"`.
- **No source dedup:** assumes `purchaseId` uniquely identifies a valid transaction and input replay is controlled. `byPurchaseId` catches output duplicates yet does not replace an idempotency protocol.
- **No physical cost measurement:** copying an in-JVM RAM index does not model shuffle/broadcast bandwidth, caches, GC, or per-worker memory.
- **No sink updates:** outputs sit in memory; writing externally safely requires output keys, idempotency, progress/checkpoints, and error handling.

In distributed frameworks, this maps to repartition/join or broadcast-state/broadcast-hash-join primitives; exact syntax and guarantees vary by engine. Calling `parallelStream()` alone does not give routing, shuffle, state ownership, or cross-machine recovery.

## 7. 1:1, N:1, and N:M Joins Determine Output Row Counts

Join optimizations are valid only if **multiplicity** (matching rows per key) stays unchanged.

| Contract | Example | Possible Output Count |
|---|---|---|
| **1:1** | One purchase ID joins at most one refund row with that ID | At most one match per side |
| **N:1** | Many purchases join one catalog entry by `(tenantId,sku)` | At most one match per purchase |
| **1:N** | One order joins multiple order-line rows | One order yields multiple rows |
| **N:M** | Many order lines join multiple promo rows on a coarse key | One key can emit huge pair counts |

For an equality join without extra filters, match count for key `k` is:

\[
J(k)=L(k)\times R(k)
\]

where `L(k)` and `R(k)` are record counts for key `k` on each side. With 1,000 facts and 300 references sharing a key, joining emits **300,000 outputs**, even from **one** join key.

### Duplicate Keys in the Reference Table Can Corrupt Totals

Suppose `Catalog` accidentally contains **two** matching `T1/SKU-A` rows. P1 and P3 each match **twice**. `LEFT JOIN` expands from 5 rows to **7 rows**, and summing `amountCents` post-join inflates by `1,000 + 2,500 = 3,500` cents, jumping from `7,700` to `11,200` cents. That is not a network or framework bug—it is a **cardinality violation**.

Right choices depend on the contract:

1. If Catalog must be unique, **detect duplicate keys**, fail/quarantine, and fix upstream data; never arbitrarily "take the first row" in non-deterministic order.
2. If N:M is intended, store **`Map<Key,List<Reference>>`** or equivalent, emit **all** matches, and design output grain and fan-out caps.
3. If references carry validity history, apply **temporal/as-of** predicates to pick the exact revision at `eventTime` instead of joining all versions.
4. If you only need existence, use **SEMI JOIN / EXISTS** and avoid emitting pairs. If picking one reference is valid, use a proven tie-breaker based on source/validity ordering.

**Never use `SUM(DISTINCT amountCents)` to patch over duplication**: two distinct purchases can share the same dollar amount. Deduplicate via **event identity/operation ID** or fix the join contract, never via an amount scalar that can legitimately coincide.

### When Should Aggregation Happen Before Joining?

If you only need totals by `tenantId,sku` and category is an immutable N:1 attribute at the snapshot, you can **group facts locally first**, merge partials by key, and then join the smaller set of groups against the dimension:

```text
Huge fact
   -> partial SUM/COUNT by (tenantId,sku)
   -> merge by same key
   -> join unique Catalog
   -> category aggregates
```

This cuts shuffle/join rows dramatically, yet preserves semantics only when **join cardinality, filters, and grain** allow it. For instance, if filters depend on per-record event time or references vary by version, grouping by SKU early discards the details needed to select the right reference. For AVG, merge `(sum,count)` rather than adding or averaging averages arbitrarily.

## 8. Join Keys, Nulls, Normalization, and Stable Partitioning

**Key normalization must match on both sides.** Suppose facts contain `" sku-a "` while catalog has `"SKU-A"`; if business rules treat them as one SKU, normalize before `hash` and before `equals`. Partitioning on raw values while joining on normalized values can route matching logical keys to **different owners**.

Primary risks:

| Risk | Consequence | Mitigation |
|---|---|---|
| Tenant omitted from key | Cross-tenant matches, extra fan-out, data leaks | Use properly namespaced composite keys |
| Whitespace/casing differences | Missed matches despite matching business SKU | Versioned normalization on both sides |
| Differing Unicode normalization | Visually identical keys with different bytes | Explicit encoding/normalization contract |
| `null` in SQL equality | Does not match via `=`, even when both are null | Follow SQL semantics or explicit null-safe equality |
| Differing hash versions/nodes | Sides route to different owners | Unified partitioner/schema version with migrations |
| Differing decimal/UUID/timestamp casts | Mismatched key identities | Standardize types, units, and canonical formats |
| Hot key with heavy volume | One partition overloads | Semantics-preserving skew handling |

### Null Is a Semantic State, Not a Dummy Key

Under SQL `a = b`, if either side is `NULL`, the comparison yields `UNKNOWN`, not a match. Converting every null to `"NULL"` and hashing it matches **all keyless records together**, causing massive fan-out and bogus outputs.

Under **INNER JOIN**, keyless records can be filtered per validation policy. Under **LEFT JOIN**, when a null key fails to match, left facts may still emit with null right fields. Requiring null-safe equality or a shared "unknown" business key is a **distinct contract** that must be tested explicitly.

### Do Not Use Java `hashCode` as a Default Distributed Contract

`JoinStrategiesDemo` uses `JoinKey.hashCode()` for illustration. Real systems need a **versioned, stable partitioner** independent of serialization quirks, physical partition count, or run-to-run changes. You can use a fixed number of **logical key groups** mapped to workers for rescaling, while changes to hashes or key normalization still require state and data migration.

**Co-partitioning** does not mean "both tables have 16 partitions." Both sides must share **identical partition keys, hash/partitioner versions, and compatible mappings**. If one side partitions by `sku` and the other by `(tenantId,sku)`, equal partition counts still fail to align keys.

## 9. Skew: One Hot Key Breaks Balance Despite Many Workers

`hash(key) % N` can distribute **distinct key counts** evenly while failing to balance **records or bytes**, especially when one SKU is wildly popular:

```text
Worker 0:  5% records
Worker 1:  7% records
Worker 2: 83% records (SKU-HOT)
Worker 3:  5% records
```

Worker 2 becomes a *straggler*: other workers finish and wait on it. In shuffle hash joins, hot keys can cause:

- Every upstream worker to stall on the hot partition.
- One owner's hash index or pending buffer to blow past RAM.
- N:M matches to emit massive outputs that adding partitions will not cure.
- Final completion governed by the slowest worker's **tail latency**.

### Handling Skew While Preserving Semantics

**For N:1 enrichment** (one catalog row per key), spread hot-key facts across subpartitions/salts and **replicate only the matching reference row** to those subpartitions:

```text
P(key=HOT, salt=0) -> worker 0 + Catalog(HOT, salt=0)
P(key=HOT, salt=1) -> worker 1 + Catalog(HOT, salt=1)
P(key=HOT, salt=2) -> worker 2 + Catalog(HOT, salt=2)

Each fact goes to one salt.
Reference copies go to every needed salt.
```

This increases probe parallelism without multiplying matches per fact, **provided** routing and reference replication obey the contract. Never replicate both sides arbitrarily and join all copies—that multiplies output counts.

**For N:M joins**, splitting one key across subpartitions is harder: every valid pair must meet **exactly once**. Block/cell partitioning, controlled replication, or specialized joiners may be needed. Even with higher parallelism, **`L(k)×R(k)` outputs still exist by business definition**; no partitioning trick removes required output volume when all pairs are wanted.

### Other Mitigations

- Detect heavy hitters early via reliable stats/sampling.
- Broadcast small reference tables so **facts keep their existing spread**, avoiding funneling a hot SKU to one node.
- Local pre-aggregation before shuffle when totals and join semantics allow.
- Dedicate resources or bound in-flight outputs for hot keys.
- Hash repartition further by a secondary key **only if** join conditions remain valid.
- Use spill/external sort to avoid OOM when a partition exceeds RAM.

Never choose broadcast merely because of skew if the reference table exceeds each worker's RAM. And never silently drop matches due to big outputs when accurate reports are required.

## 10. Network Shuffle, Memory Budgets, and Spill Strategies

Distributed joins consume **multiple resources simultaneously**:

| Resource | Partitioned Join | Broadcast Join |
|---|---|---|
| Network | Shuffles both sides if not co-partitioned | Replicates dimension and refreshes as needed |
| Heap/state | Local hash index, input/output buffers | Full dimension copy + index **on every worker** |
| CPU | Hashing, serialization, deserialization, build/probe | Repeated index builds, local probing |
| Disk | Shuffle spill, external join, or state backend | Cache/broadcast spill if engine supports it |
| Checkpoints | Keyed state/buffers, source positions | Reference snapshot/version and local state |
| Latency | Sensitive to network exchange and stragglers | Avoids fact network move, yet waits on broadcast barrier |

Suppose a worker has **2 GiB RAM available for operators**, a deserialized broadcast hash index takes **1.7 GiB**, and fact buffers, join outputs, and runtime need **0.6 GiB**. Expected total **2.3 GiB** exceeds budget even though the downloaded dimension file was only 500 MiB. Broadcast is unsafe without reliable spill or plan fallback.

### Multi-Dimensional Quotas

- `maxDimensionBytes` before and after deserialization.
- `maxHashIndexEntries`, `maxJoinStateBytes`, and `maxPendingPerKey`.
- `maxShuffleBytesInFlight`, `maxNetworkRequests`, and receive buffers.
- `maxOutputRowsInFlight` and `maxOutputBytesInFlight` from fan-out.
- `maxConcurrentBuilds` when workers run multiple joins/queries simultaneously.
- `maxRetryAttempts` and age limits for failed chunks.

**Disk bytes do not equal heap bytes.** Java objects, `HashMap` buckets, metadata, and GC add overhead; benchmark on real data with headroom. Spilling also requires checking disk capacity, I/O bandwidth, temp-file cleanup on failure, and lossless retries.

### If Broadcast Exceeds Limits Mid-Run

A runtime can switch to a shuffle plan when a dimension proves larger than estimated **only if it supports safe adaptive joins with clean rollback/commit boundaries**. Never emit half the output via broadcast, switch to shuffle, and re-append everything without idempotency—that duplicates output. Without safe adaptive fallback, fail early, emit metrics, and retry with a different plan on the same snapshot.

## 11. INNER/LEFT Are Simpler Than RIGHT/FULL Under Broadcast

For a **LEFT JOIN** from Purchases (large) to Catalog (small), each worker holds purchases and the **entire** catalog snapshot. It can immediately determine an unmatched purchase locally because it sees the full right table.

For **RIGHT OUTER JOIN** or **FULL OUTER JOIN**, you must know whether a Catalog row **matched on any worker at all**. If each worker checks only its **local** purchases and emits "unmatched" catalog keys, the same catalog row can:

- Match on Worker A.
- Be emitted falsely as an **unmatched reference** by Workers B and C.
- Create **spurious duplicate rows** for the same small-table row.

Example:

```text
Catalog key T1/SKU-A broadcast to A, B, C
P1 with T1/SKU-A exists only on Worker A

Worker A: T1/SKU-A matched.
Worker B: sees no P1 -> thinks unmatched (WRONG if emitted directly).
Worker C: sees no P1 -> thinks unmatched (WRONG if emitted directly).
```

**Solution:** for `RIGHT/FULL JOIN`, **merge matched flags globally** by catalog key/row identity and emit unmatched rows only after a barrier/commit, or use a **partitioned outer join** so each key has one owner. For N:M, track matched flags by **row identity** when multiple reference rows share a key, not by key alone.

| Join Type | Broadcast Large Fact + Small Dimension | Key Caveat |
|---|---|---|
| INNER | Favorable | Emit valid matches only |
| LEFT, fact on left | Favorable | Catalog copy must be complete and version-aligned |
| SEMI/EXISTS | Favorable | Only existence needed; avoid emitting all pairs |
| LEFT ANTI | Favorable | Unmatched within complete snapshot |
| RIGHT / FULL | Requires global coordination | Never let workers emit unmatched dimensions independently |
| Temporal/as-of | Possible if dimension is small | Index multiple versions and enforce event-time rules |

Not all engines support every join type in broadcast mode; optimizers may reject or rewrite plans for semantic reasons. **Never force an invalid execution plan with plan hints.**

### Post-LEFT-JOIN Filters Can Alter Semantics

This SQL:

```sql
SELECT p.purchase_id, c.category
FROM purchases p
LEFT JOIN catalog c ON p.tenant_id = c.tenant_id
                   AND p.sku = c.sku
WHERE c.category = 'BOOK';
```

eliminates `category IS NULL` rows, so unmatched facts are no longer preserved. To keep unmatched facts while matching only `BOOK` catalog rows, the condition may belong in `ON`, depending on business intent:

```sql
SELECT p.purchase_id, c.category
FROM purchases p
LEFT JOIN catalog c ON p.tenant_id = c.tenant_id
                   AND p.sku = c.sku
                   AND c.category = 'BOOK';
```

Never blame broadcast mechanics for "dropping P5" when a post-join SQL filter removed it. Filter pushdown and join reordering must also preserve outer-join semantics.

## 12. Changing Reference Tables: Snapshots, Versioning, and Temporal Joins

The example's Catalog is an **immutable snapshot `catalog-v1`**. In production, reference tables update when product names, categories, active flags, prices, or tenant rules change. Distinguish three needs:

| Need | Proper Contract |
|---|---|
| **Batch pinned at time T** | Every worker joins against **the exact snapshot/catalog version** for time T |
| **Stream enriched with latest state** | Define version/commit cutover boundaries and replay rules |
| **Temporal / as-of join** | Pick the reference effective at each fact's `eventTime`/effective time |

Catalog history example:

```text
T1/SKU-A:
  category=BOOK,  validFrom=2026-01-01, validTo=2026-07-01
  category=MEDIA, validFrom=2026-07-01, validTo=+infinity

Purchase P1: eventTime=2026-06-01 -> BOOK
Purchase P2: eventTime=2026-09-01 -> MEDIA
```

Broadcasting only the latest `MEDIA` row and joining historical purchases misclassifies P1. Build a **versioned reference index** selecting the interval where `validFrom <= eventTime < validTo`, or reconstruct an as-of snapshot per contract. Validity intervals must not overlap if N:1 per timestamp is required; overlaps must either raise conflicts or explicitly enable N:M.

### Safe Broadcast Snapshot Switchover

Conceptual protocol:

```text
Coordinator prepares Catalog v2
  |
  +-> validate schema, keys, duplicates, checksum
  +-> ship v2 to all participating workers
  +-> workers confirm v2 is ready
  |
  +-> publish activation boundary / epoch v2
  |
  +-> post-boundary facts use v2 per contract
  +-> pre-boundary/replayed facts use appropriate version
  |
  +-> retire v1 once no events still need v1
```

**Never assume** Worker A switching to v2 while Worker B stays on v1 is acceptable. If outputs must be reproducible, persist `catalogSnapshotId` or version in output/checkpoint metadata and keep referenced versions recoverable. Activation boundaries may be transaction offsets, epochs, or snapshot cutoffs—**not necessarily wall clocks**.

### CDC and Updates/Deletes

When dimensions update via CDC, revision 3 may arrive before revision 2; DELETEs may also redeliver. To materialize latest references, keep `(entityKey,revision)`, version guards, and tombstones. For deltas/patches, enforce ordering, gap buffering, and missing-range replay. Broadcasting a plain map alone cannot handle replays, out-of-order changelogs, or temporal corrections.

### When Historical Changes Require Amending Past Outputs

A retroactive update can force purchases joined last week to switch categories, requiring **compensating adjustments** to old/new category aggregates:

```text
old contribution: category=BOOK, amount=1000
new contribution: category=MEDIA, amount=1000

sum[BOOK]  -= 1000
sum[MEDIA] += 1000
```

Maintain before-images/provenance or backfill recomputation paths; never just overwrite current categories expecting historical totals to fix themselves. Choosing broadcast vs. partitioned does not replace a historical correction policy.

## 13. Batch, Stream–Table Join, and Stream–Stream Join Differ

One word "join," yet three contexts manage state very differently.

### 13.1. Bounded Batch on Fixed Snapshots

In batch, both Fact and Catalog have finite bounds:

1. Pin `factSnapshotId` and `catalogSnapshotId`.
2. Estimate filtered fact/dimension sizes and key distributions.
3. Choose broadcast or repartition/sort-merge.
4. Join the full snapshot and reconcile outputs/missing/duplicates.
5. Publish the run's results once all partitions complete and verify.

If a partition fails, tasks retry against the **same snapshot/version**; outputs need stable keys so retried partitions never append twice. For huge outputs, write per-partition staging and publish a manifest once all parts finish.

### 13.2. Stream–Table Enrichment

A continuous `Purchases` stream joins a slowly changing Catalog:

```text
Purchase stream -> [worker holding Catalog snapshot] -> enriched events
                            ^
                       broadcast vN
```

Broadcast fits when the reference is small. Explicitly define **which version each event joins** during vN → vN+1 transitions: processing-time lookup ("read current reference") vs. event-time/as-of lookup have **different semantics**.

If an event replays after Catalog changes and the rerun uses the newer reference, outputs drift. Use version pinning, materialized temporal state, or approved recompute/correction policies.

### 13.3. Stream–Stream Join

Both event streams arrive continuously and out of order:

```text
Orders stream --\
                 +--> partition by orderId --> keyed join state
Payments stream-/
```

Neither side is inherently "small and static" for broadcasting. Joins typically retain **pending state on both sides** by join key and time bounds. If an Order at 10:02 arrives after a Payment at 10:03, the operator must still match them while within the allowed interval.

Contract example:

\[
t_{\mathrm{order}}\le t_{\mathrm{payment}}
<t_{\mathrm{order}}+10\text{ minutes}.
\]

To expire an unmatched Order, track **Payment's** watermark/progress and allowed lateness; to expire a waiting Payment, track **Order's** watermark/progress symmetrically. **A fast receiver's watermark does not prove the other side has finished.** Under LEFT/OUTER JOIN, emitting unmatched rows too early may require retractions when late matches arrive.

### Broadcast State in Streaming

Some engines offer **broadcast state** to send reference updates to every worker. This is not identical to a **batch snapshot broadcast hash join**:

- Reference state updates incrementally via events/CDC rather than building once.
- Workers can observe updates and facts **interleaved**; specify ordering, versioning, and activation boundaries.
- Broadcast events themselves can replay, drop, or arrive out of order; state needs checkpoints and dedup/version guards.
- Replaying outputs requires tracking which reference version participated to reproduce or compensate accurately.

**Never assume** broadcasting a change stream automatically yields a cluster-wide consistent snapshot. Understand your runtime's exact checkpoint, state-update, and ordering semantics.

## 14. Shuffle, Ownership, and Rescaling: Correct Data Needs Correct State

Distributed keyed joins often use **logical partitions / key groups** decoupled from physical worker counts:

```text
joinKey -> stable hash -> logical partition 17
                                  |
                      owner assignment epoch 10
                                  |
                               Worker A

rescale / rebalance:
logical partition 17 -> owner assignment epoch 11 -> Worker B
```

When transferring owners:

- Move or restore related **hash indexes, pending join state, dedup markers, versions, and timers**.
- Hand off source progress/offsets and committed or pending outputs.
- Prevent the old worker from writing stale-epoch results after the new owner takes over (**fencing**).
- Ensure all records sharing a key still route to the same state domain under the new mapping.

If two workers simultaneously believe they own a partition, they can emit duplicate outputs or read different reference copies. A local `HashMap` cannot prevent split-brain. Coordinate via epochs, leases, conditional-write state stores/sinks, and runtime checkpoint barriers.

### Out-of-Order Records After Repartitioning

Shuffling does not sort events by **event time** or **revision**. If an entity emits v3 before v2, both reach the same owner, yet the owner must still pick the right state via revision/commit sequence. Non-commutative patches/deltas need sequence tracking, gap buffering, and replay. Full after-images need version guards blocking old updates from overwriting newer state.

### Concurrency Across Join Owners

Distinct keys run in parallel, yet:

- When downstream groups by **category** (not the join key), multiple workers emit partials for the same category; add a proper merge/repartition stage.
- If a transaction updates two keys sharing an invariant, per-key partitioning does not make cross-key updates atomic.
- With broadcast dimensions, each worker gets a **read-only** snapshot copy; version switches must go through atomic publication/activation rather than threads mutating shared objects.

Running `parallelStream()` on a `List` boosts **intra-JVM** parallelism without providing network shuffles, partition ownership, checkpoints, or cross-machine fencing.

## 15. Checkpoints, Sinks, and Retrying Failed Joins

Suppose partition 4's task joins 100,000 purchases and writes results, failing **after sink commit yet before source checkpoint**:

```text
Read partition 4, batch B
  -> join Catalog v1
  -> sink commits enriched rows for B
  -> CRASH before committing offset/checkpoint

Restart:
  -> re-read B
  -> re-join Catalog v1
  -> retry writing output B
```

If the sink appends unconditionally, purchases duplicate. If the rerun joins Catalog v2 instead of v1, identical output keys can receive **changed contents**, causing silent bad updates. Design **both**: output idempotency and version pinning/correction policies.

### Idempotency Keys and Output Confirmation

An N:1 enriched output contract might define:

```text
businessKey = (sourceId, purchaseId)
sourceVersion = purchaseRevision or stable eventId
referenceVersion = catalogSnapshotId (when reproducibility needed)
outputSchemaVersion = transformVersion
output = (businessKey, sourceVersion, referenceVersion,
          category, amountCents, ...)
```

Specify policies for:

- **Same-run/version replay:** write the same output effectively once; raise conflict if payload differs without valid reason.
- **New recompute run:** replace old outputs by version or publish a fresh snapshot/run; never append like an independent transaction.
- **CDC updates/deletes:** retract/UPSERT by entity version rather than re-adding after-images.
- **N:M joins:** output keys must distinguish **matching pairs** or the chosen grain; `purchaseId` alone fails when one purchase validly matches multiple rows.

### Checkpoint Invariants

Checkpoints must never advance past inputs whose outputs or required error paths are not safely handled. Across partitions, track **offset vectors** plus keyed/broadcast state checkpoint info rather than one scalar number. In parallel batches, advance the **contiguous confirmed frontier** only when every prior chunk is confirmed.

Some systems coordinate transactions across state, offsets, and sinks; others offer at-least-once and require idempotent sinks. **Never claim end-to-end exactly-once** merely because a distributed join uses a checkpointed state backend.

### Typical Failure Windows

| Failure Point | Risk | Safe Recovery |
|---|---|---|
| Before shuffle | Inputs have not reached target owners | Replay from saved source position |
| During network exchange | Partitions receive missing or duplicate rows | Keyed exchange protocol/replay with barriers |
| After building in-RAM index | Index lost on worker crash | Rebuild from exact snapshot version or restore state |
| After join, before sink | New output resides only in RAM | Replay and recompute from consistent snapshot/state |
| After sink commit, checkpoint unsaved | Duplicate outputs on replay | Upserts/idempotency/transactions |
| Uncertain commit outcome | Timeout when remote may have committed | Check commit markers or idempotent retry |
| Rescale with pending state | Events split across old and new owners | Fencing + restore checkpoint/state/offsets |
| Catalog switches v1→v2 mid-replay | Non-reproducible outputs | Pin versions or define explicit correction paths |

## 16. Backpressure and Error Handling When Joins Fall Behind

A join can bottleneck on network shuffle, dimension index building, probing, output emission, or sink writes. Adding workers alone may not help due to hot keys, bandwidth caps, or oversized dimension builds.

```text
Source ----> [bounded repartition queue] ----> join owner
                  ^                            |
                  |                            v
           upstream backpressure      [bounded output buffer]
                                               |
                                               v
                                         sink commit
                                               |
                                               v
                                           checkpoint
```

### Policies at Resource Limits

| Condition | Proper Action | Dangerous Action |
|---|---|---|
| Shuffle queue full | Pause source, cap in-flight, durable retry/batch | Drop records and commit offsets |
| Broadcast dimension exceeds RAM | Fail early, switch plan if rollback-safe, bounded spill | OOM and expose partial output as complete |
| One key generates huge matches | Stream outputs in batches, backpressure, byte quotas | Arbitrarily truncate matches while claiming accuracy |
| Missing reference | `LEFT JOIN` null/side-output or retry per policy | Substitute another tenant's catalog |
| Two references for N:1 key | Quarantine/fail, investigate source | Randomly pick first or last |
| Workers hold mixed snapshot versions | Barrier/retry on unified snapshot | Mix v1 and v2 outputs without metadata |
| Sink timeout with uncertain commit | Inspect marker/retry by stable key | Append blindly without idempotency |
| Worker/partition loses progress | Restore state and offsets per protocol | Boot empty map and process replays as fresh |

**Backpressure does not make RAM queues durable.** If a source acks before downstream takes durable ownership, crashes lose data. Retry responsibility transfers only when the handoff protocol guarantees durability.

### When Joins Must Wait for References

In stream–table enrichment, you can emit unmatched via `LEFT JOIN` or **wait for Catalog arrival** if references are mandatory. When waiting:

- Cap pending entries by key, bytes, and age.
- Set deadlines by processing time or event-time watermark depending on semantics.
- Define unmatched/quarantine emission on expiry.
- Checkpoint pending state so crashes never drop records.
- Handle late-arriving references via updates/retractions if provisional outputs already published.

Never convert every missing reference into a "transient error" held indefinitely, nor silently drop rows on expiry if the contract mandates reconciliation.

## 17. Security and Access Control in Broadcasts

Replicating a small table to **every worker** is a **data-distribution** decision, not purely a speed tweak. Reference tables may hold internal pricing, customer attributes, or tenant-private data.

Safeguards to evaluate:

- **Scope broadcasts tightly:** send only to authorized workers/jobs/tenants.
- **Project and filter before broadcast:** send only join keys and needed columns; strip unrelated sensitive fields.
- **Tenant-aware keys and authorization:** `tenantId` in join keys prevents mis-joins, yet **never replaces access control** if workers can read across tenants.
- **Encrypt and protect intermediate data:** secure shuffle/broadcast channels, storage, caches, and checkpoints per environment.
- **Revoke versions and clean up:** purge old broadcast caches/snapshots per retention; never leave sensitive data on workers no longer authorized.
- **Minimize logs/metrics:** never log raw sensitive payloads or turn customer IDs into high-cardinality metric labels.

A fast broadcast join that widens unauthorized data exposure **is not** an acceptable optimization.

## 18. Measuring and Selecting Strategies From Real Data

Never benchmark two in-JVM `List`s and conclude broadcast is always faster. Measure per stage on a cluster:

| Metric | Purpose |
|---|---|
| Post-filter `fact_rows` / `fact_bytes` | Actual fact volume entering the join |
| Post-filter `dimension_rows` / `dimension_bytes` | Broadcast eligibility threshold |
| `dimension_hash_index_bytes` | Real RAM per built reference copy |
| `shuffle_bytes_sent/received` | Exchange cost; avoid checking raw file totals alone |
| `broadcast_bytes_per_worker` / `broadcast_wait_time` | Replication and barrier overhead |
| `partition_rows_max/avg` | Record-count skew |
| `partition_bytes_max/avg` | Byte skew, spotting oversized payloads |
| `hot_key_rows` / `hot_key_latency` | Hot-key straggler detection |
| `join_matches` / `unmatched_left` / `unmatched_right` | Reconciling results per join type |
| `join_fanout_ratio` | Spotting row multiplication vs. expected grain |
| `spill_bytes` / `spill_io_latency` | RAM exhaustion and external processing |
| `join_output_bytes_inflight` | Risk of fan-out saturating the sink |
| `sink_commit_rate` / `sink_ack_latency` | Sustained durable write throughput |
| `checkpoint_duration` / `restore_duration` | Recovery/sync overhead |
| `reference_snapshot_version` | Catching workers on mismatched versions |

### Sound Benchmarking Process

1. Pin **identical fact and catalog snapshots**, key normalizations, filters, join types, and transform versions.
2. Run partitioned and broadcast across worker configs; measure **network, peak RAM, skew, CPU, p95/p99 stage times, and sink throughput**.
3. Include **hot keys**, duplicate reference keys, large payloads, nulls, multiple tenants, and boundary timestamps.
4. Reconcile **identical output grain** before comparing speed; a plan dropping unmatched rows looks fast only because it is wrong.
5. Inject faults: kill workers, restart from checkpoints, and rebalance during Catalog version transitions.
6. Re-run capacity planning whenever stats or worker counts shift; yesterday's "small table" may no longer be small.

### Avoid Optimizing the Wrong Target

If downstream needs only `EXISTS` or group totals, **semi-joins or pre-aggregation** often shrink data far more than flipping shuffle to broadcast. If a reference is reused across many jobs, **snapshot caching** saves network—with proper versioning/retention. If SQL filters out 99% of a dimension pre-join, size the **post-filter** table rather than raw table size.

## 19. Testing Data Correctness and Recoverability

### Java Tests Across Shard Counts on the Same Dataset

You can add these checks **inside `JoinStrategiesDemo.main`**, where `facts` and `catalog` are defined:

```java
for (int shardCount : List.of(1, 2, 3, 5, 16)) {
    var byPartition =
        partitionedLeftJoin(facts, catalog, shardCount, "catalog-v1");
    var byBroadcast =
        broadcastLeftJoin(facts, catalog, shardCount, "catalog-v1");
    if (!byPurchaseId(byPartition).equals(byPurchaseId(byBroadcast))) {
        throw new AssertionError(
            "Plan equivalence failed at shards=" + shardCount
        );
    }
}

List<Catalog> duplicateCatalog = new ArrayList<>(catalog);
duplicateCatalog.add(new Catalog(
    new JoinKey("T1", "SKU-A"), "WRONG", "catalog-v1"
));
boolean duplicateRejected = false;
try {
    broadcastLeftJoin(facts, duplicateCatalog, 3, "catalog-v1");
} catch (IllegalStateException expected) {
    duplicateRejected = true;
}
if (!duplicateRejected) {
    throw new AssertionError("N:1 duplicate reference was hidden");
}

List<Catalog> mixedSnapshot = new ArrayList<>(catalog);
mixedSnapshot.add(new Catalog(
    new JoinKey("T1", "SKU-C"), "NEW", "catalog-v2"
));
boolean versionRejected = false;
try {
    partitionedLeftJoin(facts, mixedSnapshot, 3, "catalog-v1");
} catch (IllegalStateException expected) {
    versionRejected = true;
}
if (!versionRejected) {
    throw new AssertionError("Mixed snapshots were accepted");
}
```

**Test limitation:** this exercises only two in-RAM algorithms over one snapshot. It does not prove capacity/bandwidth, network exchange integrity, sink transactions, or cluster recovery.

### Integration Test Matrix

| Scenario | Data or Incident | Expected Outcome |
|---|---|---|
| Normal N:1 | 5 fact rows, 3 dimension rows | LEFT 5 rows, INNER 4 rows |
| Two tenants sharing SKU | `T1/SKU-A` and `T2/SKU-A` | BOOK and DEVICE never cross-contaminated |
| Missing reference | `P5/SKU-C` | LEFT retains null; INNER drops P5 |
| Duplicate reference key | Two `T1/SKU-A` catalog rows | Fails N:1 or handles N:M per contract |
| N:M join | 1,000 left × 300 right on same key | 300,000 pairs if valid; output quota enforced |
| Varying shard counts | 1, 2, 3, 5, 16 shards | Identical results after normalizing order |
| Null keys | Missing key on one/both sides | SQL null semantics or proper reject path |
| Hash skew | 80% of facts on one key | Hot owner flagged; no dropped pairs |
| Hot-key salting | Facts split across salts, ref replicated | Each fact matches exactly one ref in N:1 |
| Missing broadcast on one worker | One node lacks Catalog v1 | Never publishes mixed/broken version output |
| Mid-job version change | v1→v2 during execution | Pinned/activated at boundary; reproducible outputs |
| Temporal as-of | Purchases before/after category change | Exact validity interval selected |
| RIGHT/FULL with broadcast | Ref matches on only one worker | Never emitted as unmatched from other workers |
| Out-of-order CDC | Revision 3 before revision 2 | Old revision never overwrites newer ref |
| Skewed order/payment streams | Event times match, arrivals diverge | Matches within allowed lateness |
| Late event post-cleanup | Arrives past watermark | Side-output/correction; never corrupts finalized result |
| Worker crash after shuffle | One partition incomplete | Replay without input loss |
| Crash after sink commit | Unpersisted offset/checkpoint | Idempotent retry without duplicate output |
| Rescale 4→8 workers | Reassign keyed state | Keys, timers, versions, and offsets move to right owners |
| Insufficient RAM failure | Broadcast index exceeds budget | Safe fail/spill/fallback without uncontrolled OOM |
| Network partition | Two owners claim write authority | Fencing/epoch blocks stale writes |
| Source replay | Same `purchaseId`/`eventId` redelivered | Single effect within idempotency scope |
| Security | T2 data restricted from T1 jobs | Workers and caches obey access controls |

### Comparing Against a Reference

Build a **golden result on a fixed snapshot** using an implementation checking cardinality and identity, then compare both distributed plans by:

- Set of matched `(purchaseId,referenceRowId)` pairs, or `purchaseId` for N:1.
- Matched/unmatched/invalid counts per join type.
- Sums and counts **at the exact grain**, in matching units, guarded against overflow.
- Reference and source versions used.
- Post-crash/replay result matching the failure-free run.

For N:M joins, `Map<purchaseId,Joined>` is structurally wrong since one purchase validly appears multiple times; reconcile using **multisets / row-pair identities with multiplicity** or sort by full result key. Never force an N:M plan into N:1 just to make row counts "match."

## 20. Checklist for Choosing Partitioned vs. Broadcast Join

1. **Join semantics** clear: INNER/LEFT/RIGHT/FULL/SEMI/ANTI or temporal? Do outer joins need global unmatched tracking?
2. **Join keys** include tenant/namespace, null semantics, normalization, and matching partitioner versions on both sides?
3. **Cardinality** verified: unique N:1 dimension, or valid N:M needing all pairs?
4. **Snapshots/versions** of reference tables pinned across every worker, including restarts/backfills?
5. Are **fact and dimension already co-partitioned** on the same key? How many bytes must actually shuffle?
6. Does the **post-filter small table** fit each worker's RAM after deserialization/hash build alongside concurrent jobs?
7. Are **broadcast network costs** and copy counts sized for real worker/slot counts and refresh cadence?
8. Does **skew/hot keys** overload one partition or trigger massive N:M fan-out?
9. If using **salting/replication**, does every valid match still appear once?
10. Does **streaming** need stream–table lookups or two-sided stateful stream–stream joins? How are watermarks/allowed lateness set?
11. Do **CDC/temporal dimensions** have version guards, before/after images, tombstones, as-of indexes, and historical corrections?
12. Are **output grain** and downstream aggregates protected against row multiplication and replays?
13. Do **checkpoints/state/offsets** recover alongside partition owners, reference snapshots, event-time timers, and sink state?
14. Do **retries and sinks** enforce stable output keys, idempotency/transactions, uncertain-commit checks, and stale-worker fencing?
15. Are **resources** bounded with quotas for memory, hash indexes, pending joins, shuffle, in-flight outputs, retries, and disk spill?
16. Does **security** restrict which tables/columns/tenants broadcast to workers and clean up stale copies?
17. Do **tests** cover skew, nulls, duplicate references, N:M, RIGHT/FULL, varied shards, mixed snapshots, crashes/rebalances, and output reconciliation?
18. Do **benchmarks** compare confirmed sink throughput, network bytes, peak worker RAM, tail latency, and accuracy on identical data?

**Conclusion:** Both distributed join strategies solve the same requirement—**bringing joinable data together**—yet execute differently: **partitioned/shuffle join** routes matching keys from both sides to one owner; **broadcast join** replicates a small reference table to nodes holding large facts. The right choice depends on network cost, per-worker RAM, key distribution, join type, match cardinality, and snapshot lifecycle. Either way, a DATA_PROCESSING pipeline stays trustworthy only when preserving **join semantics and grain**, isolating tenants, handling versioned/event-time updates, bounding state and fan-out, and coordinating checkpoints, idempotent sinks, and reconciliation so distributed execution neither drops nor duplicates data.

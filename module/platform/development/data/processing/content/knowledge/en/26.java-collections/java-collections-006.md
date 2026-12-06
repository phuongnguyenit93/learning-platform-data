# Rules for Handling Duplicate Keys When Merging Data

> **Chapter:** Collections in Java  
> **Module:** DATA_PROCESSING  
> **Goal:** Identify key collisions when ingesting, merging, and aggregating data; choose the right policy among failing, deduplicating, keeping the latest version, merging fields, accumulating, or flagging conflicts; use Java 17 Map, Set, Collections, and the Stream API; preserve determinism, source lineage, and state when scaling from single-JVM batches to streaming or distributed processing.

A pipeline merges a product catalog from multiple files, snapshots, and processing branches. Two rows share productId=SKU-A. One row is version 1 of the product price, another is version 2; a third row is a replay of version 2. If a developer simply calls Map.put(), whichever value arrives last overwrites the previous one. Results can then depend on file read order, thread scheduling, or packet arrival timing.

Conversely, if two rows sharing productId are **two independent payment transactions**, overwriting loses revenue. You must distinguish **entity identity keys**, **version/event identity keys**, and **aggregation group keys** before choosing how to handle duplicates.

The central question is not “which Java method handles duplicate keys automatically?”, but rather: **What is the business relationship between two values sharing a key, and what must the right result be when order changes or work splits across workers?**

## 1. Duplicate Keys Are Normal; Merge Policy Is the Business Logic

A Map maps each key K to **at most one value V at a time**. When multiple input rows produce the same K, choose one of these contracts:

- **Strict uniqueness:** Two rows sharing a key are an error; report a conflict instead of overwriting.
- **Exact replay:** Two records share identity and identical canonical payload; apply only one business effect.
- **Versioned update:** Same entity, different versions; keep the newer sourceVersion.
- **Source precedence:** Two sources supply the same field; pick the authoritative source per approved rules.
- **Multi-value grouping:** One key legitimately owns multiple records, requiring a List/Set or nested structure.
- **Aggregation:** One group key has multiple independent contributions; compute sum/count/min/max with an appropriate combiner.
- **Tombstone:** A newer version confirms the entity was deleted; never resurrect it from a late-arriving older record.
- **Conflict:** Same key/version with incompatible values; isolate the error and investigate.

Map.merge can express many of these rules, yet **cannot decide on its own** which rule fits the business domain.

### Key Types Often Confused

| Key Type | Example | Meaning | Usage |
| --- | --- | --- | --- |
| Business entity key | productId=SKU-A | One entity across time | Versioned state, tombstone |
| Logical event key | (sourceId,eventId) | One logical transaction/change | Replay dedup, conflict |
| Aggregate group key | (day,productId,currency) | Group combining independent transactions | Sum/count |
| Source position | (topic,partition,offset) | Source position for checkpoint/replay | Inbox, progress, never replaces eventId |
| Versioned identity | (productId,sourceVersion) | One specific change | Verify canonical payload |
| Join key | order.customerId → customer.id | Relates datasets | Check cardinality |

**Do not use productId to deduplicate payments:** Two purchases of the same product are usually two valid events; distinguish them by payment eventId first, then aggregate by productId.

## 2. Key Collisions Differ from Hash Collisions

Two keys are treated as equal by HashMap when equals() returns true, paired with consistent hashCode(). A hash collision simply means two distinct keys share the same hashCode; HashMap still separates them via equals.

~~~java
Map<String, Integer> amounts = new HashMap<>();
amounts.put("FB", 1);
amounts.put("Ea", 2);

// "FB" and "Ea" share the same hashCode,
// yet are not equal via equals.
System.out.println(amounts.size()); // 2
~~~

In pipelines, “duplicate key” should refer only to **the same logical key after canonicalization**, never sharing a hash bucket.

### equals, hashCode, and Mutable Keys

- Java records normally derive equals/hashCode from their components; key components must carry consistent semantics.
- If an object used as a HashMap key mutates fields involved in equals/hashCode, lookups can fail to locate the entry.
- In TreeMap, Comparator defines key equivalence: compare(a,b)==0 causes two keys differing under equals to be treated as one key.
- A comparator comparing only product price is unsuitable as a product key: two distinct SKUs can share the same price.
- If IDs are case-insensitive per source, normalize before creating keys; never blindly uppercase if the source distinguishes SKU-A and sku-a as separate entities.

Changing an ID normalization algorithm can collapse keys that used to be distinct into a single key. That is a **data and identity-contract migration**, not merely swapping a String call.

## 3. Map APIs That Can Accidentally Mask Conflicts

| API | When Key Already Has a Value | Risk |
| --- | --- | --- |
| put(k,v) | Replaces old value with v | Last-arrival-wins |
| putAll(other) | Writes each entry of the other Map | Unchecked overwrite |
| putIfAbsent(k,v) | Keeps existing value if non-null | First-arrival-wins, hides conflicts |
| merge(k,v,fn) | Combines old/new via fn | Wrong if merge law is unsuitable |
| compute(k,fn) | Recomputes from current value | fn returning null deletes entry |
| computeIfAbsent(k,fn) | Creates value if none or null | Does not guard external races |
| replace(k,v) | Replaces only existing keys | Does not check version automatically |
| replace(k,expected,new) | Replaces when current matches expected | Local CAS is not a cross-system transaction |
| Map.of / Map.ofEntries | Factory from constant pairs | Duplicate keys rejected |

### Silent Overwrites with put

~~~java
Map<String, String> status = new HashMap<>();
status.put("ORDER-1", "CREATED");
status.put("ORDER-1", "PAID");
System.out.println(status.get("ORDER-1")); // PAID
~~~

Reversing the two calls prints CREATED. If an older event arrives late, the result flips backward. For event updates, use an **authoritative sourceSequence/version** or rule-governed state merge.

### putIfAbsent Cannot Catch Bad Duplicates

~~~java
Map<String, BigDecimal> seen = new HashMap<>();
seen.putIfAbsent("E01", new BigDecimal("100.00"));
seen.putIfAbsent("E01", new BigDecimal("90.00"));
~~~

The result remains 100.00, yet data with the **same eventId and different amount** was hidden. Safe deduplication must compare canonical payloads for the same logical identity; on mismatch, flag CONFLICT or apply a version-resolution policy.

### null Carries Special Semantics

HashMap allows null keys/values, whereas Map.merge requires a non-null value argument. If the remapping function returns null, merge **deletes the entry**. Returning null from compute can also delete the entry. putIfAbsent treats a key mapped to null as having no value.

Therefore never overload null for DELETED, MISSING, INVALID, and NOT_YET_LOADED. Use explicit versioned enums/records/tombstones, especially when older records can arrive late.

## 4. Collectors.toMap Demands a Policy on Duplicate Keys

~~~java
record Product(String id, int price) {}
List<Product> source = List.of(
    new Product("A", 100),
    new Product("A", 110)
);

// Duplicate key error: missing merge function.
Map<String, Integer> prices = source.stream()
    .collect(Collectors.toMap(
        Product::id,
        Product::price
    ));
~~~

Throwing by default is helpful when the contract requires one row per key. Never silence this error with an arbitrary merge function without knowing whether the data represents updates, replays, or payment contributions.

### Policies That Can Be Encoded

~~~java
// Keep earlier-seen: depends on encounter order.
(a, b) -> a

// Keep later-seen: also depends on order.
(a, b) -> b

// Pick max: valid only when business genuinely wants MAX.
(a, b) -> Math.max(a, b)

// Sum contributions: valid only when elements are independent.
(a, b) -> Math.addExact(a, b)

// Accept only replays with identical canonical payloads.
(a, b) -> {
    if (!a.equals(b)) {
        throw new IllegalStateException("Conflicting key");
    }
    return a;
}
~~~

Picking max price can be **wrong** when a newer update is a price drop from 100 down to 80. Picking min is no universal rule either. **Version + authority + conflict policy** determine the active record.

### toMap Supplier Alters the Concrete Map

~~~java
Map<String, Long> rowCounts = source.stream()
    .collect(Collectors.toMap(
        Product::id,
        ignored -> 1L,
        Long::sum,
        TreeMap::new
    ));
~~~

This counts **rows per productId**, not the current price. TreeMap creates stable key ordering for reporting; it does not resolve business conflicts. Null valueMappers are typically invalid in standard Collectors.toMap; define filtering/classification for nulls before collecting.

## 5. groupingBy Differs from toMap and Does Not Deduplicate Replays

A product with multiple valid order lines may require a List:

~~~java
record Line(
    String eventId, String product, BigDecimal amount
) {}

List<Line> lines = List.of(
    new Line("E01", "A", new BigDecimal("100.00")),
    new Line("E02", "A", new BigDecimal("40.00")),
    new Line("E03", "B", new BigDecimal("50.00"))
);

Map<String, List<Line>> byProduct = lines.stream()
    .collect(Collectors.groupingBy(Line::product));

Map<String, Long> counts = lines.stream()
    .collect(Collectors.groupingBy(
        Line::product, Collectors.counting()
    ));
~~~

If E01 enters the List twice due to source redelivery, groupingBy/counting **still counts it twice**. Before business aggregation, deduplicate by logical eventId; never treat productId as event identity.

| Requirement | Tool | Rules Still Needed |
| --- | --- | --- |
| One authoritative value per key | toMap + merge function | Version, conflict, tombstone |
| All values in a group | groupingBy(toList) | Retention and memory |
| Count deliveries | groupingBy(counting) | Distinct from unique event count |
| Retain set of IDs | groupingBy(mapping(toSet)) | Canonical equals/hashCode |
| Total amount per group | toMap(sum) or reducing | Event dedup, currency, precision |
| Multiple versions of a key | Map<Key,NavigableMap<Version,V>> | Same-version conflict, TTL |

groupingBy(toList) consumes memory linear in record count. If only sums/counts are needed, keep compact state after ensuring each logical event is counted once.

## 6. Write the Merge Contract Before Picking a Data Structure

A contract should specify:

1. **Input grain:** Is a row an entity snapshot, change event, order line, or payment?
2. **Canonical key:** How do trim/uppercase/collation/namespace work?
3. **Identity:** Is uniqueness by productId or (productId,version)/(tenantId,eventId)?
4. **Replay:** Same identity/payload may repeat; how are replays counted and evidenced?
5. **Conflict:** Same identity with different payload—fail, quarantine, or resolve?
6. **Source authority:** If two sources provide conflicting info, which holds authority?
7. **Version ordering:** Is sourceSequence/version authoritative; are tie-breakers needed?
8. **Tombstone:** Deletions carry versions; can older replays resurrect entities?
9. **Merge algebra:** Which fields are associative/commutative/idempotent?
10. **Temporal scope:** Latest by event time, source version, or processing time?
11. **Output:** Which active views, audit versions, conflict side outputs, and metrics?
12. **Recovery:** Does rerunning the same data or changing shard counts produce identical output?

Sources can provide reliable sourceVersions. Two workers' clocks cannot: **later arrival does not mean newer data**.

## 7. Fixture: Catalog with Replays, Updates, and Tombstones

Suppose a pipeline merges snapshots and changelogs of a USD product catalog. Each row has sku, version, source, priceUSD, and deleted.

- **sku:** Entity key.
- **(sku,version):** Identity of one logical update.
- **Same (sku,version), same canonical payload:** Valid replay.
- **Same (sku,version), different payload:** Conflict; never use first-wins.
- **Higher version:** Replaces older versions, even when **price drops** or the new row is a tombstone.
- **Tombstone:** Marks deleted=true with higher version; price 0.00 in the fixture is a convention, not a free active item.
- **Source:** ERP in the fixture; multi-source rules are addressed later.

### 7.1. Input Data

| Row | sku (raw) | Version | Source | Price USD | Deleted | Meaning |
| ---: | --- | ---: | --- | ---: | --- | --- |
| 1 | sku-a | 1 | ERP | 100.00 | false | Old A |
| 2 | SKU-B | 1 | ERP | 50.00 | false | Old B |
| 3 | SKU-C | 1 | ERP | 20.00 | false | Old C |
| 4 | SKU-A | 1 | ERP | 100.00 | false | Replay A v1 |
| 5 | SKU-A | 2 | ERP | 110.00 | false | A updated |
| 6 | SKU-B | 2 | ERP | 55.00 | false | B updated |
| 7 | SKU-C | 2 | ERP | 25.00 | false | C updated |
| 8 | SKU-D | 1 | ERP | 15.00 | false | Active D |
| 9 | SKU-C | 2 | ERP | 25.00 | false | Replay C v2 |
| 10 | SKU-E | 1 | ERP | 30.00 | false | New E |
| 11 | SKU-D | 2 | ERP | 0.00 | true | D deleted |
| 12 | SKU-F | 1 | ERP | 8.00 | false | New F |

### 7.2. Reconciliation Summary

| Metric | Value |
| --- | ---: |
| Raw rows | 12 |
| Unique versioned identities (sku,version) | 10 |
| Exact replays | 2 |
| Number of sku keys | 6 |
| Superseded older distinct revisions | 4 |
| Latest records, including tombstones | 6 |
| Latest tombstones | 1 |
| Active products | 5 |
| Sum of prices across 5 active products | 228.00 USD |

Latest states:

~~~text
SKU-A -> v2 price=110.00 ACTIVE
SKU-B -> v2 price=55.00  ACTIVE
SKU-C -> v2 price=25.00  ACTIVE
SKU-D -> v2 deleted=true TOMBSTONE
SKU-E -> v1 price=30.00  ACTIVE
SKU-F -> v1 price=8.00   ACTIVE

activePriceSum = 110 + 55 + 25 + 30 + 8 = 228.00 USD
~~~

**Sum of list prices is not revenue.** It serves merely as a checksum of the merged Map; revenue must come from payments with unique eventIds joined against prices/dimensions at permitted effective times.

### 7.3. Why Retain Tombstones?

Once D v2 deleted=true is applied, if D v1 arrives late, calling Map.remove("SKU-D") and forgetting the tombstone's version lets D v1 resurrect. Retain D v2 in **merged state**, while excluding D from the **active sellable view**.

Tombstones can be compacted per retention/replay horizons and authoritative sources, yet never evicted too early while older records can still replay.

## 8. Java 17: Latest-by-Version Selection and Conflict Blocking

This code simulates merging fixture rows across 1, 2, 3, 4, and 5 shards. Shards build local Maps before merging. It separates **same-revision replays** from **superseded older revisions** and uses BigDecimal rather than double for price checks.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class DuplicateKeyMergeDemo {
    record Raw(
        String sku, long version, String source,
        String priceText, boolean deleted
    ) {}

    record Update(
        String sku, long version, String source,
        BigDecimal price, boolean deleted
    ) {}

    record RevisionKey(String sku, long version) {}

    record Result(
        SortedMap<String, Update> latestBySku,
        int rawRows,
        int uniqueRevisions,
        int identicalReplays
    ) {
        Result {
            latestBySku = Collections.unmodifiableSortedMap(
                new TreeMap<>(latestBySku)
            );
        }

        int supersededRevisions() {
            return uniqueRevisions - latestBySku.size();
        }

        long tombstones() {
            return latestBySku.values().stream()
                .filter(Update::deleted).count();
        }

        SortedMap<String, BigDecimal> activePrices() {
            SortedMap<String, BigDecimal> out =
                new TreeMap<>();
            latestBySku.forEach((key, item) -> {
                if (!item.deleted()) {
                    out.put(key, item.price());
                }
            });
            return out;
        }

        BigDecimal activeTotal() {
            return activePrices().values().stream()
                .reduce(
                    new BigDecimal("0.00"),
                    BigDecimal::add
                );
        }
    }

    static String required(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                "Missing required value"
            );
        }
        return raw.trim();
    }

    static Update normalize(Raw raw) {
        Objects.requireNonNull(raw);
        String sku = required(raw.sku())
            .toUpperCase(Locale.ROOT);
        String source = required(raw.source())
            .toUpperCase(Locale.ROOT);

        if (!sku.matches("SKU-[A-Z]")) {
            throw new IllegalArgumentException(
                "Invalid SKU: " + sku
            );
        }
        if (raw.version() <= 0L) {
            throw new IllegalArgumentException(
                "Version must be positive"
            );
        }
        if (!Set.of("ERP", "CRM").contains(source)) {
            throw new IllegalArgumentException(
                "Unsupported source"
            );
        }

        BigDecimal price = new BigDecimal(
            required(raw.priceText())
        ).setScale(2, RoundingMode.UNNECESSARY);

        if (raw.deleted()) {
            if (price.signum() != 0) {
                throw new IllegalArgumentException(
                    "Tombstone price must be 0.00"
                );
            }
        } else if (price.signum() <= 0) {
            throw new IllegalArgumentException(
                "Active price must be positive"
            );
        }

        return new Update(
            sku, raw.version(), source,
            price, raw.deleted()
        );
    }

    // Same logical revision must have identical data.
    // If sources differ with identical payload, pick provenance
    // lexicographically to avoid encounter-order dependence.
    static Update sameRevisionOrFail(Update a, Update b) {
        if (!a.sku().equals(b.sku())
                || a.version() != b.version()
                || a.deleted() != b.deleted()
                || !a.price().equals(b.price())) {
            throw new IllegalStateException(
                "CONFLICT_SAME_REVISION: "
                + a.sku() + "@" + a.version()
            );
        }

        return a.source().compareTo(b.source()) <= 0
            ? a : b;
    }

    // Latest-by-version, not latest-by-arrival.
    static Update chooseLatest(Update a, Update b) {
        if (!a.sku().equals(b.sku())) {
            throw new IllegalArgumentException(
                "Wrong merge key"
            );
        }

        if (a.version() > b.version()) {
            return a;
        }
        if (b.version() > a.version()) {
            return b;
        }
        return sameRevisionOrFail(a, b);
    }

    // Simulates multiple workers: splits by index to
    // force versions of the same sku onto different shards.
    // Production normally shuffles by canonical key.
    static SortedMap<String, Update> mergeOnShards(
            List<Update> normalized, int shards) {
        if (shards <= 0) {
            throw new IllegalArgumentException(
                "shards must be positive"
            );
        }

        List<List<Update>> partitions =
            new ArrayList<>();
        for (int i = 0; i < shards; i++) {
            partitions.add(new ArrayList<>());
        }
        for (int i = 0; i < normalized.size(); i++) {
            partitions.get(i % shards).add(
                normalized.get(i)
            );
        }

        List<Map<String, Update>> partials =
            partitions.parallelStream()
                .map(part -> part.stream().collect(
                    Collectors.toMap(
                        Update::sku,
                        Function.identity(),
                        DuplicateKeyMergeDemo::chooseLatest,
                        TreeMap::new
                    )
                ))
                .toList();

        SortedMap<String, Update> finalMap =
            new TreeMap<>();
        for (Map<String, Update> part : partials) {
            part.forEach(
                (sku, item) -> finalMap.merge(
                    sku, item,
                    DuplicateKeyMergeDemo::chooseLatest
                )
            );
        }
        return finalMap;
    }

    static Result calculate(List<Raw> source, int shards) {
        List<Update> normalized = source.stream()
            .map(DuplicateKeyMergeDemo::normalize)
            .toList();

        // Key is (sku,version), NOT sku alone.
        Map<RevisionKey, Update> distinctVersions =
            new HashMap<>();
        int replays = 0;

        for (Update item : normalized) {
            RevisionKey key = new RevisionKey(
                item.sku(), item.version()
            );
            if (distinctVersions.containsKey(key)) {
                replays++;
            }
            distinctVersions.merge(
                key, item,
                DuplicateKeyMergeDemo::sameRevisionOrFail
            );
        }

        SortedMap<String, Update> latest =
            mergeOnShards(normalized, shards);

        return new Result(
            latest, source.size(),
            distinctVersions.size(), replays
        );
    }

    static Raw r(
            String sku, long version,
            String source, String price,
            boolean deleted) {
        return new Raw(
            sku, version, source, price, deleted
        );
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            r("sku-a", 1, "ERP", "100.00", false),
            r("SKU-B", 1, "ERP", "50.00",  false),
            r("SKU-C", 1, "ERP", "20.00",  false),
            r("SKU-A", 1, "ERP", "100.00", false),
            r("SKU-A", 2, "ERP", "110.00", false),
            r("SKU-B", 2, "ERP", "55.00",  false),
            r("SKU-C", 2, "ERP", "25.00",  false),
            r("SKU-D", 1, "ERP", "15.00",  false),
            r("SKU-C", 2, "ERP", "25.00",  false),
            r("SKU-E", 1, "ERP", "30.00",  false),
            r("SKU-D", 2, "ERP", "0.00",   true),
            r("SKU-F", 1, "ERP", "8.00",   false)
        );

        Result baseline = calculate(input, 1);
        List<Raw> shuffled = new ArrayList<>(input);
        Collections.shuffle(shuffled, new Random(41));

        for (int shards : List.of(1, 2, 3, 4, 5)) {
            if (!baseline.equals(calculate(input, shards))
                    || !baseline.equals(
                        calculate(shuffled, shards)
                    )) {
                throw new AssertionError(
                    "Partition/order-dependent result"
                );
            }
        }

        List<Raw> conflict = new ArrayList<>(input);
        conflict.add(
            r("SKU-C", 2, "ERP", "26.00", false)
        );

        boolean conflictRejected = false;
        try {
            calculate(conflict, 3);
        } catch (IllegalStateException ex) {
            conflictRejected = true;
        }

        if (baseline.rawRows() != 12
                || baseline.uniqueRevisions() != 10
                || baseline.identicalReplays() != 2
                || baseline.latestBySku().size() != 6
                || baseline.supersededRevisions() != 4
                || baseline.tombstones() != 1
                || baseline.activePrices().size() != 5
                || baseline.activeTotal().compareTo(
                    new BigDecimal("228.00")
                ) != 0
                || baseline.latestBySku()
                    .get("SKU-D").version() != 2L
                || !baseline.latestBySku()
                    .get("SKU-D").deleted()
                || !conflictRejected) {
            throw new AssertionError(
                "Merge/reconciliation failed"
            );
        }

        System.out.println(
            "raw=" + baseline.rawRows()
            + " uniqueRevisions="
            + baseline.uniqueRevisions()
            + " replays=" + baseline.identicalReplays()
        );
        System.out.println(
            "skuKeys=" + baseline.latestBySku().size()
            + " superseded="
            + baseline.supersededRevisions()
            + " tombstones=" + baseline.tombstones()
        );
        System.out.println(
            "active=" + baseline.activePrices()
        );
        System.out.println(
            "activePriceTotal=" + baseline.activeTotal()
        );
        System.out.println("testedShards=1,2,3,4,5");
        System.out.println(
            "sameRevisionConflictRejected="
            + conflictRejected
        );
    }
}
~~~

Expected key output:

~~~text
raw=12 uniqueRevisions=10 replays=2
skuKeys=6 superseded=4 tombstones=1
active={SKU-A=110.00, SKU-B=55.00, SKU-C=25.00, SKU-E=30.00, SKU-F=8.00}
activePriceTotal=228.00
testedShards=1,2,3,4,5
sameRevisionConflictRejected=true
~~~

### Reading the Output

1. **12 raw rows** does not mean 12 products or 12 unique updates.
2. Two repeated (sku,version) entries are checked for payload equality and counted once as a revision identity.
3. Four older versions can still be archived in changelogs/audits, while the latest Map selects the six current entries.
4. SKU-D has a latest tombstone so it is excluded from active view without erasing version 2 state.
5. Update C v2 priced at 26.00 conflicts with v2 at 25.00 and is rejected regardless of ordering or worker.
6. activePriceTotal is only a catalog checksum, not transaction revenue.
7. Simulating the same input across 1–5 shards and shuffled orders produces identical Maps and metadata.

**Limitations:** Maps/Results live purely in RAM. There are no Kafka offsets, database transactions, distributed ownership, source schema migrations, or checkpoints. The simulation shards by list index to test cross-shard merges; production should use canonical business keys, source sequences, and explicit shuffle/state ownership.
## 9. Decision Table: Every Key Type Needs Its Own Merge Rule

You cannot pick a merge rule solely because the Java type is Map<String, BigDecimal>. You must know whether the data represents **state**, **events**, or **aggregates**.

| Context | Key | When Two Values Collide | Appropriate Rule |
| --- | --- | --- | --- |
| Customer master snapshot | customerId | Two records in same snapshot | Strict unique or conflict |
| Product changelog | productId | v1 and v2 | Pick highest sourceVersion, keep tombstone |
| Product changelog | (productId,sourceVersion) | Two different payloads | Conflict, never pick arbitrarily |
| Payment ingest | (tenantId,eventId) | Same event, same content | Idempotent dedup |
| Payment ingest | (tenantId,eventId) | Different amount | Conflict or versioned correction |
| Payment aggregate | (day,product,currency) | Two payments with different IDs | Sum/count after dedup |
| Join order→items | orderId | Multiple valid items | One-to-many grouping, never overwrite |
| Join order→customer | customerId | Two customer rows at same version | Cardinality violation or SCD temporal rule |
| Inventory change | (sku,sequence) | Two updates at same sequence | Conflict |
| Inventory balance | sku | Deltas +5, −2 | Sum if delta identities are unique, order-independent |
| Latest order status | orderId | CREATE v1, PAID v2 | Pick authoritative sequence |
| Top-K products | rank key | Equal totals | Complete comparator and tie policy |
| Lookup cache | cacheKey | Old and new cache entry | TTL/version policy; never overwrite randomly |
| Metric labels | reasonCode | Multiple errors of same type | Counting fits; never use for event dedup |

A Map can use **two key tiers** to avoid losing data: Map<ProductId, NavigableMap<Version, Update>> retains history, while Map<ProductId, Update> latest is just the merged current view. When audits are needed, a single latest Map cannot replace a full changelog.

### Can First-Wins or Last-Wins Ever Be Used?

Yes, if the contract **genuinely defines an ordering** and order-based selection is meaningful. For instance, reading a strictly ordered configuration file where later lines intentionally override earlier lines. Yet with multi-partition brokers, parallel streams, or speculative execution, **worker completion order is not business order**.

Persist authoritative ordering from the source—such as changeSequence, database LSN, or eventVersion—and merge by that value. If the source provides insufficient information to resolve conflicts, retain a CONFLICT state rather than inventing “truth” from scheduling timing.

## 10. Algebraic Properties of the Merge Function

When one worker processes branch A and another processes branch B, results may combine via various merge trees. For safe parallel/distributed reduction, examine:

\[
(a\oplus b)\oplus c = a\oplus(b\oplus c)
\]

(**associativity**) and:

\[
a\oplus b=b\oplus a
\]

(**commutativity**) when partial order can swap.

If the same event may be redelivered, **idempotency** of the merge can also help:

\[
a\oplus a=a.
\]

The three properties are **distinct**:

| Merge | Associative? | Commutative? | Idempotent? | Warning |
| --- | --- | --- | --- | --- |
| Max over ordered numbers | Yes | Yes | Yes | Max price is not necessarily latest |
| Min over ordered numbers | Yes | Yes | Yes | Min does not fit arbitrary event states |
| Exact BigDecimal sum | Yes in non-rounding/non-overflow domain | Yes | No | Adding duplicates multiplies money |
| Integer count | Yes without overflow | Yes | No | Duplicates inflate counts |
| Set union | Yes | Yes | Yes | Identity/canonicalization must be right |
| String concatenation | Yes | No | No | Order produces different data |
| First argument | Yes | No | Yes | Arrival-order dependent |
| Last argument | Yes | No | Yes | Arrival-order dependent |
| Valid latest-by-version | Yes | Yes | Yes in conflict-free domain | Version ties with differing payloads must fail |
| IEEE 754 double sum | Not exact | Mathematically yes, with NaN/bit caveats | No | Machine result depends on merge tree |
| Average-of-averages | Not for overall mean | Unsuitable | No | Must retain (sum,count) |

### Intuition Proof for Latest-by-Version

If every SKU has versions ordered by a reliable total order, selecting the highest version is taking max over version. On ties:

- If canonical payloads match, return a stable representation.
- If payloads differ, raise **CONFLICT_SAME_REVISION**.

On a **conflict-free** dataset, regardless of grouping or partition shape, you always converge on the highest version. If the same version carries differing payloads, the pipeline must block/reconcile rather than pick arbitrarily. That is the precondition for deterministic merging—**not proof that every real dataset is clean**.

### Why Doesn't Summing Amounts Prevent Duplicates?

~~~text
Worker 1: payment E01 amount=100.00
Worker 2: replay payment E01 amount=100.00
Merge sum: 200.00  <- business error
~~~

BigDecimal.add is associative and commutative for exact addition, yet **not idempotent**. You must deduplicate by eventId or record facts by stable identity before aggregating; never expect a SUM operator to drop replays on its own.

### Average Requires Mergeable State

Given three values 10, 20, 90: worker A has average=15 over two elements, worker B has average=90 over one element. The average of the two averages is 52.5, not the true average 40.

Instead:

\[
(\mathrm{sum},\mathrm{count}) =
(10+20,2)\oplus(90,1)=(120,3).
\]

After merging, average=120/3=40 per rounding policy. Never round averages per shard and then average the averages.

## 11. Field-Level Merging and Source Precedence Need Independent Rules

When a product is enriched from ERP and CRM, ERP may own price/currency while CRM owns marketingName. Picking **the entire record** from a single source and discarding other fields is wrong.

Example:

~~~text
ERP (SKU-A, version 7):
  price=110.00 USD
  marketingName=null

CRM (SKU-A, version 9):
  price=null
  marketingName="Gói A cao cấp"
~~~

If you simply pick the record with the highest version **across two systems without a shared version domain**, CRM v9 overwrites ERP price with null. That is wrong when price authority belongs strictly to ERP.

### Building a Canonical Record from Field-Level Owners

A reasonable contract:

| Field | Owner | Merge Rule |
| --- | --- | --- |
| sku | Common canonical identity | Normalize; conflict if source identities diverge |
| price | ERP | Latest ERP priceVersion |
| currency | ERP | Must be consistent with priceVersion |
| marketingName | CRM | Latest CRM nameVersion |
| activeStatus | ERP | Latest ERP lifecycle version/tombstone |
| category | Catalog reference | As-of/refSnapshot version |
| updatedAt | Source metadata | Do not use as tie-breaker unless contracted |

You can maintain separate Maps keyed by (sku,domain,version) or one state holding per-field provenance. Never compare CRM version 9 against ERP version 7 if they use two independent counters.

### Does Null Mean “Not Provided” or “Clear Field”?

When CRM sends marketingName=null, two meanings differ:

1. **Not provided:** Leave the prior field unchanged.
2. **Clear field:** Erase the existing value under a new update version.

Never collapse both into a bare null when patch semantics apply. Use explicit versioned states like ABSENT, SET(value), CLEAR, or standardized JSON Patch/CDC operations.

### Source Precedence on Same-Version Conflicts

A policy may state ERP>MANUAL>CRM for price, yet must specify:

- Does precedence apply only when versions tie, or does an authoritative source always win?
- Which source generated the version?
- Within one authoritative source, are two differing payloads at the same version ever allowed?
- When the primary source fails, is fallback permitted, and is fallback tagged with a quality label?
- When the primary source recovers, how are stale fallback prices superseded?

Without a contract, same SKU/version with different prices should be **quarantined and investigated**, never resolved via max, min, or last.

## 12. Comparators, Nulls, BigDecimal, and Canonical Keys

### BigDecimal.equals Differs from compareTo

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

System.out.println(a.equals(b));         // false
System.out.println(a.compareTo(b) == 0);  // true
~~~

BigDecimal.equals inspects scale; compareTo inspects numerical order. For canonical payments/prices, enforce a consistent scale:

~~~java
BigDecimal canonicalPrice = new BigDecimal("10.0")
    .setScale(2, RoundingMode.UNNECESSARY);
~~~

If the contract permits rounding, specify RoundingMode, rounding point, and version. Never convert arbitrary doubles to BigDecimal and treat them as exact prices.

### TreeMap with BigDecimal Keys

TreeMap uses a Comparator or natural ordering to decide key equality. Two BigDecimals 10.0 and 10.00 have compareTo==0, so they are treated as **the exact same key** in TreeMap<BigDecimal,V> despite differing under equals. In HashMap<BigDecimal,V>, they are two distinct keys.

This can break logic when switching Map implementations. For monetary or measurement keys, **canonicalize scale or define key semantics** explicitly rather than expecting HashMap and TreeMap to agree on key sets.

### Case-Folding and Unicode

Java String.toUpperCase() without a Locale depends on the default locale; for technical ASCII-uppercase codes, use Locale.ROOT. Unicode normalization, whitespace, hyphens, and SKU formatting must all follow source contracts.

In the example code, SKU-A and sku-a merge because the contract intentionally defines case-insensitivity. That **must not be applied automatically** to databases with case-sensitive identifiers.

### Null Keys, Null Values, and Optional

- Map.of and Map.copyOf disallow null keys/values.
- HashMap allows nulls, yet easily masks missing fields.
- ConcurrentHashMap disallows null keys/values.
- Optional represents presence/absence, yet does not replace a versioned tombstone.
- An explicit record carrying value, status, and version is safer than an untyped Map<String,Object>.

Validate and route invalid rows before inserting into business Maps. When null signifies deletion, emit an explicit **deletion event** instead of returning null from Map.merge and losing version tracking.

## 13. Map.merge, compute, and remove: Tombstone Pitfalls

In Java, if Map.merge's remapping function returns null, the entry is **deleted**:

~~~java
Map<String, String> value = new HashMap<>();
value.put("SKU-D", "ACTIVE");

value.merge("SKU-D", "DELETE", (oldValue, newValue) -> null);

System.out.println(value.containsKey("SKU-D")); // false
~~~

Deleting immediately from state without retaining the deletion's version allows an old late-arriving update to look like a brand-new creation.

### Tombstones Should Be Versioned Values

~~~java
record CurrentState(long version, boolean deleted, String value) {}

Map<String, CurrentState> state = new HashMap<>();
state.put("SKU-D", new CurrentState(2, true, null));

// A late older v1 update arrives:
CurrentState incoming = new CurrentState(1, false, "ACTIVE");

state.merge("SKU-D", incoming, (oldState, newState) ->
    oldState.version() >= newState.version()
        ? oldState : newState
);

// D stays deleted because v2 > v1.
~~~

In this short snippet, if **same version has different payload**, add conflict checking as in the full code; this operator illustrates only why tombstone versions must be kept.

### computeIfAbsent and Side Effects

~~~java
Map<String, List<String>> bySku = new HashMap<>();
bySku.computeIfAbsent("SKU-A", ignored -> new ArrayList<>())
    .add("update-v1");
~~~

Useful for single-threaded grouping, yet unsafe when multiple threads concurrently mutate the ArrayList. A ConcurrentHashMap guarding map entries does not automatically make the inner ArrayList thread-safe.

Never call payment APIs, send emails, or commit DBs inside compute/merge assuming once-only execution under retries/concurrency. With ConcurrentHashMap, understand compute atomicity semantics and keep remapping functions brief and free of non-retryable side effects.

## 14. Parallel Merging: toConcurrentMap Does Not Solve Business Logic

If multiple threads update a HashMap via get then put:

~~~java
// Unsafe for parallel streams:
Map<String, Long> counts = new HashMap<>();

events.parallelStream().forEach(e -> {
    long current = counts.getOrDefault(e.productId(), 0L);
    counts.put(e.productId(), current + 1L);
});
~~~

This causes races and lost updates. synchronized or ConcurrentHashMap provides local atomicity, yet you must still pick the right **operation identity** and merge function.

### Concurrent Collectors Need Valid Operators

~~~java
ConcurrentMap<String, Long> counts =
    events.parallelStream().collect(
        Collectors.toConcurrentMap(
            Event::productId,
            ignored -> 1L,
            Long::sum
        )
    );
~~~

This counts **deliveries** by productId. If an eventId replays, the count rises. To count unique business events, deduplicate by eventId or use ID sets with appropriate state.

### Safer Model for Multiple Workers

~~~mermaid
flowchart LR
    A["Input events"] --> N["Normalize identity"]
    N --> P["Partition by canonical key"]
    P --> W1["Worker 1: local map"]
    P --> W2["Worker 2: local map"]
    P --> W3["Worker 3: local map"]
    W1 --> G["Global merge with explicit policy"]
    W2 --> G
    W3 --> G
    G --> V["Conflict + completeness validation"]
    V --> O["Versioned output"]
~~~

Within one JVM, toMap(..., mergeFunction) on parallelStream normally manages per-task partial maps cleanly. In distributed systems, shuffling, state ownership, checkpointing, and idempotent sinks must be handled by the engine/protocol; Stream API does not provide them.

### Correctness Across Different Data Partitionings

If a merge function relies on “last seen” and the scheduler alters shard order, results diverge. To verify distributed determinism, test:

- Splitting the same input into 1, 2, 3, and 5 partitions.
- Shuffling input order and merging partials.
- Injecting exact replays.
- Injecting same-version conflicts and confirming rejection.
- Adding a tombstone then replaying an older version.

For the fixture, results must always yield 5 active SKUs, one tombstone, and total price 228.00 regardless of topology.

## 15. Batch: Merging Multiple Files Without Losing Records

A batch job may receive a catalog snapshot, a changelog, and a corrections table across three files. All three may reference SKU-A while playing **different roles**: the snapshot states point-in-time state, the changelog carries ordered mutations, and corrections require evidence and versions.

### Safe Batch Workflow

1. Pin input snapshots, filenames, checksums, source ranges, and reference/ruleVersions.
2. Normalize keys and values; route schema errors into an invalid branch with reason and source row.
3. Deduplicate by **(sku,sourceVersion)**, verifying identical payloads at the same revision.
4. Pick latest-by-version to build current state per sku.
5. Keep tombstones for deletions, filtering tombstones out of the active view.
6. Reconcile raw = unique revisions + replays, unique revisions = superseded + latest keys.
7. Write to separate staging, validating completeness and conflicts before publishing.
8. Retain lineage of contributing rows/versions; never delete history without a retention policy.
9. On reruns, use stable keys and idempotent writes instead of appending duplicates as new products.
10. For multi-group outputs, publish only once all required chunks satisfy the contract.

### Avoid putAll by File Order

~~~java
Map<String, Update> latest = new HashMap<>();

// Anti-pattern: whichever file is read second wins,
// regardless of whether data is older or newer.
for (Update u : firstFile) {
    latest.put(u.sku(), u);
}
for (Update u : secondFile) {
    latest.put(u.sku(), u);
}
~~~

If secondFile is an older snapshot copied late, state rolls backward. Use mergeLatest by reliable source version and block same-version conflicts. **Filenames or download timestamps are not business versions.**

### Need to Retain All Versions for Investigation?

A nested Map structure:

~~~java
Map<String, NavigableMap<Long, Update>> history =
    new TreeMap<>();

for (Update u : canonicalUpdates) {
    NavigableMap<Long, Update> revisions =
        history.computeIfAbsent(
            u.sku(), ignored -> new TreeMap<>()
        );

    revisions.merge(
        u.version(), u,
        DuplicateKeyMergeDemo::sameRevisionOrFail
    );
}
~~~

This snippet reuses Update and the merge helper from the earlier Java 17 example. lastEntry() returns the numerically largest version, including tombstones. Retaining full history in memory is expensive, however: production needs persistent history/changelogs and verified retention.

### Chunks and Output Quality

If 1,000 rows have 998 valid and 2 conflicting rows, at least two contracts exist:

| Contract | Decision |
| --- | --- |
| Strict snapshot | Fail/reject candidate; never publish incomplete data |
| Tolerant with quarantine | Persist both conflicts durably, record coverage; publish partial only if contract allows |

A chunk finishing a Java loop whose quarantine/side output is not yet durable **cannot** be marked safely committed. Never advance progress to max processed row index while an earlier chunk remains failed.

### JOIN Before or After Dedup?

When joining payments with a catalog, deduplicate payments by eventId first, then look up the catalog version matching eventTime or the pinned snapshot. Joining against multiple product versions of the same SKU without an as-of predicate multiplies one payment into many rows and over-SUMs it.

Cardinality contracts such as one payment → exactly one dimension row must be verified before aggregation.

## 16. Streaming and CDC: Duplicate Keys Are Change History

In changelogs, multiple records sharing a sku are normal:

~~~text
sourceSeq=101  SKU-A price=100.00
sourceSeq=105  SKU-A price=110.00
sourceSeq=109  SKU-D deleted=true
sourceSeq=103  SKU-A price=103.00  (arrives late)
~~~

If state uses bare Map.put in arrival order, sourceSeq=103 overwrites version 105. Keyed state must keep the higher version based on an **authoritative sourceSequence**, check conflicts, and keep versioned tombstones.

### Source Offsets Are Not Automatically Entity Versions

Broker offsets are meaningful only within a single partition; offsets from two different partitions cannot automatically be ordered to determine which change to an SKU is newer. If updates to the same SKU can arrive across partitions/sources, you need a source-supplied entity sequence or a strong version-resolution rule.

Never use worker processing timestamps as source of truth when nodes can have clock skew or varying I/O speeds.

### Checkpoints and Replays

If a worker applies SKU-A v2 in RAM and crashes before checkpointing, the source redelivers the event. An idempotent version-based state merge recovers properly when source positions and state align safely.

Conversely, if offsets commit past v2 before v2 state is durable, restarts lose the update. If the sink commits v2 but the ACK is lost, retries require stable idempotency keys rather than appending a second change.

Checkpoints, source offsets, state, and sinks must coordinate per engine protocol. **An in-JVM Map never guarantees end-to-end exactly-once.**

### Compacted Logs and Tombstones

A compacted CDC topic keeps latest values and tombstones. If tombstones expire past retention too soon, a worker restoring from an older snapshot can resurrect deleted SKUs.

Separate retention periods for source logs, tombstones, dedup keys, and checkpoints; all must cover replay horizons and migration policies.

### Changing the Canonicalization Algorithm

If SKU rules shift from case-sensitive to case-insensitive, two formerly distinct keys collapse into one. You must rebuild/migrate state, resolve conflicts, and shift hash/partition ownership safely. Never deploy a new normalizer hoping old-version state locks itself cleanly.

## 17. Distributed Processing: Worker-Side Merges Still Need Sink Protection

During a rebalance, two workers can temporarily process SKU-A concurrently:

~~~text
Worker A epoch=7: SKU-A version=1 price=100.00
Worker B epoch=8: SKU-A version=2 price=110.00

Sink receives B first: version 2 active.
Sink receives A later : must reject stale version 1.
~~~

An in-RAM mergeLatest per worker does not ensure the sink rejects stale updates. You need **conditional updates** by sourceVersion, idempotent operation identities, and epoch fencing when stale workers can linger.

### Four Forms of Version Not to Confuse

| Version | Meaning |
| --- | --- |
| Business/source version | Update sequence of an entity |
| Worker epoch/lease | Attempt's authority to process/write |
| Output revision | Validated and published result version |
| Schema/normalization version | How payloads and keys are interpreted |

A higher worker epoch does not imply a newer business version. Enforce both worker authority and data order.

### Sink Update Protocol

A write payload can carry:

~~~text
datasetId
canonicalKey=SKU-A
sourceVersion=2
payloadFingerprint=...
deleted=false
writerEpoch=8
logicalOperationId=ERP/SKU-A/version-2
outputRevision=R102
~~~

A suitable policy:

1. Accept writes only from workers holding a valid lease/epoch.
2. sourceVersion lower than current: do not overwrite; acknowledge as stale update if appropriate.
3. sourceVersion equal to current, matching payload: idempotent replay.
4. sourceVersion equal to current, differing payload: conflict.
5. sourceVersion higher than current: apply new state atomically, keeping version and provenance.
6. Tombstones are versioned states, never unconditional history erasure.

If two workers check current state and then write concurrently, read-then-write races. Use unique constraints, database transactions, atomic compare-and-swap, or fenced key ownership—never per-JVM synchronized blocks across machines.

### Distributed Retries and Partial Aggregates

One payment can be processed by two task attempts after a timeout. If both emit partial sum=100 and the coordinator sums both, it writes an erroneous 200.

Use stable logical task/output keys and idempotent publication. For instance, stage one result per (snapshotId,taskKey,revision), and let the coordinator accept **one** valid partial per logical task before merging. If two logical tasks' event sets can overlap, deduplicate by eventId at the proper boundary.

### Hot Keys and Bounded Memory

A Map holding K distinct keys grows with K; a List holding raw rows grows with N. At scale, enforce:

- Bounded batch sizes, concurrent tasks, and queue counts.
- Disk spilling/external sorting or durable keyed state stores.
- Monitoring of map cardinality, heap/GC, checkpoint size, and restore latency.
- Partitioning by canonical key; handling hot keys via valid partial merges.
- Version-history TTL/compaction preserving tombstone/replay horizons.
- Rate limiting and backpressure when sinks fall behind.

**Backpressure does not turn a broken merge rule into a right one.** It only throttles load. Conversely, a sound merge policy will not save an unbounded queue from OOMing before completion.

## 18. Invariants, Monitoring, and Testing for Duplicate-Key Rules

A pipeline can run without throwing exceptions while silently losing values via put overwrites. Always **reconcile raw rows, logical identities, exact replays, superseded versions, active entries, and conflicts**.

### 18.1. Fixture Count Invariants

With 12 raw rows:

\[
N_{\mathrm{raw}} =
N_{\mathrm{uniqueRevisions}}+
N_{\mathrm{replays}}=10+2=12.
\]

Across 10 revision identities, 6 are latest per SKU and 4 are superseded older revisions:

\[
N_{\mathrm{uniqueRevisions}} =
N_{\mathrm{latest}}+
N_{\mathrm{superseded}}=6+4.
\]

Among the six latest states, five are active and one is a tombstone:

\[
N_{\mathrm{latest}} =
N_{\mathrm{active}}+
N_{\mathrm{tombstones}}=5+1.
\]

Sum of prices across the five active products:

\[
110+55+25+30+8=228.00\ \mathrm{USD}.
\]

Never mistake this list-price sum for revenue; it verifies fixture state only.

### 18.2. Conflict and Version-Selection Invariants

For any (sku,version) pair, exactly one canonical business payload may exist:

\[
\operatorname{mergeVersion}((K,v,x),(K,v,y))
=
\begin{cases}
(K,v,x), & x=y,\\
\mathrm{CONFLICT}, & x\ne y.
\end{cases}
\]

Conditions:

- Replay with identical identity/payload creates no additional logical update.
- An older sourceVersion never overwrites a higher one.
- A newer version with deleted=true blocks older active replays.
- Equal versions with different payloads report conflicts instead of first/last-wins.
- Merging on a conflict-free dataset yields the exact same latest Map across varying partitions/orders.

### 18.3. Metrics Should Separate Collision Types

| Metric | What It Measures |
| --- | --- |
| raw_rows_total | Received rows including replays |
| canonical_key_count | Keys by canonical entity identity |
| unique_revision_count | Distinct (sku,version) pairs |
| exact_replay_count | Repeated rows with same version/payload |
| superseded_revision_count | Older versions no longer latest |
| same_version_conflict_total | Different payloads at the same version |
| latest_tombstone_count | Keys whose latest state is deleted |
| active_key_count | Currently active keys |
| invalid_key_count | Missing or malformed canonical keys |
| stale_update_rejected_total | Lower versions rejected |
| duplicate_sink_attempts_total | Repeated writes producing no extra logical effect |
| source_ownership_conflict_total | Stale/concurrent workers contesting ownership |
| checkpoint_restore_failures_total | Failed state/offset restores |
| output_key_count | Published keys at proper grain |

Never place high-cardinality eventIds or raw payloads in metric labels. When per-SKU/per-row investigation is required, store audit/provenance records with proper access controls and retention.

### 18.4. Test Matrix

| Test | Input / Scenario | Expected Result |
| --- | --- | --- |
| One key, one version | A v1 | Single state |
| Exact replay | A v1 sent twice | One revision identity |
| Newer update | A v1=100, A v2=110 | A v2=110 |
| Price-drop update | A v1=100, A v2=80 | A v2=80, not max price |
| Late old update | v2 before v1 | v2 stays active |
| Same-version conflict | C v2=25 and C v2=26 | Reject/route conflict |
| Different sources, same canonical payload | ERP and CRM agree | Deterministic provenance rule if allowed |
| Different sources, same version, differing payload | ERP=55, CRM=50 | Conflict or explicit authority policy |
| Case normalization | sku-a and SKU-A | One key if contract is case-insensitive |
| Case-sensitive source | sku-a differs from SKU-A | Never merge arbitrarily |
| Null SKU | Missing key | Invalid with reason |
| Price precision | 10.005 with scale 2 UNNECESSARY | Reject |
| BigDecimal 10.0 and 10.00 | Canonical 2-decimal scale | Values match after normalization |
| Tombstone v2 | D deleted | Absent from active view |
| Tombstone then v1 replay | Old active D arrives late | D does not resurrect |
| Same-version tombstone/active | D v2 with differing deleted flags | Conflict |
| Hash collision | Two Strings with equal hash, unequal content | Two distinct keys |
| Under-specified TreeMap comparator | Two SKUs sharing price | Never erroneously merged |
| Mutable key | Object mutating hash field | Exposes unstable lookup |
| putAll reversing file order | Old/new order flipped | Independent of arrival order |
| toMap without merge | Duplicate SKU | Explicit exception |
| groupingBy payments by product | Two events with different IDs | Not treated as duplicate |
| Payment replay | E01 arrives twice | Only one logical effect |
| Parallel 1–5 shards | Updates split differently | Identical latest Map |
| Empty partition | One shard empty | No synthetic products created |
| Same snapshot rerun | 12 raw rows | Same 5 active and 228.00 |
| Lost sink ACK | Update committed, resent | Idempotent by logical update key |
| Revoked worker | Late write with old epoch | Sink rejects |
| Identity migration | Canonicalization version changed | Rebuilt/conflicts resolved |
| Join matching two dimension rows | Same payment multiplied into two rows | Cardinality error |
| Checkpoint crash | Source/state skewed | Restored from safe boundary |
| Tombstone retention too short | Old replay | Mechanism prevents resurrection |

### 18.5. Property-Based Tests

Generate many Updates with a fixed seed, injecting only valid same-version replays. Per key, verify:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c),
\]

\[
a\oplus b=b\oplus a,
\]

\[
a\oplus a=a.
\]

For latest-by-version, these laws hold on a **conflict-free** input domain when identical versions have identical payloads and deterministic provenance tie-breaking. When injecting conflicts, verify the system **flags a conflict** under all orderings rather than picking randomly.

### 18.6. Fault Injection and Recovery

Inject failures at these points:

1. After parsing, before inserting into Map.
2. After local Map update, before checkpoint.
3. After checkpoint, before sink write.
4. After sink COMMIT, before source ACK.
5. After one partial shard, before global merge.
6. While a replay of the same update identity is active.
7. After a worker loses its lease yet still emits output.
8. After a new tombstone is applied and an old snapshot replays.
9. When changing normalization causes two old keys to collide.
10. When queues/backpressure lag one shard behind.

Verify not just job restart, but that **keys/values, tombstones, versions, and source progress after recovery** match the oracle on the same snapshot and ruleVersion.

## 19. Progressive Hands-On Exercises

### Exercise 1 — Identify the Right Key Type

Given three datasets: customer snapshots, payment events, and order lines. For each dataset, specify the entity key, logical event identity, source position, and aggregate group key.

**Pass when:** Never using customerId or productId to drop independent payment events.

### Exercise 2 — Experiment with put, putIfAbsent, and merge

Create a Map<String,Integer> where key A appears three times. Permute record order and try put, putIfAbsent, merge, and compute. Then test a merge function returning null.

**Pass when:** You can explain exactly what gets overwritten, when entries are removed, and why an API-valid call may be business-wrong.

### Exercise 3 — toMap vs. groupingBy

With E01/A/100, E02/A/40, and E03/B/50, build a Map by eventId, a Map by productId, and a sum/count summary. Add a replay of E01.

**Pass when:** Total for A after dedup is 140; two payments for A are not treated as duplicate events.

### Exercise 4 — Run the Java 17 Fixture

Run DuplicateKeyMergeDemo on the 12 updates. Vary shard counts 1–5 and shuffle input across several random seeds.

**Pass when:** Results always show 10 unique revisions, 2 replays, 6 latest keys including one tombstone, 5 active items, and 228.00 USD total price.

### Exercise 5 — Create a Same-Version Conflict

Add SKU-C version 2 priced at 26.00 alongside version 2 at 25.00. Reverse their order and test across multiple shards.

**Pass when:** Both are rejected with CONFLICT_SAME_REVISION rather than picking 25 or 26 depending on worker.

### Exercise 6 — Tombstone and Late Older Record

Apply D v2 deleted=true then deliver an active D v1. Compare bare Map.remove against latest-by-version keeping tombstones.

**Pass when:** You can explain why the older record must not resurrect D and why version state must be retained.

### Exercise 7 — Merging Two Sources

ERP owns price/currency; CRM owns marketingName. Both systems maintain independent versions. Design a field-level merge with provenance and SET/CLEAR/ABSENT semantics.

**Pass when:** CRM versions are never compared against ERP versions as a single global order; bare null is never used ambiguously to clear fields.

### Exercise 8 — Comparators and BigDecimal

Create a HashMap and TreeMap keyed by BigDecimal 10.0 and 10.00. Test String IDs differing by case and an under-specified comparator reading only one field.

**Pass when:** You distinguish equals from compareTo, normalize keys per contract, and avoid dropping distinct SKUs due to broken comparators.

### Exercise 9 — Parallel Collector

Use parallelStream to aggregate unique payment events into Stats(sum,count). Add replays, vary partitioning, and eliminate shared mutable HashMaps.

**Pass when:** Results are independent of thread schedules; no double counting and no average-of-averages.

### Exercise 10 — CDC and Checkpoints

A worker updated SKU-A v2 but crashed before checkpointing. The source replays v2 and v1 in reversed order. Design state recovery, an idempotent sink, and source progress tracking.

**Pass when:** SKU-A stays at v2, no source updates are lost, and no logical effects multiply.

### Exercise 11 — Stale Worker and Tombstone

Worker A at epoch 4 holds D v1. Worker B at epoch 5 already wrote D v2 deleted=true. A sends v1 to the sink after rebalance.

**Pass when:** The sink rejects the stale writer and older business version; D does not reappear in the active view.

### Exercise 12 — Canonical Key Migration

Previously sku-a and SKU-A were two separate keys; a new algorithm merges them. Coincidentally both share the same sourceVersion with different prices.

**Pass when:** You have a rekey/rebuild plan, conflict handling, zero silent history overwrites, and verified new output revisions.

### Exercise 13 — Large Scale and Resource Bounds

Generate 100,000 updates with a fixed seed containing multiple versions, replays, and conflicts. Process in chunks and compare against a properly deduplicated sequential oracle.

**Pass when:** Raw/replay/older/latest counts reconcile, results are reproducible, and memory stays within budget.

### Exercise 14 — Pre-Publication Quality Gate

A report uses the latest catalog, showing 5 active SKUs, yet one row hit a same-version conflict. Define when the whole report must fail vs. when quarantine is allowed and how coverage is reported.

**Pass when:** A report is never labeled FULL while required source records lack durable decisions.

## 20. Duplicate-Key Handling Checklist

- [ ] Identify input grain: entity snapshot, event, change, join row, or aggregate contribution.
- [ ] Distinguish entity key, logical eventId, versioned key, grouping key, and source position.
- [ ] Normalize keys per contract and record normalization/schema versions.
- [ ] Verify equals/hashCode; avoid mutable keys in HashMap.
- [ ] For TreeMap, Comparator must capture true logical key equality.
- [ ] Never confuse hash collisions with actual duplicate keys.
- [ ] Never use put/putAll to silently overwrite critical data.
- [ ] Never use putIfAbsent for dedup without verifying canonical payloads.
- [ ] With Collectors.toMap, provide an accurate merge function or fail strictly on duplicates.
- [ ] With groupingBy, never confuse multiple valid contributions with a replayed event.
- [ ] Distinguish exact replay, version update, conflict, tombstone, and group aggregation.
- [ ] Same logical revision with differing payload requires a conflict/version-resolution policy.
- [ ] Select latest via authoritative sourceVersion, never arrival time or worker completion order.
- [ ] Keep versioned tombstones so older replays do not resurrect deleted entities.
- [ ] Never use Map.merge returning null to replace a provenance-tracked deletion event.
- [ ] Never sum payment contributions before resolving duplicate eventIds.
- [ ] Check associativity, commutativity, and idempotency of merges over your data domain.
- [ ] Never assume SUM is idempotent when an event is delivered twice.
- [ ] Use BigDecimal or overflow-checked minor units for money.
- [ ] Normalize currency, scale, rounding, timezone, and group keys before aggregating.
- [ ] Compute averages by merging (sum,count), never average-of-averages.
- [ ] Null, missing, and invalid rows carry reasons/source locations instead of disappearing silently.
- [ ] Source precedence is defined per field/version domain.
- [ ] On JOINs, verify cardinality/as-of versions to prevent row multiplication.
- [ ] Never mutate shared HashMap/ArrayList unsynchronized inside parallelStream.
- [ ] Recognize toConcurrentMap/ConcurrentHashMap handle only local concurrency, not business policy.
- [ ] Test across multiple partitions, input orderings, and merge trees.
- [ ] Reconcile raw, unique revisions, replays, superseded, latest, tombstones, and active counts.
- [ ] Detect conflicts; quarantine/audit or fail when required.
- [ ] Never commit source progress past undurable decisions/outputs.
- [ ] Streaming checkpoints restore keyed state and source positions from the same boundary.
- [ ] Rebalances enforce leases/epochs/fencing; sinks reject stale writers/versions.
- [ ] Reruns use idempotent output keys/revisions; never append as new business effects.
- [ ] Tombstone/dedup retention matches replay horizons and backfill policies.
- [ ] Monitor key cardinality, hot keys, memory, GC, lag, conflicts, and stale updates.
- [ ] Test crashes before/after state, checkpoints, sink commits, ACKs, and publication.
- [ ] Final results verified against input snapshot, ruleVersion, and consistent units.

**Core takeaway:** Duplicate keys are not automatically bad data, and no single Java method can determine the right answer by itself. Explicitly select **strict uniqueness, exact replay, latest-by-version, source precedence, multi-value grouping, aggregation, or conflict/tombstone** according to identity and business semantics. In DATA_PROCESSING, Java Collections and the Stream API are execution tools; **canonical keys, merge laws, provenance, deduplication, checkpoints, fencing, and verification** are what keep pipeline results accurate and reproducible when scaling from a small batch to streaming and distributed execution.








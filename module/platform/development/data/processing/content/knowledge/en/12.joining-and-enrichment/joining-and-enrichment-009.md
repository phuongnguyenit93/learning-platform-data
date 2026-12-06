# Selecting the Reference Data Version Used for a Processing Run

> **Chapter:** Joining and Enrichment  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what **reference/dimension data** is and why its version directly affects join and enrichment results even when business records remain unchanged.
2. Distinguish **fixed snapshot for a single run**, **latest-state lookup**, and **temporal/as-of join** by event time; pick the right strategy for the business contract.
3. Distinguish **snapshot ID**, **schema version**, **business revision**, **valid time**, and **system/recorded time**.
4. Design a **run manifest** specifying source datasets, reference versions, contract, join keys, unmatched policy, cutoffs, and output identity for deterministic re-runs.
5. Write Java 17 examples using `Map`, `record`, `Collectors.toMap`, and the Stream API to enrich data from **one locked snapshot**, detect duplicate keys, and reconcile.
6. Explain version drift, slow updates, historical data, CDC, caching, checkpoints, partitioning, and backpressure in batch, micro-batch, or distributed streaming.
7. Test reproducibility, temporal correctness, cardinality, unmatched data, and mid-run reference version changes.

## 2. The Problem: Same Orders, Two Runs Yield Different Results

Suppose a pipeline enriches orders with **customer segment** to sum order value by segment. Valid order data:

| orderId | customerId | occurredAt (UTC) | amountVnd |
| --- | --- | --- | ---: |
| O100 | A01 | 2026-11-10T10:00:00Z | 100000 |
| O101 | A02 | 2026-11-20T10:05:00Z | 50000 |
| O102 | A99 | 2026-11-20T10:10:00Z | 25000 |

Total order value in the source set: **175000 VND**, across **3 orders**. This is *placed order value*, not automatically collected cash or accounting revenue.

The `customer_segments` reference dataset has two valid snapshots:

**Snapshot `seg-v1`:**

| customerId | segment |
| --- | --- |
| A01 | REGULAR |
| A02 | STANDARD |

**Snapshot `seg-v2`:**

| customerId | segment |
| --- | --- |
| A01 | VIP |
| A02 | STANDARD |
| A03 | VIP |

A01's segment changed between the two snapshots. Enriching the **exact same three orders** via `LEFT JOIN` yields:

| orderId | segment if using seg-v1 | segment if using seg-v2 |
| --- | --- | --- |
| O100 | REGULAR | VIP |
| O101 | STANDARD | STANDARD |
| O102 | null (unmatched) | null (unmatched) |

Even though **order count (3)** and **total value (175000 VND)** are unchanged, the breakdown **by segment** shifts:

- With `seg-v1`, REGULAR has 100000 VND, STANDARD has 50000 VND, unclassified has 25000 VND.
- With `seg-v2`, VIP has 100000 VND, STANDARD has 50000 VND, unclassified has 25000 VND.

A Nov 20 report can change figures when re-run on Nov 29 solely because the reference table updated. If business rules require **reproducing published reports**, that is a design bug. If business rules deliberately require **analyzing history by current segment**, the change may be **right**—it must be explicitly documented as recomputed against new reference data.

**The central question is not "which version is newest?", but "which version satisfies the semantics of this processing run?"**

## 3. Reference Data and Versioning Concepts

### 3.1. What Does Reference Data Do?

Reference data supplies attributes or rules needed to interpret and enrich business records:

| Business data | Reference data | Enrichment result |
| --- | --- | --- |
| Order with `customerId` | Customer → segment | Attach `customerSegment` |
| Transaction with `productId` | Product → category | Attach `categoryId` |
| Monetary amount with `currency` | Exchange rate table with effective date | Convert to reporting currency |
| Order with `shippingCode` | Carrier code → provider | Attach carrier name |
| Event with `countryCode` | Country code → geographic region | Attach region |
| Transaction with `riskRuleId` | Versioned risk ruleset | Attach valid evaluation config |

Reference tables may live in databases, snapshot files, dimension tables, state stores, caches, APIs, or CDC topics. **Where it is stored** and **which version may be used** are two separate concerns.

### 3.2. Five Concepts That Must Not Be Conflated

| Concept | Meaning | Example |
| --- | --- | --- |
| **Reference snapshot ID** | Identifier of a finalized reference dataset | `seg-v2` |
| **Schema/contract version** | How field names, types, nullability, and semantics are interpreted | `customer_segments.schema=2` |
| **Business revision** | Update version of a single entity/key | `A01.revision=7` |
| **Valid time** | Time interval during which a value is **effective in business reality** | A01 is VIP starting Nov 15 |
| **System/recorded time** | Time interval during which the system **knew or stored** that info | System received the correction on Nov 18 |

Two snapshots can share a schema version yet differ in data; one snapshot can hold multiple business revisions; late corrections can alter how **the past** is viewed. Therefore, logging only `schemaVersion=2` is **insufficient** to reconstruct the reference snapshot used.

### 3.3. "Latest" Is an Unstable Concept

Phrases like "use the latest customer data" can carry multiple meanings:

- The row with the largest `updatedAt` per customer.
- The newest snapshot **already validated and published**.
- Database state at job start time.
- Database state **at each lookup**, which can shift between records.
- The record effective at the order's **event time**.
- Historical knowledge the organization **had at report publication time**.

They are not equivalent. For deterministic re-runs, replace the word **latest** with a **verifiable policy** and record the specific version/cutoff.

## 4. Three Strategies for Selecting Reference Versions

### 4.1. Strategy A: Fixed Snapshot for an Entire Run

A batch job on Nov 29 can pin `customer_segments=seg-v2` before reading the first record. Every order in this batch queries that same snapshot, even if a publisher releases `seg-v3` mid-job.

~~~mermaid
flowchart LR
    M["Run manifest\nreferenceSnapshotId=seg-v2"] --> P["Load / verify seg-v2"]
    S["Orders snapshot"] --> J["Join by customerId"]
    P --> J
    J --> A["Group-by segment"]
    A --> O["Output tagged runId + seg-v2"]
    N["seg-v3 published mid-run"] -. "Do not auto-swap run snapshot" .-> P
~~~

**Suitable when:**

- All data in one run must be evaluated against the **exact same reference snapshot**.
- Published results must be reconciled and replayed using the **exact inputs + rules + snapshot**.
- You need "all history evaluated by snapshot X's segments", rather than necessarily segments at order occurrence time.

**Benefits:** stable, easy to audit, minimal drift risk across partitions. **Limitation:** a historical order's value may be tagged with a newer segment, because the snapshot is pinned to the **run**, not the **order's business timestamp**.

A snapshot must be **immutable**: `seg-v2` must always point to identical content. If snapshot names can be overwritten in place, pinning the ID alone is not enough; use immutable storage and fingerprints/digests to detect tampering.

### 4.2. Strategy B: As-Of/Temporal Join by Event Time

If the contract calls for "customer segment **at order placement time**", each order must pick the **reference record effective at `order.occurredAt`**.

Example history for A01:

| customerId | segment | validFrom (UTC) | validTo (UTC) |
| --- | --- | --- | --- |
| A01 | REGULAR | 2026-01-01T00:00:00Z | 2026-11-15T00:00:00Z |
| A01 | VIP | 2026-11-15T00:00:00Z | null — no end point yet |

Half-open rule:

\[
validFrom \le eventTime < validTo,
\]

with `validTo=null` meaning no upper bound in the example.

- O100 occurred on **Nov 10**, so it gets **REGULAR**.
- An A01 order on **Nov 20** gets **VIP**.
- Never take `seg-v2` (VIP) and assume it also describes A01 on **Nov 10**.

**Suitable when:** reporting transactions by state at occurrence time, applying time-bounded prices/rules/exchange rates, or reconstructing historical relationships.

**Preconditions:** historical data must carry effective intervals and conflict rules. If two rows for the same customer are effective simultaneously at one event time, joins multiply rows or yield conflicting conclusions; never silently pick an arbitrary row.

### 4.3. Strategy C: Current-State Lookup at Processing Time

An online UI service can read the **newest segment at query time**. O100 processed at 10:00 might receive REGULAR; the same O100 reprocessed after an update might receive VIP.

**Suitable when:** the requirement is "customer status at the moment the user checks", historical report reproducibility is unneeded, and eventual consistency fits the contract.

**Risks:** reference data changes between records or across workers. Per-worker caches with varying TTLs can serve differing versions within a single run.

Adding `cache TTL=5 minutes` alone **does not turn a latest lookup into a consistent snapshot**. TTL governs cache expiration timing, not whether all records in a run share one version.

### 4.4. Comparing the Three Options

| Criterion | Fixed snapshot | As-of by event time | Latest lookup |
| --- | --- | --- | --- |
| **Business question** | Analysis against the run's reference | Value effective when event occurred | Latest state at query time |
| **Selection key** | `referenceSnapshotId` | `joinKey + eventTime` (plus pinned history version) | `joinKey` at lookup time |
| **Reproducible** | Yes, if snapshot and inputs are immutable | Yes, if history/knowledge cutoff is pinned | Not by default |
| **Complexity** | Usually simplest to audit in batch | Needs valid-time history and overlap checks | Requires cache, drift, and consistency management |
| **Late-arriving data** | Uses the run's pinned snapshot | Looks up by event time and late-event policy | May return a newer state than when event occurred |
| **Primary risk** | Unintended "current-ization" of history | Missing, overlapping, or edited history rows | One run yields time-varying results |
| **Example** | Period-closed report under snapshot X | Segment at order placement, FX rate on trade date | Live customer profile page |

**They can be combined:** pin **the version of the entire history table** to keep the run consistent, then within that table pick the **row whose valid time fits each event**. This solves two orthogonal dimensions: **business-historical accuracy** and **reproducibility of the history snapshot used**.

## 5. Locking Snapshots and Writing a Run Manifest

### 5.1. Pre-Processing Version-Pinning Workflow

For a multi-worker batch job, a recommended workflow:

1. **Define the run contract:** is the KPI by current segment or segment at order time? Specify join type, keys, unmatched policy, and source scope.
2. **Locate a published snapshot:** use only reference versions marked **READY/VALIDATED** by system workflows, avoiding half-written versions.
3. **Freeze identifiers:** store `snapshotId` (or transaction version/commit ID) plus file/manifest paths and content digests if supported.
4. **Verify constraints:** schema, unique keys, row counts, valid times, units, file integrity, cutoffs, and access rights.
5. **Persist the run manifest:** every worker reads the exact pinned parameters instead of querying "latest" again.
6. **Execute and emit output:** tag outputs with `runId`, `referenceSnapshotId`, contract/rule version, and publication status.
7. **Verify:** reconcile counts, unmatched rows, post-join fan-out, KPI groups, and fingerprints; only then mark complete.
8. **Retry/replay:** when reproducibility is the goal, reuse the **exact original manifest** instead of auto-advancing the reference version.

Pinning references upfront belongs to the **processing contract**, never left to individual workers to decide on the fly.

### 5.2. Sample Run Manifest

This is an illustrative manifest for a **fixed-snapshot** pipeline, not a specification of a specific product standard:

~~~json
{
  "runId": "orders-report-2026-11-29-01",
  "factsSnapshotId": "orders-2026-11-29-closed",
  "referenceDataset": "customer_segments",
  "referenceSnapshotId": "seg-v2",
  "referencePolicy": "PINNED_SNAPSHOT",
  "schemaContractVersion": 2,
  "joinType": "LEFT",
  "joinKeys": ["customerId"],
  "unmatchedPolicy": "KEEP_NULL_AND_COUNT",
  "outputVersion": 1,
  "reportStatus": "PREPARING"
}
~~~

**Minimal fields** depend on infrastructure, yet must specify **which input, which reference, which processing logic, and which output**. In addition, typically store:

- Immutable snapshot paths or exact commit IDs, file counts, row counts, checksums/content hashes, and schema metadata.
- Timezone settings, time windows, cutoff dates, and key-normalization rules.
- Code/transformation rule versions, business parameters, and null/correction handling.
- Run start/end timestamps, status `PREPARING/RUNNING/VERIFIED/PUBLISHED/FAILED`, and error reasons.
- Lineage from outputs back to fact/reference snapshots and processed partitions.

It is **insufficient** if the manifest only records `"reference": "customer_segments_latest"` when that alias continually shifts to newer data. For reproducibility, record the **specific immutable target** the alias pointed to when pinned.

### 5.3. Consistency When Publishing Snapshots

A snapshot must never be visible to consumers in a **partially written** state. On file/object storage, publishers can:

~~~text
Write reference data to new, unpublished version
    -> validate schema/duplicates/row count/content digest
    -> write complete version manifest
    -> atomically update published-version pointer
    -> consumers pin the exact published version
~~~

On databases with snapshot isolation/MVCC, transaction snapshots or matching commit/LSN markers can fix a view. However, **repeating identical snapshot reads across multiple connections/workers** requires explicit infrastructure support; never assume every DB lets workers share a transaction snapshot.

**Important:** if a pipeline needs a consistent snapshot **across both facts and dimensions**, pin or link **both sides** to reconcilable business/source cutoffs. Pinning only the dimension does not prevent facts from changing mid-scan.

## 6. Java 17: Enrichment with a Fixed Snapshot

The following example illustrates **selecting one version prior to processing**, building a duplicate-free lookup table, and enriching each order against the chosen snapshot. Two runs with `seg-v1` and `seg-v2` are simulated to show segment outputs shifting while row counts and order totals stay constant.

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

public class PinnedReferenceVersionExample {

    record Order(
        String orderId,
        String customerId,
        Instant occurredAt,
        long amountVnd
    ) {
        Order {
            if (orderId == null || orderId.isBlank()
                    || customerId == null || customerId.isBlank()
                    || occurredAt == null || amountVnd < 0) {
                throw new IllegalArgumentException("Invalid order");
            }
        }
    }

    record Customer(String customerId, String segment) {
        Customer {
            if (customerId == null || customerId.isBlank()
                    || segment == null || segment.isBlank()) {
                throw new IllegalArgumentException("Invalid reference");
            }
        }
    }

    record EnrichedOrder(
        String orderId,
        String customerId,
        long amountVnd,
        String segment,
        boolean matched,
        String referenceSnapshotId
    ) {}

    static Map<String, Customer> uniqueIndex(
        List<Customer> reference
    ) {
        return reference.stream().collect(Collectors.toMap(
            Customer::customerId,
            Function.identity(),
            (a, b) -> {
                throw new IllegalArgumentException(
                    "Duplicate reference customerId: " + a.customerId()
                );
            },
            HashMap::new
        ));
    }

    static List<EnrichedOrder> enrichPinned(
        List<Order> orders,
        Map<String, List<Customer>> snapshots,
        String pinnedSnapshotId
    ) {
        List<Customer> reference = snapshots.get(pinnedSnapshotId);
        if (reference == null) {
            throw new IllegalArgumentException(
                "Unknown snapshot: " + pinnedSnapshotId
            );
        }
        // Build index only once; never query 'latest' alias per row.
        Map<String, Customer> index = uniqueIndex(reference);

        return orders.stream().map(order -> {
            Customer customer = index.get(order.customerId());
            return new EnrichedOrder(
                order.orderId(),
                order.customerId(),
                order.amountVnd(),
                customer == null ? null : customer.segment(),
                customer != null,
                pinnedSnapshotId
            );
        }).toList();
    }

    static void report(
        String snapshotId,
        List<EnrichedOrder> rows
    ) {
        long total = rows.stream()
            .mapToLong(EnrichedOrder::amountVnd)
            .reduce(0L, Math::addExact);

        long matched = rows.stream()
            .filter(EnrichedOrder::matched)
            .count();

        String orderSummary = rows.stream()
            .map(row ->
                row.orderId() + "="
                    + (row.matched() ? row.segment() : "UNMATCHED")
            )
            .collect(Collectors.joining(", "));

        System.out.println(
            snapshotId + ": " + orderSummary
                + "; count=" + rows.size()
                + "; matched=" + matched
                + "; total=" + total
        );
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order(
                "O100", "A01",
                Instant.parse("2026-11-10T10:00:00Z"), 100_000
            ),
            new Order(
                "O101", "A02",
                Instant.parse("2026-11-20T10:05:00Z"), 50_000
            ),
            new Order(
                "O102", "A99",
                Instant.parse("2026-11-20T10:10:00Z"), 25_000
            )
        );

        Map<String, List<Customer>> snapshots = Map.of(
            "seg-v1", List.of(
                new Customer("A01", "REGULAR"),
                new Customer("A02", "STANDARD")
            ),
            "seg-v2", List.of(
                new Customer("A01", "VIP"),
                new Customer("A02", "STANDARD"),
                new Customer("A03", "VIP")
            )
        );

        List<EnrichedOrder> runV1 =
            enrichPinned(orders, snapshots, "seg-v1");

        List<EnrichedOrder> runV2 =
            enrichPinned(orders, snapshots, "seg-v2");

        report("seg-v1", runV1);
        report("seg-v2", runV2);
    }
}
~~~

Result:

~~~text
seg-v1: O100=REGULAR, O101=STANDARD, O102=UNMATCHED; count=3; matched=2; total=175000
seg-v2: O100=VIP, O101=STANDARD, O102=UNMATCHED; count=3; matched=2; total=175000
~~~

### 6.1. Why Does the Example Demonstrate Version Pinning?

- `enrichPinned` accepts **`pinnedSnapshotId`** as a parameter **invariant throughout the call**; it retrieves the reference list exactly once before processing orders.
- `uniqueIndex` creates `Map<customerId, Customer>` and **throws on duplicate keys** instead of silently overwriting.
- Outputs carry `referenceSnapshotId`, tracing which snapshot enriched each record.
- `LEFT JOIN` is simulated via `index.get`, preserving every order and setting `segment=null` when no customer is found.
- `matched` separates missing references from actual segments; A99 is never defaulted to REGULAR.
- `Math.addExact` detects `long` overflow during sum reconciliation.
- Nowhere does code "notice a new version and swap mid-flight"; that is the exact discipline enforced via manifests and immutable snapshots in production.

**Note:** `Map.of` and `List.of` here prevent structural mutation in memory, yet they **do not replace durable immutability of files/database snapshots** in production. The example holds small data inside a single JVM, without connecting to object storage, schema registries, CDC, checkpoints, or transactions.

### 6.2. Bounding Memory When References Are Large

The example loads the entire snapshot into a `Map`, suitable when the dimension fits within memory budgets. With tens of millions of keys, use other strategies:

- **Indexed lookups** on version-aware databases or key-value stores.
- **Sort-merge joins** when facts and references are sorted by key.
- **Partitioned hash joins** with spilling when both sides are large.
- Distributed-engine broadcasts only when the dimension is **genuinely small**, checking memory and skew.
- Caches with **versioned keys** like `(snapshotId, customerId)`, rather than `customerId` alone when multiple versions coexist.

Reading facts sequentially does not guarantee low memory if the dimension `HashMap` or join state grows unboundedly. Bound record sizes, in-flight requests, batches, queues, and state retention.

### 6.3. Should Records Missing References Proceed?

In the example, O102/A99 is retained with `segment=null`. This is an **illustrative policy**, not a universal rule. For legally binding code tables or monetary calculations, missing references may force **reject/quarantine** rather than permitting incomplete outputs.

If only grand totals across all orders are needed, keeping unmatched rows and separating an `UNKNOWN` group may be valid; however, if consumers cannot handle null or treat null as STANDARD, outputs break. Include **unmatched policy** in contracts and metrics.

## 7. SQL: Pinned Snapshots, Temporal Joins, and Consistency

### 7.1. Joining by Explicit Snapshot ID

Suppose reference data stores multiple versions in one table:

~~~sql
-- Illustrative SQL syntax.
-- Every order in the run uses the same :reference_snapshot_id.
SELECT
    o.order_id,
    o.customer_id,
    o.amount_vnd,
    c.segment,
    :reference_snapshot_id AS reference_snapshot_id
FROM orders_for_run AS o
LEFT JOIN customer_segment_snapshots AS c
    ON c.customer_id = o.customer_id
   AND c.snapshot_id = :reference_snapshot_id;
~~~

Avoid writing:

~~~sql
-- Prone to drift across runs / multiple queries:
SELECT o.order_id, c.segment
FROM orders_for_run AS o
LEFT JOIN customer_segments_latest AS c
    ON c.customer_id = o.customer_id;
~~~

Because `customer_segments_latest` can alter rows or swap aliases while the job runs. While some DBMSs guarantee statement-level snapshots, **that does not ensure** multiple statements, transactions, or workers see the same version without an appropriate shared snapshot/isolation mechanism.

### 7.2. Selecting the Record Effective at Event Time

Suppose `customer_segment_history` has columns `customer_id`, `segment`, `valid_from`, `valid_to`. A temporal join at order occurrence time:

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.occurred_at,
    o.amount_vnd,
    c.segment
FROM orders_for_run AS o
LEFT JOIN customer_segment_history AS c
    ON c.customer_id = o.customer_id
   AND c.valid_from <= o.occurred_at
   AND (
       c.valid_to > o.occurred_at
       OR c.valid_to IS NULL
   );
~~~

This is an **as-of range join**, not a "current snapshot" lookup. It returns the right answer **when history has valid, non-overlapping intervals with uniform timezone semantics**.

If the reference table holds **multiple historical revisions** (bitemporal), add a **knowledge cutoff** to select the historical version the run is authorized to know:

~~~sql
-- Illustrative system-time fields, depending on data model design.
-- :knowledge_cutoff is the frozen knowledge timestamp for the run.
AND c.recorded_from <= :knowledge_cutoff
AND (
    c.recorded_to > :knowledge_cutoff
    OR c.recorded_to IS NULL
)
~~~

This predicate makes sense only when `recorded_from/to` actually stores **system-time history intervals**, not merely a mutable row's `updated_at`.

**Two time axes to distinguish:**

- **Valid time:** when was the fact *true in the business domain*?
- **Recorded/system time:** from when did the system *know that fact*?

For example, a Nov 10 segment mistake is discovered and fixed on Nov 25. A report "as known on Nov 20" differs from "corrected history as of Nov 29". Both can be valid, representing **two distinct result definitions**.

### 7.3. Do Not Use `MAX(version)` Inside Each Run Step

A query like:

~~~sql
SELECT MAX(snapshot_id) FROM customer_segment_snapshots;
~~~

does not guarantee selecting the **published, complete, chronologically newest** version, since snapshot IDs might not sort lexicographically in publication order. Even with a manifest table containing `published_at`, re-running a "latest" query across workers can return differing versions if a new snapshot publishes mid-flight.

Select the version **once** from a trusted manifest/publisher table, verify readiness, and record the **concrete ID/commit** into the run manifest.

## 8. Cardinality, Composite Keys, and Missing Data

### 8.1. Unique Key Within Snapshot Scope

Under `pinned snapshot`, the contract typically requires:

\[
\forall (snapshotId,customerId):\; \#matches \le 1.
\]

If `seg-v2` contains two rows for A01, one A01 order becomes **two rows** post-join and doubles order amounts. Never arbitrarily use `DISTINCT` to hide the bug if the two rows carry differing segments.

Pre-join check:

~~~sql
SELECT snapshot_id, customer_id, COUNT(*) AS row_count
FROM customer_segment_snapshots
WHERE snapshot_id = :reference_snapshot_id
GROUP BY snapshot_id, customer_id
HAVING COUNT(*) > 1;
~~~

The result must be empty if the snapshot promises one segment per customer.

### 8.2. Composite Keys for Multiple Tenants and Sources

An ID can be reused across tenants or namespaces. If the reference table includes `tenantId`, the join key must be `(tenantId, customerId)`, not `customerId` alone. Products may require `(catalogId, productId)`; FX rates may require `(baseCurrency, quoteCurrency, validTime)` per contract.

Unchanged row count **is insufficient proof of a right join**: two tenants can share a customer ID, causing one tenant to wrongly match **one** record from the other tenant. Alongside cardinality, validate **identity and key semantics**.

### 8.3. Unmatched: Missing Reference or Missing Version?

Distinguish three cases:

1. **Invalid source key:** `customerId` null/blank/wrong type; handle via validation.
2. **Valid key absent from pinned snapshot:** e.g., A99 is missing from `seg-v2`; keep null, await backfill, or reject per policy.
3. **Customer history exists, but no effective interval covers event time:** a **temporal coverage** error, distinct from a customer never existing.

When aiming to reproduce an old snapshot result, do not silently "patch" unmatched rows by querying `latest`. That mixes two reference policies within one run. To backfill, publish a **new run/output version** or correction per contract.

### 8.4. Version Drift Is an Easily Missed Bug

**Version drift** occurs when records in the same run unintentionally use different reference snapshots. Example:

~~~text
Worker 1 processes O100 when latest=seg-v1 -> REGULAR
Publisher updates latest=seg-v2
Worker 2 processes O101 when latest=seg-v2 -> STANDARD
Job re-runs O100 -> VIP
~~~

Results end up depending on schedule, network, and caching. To control drift:

- Every worker receives **`pinnedSnapshotId`** from a single run manifest.
- Cache keys include `snapshotId`; never mix records across snapshots.
- Sinks persist metadata confirming the version used.
- Before publishing, count **distinct `referenceSnapshotId`s in the run**; under `PINNED_SNAPSHOT` policy it must equal **1**.
- If policy permits version updates between epochs/micro-batches, enforce **explicit epoch/version boundaries**, never swapping mid-record arbitrarily.

## 9. Batch, Micro-Batch, and Streaming: Choosing Cutoffs Differently

### 9.1. Batch: Pinned Per Run or Per Reporting Period

A daily batch job can pin references at **period close**. For instance, the Nov 28 report uses `seg-v2` published before cutoff; even if `seg-v3` lands after the job starts, the job sticks to `seg-v2`.

When re-running to fix code bugs **without changing KPI definitions**, reuse the exact **facts snapshot + reference snapshot + rule version** from the original run, then compare outputs. When intentionally recalculating against new references, create a **new run** documenting the change rather than overwriting original outputs without an audit trail.

Batch pipelines can use a **multi-source manifest** to pin orders, customers, FX rates, and other dimensions together. Pinning each source independently as "latest" risks an inconsistent view of a single business point in time.

### 9.2. Micro-Batch: Per-Batch Version Boundary

Across sequential micro-batches, each batch using its own version can be acceptable **when the contract defines that policy**. Example:

~~~text
batch-001 -> reference=seg-v1
batch-002 -> reference=seg-v1
publisher releases seg-v2
batch-003 -> reference=seg-v2
~~~

However, when **replaying batch-001**, record and reuse `seg-v1` if you want reproducible results. Save not just `batchId`, but also `referenceSnapshotId` or the batch-to-version mapping.

If a monthly report combines multiple micro-batches where each batch used a different snapshot, verify **aggregation semantics**. You may need to **recompute against a unified snapshot** for period-wide consistency, or explicitly document the metric as "by segment at processing time".

### 9.3. Streaming: Versioning by Event, Epoch, or Effective Time

In event streaming, references can mutate continuously via CDC. Strategies include:

| Streaming strategy | Meaning | Risks to control |
| --- | --- | --- |
| **Lookup latest** | Process against currently known reference table | Replays differ; cache drift |
| **Pinned per epoch** | Each epoch/checkpoint/batch pins one snapshot | Epoch boundaries and replays must be persisted |
| **Temporal join** | Pick version effective at event time | Requires history, late-event policy, and state |
| **Change-log join** | Update dimension state from CDC | CDC ordering, snapshot bootstrap, offsets, corrections |
| **Snapshot + CDC** | Load snapshot then apply deltas in order | Consistent cut between snapshot and change log |

You cannot simply load a snapshot at 10:00 and start consuming CDC from an offset around 10:05 assuming no updates were lost in those 5 minutes. You need a **consistent cut**: the snapshot must tie to a log position/offset so changes before and after the boundary apply cleanly without gaps or double application.

For replayed or out-of-order CDC, rely on **event IDs, revisions/sequences, and source offsets**. "Last message arrived" does not always equal "newest business version", especially across replays or multiple partitions.

### 9.4. Watermarks and Late-Arriving Data

An order occurring at 10:00 yet arriving at 10:20 may require the reference **valid at 10:00**, not the 10:20 snapshot. If reference history hasn't synced up to 10:00 at processing time, determine:

- Should the pipeline **wait** for dimension updates?
- When is the reference deemed complete enough to emit outputs?
- If historical corrections arrive later, are **corrections/retractions** emitted?
- Which **watermark** closes/evicts windows—based on facts or references?
- Once state is evicted, can missed events backfill from historical snapshots?

Watermarks throttle and estimate time progress per policy; they **do not strictly prove** no older event can ever arrive. Window closing and history eviction must therefore pair with a **late-event policy**.

### 9.5. Must Reference Updates Always Revise Old Outputs?

There is no single answer:

- **Historical as-of report:** a reference update effective from today must not alter last month's orders, unless the update **retroactively corrects history** effective last month.
- **Current-segment report:** when a customer moves from REGULAR to VIP, **historical recalculation** under the current segment may be required for updated reports.
- **Pinned-run report:** published output of an old run stays tied to its old snapshot; publishing new numbers creates a new output revision/run.
- **Operational lookup:** users may expect fresh values immediately without preserving reproducibility of past direct lookups.

It is vital to separate **data bugs**, **historical adjustments**, and **report-definition changes** so downstream consumers understand why numbers differ.

## 10. Distributed Processing, Memory, and Failures

### 10.1. Synchronizing Version Selection Across Workers

A coordinator can choose `referenceSnapshotId` and pass it as an **immutable configuration for the entire run/epoch**. Every worker loads the exact pinned snapshot or queries a versioned store by version parameter. Never let workers independently hit a `/latest` endpoint on startup, as workers start at different times.

When using distributed caches, include version in the cache key:

~~~text
Wrong: cacheKey = customerId
Right: cacheKey = (referenceSnapshotId, customerId)
~~~

For temporal joins, cache keys may need a time bucket/version identity or a clear historical index; caching solely `customerId` can return records invalid at event time.

### 10.2. Data Volume and Algorithm Selection

| Scenario | Candidate technique | Risks to measure |
| --- | --- | --- |
| Small reference | Build map from snapshot, stream-lookup facts | Heap size and duplicate reference keys |
| Large reference, large facts | Sort-merge / partitioned hash join | I/O, spill, skew |
| Version-aware lookup API | Batch/async lookup with pinned ID | Timeouts, QPS, consistency |
| Multi-version historical reference | Index by key and effective interval | Overlaps, state size, query latency |
| Stream-table join | Checkpointed state store | Bootstrap offset, CDC lag |
| Many workers sharing reference | Broadcast validated snapshot | Digest mismatch, repeated loads, memory |

If one worker processes many orders for one customer, **hot keys** skew load; a small reference table does not imply small join state if pending facts or corrections accumulate.

Suppose facts arrive at 12,000 events/sec while downstream handles 9,000; backlog grows ~3,000/sec without **backpressure**. Use bounded queues/buffers, pauseable sources, spilling, or durable brokers; **never drop valid financial events** simply because a queue is full.

### 10.3. Replay, Checkpoints, and Idempotent Sinks

Suppose a run enriches O100 with `seg-v2`, writes the output, and crashes before checkpointing. After restart:

- To **replay the same run**, reload **seg-v2**, never switching to seg-v3.
- If the sink appends without an idempotency key, O100 can be written **twice**.
- If output came from a temporal join, restore the matching **reference history and knowledge cutoff**.
- If the job is **intentionally recomputed on a newer version**, bump output/run revision and publish replacement/correction rules.

Use upserts by stable keys, coordinated transactions, or idempotency keys tagging `(runId, orderId, outputRevision)` per contract. Choose keys so **valid revisions** aren't wrongly dropped as retries. Engine-level exactly-once for internal state **does not guarantee** external sinks/APIs see exactly-once without end-to-end design.

### 10.4. Reference Snapshot Unavailable Mid-Run

Failure modes requiring plans:

- Snapshot ID in manifest no longer exists: **fail the run** or restore from immutable archive; never substitute latest.
- Snapshot digest differs from published digest: **do not continue as if same version**; investigate mutated data.
- One partition misses a snapshot file: pause, retry within bounds, and proceed only after completeness verification.
- Reference has duplicate keys or overlapping intervals: quarantine the reference/snapshot or abort publish per contract.
- Lookup service has transient failures: retry/backoff, never mark unmatched; if SLA breaches, report unenriched status.
- One worker used the wrong version: reject output or re-run the partition, never blend results into the current run.

## 11. Verification and Observability

### 11.1. Invariants of a Pinned-Snapshot Run

**Invariant 1 — Single version per run contract:** every row in a `PINNED_SNAPSHOT` run is enriched using the **same `referenceSnapshotId`**, unless specific rows are explicitly exempted from enrichment. Any undeclared version mix must trigger a drift alert.

**Invariant 2 — Immutable reference data:** identical `snapshotId`/commit ID and digest must represent **identical content** across reads and replays.

**Invariant 3 — Grain preserved:** if the customer table has **at most one match per customerId** in the snapshot, a one-row-per-order `LEFT JOIN` outputs the exact order count.

**Invariant 4 — Fact totals preserved:** on the three valid orders without filters or allocation, post-LEFT-JOIN `amountVnd` sum remains **175000 VND**; any increase or decrease warrants checking cardinality, filters, or business changes.

**Invariant 5 — Temporal validity:** under an as-of policy, every matched record satisfies `validFrom <= eventTime < validTo` (if validTo exists), plus the pinned history cutoff.

**Invariant 6 — Deterministic replay:** identical input snapshots, reference version, contract/rule version, key mappings, and deterministic logic must produce identical **content** regardless of execution timestamp. Row ordering is deterministic only with an explicit sort rule.

**Invariant 7 — Do not auto-patch unmatched rows with newer references:** unmatched records in an old run follow **that run's `unmatchedPolicy`**. Introducing a new reference version requires a correction/new run to update outputs.

### 11.2. Test Matrix

| Scenario | Expectation | Bug to catch |
| --- | --- | --- |
| Pin seg-v1 and run three orders | O100=REGULAR, O101=STANDARD, O102 unmatched | Accidentally reading latest |
| Pin seg-v2 and run three orders | O100=VIP, O101=STANDARD, O102 unmatched | Mixing seg-v1 cache |
| Publisher releases seg-v3 mid-batch | Run pinning seg-v2 stays unchanged | Per-worker version drift |
| Restart same run with seg-v2 | Enrichment content identical to before | Auto-switching snapshot on retry |
| Duplicate A01 across two rows in seg-v2 | Uniqueness/cardinality error raised | Join doubling totals |
| A99 missing from seg-v2 | Keep null/count or reject per contract | Defaulting to STANDARD |
| Historical order before A01 became VIP | Temporal as-of returns REGULAR | Using current snapshot |
| Two overlapping valid-time intervals for A01 | Reference history error raised | Two matches for one order |
| Reference history edited post-report | Respect run's knowledge cutoff or new version | Silently mutating old reports |
| Incompatible new schema version | Explicit mapping version or fail | Misreading fields/types |
| Fact source changes mid-run | Pin fact snapshot/cutoff | Replays reading different inputs |
| Cache keyed only by customerId | Verify two-snapshot isolation | Mixing versions when one ID changes value |
| Crash after sink write | Replay produces no duplicate rows | Missing idempotent key |
| Lookup service timeout | Separate transient error from unmatched | Recording false null on network error |
| Late stream event | Follow event time and late policy | Using dimension value at processing time |
| Reference partitions partially loaded | Job fails to publish | Publishing incomplete snapshot |

### 11.3. Operational Metrics and Audit Trails

A pipeline should log at least:

| Metric / metadata | Purpose |
| --- | --- |
| `runId`, `referenceSnapshotId`, digest | Traceability and replay |
| `factSnapshotId`, source record count | Bound input scope |
| `referenceSchemaVersion`, `ruleVersion` | Explain mappings/contract |
| Duplicate reference keys, overlapping intervals | Detect corrupted dimension |
| Join match/unmatched count/rate | Enrichment completeness |
| Max matches per key | Detect row multiplication |
| Pre- and post-join total amounts | Reconcile against lost or multiplied facts |
| Distinct versions observed within one run | Detect drift |
| Lookup timeouts/retries/cache hits per version | Distinguish system errors from missing references |
| Late events, corrections/retractions, state size | Monitor streaming |
| Checkpoint lag/duration, sink commit status | Ensure recoverability |

When logging, include **run ID, snapshot ID, protected join keys, error codes, and source lineage**. Never dump sensitive customer PII indiscriminately into logs or output tables; enforce allowlists and proper access controls.

## 12. An Applicable Version-Decision Workflow

When receiving a new requirement to "enrich data using a reference table", walk through these questions in order:

1. **What are the result semantics?** "Current state", "at event occurrence time", or "as of period-closed snapshot"?
2. **How is a processing run defined?** A batch run, a partition, a micro-batch/epoch, or an online query?
3. **Is the reference source immutably versioned?** If not, build snapshot/transaction/manifest or bitemporal history mechanisms.
4. **What are the join keys and grain?** Single key, tenant-scoped composite key, one-to-many or many-to-one, overlap-free valid times?
5. **What anchors the timestamp?** Event time, reporting cutoff, snapshot commit, system knowledge cutoff, or processing time?
6. **How is the decision persisted?** Run manifest, reference snapshot/commit ID, schema/rule versions, input snapshots, and checksums where available.
7. **What if the reference changes mid-run?** Keep old version until run end, switch on epoch boundaries, or intentionally use latest?
8. **What if unmatched or corrupted versions occur?** Fail, quarantine, keep null, await backfill, or emit corrections/backfills?
9. **What happens on replay after a crash?** Which manifest, idempotency key, and output version apply?
10. **How is it reconciled?** Counts, totals, duplicate keys, temporal coverage, version drift, lineage, and error metrics.

A crisp decision statement can be recorded in design docs:

> "Day D's report is computed from the finalized order snapshot for period D, joined with `customer_segments` at the snapshot ID persisted in the run manifest; all partitions in the run use the identical version. `LEFT JOIN` retains unmatched orders with `segment=null`; reference keys are unique per customerId in the snapshot. Re-runs for technical bug fixes reuse the original fact/reference snapshots; intentional segment refreshes create and reconcile a new output revision."

If the requirement is "segment at order placement time", replace `snapshot current segments` above with **pinned history + as-of on `order.occurredAt`**, rather than simply swapping a timestamp field name.

## 13. Practice Exercises

**Exercise 1 — Choosing a Version.** A published October report used `seg-v1`. On Nov 29 you re-run the report to fix an output formatting bug while `seg-v2` is now latest. Which version preserves semantics while fixing only the bug?

**Answer:** Reuse **seg-v1** alongside the original run's fact snapshot and rule version, unless business stakeholders authorize recalculating against new reference data. Switching to seg-v2 creates a new report version needing explanation and reconciliation.

**Exercise 2 — As-Of vs. Snapshot.** A01 was REGULAR before Nov 15 and VIP from Nov 15 onward. Order O100 occurred on Nov 10. What does a "segment at placement time" report select? What can a "by current segment" report select?

**Answer:** As-of selects **REGULAR**. A current-segment report can select **VIP** if the current snapshot lists VIP. There is no single universal answer without defining the KPI.

**Exercise 3 — Caching.** Two workers cache by `customerId`. One loaded `seg-v1` and the other loaded `seg-v2`. Can a `PINNED_SNAPSHOT` run's output be considered consistent?

**Answer:** No. Caches must be keyed by `(snapshotId, customerId)` and all workers must use the manifest-pinned snapshot ID; verify cache/version isolation.

**Exercise 4 — Overlapping Effective Intervals.** A01 has two historical rows—VIP and REGULAR—both covering 10:00 on Nov 20. What can happen during a temporal join?

**Answer:** One order can match both rows, multiplying rows and producing conflicting attributes. Enforce non-overlapping intervals or explicit precedence rules before publishing.

**Exercise 5 — Bitemporal.** A Nov 10 segment mistake is corrected on Nov 25. Why can "historical report based on knowledge as of Nov 20" differ from "historical report after the fix"?

**Answer:** They use **different knowledge/system cutoffs**, despite sharing identical event times. Reproducing the older report requires pinning the historical version known on Nov 20.

**Exercise 6 — CDC Bootstrap.** The system loads a reference snapshot at 10:00, then starts consuming CDC from an offset corresponding to 10:05. What is the risk?

**Answer:** Changes between 10:00 and 10:05 can be lost. You need a consistent cut aligning snapshot and log/offset position, or a snapshot+CDC mechanism guaranteeing zero lost updates.

**Exercise 7 — Retries.** A worker enriches O100 using seg-v2, writes to the sink, and crashes before checkpointing. On restart, `latest=seg-v3`. How do you keep the run accurate?

**Answer:** Recover using **run manifest seg-v2**, rely on idempotent upserts/transactions to avoid writing O100 twice, and preserve the output revision. Never switch to seg-v3 during a replay.

**Exercise 8 — Large Data.** A dimension has 50 million customers and facts have 500 million orders. Must the entire dimension be loaded into one JVM `HashMap`?

**Answer:** No. Use snapshot-scoped indexed lookups, sort-merge, partitioned hash joins with spill, or distributed engines—preserving version/temporal semantics and cardinality in every strategy.

---

**Takeaway:** A processing run is **correct and reproducible** only when you know **which source data, which reference version, which time rules, and which join contract** were applied. **Pinning snapshots** shields a run from version drift; **as-of joins** preserve historical meaning at event time; **latest lookups** fit when business logic intentionally asks for current state. In DATA_PROCESSING, persist run manifests, validate keys and effective intervals, reconcile pre/post-join counts and totals, and design replays, checkpoints, state, and backpressure so results never shift unintentionally.

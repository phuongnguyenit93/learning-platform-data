# Handling Missing Counterparts or Out-of-Order Arrivals

> **Chapter:** Joining and Enrichment  
> **Module:** DATA_PROCESSING  
> **Objective:** Identify and handle data whose join counterpart has not yet arrived, as well as late or out-of-order events and reference records; choose the right join keys, join types, data versions, and completion conditions; design verifiable joins with Java Collections, the Stream API, batch, streaming, and distributed systems.

A pipeline receives payments containing `productId`, amount, and transaction time. To enrich the data, the pipeline joins with a product catalog to look up `category`. However, a payment event can arrive **before** the catalog record; a catalog update can arrive **later** yet take effect at an **earlier** point in time; or a product may genuinely not exist.

Three situations look identical when a Map lookup returns `null`, yet demand different handling:

1. **Counterpart not yet present in currently observed state:** may require waiting or querying another source.
2. **Counterpart arrives out of order or late:** requires re-joining and possibly revising previously emitted outputs.
3. **Verified genuinely absent within the committed scope:** can assign `UNMATCHED_FINAL`, route to side output, or apply a business policy.

The goal is not forcing a product name onto every row via a default value. The goal is **never dropping valid transactions, never joining the wrong version, never double-counting on retries, and never publishing incomplete data as finalized**.

## 1. Two Sides of a Join and Questions to Settle

Suppose we have two sources:

- **Fact stream:** transactions containing `eventId`, `productId`, `eventTime`, `amount`. Facts answer "what happened?".
- **Reference/dimension stream:** product category history containing `productId`, `version`, `validFrom`, `category`. Dimensions answer "which category did the product belong to at what time?".

An enrichment step can demand:

\[
\mathrm{EnrichedPayment}(e)
=
\mathrm{Payment}(e)\ \Join_{productId,\ eventTime}\
\mathrm{ProductVersion}(e).
\]

The notation reminds us that the join is not solely on `productId`; if business logic requires the category **at transaction time**, it must select the reference record effective at `eventTime`.

Before implementing, lock down:

| Question | Why it matters |
| --- | --- |
| What is the join key? | Avoid cross-joining data across tenants, stores, or sources |
| What is the cardinality? | One fact matching multiple dimensions can multiply amounts |
| Need current or historical category? | Category edits shift historical report results |
| Which side can arrive first? | Determines whether to keep pending state or perform a single lookup |
| How long to wait? | Governs TTL, timeouts, backpressure, and completeness |
| When is something truly "not found"? | Requires completeness/cutoff proof, not merely a timeout |
| Can emitted results be revised? | Determines upserts, revisions, retractions, or batch rebuilds |
| Can an event replay? | Requires deduplication and an idempotent sink |
| How does output count unmatched rows? | Separate temporarily unmatched from permanently absent |

**Overarching theme:** missing a counterpart at **processing time** is not synonymous with missing a counterpart in **business reality**.

## 2. A Small Dataset Covering All Three Hard Cases

In this example, all transactions are in **USD**; `eventId` identifies one logical fact, while the dimension holds effective-time history by `productId`.

### 2.1. Payment Facts

| eventId | productId | eventTime (UTC) | amount |
| --- | --- | --- | ---: |
| F01 | P1 | 09:05 | 120.00 |
| F02 | P2 | 09:07 | 50.00 |
| F03 | P1 | 09:12 | 30.00 |
| F04 | P3 | 09:09 | 40.00 |

### 2.2. Product Category Versions

| productId | version | validFrom (UTC) | category | Meaning |
| --- | ---: | --- | --- | --- |
| P1 | 1 | 09:00 | OLD | Old category |
| P1 | 2 | 09:10 | NEW | Category change |
| P1 | 3 | 09:11 | PROMO | Retroactive effective-time edit |
| P2 | 1 | 09:00 | B | Category for product P2 |

Once the source confirms these versions form the complete history, P1's effective intervals are:

~~~text
P1 / OLD    [09:00, 09:10)
P1 / NEW    [09:10, 09:11)
P1 / PROMO  [09:11, +∞)
P2 / B      [09:00, +∞)
~~~

The notation `[start, end)` means **inclusive start, exclusive end**, ensuring a boundary timestamp matches only one version. No history row exists for P3 in this dataset, yet **only after confirming catalog completeness as of the cutoff** can we declare P3 truly lacks a counterpart.

### 2.3. Message Arrival Order

| Arrival time | Message | Consequence if processed immediately |
| --- | --- | --- |
| 09:06 | F01, eventTime 09:05 | P1 absent: `PENDING` |
| 09:07 | F02, eventTime 09:07 | P2 absent: `PENDING` |
| 09:08 | P1 version 2, validFrom 09:10 | Must **not** match F01 at 09:05 |
| 09:09 | P2 version 1, validFrom 09:00 | F02 matches B |
| 09:11 | P1 version 1, validFrom 09:00 | F01 matches OLD; v1 arrived after v2 |
| 09:14 | F03, eventTime 09:12 | Provisionally matches P1 with NEW per currently known history |
| 09:15 | F04, eventTime 09:09 | P3 lacks dimension: `PENDING` |
| 09:16 | Exact duplicate of F02 resent | Deduped; creates no extra fact or amount |
| 09:17 | P1 version 3, validFrom 09:11 | F03 must update from NEW → PROMO |

This example deliberately constructs **two forms of out-of-order arrivals**:

- **Lower version arriving after higher version:** P1 v1 arrives after v2, yet F01 belongs to v1. We cannot keep only v2 simply because it arrived first.
- **Retroactive dimension arriving after publication:** P1 v3 arrives late with `validFrom=09:11`; F03 at 09:12 must shift its category from NEW to PROMO.

Result against the complete history:

| eventId | productId | amount | True category | Status |
| --- | --- | ---: | --- | --- |
| F01 | P1 | 120.00 | OLD | MATCHED |
| F02 | P2 | 50.00 | B | MATCHED |
| F03 | P1 | 30.00 | PROMO | MATCHED, previously revised |
| F04 | P3 | 40.00 | None | Unfinalized or `UNMATCHED_FINAL` post-verification |

**Reconciliation:** 5 fact messages = 4 unique facts + 1 replay. Across the listed dimension records, 3 facts matched (**200.00 USD**) and 1 fact remains pending (**40.00 USD**). Total valid facts equal **240.00 USD**; unmatched records must never silently disappear from reconciliation.

## 3. How Do Inner, Left, Right, Full, Semi, and Anti Joins Differ?

Given two datasets A (facts) and B (dimensions), join type decides whether records lacking a counterpart are kept or dropped.

| Join type | Keep unmatched fact? | When to use | Risks to recognize |
| --- | --- | --- | --- |
| INNER JOIN | No | Care only about validly joined pairs | Facts lacking dimensions yet can vanish from reports |
| LEFT JOIN | Yes, unmatched B columns are NULL | Must retain all facts, including unenriched ones | Must separate pending from permanently absent |
| RIGHT JOIN | Does not keep unmatched facts in standard A/B roles; keeps all of B | Inspecting dimension coverage | Easy to confuse which side must be preserved |
| FULL OUTER JOIN | Keeps unmatched A and B | Reconciling two sources | Many unmatched rows needing semantic explanation |
| LEFT SEMI JOIN | Keeps fact once if at least one match exists, without B columns | Checking reference existence | Cannot retrieve enrichment fields |
| LEFT ANTI JOIN | Keeps only facts with no match | Finding unmatched keys / investigating | "Unmatched" in a snapshot does not prove permanent absence |

In batch SQL, a `LEFT JOIN` against catalog keeps F04 with `category = NULL`. Yet **NULL conveys no cause**: catalog hasn't arrived, key invalid, metadata effective only in the future, or product truly nonexistent?

Therefore, beyond category, output should carry an explicit **join status**:

~~~text
MATCHED
PENDING_REFERENCE
UNMATCHED_FINAL
INVALID_JOIN_KEY
REFERENCE_CONFLICT
EXPIRED_WITHOUT_PROOF
~~~

Never lump `PENDING_REFERENCE` with `INVALID_JOIN_KEY`. A record with a valid key waiting on its counterpart source is not a data error.

### Watch Out for the LEFT JOIN Trap

In SQL, placing a right-table filter in `WHERE` can accidentally give a LEFT JOIN the behavior of an INNER JOIN:

~~~sql
-- Can drop unmatched facts:
SELECT *
FROM payments p
LEFT JOIN product_history d
  ON p.product_id = d.product_id
WHERE d.category = 'B';
~~~

To retain unmatched facts, design filtering deliberately around NULLs and intent: place right-side filter predicates in `ON`, or handle unmatched rows separately. Never mechanically convert every WHERE to ON; the difference changes **which business question is answered**.

## 4. Accurately Classifying Causes of "Missing Counterpart"

An unmatched lookup can stem from several causes:

| Cause | Scenario | Handling direction |
| --- | --- | --- |
| Dimension hasn't arrived | F01 arrives before P1 v1 | Buffer/pending and retry joining when dimension arrives |
| Available version not yet effective | Only P1 v2 validFrom 09:10 exists, F01 at 09:05 | Do not join v2 to F01; wait for proper history |
| Dimension was deleted | CDC DELETE/tombstone effective at eventTime | Follow history and deletion policy |
| Unnormalized key | `" P1 "` vs. `"P1"` | Normalize per contract without altering key meaning |
| Wrong namespace/tenant | P1 in tenant T1, fact in T2 | Include proper scope in join key |
| Dimension genuinely absent | P3 absent from **completeness-verified** snapshot | `UNMATCHED_FINAL` or business routing |
| Reference source transient failure | Catalog API timeout | Retry/backoff; never assign NOT_FOUND |
| Missing history | Only current state of P1 exists, no past | Do not claim accurate temporal joins |
| Conflicting dimension records | Two categories share productId/validFrom | `REFERENCE_CONFLICT`, prevent row-multiplying join |
| Out-of-order arrivals | v2 arrives before v1, v3 after fact | Store by effective time/version, allow corrections |

**Operational rule:** an API timeout, an expired buffer, or a watermark passing a mark is **insufficient** to conclude a product does not exist in the source system. `UNMATCHED_FINAL` requires **completeness proof** or a contract defining that status strictly as "unmatched within the committed service window".

## 5. Join Keys, Cardinality, and Pre-Join Normalization

When a fact can match multiple dimensions, distinguish **time-versioned data** from **duplicates or conflicts**.

A join key can look like:

~~~text
(tenantId, productId, eventTime)
~~~

Here `eventTime` is not part of product identity. It selects the **product version** effective for the fact. If `productId` is unique only per tenant, never omit `tenantId`.

### Checking Match Count

When the business rule states "each fact has at most one category at one point in time":

\[
0 \leq \mathrm{matchCount}(fact) \leq 1.
\]

If `matchCount > 1`, check for:

- Overlapping effective intervals across dimension records.
- Missing join-key components, e.g., `tenantId`.
- Multi-label data where the target model allows only one label.
- Uncontrolled duplicate rows in the dimension.

Never pick one row using `LIMIT 1` or "first match" without a reliable ordering/priority policy. If a 120.00 fact emits **two** post-JOIN rows, `SUM(amount)` turns into 240.00 with zero new transactions.

### Normalizing Keys Before JOIN

Two sources may represent `productId` differently due to whitespace, casing, encoding, or aliases. Apply only **contracted** canonicalizations, since `"p1"` and `"P1"` are distinct codes in some systems.

If joining via an alias mapping table, version the mapping table and use its proper effective time. Bad keys cannot be cured by waiting indefinitely for dimensions.

## 6. Temporal/As-Of Joins: Using the Right Version at Event Time

A historical product table typically holds:

~~~text
productId  version  validFrom  category
P1         1        09:00      OLD
P1         2        09:10      NEW
P1         3        09:11      PROMO
~~~

Assuming newer versions supersede older ones from `validFrom`, a temporal lookup chooses:

\[
d^*(e)
=
\arg\max_{d}\bigl\{d.validFrom\mid d.productId=e.productId,\ d.validFrom\leq e.eventTime\bigr\}.
\]

The formula selects the **latest effective timestamp not after eventTime**. It uniquely resolves a valid result only when history is complete and no two records share conflicting identical effective timestamps. If the source supplies explicit `validTo`, inspect `[validFrom, validTo)` intervals for gaps and overlaps.

**Version differs from eventTime.** Version checks business version ordering, whereas `validFrom` defines from when that version applies. When versions arrive out of order, never keep only the highest version and join every fact against it.

### Two Time Axes to Distinguish

| Field | Question | Example |
| --- | --- | --- |
| Fact's `eventTime` | When did the transaction occur? | F03 at 09:12 |
| Dimension's `validFrom` / `validTo` | From when was the category effective? | PROMO from 09:11 |
| `ingestedAt` | When did the pipeline receive the record? | v3 received at 09:17 |
| `recordedAt` / `systemTime` (if present) | When did the system learn that fact? | Learned v3 at 09:17 |
| `processingTime` | When is the worker processing it? | Varies with load and retries |

This is why you must separate **"Category valid at 09:12 per currently corrected history"** from **"Category the system knew at 09:12"**. Answering both requires **bitemporal data** (valid time and system/transaction time), not just a single `validFrom` field.

## 7. Lifecycle States of an Incomplete Join

A join can be a state-transitioning process rather than a stateless function returning an object or null:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Valid fact, no counterpart yet
    PENDING --> MATCHED: Matching dimension arrives
    PENDING --> UNMATCHED_FINAL: Proof of reference source completeness
    PENDING --> EXPIRED: Wait timeout elapsed without proof of nonexistence
    MATCHED --> MATCHED: Retroactive dimension arrives, revises enrichment
    MATCHED --> RETRACTED: Fact canceled or effective record deleted
    EXPIRED --> MATCHED: Reprocess/correction per contract
    UNMATCHED_FINAL --> MATCHED: Only if authorized correction/reopen flow exists
~~~

State names vary across systems, yet keep three core distinctions clear:

- **Pending:** insufficient information yet to finalize.
- **Matched:** valid counterpart found per currently known history, possibly provisional.
- **Final unmatched:** unjoined after a verified completeness boundary or explicit finality policy.

### Choosing How to Handle Pending Records

| Approach | When suitable | Risks to accept |
| --- | --- | --- |
| Keep `PENDING` in state | Wait for out-of-order facts and dimensions | State growth; requires TTL and checkpoints |
| LEFT JOIN publishing provisional NULL category | Users need low latency and accept updates | Consumers must handle upserts/retractions |
| Side output `UNMATCHED_PENDING` | Isolate slow references from main path | Requires re-ingestion or backfill mechanism |
| Bounded-retry lookup API | Reference served via API | API overload; timeouts never prove NOT_FOUND |
| Wait within a bounded window | Stream–stream join with explicit time bounds | Events outside window need a policy |
| Batch rebuild once catalog completes | Reports don't require real-time updates | Lower freshness |
| Use business category `UNKNOWN` | Contract defines unclassified category | Must keep reason and avoid mixing true UNKNOWN with pending |

**Never hold unmatched facts forever**, yet never silently delete them upon TTL expiration. TTL is a resource limit; post-TTL business behavior belongs to the contract and must be measurable.

## 8. Java 17: Safe Joining Against Out-of-Order Dimension History

The next example builds a small in-memory simulation:

1. Facts can arrive before dimensions.
2. Dimensions for a product can arrive out of version order.
3. Lookup picks the record with the latest `validFrom` not after `eventTime`.
4. When a retroactive dimension arrives, affected fact results are **recomputed**.
5. An identical replayed fact does not increase transaction count.
6. Only when an **external signal confirms the reference snapshot is complete** does the system mark remaining pending records `UNMATCHED_FINAL`.

This model uses Java Collections/`NavigableMap` to demonstrate logic, plus the Stream API to filter and aggregate results. It does not replace durable state stores, watermarks, or transactional sinks of a production streaming engine.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class LateReferenceJoinDemo {
    enum JoinStatus { PENDING, MATCHED, UNMATCHED_FINAL }

    record Fact(
        String eventId,
        String productId,
        Instant eventTime,
        BigDecimal amount
    ) {
        Fact {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(productId);
            Objects.requireNonNull(eventTime);
            Objects.requireNonNull(amount);
            if (eventId.isBlank() || productId.isBlank()
                    || amount.signum() <= 0) {
                throw new IllegalArgumentException("Invalid fact");
            }
        }
    }

    record ProductVersion(
        String productId,
        long version,
        Instant validFrom,
        String category
    ) {
        ProductVersion {
            Objects.requireNonNull(productId);
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(category);
            if (productId.isBlank() || category.isBlank()
                    || version < 1) {
                throw new IllegalArgumentException("Invalid dimension");
            }
        }
    }

    record View(
        String eventId,
        String productId,
        BigDecimal amount,
        JoinStatus status,
        String category
    ) {}

    private final Map<String, Fact> facts = new LinkedHashMap<>();

    // Each product maintains history ordered by effective time.
    private final Map<String, NavigableMap<Instant, ProductVersion>>
        history = new HashMap<>();

    // Used to detect duplicate versions or conflicts.
    private final Map<String, Map<Long, ProductVersion>>
        versions = new HashMap<>();

    private final Map<String, View> views = new LinkedHashMap<>();

    private int duplicateFacts;
    private boolean referenceSnapshotClosed;

    void onFact(Fact fact) {
        if (referenceSnapshotClosed) {
            throw new IllegalStateException("Snapshot already closed");
        }

        Fact old = facts.putIfAbsent(fact.eventId(), fact);
        if (old != null) {
            if (!old.equals(fact)) {
                throw new IllegalStateException(
                    "Conflicting fact eventId: " + fact.eventId()
                );
            }
            duplicateFacts++;
            return;
        }
        refresh(fact);
    }

    void onProductVersion(ProductVersion dimension) {
        if (referenceSnapshotClosed) {
            throw new IllegalStateException("Snapshot already closed");
        }

        Map<Long, ProductVersion> byVersion =
            versions.computeIfAbsent(
                dimension.productId(), ignored -> new HashMap<>()
            );
        ProductVersion existingVersion =
            byVersion.get(dimension.version());
        if (existingVersion != null) {
            if (!existingVersion.equals(dimension)) {
                throw new IllegalStateException(
                    "Conflicting dimension version"
                );
            }
            return; // Duplicate delivery of an already known version.
        }

        NavigableMap<Instant, ProductVersion> byTime =
            history.computeIfAbsent(
                dimension.productId(), ignored -> new TreeMap<>()
            );

        // One product cannot have two conflicting categories
        // at the same validFrom in this example contract.
        if (byTime.containsKey(dimension.validFrom())) {
            throw new IllegalStateException(
                "Conflicting validFrom for product"
            );
        }

        // Versions must increase monotonically with effective time,
        // even when message arrival order is reversed.
        var lower = byTime.lowerEntry(dimension.validFrom());
        var higher = byTime.higherEntry(dimension.validFrom());
        if ((lower != null
                && lower.getValue().version() >= dimension.version())
                || (higher != null
                && higher.getValue().version() <= dimension.version())) {
            throw new IllegalStateException(
                "Inconsistent dimension version timeline"
            );
        }

        byVersion.put(dimension.version(), dimension);
        byTime.put(dimension.validFrom(), dimension);

        // Kept simple for the lesson: rescan facts for this product.
        // Production needs keyed indexes/state scoped to affected ranges.
        facts.values().stream()
            .filter(f -> f.productId().equals(dimension.productId()))
            .forEach(this::refresh);
    }

    private void refresh(Fact fact) {
        NavigableMap<Instant, ProductVersion> byTime =
            history.get(fact.productId());

        Map.Entry<Instant, ProductVersion> match =
            byTime == null
                ? null
                : byTime.floorEntry(fact.eventTime());

        View updated;
        if (match == null) {
            updated = new View(
                fact.eventId(), fact.productId(), fact.amount(),
                JoinStatus.PENDING, null
            );
        } else {
            updated = new View(
                fact.eventId(), fact.productId(), fact.amount(),
                JoinStatus.MATCHED, match.getValue().category()
            );
        }

        View old = views.put(fact.eventId(), updated);
        if (!Objects.equals(old, updated)) {
            String before = old == null
                ? "NEW"
                : old.status() + "/" + old.category();
            String after = updated.status() + "/"
                + updated.category();
            System.out.println(fact.eventId() + ": "
                + before + " -> " + after);
        }
    }

    // Call only when the reference source is verified complete
    // for the problem's scope/cutoff. Never substitute for a timeout.
    void closeAfterVerifiedCompleteness() {
        referenceSnapshotClosed = true;
        for (Map.Entry<String, View> entry : views.entrySet()) {
            View v = entry.getValue();
            if (v.status() == JoinStatus.PENDING) {
                entry.setValue(new View(
                    v.eventId(), v.productId(), v.amount(),
                    JoinStatus.UNMATCHED_FINAL, null
                ));
            }
        }
    }

    void printSummary() {
        long matched = views.values().stream()
            .filter(v -> v.status() == JoinStatus.MATCHED)
            .count();
        long pending = views.values().stream()
            .filter(v -> v.status() == JoinStatus.PENDING)
            .count();
        long unmatched = views.values().stream()
            .filter(v -> v.status() == JoinStatus.UNMATCHED_FINAL)
            .count();

        Map<String, BigDecimal> totals = views.values().stream()
            .filter(v -> v.status() == JoinStatus.MATCHED)
            .collect(Collectors.groupingBy(
                View::category,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    View::amount,
                    BigDecimal::add
                )
            ));

        if (matched + pending + unmatched != facts.size()) {
            throw new IllegalStateException("Join accounting mismatch");
        }

        System.out.println("uniqueFacts=" + facts.size()
            + ", duplicateFactMessages=" + duplicateFacts);
        System.out.println("matched=" + matched
            + ", pending=" + pending
            + ", unmatchedFinal=" + unmatched);
        System.out.println("categoryTotals=" + totals);
    }

    static Instant at(String hhmm) {
        return Instant.parse(
            "2026-11-29T" + hhmm + ":00Z"
        );
    }

    static Fact fact(
        String id, String product, String time, String amount
    ) {
        return new Fact(
            id, product, at(time), new BigDecimal(amount)
        );
    }

    static ProductVersion dim(
        String product, long version,
        String validFrom, String category
    ) {
        return new ProductVersion(
            product, version, at(validFrom), category
        );
    }

    public static void main(String[] args) {
        LateReferenceJoinDemo demo = new LateReferenceJoinDemo();

        demo.onFact(fact("F01", "P1", "09:05", "120.00"));
        demo.onFact(fact("F02", "P2", "09:07", "50.00"));

        // P1 v2 arrives before v1; must not mis-join F01.
        demo.onProductVersion(dim("P1", 2, "09:10", "NEW"));
        demo.onProductVersion(dim("P2", 1, "09:00", "B"));
        demo.onProductVersion(dim("P1", 1, "09:00", "OLD"));

        demo.onFact(fact("F03", "P1", "09:12", "30.00"));
        demo.onFact(fact("F04", "P3", "09:09", "40.00"));
        demo.onFact(fact("F02", "P2", "09:07", "50.00"));

        // Retroactive data: F03 NEW -> PROMO.
        demo.onProductVersion(dim("P1", 3, "09:11", "PROMO"));

        demo.printSummary();

        // Illustrative: proof received that reference snapshot is complete.
        // Never invoke simply because a timer expired.
        demo.closeAfterVerifiedCompleteness();
        demo.printSummary();
    }
}
~~~

Key output:

~~~text
F01: NEW -> PENDING/null
F02: NEW -> PENDING/null
F02: PENDING/null -> MATCHED/B
F01: PENDING/null -> MATCHED/OLD
F03: NEW -> MATCHED/NEW
F04: NEW -> PENDING/null
F03: MATCHED/NEW -> MATCHED/PROMO
uniqueFacts=4, duplicateFactMessages=1
matched=3, pending=1, unmatchedFinal=0
categoryTotals={B=50.00, OLD=120.00, PROMO=30.00}
uniqueFacts=4, duplicateFactMessages=1
matched=3, pending=0, unmatchedFinal=1
categoryTotals={B=50.00, OLD=120.00, PROMO=30.00}
~~~

**Important explanations:**

- **`NavigableMap.floorEntry`:** Finds the latest `validFrom` not after `eventTime`. This differs from picking the most recently arrived entry or the highest version across all times.
- **P1 v2 arrives before v1:** Does not mis-join F01 to NEW, because v2 was not yet effective at 09:05.
- **P1 v3 arrives retroactively:** Shifts F03's category from NEW to PROMO. The code recomputes `View` and aggregates over current `View` states, never summing both NEW and PROMO.
- **F04 lacks P3:** Marked PENDING in the first printout; only after `closeAfterVerifiedCompleteness` does it transition to `UNMATCHED_FINAL`.
- **Replay of F02:** Does not create a fifth fact in state and does not add another 50.00 to B.
- **Version/collision checks:** Detects duplicate versions or identical `validFrom` with differing contents.
- **Demo limitations:** Whenever a dimension arrives, the program scans all facts for that product; simple to follow, yet costly on large streams. Lacks TTL, checkpoints, watermarks, deletes/tombstones, bitemporal updates, and sink transactions.

In real deployments, shifting a previously published category from NEW to PROMO requires a **retraction or revision upsert** at downstream receivers. The Java demo simply recalculates totals from current `View`s; it does not simulate updating a dashboard holding prior values.

## 9. Adjusting Aggregates When Counterparts Arrive Late

Suppose after F03, the report holds:

~~~text
category=NEW, total=30.00 USD
~~~

At 09:17, dimension P1 v3 effective from 09:11 arrives. For F03 at eventTime 09:12, the true category is PROMO. You cannot simply add 30.00 to PROMO while leaving NEW untouched.

The required adjustment is:

\[
\Delta \mathrm{NEW} = -30{,}00
\]

\[
\Delta \mathrm{PROMO} = +30{,}00.
\]

Their sum remains 30.00 USD; only the allocation across categories changed. This is a **retraction + addition**.

| Before v3 arrives | After v3 arrives | Adjustment |
| --- | --- | --- |
| NEW = 30.00 | NEW = 0.00 | -30.00 |
| PROMO = 0.00 | PROMO = 30.00 | +30.00 |
| Total matched = 200.00 | Total matched = 200.00 | 0.00 |

If a new dimension transitions a fact from **PENDING → MATCHED**, the matched total increases once. If a reference record is invalidated and a fact moves **MATCHED → PENDING**, the matched total must be retracted or flagged incomplete.

### Two Ways to Publish Revisions

**Full-state upsert:** Write the updated row keyed by `(reportWindow, category)` with a revision number. Consumers replace the old result with the new one rather than accumulating on every delivery.

**Changelog/retraction:** Emit `-oldContribution` and `+newContribution` deltas with revision IDs so sinks apply each once. Reconcile revisions across retries.

For reports that disallow revising finalized outputs, establish a published **correction/backfill process**. Never leave historical categories silently wrong just because a join ran too early.

## 10. Batch: Waiting for Complete Snapshots vs. Streaming

In batch, bounded sources typically let you prepare both sides completely before computing results.

1. Pin fact and dimension snapshots, schema versions, and cutoffs.
2. Validate keys, duplicate records, dimension versions, and effective intervals.
3. Verify the dimension source covers history up to the required cutoff.
4. Execute temporal/as-of joins under a consistent contract.
5. Classify matched, unmatched, and invalid rows explicitly.
6. Reconcile unique facts, matches, and join-multiplied rows.
7. Write results to staging, pass quality gates, then safely publish/replace the batch.
8. When the source supplies retroactive dimensions, rebuild or publish a new revision from the updated snapshot.

### Illustrative Temporal Join SQL

Table `payments_clean` holds `event_id`, `product_id`, `event_time`, and `amount`. Table `product_history` holds `product_id`, `version`, `valid_from`, and `category`. Assume replayed/conflicting facts are already removed and no two conflicting dimensions share `productId/validFrom`.

~~~sql
WITH dim_intervals AS (
    SELECT
        product_id,
        version,
        category,
        valid_from,
        LEAD(valid_from) OVER (
            PARTITION BY product_id
            ORDER BY valid_from
        ) AS valid_to
    FROM product_history
),
joined AS (
    SELECT
        f.event_id,
        f.product_id,
        f.event_time,
        f.amount,
        d.category,
        CASE
            WHEN d.product_id IS NULL THEN 'UNMATCHED'
            ELSE 'MATCHED'
        END AS join_status
    FROM payments_clean f
    LEFT JOIN dim_intervals d
      ON f.product_id = d.product_id
     AND f.event_time >= d.valid_from
     AND (
          f.event_time < d.valid_to
          OR d.valid_to IS NULL
     )
)
SELECT *
FROM joined
ORDER BY event_id;
~~~

**Note:** This is conceptual SQL that may need engine-specific adaptation. If facts/dimensions carry `tenantId`, include it in `PARTITION BY` and the join condition. If dimension intervals have gaps, use explicit `validTo` from the source instead of assuming contiguous records. For deletes, represent deleted state properly rather than assuming the prior historical record remains effective forever.

Setting `UNMATCHED` in SQL only states **not found in the current snapshot**. Assigning `UNMATCHED_FINAL` requires proof that the snapshot is complete up to the published boundary.

### Caution When Deduplicating Before JOIN

If the same `eventId` has two differing payloads, `ROW_NUMBER() ... WHERE rn=1` can mask conflicts. If the dimension has two rows sharing `validFrom`, the JOIN can multiply facts. Pipelines must **detect conflicts and verify cardinality before summing money**.

## 11. Streaming: Joining a Fact Stream with a Continuously Updating Reference Table

In a **stream–table join**, facts arrive continuously while the dimension evolves over time:

~~~mermaid
flowchart LR
    A["Fact events"] --> B["Normalize + dedup fact"]
    C["Product CDC / history"] --> D["Versioned reference state"]
    B --> E["Temporal lookup"]
    D --> E
    E --> F["MATCHED provisional/final"]
    E --> G["PENDING side state"]
    E --> H["Invalid/conflict"]
    G --> I["Recheck when dimension arrives"]
    I --> E
    F --> J["Upsert + revisions"]
    E --> K["Checkpoint state and offsets"]
~~~

A streaming design must answer:

- **How is state keyed?** Facts by `eventId`, dimensions by `productId + effectiveFrom/version`, pending records by `productId` or `factId`.
- **When a new dimension arrives, which facts must recompute?** For a dimension with `validFrom=t`, affected facts are typically those for the same product whose `eventTime` falls in the altered effective interval; avoid scanning full history with proper indexing.
- **When can pending state be cleared?** After completeness proof, durable correction writes, or expiration per published policy.
- **What if a dimension arrives after a fact is already `MATCHED`?** Revise category, re-join, or keep the *as-known-at-time* output?
- **What if the sink does not support updates/retractions?** Use provisional outputs only where appropriate or fall back to batch rebuilds.

In some streaming engines, a **stream–table join defaults to the table version visible at processing time**. That differs from an **event-time temporal join** when business-time history is needed. Check engine semantics rather than inferring behavior from the word "join".

### 11.1. Watermarks Alone Do Not Solve Missing Dimensions

A watermark estimates **event-time** progress for a single stream. In a two-stream join, progress and lag matter on both sides. If the dimension source emits only current snapshots without history, the fact watermark cannot reconstruct past categories.

To finalize unmatched records rigorously, you may need:

- A **snapshot-complete** signal for the reference table at the cutoff.
- Watermarks/sequences and allowed-lateness bounds for the **dimension stream**, not facts alone.
- History coverage checks at `eventTime`, including deletes and corrections.
- Policies for historical corrections arriving outside the supported retention window.

Without completeness proof, the honest conclusion may only be **`EXPIRED_WITHOUT_PROOF`**: the pipeline's pending retention elapsed, yet lacked grounds to assert `productId` does not exist.

## 12. Stream–Stream Joins: Missing Counterparts in a Time Window

Another pattern joins **two event streams**, such as `OrderPlaced` and `PaymentConfirmed`. Neither side is a complete-state dimension table. Either counterpart can arrive first or second:

~~~text
OrderPlaced  O-01 eventTime=09:02, arrival=09:03
Payment      O-01 eventTime=09:04, arrival=09:08

Payment      O-02 eventTime=09:10, arrival=09:11
OrderPlaced  O-02 eventTime=09:09, arrival=09:15
~~~

If the contract matches by `orderId` and allows payment within **10 minutes after order placement**, both O-01 and O-02 match despite **reversed arrival order**.

The join condition can be:

\[
payment.orderId = order.orderId
\]

and

\[
0 \leq payment.eventTime - order.eventTime \leq 10\ \text{minutes}.
\]

The time range is a **business rule**, not the same as minutes of allowed lateness. A payment with eventTime 09:04 arriving at 10:00 still satisfies the business window, though whether it gets processed depends on the pipeline's allowed lateness and state retention.

### Requires State on Both Sides

To join regardless of which arrives first, the processor can maintain:

~~~text
ordersById:   orderId -> pending OrderPlaced events
paymentsById: orderId -> pending PaymentConfirmed events

on OrderPlaced:
    search pending payments within valid time range
    if none found, store pending order

on PaymentConfirmed:
    search pending orders within valid time range
    if none found, store pending payment
~~~

When a key can have multiple valid orders/payments, define cardinality (1–1, 1–n, n–n), transaction keys, and match-selection rules. Never arbitrarily grab the first arrival.

### Outer Joins and Unmatched Output

A streaming `LEFT OUTER JOIN` can emit `order + null payment` when it believes no matching payment arrived on time. If late payments are still permitted afterward, the engine may emit a **correction/retraction** or a new output per policy. Some engines emit unmatched only after watermarks/timers confirm the window closed; others emit eagerly and update later. Understand runtime and sink semantics rather than guessing.

## 13. Lateness, Out-of-Order, and Duplicates Are Three Independent Axes

A fact can arrive:

- **Late relative to eventTime**, yet never duplicated.
- **Out of order relative to versions of the same entity**, yet still a brand-new event.
- **Duplicated**, meaning the exact same logical event was resent.

Three scenarios require three checks:

| Aspect | Key / tool | Question |
| --- | --- | --- |
| Dedup | `eventId` or `operationId` within uniqueness scope | Has this logical event already been processed? |
| Order/version | `entityId` + `version`/`sequence` | Which change applies before/after? |
| Timeliness | `eventTime`, watermark, allowed lateness | Is the event still within processing/correction scope? |
| Counterpart join | join key + effective time/window | Does a counterpart match in identity and time? |

A resent F02 arriving later must not increase revenue or fact counts. A dimension v1 arriving after v2 must still enter history to serve past facts. A dimension v3 arriving after fact F03 can be a **valid correction**, not a duplicate.

Never use `processingTime` or arrival order in place of reliable versions or effective times when business logic requires accurate history.

## 14. CDC, Patches, Deletes, and Incomplete History Sources

A reference table may update via CDC. Payloads take several forms:

| Form | Example | What to check |
| --- | --- | --- |
| Full after-image | Product P1 category=PROMO at version 3 | Are all fields present to build state? |
| Partial patch | Updates only category | Must preserve prior fields per patch semantics |
| Delta | Increments a value by 2 | Must apply in exact order, not just overwrite with latest |
| Delete/tombstone | Deletes P1 at version 4 | Must track deletion effective time and prevent resurrecting old data |
| Retroactive correction | `validFrom` amended to 09:11 | Must re-evaluate affected historical facts |

**Treating every message as a full after-image** loses fields omitted from patches. **Treating every lower-version event as a duplicate** discards history needed for temporal joins.

If a dimension receives a DELETE effective at 09:20:

- Fact P1 at 09:12 can still match PROMO historically.
- Fact P1 at 09:25 no longer has an active dimension.
- The system needs a tombstone or `validTo` interval so the old PROMO record does not apply indefinitely.
- If a late UPSERT for an older version arrives afterward, it must not resurrect P1 outside the contract.

If the source stores **only current state** without history, you cannot claim an accurate historical temporal join. You need historical data, snapshots/corrections, or revised reporting requirements.

## 15. Choosing Wait Bounds, TTLs, and Handling Overload

Not every pending fact can be held forever. Memory usage scales roughly with **unmatched fact rate × retention duration**.

Example:

- 100,000 facts/hour might not match immediately.
- Pending retention limit is 12 hours.
- In the worst case, state can hold roughly **1.2 million pending facts**, before counting dimension history, dedup state, and metadata.

This is a rough capacity estimate, not a firm prediction. Measure real unmatched rates, reference source lag, hot-key distribution, and payload sizes.

### Resource Control Measures

| Measure | Effect | Condition |
| --- | --- | --- |
| Bounded buffer | Stops unbounded RAM growth | Needs side output/retry when full |
| Contracted TTL | Evicts state past supported window | Never mislabel as NOT_FOUND |
| Backpressure | Slows ingestion when downstream saturates | Monitor lag and timeouts |
| Durable state store | Recovers pending records after crashes | Proper checkpointing/compaction/TTL |
| Index by `productId` and time range | Updates only affected facts when dimension arrives | Watch state footprint |
| Batch backfill | Processes missed facts once reference arrives | Needs source snapshots and idempotent keys |
| API retries with backoff | Survives transient lookup glitches | Needs bounds, circuit breakers, and quotas |
| Circuit breaker/side output | Prevents secondary sources from crashing pipeline | Monitor backlog and recovery |

**One slow branch can stall the entire system.** If `PENDING` or quarantine sinks stall, never look only at `MATCHED` throughput and claim the pipeline is keeping up.

## 16. Distributed Execution: Key Partitioning and Revision Management

In distributed execution, each worker sees only a subset of facts and dimensions. If a reference arrives at worker A while its matching fact sits on worker B, the join can stall in pending forever without proper **routing or shared state**.

Options include:

- **Repartition by join key:** route facts and dimensions sharing `(tenantId, productId)` to a consistent processor.
- **Broadcast dimensions:** works when dimensions are small enough and version/snapshot synchronization is guaranteed across all workers.
- **Lookup dimensions in an external store:** avoids storing full dimensions on workers, at the cost of latency, cache staleness, and availability.
- **Distributed temporal index/state store:** serves `eventTime` version lookups; requires checkpoints and retroactive update flows.
- **Keyed pending queues:** even when dimensions arrive out of order, affected pending facts are indexed cleanly by `productId`.

### When Workers See Different Snapshots

Worker A sees P1 v2 while worker B already received v3. The same fact F03 can enrich differently across a time window. Publishing those outputs as **final** violates consistency.

Solutions include pinning a **reference snapshot/version** per batch, using synchronized watermarks/epochs, or attaching revisions to streaming outputs. The design must declare whether outputs are **`as-known-now` provisional** or **`as-of-reference-version` final**.

### Crash Between Sink Write and Offset Commit

If a worker writes F03 with category NEW and crashes, restarting may re-deliver the event. Without an idempotency key, the sink gets two rows. If dimension v3 arrives later and emits PROMO without retracting NEW, category totals break.

An output protocol can key by:

~~~text
(enriched_fact_eventId, ruleVersion, referenceSnapshotVersion)
~~~

or use `eventId` as the logical key of the **current enriched view**, incrementing `revision` on each content change. The goal is applying each change exactly once and letting newer revisions replace older ones.

**Exactly-once effect** is an end-to-end guarantee spanning sources, state, checkpoints/offsets, and sinks. Correct in-RAM join code alone does not guarantee accuracy across restarts.

## 17. Error Classification and Metric Tracking

An enrichment pipeline may need these branches:

| Branch | When it occurs | Included in finalized enriched totals? |
| --- | --- | --- |
| MATCHED | Exactly one effective dimension | Yes, per contract |
| PENDING_REFERENCE | Valid key, matching history not yet found | Not yet; retained for reconciliation |
| UNMATCHED_FINAL | Verified absent within scope | Policy-dependent: unknown bucket or excluded with reason |
| EXPIRED_WITHOUT_PROOF | Wait limit expired lacking completeness proof | Never call NOT_FOUND; handle separately |
| INVALID_FACT | Missing key, invalid amount/time | No |
| REFERENCE_CONFLICT | Multiple conflicting dimensions for same key/time | Never publish as cleanly matched |
| DUPLICATE_REPLAY | Identical fact/dimension resent | Does not increment logical counts |
| CORRECTED | Prior enrichment revised by newer version | Update/retract per revision |

Example metrics with bounded label cardinality:

~~~text
join_facts_received_total
join_unique_facts_total
join_pending_current
join_matched_current
join_unmatched_final_total
join_reference_conflicts_total
join_corrections_total
join_delivery_retries_total
join_pending_age_seconds
join_reference_lag_seconds
join_checkpoint_failures_total
~~~

**Separate counters from gauges:** a fact moving from PENDING to MATCHED does not increase total facts received; gauge `join_pending_current` decreases while `join_matched_current` increases. Counter `join_corrections_total` grows on revisions, yet must never be summed as logical transactions.

Avoid high-cardinality metric labels like `eventId`, `productId`, or error payloads. Detailed per-event data belongs in access-controlled, retention-bounded logs/quarantines.

### Quality Alerts

Signals to monitor:

1. Pending ratio by age: still unmatched after 1 minute, 10 minutes, 1 hour.
2. `UNMATCHED_FINAL` rate by source/schema/ruleVersion.
3. Lag of dimension updates relative to facts, not just raw ingest lag.
4. Count of corrections/retractions on previously emitted outputs.
5. Abnormal join fan-out when one fact matches multiple dimensions.
6. Pending state size and backpressure status.
7. Checkpoint health, replays, duplicate events, and sink delivery errors.

A high `MATCHED` percentage proves nothing if the pipeline **filters out unmatched facts** before computing the denominator.

## 18. Verification via Two-Sided Invariants

### 18.1. Fact Conservation

In the fixture, 5 fact messages arrive, including 1 replay. Unique logical facts equal 4:

\[
N_{\mathrm{factMessages}}=N_{\mathrm{uniqueFacts}}+N_{\mathrm{replay}}
=4+1=5.
\]

If every unique fact occupies exactly one current state:

\[
N_{\mathrm{uniqueFacts}}
=
N_{\mathrm{matched}}
+
N_{\mathrm{pending}}
+
N_{\mathrm{unmatchedFinal}}
+
N_{\mathrm{otherTerminal}}.
\]

In the demo before closing the snapshot: **4 = 3 + 1 + 0 + 0**. After verified completeness: **4 = 3 + 0 + 1 + 0**.

### 18.2. Monetary Conservation and Zero JOIN Multiplication

Logical facts total **240.00 USD**. Matched total is **200.00 USD** (120.00 OLD, 50.00 B, 30.00 PROMO). Pending or final unmatched accounts for **40.00 USD**.

\[
240{,}00 = 120{,}00 + 50{,}00 + 30{,}00 + 40{,}00.
\]

Never assign 40.00 into any category without an unknown-bucket policy, and **never omit 40.00 from total fact reconciliation**.

When F03 transitions NEW → PROMO, matched total stays 200.00. If matched total jumps to 230.00, the system **added the new result without retracting the old one**.

### 18.3. Testing Typical Scenarios

| Test | Input/condition | Expected result |
| --- | --- | --- |
| Fact arrives before dimension | F01 before P1 v1 | PENDING then MATCHED OLD |
| Future-effective dimension | Only P1 v2 09:10 exists, F01 at 09:05 | Does not join NEW |
| Out-of-order versions | P1 v2 arrives before v1 | Historical lookup still accurate |
| Retroactive dimension | P1 v3 validFrom 09:11 arrives after F03 | NEW → PROMO, aggregate includes retraction |
| Dimension absent from snapshot | F04/P3 | PENDING; final only with completeness proof |
| Fact replay | Identical F02 resent | Only one logical fact |
| Duplicate EventId, different payload | Same ID as F02, different amount | Conflict raised |
| Same productId across tenants | P1 in T1/T2 | Never cross-joins tenants |
| Two dimensions share validFrom | P1 has conflicting categories | REFERENCE_CONFLICT, never multiplies fact |
| Fact on validFrom boundary | F03 at exact 09:11 | Picks version starting at 09:11 |
| Dimension deletion | P1 deleted effective 09:20 | Fact at 09:12 keeps history; fact at 09:25 follows delete policy |
| Reference API timeout | Lookup unresponsive | RETRY/UNAVAILABLE, never NOT_FOUND |
| Pending TTL expires | Completeness unverified | EXPIRED_WITHOUT_PROOF, side output |
| Snapshot lacks history | Only current catalog table | Never claim accurate historical as-of join |
| Stream–stream reversed arrivals | Payment arrives before OrderPlaced | Both sides hold state and join within window |
| Late event after outer emission | Payment arrives after emitting null | Correction/reopen per policy |
| Restart after sink write | Fact/revision redelivered | Idempotent, zero inflated amounts |
| Multi-worker distributed run | Repartition by key | Matches single-worker output on same snapshot/cutoff |
| Slow pending branch | Queue/backpressure | Zero dropped facts; lag and errors tracked |

### 18.4. Order-Independence Determinism Check

Permute the **arrival** order of product versions P1 v1, v2, and v3 in the fixture. Once full history arrives and no invalid early finality rule fires, final results must remain:

~~~text
F01 -> OLD
F02 -> B
F03 -> PROMO
F04 -> UNMATCHED_FINAL (if verified absent)
matchedTotal = 200.00 USD
totalUniqueFacts = 4
~~~

This test proves **final output is independent of arrival order** when versions and `validFrom` are trustworthy. It does not mean every intermediate snapshot is identical: before receiving v3, F03 may provisionally show NEW.

## 19. Practice Exercises from Batch to Recoverable Streaming

### Exercise 1 — Distinguishing Missing vs. Delayed

Using the timeline in Section 2, list the states of F01, F02, F03, and F04 after each message. Identify which case has **no counterpart yet**, which has **a counterpart not yet effective**, and which **matched and later required revision**.

**Pass criteria:** Never assign F01 to NEW at 09:08; never declare P3 NOT_FOUND without a completeness signal.

### Exercise 2 — Choosing the Right Join Type

Build a report preserving all payment facts, even without categories. Compare INNER JOIN, LEFT JOIN, and LEFT ANTI JOIN on a snapshot holding only P1 v2 and P2 v1.

**Pass criteria:** Point out which facts drop in INNER JOIN and explain why left-unmatched is not yet final missing.

### Exercise 3 — Implementing Temporal Join in Java

Run the Java 17 example in Section 8. Add a P1 fact at 09:10:30 and a v4 dimension with `validFrom` 09:12:30. Permute the loading order of dimensions and inspect `floorEntry`.

**Pass criteria:** Identical final history yields identical as-of outputs, revisions are logged clearly, and duplicate facts aren't re-summed.

### Exercise 4 — SQL / SCD Type 2

Create a `ProductHistory` table with `validFrom` and `validTo`, ensuring intervals do not overlap. Write a LEFT temporal join retaining unmatched facts. Deliberately insert two dimensions with identical `validFrom` and inspect post-join row counts.

**Pass criteria:** Each fact matches at most one dimension; conflicts are never masked with `LIMIT 1`.

### Exercise 5 — Two-Sided Stream–Stream Join

Simulate `OrderPlaced`/`PaymentConfirmed` within a 10-minute business window; reverse arrival order across the two streams and inject an event arriving past the watermark. Design pending queues and a finality policy.

**Pass criteria:** Explicit rules for two-sided buffering, finalizing unmatched records, emitting corrections, or routing side outputs.

### Exercise 6 — Retractions and Upserts

Compute totals by category before and after P1 v3 arrives. Emit `-30.00 NEW` and `+30.00 PROMO`, or publish full state with a bumped revision.

**Pass criteria:** Matched total stays 200.00 USD and category NEW no longer holds the stale 30.00.

### Exercise 7 — Distributed, TTL, and Restart

Partition by `productId`, inject many pending facts, delay the dimension stream, and crash a worker after sink write yet before offset commit. Verify state checkpoints, dedup, pending TTL, and idempotent sink behavior.

**Pass criteria:** Post-recovery, each logical fact holds one current state; no facts vanish on pending expiration and no sums inflate on replay.

## 20. Pre-Deployment Checklist for Enrichment Joins

- [ ] Identified facts and dimensions, join keys, tenant scopes, and cardinality.
- [ ] Distinguished point-in-time current joins from temporal/as-of joins.
- [ ] Contracted `eventTime`, `validFrom/validTo`, versions, and source ordering.
- [ ] Never use most-recently-arrived or highest version across all historical timestamps.
- [ ] Separated `PENDING`, `MATCHED`, `UNMATCHED_FINAL`, and explicit error reasons.
- [ ] Never infer `NOT_FOUND` solely from timeouts, TTLs, or null lookups.
- [ ] Verified schemas, normalized keys, and reference conflicts prior to JOIN.
- [ ] Defined policies for future-effective or deleted dimensions.
- [ ] Established a reference completeness signal or explicit finality scope.
- [ ] If emitting provisional results, ensured sinks/consumers support revisions or retractions.
- [ ] Retained unenriched facts for reconciliation without silently dropping them from metrics.
- [ ] Deduped fact and dimension replays by proper keys/scopes.
- [ ] Batch pipelines have snapshots/cutoffs and rebuild capability when references amend history.
- [ ] Streaming pipelines enforce contracted state, watermarks, allowed lateness, and TTLs.
- [ ] Stream–stream joins buffer early-arriving counterparts on both sides as needed.
- [ ] Distributed setups maintain consistent partitioning/broadcasts/reference stores by key.
- [ ] Pending and quarantine paths enforce backpressure, bounded memory, and side outputs.
- [ ] Checkpoints/offsets and sinks coordinate so retries never produce duplicate logical outputs.
- [ ] Monitored pending age, match rate, corrections, fan-out, lag, and sink errors.
- [ ] Test suite covers out-of-order, late arrivals, true missing, conflicts, deletes, and restarts.

**Core takeaway:** In joining and enrichment, **not yet finding a counterpart** is a **managed state**—neither always an error nor always a final verdict. Selecting the right keys, temporal semantics, wait scope, and correction policies lets DATA_PROCESSING pipelines preserve data when facts or dimensions arrive missing, late, or out of order. Java Collections/Stream API can demonstrate lookups and recomputation; in batch, streaming, or distributed deployments, pair them with durable state, watermarks, backpressure, checkpoints, idempotent sinks, and reconciliation invariants so results are **accurate, complete, and verifiable**.

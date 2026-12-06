# Normalizing Category Codes Using Lookup Tables

In a data processing system, the same category may be recorded with different codes depending on the source. The point-of-sale system sends `DT`, the warehouse sends `PHONE`, the CRM app sends `01`, and manual entry may contain `điện thoại` or ` dt `. Grouping or joining directly on raw values fragments category revenue reports into multiple groups, breaks reconciliations, and makes aggregates hard to verify.

**Normalizing category codes using lookup tables** (reference mapping) maps source values to well-defined **canonical category codes** via explicit, traceable rules. This lesson belongs to the **Data Normalization** chapter of the **DATA_PROCESSING** module. It connects normalization with filtering, transformation, grouping, joining, and aggregation pipelines using Java Collections and the Stream API, while covering batch, streaming, distributed execution, state, backpressure, errors, and verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **source values**, **lookup keys**, **canonical category codes**, and **display names**.
2. Design a mapping table with proper key constraints, source scoping, validity intervals, and versioning.
3. Use Java Collections and the Stream API to normalize keys, build lookup indexes, detect duplicate mappings, and normalize individual records.
4. Establish policies for unmapped codes, invalid keys, and ambiguous mappings.
5. Choose join strategies across batch, streaming, and distributed pipelines while preserving result reproducibility.
6. Verify post-normalization correctness using invariants, metrics, and boundary test cases.

## 2. Real-World Problem: Multiple Source Codes for One Category

Suppose three systems emit sales events:

| Source | Raw category value | Desired canonical category code |
|---|---|---|
| POS | `DT` | `PHONE` |
| POS | `điện thoại` | `PHONE` |
| POS | `MT` | `LAPTOP` |
| CRM | `01` | `PHONE` |
| CRM | `02` | `LAPTOP` |
| WMS | `PHONE` | `PHONE` |

Code `01` **does not carry a universal meaning across systems**: in another source, it could stand for a different category. Thus, looking up solely by `rawCode` can produce wrong results. Here, **the lookup key must include the source**.

A sound model separates four value layers:

| Layer | Example | Role |
|---|---|---|
| Source value (`rawCode`) | `" dt "` | Preserved as-is for reconciliation and data investigation |
| Normalized lookup value (`normalizedAlias`) | `"DT"` | Removes permitted technical variations such as leading/trailing whitespace |
| Canonical code (`canonicalCode`) | `"PHONE"` | Business key used for `groupBy`, `join`, and reporting |
| Display name (`displayName`) | `"Điện thoại"` | UI label; can change language or wording without changing identity |

Never replace the canonical code with the display name. Labels like `"Điện thoại"` can be translated, reworded, or rebranded; a stable canonical code keeps relationships and history manageable.

### Syntactic Normalization vs. Semantic Normalization

**Syntactic normalization** produces a uniform lookup key from raw input—for example stripping boundary whitespace and standardizing letter case. **Semantic normalization** uses the lookup table to establish that `DT` and `điện thoại` both mean `PHONE`.

You cannot rely solely on `toUpperCase()`, stripping diacritics, or replacing characters to infer category relationships: `MOBILE`, `PHONE`, and `TABLET` may be distinct categories under business rules. Equivalence must be explicitly established in the mapping table.

## 3. Data Model and Lookup Table Contract

A minimal mapping table should include:

| Field | Meaning | Example |
|---|---|---|
| `sourceSystem` | Scope of the source code | `POS` |
| `rawAlias` | Accepted source code or label | `dt` |
| `normalizedAlias` | Alias after applying the agreed normalization rule | `DT` |
| `canonicalCode` | Canonical category code | `PHONE` |
| `displayName` | Display label; never used as a key | `Điện thoại` |

In implementations tracking change history, add `validFrom`, `validTo`, `mappingVersion`, approval status, modifier/workflow actor, and provenance metadata. A separate canonical category master table can also store `canonicalCode`, name, parent category, and active status.

**Core data rules:**

1. `sourceSystem`, `normalizedAlias`, and `canonicalCode` must be non-empty for active mapping rows.
2. Within a single version or point in time, `(sourceSystem, normalizedAlias)` must have **at most one** valid mapping. Two rows sharing the same key yet pointing to different canonical codes are a **conflict**; never pick one arbitrarily.
3. Every `canonicalCode` in the mapping must exist in the valid canonical catalog, unless a controlled workflow allows introducing new codes.
4. Validity intervals for the same key must not overlap if the system permits only one result at any point in time.
5. Alias normalization rules must be applied **identically to source data and the mapping table**; normalizing only one side causes join misses.
6. One-to-many mappings require an additional business key or different classification rules. Never force an ambiguous alias into one canonical code based on row order.

In practice, the full key may be `(tenantId, sourceSystem, fieldName, normalizedAlias)` instead of just `(sourceSystem, normalizedAlias)` if one source uses code lists across multiple fields or tenants.

### Lookup Keys and Domain Boundaries

Suppose `A` means "Electronics" in `department` yet means "Active" in `status`. If one lookup table stores codes for both fields, keying solely on `sourceSystem + A` creates collisions. Clearly define the **code type/code list** in the mapping contract, or separate tables by business domain.

## 4. Recommended Processing Flow

```mermaid
flowchart TD
    A[Source record with source and rawCode] --> B[Validate required fields]
    B --> C[Normalize lookup key]
    C --> D[Look up mapping by source and key]
    D --> E{Lookup result}
    E -->|Exactly one mapping| F[Attach canonicalCode and mappingVersion]
    E -->|Not found| G[UNMAPPED: log or hold for mapping update]
    E -->|Conflict| H[CONFLICT: reject mapping or halt batch]
    B -->|Missing key| I[INVALID_KEY: handle per contract]
    F --> J[Group, join, aggregate by canonical code]
    G --> K[Observe and reconcile]
    H --> K
    I --> K
    J --> K
```

Step ordering matters. For example, if `filter` drops invalid records before computing mapping coverage, the **denominator** of coverage must reflect the filtered record set. If `groupBy` runs before mapping, synonymous aliases split into separate groups; they can be merged afterward, yet extra work is incurred and bugs arise easily when raw codes are semantically overloaded.

**Preserve lineage:** `rawCode`, `normalizedAlias`, `canonicalCode`, `sourceSystem`, `mappingVersion`, and `mappingStatus` (or error code). Not all fields must live in the final reporting table, but reconciliation data and approved source traceability should exist.

## 5. Defining Key Normalization Rules Before Lookup

Common operations:

- Validate data types; numeric-looking codes like `01` must stay strings so they do not turn into `1`.
- Strip leading/trailing whitespace when permitted by the source contract.
- Standardize letter case with `Locale.ROOT` for case-insensitive codes.
- Apply Unicode NFC normalization if combining-character forms need alignment; test against real data before changing.
- Handle hyphens, dots, internal spaces, leading zeros, or Vietnamese diacritics only when **confirmed by a business rule**.

For instance, `" dt "` and `"DT"` may represent the same alias. However, `"A-B"` and `"AB"` should not merge just because a helper strips hyphens. Likewise, blindly stripping diacritics from `"má"` to `"ma"` can cause unwanted collisions.

**Monitor normalization collisions.** If two distinct raw aliases collapse into the same `normalizedAlias` while pointing to different categories, that is a data or rule defect; it cannot be fixed by silently overwriting in `Map.put()`.

## 6. Java 17+ Example: Lookup Table Normalization via Collections and Stream API

The example below uses an in-memory **static mapping snapshot**, sufficient to illustrate one-to-one normalization by `(sourceSystem, alias)`. When building the index, the program rejects duplicate or invalid mappings. For missing or unmapped codes, it emits explicit statuses for downstream handling rather than defaulting to `OTHER`.

```java
import java.text.Normalizer;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public class CategoryMappingDemo {

    record Mapping(
            String sourceSystem,
            String rawAlias,
            String canonicalCode,
            String displayName
    ) {}

    record LookupKey(String sourceSystem, String normalizedAlias) {}

    record Event(
            long eventId,
            String sourceSystem,
            String rawCategoryCode,
            long amountCents
    ) {}

    enum MappingStatus { MAPPED, UNMAPPED, INVALID_KEY }

    record NormalizedEvent(
            long eventId,
            String sourceSystem,
            String rawCategoryCode,
            String normalizedAlias,
            String canonicalCode,
            long amountCents,
            MappingStatus mappingStatus
    ) {}

    // Demo contract: strip, NFC, case-insensitive.
    // Do not strip Vietnamese diacritics, hyphens, or leading zeros.
    static String normalizeAlias(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        String normalized = Normalizer.normalize(
                raw.strip(), Normalizer.Form.NFC);
        return normalized.toUpperCase(Locale.ROOT);
    }

    static Map<LookupKey, Mapping> buildIndex(
            List<Mapping> mappingRows
    ) {
        Map<LookupKey, Mapping> index = new HashMap<>();
        for (Mapping row : mappingRows) {
            String source = normalizeAlias(row.sourceSystem());
            String alias = normalizeAlias(row.rawAlias());

            if (source == null || alias == null
                    || row.canonicalCode() == null
                    || row.canonicalCode().isBlank()) {
                throw new IllegalArgumentException(
                        "Mapping row missing required field: " + row);
            }

            LookupKey key = new LookupKey(source, alias);
            Mapping previous = index.putIfAbsent(key, row);
            if (previous != null) {
                throw new IllegalArgumentException(
                        "Duplicate or conflicting mapping at " + key
                        + ": " + previous + " / " + row);
            }
        }
        return Map.copyOf(index); // Snapshot disallowed from mutation via Map.
    }

    static NormalizedEvent normalizeEvent(
            Event event,
            Map<LookupKey, Mapping> mappingIndex
    ) {
        String source = normalizeAlias(event.sourceSystem());
        String alias = normalizeAlias(event.rawCategoryCode());
        if (source == null || alias == null) {
            return new NormalizedEvent(
                    event.eventId(), event.sourceSystem(),
                    event.rawCategoryCode(), alias, null,
                    event.amountCents(), MappingStatus.INVALID_KEY);
        }

        Mapping matched = mappingIndex.get(new LookupKey(source, alias));
        if (matched == null) {
            return new NormalizedEvent(
                    event.eventId(), event.sourceSystem(),
                    event.rawCategoryCode(), alias, null,
                    event.amountCents(), MappingStatus.UNMAPPED);
        }

        return new NormalizedEvent(
                event.eventId(), event.sourceSystem(),
                event.rawCategoryCode(), alias, matched.canonicalCode(),
                event.amountCents(), MappingStatus.MAPPED);
    }

    public static void main(String[] args) {
        List<Mapping> reference = List.of(
                new Mapping("POS", "dt", "PHONE", "Điện thoại"),
                new Mapping("POS", "điện thoại", "PHONE", "Điện thoại"),
                new Mapping("POS", "mt", "LAPTOP", "Máy tính xách tay"),
                new Mapping("CRM", "01", "PHONE", "Điện thoại"),
                new Mapping("CRM", "02", "LAPTOP", "Máy tính xách tay")
        );

        Map<LookupKey, Mapping> index = buildIndex(reference);
        List<Event> events = Arrays.asList(
                new Event(1, "POS", " dt ", 1_200),
                new Event(2, "POS", "Điện thoại", 500),
                new Event(3, "CRM", "01", 300),
                new Event(4, "POS", "XX", 400),
                new Event(5, "POS", null, 200)
        );

        List<NormalizedEvent> output = events.stream()
                .map(event -> normalizeEvent(event, index))
                .toList();

        // Aggregate only successfully mapped records.
        Map<String, Long> totalsByCategory = new HashMap<>();
        for (NormalizedEvent event : output) {
            if (event.mappingStatus() == MappingStatus.MAPPED) {
                totalsByCategory.merge(
                        event.canonicalCode(), event.amountCents(),
                        Math::addExact);
            }
        }

        long mapped = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.MAPPED).count();
        long unmapped = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.UNMAPPED).count();
        long invalid = output.stream().filter(e ->
                e.mappingStatus() == MappingStatus.INVALID_KEY).count();

        output.forEach(System.out::println);
        System.out.println("Totals by canonical code: " + totalsByCategory);
        System.out.printf(Locale.ROOT,
                "input=%d mapped=%d unmapped=%d invalid=%d%n",
                events.size(), mapped, unmapped, invalid);
    }
}
```

Key checks in the example:

- Both POS aliases `" dt "` and `"Điện thoại"` map to `PHONE`, while CRM's `"01"` also maps to `PHONE` thanks to source scoping. Valid outputs sum to `PHONE = 2000` (in cents).
- The event with code `XX` receives `UNMAPPED`; the event missing a code receives `INVALID_KEY`. Both remain in the output list for reconciliation while excluded from canonical category totals.
- Record counts are `input = 5`, `mapped = 3`, `unmapped = 1`, `invalid = 1`. The invariant `5 = 3 + 1 + 1` holds.
- `Map.copyOf(index)` produces an unmodifiable map; `record Mapping` instances are also immutable. Production systems still need external snapshot version management.
- A duplicate mapping after normalization fails `buildIndex()` immediately. This is **configuration-level fail-fast**, avoiding outcomes dependent on list ordering.

Time complexity for `M` mapping rows and `N` events: average `O(M)` to build the hash table and `O(N)` to look up each event, excluding string processing and validation costs. Memory for the index is roughly `O(M)`; the example collects all outputs into a `List`, taking another `O(N)`. For large datasets, process and emit results **in batches** or streaming record-by-record to avoid holding all inputs and outputs in memory.

### Stream API and Mid-Run Mapping Changes

`Stream.map()` works well when using a mapping table that remains unchanged throughout the run. If one thread mutates a `HashMap` directly while other threads read it, inconsistencies and concurrency bugs occur. A verifiable pattern is building a **complete snapshot**, validating it, then publishing the new snapshot atomically while recording the version used. Do not mistake `Map.copyOf()` for a multi-thread synchronization tool; it only returns a map that disallows mutation through its API.

## 7. Strategies for Handling Unmapped or Conflicting Values

A pipeline must classify lookup outcomes **before entering aggregation**:

| Status | Meaning | Possible handling |
|---|---|---|
| `MAPPED` | Exactly one valid mapping found | Attach `canonicalCode` and continue pipeline |
| `UNMAPPED` | Key is valid but missing from lookup table | Log/quarantine, request mapping addition, handle per SLA |
| `INVALID_KEY` | Missing, blank, or malformed code | Block, exclude with counter, or route to error stream |
| `CONFLICT` | Multiple mappings share key/scope/validity | Reject mapping publish or fail job per policy |
| `EXPIRED` (when time-bounded) | Alias exists in table but is inactive at event time | Await historical correction or route to reconciliation |

**Do not default unknown codes to `OTHER`** unless explicitly specified by business rules. Doing so turns data errors into a large catch-all category, distorting reports and hiding mapping error rates. If the contract defines an "Other" category, cleanly separate business-meaningful `OTHER` from `UNMAPPED` (meaning no rule exists yet).

Example policy for a batch revenue report:

1. Load data and the approved mapping snapshot.
2. Check for mapping conflicts before processing.
3. Normalize each event and record outputs with status.
4. Aggregate only `MAPPED` records; report counts and monetary amounts of `UNMAPPED` and `INVALID_KEY` in a quality report.
5. If the unmapped rate exceeds a business-approved threshold, block report publication or flag the output as failing quality gates.

Never apply one threshold across all systems: 0.1% unmapped codes may be unacceptable for financial reconciliation yet tolerable for experimental telemetry logs. Thresholds must reflect business impact and source quality.

## 8. Versioning and Validity Periods of Lookup Tables

Categories are not static. Businesses rename, merge, or split categories and update classifications. For example:

| Source | Alias | Canonical code | Valid from | Valid to |
|---|---|---|---|---|
| POS | `ACC` | `ACCESSORY` | 2025-01-01 | 2026-01-01 |
| POS | `ACC` | `MOBILE_ACCESSORY` | 2026-01-01 | Unbounded |

With **half-open** validity intervals, the join condition is:

```text
mapping.validFrom <= event.eventTime
AND event.eventTime < mapping.validTo
```

When `validTo` is unbounded, represent it consistently with explicitly handled `null` or a defined sentinel value. An event at exactly `2026-01-01T00:00:00` matches the second mapping, not the first. Date examples are illustrative; real systems must define timezone, precision, and timestamp type.

**Key question:** should normalization use **the code valid at event time** or **the current category**? Those are two different reports that yield different numbers. Never silently apply the latest mapping to historical data when historical reproducibility is required.

### Batch: Pin Snapshots for Reproducibility

In batch processing, pin `mappingVersion` or the approved snapshot for the entire job. Job logs or result metadata must record the version alongside normalization rules, run time, and data scope. Re-running identical data with the same mapping version must reproduce identical normalized outputs per contract.

If mappings change between runs without recording versions, report numbers can shift even though source data stayed constant, making reconciliation difficult.

### Streaming: Managing Updates While a Job Runs

For continuous streams, you may need to update lookup tables without stopping the job:

- Use **broadcast state** or versioned mapping caches provided by the framework so all workers observe consistent logical state under deterministic rules.
- Ensure updates apply atomically; never let workers read partially updated mapping tables.
- Define late-event behavior: look up by `eventTime` against mapping history, or by mapping active at `processingTime`? Stay consistent with business requirements.
- On checkpoint/recovery, persist and restore the mapping version or state matching processed progress. Avoid restoring old data and silently applying a newer mapping.

In practice, **event-time lookup** requires retaining sufficient mapping history across validity windows; the current snapshot alone cannot serve all late events. Bound retained state using retention policies, watermarks, and supported lateness bounds.

## 9. Joining Event Data with Lookup Tables

### 9.1. Joins in a Database or SQL Engine

When both event data and mapping tables carry normalized lookup columns, a `LEFT JOIN` is typically appropriate to retain unmatched rows:

```sql
SELECT
    e.event_id,
    e.source_system,
    e.category_raw,
    m.canonical_code,
    CASE
        WHEN m.canonical_code IS NULL THEN 'UNMAPPED'
        ELSE 'MAPPED'
    END AS mapping_status
FROM events_normalized AS e
LEFT JOIN category_mapping AS m
    ON e.source_system = m.source_system
   AND e.category_alias_norm = m.alias_norm
   AND e.event_time >= m.valid_from
   AND (m.valid_to IS NULL OR e.event_time < m.valid_to);
```

This is an **illustrative pattern**: input data has already been checked for missing codes, and the mapping table must guarantee non-overlapping validity intervals. If one event matches **two mapping rows**, `LEFT JOIN` duplicates the event and can double revenue; checking key uniqueness and intervals before joining is mandatory. Adapt timestamp syntax, collations, and indexes to your database engine.

When possible, precompute `alias_norm` under the same normalization contract on both tables and index the join keys; calling transformation functions on columns inside join predicates often degrades query plans. Account for `NULL`s, collation differences, and engine-specific data types.

### 9.2. Application-Side Joins with `Map`

For lookup tables small enough to fit in memory, a Java `HashMap<LookupKey, Mapping>` gives roughly `O(1)` average lookup time per record. This fits sequential processing, small batches, or tables broadcast to workers.

However, when the mapping table is very large, broadcasting it to every worker strains RAM, startup time, and network bandwidth. Consider distributed joins, keyed-state lookups, or cached reference-store lookups with request limits. Never issue one remote database query per event under high throughput with constrained latency and connection pools.

### 9.3. Watch Out for Key Skew

Many events may share a source code like `DT` or a single unknown code. Running `groupBy` or shuffling by category key can create **hot partitions**. Salting/splitting keys to increase parallelism is safe only for aggregations that combine cleanly. For one-to-one mapping joins, broadcasting the small lookup table usually avoids shuffling millions of events by key; for large mappings, measure key distribution and pick a tailored strategy.

## 10. Mapping Quality and Verification

Checks should run **before** publishing a mapping table and **after** normalizing events.

### 10.1. Validating the Lookup Table

| Check | Condition | On violation |
|---|---|---|
| Required fields | Source, alias, and canonical code are non-empty | Reject mapping |
| Key uniqueness | One `(source, alias_norm)` per validity window has one target | Report conflict; do not pick arbitrarily |
| Valid canonical key | Canonical code exists in canonical catalog | Fix mapping or update catalog |
| Validity intervals | Non-overlapping intervals for the same key | Adjust timestamps/versions |
| Normalization collisions | Merged aliases genuinely share meaning per rules | Review normalizer or widen key |
| Version approval | Version finalized with effective date | Do not publish unapproved snapshot |

Simple SQL query to detect duplicate keys within one snapshot (with pre-normalized aliases):

```sql
SELECT source_system, alias_norm, COUNT(*) AS row_count
FROM category_mapping_snapshot
GROUP BY source_system, alias_norm
HAVING COUNT(*) > 1;
```

This query only detects duplicates **within a single snapshot**; for historical mappings, check for **overlapping validity intervals**, not merely duplicate key counts.

### 10.2. Reconciling Record Counts and Monetary Amounts

For datasets not filtered or deduplicated prior to classification:

```text
totalInput = mapped + unmapped + invalid

totalAmountInput
  = totalAmountMapped + totalAmountUnmapped + totalAmountInvalid
```

If an event-level `CONFLICT` state exists, include it in the equation without double-counting. When deduplication or filtering precedes mapping, compute invariants over **the record set resulting from those exact steps**. Use integer minor units or `BigDecimal` for money and control rounding.

**Mapping coverage** is commonly computed as:

```text
mappingCoverage = mapped / eligibleInput * 100%
```

Here `eligibleInput` must be explicitly defined—for example, valid records carrying a mappable code. Never silently fold structurally invalid records into the denominator without noting it; report `invalidRate` and `unmappedRate` separately.

Useful metrics:

- Counts and rates of `MAPPED`, `UNMAPPED`, and `INVALID_KEY` by source, category, and time.
- Top unmapped aliases, unmapped monetary value, and mapping coverage trends by day/batch/window.
- Duplicate key counts, overlapping interval counts, and unused mappings.
- Active `mappingVersion` and the share of workers running the expected version.
- Lookup latency, cache hit/miss ratios, retries, and backlog when mapping sources slow down.

### 10.3. Essential Test Suite

| Input | Expected outcome |
|---|---|
| `" dt "`, `"DT"` in POS | Same `PHONE` if trim/uppercase normalization is approved |
| `"01"` in CRM and POS | Looked up by **source**; never assumed to share a canonical code |
| `null`, `""`, whitespace-only | `INVALID_KEY` |
| Unmapped `"XX"` | `UNMAPPED`, preserving raw code |
| Mappings `"a"` and `"A"` pointing to different canonical codes | Blocked due to key collision after normalization |
| Consecutive validity intervals `[A, B)`, `[B, C)` | At `B`, matches only the second interval |
| Overlapping validity intervals | Caught prior to join to prevent output duplication |
| Mapping changes after a batch | Re-running with the same snapshot reproduces the old result |
| Late event belonging to an old version | Classified under the chosen temporal policy |

## 11. Common Mistakes

1. **Grouping or joining directly on raw values:** splits a single category across multiple groups.
2. **Keying solely on `rawCode`:** identical codes across sources or fields can mean different things.
3. **Guessing canonical codes by stripping diacritics/punctuation:** risks merging semantically distinct categories.
4. **Overwriting on duplicate keys with `Map.put()`:** picks mappings by read order while hiding conflicts.
5. **Using `INNER JOIN` without tracking unmatched codes:** drops unmatched records silently, distorting totals.
6. **Failing to pin mapping versions:** re-running the same batch can alter reports.
7. **Applying current mappings to all historical events:** ignores effective dates and event-time rules.
8. **Dumping all unknown codes into `OTHER`:** hides data quality errors and creates meaningless hot groups.
9. **Counting only valid rows without reconciling amounts or input counts:** duplicate-inducing join bugs go unnoticed.
10. **Mutating shared mapping caches while workers read:** yields inconsistent results within the same batch/window.

## 12. Practice Exercises

**Exercise 1 — Designing a mapping table.** POS has `"dt"` and `"điện thoại"`; CRM has `"01"`, while ERP also has `"01"` meaning "Services." Design sufficient key fields for accurate lookup and explain why keying on alias alone fails.

**Exercise 2 — Conflict detection.** Two POS mapping rows have aliases `"dt"` and `" DT "`, one targeting `PHONE` and the other targeting `TABLET`. Describe what happens in `buildIndex()` of the Java example and how the data team should resolve it before publishing.

**Exercise 3 — SQL joins.** Out of 100,000 events, 1% are unmapped. Explain the difference between `INNER JOIN` and `LEFT JOIN` when aggregating revenue. Propose metrics to quantify affected row counts and monetary values.

**Exercise 4 — Historical mappings.** The mapping for `ACC` changes starting 2026-01-01. Which mapping should an event occurring on 2025-12-31 but processed on 2026-01-02 use if reports reflect the category at transaction date? State the join condition and versioning approach.

**Exercise 5 — Streaming.** A system handles 10,000 events/second and the lookup table updates several times per day. Discuss snapshot/broadcast state, late-event handling, checkpoint recovery, and avoiding partial updates.

**Exercise 6 — Verification.** A batch has 1,000 rows: 930 mapped, 50 unmapped, and 20 invalid, with total input amount 4,000,000 cents. Write the reconciliation invariants for row counts and total cents across all three statuses. Explain why tracking **unmapped monetary value** matters in addition to unmapped row count.

## 13. Key Takeaways

Normalizing category codes via lookup tables is an **explicit semantic transformation**, not simple string reformatting. A reliable DATA_PROCESSING pipeline must:

1. Normalize aliases identically on both sides prior to lookup.
2. Define full lookup keys and enforce unique mappings.
3. Retain source values, canonical codes, statuses, and versions for traceability.
4. Establish transparent policies for invalid, unmapped, or conflicting codes.
5. Pin mappings per batch or manage history/versions in streaming.
6. Reconcile record counts, aggregated amounts, and operational metrics post-normalization.

When these conditions hold, downstream `groupBy`, `join`, and aggregations operate on consistent canonical codes—preventing lost records, unintended category merges, and unexplainable result drift.

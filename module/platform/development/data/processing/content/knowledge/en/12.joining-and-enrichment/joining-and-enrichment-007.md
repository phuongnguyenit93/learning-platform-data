# Enriching with a Prepared Reference Table

> **Chapter:** Joining and Enrichment  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; examining batch, streaming, and distributed processing, including state, time windows, backpressure, errors, and result verification.

A transaction row contains only `sku = "A-01"`, quantity, and unit price. To report revenue by product category, the pipeline needs to know which category `A-01` belongs to. That information typically resides in a **reference table**: product codes, regions, transaction types, illustrative tax factors, or customer tiers.

The naive but risky approach is querying an external system on every transaction. Under load, response times fluctuate, reference data changes mid-run, and a single network error can stall the entire pipeline. An alternative is **preparing the reference table beforehand**, validating its quality, building a lookup index, and providing processing stages with a stable version within a defined scope.

However, simply loading data into a `Map` does not guarantee a correct join. With duplicate keys, unmatched records, missing effective-time bounds, or multi-versioned sources, enrichment can still silently alter revenue. This lesson focuses on the **contract for preparing, looking up, and applying a reference table** so outputs are accurate, explainable, and reproducible.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the difference between per-row dynamic lookups and lookups against a prepared reference table (*prepared lookup/reference snapshot*).
2. Design a reference table with a schema, unique keys, `null` policies, versioning, provenance, and effective-time intervals.
3. Build a `Map<Key, Value>` index in Java, detect duplicate keys after normalization, and publish an immutable snapshot.
4. Distinguish `inner join` from `left join` and handle unmatched records; recognize row-multiplication risks when a key has multiple reference rows.
5. Combine enrichment with `map`, `filter`, `groupingBy`, and `reducing` in the Java Stream API without losing error records.
6. Select the right reference version for batch, event time, or effective time; avoid arbitrarily applying current data onto history.
7. Design verification, metrics, caching, and error/backpressure handling across batch, streaming, and distributed processing.

## 2. What Is a Reference Table, and What Does "Prepared" Mean?

A reference table supplies values needed to interpret input data. Example:

| SKU in event | Category from reference table | Illustrative tax rate |
| --- | --- | ---: |
| A-01 | BOOK | 0.10 |
| B-02 | FOOD | 0.05 |

If an `A-01` transaction has unit price 20.00 and quantity 2, after lookup the pipeline attaches category `BOOK` and illustrative tax rate `0.10`. It can then compute totals and group by category. These rates **serve solely as technical examples**, not current legal tax rules.

"Preparation" should involve much more than reading a table:

| Activity | What to do | Bugs prevented |
| --- | --- | --- |
| **Identify source** | Choose the authoritative source, record extraction/snapshot time and version | Not knowing which copy is authoritative across multiple sources |
| **Validate schema** | Ensure required keys, attributes, types, and units | Reading wrong columns or silent type shifts |
| **Normalize keys** | Apply explicit rules to both transaction source and reference table | `" a-01 "` failing to match `"A-01"` |
| **Verify uniqueness** | How many rows are permitted per key at a given effective time? | Unintended one-to-many joins multiplying revenue |
| **Validate values** | Valid ranges, `null`, unknown codes, revoked values, effective intervals | Enriching with corrupted data |
| **Select version** | Lock snapshot or prepare effective-time history for event time | Replays producing different results; joining past with new data |
| **Build index** | Use `Map`, sorted index, or suitable structure | Linear scanning of reference table per row |
| **Publish snapshot** | Output cannot mutate while consumers read | Race conditions during mid-run reference updates |
| **Measure coverage** | Track lookup hits, misses, duplicate keys, and error tables | Unmatched data vanishing from aggregations |

A reference table may be small and rarely changing (status codes, categories), or large and frequently updated (customer profiles, exchange rates, product prices). As size and update frequency vary, lookup architectures must adapt; however, **key rules, point-in-time rules, and unmatched handling remain mandatory**.

## 3. Defining Join Keys and Result Cardinality

Suppose transaction data has `sku`, and the reference table has `sku` and `category`. The simplest contract is:

> Each valid `sku` in the selected reference table version matches **exactly one** reference row.

A successful join is then **many transactions → one product** (*many-to-one*). One SKU appears in many transactions, while each transaction receives only one product record.

### 3.1. Why Must Keys Be Normalized on Both Sides?

```text
Transaction: " a-01 "
Reference:   "A-01"

Valid normalization: trim + UPPERCASE(Locale.ROOT)
Transaction -> "A-01"
Reference   -> "A-01"
Result: match
```

If the reference table normalizes keys while transactions do not, `Map.get(" a-01 ")` returns `null`. The reverse likewise misses matches.

Normalization rules must **fit the semantics**. Never turn `"0012"` into `"12"` if leading zeros are part of the SKU/ID. Never strip diacritics, swap Unicode characters, or merge regional codes without an approved alias table.

### 3.2. Composite Keys and Namespaces

When an SKU is unique only within a supplier, the single key `sku` is insufficient. Example:

```java
record ProductKey(String supplierId, String sku) {}
```

Two suppliers with `sku = "A-01"` are still two distinct products. With multi-tenant data, `(tenantId, supplierId, sku)` may be needed. Uniqueness scope must be derived from the business domain, not from observing that IDs rarely collide right now.

### 3.3. Duplicate Keys in the Reference Table

If the reference table has two rows:

| SKU | Category | Rate |
| --- | --- | ---: |
| A-01 | BOOK | 0.10 |
| A-01 | OFFICE | 0.20 |

a standard `left join` can emit **two result rows** for one `A-01` transaction. Summing afterward can double-count amounts.

Under a many-to-one contract, **reject duplicate keys during preparation**, even when both rows carry identical payloads. If the source allows multiple records over time or multiple languages, extend the join key or pick the right effective version; never rely on `Map.put` letting the last-read row silently win.

## 4. Choosing Join Behavior by Business Meaning

| Handling style | Transaction record with matching key | Unmatched record | When to use |
| --- | --- | --- | --- |
| **Inner join** | Retained and enriched with attributes | Absent from join output | Count only data with valid references, while emitting metrics for dropped rows |
| **Left join** | Retained and enriched with attributes | Transaction retained; reference fields absent/marked unmatched | Must preserve transaction set or audit coverage |
| **Lookup + quarantine** | Proceeds downstream | Routed to error stream with reason and raw key | Reference is mandatory before calculating money/tax |
| **Controlled fallback** | Uses reference value | Assigns fallback value **plus inferred/unknown status** | Business accepts estimates or an unclassified bucket |
| **As-of/temporal join** | Picks record effective at event time | Non-matches at that time require dedicated handling | Reference is versioned and effective over time |

**Never equate unmatched with a zero value.** An unfound SKU must not be assigned a `0` tax rate unless the business contract explicitly permits it. The system must distinguish: lookup miss, invalid SKU, unavailable reference, conflicting reference records, and a valid rate equal to 0.

For system-wide gross revenue, a transaction lacking a category might still have a valid sales amount. Yet for tax-inclusive amounts where tax rate must come from the catalog, that transaction cannot enter taxed totals by assuming a tax rate.

## 5. Preparation and Enrichment Flow

```mermaid
flowchart TD
    A["Versioned reference source"] --> B["Validate schema, keys, values"]
    B --> C{"Duplicate key or invalid data?"}
    C -->|Yes| Q["Reject snapshot / reconcile source"]
    C -->|No| D["Normalize and build index"]
    D --> E["Publish immutable snapshot + version"]
    F["Input events"] --> G["Parse, validate, normalize join key"]
    E --> H["Lookup by key + point-in-time rule"]
    G --> H
    H --> I{"Exactly one valid match?"}
    I -->|Yes| J["Enriched event + referenceVersion"]
    I -->|No| K["Unmatched + reason"]
    I -->|Multiple / conflict| L["Conflict + quarantine"]
    J --> M["Filter / group / aggregate"]
    K --> N["Unmatched metric / separate handling"]
    L --> N
    M --> O["Sink + count reconciliation"]
```

Two primary tracks stay separated:

1. **The reference preparation track** runs on a chosen update cadence, evaluates quality, and builds an index shared across many events.
2. **The event processing track** looks up against the prepared version; it never mutates reference contents while handling an event.

Preparing and publishing a snapshot forms an **ownership boundary**. In Java, a `Map` can be populated mutably inside a builder, then converted via `Map.copyOf` before sharing. That makes the map structure unmodifiable; the value objects inside must likewise be immutable or appropriately copied.

## 6. Java 17: Prepare the Lookup Table Once and Enrich Data

This example ingests sales lines with SKU, quantity, unit price, and `eventTime`. The catalog table provides category and an illustrative surcharge rate. Rules:

- SKUs use ASCII `A-Z`, digits, and `-`; trim surrounding whitespace and uppercase. Do not guess aliases.
- After normalization, every SKU in the catalog must be unique; duplicate keys cause preparation to fail.
- `rate` is a number in `[0, 1]`, at most 4 decimal places; never auto-convert `"5%"` into `0.05`.
- Events missing from the catalog route to an `Unmatched` branch with a reason code. They **must not be summed into surcharge-inclusive revenue** when rate is missing.
- The example uses a single snapshot with a fixed `version`, assumed effective for the entire event set. Effective-time history is covered in a later section.
- `grossAmount` is `quantity × unitPrice × (1 + rate)`, rounded to two decimals using `HALF_UP` as an illustrative policy, not a statutory tax rule.

Save the code below in `PreparedReferenceEnrichmentDemo.java` and run with Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class PreparedReferenceEnrichmentDemo {
    record RawCatalog(
        String skuRaw, String categoryRaw, String rateRaw
    ) {}

    record CatalogItem(
        String canonicalSku, String category, BigDecimal rate
    ) {}

    record PreparedCatalog(
        String version, Map<String, CatalogItem> bySku
    ) {
        PreparedCatalog {
            Objects.requireNonNull(version, "version");
            if (version.isBlank()) {
                throw new IllegalArgumentException("Blank version");
            }
            bySku = Map.copyOf(
                Objects.requireNonNull(bySku, "bySku")
            );
        }
    }

    record Sale(
        String id, String skuRaw, int quantity,
        BigDecimal unitPrice, Instant eventTime
    ) {
        Sale {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(skuRaw, "skuRaw");
            Objects.requireNonNull(unitPrice, "unitPrice");
            Objects.requireNonNull(eventTime, "eventTime");
            if (id.isBlank() || skuRaw.isBlank()
                    || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid sale");
            }
        }
    }

    record EnrichedSale(
        Sale original,
        String canonicalSku,
        String category,
        BigDecimal rate,
        BigDecimal grossAmount,
        String catalogVersion
    ) {}

    sealed interface Outcome permits Matched, Unmatched {}

    record Matched(EnrichedSale value) implements Outcome {}

    record Unmatched(
        Sale original, String canonicalSku, String reason
    ) implements Outcome {}

    static String canonicalSku(String raw) {
        Objects.requireNonNull(raw, "SKU");
        String sku = raw.strip().toUpperCase(Locale.ROOT);
        if (!sku.matches("[A-Z0-9][A-Z0-9-]{0,31}")) {
            throw new IllegalArgumentException(
                "Invalid SKU format: " + raw
            );
        }
        return sku;
    }

    static String canonicalCategory(String raw) {
        Objects.requireNonNull(raw, "category");
        String category = raw.strip().toUpperCase(Locale.ROOT);
        if (category.isBlank()) {
            throw new IllegalArgumentException("Blank category");
        }
        return category;
    }

    static BigDecimal parseRate(String raw) {
        Objects.requireNonNull(raw, "rate");
        String rate = raw.strip();
        if (!rate.matches("0(\\.\\d{1,4})?|1(\\.0{1,4})?")) {
            throw new IllegalArgumentException(
                "Rate must be in [0,1]: " + raw
            );
        }
        return new BigDecimal(rate);
    }

    // Call only when preparing the snapshot, never per sale.
    static PreparedCatalog prepare(
        List<RawCatalog> rows, String version
    ) {
        Objects.requireNonNull(rows, "rows");
        Map<String, CatalogItem> mutable = new HashMap<>();

        for (RawCatalog row : rows) {
            Objects.requireNonNull(row, "catalog row");

            String sku = canonicalSku(row.skuRaw());
            CatalogItem item = new CatalogItem(
                sku,
                canonicalCategory(row.categoryRaw()),
                parseRate(row.rateRaw())
            );

            // Even with identical payloads, duplicate keys must be
            // investigated before publishing a many-to-one table.
            if (mutable.putIfAbsent(sku, item) != null) {
                throw new IllegalArgumentException(
                    "Duplicate canonical SKU: " + sku
                );
            }
        }
        return new PreparedCatalog(version, mutable);
    }

    // One input produces exactly one Outcome.
    static Outcome enrich(Sale sale, PreparedCatalog catalog) {
        Objects.requireNonNull(sale, "sale");
        Objects.requireNonNull(catalog, "catalog");

        String sku = canonicalSku(sale.skuRaw());
        CatalogItem item = catalog.bySku().get(sku);

        if (item == null) {
            return new Unmatched(sale, sku, "NO_REFERENCE");
        }

        BigDecimal subtotal = sale.unitPrice()
            .multiply(BigDecimal.valueOf(sale.quantity()));
        BigDecimal gross = subtotal
            .multiply(BigDecimal.ONE.add(item.rate()))
            .setScale(2, RoundingMode.HALF_UP);

        return new Matched(new EnrichedSale(
            sale,
            sku,
            item.category(),
            item.rate(),
            gross,
            catalog.version()
        ));
    }

    public static void main(String[] args) {
        PreparedCatalog catalog = prepare(
            List.of(
                new RawCatalog(" a-01 ", "BOOK", "0.10"),
                new RawCatalog("B-02", "FOOD", "0.05")
            ),
            "catalog-snapshot-v1"
        );

        List<Sale> sales = List.of(
            new Sale("s1", "A-01", 2,
                new BigDecimal("20.00"),
                Instant.parse("2026-11-29T01:01:00Z")),
            new Sale("s2", " b-02 ", 1,
                new BigDecimal("100.00"),
                Instant.parse("2026-11-29T01:02:00Z")),
            new Sale("s3", "C-03", 1,
                new BigDecimal("50.00"),
                Instant.parse("2026-11-29T01:03:00Z")),
            new Sale("s4", " a-01 ", 1,
                new BigDecimal("10.00"),
                Instant.parse("2026-11-29T01:04:00Z"))
        );

        List<Outcome> outcomes = sales.stream()
            .map(sale -> enrich(sale, catalog))
            .toList();

        List<EnrichedSale> matched = outcomes.stream()
            .filter(Matched.class::isInstance)
            .map(Matched.class::cast)
            .map(Matched::value)
            .toList();

        List<Unmatched> unmatched = outcomes.stream()
            .filter(Unmatched.class::isInstance)
            .map(Unmatched.class::cast)
            .toList();

        Map<String, BigDecimal> grossByCategory = Map.copyOf(
            matched.stream()
                .collect(Collectors.toMap(
                    EnrichedSale::category,
                    EnrichedSale::grossAmount,
                    BigDecimal::add
                ))
        );

        if (outcomes.size() != sales.size()
                || matched.size() != 3
                || unmatched.size() != 1
                || !unmatched.get(0).canonicalSku().equals("C-03")
                || !catalog.version().equals(
                    matched.get(0).catalogVersion())
                || grossByCategory.get("BOOK").compareTo(
                    new BigDecimal("55.00")) != 0
                || grossByCategory.get("FOOD").compareTo(
                    new BigDecimal("105.00")) != 0) {
            throw new AssertionError("Wrong enrichment result");
        }

        System.out.println(
            "BOOK gross: " + grossByCategory.get("BOOK")
        );
        System.out.println(
            "FOOD gross: " + grossByCategory.get("FOOD")
        );
        System.out.println(
            "Unmatched: " + unmatched.size()
        );
        System.out.println(
            "Reference version: " + catalog.version()
        );
    }
}
```

Expected output:

```text
BOOK gross: 55.00
FOOD gross: 105.00
Unmatched: 1
Reference version: catalog-snapshot-v1
```

### How Data Flows Through the Example

| Sale | Raw SKU → canonical key | Lookup result | Illustrative amount |
| --- | --- | --- | --- |
| s1 | `A-01 → A-01` | BOOK, rate 0.10 | `2 × 20.00 × 1.10 = 44.00` |
| s2 | `" b-02 " → B-02` | FOOD, rate 0.05 | `1 × 100.00 × 1.05 = 105.00` |
| s3 | `C-03 → C-03` | No key in catalog | `Unmatched("NO_REFERENCE")`; gross not computed |
| s4 | `" a-01 " → A-01` | BOOK, rate 0.10 | `1 × 10.00 × 1.10 = 11.00` |

Thus BOOK gets `44.00 + 11.00 = 55.00` and FOOD gets `105.00`. Transaction s3 remains in `outcomes` to track coverage, never hidden by a `filter`. In the example, s3's pre-surcharge sales revenue can still be reported separately per business rules, yet must not be added directly into **surcharge-inclusive** revenue.

### Key Points in the Java Design

1. `prepare` runs **once on the reference set**: validates, canonicalizes, detects duplicate keys, and returns `PreparedCatalog`.
2. `PreparedCatalog` uses `Map.copyOf`. `CatalogItem` is a `record` holding only immutable values; producers cannot mutate the published data via the map reference.
3. `enrich` is a lookup-based transform. It makes no network calls and mutates neither `Sale` nor `CatalogItem`; the same input and snapshot produce the same `Outcome`.
4. `Matched` and `Unmatched` are distinct at the type level, preventing downstream code from accidentally reading a tax rate off `null`.
5. `EnrichedSale` retains `original` and `catalogVersion` for traceability. When handling personal data, retain raw/source metadata only per privacy and retention policies.
6. `grossByCategory` aggregates only `Matched`. With `toMap`, `BigDecimal::add` explicitly merges multiple rows sharing a category; `Map.copyOf` avoids publishing a mutable map.
7. Checking row count via `outcomes.size() == sales.size()` relies on the contract **one event yields exactly one outcome**. This is not an automatic guarantee for all joins: one-to-many joins can grow rows, and filters can shrink rows.

**Arithmetic note:** the example rounds **per line after multiplying quantity and rate**. If business rules require rounding at invoice total level, summing before rounding can yield a different figure. Contracts must define rounding timing and currency units precisely.

## 7. When a Record Finds No Reference

An unmatched lookup is not always the record's own fault: it can result from an invalid key, an unsynced catalog, a version not covering event time, or a disabled reference record.

A standard policy should classify causes:

| Reason code | Situation | Handling direction |
| --- | --- | --- |
| `INVALID_KEY` | Blank SKU or fails schema | Quarantine source data; do not look up |
| `NO_REFERENCE` | Valid key absent from snapshot | Monitor, retry/backfill when proper reference arrives, or keep unmatched |
| `NOT_EFFECTIVE_AT_EVENT_TIME` | Product exists, but no version effective at event time | Query historical table for right version; never substitute current version |
| `AMBIGUOUS_REFERENCE` | Same key/validity yields conflicting results | Reject snapshot or quarantine conflict |
| `REFERENCE_UNAVAILABLE` | Failed to load snapshot or cache corrupted | Fail-fast/pause jobs requiring authoritative data; fallback only by contract |
| `DISABLED_REFERENCE` | Key exists but is deactivated per policy | Reject/quarantine or record disabled status |

In the sample `enrich`, `canonicalSku` throws on invalid keys and `Unmatched` represents only `NO_REFERENCE`. In production systems, wrap parse/schema errors into a result type or separate side output so one bad record does not always halt an entire job unless fail-fast is intentional.

In particular, **never invent** an `"UNKNOWN"` catalog entry with `rate=0` just to preserve record counts in totals. If the business wants an `UNCLASSIFIED` bucket for uncategorized revenue, publish its unenriched count and value separately alongside the unmatched rate.

### Cardinality Reconciliation for Left Joins

With a many-to-one join where each input record is classified exactly once:

\[
N_{\mathrm{input}} = N_{\mathrm{matched}} + N_{\mathrm{unmatched}}.
\]

If `INVALID` or `QUARANTINED` branches exist, extend the formula cleanly across the boundary:

\[
N_{\mathrm{received}} =
N_{\mathrm{matched}} + N_{\mathrm{unmatched}}
+ N_{\mathrm{invalid}} + N_{\mathrm{other\_explicit}}.
\]

Sets must be mutually exclusive. Counts apply consistently either per **input record delivery** or per **deduplicated eventId** as defined; never mix two counting units.

## 8. Effective-Time Reference Tables: As-Of Join

A product table can change category or rates by date. Suppose:

| SKU | Effective from | Effective to (exclusive) | Category |
| --- | --- | --- | --- |
| A-01 | 2026-01-01T00:00:00Z | 2026-07-01T00:00:00Z | OFFICE |
| A-01 | 2026-07-01T00:00:00Z | open-ended | BOOK |

An `A-01` transaction on 2026-05-15 must receive **OFFICE** if the policy is "use the category effective at event time", even if the batch re-runs after July. Looking up a `Map<String, CatalogItem>` holding only the current record misassigns history.

In an *as-of join*, select the value at the exact point in time:

\[
\mathrm{match}(key,t)=r
\quad \text{when} \quad r.key=key
\ \land\ r.validFrom \le t < r.validTo.
\]

When `validTo` is absent (open-ended validity), check only `validFrom <= t`. **Within the same key, effective intervals must not overlap** unless policy explicitly defines conflict resolution.

### Prepared Index by Key and Effective Timestamp

One Java implementation uses `Map<String, NavigableMap<Instant, VersionedRef>>`. Each SKU maps to a `NavigableMap` keyed by start timestamp. Example lookup logic (placed inside a class importing `java.time.Instant`, `java.util.Map`, `java.util.NavigableMap`, and `java.util.Optional`):

```java
record VersionedRef(
    String sku,
    Instant validFrom,
    Instant validTo, // null if validity has no end timestamp
    String category
) {}

static Optional<VersionedRef> lookupAt(
    Map<String, NavigableMap<Instant, VersionedRef>> index,
    String canonicalSku,
    Instant eventTime
) {
    NavigableMap<Instant, VersionedRef> versions =
        index.get(canonicalSku);

    if (versions == null) {
        return Optional.empty();
    }

    var floor = versions.floorEntry(eventTime);
    if (floor == null) {
        return Optional.empty();
    }

    VersionedRef candidate = floor.getValue();
    if (candidate.validTo() != null
            && !eventTime.isBefore(candidate.validTo())) {
        return Optional.empty();
    }

    return Optional.of(candidate);
}
```

The method above is meaningful **only when preparation has guaranteed** canonical keys, unique `validFrom` timestamps, `validFrom < validTo`, and non-overlapping effective intervals. If a time gap exists, `floorEntry` finds the nearest prior start, and the `validTo` check properly returns empty inside the gap. Never stretch effective intervals to bridge gaps unless the source authorizes it.

In multithreaded deployments, finish building the index, copy/wrap all inner `NavigableMap`s immutably, and **publish the whole snapshot**. Calling `Map.copyOf(index)` only on the outer map does not prevent another thread from mutating an inner `TreeMap`. Use `Collections.unmodifiableNavigableMap` over copied maps before wrapping the outer map, or choose a deeply immutable structure.

### Event Time, Processing Time, and System Time

- **Event time:** when the transaction occurred, determining which reference record was "effective when the transaction took place".
- **Processing time:** when the pipeline currently processes it; retries/backpressure can shift this.
- **System/recorded time:** when the system learned of a reference version, needed when asking "on day X, what **did the system know**?". When reconstructing historical knowledge, a single `validFrom/validTo` axis may not suffice; change history plus recording timestamps (*bitemporal*) are required.

If a reference is retroactively corrected, re-running against current data can produce different outputs even at identical event times. Decide whether the goal is **reproducing old outputs** or **recomputing against corrected sources**; both can be valid provided each carries its own version and rationale.

## 9. Where Should Enrichment Sit in the Pipeline?

A reference ordering:

```mermaid
flowchart LR
    A["Read / Decode"] --> B["Validate + Parse"]
    B --> C["Normalize key"]
    C --> D["Deduplicate / resolve revision"]
    D --> E["Lookup matching reference"]
    E --> F["Derived fields / convert units"]
    F --> G["Filter / Group / Aggregate"]
    G --> H["Sink + coverage metrics"]
    E --> I["Unmatched / invalid / late reference"]
```

Order can vary by requirement, subject to common constraints:

1. **Parse and normalize keys before lookup:** avoid representation-driven mismatches.
2. **Resolve duplicates/revisions before aggregating:** if an event replays, never double-count revenue. Deduplication can precede lookup when the dedup key does not depend on enriched fields.
3. **Enrich before calculations using reference attributes:** you cannot compute rate-inclusive totals before knowing the rate.
4. **Enrich before filtering on derived fields:** a filter like `category == BOOK` needs the category provided by lookup.
5. **Group by category after joining:** pre-grouping by SKU before joining is equivalent only if aggregation and mapping satisfy the contract, have no conflicts, and preserve necessary details.
6. **Track unmatched records at the lookup point:** if a `filter` drops records before error counting, dashboards may show clean totals over matched rows while hiding unclassified data.

### A Reordering That Breaks Results

A transaction has `sku=A-01`, `unitPrice=20.00`, `quantity=2`, and reference category BOOK. Filtering `category == BOOK` before lookup fails because category doesn't exist yet; filtering by guessing category from SKU fails when the catalog changes.

Similarly, joining an SKU against two reference rows and summing afterward counts a transaction twice. Thus **cardinality enforcement** must happen before or during lookup, rather than waiting for an aggregation anomaly to reveal inflated totals.

## 10. Batch: Consistent Snapshots and Reproducibility

In a bounded batch, preparing the reference table **once** is usually simplest:

1. Lock batch scope and valid reference snapshot or version.
2. Validate schema, nulls, unique keys, and effective intervals.
3. Build an immutable index.
4. Run the entire batch against that same snapshot (or pinned as-of history).
5. Store outputs with `batchId`, `referenceVersion`, `ruleVersion`, matched/unmatched/conflict counts, and error decisions.

A `HashMap` lookup averages roughly `O(1)`, so for `N` transactions and `M` reference rows, preparation is typically `O(M)` and lookups `O(N)` on average, using roughly `O(M)` index memory. This describes average hash-lookup behavior, not worst-case guarantees. If the reference table exceeds RAM, use database joins, sort-merge joins, or distributed engines.

### Same Batch, Two Reference Versions

If a job runs its first half against catalog v1, another task swaps in catalog v2, and the second half uses v2, the same SKU can receive two categories in the **same batch**, hindering reconciliation. Pinning an immutable snapshot for the whole batch avoids this. When updates are needed, run a new job/version or publish explicit version-switch rules at consistent boundaries.

### In-RAM Joins vs. Database Joins

An in-memory `Map` fits when the reference table is small, stable in distribution, and needs low latency. SQL/warehouse joins fit when tables are large and already co-located; manage indexes, transaction/snapshot isolation, and key uniqueness. Both approaches must enforce identical join, null, versioning, and cardinality policies.

## 11. Streaming: Reference Updates and Late-Arriving Events

In unbounded streams, two common perspectives exist:

- **Current-snapshot lookup:** events use whichever reference table the operator currently holds at processing time. Fits when business rules intentionally track current policy and accept processing-time dependence.
- **Temporal/as-of lookup:** events use the version effective at event time. Fits historical metrics, time-bounded pricing/tiers at occurrence time, or outputs requiring exact replay semantics.

Never switch between these two solely to boost throughput.

### 11.1. Atomic Publication of New Versions

Instead of mutating the `HashMap` actively read by consumers:

```text
Reference v1 -> validate -> index immutable v1 -> publish
                                  |
                        operator lookup v1
                                  |
Reference v2 -> validate -> index immutable v2 -> switch at boundary
                                  |
                        operator lookup v2
```

Record the switch point. Across multiple partitions, checkpoint barriers, broadcast state, or framework-supported version synchronization may be needed. If partitions switch at different times, identical events can receive differing reference values without version tags to explain why.

### 11.2. Late-Arriving Events and Retroactive Edits

An event with `eventTime=01:03` arriving at `01:10` may need the reference effective at `01:03`. Using the "latest at 01:10" can be wrong, especially if category/rates changed at 01:05.

If references permit retroactive effective-time edits, already-enriched and aggregated records may need updating. Specify clearly:

- Whether to re-run/backfill against the new reference version;
- Whether old outputs are retained for audit or replaced by revised versions;
- Whether sinks receive `upsert` or `retraction/delta`;
- When category changes, subtract the contribution from the old group and add to the new group;
- When same-key versions conflict, quarantine the reference and halt publishing.

### 11.3. State, Caching, TTL, and Backpressure

Caching cuts external lookups, yet an unversioned cache without validity awareness can serve stale values. TTL is a cache lifetime bound, **not** proof of data freshness; simultaneously, cache misses can spike load on the source.

Backpressure lengthens the gap between event time and processing time. A "current" lookup on a delayed or retried event may yield a different category. For historical computation, pin references by event time or persist the version used on initial processing—depending on contract.

With streaming keyed/windowed aggregations, enrichment should emit stable state before `groupBy`. A reference change that alters a grouping key or amount needs a **contribution adjustment**, not a blind re-emit that adds again.

## 12. Distributed: Distributing Reference Tables Without Version Drift

In distributed processing, reference tables follow strategies such as:

| Approach | Characteristics | When suitable / caveats |
| --- | --- | --- |
| **Small broadcast** | Send full snapshot to each worker | Fast local lookups; memory scales with worker count |
| **Partitioned reference** | Split reference by join key | Large reference; requires co-partitioning or event shuffle |
| **Remote lookup/cache** | Query reference from service/DB as needed | Avoids loading full table, introduces network latency and failure modes |
| **Sort-merge or batch join** | Both sources sorted/partitioned by key | Large datasets; requires handling duplicate keys and version accuracy |
| **Temporal/stateful join** | Store versions by key and effective interval | Time-varying data; increases state and complexity |

**Broadcast does not mean** all workers spontaneously switch to the same version instantaneously. Manage v1/v2 rollout timing, snapshot integrity, and version tags on outputs. Differing reference versions on two nodes can yield wrong aggregates even with identical lookup code.

### Many-to-Many Joins Amplify Load and Errors

If one sale matches 3 reference rows sharing a key, inner join can emit 3 outputs. With `N` sales and `mᵢ` matches for each sale, join result count is:

\[
N_{\mathrm{join}}=\sum_{i=1}^{N}m_i.
\]

With SQL-style left join, unmatched sales still emit one row (empty reference), so row count is:

\[
N_{\mathrm{left}}=\sum_{i=1}^{N}\max(1,m_i).
\]

To keep one enriched record per sale, ensure `mᵢ ∈ \{0,1\}` per contract. If a reference table is intentionally one-to-many (e.g., one SKU belonging to multiple marketing tags), treat it as multi-label enrichment rather than applying many-to-one counting formulas.

### Cost and Key Skew

A popular SKU can dominate a partition; per-row remote lookups create hot keys and latency spikes. Snapshots/broadcasts, batch lookups, versioned caches, valid pre-aggregation, or load partitioning can reduce cost. However, pushing aggregation ahead of a join is safe only when operations and keys are semantically equivalent and do not discard records needing error routing or quarantine.

## 13. Common Mistakes and Fixes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| `Map.get` returns `null` for an SKU present in catalog | Both sides format keys differently | Canonicalize both using the same rule version |
| Revenue spikes unexpectedly post-join | Reference has multiple rows per key | Validate uniqueness/cardinality before publishing |
| Re-running old batch gives different categories | Looking up latest reference instead of pinned/as-of | Pin snapshot or use temporal lookup per contract |
| Unmatched count is always 0 because rows vanished | Using inner join/filter before counting misses | Preserve side output and matched/unmatched metrics |
| Sudden spike in "UNKNOWN" SKUs | Snapshot missing keys or blind fallback | Log reasons, alert on coverage, reconcile source |
| Concurrency bug during reload | Mutating a shared map in-place | Build a new immutable snapshot and swap atomically |
| `Map.copyOf` used yet nested data mutates | Value objects/collections still mutable | Deep immutability or defensive copying |
| Using `eventTime` yet reference holds only current row | No effective-time history available | Prepare historical reference or document the limitation |
| `null` replaced by rate 0 | Conflating missing with true zero | Separate unmatched and calculate only with valid rates |
| Wrong rates after reference edit | Unversioned or failing to adjust aggregates | Record catalog version; use corrections/upserts/replays |
| Pipeline crawls due to per-transaction lookups | Frequent DB/network round trips | Pre-index or batch/cache by version; measure throughput |
| `parallelStream` updates a shared `HashMap` | Unsynchronized shared mutable state | Use immutable collectors/Maps and merge per contract |

## 14. Verification and Measurement

Enriched records must carry enough context to trace: which key matched, which reference table/version was used, how derived values were computed, and whether errors occurred.

Metrics to monitor:

| Metric | Meaning and denominator |
| --- | --- |
| `input_count` | Events entering lookup at a defined boundary |
| `matched_count` | Events matching exactly one reference |
| `unmatched_count` | Valid keys lacking a reference |
| `invalid_key_count` | Keys failing schema/parsing |
| `reference_conflict_count` | Keys/versions with unresolvable multiple candidates |
| `enrichment_coverage` | `matched_count / eligible_input_count`, with `eligible` clearly defined |
| `reference_version_distribution` | Result counts per snapshot/version |
| `lookup_latency` | p50/p95/p99 lookup latency, split by local/remote if applicable |
| `reference_age` | Snapshot age or sync lag relative to source |
| `reference_reload_failure` | Failed snapshot preparation/version-switch attempts |
| `corrected_result_count` | Results revised due to reference updates |

**Do not measure match rate alone.** A 99% match rate can still hide a severe issue if the unmatched 1% concentrates in high-value transactions. Track unmatched amounts and counts by region/source/version, while never passing unvalidated values off as enriched results.

### Minimal Test Matrix

| Case | Input / action | Required outcome |
| --- | --- | --- |
| Already canonical SKU | `A-01` | Matches exact `CatalogItem` |
| Case/whitespace differences | `" a-01 "` | Matches `A-01` after normalization |
| SKU absent from table | `C-03` | `Unmatched(NO_REFERENCE)`, never swallowed |
| Schema-invalid SKU | Blank string or forbidden characters | `INVALID_KEY`/exception per policy |
| Two references share canonical SKU | `" a-01 "` and `"A-01"` | Preparation error; snapshot not published |
| Out-of-range reference value | Negative rate, > 1, or malformed | Preparation error, no fallback |
| Valid rate = 0 | `rate=0` | Matches normally; distinct from unmatched |
| Multiple sales share SKU | 3 sales of `A-01` | 3 matched outcomes, zero row multiplication |
| Source map mutated post-prepare | Producer alters initial mutable input | Published snapshot remains unchanged |
| V1 vs. V2 differ | Run same sales under two versions | Each result tags its version, comparable |
| As-of boundary | Event exactly at `validFrom` and `validTo` | Belongs to new version at `validFrom`; excluded from old at `validTo` |
| Overlapping effective intervals | Two records for same key effective simultaneously | Detects invalid snapshot |
| Replay | Same source + snapshot/version + rule | Identical match, amounts, and reasons |
| Late stream arrival | Event 01:03 arrives after 01:05 reference switch | Uses version valid at event time if as-of contract |
| Unexpected one-to-many join | Two reference rows for one key | Never silently doubles revenue |

### Invariants to Assert

For `Outcome` in many-to-one with mutually exclusive branches:

\[
N_{\mathrm{input}}=N_{\mathrm{matched}}+N_{\mathrm{unmatched}}
\]

within the **scope of the Java example** (since invalid sales throw exceptions and there is no third error branch). In production, include explicit error branches to check full conservation.

When computing `grossByCategory` from matched outcomes:

\[
\sum_{\mathrm{category}} \mathrm{gross}
=
\sum_{\mathrm{matched\ sale}} \mathrm{grossAmount},
\]

under the same rounding rule. Post-join sums exceeding policy-matched totals typically signal row multiplication or duplicate events.

With a pinned reference version, lookup results must be independent of input iteration order, `HashMap` traversal order, or worker scheduling. When reference code/data changes, verify **each version** rather than claiming all versions produce identical results.

## 15. Practice Exercises

A delivery-processing system receives `DeliveryEvent` records containing `eventId`, `orderId`, `regionCode`, `carrierId`, `weightKg`, `eventTime`, and `revision`. Two prepared reference tables exist:

- `RegionRef`: `regionCode → regionName, serviceZone`.
- `CarrierRate`: `(carrierId, serviceZone, validFrom, validTo) → feePerKg`.

Events can be retried, arrive late, or revise `regionCode`. `CarrierRate` changes over time and occasionally contains overlapping effective intervals due to manual entry errors.

Requirements:

1. Sketch the pipeline from validate/parse → normalize key → dedup/resolve revision → join RegionRef → as-of join CarrierRate → calculate fee → group/aggregate → sink. State each stage's contract.
2. Define unique keys and validity domains for both tables. Explain why `carrierId` alone cannot look up fees and why overlapping effective intervals must be caught during preparation.
3. Design Java `record`s and an immutable lookup index for `RegionRef`; for `CarrierRate`, propose a structure using composite keys and `NavigableMap`.
4. Handle three cases: missing region, valid region with no rate, and two rates simultaneously effective. Each case needs its own reason, metric, and handling policy.
5. Suppose the old rate is 10.00/kg and the new rate 12.00/kg takes effect at 01:05Z. An event with event time 01:04Z arriving at 01:10Z must use which fee? Explain per as-of policy.
6. A new revision modifies `regionCode`, changing `serviceZone`. Describe how to retract the contribution from the old group and add to the new group without double counting.
7. Estimate index memory for 1 million region/carrier keys and propose alternatives if references exceed RAM; state latency and consistency trade-offs.
8. Write verification tests covering: canonical keys, duplicate references, unmodifiable snapshots, as-of boundaries, late events, replay, error/quarantine routing, and count conservation under many-to-one lookups.

**Completion criteria:** every enriched record must explain **which key matched it, which version was used, at which point in time it was effective, and which rule calculated the amount**; every unmatched record must have an explicit route and gap-free reconciliation.

## Summary

A **prepared reference table** is a governed data component with a contract, not just a pre-loaded `Map`. In DATA_PROCESSING, define keys and uniqueness scopes, normalize both sides, validate values and effective intervals, build immutable indexes, record versions, and expose unmatched/conflict handling explicitly. When multiple events share a key, the reference must uphold matching cardinality so post-join counts never multiply.

In batch, pin snapshots for reproducible outputs; in streaming and distributed systems, manage reference switch timing, event-time lookups, late arrivals, backpressure, and adjustments when enriched attributes change. Downstream filtering, grouping, and aggregation can then rely on traceable, verifiable data.

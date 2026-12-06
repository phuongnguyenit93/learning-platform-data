# Distinguishing Lossy Transformations from Reversible Ones

> **Data Transformation · DATA_PROCESSING** — In a pipeline, data flows through **normalization, filtering, transformation, joining, grouping, and aggregation** before becoming a report. Each operation can alter representation, structure, or information content. Some operations **can recover the input value**, some **can recover it only with supplementary data**, and some **discard information so the original data cannot be inferred from the output alone**. Understanding this distinction helps design Java Collections/Stream API pipelines that are verifiable, replayable, and scalable to batch, streaming, or distributed execution.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **reversibility**, **injectivity** (one-to-one mapping), and the difference between *recovering original data* and *recomputing outputs*.
2. Classify common operations: type casting, string normalization, rounding, filtering, column projection, flattening, deduplication, joining, grouping, sorting, and aggregation.
3. Design data contracts for reversible transformations within a **declared input domain**.
4. Use `BigDecimal` and `long` to convert monetary values to minor units without unintended rounding; recognize when parsing raw strings into canonical values discards original formatting.
5. Write Java 17 pipelines using `List`, `Map`, and the `Stream API`, retaining reconciliation data when steps reduce record counts.
6. Decide when to **retain raw records, lineage, versions, side outputs, or changelogs** for recovery and traceability across batch, streaming, and distributed processing.

## 2. What Does "Reversible" Mean Precisely?

Let a transformation be \(T: X \to Y\). Over a chosen domain, the transformation is **information-reversible** when there exists a reverse function \(R\) such that:

\[
R(T(x)) = x \quad \text{for all } x \in X
\]

In other words, from **the output**, you can reconstruct **the exact specified input**, not merely fabricate some input that happens to yield the same output. A necessary condition is that \(T\) must be **one-to-one (injective)** on domain \(X\): two distinct inputs must never map to the same output.

Example of an exact integer unit conversion:

```text
Input:     250 cents
Transform: cents -> decimal USD value
Output:    2.50 USD
Reverse:   2.50 USD -> 250 cents
```

When both sides obey **the same units, value bounds, and precision**, conversion works in both directions. By contrast, `trim` or `strip` cannot recover `" A "` from `"A"` alone: both `"A"` and `" A "` collapsed into the exact same output value.

### Three Questions Before Claiming Reversibility

- **What is the domain?** `toUpperCase` is its own inverse if inputs are **already restricted to canonical uppercase**, yet irreversible over arbitrary mixed-case strings.
- **What must be recovered?** Recovering **the numeric monetary value** may be possible even when **raw source text formatting**—such as `"0100.50"` versus `"100.50"`—is lost.
- **Are metadata or stored supplemental records available?** Looking up the raw record in another store lets you **retrieve the source**, which does not mean the transformation itself is invertible from its standalone output.

An operation may be reversible on a narrower domain than the general case. For instance, `square(x) = x*x` is not injective over all integers since `-3` and `3` both yield `9`, yet it is invertible when the input domain contains only **non-negative integers** within overflow bounds.

## 3. Classification Table of Common Transformations

| Operation | Example | When Is It Reversible? | Information at Risk of Loss |
|---|---|---|---|
| **Exact representation change** | Cents `long` ↔ fixed-scale `BigDecimal` | Both directions preserve domain, units, and forbid rounding | Value preserved, though raw text formatting may be lost |
| **Column reordering** | `(id, amount) → (amount, id)` | All fields kept with deterministic mapping | None if no fields are dropped |
| **Field renaming** | `customerId → customer_id` | Mapping exists without target name collisions | Original field name unless mapping is stored |
| **String normalization** | `" a1 " → "A1"` | Only if inputs are already canonical or raw strings are kept | Whitespace, letter case, original formatting |
| **Rounding / truncation** | `10.245 → 10.25` | Usually irreversible from output alone | Rounded fractional digits |
| **Time truncation** | `Instant → LocalDate` | No, unless time-of-day/zone data is retained | Hours, minutes, seconds, sub-second precision, time zone |
| **Projection** | `(id, region, amount) → (region, amount)` | Only if dropped field is uniquely determined on a defined domain | `id` and other dropped attributes |
| **Filtering** | Keep only `PAID` | Not from output alone if any records were dropped | Excluded records |
| **Deduplication** | Two records with same `eventId` → one | Not from output alone if duplicate counts/payloads matter | Duplicate count, arrival order, conflicting versions |
| **Flattening** | `Order` with `items` → multiple `Line`s | Needs parent key, order, and empty-collection representation to rebuild | Parent–child links, order, empty parents |
| **Join** | `orders JOIN customers` | Depends on join type, key uniqueness, and retained fields | Unmatched rows, source fields, duplicates from 1-N/N-1 joins |
| **Sorting** | `[B,A] → [A,B]` | Sorted list alone loses prior order; requires original indices | Original order |
| **Grouping / aggregation** | `(day,region) → COUNT,SUM` | Generally no, unless full detail is kept separately | Individual records contributing to each group |
| **One-way hashing** | `id → hash(id)` | Not generally invertible from hash digest | Original value, since multiple inputs can collide |

Distinguish **properties of the mathematical operation** from **how a system executes it**. Filtering loses information whether written with `Stream.filter`, SQL `WHERE`, or an Apache Flink operator. Conversely, exact unit conversion preserves values in Java, SQL, or a distributed stage provided every component shares the same unit/precision contract.

## 4. Data Normalization: Business-Valid, Yet Loses Source Representation

Suppose a source emits these codes:

```text
Raw: " c01 "   "C01"   "c01"
Normalize: strip() + uppercase(Locale.ROOT)
Clean: "C01"   "C01"   "C01"
```

Once three raw strings become one canonical value, no function inspecting `"C01"` alone can tell which input line produced it. This **information loss** is usually **intentional**: the business cares about the canonical customer ID, not extra spaces.

Still, normalization rules must specify:

1. **Type and domain:** identifiers are strings; never auto-convert `"00123"` into integer `123`.
2. **Conversion rules:** `strip`, Unicode normalization, case folding, and explicit `Locale`.
3. **Key collisions:** if two distinct source values normalize to the same key, are they duplicates or two distinct entities accidentally merged?
4. **Lineage:** if disputes or corrections must be investigated, retain raw values or pointers to raw records.
5. **Versioning:** changing normalization rules can alter join keys and deduplication outcomes.

Similarly, `LocalDate` cannot recover discarded time-of-day information. For example, `2026-11-01T00:05:00Z` and `2026-11-01T18:05:00Z` may fall on the same or different business dates depending on time zone, and keeping only the date cannot reconstruct the original `Instant`. Retain **event time** as a timestamp if streaming windows still need minute/second granularity.

### Distinguishing Semantic Recovery from Byte Recovery

```text
Raw text:         "00100.50"
Parsed value:     BigDecimal(100.50)
Cents:            10050
Reformatted text: "100.50"
```

The monetary amount is preserved, yet the leading `"00"` characters are gone. For revenue reporting, that is normally acceptable. When proving **exact source bytes** or verifying payload signatures, you must store raw data—it cannot be rebuilt from `BigDecimal`.

## 5. An Exact Reversible Unit Conversion

For currency with exactly **two decimal places**, define the input domain as **monetary values representable as integer cents in `long`**. Then:

\[
\text{amount} = \frac{\text{minorUnits}}{100}
\]

Java 17 example:

```java
import java.math.BigDecimal;

static BigDecimal fromCents(long cents) {
    return BigDecimal.valueOf(cents, 2);
}

static long toCents(BigDecimal value) {
    return value.movePointRight(2).longValueExact();
}

// Exact input.
long original = 10050L;
BigDecimal amount = fromCents(original); // 100.50
long restored = toCents(amount);         // 10050

if (restored != original) {
    throw new AssertionError("Lost value");
}
```

`longValueExact()` rejects values that do not convert cleanly to an integer `long` after multiplying by 100; e.g., `10.005` cannot be represented as integer cents under this contract. Rejecting it is **better than silent rounding** when precision must be preserved.

Keep in mind:

- This is **numeric value conversion**, not byte-level recovery of `"0100.50"`.
- `BigDecimal.equals` compares scale as well; `100.5` and `100.50` are not `equals` even though they are **numerically equal** under `compareTo`. Reversibility contracts must state whether equality checks **value** or **scale/representation**.
- If a currency does not use two decimal places, or values include tax/fees with finer precision, never blindly assume scale 2.
- `long` has finite bounds; large totals need overflow-checked addition or wider numeric types. Contracts must document both **units** and **range limits**.

### Rounding Is Lossy

```java
BigDecimal a = new BigDecimal("10.241");
BigDecimal b = new BigDecimal("10.244");

BigDecimal ra = a.setScale(2, java.math.RoundingMode.HALF_UP);
BigDecimal rb = b.setScale(2, java.math.RoundingMode.HALF_UP);

// ra = rb = 10.24
```

Two distinct inputs both yield `10.24`. From the output alone, you cannot tell whether it came from `10.241` or `10.244`. For auditability, preserve **pre-rounding values**, rounding rules, and rounding timing; avoid rounding per line before summing when policy requires **exact summation first, rounding once at the end**.

## 6. Filtering and Projection: What Disappears from Output

### 6.1. `filter` Retains a Subset

Given three orders:

```text
O-101: PAID      100
O-102: CANCELLED  50
O-103: PAID      200
```

After `filter(status == PAID)`, output contains `O-101` and `O-103`. `O-102` cannot be inferred from the remaining two records. If reconstructing **the full source set** is needed, you can:

- Persist both the **kept branch** and the **excluded branch** with full records and reason codes.
- Store **original position or sequence** to restore original order if part of the contract.
- Retain the source snapshot with ID, version, and timestamp so it can be re-read.
- Define behavior when records change between reads.

Here, keeping both split branches with full metadata allows rebuilding the source dataset, though `filter` by itself does not become reversible.

### 6.2. Projection Drops Fields

Turning `Order(orderId, customerId, amount)` into `RevenueInput(customerId, amount)` drops `orderId`. If one customer has multiple orders of equal amount, individual orders cannot be identified from output.

Occasionally a dropped field can be **uniquely inferred** from business constraints—such as an immutable one-to-one mapping table included in the contract. Even then, recovery **depends on that external reference**, its uniqueness, and exact version. Never assume arbitrary lookups or joins recover dropped attributes.

### 6.3. Deduplication Also Loses Information

`distinct()` on `Stream<Record>` relies on `equals`/`hashCode`, keeping one representative element per equivalence class. Afterward, you cannot tell whether an original record appeared once, twice, or ten times.

Deduplicating by `eventId` under replays is typically essential to avoid double-counting revenue. However, for auditing, record **delivery counts**, sources, and arrival times, or retain the raw event log. When the same `eventId` arrives with conflicting payloads, define a **conflict policy** rather than silently picking whichever arrived first.

## 7. Flattening, Joining, and Aggregating: When Can You Go Back to Detail?

### 7.1. Flattening Collections

```text
Order O-101: items = [A, B]
Order O-102: items = []
     ↓ flatMap(items)
O-101 / A
O-101 / B
```

No trace of `O-102` remains in the output, so the full parent order list cannot be reconstructed. Moreover, dropping `orderId`, `lineId`, or item positions makes it impossible to tell which order owns `A` and `B` or their order.

Reconstructing the original structure typically requires **preserving parent keys, element order, parent metadata, and separate tracking of empty-collection parents**. Even then, rules are needed for duplicate items and distinguishing `null` from empty collections.

### 7.2. Joins Can Drop or Multiply Data

- **Inner joins** between orders and customers drop unmatched orders. Keeping only the join result loses unmatched records.
- **Left joins** preserve unmatched orders yet do not necessarily reveal the full unmatched reference dataset.
- **One-to-many joins** multiply one row into multiple rows. Summing revenue afterward without controlling reference cardinality inflates totals.
- **Post-join projection** can drop fields or IDs needed to reconstruct both input sets.

A join can be designed to **recover records on the preserved side** if unique keys, required fields, and `null` semantics are maintained. Still, general joins are not inherently reversible.

### 7.3. `groupingBy` and `SUM` Discard Granularity

These two datasets produce **identical revenue totals**:

```text
Set A: [100, 200]
Set B: [150, 150]

SUM(A) = SUM(B) = 300
COUNT(A) = COUNT(B) = 2
```

Even keeping both `SUM` and `COUNT`, `(count=2, sum=300)` cannot identify which input set generated it. Neither `AVG`, `MIN`, `MAX`, nor `COUNT(DISTINCT ...)` recovers source records.

**Aggregated output is new data at a different grain**, such as one row per `(day, region)` rather than one row per transaction. It serves reporting well, yet never replaces event logs or detailed tables for investigations or rule recomputations.

## 8. Java 17 Pipeline Design: Exact Type Conversion, Then Intentional Reduction

The following example demonstrates both categories inside one `DATA_PROCESSING` pipeline:

- **Exact conversion:** `BigDecimal` ↔ `long` cents under a no-rounding contract.
- **Normalize/filter/dedup/join/aggregate:** intentional information reduction or restructuring. The pipeline records counters and error branches so operators know which inputs were excluded from the report.
- **Time data:** keeps `Instant` on events and derives `LocalDate` only for report keys in `Asia/Ho_Chi_Minh`; daily summaries alone cannot recover original timestamps.

Problem: paid revenue by **business date and region**, joined against `customerId → region`. In the sample data, exact duplicate event IDs are counted once; payload conflicts on the same `eventId` halt computation rather than guessing arbitrarily.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ReversibilityDemo {
    record RawRow(String eventId, String orderId, String customerId,
                  String amountText, String statusText, String occurredAtText) {}

    enum Status { PAID, CANCELLED }

    record CleanRow(String eventId, String orderId, String customerId,
                    long amountCents, Status status, Instant occurredAt) {}

    record Enriched(LocalDate day, String region,
                    String eventId, long amountCents) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, long amountCents) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(CleanRow value) implements ParseResult {}
    record Bad(String eventId, String reason) implements ParseResult {}

    static String normalize(String raw) {
        return raw == null ? null : raw.strip().toUpperCase(Locale.ROOT);
    }

    // Exact bidirectional conversion within the long cents domain.
    static BigDecimal fromCents(long cents) {
        return BigDecimal.valueOf(cents, 2);
    }

    static long toCents(BigDecimal amount) {
        return amount.movePointRight(2).longValueExact();
    }

    static ParseResult parse(RawRow raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (eventId == null || eventId.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Bad(eventId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Bad(eventId, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(statusText) && !"CANCELLED".equals(statusText))
            return new Bad(eventId, "INVALID_STATUS");
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Bad(eventId, "MISSING_AMOUNT");
        if (raw.occurredAtText() == null || raw.occurredAtText().isBlank())
            return new Bad(eventId, "MISSING_TIMESTAMP");

        long cents;
        try {
            cents = toCents(new BigDecimal(raw.amountText().strip()));
        } catch (NumberFormatException | ArithmeticException ex) {
            return new Bad(eventId, "INVALID_AMOUNT");
        }
        if (cents <= 0) return new Bad(eventId, "INVALID_AMOUNT");

        try {
            Instant occurredAt = Instant.parse(raw.occurredAtText().strip());
            return new Good(new CleanRow(
                eventId, orderId, customerId, cents,
                Status.valueOf(statusText), occurredAt));
        } catch (DateTimeParseException ex) {
            return new Bad(eventId, "INVALID_TIMESTAMP");
        }
    }

    public static void main(String[] args) {
        List<RawRow> raw = List.of(
            new RawRow(" e01 ", " O-01 ", " c01 ", "100.50", " paid ",
                "2026-11-01T01:05:00Z"),
            new RawRow("E02", "O-02", "C01", "200.25", "PAID",
                "2026-11-01T02:10:00Z"),
            new RawRow("E03", "O-03", "C02", "50.00", "PAID",
                "2026-11-01T03:00:00Z"),
            new RawRow("E04", "O-04", "C01", "80.00", "CANCELLED",
                "2026-11-01T03:10:00Z"),
            new RawRow("E05", "O-05", "C99", "30.00", "PAID",
                "2026-11-01T03:20:00Z"),
            new RawRow("E06", "O-06", "C02", "bad", "PAID",
                "2026-11-01T04:00:00Z"),
            new RawRow("E02", "O-02", "C01", "200.25", "PAID",
                "2026-11-01T02:10:00Z")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        List<CleanRow> valid = new ArrayList<>();
        List<Bad> invalid = new ArrayList<>();
        for (RawRow row : raw) {
            ParseResult outcome = parse(row);
            if (outcome instanceof Good good) {
                valid.add(good.value());
            } else if (outcome instanceof Bad bad) {
                invalid.add(bad);
            }
        }

        // Dedup by eventId: exact duplicates dropped;
        // same ID with differing payload is a conflict—do not guess.
        Map<String, CleanRow> uniqueByEvent = new LinkedHashMap<>();
        int duplicates = 0;
        for (CleanRow row : valid) {
            CleanRow old = uniqueByEvent.putIfAbsent(row.eventId(), row);
            if (old != null) {
                if (!old.equals(row)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID: " + row.eventId());
                }
                duplicates++;
            }
        }

        List<CleanRow> paid = uniqueByEvent.values().stream()
            .filter(row -> row.status() == Status.PAID)
            .toList();

        List<CleanRow> unmatched = paid.stream()
            .filter(row -> !regionByCustomer.containsKey(row.customerId()))
            .toList();

        List<Enriched> enriched = paid.stream()
            .flatMap(row -> Optional.ofNullable(
                    regionByCustomer.get(row.customerId()))
                .map(region -> new Enriched(
                    row.occurredAt().atZone(zone).toLocalDate(),
                    region, row.eventId(), row.amountCents()))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = enriched.stream().collect(
            Collectors.groupingBy(
                row -> new GroupKey(row.day(), row.region()),
                Collectors.reducing(
                    new Totals(0L, 0L),
                    row -> new Totals(1L, row.amountCents()),
                    (a, b) -> new Totals(
                        Math.addExact(a.count(), b.count()),
                        Math.addExact(a.amountCents(), b.amountCents()))
                )
            )
        );

        // Unit conversion is reversible within the valid domain.
        long cents = 10050L;
        if (toCents(fromCents(cents)) != cents) {
            throw new AssertionError("Money round-trip failed");
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d unique=%d duplicates=%d paid=%d unmatched=%d included=%d groups=%d%n",
            raw.size(), valid.size(), invalid.size(), uniqueByEvent.size(),
            duplicates, paid.size(), unmatched.size(),
            enriched.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().count(),
                fromCents(entry.getValue().amountCents()).toPlainString()));

        invalid.forEach(e -> System.out.println(
            "REJECT " + e.eventId() + " " + e.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

Expected output:

```text
raw=7 valid=6 invalid=1 unique=5 duplicates=1 paid=4 unmatched=1 included=3 groups=2
2026-11-01 | Bắc | count=2 | revenue=300.75
2026-11-01 | Nam | count=1 | revenue=50.00
REJECT E06 INVALID_AMOUNT
UNMATCHED E05
```

### 8.1. What Is Preserved vs. Lost?

- **Monetary value preserved in valid domain:** `amountCents=10050` ↔ `BigDecimal("100.50")`; the program verifies `round-trip`. Other values still require domain and overflow checks.
- **Original formatting lost:** `eventId=" e01 "` normalized to `"E01"`; original spacing and lowercase cannot be deduced from `"E01"`.
- **Invalid record excluded:** `E06` does not advance downstream, yet is captured in the error list with a reason code.
- **Duplicate occurrence lost from unique map:** `E02` arrived twice at the source but appears once in `uniqueByEvent`; that map alone forgets there were two deliveries.
- **Out-of-scope order excluded:** `E04` is valid yet `CANCELLED`, so it is absent from `paid`.
- **Unmatched reference record excluded:** `E05` has `C99` without a region, dropped by inner join; `unmatched` logs and retains it.
- **Granularity lost after aggregation:** two North (`Bắc`) transactions (`100.50` and `200.25`) merge into `count=2, revenue=300.75`. Individual transactions cannot be recovered from the summary row.

### 8.2. Reconciliation Is Mandatory When Reducing Information

Accounting identities:

```text
raw = invalid + duplicates + unique
    = 1 + 1 + 5 = 7

unique = notPaid + paid
       = 1 + 4 = 5

paid = unmatched + included
     = 1 + 3 = 4

SUM(report.count) = included = 3

SUM(report.revenue) = 300.75 + 50.00 = 350.75

Valid PAID before join: 100.50 + 200.25 + 50.00 + 30.00 = 380.75
Difference: 380.75 - 350.75 = 30.00 (E05 unmatched customer region)
```

These equations hold for **this example's policy and dataset**: each valid record enters exactly one bucket, each `eventId` counts at most once, and `regionByCustomer` maps each key to one region. With one-to-many joins, multi-group membership, or amendment/cancellation events, define reconciliation accordingly.

## 9. Recovering Source Data vs. Recomputing Results Are Different Tasks

**Recovering original data** means retrieving pre-transformation inputs. **Recomputing reports** means re-running logic over stored source data. Their capabilities differ:

| Mechanism | What Can It Do? | Limitations |
|---|---|---|
| Store full raw records with ID, position, version | Recover inputs for recomputation or source audit | Requires retention, access controls, and data protection |
| Store only normalized tables | Recompute many reports from normalized values | Cannot recover formatting/fields dropped during normalization |
| Store only `SUM/COUNT` | View published aggregates | Cannot recover transaction lists |
| Keep both kept and dropped rows | Reassemble if full content and order are retained | Must manage duplicates, IDs, and branch policies |
| Retain versioned event changelog | Replay to rebuild state | Depends on completeness/retention and event semantics |
| Retain state checkpoints | Restore processing state at a point in time | Not a full copy of all historical events |
| Record `sourceId/runId/contractVersion` lineage | Trace source and rules that produced outputs | IDs alone cannot recreate data if source storage is gone |

If the goal is **recovering exact raw strings**, store raw strings/bytes durably; integrity hashes alone cannot reconstruct payloads. If the goal is **explaining why two runs differed**, metadata on snapshots, schema versions, time zones, processing order, and join rules matters as much as raw rows.

## 10. Deciding How Much Information to Discard in Pipeline Design

Pipelines often reduce data to save network, memory, or query latency. Before dropping any attribute or record, ask:

1. **How will results be used?** Management dashboards, financial reconciliation, temporary views, and ML training have different lineage needs.
2. **Will past results ever need correction?** If an order is refunded or arrives late, can reports accept amendments?
3. **If this field is dropped, can new metrics still be computed?** Dropping `orderId` blocks future `COUNT(DISTINCT orderId)`.
4. **Is rounding happening before exact computation is done?** Keep full precision for additions and allocations.
5. **Are identifiers and ordering sufficient?** When flattening or sorting, know how to rebuild parent–child links or original order if required.
6. **Is raw material kept for recomputation?** Define retention, schema evolution, versioning, and access permissions.
7. **Are record counts explainable after every stage?** Especially across filter, dedup, join, and `flatMap`.
8. **Must outputs remain deterministic across runs?** Avoid picking records arbitrarily by arrival order in distributed runs.

### Two-Tier Design: Detailed Data and Serving Data

A common architecture:

```mermaid
flowchart LR
    A["Source: events / files / DB"] --> B["Raw + metadata<br/>snapshot, ID, version"]
    B --> C["Normalize, validate, dedup"]
    C --> D["Verified detail"]
    C --> E["Errors + reasons"]
    D --> F["Filter + join + group"]
    F --> G["Aggregated report<br/>COUNT, SUM by key"]
    G --> H["Dashboard / API"]
    B -. "recompute when rules change" .-> C
```

Summary `G` discards detail, yet remains **recomputable** from raw/validated detail within retention and versioned rules. This does not mean `SUM` is invertible; the architecture **retains supplemental data** so calculations can be rerun.

When storage must be bounded, set retention based on business and regulatory rules. Never retain sensitive data forever merely "in case we want to reverse it later."

## 11. Batch, Streaming, and Distributed Processing

### 11.1. Batch: Retain Snapshots for Reruns

Batch runs over bounded inputs at a defined point in time. With `sourceSnapshotId` and `contractVersion`, **recomputing** reports is reliable over the exact same input set.

However, if bad records were dropped without storing an error stream or raw source, batch **cannot recover** lost records from summary tables. When rewriting reports, use unique keys and controlled `UPSERT`/overwrite policies so reruns do not duplicate rows.

When files exceed RAM, process in chunks. Associative aggregates like `SUM`/`COUNT` combine safely across chunks if types, group keys, and rounding rules align. Splitting into chunks does not make `SUM` remember discarded detail.

### 11.2. Streaming: Outputs May Be Amended After Publication

In streaming, events can arrive late, duplicated, out of order, or as state updates. When aggregating in 5-minute windows:

- Preserve **event time** before constructing window keys; keeping only `LocalDate` loses the precision required for minute windows.
- **Watermarks** and allowed-lateness policies decide when window outputs publish/update; watermarks do not strictly guarantee no older events remain.
- `SUM/COUNT` state cannot identify all contributing transactions. To retract an amount, keep enough data to know **the exact old value to subtract** or maintain changelogs, transaction IDs, or ledgers.
- Under **at-least-once** sources, duplicates can be replayed. Deduplication needs stable keys, adequate retention, and alignment with read progress.
- Checkpoints restore engine state/offsets; they cannot restore dropped payloads if upstream no longer retains them.

A **retraction** or compensating entry brings totals back into alignment after an update, yet does not make aggregation invertible back to every individual event. In the example, if `200.25` was added and a refund later arrives for that order, the system needs `eventId`/`orderId` and the prior contribution to adjust properly.

### 11.3. Distributed Execution: Same Operations, Consistent Rules on Every Node

Distributed engines partition data, run local transforms, and `shuffle` by key. Keep in mind:

- **Exact conversions:** every node must share currency units, bounds, schemas, and time zones.
- **Associative ops:** per-partition `COUNT` and `SUM` combine safely with exact accumulators and overflow checks; avoid premature per-partition rounding.
- **Deduplication:** the same `eventId` must be handled consistently; scattering one key across uncoordinated partitions risks multi-counting.
- **Joins:** enforce uniqueness and versioning on reference tables, because version skew creates unreconcilable numbers.
- **Fan-out:** `flatMap` and one-to-many joins multiply records, raising network and memory load; monitor pre/post sizes.
- **Backpressure:** when sources outrun sinks, bound in-flight data and monitor lag and state sizes.

Java `parallelStream()` parallelizes within one JVM without providing event logs, checkpoints, commit protocols, or distributed execution. Information-loss and recovery requirements must still be designed at the pipeline level.

## 12. Common Mistakes

- **Assuming type conversion is always reversible:** `String → BigDecimal` drops leading zeros and source formatting.
- **Assuming normalization is lossless:** `trim`, `strip`, or `toUpperCase` collapses multiple raw strings into one value.
- **Using `double` for money and expecting exact decimal recovery:** binary floats distort decimal fractions.
- **Rounding before aggregating:** sums of rounded lines differ from summing exactly then rounding at the end.
- **Using `distinct` to drop records without recording scope or reasons:** loses delivery counts and conflicting payloads.
- **Dropping `orderId` before needing distinct order counts:** row counts and order counts differ.
- **Flattening while dropping parent keys:** loses parent–child links and prevents rebuilding original JSON.
- **Treating `GROUP BY` as reversible compression:** `COUNT`/`SUM` do not retain individual transactions.
- **Treating checkpoints as full data history:** checkpoints serve state recovery, not raw event archiving.
- **Assuming replays can always recompute identically:** depends on source retention, schemas, reference snapshots, and deterministic rules.
- **Ignoring late-arriving data:** published windowed reports may require compensating updates or tracked exclusions.
- **Claiming results should match across differing snapshots:** differences can reflect source or contract changes rather than arithmetic bugs.

## 13. Self-Check Exercises

1. Consider `strip().toUpperCase(Locale.ROOT)` over arbitrary strings. Give two distinct inputs that produce the same output and explain why it is irreversible.
2. Two transaction sets `[100,200]` and `[150,150]` share the same `SUM` and `COUNT`. Specify what additional data is required to verify individual transactions.
3. Why must converting `BigDecimal("10.005")` to integer cents via `longValueExact()` reject the input? What happens if `setScale(2, HALF_UP)` is applied silently?
4. A table stores `orderId` and `amount`; after projection, only `amount` remains. Can `orderId` be recovered if multiple orders share the same amount?
5. An order with `items=[]` disappears after `flatMap`. Propose minimal metadata or side output to reconstruct all orders including empty ones.
6. After an inner join, `paidCount=100` but `joinedCount=96`. What information should you capture to explain the four missing records?
7. A `PAID` event arrives twice in streaming and is counted once. Does the summary report reveal two deliveries occurred? How do you preserve proof?
8. A window already published revenue, then receives a refund event. Why can you not deduce the order to subtract from the window's total revenue alone?
9. If exact raw payloads must be preserved for signature verification, can you store only parsed Java objects and re-serialize them? Why or why not?
10. Classify each stage in `ReversibilityDemo` as **value-preserving**, **lossy**, or **dependent on supplemental data**, and propose reconciliation counters for each step.

**Key takeaway:** A transformation is **reversible** only when its output retains enough information to reconstruct the input **within a defined domain and precision**. Exact unit-conversion `map` steps can satisfy this; normalization, filtering, deduplication, flattening, joining, grouping, and aggregation generally discard information unless metadata or detailed sources are retained. For `DATA_PROCESSING`, design data contracts, precision, lineage, counters, and rerun policies from the start so pipelines stay verifiable across Java Collections/Stream API, batch, streaming, and distributed execution.

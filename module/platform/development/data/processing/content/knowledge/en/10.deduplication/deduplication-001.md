# Defining Two Records as Duplicates by Data or by Business Semantics

> **Deduplication · DATA_PROCESSING** — “Two duplicate records” is a statement **not clear enough** to design a pipeline. **Raw data** duplicates, **post-normalization** duplicates, **redelivered message** duplicates, and **business entity** duplicates are different relationships. Misidentifying the duplicate type can double-count revenue, drop valid transactions, or pick the wrong version of an order. This lesson builds a deduplication contract suited for Java Collections and the Stream API, then connects it to batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **exact literal duplicates**, **duplicates by normalized value**, **duplicates by business key**, **message duplicates**, and **valid updates**.
2. Specify the **comparison domain**, **identifying key**, **time/snapshot scope**, **`null` handling**, **conflicts**, and **selection or quarantine policy**.
3. Understand why `distinct()`, `Set`, `Map.putIfAbsent`, and `Collectors.toMap` produce different results when equality criteria differ.
4. Build a Java 17 pipeline: normalize → validate → deduplicate events → deduplicate business versions → select current version → filter, join, and aggregate.
5. Reconcile record counts before/after each step to know whether dropped records were **true repeats**, **conflicts**, **updates**, or **records failing reporting criteria**.
6. Design idempotency, state, and retention policies suitable for batch, streaming, and distributed processing systems.

## 2. “Duplicate” Is a Relationship That Must Be Defined on the Dataset

Imagine data from an order system:

| Source Row | eventId | orderId | version | amount | Assumed Meaning |
|---:|---|---|---:|---:|---|
| 1 | E01 | O01 | 1 | 100000 | Order state at version 1 |
| 2 | E01 | O01 | 1 | 100000 | **Exact redelivery of event E01** |
| 3 | E02 | `" o01 "` | 1 | 100000.00 | Different event ID, but same business version after normalization |
| 4 | E03 | O01 | 2 | 120000 | **New version** of order O01 |
| 5 | E04 | O02 | 1 | 90000 | First record of version O02/v1 |
| 6 | E05 | O02 | 1 | 95000 | **Conflict**: same version but different amount |

You should not collapse all six rows by `orderId`. Doing so would drop the valid `O01/v2` version and hide the fact that `O02/v1` has conflicting amounts. Meanwhile, simply calling `distinct()` across the whole object may fail to remove row 3, because its `eventId` differs from row 1.

**Deduplication rules are always tied to the business question**:

- Trying to count the **number of messages emitted**? Rows 1 and 2 may still need to be recorded as two deliveries.
- Trying to process each **event** exactly once? Row 2 is a duplicate by `eventId`.
- Trying to store each **order version** once? Row 3 may be a redelivery of `(orderId=O01, version=1)`.
- Trying to compute the **current state of an order**? `O01/v2` is the latest state; `O01/v1` is history, not data to be blindly deleted.
- Trying to investigate bad data? Rows 5 and 6 share the same version key but differ in amount; **they should not be called two identical duplicates**.

In short: **there is no universal concept of duplication for every pipeline**.

## 3. Levels of Comparing Two Records

### 3.1. Byte-Level or Literal Duplicates

Two payloads are literal duplicates if they have the same byte sequence (when speaking of bytes), or the same received character string under a specific comparison convention. For example:

```text
A = {"id":"O01","amount":"100000"}
B = {"id":"O01","amount":"100000"}
C = {"amount":"100000","id":"O01"}
```

`A` and `B` have identical literal strings; `C` has the same key–value pairs but a different JSON property order. Therefore, **byte comparison** may treat `A != C` even though as JSON objects they express the same thing provided the fields carry the same meaning.

Byte-level duplicates are useful when checking literal payload retransmission, file hashes, or signature comparisons. However, they are **insufficient** when sources have harmless differences in whitespace, field order, number formatting, and encoding.

### 3.2. Duplicates Across All Parsed Attributes

After parsing into Java objects, we can compare by data components:

```java
record Payment(String eventId, String orderId,
               BigDecimal amount, String status) {}

Payment a = new Payment("E01", "O01",
    new BigDecimal("100000"), "PAID");
Payment b = new Payment("E01", "O01",
    new BigDecimal("100000"), "PAID");

boolean same = a.equals(b); // true
```

A Java `record` generates `equals/hashCode` based on **all components** of the record. This is convenient, but requires caution:

- If `eventId` differs, `a.equals(b)` returns `false` even for the same business version.
- `BigDecimal.equals` also checks `scale`: `100000.0` and `100000.00` are not necessarily equal under `equals`, even though `compareTo` says they are numerically equal.
- If a record contains `List`, `Map`, or mutable objects, comparison semantics and stability depend on element structure; mutating an object after inserting it into a `HashSet` can break lookup.
- Two records with the same content but different `receivedAt` or transport metadata may not be `equals`; which metadata are compared must be specified by contract.

That means “full-record duplicate” still requires specifying **which fields the record comprises and how types are compared**.

### 3.3. Duplicates After Normalization (*Canonical Equivalence*)

We can normalize permitted fields, for example:

```text
orderId: " o01 "   → "O01"
status:  " paid "  → "PAID"
amount:  "100000.00" → BigDecimal with numeric value 100000
```

After normalization, two records with different source strings may share the same business value. This may be desirable, but the exact rules must be published:

- Are IDs case-sensitive in the source system?
- Could `trim`/`strip` accidentally merge distinct IDs?
- Are currency and value units consistent? `100 USD` **does not duplicate the monetary value** of `100 VND`.
- Are timestamps converted to `Instant` at the same precision?
- Are `null`, absent fields, and empty strings treated as equivalent?
- Are two records with numerically equal `amount` values but different representations accepted?

The normalization contract is **part of the deduplication contract**. When the normalization algorithm changes, duplicate outcomes can change, so rules should be versioned.

### 3.4. Duplicates by Business Key

Businesses typically define a **business key**:

| Data Type | Suggested Key | Uniqueness Scope to Publish |
|---|---|---|
| Current order entity | `(sourceSystem, orderId)` | One current state per order within the source |
| Order version | `(sourceSystem, orderId, version)` | One accepted payload per version |
| Event message | `(sourceSystem, eventId)` | One logical event that may be delivered multiple times |
| Line item | `(orderId, lineId)` | `lineId` may be unique only within each order |
| Accounting transaction | `(ledgerId, transactionId)` | Two entries with different IDs may both be valid even with the same amount |
| Aggregate report | `(snapshotId, businessDate, region)` | One group per snapshot and reporting key |

These are **examples**, not mandatory keys for every product. If orders can share `orderId` across two sources, a key with only `orderId` is insufficient; if a source lacks `version`, a dedicated mechanism must be designed to determine updates.

### 3.5. Near Similarity Is Not Automatically a Duplicate

Two similar person names, addresses, or titles may belong to the same entity, or they may simply be **two distinct entities**. `Levenshtein distance`, token similarity, or fuzzy matching algorithms produce a similarity score, **not definitive proof** to delete a record.

If using near-duplication for *entity resolution*, you need thresholds, manual review workflows, handling for ambiguous pairs, and provenance for the decision. For money or orders, automatically merging solely because amount/date match is especially dangerous: two customers can easily buy the same product at the same price.

## 4. Distinguishing Redeliveries, Updates, and Conflicts

A classifier can use two ID levels: **`eventId`** for the message, then **`(orderId,version)`** for business state.

```mermaid
flowchart TB
    R["Record received from source"] --> N["Parse + normalize + validate"]
    N --> E{"eventId seen?"}
    E -->|"Yes, same content"| ED["Record redelivery"]
    E -->|"Yes, different content"| EC["eventId conflict: block/quarantine"]
    E -->|"No"| B{"Key (orderId, version) seen?"}
    B -->|"No"| A["Accept version"]
    B -->|"Yes, same business payload"| BD["Record business redelivery"]
    B -->|"Yes, different payload"| BC["Quarantine conflicting version"]
    A --> L["Determine current version per order"]
    L --> F["Filter → join → group → aggregate"]
```

| Scenario | Comparison | Illustrative Action |
|---|---|---|
| Same `eventId`, identical content | Event duplicate | Process business effect once, increment redelivery counter |
| Same `eventId`, different content | Conflicting ID | Halt publishing or quarantine for investigation |
| Different `eventId`, same `(orderId,version)` and same business content | Business version duplicate | Keep one version, record redelivery |
| Different `eventId`, same `(orderId,version)` but different content | Conflicting version | **Do not pick arbitrarily**; quarantine/hold for resolution |
| Same `orderId`, different `version` and valid progression | **Update**, not duplicate | Keep history; select current state by version |
| Different `orderId`, same amount/date/customer | Two potentially valid orders | Do not merge solely due to identical content |
| Same `orderId`, has `PAID` then `REFUNDED` | Business state change | Compute state/ledger per contract, do not blindly `distinct` |

**The rule for picking a record on conflict is a business decision.** “First wins” is easy to write with `putIfAbsent` but depends on read order; “last wins” is even riskier if events arrive out of order. “Highest version wins” is only valid when version is meaningful, monotonic, and reliably issued; **two different payloads for the same version** remain an error to resolve.

## 5. Define the Uniqueness Scope Before Using `distinct`

Within **what scope** is a key considered unique?

- **Within a single data page:** duplicates across two pages may go undetected.
- **Within a single batch (`runId`):** replays in a later batch may still be counted again.
- **Within a defined snapshot:** suitable for point-in-time reporting batches, but different from multi-version history.
- **Within an event-time interval:** must state how late an event can arrive and still be deduplicated.
- **Across the full entity lifecycle:** requires long-term key storage or a table/upsert with constraints.
- **Within each partition:** insufficient if the same business key can appear in multiple partitions.

For example, an in-memory `Set<String> seenEventIds` only knows IDs **from the current run**. It cannot recognize redeliveries after a process restart unless state is restored.

It is also necessary to distinguish **key uniqueness** from **value equality**. Two ledger entries with different `transactionId` values having the same amount and date are not necessarily duplicates. Conversely, an event with a duplicate ID whose amount changes must be reported as a conflict, not silently merged.

## 6. Java Tools and Their Limitations

### 6.1. `Stream.distinct()`

`distinct()` removes elements equal under `Object.equals`/`hashCode`. With immutable records, it is useful for eliminating **full-value duplicates**:

```java
record Item(String sku, int quantity) {}

List<Item> items = List.of(
    new Item("PEN", 2),
    new Item("PEN", 2),
    new Item("PEN", 3)
);

List<Item> unique = items.stream().distinct().toList();
// [Item("PEN",2), Item("PEN",3)]
```

However, `distinct()` **does not accept a parameter like “compare only orderId”** and does not automatically detect version conflicts. Doing `map(Order::orderId).distinct()` leaves only **the IDs**, losing the records and version information.

`distinct()` must store seen keys during traversal; with very large sources or many unique keys, state can consume substantial memory. On an ordered stream, semantics keep the first element by encounter order; however, a “first” policy still must be evaluated if data arrival or partition order can change.

### 6.2. `Set`/`Map` by Key

`Set<Key>` checks whether a key has appeared; `Map<Key,Record>` both records the key and holds a representative record. For example:

```java
record BusinessKey(String orderId, int version) {}

Map<BusinessKey, Order> byVersion = new HashMap<>();
Order previous = byVersion.putIfAbsent(
    new BusinessKey(order.orderId(), order.version()),
    order
);

if (previous != null) {
    // Not enough information to simply skip:
    // compare payloads; if different, handle the conflict.
}
```

**Do not confuse** `putIfAbsent` with “business-correct deduplication.” It merely performs a map operation; the rules for choosing which record to keep, handling updates, and alerting on conflicts must be designed by you.

### 6.3. `Collectors.toMap` and Merge Functions

`Collectors.toMap(keyMapper, valueMapper)` throws an error when encountering a **duplicate key** unless a merge rule is provided. This can be a useful measure to detect source data that violates uniqueness expectations. If using a merge function:

```java
Map<String, Order> byOrder = orders.stream().collect(
    Collectors.toMap(
        Order::orderId,
        Function.identity(),
        (first, next) -> first
    )
);
```

Then the policy is **keep the first encountered record**. With parallel streams, unordered sources, or changing data, this can easily become unsuitable for business semantics. Furthermore, it **does not report** when two records share the same key but have different amounts.

If a deterministic policy such as `max(version)` is needed, you must ensure the merge rule is associative, handles ties, and does not lose conflicting records. For auditing requirements, quarantining and counting conflicting keys is usually clearer than silently picking one value.

### 6.4. A Check Function Should Not Have Side Effects

Do not turn `filter` into a place that calls an API or updates a database per record to ask “have I seen this ID?”. Per-element I/O makes pipelines slow, hard to retry, and prone to inconsistency.

A more testable design is:

1. An adapter reads input data and snapshots the needed reference keys.
2. Normalization/validation functions produce typed values and error codes.
3. The deduplicator applies keys and explicit conflict policies.
4. Only then filter, join, and aggregate.
5. An adapter writes outputs along with idempotency state and reconciliation metrics.

In streaming, the processor may need to access an engine-managed state store instead of building a full `Map` in RAM, while keeping comparison and conflict logic in independently testable functions.

## 7. Java 17 Example: Two-Level Deduplication Without Swallowing Conflicts

This example builds a report of **current revenue of orders in `PAID` status by region**. Two duplicate types are identified separately:

1. **Event duplicate**: same `eventId` and same normalized content.
2. **Business version duplicate**: different `eventId` but same `(orderId, version)` and equivalent business content.

If two records share `(orderId,version)` with different content, the example chooses to **quarantine the entire conflicting version**, keeping neither for revenue aggregation. Note: in a real financial model, quarantining a version may require **blocking official report publication** until resolved, rather than publishing partial results; in this lesson we display the remaining results **solely to verify the data path**.

### 7.1. Sample Data and Contract

The source has **9 deliveries**:

| Row | eventId | orderId | version | customerId | status | amount (VND) | Expected |
|---:|---|---|---:|---|---|---:|---|
| 1 | E01 | O01 | 1 | C01 | PAID | 100000 | Valid version |
| 2 | E01 | O01 | 1 | C01 | PAID | 100000 | Redelivery of `E01` |
| 3 | E02 | `" o01 "` | 1 | C01 | PAID | 100000.00 | Business duplicate of version 1 after normalization |
| 4 | E03 | O01 | 2 | C01 | PAID | 120000 | **Valid update** |
| 5 | E04 | O02 | 1 | C02 | PAID | 90000 | Same version as row 6 |
| 6 | E05 | O02 | 1 | C02 | PAID | 95000 | **Conflict**, quarantine both rows 5/6 |
| 7 | E06 | O03 | 1 | C01 | CANCELLED | 50000 | Valid but excluded from revenue |
| 8 | E07 | O04 | 1 | C99 | PAID | 70000 | Missing region info on join |
| 9 | E08 | O05 | 1 | C02 | PAID | 80000 | Valid |

Customer reference table: `C01 → Bắc`, `C02 → Nam`; `C99` is absent. Rules:

- `eventId` is unique within a single source; the same ID with a different payload must raise a critical error.
- Normalize IDs/status with `strip()` and `Locale.ROOT`; compare `amount` by **numeric value**, not decimal formatting.
- One business version is `(orderId,version)`; since the example has only **one source**, `sourceSystem` does not need to be added to the key.
- The current version is the highest version **among valid, non-conflicting versions**. If business rules require zero conflicts before publication, the report must block at the output boundary.
- Count only current `PAID` orders; inner join with customers having unique keys; unmatched orders are recorded separately.
- No refund events or complex multi-step states; `version` represents the full state of each order, not incremental ledger entries.

### 7.2. Java 17 Program

```java
import java.math.BigDecimal;
import java.util.*;
import java.util.stream.Collectors;

public class DeduplicationDemo {
    record RawEvent(
        String eventId, String orderId, int version,
        String customerId, String status, BigDecimal amount
    ) {}

    record Event(
        String eventId, String orderId, int version,
        String customerId, String status, BigDecimal amount
    ) {}

    record BusinessKey(String orderId, int version) {}
    record Sale(String region, BigDecimal amount) {}
    record Totals(long count, BigDecimal revenue) {}

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    // Demo: a record violating the contract is an input error.
    static Event validateAndNormalize(RawEvent raw) {
        Objects.requireNonNull(raw, "raw");
        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.status());

        if (eventId == null || eventId.isBlank()
                || orderId == null || orderId.isBlank()
                || customerId == null || customerId.isBlank()
                || raw.version() < 1
                || !("PAID".equals(status) || "CANCELLED".equals(status))
                || raw.amount() == null
                || raw.amount().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_EVENT");
        }

        // Collapse notations like 100000 and 100000.00 to the same numeric representation.
        return new Event(
            eventId, orderId, raw.version(), customerId,
            status, raw.amount().stripTrailingZeros());
    }

    static BusinessKey keyOf(Event event) {
        return new BusinessKey(event.orderId(), event.version());
    }

    static boolean sameBusinessPayload(Event a, Event b) {
        return a.orderId().equals(b.orderId())
            && a.version() == b.version()
            && a.customerId().equals(b.customerId())
            && a.status().equals(b.status())
            && a.amount().compareTo(b.amount()) == 0;
    }

    static RawEvent row(
        String eventId, String orderId, int version,
        String customerId, String status, String amount
    ) {
        return new RawEvent(
            eventId, orderId, version, customerId,
            status, new BigDecimal(amount));
    }

    public static void main(String[] args) {
        List<RawEvent> raw = List.of(
            row("E01", "O01", 1, "C01", "PAID", "100000"),
            row("E01", "O01", 1, "C01", "PAID", "100000"),
            row("E02", " o01 ", 1, "C01", " paid ", "100000.00"),
            row("E03", "O01", 2, "C01", "PAID", "120000"),
            row("E04", "O02", 1, "C02", "PAID", "90000"),
            row("E05", "O02", 1, "C02", "PAID", "95000"),
            row("E06", "O03", 1, "C01", "CANCELLED", "50000"),
            row("E07", "O04", 1, "C99", "PAID", "70000"),
            row("E08", "O05", 1, "C02", "PAID", "80000")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // Level 1: deduplication by eventId.
        Map<String, Event> byEvent = new LinkedHashMap<>();
        int eventDuplicates = 0;
        for (RawEvent input : raw) {
            Event event = validateAndNormalize(input);
            Event previous = byEvent.putIfAbsent(event.eventId(), event);
            if (previous == null) continue;
            if (!previous.equals(event)) {
                throw new IllegalStateException(
                    "CONFLICTING_EVENT_ID: " + event.eventId());
            }
            eventDuplicates++;
        }

        // Level 2: deduplication by business version key.
        // When two payloads for the same version conflict, drop both.
        Map<BusinessKey, Event> byVersion = new LinkedHashMap<>();
        Set<BusinessKey> conflictingKeys = new LinkedHashSet<>();
        int businessDuplicates = 0;

        for (Event event : byEvent.values()) {
            BusinessKey key = keyOf(event);
            if (conflictingKeys.contains(key)) continue;

            Event previous = byVersion.putIfAbsent(key, event);
            if (previous == null) continue;

            if (sameBusinessPayload(previous, event)) {
                businessDuplicates++;
            } else {
                conflictingKeys.add(key);
                byVersion.remove(key);
            }
        }

        // Select the highest version among remaining valid versions.
        Map<String, Event> currentByOrder = new HashMap<>();
        for (Event event : byVersion.values()) {
            currentByOrder.merge(
                event.orderId(), event,
                (old, candidate) -> candidate.version() > old.version()
                    ? candidate : old
            );
        }

        List<Event> paid = currentByOrder.values().stream()
            .filter(e -> "PAID".equals(e.status()))
            .toList();

        List<Event> unmatched = paid.stream()
            .filter(e -> !regionByCustomer.containsKey(e.customerId()))
            .toList();

        List<Sale> matched = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regionByCustomer.get(e.customerId()))
                .map(region -> new Sale(region, e.amount()))
                .stream())
            .toList();

        Map<String, Totals> totals = matched.stream().collect(
            Collectors.groupingBy(
                Sale::region,
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    sale -> new Totals(1L, sale.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d uniqueEvents=%d eventDuplicates=%d " +
            "businessDuplicates=%d conflictingKeys=%d " +
            "acceptedVersions=%d currentOrders=%d paid=%d " +
            "matched=%d unmatched=%d groups=%d%n",
            raw.size(), byEvent.size(), eventDuplicates,
            businessDuplicates, conflictingKeys.size(),
            byVersion.size(), currentByOrder.size(),
            paid.size(), matched.size(), unmatched.size(), totals.size()
        );

        totals.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                "%s | orders=%d | revenue=%s%n",
                entry.getKey(),
                entry.getValue().count(),
                entry.getValue().revenue().toPlainString()
            ));

        conflictingKeys.forEach(key -> System.out.printf(
            "CONFLICT orderId=%s version=%d%n",
            key.orderId(), key.version()
        ));

        unmatched.forEach(event -> System.out.println(
            "UNMATCHED " + event.orderId()));
    }
}
```

### 7.3. Expected Output and Interpretation

```text
raw=9 uniqueEvents=8 eventDuplicates=1 businessDuplicates=1 conflictingKeys=1 acceptedVersions=5 currentOrders=4 paid=3 matched=2 unmatched=1 groups=2
Bắc | orders=1 | revenue=120000
Nam | orders=1 | revenue=80000
CONFLICT orderId=O02 version=1
UNMATCHED O04
```

**Step-by-step explanation:**

1. **9 deliveries** from the source.
2. `E01` appears twice identically → `eventDuplicates=1`; leaving **8 logical events with distinct eventIds**.
3. `E02` has a new eventId, but is a business duplicate of `O01/v1` after normalization → `businessDuplicates=1`.
4. `O02/v1` has two payloads with amounts `90000` and `95000` → **one conflicting key**; both records at this version are excluded from the accepted set.
5. `byVersion` keeps **5 valid versions**: `O01/v1`, `O01/v2`, `O03/v1`, `O04/v1`, `O05/v1`.
6. Selecting current state leaves **4 orders**; `O01/v2` supersedes `O01/v1`. This is an **update**, not a duplicate delivery.
7. There are **3 current PAID orders**: `O01`, `O04`, `O05`; `O03` is `CANCELLED`.
8. `O04` cannot find `C99`, so it is excluded from the regional report; **2 orders** are aggregated: `O01=120000` to Bắc, `O05=80000` to Nam.

The report in this example is treated as a **trial report marked incomplete** because `O02` was quarantined due to conflict. For official financial figures, the output layer must halt publication or mark status `BLOCKED` until `O02/v1` and unmatched `O04` are handled per policy.

### 7.4. Reconciling Without Confusing “Duplicate” With “Filtered Out”

Thanks to the clear processing order, we can reconcile:

```text
raw_count = event_duplicate_count + unique_event_count
          = 1 + 8 = 9

unique_event_count
  = business_duplicate_count
  + records_in_conflicting_business_key
  + accepted_version_count
  = 1 + 2 + 5 = 8

accepted_version_count
  = superseded_valid_version_count + current_order_count
  = 1 + 4 = 5

current_order_count = business_filtered_count + paid_count
                    = 1 + 3 = 4

paid_count = unmatched_count + matched_count
           = 1 + 2 = 3

SUM(report.orderCount) = matched_count = 2
SUM(report.revenue) = 120000 + 80000 = 200000 VND

SUM(current_paid_amount_before_join) = 120000 + 70000 + 80000
                                     = 270000 VND
270000 - 200000 = 70000 VND (O04 missing reference)
```

These identities are not universal formulas for every pipeline: if records have multiple errors, one-to-many joins, or offsetting entries, the reconciliation branches must be redesigned. What matters is that **every reduction in row count has a reason**, and valid update events are never counted as “duplicates to delete.”

### 7.5. Limitations of the Java Example

- All inputs already have valid types; `validateAndNormalize` throws an exception on invalid records. Production systems usually route them into a **quarantine stream** with error codes and source positions rather than failing the whole batch.
- The sample uses an in-memory `Map` in a single JVM and single run; it does not address state, checkpoints, concurrent consumers, or replay after restart.
- When detecting a business key conflict, the code stores the **conflicting key**, not the full payloads of both records. Auditing systems must store them securely for traceability and reprocessing.
- `RawEvent` represents a **versioned state snapshot**. If the source is a **ledger** or incremental/decremental transaction stream, do not use “pick highest version” instead of summing entries.
- Same-`eventId` comparison uses `Event.equals` after normalization; if a source treats two literally different payloads as an error even when business-equivalent, the comparison contract for this step must change.
- `BigDecimal.stripTrailingZeros()` in the example helps compare values under the same representation, not recover the original source number formatting.

## 8. Choosing Keys and Policies Must Not Break Join, Group, and Aggregate Contracts

Deduplication is part of the **data processing workflow**, not a step that can be inserted at random:

```text
raw input
  → parse/normalize/validate
  → identify eventId duplicates
  → check duplicates/conflicts by business key
  → select snapshot or current record
  → filter status, date range
  → join reference data
  → group, aggregate
  → reconcile and write output
```

Certain ordering mistakes can alter results:

- **Deduplicating before normalization:** `" o01 "` and `"O01"` are not recognized as the same key.
- **Grouping before deduplication:** repeated `E01` messages inflate revenue.
- **Using only whole-record `distinct()`:** `E02` is not removed despite sharing order version `O01/v1`.
- **Deduplicating by `orderId` before selecting version:** drops `O01/v2` and retains the stale state.
- **Joining with a customer table that has duplicate keys:** revenue can be multiplied even when input deduplication was correct.
- **Deduplicating after dropping `eventId`/`version`:** lacks information to distinguish redeliveries from updates.
- **Taking the latest `receivedAt` instead of version:** network order does not always match business order; a late event can overwrite newer state with older state.

For reports grouped by `(day,region)`, ensure `day` comes from a timestamp field with explicit timezone rules rather than implicitly inferring from processing time. If the same order has multiple versions across days, the contract must also specify whether to report **current state**, **orders originated in the period**, or **actual transaction flow**.

## 9. Batch: Duplicates Within a Batch, Across Batches, and on Rerun

Batch processing operates on a finite set, typically identified by `runId` or snapshot. Key questions:

1. Is the deduplication unit a **file row**, **event**, **entity version**, or **current entity**?
2. Can different pages/files of the same batch contain the same ID? If so, comparison must span **the entire required uniqueness scope**, not just each chunk.
3. Can we reread the **same snapshot** using the **same contract version**?
4. Can duplicates from a **previous batch** arrive again? If so, where is cross-batch dedup state stored?
5. When a job fails after writing partial outputs, will rerunning duplicate target data?

For example, with a 100 GB file, you do not need to load every record into a `List` just to deduplicate. You can use database processing, external sort, key-based partitioning, or a durable state store. However, **key partitioning** must route records with the same business key together for comparison; arbitrarily splitting a file into chunks and deduplicating independently can still miss duplicates across chunks.

**Idempotent sink** is a separate contract: using an output key like `(snapshotId, businessDate, region)` with controlled `UPSERT`/overwrite, rather than inserting a new row on every retry. Good source deduplication is not enough if writing the report itself can repeat.

## 10. Streaming: Duplicate Keys, Time Windows, and State

For an event stream, there is no default “finished reading the entire source” point. The system must retain evidence of seen IDs or versions across many updates. This introduces additional requirements:

### 10.1. `eventId`, Offset, and Business Key Are Not the Same

An **offset** is typically a message position within a log partition; it helps resume reading but is not necessarily a business ID. The exact same event can be published **twice at two different offsets**. Therefore:

- `(topic, partition, offset)` identifies a record's position in a specific log.
- `eventId` identifies a logical event if the producer guarantees uniqueness.
- `(orderId,version)` identifies a business version when the contract declares it so.

Do not use offset by default as a substitute for a business key or `eventId`.

### 10.2. Late Data and Deduplication Horizon

An event occurs at `09:59` but reaches the consumer after `10:07`. If deduplication relies on **event-time windows**, you must decide:

- Which window does the event belong to, and until when is it accepted?
- Once window state is cleaned up, can an old replay still arrive?
- Do watermarks and *allowed lateness* policies permit updating already-published results?
- If an ID was seen previously but retention has expired, how does the system handle it?

**TTL** bounds state size, but does not guarantee eternal deduplication. A duplicate arriving after TTL may be treated as a new event. TTL design must reflect **source latency, replay window, SLAs, and business impact**. For identifiers that must remain unique for life, a durable key table or a sink with a unique constraint may be required, depending on architecture.

### 10.3. Updates/Cancellations and What “No Double Counting” Means

If the system receives `OrderPaid` then `OrderRefunded`, those are **two distinct events**, not a redelivery. A revenue report may need negative entries or a **retraction** for the previously added value. Simply calling `distinct(orderId)` would lose valid refund events.

Similarly, when two versions `O01/v1` and `O01/v2` arrive and you want to report **current state**, the system must update to the new value and remove the effect of the old one. If reporting on an **event transaction stream**, the logic can be completely different. The deduplication policy must align with the **data model: state snapshot vs. event ledger**.

### 10.4. Checkpoints, Replay, and Exactly-Once

When a consumer processes a record and crashes before saving progress, the event may be read again. In an **at-least-once** model, this is normal.

- **Checkpoint/state recovery** restores progress and state within the engine's capabilities.
- **Idempotency key** enables reapplying the same write effect without duplicating results.
- **Exactly-once** is guaranteed only within a specific combination of source, state, sink, and configuration; it does not automatically ensure every external API is called only once.
- If a job writes to a database and emits messages to another system, an appropriate transaction, outbox, or reconciliation strategy is needed; in-memory dedup is not enough.

Streaming engines can support durable state, but you must verify how state is partitioned, recovered, and retained in the specific product used.

## 11. Distributed Processing: Duplicates Across Machine Boundaries

With millions of events, work is often split across multiple workers. Duplicates can be missed if the same key lands on two different workers without coordination.

```mermaid
flowchart LR
    E["Events from multiple partitions"] --> K["Extract business/event key"]
    K --> P["Partition/shuffle by key"]
    P --> W1["Worker A: state for key group 1"]
    P --> W2["Worker B: state for key group 2"]
    W1 --> R["Result set + reconciliation metrics"]
    W2 --> R
```

Key requirements:

- **Route the same key to the same checking point** or use a unique-constraint store with appropriate consistency.
- **Same normalization algorithm and contract version** across all workers.
- **Deterministic conflict handling**; do not use network arrival order as the arbiter when two payloads differ.
- **State management** by key and retention; monitor key count, memory usage, checkpoints, and disk spill.
- **Measure skew**: a hot key can overload an individual worker; apply distribution strategies or redesign the computation.
- **Backpressure/load shedding** when source rate exceeds validation, state storage, or sink write capacity; monitor consumer lag and retries.

In Java, `parallelStream()` only creates parallel execution within a single JVM; it does not provide distributed state, cluster-wide key checking, or node-failure recovery. For deduplication using a shared `HashSet`, mutating from multiple lambdas can introduce race conditions. Use proper collectors/combiners or an engine/state store with the required synchronization.

## 12. Deduplication Metrics and Verification Checks

A minimal metric set should clearly separate **invalid records**, **duplicates**, **conflicts**, **superseded versions**, **valid records filtered by business rules**, and **records missing reference data**.

| Metric | Description | Example Value |
|---|---|---:|
| `raw_count` | Number of record deliveries | 9 |
| `invalid_count` | Rows failing validation | 0 |
| `event_duplicate_count` | Redeliveries with same `eventId` and same normalized payload | 1 |
| `unique_event_count` | Number of logical events with distinct `eventId` | 8 |
| `business_duplicate_count` | Events with different IDs matching `(orderId,version)` and payload | 1 |
| `conflicting_business_key_count` | Number of version keys with conflicting payloads | 1 |
| `records_in_conflict_count` | Number of quarantined events belonging to conflicting keys | 2 |
| `accepted_version_count` | Valid versions after dedup | 5 |
| `superseded_version_count` | Historical versions replaced by higher ones in current snapshot | 1 |
| `current_order_count` | Orders with valid current state in the example model | 4 |
| `business_filtered_count` | Current orders that are not `PAID` | 1 |
| `unmatched_reference_count` | `PAID` orders missing a region | 1 |
| `included_order_count` | Orders counted in report revenue | 2 |
| `report_revenue` | Total amount per reporting contract | 200000 |

**Do not monitor only “dropped N duplicate rows.”** A sharp spike in conflict rate can signal an upstream bug, broken versioning, reused `eventId`, or misdefined business key. Quarantined records need reason codes and pointers to raw data for investigation.

### Required Tests

1. **Exact copy:** resend the same `eventId` and payload → business-processed count stays unchanged, redelivery counter increments.
2. **Duplicate after normalization:** `" o01 "` and `"O01"` per policy → verify matching key.
3. **Same key, different payload:** never silently take first/last; must quarantine or block publication.
4. **Valid version:** `O01/v2` must replace `O01/v1` when computing current state.
5. **Two real orders with same amount:** different `orderId` values must remain two independent orders.
6. **Duplicates across two files, pages, or partitions:** dedup must catch duplicates across the entire published scope.
7. **Reordered events:** given deterministic version/tie-breaker keys, official output must not vary with arrival order.
8. **Recovery:** stop the consumer after updating state but before saving offset/sink; verify no result duplication after replay per design guarantees.
9. **TTL:** send a duplicate after state expiration to verify expected behavior.
10. **Final output:** row count after join and total revenue must match valid current orders that passed conflict policy.

### Lineage and Reprocessing

To make reruns explainable, retain `sourceSystem`, `sourceRecordId` or `eventId`, `orderId`, `version`, `schemaVersion`, `contractVersion`, read watermark/cutoff, snapshot, and conflict-group identifiers. If recomputing from raw is required, keep enough raw data for the retention period while protecting sensitive fields.

**Do not permanently delete every copy immediately upon detecting a duplicate** if the system needs to investigate redelivery bugs or prove event delivery history. Rather than adding them into reports, you can log an audit dataset/metric under an appropriate retention policy.

## 13. Common Pitfalls

- **“Two orders with the same amount are duplicates”**: they may be two genuine transactions.
- **“Same orderId means duplicate”**: a new version or a refund event may be valid.
- **“Different eventId means not duplicate”**: a business version may be redelivered with a new ID.
- **“Same eventId means drop immediately”**: differing payloads must be detected as conflicts.
- **“`distinct()` is enough”**: full-record comparison does not replace a business key.
- **“`putIfAbsent` picks the right record”**: the first record may not be the current or correct version.
- **“`BigDecimal.equals` always expresses monetary equality”**: scales can differ; a numeric and currency comparison contract is needed.
- **“Keeping the last record is always right”**: out-of-order events can let an older record overwrite a newer one.
- **“Batch dedup automatically prevents streaming duplicates”**: in-memory state does not survive restarts.
- **“Having checkpoints guarantees every sink writes only once”**: the exact scope of guarantees must be verified.
- **“If there’s a duplicate, delete the row”**: must distinguish redeliveries, conflicts, bad data, and valid business changes.
- **“Only counting output rows is enough”**: you will not know whether rows disappeared due to filters, joins, conflicts, or dedup.

## 14. Exercises and Self-Check Questions

1. Give two examples of **literal duplicates** that cannot be concluded to be “one transaction to drop,” and two examples that **differ literally** yet are duplicates under a business contract.
2. Given two records with `orderId=O01`, `version=1` and `version=2`, why can `distinct` by `orderId` corrupt a current-state report?
3. Write `record BusinessKey(String source, String orderId, int version)`. Explain when `source` is mandatory in the key.
4. Why can `BigDecimal("100.0").equals(BigDecimal("100.00"))` differ from `compareTo`? How does that affect deduplication?
5. Add row `E09/O05/v2/PAID/90000` to the sample dataset. Predict `currentOrderCount` and Nam revenue after selecting current versions.
6. Change `E05` to have the same amount `90000` as `E04`. How do `conflictingKeys`, `businessDuplicates`, and the number of aggregated orders change?
7. If a source reuses `eventId` across different systems, why must you choose a composite key like `(sourceSystem,eventId)` instead of only `eventId`?
8. A duplicate event arrives late after the dedup state TTL expires. What wrong outcomes can occur, and what bounds/metrics are needed to detect them?
9. In distributed processing, the same `orderId` lands in two partitions; does running independent `HashSet` instances per partition detect global duplicates? Describe how to coordinate them.
10. Design a metric set that proves **9 deliveries = 1 event duplicate + 1 business version duplicate + 2 records in conflicting key + 5 kept valid versions** without double-counting causes.

**Key takeaway:** In `DATA_PROCESSING`, “duplicate” only has meaning once you specify **the comparison level (raw/canonical/business), identifying key, uniqueness scope, versioning, and conflict policy**. `distinct`, `Set`, and `Map` are implementation tools, not substitutes for a business contract. Deduplicate before joining/grouping/aggregating, yet **never drop valid updates or entries**; and maintain reconciliation, lineage, state, retention, replay handling, and an idempotent sink so results stay accurate across batch, streaming, and distributed systems.

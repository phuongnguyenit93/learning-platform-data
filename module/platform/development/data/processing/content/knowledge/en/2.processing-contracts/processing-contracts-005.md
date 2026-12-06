# Specifying Rules for Missing, Invalid, or Duplicate Data

> **Processing Contracts · DATA_PROCESSING** — A pipeline that normalizes, filters, transforms, joins, groups, and aggregates data is trustworthy only when every input record is governed by **explicit handling rules**. Records with missing fields, malformed values, or duplicate keys must be classified and handled consistently before calculations begin. This lesson builds a *processing contract* applicable with Java Collections/Stream API and extends the thinking to batch, streaming, and distributed processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **missing**, **invalid**, and **duplicate** data; recognize that a single record may exhibit multiple error types.
2. Write per-field and per-error policies: **normalize**, **apply a default**, **exclude from calculation**, **quarantine for reprocessing**, or **halt the batch**.
3. Define **business keys**, deduplication scope, version selection rules, and data conflict handling.
4. Practice a Java 17 pipeline using `List`, `Map`, `BigDecimal`, and `LocalDate` to validate, deduplicate, join, filter, and aggregate reconcilably.
5. Establish quality metrics, output constraints, and recovery policies suited for batch, streaming, or distributed systems.

## 2. Why Specify Rules Before Processing?

Suppose a sales system receives order records from multiple sources and must calculate **paid order revenue by day and region**. Inputs may contain:

- Empty `orderId`: unclear which order is referenced.
- `amountText = "abc"`: cannot be parsed into a valid monetary amount.
- `status = " paid "`: semantically valid, but unnormalized.
- Two rows with the same `orderId`: could be a redelivery, an update, or a conflict.
- `customerId` absent from the customer table: region unknown for joining.

If you simply write `stream().filter(...).collect(...)` without deciding how to handle these cases, results can suffer from **understated revenue**, **double-counted orders**, **inflated totals after joins**, or **drift across runs**. A processing contract clarifies what gets auto-corrected, what gets excluded from reports, and what evidence must be stored to explain results.

```mermaid
flowchart LR
    A["Raw record"] --> B["Normalize types and formats"]
    B --> C{"Validate"}
    C -- "Invalid or missing required" --> Q["Quarantine with reason code"]
    C -- "Valid" --> D{"Check duplicate key"}
    D -- "Identical repeat" --> I["Record duplicate, drop copy"]
    D -- "Conflict" --> Q
    D -- "Unique" --> F["Filter by business rule"]
    F --> J{"Join reference"}
    J -- "Missing reference" --> Q
    J -- "Match" --> G["Group and aggregate"]
    G --> O["Results + reconciliation metrics"]
```

This diagram illustrates **one reference sequence** for this lesson's example contract. In systems with order update or cancellation events, version selection and business state transitions may require a different design. What matters is specifying the order explicitly so identical inputs always follow the same rules.

## 3. Distinguishing Missing, Invalid, and Duplicate Data

| Category | Example | Question to answer | Risk if ignored |
|---|---|---|---|
| **Missing field** | Absent `customerId`, `status = null` | Is the field required or optional? | Cannot join or evaluate filter predicates |
| **Empty after normalization** | `orderId = "   "` | Is whitespace-only treated as missing? | Generates empty key merging unrelated orders |
| **Syntax/type error** | Date `2026-11-32`, amount `abc` | Can it be parsed per the published format? | Parse crash or misinterpreted value |
| **Business rule violation** | Amount `0` when contract requires `> 0` | Is the value within the valid domain? | Pollutes aggregations with meaningless records |
| **Missing reference** | `customerId = C99` absent from customer table | Inner join, `UNKNOWN` group, or wait for data? | Records silently vanish after join |
| **Identical duplicate** | `O-101` delivered twice with identical payload | Is it a redelivery of the same event? | Double-counts revenue |
| **Same key, different content** | `O-102` appears with two different amounts | Is it a valid versioned revision or a conflict? | Randomly picks an arbitrary amount |
| **Duplicate after normalization** | `" o-101 "` and `"O-101"` | Is key comparison raw or normalized? | Same business entity goes unrecognized |

A value can be **present yet still invalid**. For example, `"0"` is not missing, but it is invalid if the contract mandates `amount > 0`. Conversely, a missing `region` may not be an error if the business permits an `UNKNOWN` group. Therefore, never replace all checks with a single `filter(Objects::nonNull)`.

### Distinguishing `null`, Absent Fields, Empty Strings, and Defaults

In JSON, **an omitted property** and **a property set to `null`** can express two distinct states. In CSV, blank cells or whitespace-only strings often require explicit conventions. In Java, parsed objects may map both to `null`, erasing the distinction unless captured at ingestion.

- For keys and revenue-determining fields, treat `null`, absent, or blank after `strip()` as a **missing required field** error unless the contract states otherwise.
- For optional fields, apply a default **only when that default does not distort business meaning**, and track when defaults were used.
- **Never substitute `amount = 0` for a missing amount** just to keep the pipeline running: doing so silently depresses total revenue.
- **Never substitute today's date for a missing transaction date**: it alters grouping keys and makes output depend on execution time.
- If region is missing, explicitly choose whether to exclude, bucket into `UNKNOWN`, or wait for reference data; each option carries different statistical semantics.

## 4. Per-Field Processing Contract Template

Before writing Java, fill out a rule table listing field name, source, canonical type, acceptance condition, failure action, and reason code. An illustrative contract for the revenue report:

| Field | Normalization & validity condition | If missing or invalid | Illustrative error code |
|---|---|---|---|
| `orderId` | `strip()`, uppercase with `Locale.ROOT`, non-empty; unique per order in snapshot | Quarantine, do not aggregate | `MISSING_ORDER_ID` |
| `customerId` | `strip()`, uppercase, non-empty | Quarantine | `MISSING_CUSTOMER_ID` |
| `amountText` | Positive decimal, at most 2 decimal places per published source format | Quarantine, never guess amount | `MISSING_AMOUNT`, `INVALID_AMOUNT` |
| `status` | `strip()`, uppercase, in `{PAID, CANCELLED}` for this example | Quarantine if missing or out of set | `MISSING_STATUS`, `INVALID_STATUS` |
| `dayText` | ISO date `yyyy-MM-dd`, parsed to `LocalDate` | Quarantine, never use system date | `MISSING_DAY`, `INVALID_DAY` |
| Customer reference | One `customerId` maps to one region; looked up in deterministic snapshot | Quarantine unmatched orders in this report | `MISSING_CUSTOMER_REFERENCE` |

**Duplicate policy in this example:** compare on **normalized records**, using `orderId` as the business key. The first **valid** occurrence is kept. Subsequent identical occurrences are counted as `DUPLICATE_IDENTICAL` and not added again; subsequent occurrences with the same key but different content are quarantined as `CONFLICTING_DUPLICATE`. This is a simple policy for illustrative snapshots, not how every real-world order update should be handled.

### Four Decisions Every Contract Must State

1. **Accept:** the record satisfies schema and business rules and proceeds downstream.
2. **Normalize/safely repair:** e.g., trim whitespace, uppercase identifiers, or parse date strings in a known format. Persist the rule version for consistent reruns.
3. **Quarantine (*dead-letter*):** retain error code, source identifier, record location, ingestion timestamp, and enough context to fix and reprocess. Never expose sensitive fields arbitrarily in logs.
4. **Halt batch or alert:** triggered when overall output cannot be trusted—such as widespread schema breakage, error rate exceeding threshold, or severe duplicate keys in reference data.

Also designate **who/which role is responsible for fixing data**, the reprocessing window, and whether corrections replace previously published figures. These business decisions are just as important as the filtering code.

## 5. Processing Order Can Change Results

The example pipeline uses this sequence:

```text
Raw input
  → normalize, validate types and values
  → check duplicates by orderId across valid records
  → filter status PAID
  → inner join on customerId
  → group by (day, region)
  → count + sum(amount)
  → write report and reconcile with quarantine stream
```

This order must be declared explicitly because:

- If you **filter before validating**, a `CANCELLED` order with an invalid amount may be ignored, lowering error metrics. That may be acceptable if the contract only checks `PAID` orders, but it must be an intentional choice.
- If you **deduplicate before normalizing**, `" o-101 "` and `"O-101"` may be treated as two distinct keys.
- If you **join before verifying uniqueness of the customer table**, one record can multiply into two and double revenue.
- If you **group before deduplicating**, individual `orderId`s are lost, making it hard to subtract double-counted amounts.
- If you **default missing data to 0/UNKNOWN without rules**, the system still produces a report, but it no longer matches the contract definition.

For versioned data, choosing the active record must rely on **business version or effective timestamp**, never arbitrary arrival order. A `REFUNDED` event arriving after `PAID` may require offsetting revenue rather than being dropped as a duplicate.

## 6. Java 17 Example: Full Rules for an Order Batch

This example uses Java Collections and the Stream API to compute and explain the result. Mock data contains ten records covering missing amount, invalid amount, identical duplicate, conflicting duplicate, and missing customer reference.

**Code contract:** IDs are normalized via `strip()` and `toUpperCase(Locale.ROOT)`; amounts are positive with at most two decimal places; dates are ISO; `PAID` and `CANCELLED` are accepted statuses; duplicate `orderId`s retain the first valid record and record reasons for subsequent ones. For SQL or large-scale sources, enforce the exact same rules regardless of implementation.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;

public class ProcessingContractDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String status, String dayText) {}

    record Order(String orderId, String customerId, BigDecimal amount,
                 String status, LocalDate day) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface Validation permits Accepted, Rejected {}
    record Accepted(Order order) implements Validation {}
    record Rejected(String code) implements Validation {}

    // Keys and statuses follow case-insensitive conventions.
    static String normalizeCode(String text) {
        return text == null ? null : text.strip().toUpperCase(Locale.ROOT);
    }

    static Validation validate(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String id = normalizeCode(raw.orderId());
        String customerId = normalizeCode(raw.customerId());
        String status = normalizeCode(raw.status());

        if (id == null || id.isBlank())
            return new Rejected("MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected("MISSING_CUSTOMER_ID");
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected("MISSING_AMOUNT");
        if (status == null || status.isBlank())
            return new Rejected("MISSING_STATUS");
        if (!status.equals("PAID") && !status.equals("CANCELLED"))
            return new Rejected("INVALID_STATUS");
        if (raw.dayText() == null || raw.dayText().isBlank())
            return new Rejected("MISSING_DAY");

        String moneyText = raw.amountText().strip();
        // Accept only digits with optional 1-2 decimal places.
        if (!moneyText.matches("[0-9]+([.][0-9]{1,2})?"))
            return new Rejected("INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(moneyText).stripTrailingZeros();
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        try {
            LocalDate day = LocalDate.parse(raw.dayText().strip());
            return new Accepted(new Order(id, customerId, amount, status, day));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder("O-101", "C01", "120000", "PAID", "2026-11-01"),
            new RawOrder("O-102", "C02", "80000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "C01", "", "PAID", "2026-11-01"),
            new RawOrder("O-104", "C01", "abc", "PAID", "2026-11-01"),
            new RawOrder("O-101", "C01", "120000", "PAID", "2026-11-01"),
            new RawOrder("O-102", "C02", "90000", "PAID", "2026-11-01"),
            new RawOrder("O-105", "C99", "50000", "PAID", "2026-11-01"),
            new RawOrder("O-106", "C01", "70000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-107", "C02", "30000", "PAID", "2026-11-01"),
            new RawOrder(" o-108 ", " c01 ", " 50000 ", " paid ", "2026-11-01")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "North", "C02", "South"
        );

        // Use LinkedHashMap to reflect the policy of keeping the first valid record.
        Map<String, Order> unique = new LinkedHashMap<>();
        List<String> quarantine = new ArrayList<>();
        int invalid = 0, identicalDuplicate = 0, conflictingDuplicate = 0;

        for (int i = 0; i < input.size(); i++) {
            Validation validation = validate(input.get(i));
            if (validation instanceof Rejected rejected) {
                invalid++;
                quarantine.add("row=" + (i + 1) + " code=" + rejected.code());
                continue;
            }

            Order order = ((Accepted) validation).order();
            Order previous = unique.putIfAbsent(order.orderId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    identicalDuplicate++;
                } else {
                    conflictingDuplicate++;
                    quarantine.add("row=" + (i + 1)
                        + " code=CONFLICTING_DUPLICATE id=" + order.orderId());
                }
            }
        }

        Map<GroupKey, Totals> report = new HashMap<>();
        int notPaid = 0, unmatched = 0, included = 0;

        for (Order order : unique.values()) {
            if (!order.status().equals("PAID")) {
                notPaid++;
                continue;
            }
            String region = regionByCustomer.get(order.customerId());
            if (region == null) {
                unmatched++;
                quarantine.add("id=" + order.orderId()
                    + " code=MISSING_CUSTOMER_REFERENCE");
                continue;
            }

            included++;
            GroupKey key = new GroupKey(order.day(), region);
            report.merge(key, new Totals(1L, order.amount()),
                (a, b) -> new Totals(a.count() + b.count(),
                                      a.revenue().add(b.revenue())));
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d unique=%d identicalDuplicate=%d conflictingDuplicate=%d%n",
            input.size(), input.size() - invalid, invalid, unique.size(),
            identicalDuplicate, conflictingDuplicate);
        System.out.printf("paid=%d unmatched=%d included=%d groups=%d%n",
            unique.size() - notPaid, unmatched, included, report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(), e.getValue().revenue().toPlainString()));

        quarantine.forEach(System.out::println);
    }
}
```

Expected output:

```text
raw=10 valid=8 invalid=2 unique=6 identicalDuplicate=1 conflictingDuplicate=1
paid=5 unmatched=1 included=4 groups=2
2026-11-01 | North | 2 | 170000
2026-11-01 | South | 2 | 110000
row=3 code=MISSING_AMOUNT
row=4 code=INVALID_AMOUNT
row=6 code=CONFLICTING_DUPLICATE id=O-102
id=O-105 code=MISSING_CUSTOMER_REFERENCE
```

Two views of the result:

**By record count:** `10 inputs = 2 invalid + 1 identical duplicate + 1 conflicting duplicate + 1 CANCELLED + 1 missing customer + 4 aggregated`. These buckets are mutually exclusive processing branches following the contract order, so their sum equals the initial row count.

**By revenue:** the four accepted paid orders are `O-101 = 120000`, `O-102 = 80000`, `O-107 = 30000`, `O-108 = 50000`. Total is `280000`, split into `North = 170000` and `South = 110000`. Order `O-105 = 50000` has status `PAID` but lacks a reference region, so it falls outside **this report's definition**; the variance must be explained in reconciliation metrics.

In the code, `quarantine` stores only **reason codes and minimal locator info** to keep the example readable. Production systems must attach the record or a secure reference to source, timestamp, schema version, and reprocessing state. For sensitive data, apply access controls and limit personal details in logs.

### Intentional Limitations of the Example

- **Keeping the first valid record** suits only simple snapshots. Data with updates must use `version`, `updatedAt`, sequence, or a published business rule; never let arrival order randomly determine the outcome.
- An in-JVM `Map` remembers keys only for **a single run**; it cannot guard against redeliveries from earlier batches, reruns, or other consumers.
- Each `orderId` is treated as a single unique order. If the source emits multiple distinct **events** per order, distinguish `eventId` from `orderId` and define each event's semantics.
- The example uses `Map<String, String>` for reference lookup, so customer keys are inherently unique. Joining against a table with multiple rows per customer can **multiply rows**.
- This illustrates a processing contract; it does not replace business testing, load testing, or real-world data quality profiling.

## 7. Choosing the Right Action on Error

Decisions cannot rely solely on whether data “looks wrong”. Evaluate **impact on results** and **deterministic fixability**:

| Scenario | Potentially reasonable action | Accompanying conditions |
|---|---|---|
| Extra whitespace in code | Normalize then accept | Normalization rule published; does not merge distinct codes |
| Missing optional note | Keep `null` or fill default | Field does not participate in calculations, or default has clear business meaning |
| Missing required amount | Quarantine | Do not coerce to 0 without a valid accounting rule |
| Unparseable date | Quarantine or halt batch if widespread | Never substitute system run date |
| Identical duplicate event | Deduplicate, record metrics | Stable identity key and defined deduplication scope |
| Same key, different amount | Pick latest version or quarantine | Pick latest only with reliable version/sequence and update rules |
| Missing customer reference | Quarantine, wait for backfill, or `UNKNOWN` group | Report must disclose the choice and affected volume |
| Spiking error rate or schema drift | Halt/alert, investigate source | Predefined thresholds and designated responder |

**Excluding a record from calculation does not mean deleting it permanently.** A quarantine stream with full lineage enables controlled correction and replay. Conversely, a valid `CANCELLED` record failing `status=PAID` is **filtered by business rule**, not a data error. Maintain separate counters so the two causes are never conflated.

## 8. Duplicate Records: Keys, Scope, and Versions

### 8.1. Deduplicate by Full Content or by Key?

Java Stream's `distinct()` uses `equals`/`hashCode`: for a `record` like `Order`, every component participates in comparison. That removes **identical** duplicates, yet fails to detect **same `orderId`, different `amount`**. Business data typically requires explicit keys:

- `orderId`: represents an **order**; suited when reports require one current state per order.
- `eventId`: represents an **event**; suited to detect a redelivered message.
- `(source, sourceRecordId)`: distinguishes overlapping IDs originating from different systems.
- `(orderId, version)`: represents revisions; when computing current state, define which revision wins and how old values are retracted/replaced.

Without clear identity policies, casually using `Set` or `distinct()` can drop valid transactions or retain wrong records.

### 8.2. Conflict Rules Must Determine the Same Output

Common policies:

1. **Reject/quarantine** all conflicting duplicates for investigation; the code above keeps the first accepted record and quarantines subsequent conflicts.
2. **Select the highest version** via a unique, reliably ordered sequence; specify tie-breaking if two rows share the same version.
3. **Select by business effective time** when reliable timestamps exist; avoid confusing warehouse ingestion time with transaction time.
4. **Merge via business operations** if source rows are independent transactions—e.g., a payment and a refund. Ledger-style addition/subtraction may be right instead of picking one row.

Given the same dataset read in a different order, a “first-seen wins” policy can yield different results. In distributed pipelines, arrival order across partitions can also be non-deterministic. For reproducible outputs, use versions or a **total, deterministic ordering rule**; quarantine unresolvable conflicts.

### 8.3. Streaming Deduplication Requires Lifecycle-Managed State

In batch, you can inspect the entire set of IDs in a snapshot. In streaming, events arrive continuously, so seen-ID state grows unbounded unless limited. A deduplication window by `eventId` may require a TTL; however, if a duplicate arrives after the TTL expires, it risks being counted again. TTL is a **trade-off between correctness, state size, and replay window**; it must be grounded in source behavior and business requirements.

**Event time** and **processing time** also affect correctness: an order belonging to the 10:00–10:05 window by transaction time may arrive at 10:08. Watermarks and late-event policies decide whether the window accepts late updates. If an amount was added and later canceled, the system needs **retraction**, upsert, or compensating records; event deduplication alone is insufficient.

## 9. Batch, Streaming, and Distributed: Same Contract, Different Execution

| Aspect | Batch / Collections | Streaming | Distributed |
|---|---|---|---|
| **Deduplication scope** | Within bounded batch or snapshot | By key and time/state retention window | Must route/process same key consistently across partitions |
| **Data errors** | Write error file/table tagged with `runId` | Dead-letter topic/side output with source metadata | Aggregate error metrics across all workers |
| **Selecting current record** | Can inspect all revisions and sort | Needs state, handles late or updating events | Must route same key together and manage conflicts |
| **Recovery** | Rerun against fixed snapshot | Replay from source, restore state/checkpoint | Coordinate state and progress consistently across nodes |
| **Resource limits** | Heap, GC, `Map` size | State growth by key/window, backpressure, lag | Shuffle, skew, network, and state distribution |

### Reruns Must Not Cause Duplicate Side Effects

A task may write a report successfully and lose connection before receiving acknowledgment. If a rerun executes another `INSERT` for `(day, region)`, the output duplicates even when input validation and deduplication are spotless. Design **idempotent** outputs: use unique keys, `UPSERT`, or controlled partition/snapshot overwrites, depending on the data model.

In event-driven systems, **at-least-once** delivery can replay the same message; **exactly-once** holds only within the scope truly supported by source, state, and sink mechanisms. Never mistake offset/checkpoint recovery for a guarantee that an external API or database will never receive a request twice. The contract must state what happens on failures between **read → state update → sink write**.

### Backpressure and Error Streams

If error volume or incoming traffic outpaces processing throughput, queues grow. **Backpressure** throttles intake rate or active in-flight records; monitor lag, state size, retry counts, and quarantine write throughput. Never let an overloaded error sink cause the pipeline to silently drop records. Reserve retries for **transient errors** (such as timeouts), whereas deterministic format errors typically belong in quarantine rather than infinite retries.

## 10. Quality Monitoring and Result Verification

A complete processing contract includes **counters and reconciliation checks** corresponding to each decision. For the Java example:

| Metric | Value | Meaning |
|---|---:|---|
| `input_count` | 10 | Total records received |
| `invalid_count` | 2 | Missing amount or invalid amount format |
| `identical_duplicate_count` | 1 | Exact redelivery dropped |
| `conflicting_duplicate_count` | 1 | Same key, different content; quarantined |
| `unique_valid_count` | 6 | Remaining unique valid orders |
| `business_filtered_count` | 1 | Valid `CANCELLED` order excluded from revenue |
| `unmatched_reference_count` | 1 | `PAID` order missing customer region |
| `accepted_count` | 4 | Orders actually aggregated |
| `report_group_count` | 2 | Count of `(day, region)` pairs |
| `report_revenue` | 280000 | Total revenue after all rules |

Two very useful verification equations:

```text
input_count
  = invalid_count + identical_duplicate_count
  + conflicting_duplicate_count + business_filtered_count
  + unmatched_reference_count + accepted_count
  = 2 + 1 + 1 + 1 + 1 + 4 = 10

SUM(report.orderCount) = accepted_count = 4
SUM(report.revenue) = 170000 + 110000 = 280000
```

These equations hold **because** the contract routes records along mutually exclusive branches and counts each record once. With left joins, multiple errors per row, or one-to-many branching, define different invariants; never apply formulas blindly.

### Quality Thresholds and Operational Policies

Besides absolute counts, track ratios like `invalid_count / input_count`, `unmatched_reference_count / valid_count`, `conflicting_duplicate_count / input_count`, and trends by source or schema version. Set thresholds **based on business needs and real data**—e.g., alerting on sudden error spikes; no single percentage threshold fits every pipeline. Specify which thresholds only raise alerts versus which **block publishing official reports**.

To make runs auditable, record `runId`, source/snapshot, contract version, time range, per-stage row counts, checksums or reconciliation totals, sink status, and quarantine location. When replaying corrected records, decide whether old reports are **replaced**, **amended**, or **kept alongside a new version**.

## 11. Pre-Coding Contract Design Checklist

- **Identity:** are record keys, business keys, event keys, and uniqueness scopes clear?
- **Schema:** does every field define type, unit, required/optional, domain, and `null`/empty rules?
- **Normalization:** are codes, money, dates, time zones, Unicode, casing, and processing order consistent?
- **Errors:** are error codes stable, quarantine secure, lineage preserved, and ownership assigned?
- **Duplicates:** are identical repeats distinguished from conflicts/updates? Are selection rules reproducible?
- **Joins:** are reference keys unique? Are unmatched records prevented from disappearing silently?
- **Aggregation:** do kept/excluded records match report definitions? Are record counts and monetary totals reconciled?
- **Recovery:** can rerunning a snapshot or replaying events avoid altering or doubling outputs?
- **Operations:** are memory bounds, state retention, late events, backpressure, and alert thresholds defined?

## 12. Practice Questions

1. In a revenue report, why is setting `amount = 0` on missing data usually more dangerous than quarantining the record?
2. Two records share `orderId`, one with amount `100000` and another with `120000`, arriving in two different orders. Does a “first-seen wins” policy produce reproducible results? What additional information do you need?
3. When is `distinct()` on a `Stream<Order>` equivalent to deduplicating by `orderId`? When is it insufficient?
4. One `PAID` order joins against two customer records sharing the same key. Explain why revenue is doubled and how to guard against this before `groupingBy`.
5. When an event is replayed after the deduplication state's TTL expires, what can happen? How should the contract specify retention duration and correction mechanisms?
6. A batch has `input_count = 10`, `invalid_count = 2`, `duplicate_count = 2`, yet only four rows enter aggregation. What remaining processing branches must be counted and accounted for?

**Key Takeaway:** Rules for missing, invalid, or duplicate data are part of the **business contract**, not just a few `filter` calls in Java. Define error categories, identity keys, selection or quarantine policies, transformation order, and reconciliation checks **before** summing revenue or publishing reports. When moving from Java Collections/Stream API to batch, streaming, or distributed systems, preserve contract semantics while adding state management, time windows, load control, error handling, and recovery so outputs remain verifiable.

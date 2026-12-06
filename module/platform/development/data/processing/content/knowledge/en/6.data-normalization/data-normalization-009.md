# Quarantining Invalid Records for Separate Handling

> **Chapter:** Data Normalization  
> **Module:** DATA_PROCESSING  
> **Focus:** Isolating data that fails contract rules from the main computation stream while retaining sufficient evidence and handling policies to avoid data loss, prevent corrupted results, and enable recovery.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **invalid records**, **business-filtered records**, **duplicate records**, **pending records**, and **retryable infrastructure errors**.
2. Design a **quarantine** branch with reason codes, source metadata, and processing states under a clear data contract.
3. Write reconciliation invariants that track where every record went, preventing invalid records from being silently dropped or distorting outputs.
4. Apply Java 17, Collections, and the Stream API to normalize, validate, isolate errors, deduplicate, group, and aggregate while retaining error details.
5. Describe the workflow for triaging, fixing, replaying, and closing error cases, and analyze differences across batch, streaming, and distributed processing.

## 1. Why Quarantine Instead of Simply Filtering Out?

Suppose a pipeline computes sales revenue from records containing `eventId`, product code `sku`, quantity, unit price, and event timestamp. We receive:

~~~text
E-01 | PEN     | 2   | 5000 | 2026-11-01T09:01:00Z
E-02 | BOOK    | 1   | 20000| 2026-11-01T09:02:00Z
E-03 | PEN     | 0   | 5000 | 2026-11-01T09:03:00Z
E-04 | UNKNOWN | 1   | 5000 | 2026-11-01T09:04:00Z
~~~

The first two records can enter calculation. For the last two, simply calling `filter()` and discarding them leaves the pipeline unable to answer:

- Did `E-03` violate the `quantity > 0` rule, or was it intentionally excluded by another business rule?
- Does `E-04` genuinely have an invalid SKU, or is the product catalog simply lagging behind?
- How many records were omitted from revenue, and who is responsible for fixing them?
- When the source resends a fixed record, how do we avoid double-counting the event?
- Can the final report legitimately claim to have processed **all source data**?

**Quarantining invalid records** means routing the record (or a reference to it) into a **dedicated handling path with state, reason codes, and traceability metadata**, so the main stream receives only contract-compliant records. It is neither permanent deletion nor infinite retrying.

Within the **DATA_PROCESSING** module, the quarantine branch is part of the **normalize → filter → transform → join → group → aggregate** architecture. It makes pipelines built with **Java Collections and the Stream API** verifiable before scaling to **batch, streaming, or distributed processing**, where state, time, backpressure, and failures grow more complex.

## 2. Distinguishing Reasons Why a Record Does Not Proceed

Not every record absent from the final output is corrupted data.

| Situation | Example | Invalid data? | Usually appropriate action |
| --- | --- | --- | --- |
| **Decoding or parsing error** | Corrupt UTF-8 bytes, malformed JSON | Yes, per agreed format | Quarantine envelope/message with source metadata |
| **Schema/type violation** | Missing `eventId`, `quantity="two"` | Yes | Quarantine with error code; request upstream fix |
| **Business rule violation** | `quantity=0` in a `SALE` event requiring positive quantity | Yes, under active SALE contract | Quarantine; never silently fix to 1 |
| **Missing reference** | `sku=UNKNOWN` absent from catalog | Uncertain: bad code or lagging catalog | Quarantine or hold in bounded pending per policy |
| **Identical duplicate event** | Same `eventId`, same normalized payload | Not necessarily | Do not count twice; track duplicate metric |
| **Key conflict** | Same `eventId` with differing quantity | Semantic conflict | Quarantine conflict and require reconciliation |
| **Intentional business filter** | Reporting only orders in region A | No, if region B record is valid | Count `filtered_by_scope`; do not treat as error |
| **Late or out-of-order** | Event from 09:01 arrives at 09:08 | Not automatically | Handle via event time, windows, and lateness policy |
| **Transient system failure** | Timeout reading catalog API | Record validity undetermined | Bounded retry with backoff; monitor dependency |
| **Batch-wide critical failure** | Source schema changed incompatibly | Potentially affects all records | Halt or hold batch for investigation; avoid publishing bad output |

Thus, you must separate at least three questions:

1. **Does the record match the data format and contract?**
2. **Does a valid record belong to this run's computation scope?**
3. **Does the system have all external prerequisites needed to process it?**

For example, `filter(sale -> sale.region().equals("A"))` is **scope filtering**; `quantity="abc"` is a **contract violation**. If both are silently dropped, you cannot reconcile counts or locate data loss.

## 3. Routing Architecture for Valid, Quarantined, and Exception Flows

~~~mermaid
flowchart TD
    A["Data source + offset/rowId"] --> B["Read / decode / parse"]
    B -->|Undecodable| Q["Quarantine: raw envelope + reason"]
    B -->|Parsed| C["Normalize and validate contract"]
    C -->|Invalid| Q
    C -->|Valid| D["Check duplicate key"]
    D -->|Identical replay| U["Duplicate: record, do not recount"]
    D -->|Same ID, different payload| Q
    D -->|New valid event| E["Filter by business scope"]
    E -->|Out of allowed scope| F["Filtered: record per rule"]
    E -->|In scope| G["Join / group / aggregate"]
    G --> H["Result sink + reconciliation"]
    Q --> I["Triage / fix source / reprocess"]
    I -->|Fixed and approved| B
~~~

In real systems, a record may also enter **pending/retryable** when a temporary dependency is missing. Track that state explicitly; **never count it as successfully processed**.

### 3.1. Non-Overlapping Outputs

After a complete classification pass, if each source record receives **exactly one primary status**, you can enforce the invariant:

\[
N_{\mathrm{input}} =
N_{\mathrm{accepted}} +
N_{\mathrm{duplicate}} +
N_{\mathrm{filtered}} +
N_{\mathrm{quarantined}} +
N_{\mathrm{pending}}
\]

Here:

- `accepted`: valid, unique, in-scope event applied to outputs.
- `duplicate`: redelivery of an already-known event causing no additional effect.
- `filtered`: valid yet outside computation scope per published rules.
- `quarantined`: contract violation or conflict routed to exception handling.
- `pending`: awaiting prerequisites, such as reference data.

**Always specify the measurement point.** A pending record may later transition to accepted or quarantined; summing cumulative counts across different timestamps without tracking **state transitions** can double-count records. Across retries, also distinguish **processing attempts** from **unique source records**.

For the illustrative Java program below, there are no filtered or pending branches, so the invariant simplifies to:

\[
N_{\mathrm{input}} =
N_{\mathrm{accepted}} +
N_{\mathrm{duplicate}} +
N_{\mathrm{quarantined}}
\]

### 3.2. Separating the Main Path from the Error Path

The main path operates only on **typed, validated objects**, never raw `String[]` or unverified JSON. The error path has its own contract: retaining source position, reason code, contract version, and state. This enables:

- Inspecting data quality without polluting sums with bad values.
- Investigating bad producers without re-running the entire dataset.
- Performing controlled remediation and replay.
- Tracking error rates rather than merely job pass/fail status.
- Preventing one malformed event from triggering repeated side effects during retries.

## 4. Designing Informative and Safe Quarantine Records

A quarantine item should be a **structured record**, not just a log line saying `"invalid"`.

| Attribute | Purpose | Notes |
| --- | --- | --- |
| `quarantineId` | Unique ID of the exception case | Must be stable under redelivery policies |
| `source` | File name, topic, table, or emitting service | Distinguishes upstream systems |
| `sourcePosition` | File path + line, topic/partition/offset, or message ID | Locates the record even when `eventId` cannot be parsed |
| `eventId` (if present) | Declared business key | Does not replace `sourcePosition` |
| `rawPayloadRef` | Reference to raw payload or protected encrypted copy | Avoids copying sensitive data into logs |
| `contractVersion` | Contract/schema used during validation | Supports reproducibility and compatibility changes |
| `stageId` | Stage where failure occurred | E.g., `validate_sale` or `join_sku` |
| `reasonCode` | Stable machine-readable error code | E.g., `INVALID_QUANTITY` |
| `reasonDetail` | Safe details for operators | Never embed secrets/PII in messages |
| `firstSeenAt` | Timestamp of first detection | Used to track backlog age |
| `lastAttemptAt`, `attemptCount` | Retry and remediation history | Separates infra retries from data re-checks |
| `status`, `owner` | Current status and responsible person/team | Prevents exceptions from piling up unowned |
| `resolution` | Closure decision and link to corrected event | Enables audit and reconciliation |

Illustrative example (field names are not a mandatory schema):

~~~json
{
  "quarantineId": "Q-0005",
  "source": "sales-events",
  "sourcePosition": "partition-1/offset-204",
  "eventId": "E-04",
  "contractVersion": "SALE_V1",
  "stageId": "validate_sku",
  "reasonCode": "UNKNOWN_SKU",
  "firstSeenAt": "2026-11-01T09:04:01Z",
  "attemptCount": 1,
  "status": "NEW",
  "rawPayloadRef": "secure://quarantine/Q-0005"
}
~~~

### 4.1. Protecting Raw Data

Quarantine storage may contain personal information, transaction IDs, or financial figures. Ensure:

- Role-based read/write access controls, plus encryption at rest and in transit as appropriate.
- Safe references to payloads rather than copying full payloads into public logs.
- Bounded **retention** with deletion workflows and audit requirements per policy.
- Never using sensitive values as high-cardinality metric labels.
- Checksums/hashes to detect unauthorized payload tampering, without exposing keys or raw data publicly.

**Quarantine must never become an unbounded dumping ground.** When error rates spike, enforce capacity quotas, alerts, and upstream preservation policies before accepting further load.

### 4.2. Stable Reason Codes and Check Ordering

A sample reason-code set:

| Code | Meaning | Handling direction |
| --- | --- | --- |
| `MISSING_EVENT_ID` | Missing event identifier key | Request producer to supply it |
| `INVALID_QUANTITY_FORMAT` | Quantity is not an integer per contract | Fix format at source |
| `INVALID_QUANTITY` | Zero or negative quantity in SALE event | Verify business rule |
| `INVALID_PRICE` | Negative unit price or rule violation | Verify pricing unit/rules |
| `INVALID_EVENT_TIME` | Unparseable timestamp | Fix source or timezone convention |
| `UNKNOWN_SKU` | SKU missing from active catalog | Check reference data and snapshot version |
| `EVENT_ID_CONFLICT` | Same ID with differing business content | Investigate source; never pick latest blindly |
| `AMOUNT_OVERFLOW` | Multiplication exceeds numeric bounds | Review numeric type and source values |

When a record has **multiple simultaneous errors**, standardize on:

- **Fail-first:** report only the first error according to the validation order documented in the contract.
- **Collect-all:** report all errors that can be safely checked as a list of reason codes.

The Java example below uses **fail-first**; checks are ordered explicitly so error codes stay deterministic and reproducible.

## 5. When to Quarantine, Retry, Halt the Batch, or Ignore?

**Data errors cannot be fixed by retrying identical data.** Conversely, **transient infrastructure errors** should not immediately brand a record as corrupted.

| Situation | Suggested initial decision | Conditions and exceptions |
| --- | --- | --- |
| Schema/value violates contract | Quarantine or reject at source | Retain reason and ability to fix |
| `eventId` conflict | Quarantine the conflicting case | Never overwrite already-accepted record |
| Missing reference SKU due to business error | Quarantine | If catalog lags, optionally hold in bounded pending |
| SKU lookup service times out | Bounded retry with exponential backoff | Distinguish from `UNKNOWN_SKU` after successful lookup |
| Identical replayed record | Count duplicate; do not recount | Enforce idempotency over required scope |
| Transaction in out-of-scope region | Scope filter, count separately | Do not classify as "invalid" |
| Late-arriving event | Adjust output/window per contract | Do not treat as an error automatically |
| Source-wide schema break or sum overflow | Optionally fail the entire batch | Avoid publishing incomplete/untrustworthy reports |
| Error rate exceeds threshold | Alert; optionally pause ingestion | Prevent unbounded DLQ/memory growth |

### 5.1. Quarantine and Dead Letter Queue (DLQ)

**Quarantine** is the logical isolated handling area for unaccepted records. A **Dead Letter Queue (DLQ)** is typically a message queue holding records that cannot continue processing under policy. A DLQ can back a quarantine, though it is not always sufficient on its own:

- A DLQ works well for retaining messages with reasons and offsets for investigation or replay.
- Database or object-storage quarantine fits better when querying, tracking workflow statuses, editing, and longer retention are needed.
- A parse error may have no `eventId`; the DLQ must capture **envelope and source position**.
- A DLQ needs an actual consumer or operational workflow; merely routing messages to a DLQ does not mean errors are resolved.

### 5.2. Never Let a Bad Record Stall the Stream Forever

In streaming, an unparseable **poison message** retried infinitely at the same offset blocks every message behind it. Contracts must define retry counts, retryable error classes, durable quarantine destinations, and when transport acknowledgment is allowed.

In particular: **never commit offsets/ack success before the invalid record is durably written to the quarantine sink or equivalent safeguard**, or a crash can lose the record from both the main stream and the error path. Conversely, retrying after writing quarantine yet before ack can create duplicate quarantine entries: use **idempotent writes** or unique keys built from source and position.

## 6. Sample Scenario: Reconciling Revenue and Quarantined Records

Suppose a batch contains nine sales events, all in **integer VND**. The run's SKU catalog contains only `PEN` and `BOOK`. Same `eventId` with identical normalized payload is a replay; same ID with differing payload must be quarantined as a conflict.

| `rowId` | `eventId` | `sku` | `quantity` | `unitPriceVnd` | Outcome |
| --- | --- | --- | --- | --- | --- |
| R-01 | E-01 | ` pen ` | `2` | `5000` | Accepted; normalized to PEN |
| R-02 | E-02 | BOOK | `1` | `20000` | Accepted |
| R-03 | E-02 | BOOK | `1` | `20000` | Duplicate of R-02 |
| R-04 | E-03 | PEN | `0` | `5000` | Quarantine: `INVALID_QUANTITY` |
| R-05 | E-04 | UNKNOWN | `1` | `5000` | Quarantine: `UNKNOWN_SKU` |
| R-06 | E-05 | PEN | `2x` | `5000` | Quarantine: `INVALID_QUANTITY_FORMAT` |
| R-07 | E-06 | PEN | `3` | `5000` | Accepted |
| R-08 | E-01 | PEN | `4` | `5000` | Quarantine: `EVENT_ID_CONFLICT` |
| R-09 | E-07 | PEN | `1` | `5000` | Quarantine: `INVALID_EVENT_TIME` |

Records without time errors use valid ISO-8601 timestamps; R-09 has a malformed timestamp. Every record has its own `rowId` to trace the delivery, distinct from `eventId` identifying the **business event**.

**Computed totals on accepted records:**

| SKU | Contributions | Revenue |
| --- | --- | ---: |
| PEN | E-01: 2 × 5,000; E-06: 3 × 5,000 | **25,000 VND** |
| BOOK | E-02: 1 × 20,000 | **20,000 VND** |
| **Total** | 3 unique valid events | **45,000 VND** |

**Reconciliation table:**

| Bucket | Record count |
| --- | ---: |
| Received from source | 9 |
| Accepted (valid, unique) | 3 |
| Duplicate | 1 |
| Quarantined | 5 |
| **Reconciliation** | **9 = 3 + 1 + 5** |

**Important:** 45,000 VND is the **accepted total for this illustrative batch**, not a guarantee that it reflects complete actual store revenue. Once quarantined records are fixed, the report requires a versioned amendment/recomputation policy rather than silently mutating finalized reports.

## 7. Java 17: Separating Valid Records and Reason-Coded Quarantine

The snippet below uses **Java Collections and the Stream API**. It isolates validation in a dedicated function, separates `eventId` from `rowId`, checks replays/conflicts, and computes revenue strictly from accepted data.

**Example contract:**

- `eventId` is required, non-blank, **case-sensitive**, and stable across retries.
- SKU is trimmed and uppercased with `Locale.ROOT`; only `PEN` and `BOOK` exist in the catalog snapshot.
- `quantity` is a positive ASCII integer; `unitPriceVnd` is a non-negative ASCII integer.
- `occurredAt` parses to `Instant` (UTC timestamp with `Z`).
- Same `eventId` and identical normalized business fields are duplicates; differing fields are conflicts.
- Aggregation uses `long` with overflow checks.

Save the code as **QuarantineDemo.java** to run standalone in a Java 17 environment with no external libraries:

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class QuarantineDemo {
    // RawRow: one delivery attempt, with rowId to trace back to source.
    record RawRow(
        String rowId, String eventId, String sku,
        String qtyText, String priceText, String occurredAtText
    ) {}

    // Sale: created only after passing contract checks.
    record Sale(
        String eventId, String sku, long quantity,
        long unitPriceVnd, Instant occurredAt
    ) {}

    record Accepted(String rowId, Sale sale) {}
    record QuarantineItem(
        String rowId, String reasonCode, RawRow raw
    ) {}

    static String required(String raw, String missingCode) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(missingCode);
        }
        return raw.trim();
    }

    static long parseUnsignedLong(
        String raw, String missingCode, String formatCode
    ) {
        String text = required(raw, missingCode);
        if (!text.matches("[0-9]+")) {
            throw new IllegalArgumentException(formatCode);
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(formatCode);
        }
    }

    static Sale validateAndNormalize(
        RawRow raw, Set<String> allowedSku
    ) {
        String eventId = required(raw.eventId(), "MISSING_EVENT_ID");
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        if (!allowedSku.contains(sku)) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = parseUnsignedLong(
            raw.qtyText(),
            "MISSING_QUANTITY", "INVALID_QUANTITY_FORMAT");
        if (qty == 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = parseUnsignedLong(
            raw.priceText(),
            "MISSING_PRICE", "INVALID_PRICE_FORMAT");

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAtText(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(eventId, sku, qty, price, time);
    }

    public static void main(String[] args) {
        Set<String> allowedSku = Set.of("PEN", "BOOK");
        String t1 = "2026-11-01T09:01:00Z";
        String t2 = "2026-11-01T09:02:00Z";
        String t3 = "2026-11-01T09:03:00Z";

        List<RawRow> input = List.of(
            new RawRow("R-01", "E-01", " pen ", "2", "5000", t1),
            new RawRow("R-02", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-03", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-04", "E-03", "PEN", "0", "5000", t3),
            new RawRow("R-05", "E-04", "UNKNOWN", "1", "5000", t3),
            new RawRow("R-06", "E-05", "PEN", "2x", "5000", t3),
            new RawRow("R-07", "E-06", "PEN", "3", "5000", t3),
            new RawRow("R-08", "E-01", "PEN", "4", "5000", t1),
            new RawRow("R-09", "E-07", "PEN", "1", "5000", "bad-time")
        );

        Map<String, Accepted> acceptedByEventId = new LinkedHashMap<>();
        List<QuarantineItem> quarantine = new ArrayList<>();
        int duplicates = 0;

        // 1. Validate + normalize, 2. Check duplicate/conflict.
        for (RawRow row : input) {
            Sale sale;
            try {
                sale = validateAndNormalize(row, allowedSku);
            } catch (IllegalArgumentException ex) {
                quarantine.add(new QuarantineItem(
                    row.rowId(), ex.getMessage(), row));
                continue;
            }

            Accepted first = acceptedByEventId.get(sale.eventId());
            if (first == null) {
                acceptedByEventId.put(
                    sale.eventId(), new Accepted(row.rowId(), sale));
            } else if (first.sale().equals(sale)) {
                duplicates++;
            } else {
                quarantine.add(new QuarantineItem(
                    row.rowId(), "EVENT_ID_CONFLICT", row));
            }
        }

        // 3. Compute strictly over valid, unique events.
        Map<String, Long> revenueBySku =
            acceptedByEventId.values().stream()
                .map(Accepted::sale)
                .collect(Collectors.toMap(
                    Sale::sku,
                    s -> Math.multiplyExact(
                        s.quantity(), s.unitPriceVnd()),
                    Math::addExact,
                    TreeMap::new
                ));

        long total = revenueBySku.values().stream()
            .reduce(0L, Math::addExact);

        // 4. Reconcile to prevent silent record loss.
        if (input.size() != acceptedByEventId.size()
                + duplicates + quarantine.size()
            || acceptedByEventId.size() != 3
            || duplicates != 1
            || quarantine.size() != 5
            || total != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, value) ->
            System.out.printf("%s=%d VND%n", sku, value));
        System.out.printf(
            "input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), acceptedByEventId.size(),
            duplicates, quarantine.size());
        System.out.println("total=" + total + " VND");

        Map<String, Long> reasons = quarantine.stream()
            .collect(Collectors.groupingBy(
                QuarantineItem::reasonCode,
                TreeMap::new,
                Collectors.counting()
            ));
        reasons.forEach((code, count) ->
            System.out.printf("quarantine.%s=%d%n", code, count));
    }
}
~~~

Run:

~~~bash
javac QuarantineDemo.java
java QuarantineDemo
~~~

Expected output:

~~~text
BOOK=20000 VND
PEN=25000 VND
input=9 accepted=3 duplicates=1 quarantined=5
total=45000 VND
quarantine.EVENT_ID_CONFLICT=1
quarantine.INVALID_EVENT_TIME=1
quarantine.INVALID_QUANTITY=1
quarantine.INVALID_QUANTITY_FORMAT=1
quarantine.UNKNOWN_SKU=1
~~~

### 7.1. Role of Each Component

| Program component | Responsibility | Why isolate |
| --- | --- | --- |
| `RawRow` | Holds raw input and `rowId` | Parse/validation errors still trace back to source |
| `validateAndNormalize` | Checks required fields, rules, types, and SKU | Untrusted strings never enter arithmetic |
| `acceptedByEventId` | Tracks first valid event per ID in the batch | Separates replays from conflicts |
| `quarantine` | Holds contract violations with reason codes | Isolated remediation and analysis |
| `revenueBySku` | Groups and aggregates accepted records | Keeps source errors out of formulas |
| Invariant checks | Reconciles record counts and total money | Prevents silent record loss |

In the example, `R-03` is **not treated as bad data**: it is a replay of `E-02`. `R-08` differs: same `E-01` with a changed quantity, so it is quarantined as a conflict.

### 7.2. Limitations of the Example

This is an **in-memory bounded batch**, not a production quarantine system:

- `QuarantineItem` holds `RawRow` in RAM; production requires durable storage, access controls, retention, metadata, and remediation workflows.
- Deduplication state lives only in `LinkedHashMap` for the current run; re-runs after restart can inflate revenue unless sinks are idempotent.
- The program assumes `input` contains non-null `RawRow` objects; reading real bytes/JSON/CSV must separate framing, decoding, and parsing errors beforehand.
- The contract picks **first-error** classification in the validator; multi-error collection can be added with explicit ordering and policies.
- SKU lookup uses a static snapshot; if a catalog lookup fails due to timeout, it should not be misclassified as `UNKNOWN_SKU`.
- If integer overflow occurs **while summing across multiple events**, the aggregate step halts rather than fabricating a reason code for one individual record. Investigate numeric types, data bounds, or aggregation logic; **never publish partial wrong results**.
- Monetary amounts assume integer VND; multi-currency systems need appropriate money and currency models.
- The snippet was **not executed standalone here**; production use requires unit, integration, and failure/recovery tests.

## 8. Lifecycle from Detection to Reprocessing

Quarantine is a **workflow**, not merely a terminal dead-end in a diagram.

~~~mermaid
flowchart TD
    A["NEW: detected and quarantined"] --> B["TRIAGED: source and root cause identified"]
    B --> C{"Fixable and replayable?"}
    C -->|Yes| D["FIXED: corrected data/version ready"]
    D --> E["REPROCESSING: re-run idempotently"]
    E -->|Output verified| F["RESOLVED: linked to output record"]
    E -->|Still failing| B
    C -->|No, per business decision| G["PERMANENTLY_REJECTED: reason recorded"]
~~~

| Status | Transition condition | Evidence to retain |
| --- | --- | --- |
| `NEW` | Written durably to quarantine store | Source position, payload/ref, reason, timestamp |
| `TRIAGED` | Owner/workflow assigned; root cause identified | Owner, decision, priority |
| `FIXED` | Source or record repaired per contract | Raw record, fixed record, version, approver |
| `REPROCESSING` | Replayed through defined pipeline | Correlation ID, attempt, batch/replay ID |
| `RESOLVED` | Processed and output reconciled | Output ID, version, or sink receipt |
| `PERMANENTLY_REJECTED` | Decision made not to reprocess | Rationale and business/audit basis |

### 8.1. Never Silently Mutate Raw Payloads

When fixing `quantity="2x"` to `"2"`, do not overwrite and destroy the raw record. Store:

1. Original payload or immutable checksum/reference.
2. Remediation decision and approving person/workflow.
3. Revised record with a new version linked to the original.
4. Reprocessing outcome and verification record.

Depending on the contract, the fixed event may keep the same `eventId` with a new `revision`, or receive a new ID linked via `correctionOf`. **Never invent a new ID merely to bypass deduplication**; event correction rules must be agreed upon by the business and the source system.

### 8.2. Reprocessing Must Be Safe Against Retries

In the example, if R-06 is fixed into a valid event and fed back once, PEN revenue may increase by the accepted amount. Yet if replayed twice due to a timeout, totals must increase **only once**.

In production systems, ensure:

- Idempotency keys matching real scope (`eventId`, source + ID, or appropriate version).
- Durable processing state and/or transactional/upsert sink writes.
- For aggregates, a **batch/window recomputation** or reconcilable compensating-adjustment strategy, never blind additive accumulation.
- Checking whether the original event already counted; when fixing a **conflict** against an accepted event, use replacement/adjustment rules rather than blindly adding another transaction.
- Separating reprocessing metrics from first-arrival metrics to track remediation volume and data freshness.

**Note:** Quarantining, fixing, and replaying can alter report completeness. Published reports need **versions, reporting periods, provisional/final statuses, and restatement rules**.

## 9. Batch, Streaming, and Distributed: Crucial Differences

| Concern | Batch | Streaming | Distributed processing |
| --- | --- | --- | --- |
| **Source and lineage** | File/batch ID, row, snapshot | Topic, partition, offset, message ID | Sources and partitions across multiple workers |
| **Quarantine** | Per-batch error table/file | DLQ or quarantine store; safe ack | Shared error sink or keyed partition |
| **Reconciliation** | Total input rows per snapshot | Record counts per offset range/time window | Merge non-overlapping counters across workers |
| **Replay** | Controlled re-run by batch/record | Replay from offset, idempotency, checkpoints | Prevent two workers from treating one logical event as two |
| **State** | Can live in memory for one run | Dedup and pending require TTL/checkpoints | Partitioned/recoverable state must stay consistent |
| **Time** | Data period, cutoff/amendment dates | Event time, watermark, allowed lateness | Synchronized windows and versions when merging |
| **Backpressure** | Bound rows per chunk/batch | Source throttling, bounded queues, DLQ capacity | Load balancing and hot-partition handling |
| **Failures** | Fail batch or quarantine per row per contract | Poison messages, retry/ack/commit | Node crashes, duplicate writes, checkpoint/sink consistency |

### 9.1. Quarantine in Streaming Must Not Break Ordering or Corrupt State

If a source guarantees ordering **by key**, sending an invalid state update to quarantine while continuing to apply subsequent updates can corrupt state. For example, inventory requires `SET` then `ADD`; if `SET` is invalid, never silently apply `ADD` and publish the resulting inventory as accurate.

When ordering dependencies exist, specify:

- Ordering key, sequence/version, and guarantee scope.
- Whether an invalid record **blocks progress for that key**; if not, emit an explicit `INCOMPLETE`/provisional state per rules.
- Time/buffer limits while waiting for the bad record to be fixed.
- How to replay and reconcile out-of-order updates without double-counting.

### 9.2. Late Records Are Not Automatically Invalid Records

A sales event with event time 10:04 arriving at 10:08 can still be completely valid. If the `[10:00, 10:05)` event-time window report already emitted at 10:06, the contract must specify **watermarks, allowed lateness, update/upsert/retraction, or a late-event side channel**. Quarantine only when an event truly **falls outside contracted acceptance bounds**, while reporting counts and impact.

### 9.3. Operational Resources and Quotas

If error rates spike abnormally, quarantine volume can surpass the main processing path. Monitor capacity, write throughput, backlog age, remediation throughput, and storage budgets. Use **bounded queues/backpressure**; never adopt "drop when full" for data that must be preserved unless explicitly approved and logged by the business.

## 10. Verifying and Monitoring the Quarantine Path

The error path deserves testing **just as rigorous as the main path**.

### 10.1. Test Scenarios

| Scenario | Expected outcome |
| --- | --- |
| Valid record | Enters accepted; contributes metrics exactly once |
| SKU with whitespace/lowercase | Normalized per contract, not misrejected |
| Missing `eventId` or `sku` | Quarantined with right reason code, keeping `rowId`/offset |
| `quantity="2x"` or `quantity="0"` | Parse or business error properly classified |
| Truly missing SKU | Quarantined as `UNKNOWN_SKU` |
| Catalog service times out | Bounded retry; never misclassified as `UNKNOWN_SKU` |
| Same ID and same normalized content | Duplicate; not recounted |
| Same ID with differing payload | Quarantined as `EVENT_ID_CONFLICT`, keeping evidence |
| Amount overflows integer bounds | Fails safely; never adds overflowed values |
| Late yet valid timestamp | Processed per event-time / allowed-lateness policy |
| DLQ write fails | No ack/commit that loses data; retries or fails safely |
| Worker crashes after DLQ write before ack | Replay does not create uncontrolled duplicate quarantine entries |
| Fixed record replayed twice | Output applied once via idempotency |
| Bad record in an ordered stream | Does not publish full state while a gap remains |
| Error rate spikes, quarantine nears full | Alerts fire and backpressure/quotas engage per contract |

### 10.2. Operational Metrics

| Metric | Question answered |
| --- | --- |
| `input_count` | How many source records fall in the reconciliation scope? |
| `accepted_count` | How many unique valid events were applied? |
| `duplicate_count` / `conflict_count` | How many normal replays vs. ID conflicts occurred? |
| `quarantine_count_by_reason` | Which failure types are rising? |
| `quarantine_pending_count` / `oldest_age` | How many unresolved cases exist and how old are they? |
| `retry_count` / `reprocess_success_count` | Are fixes and replays actually succeeding? |
| `dead_letter_write_failure_count` | Is there a risk of data loss on the error path? |
| `parse_error_rate` / `reference_miss_rate` | Did schemas or catalogs shift unexpectedly? |
| `consumer_lag` / `event_to_publish_latency` | Is quarantining hurting output freshness? |
| `quarantine_storage_bytes` | Is error storage exceeding budget? |
| `reconciliation_mismatch_count` | Did any record drop out of classification? |

**Never mix counting units:** retry attempts, broker deliveries, unique business events, and unresolved quarantine backlog are different quantities. When discrepancies appear, first align **scope, timestamp, and status definitions**.

## 11. Common Design Mistakes

| Pitfall | Why it is dangerous | Fix |
| --- | --- | --- |
| Using `filter()` to drop bad data without logging/quarantining | Loses lineage; totals can undercount silently | Classify per contract and store reasons |
| Catching `Exception` and returning default `0` | Turns corrupt data into fake monetary/quantity figures | Catch at the right layer; quarantine |
| Retrying all errors forever | Poison messages stall streams and waste resources | Separate transient vs. permanent errors; bound retries |
| Acking source before storing invalid records | Crashes lose data permanently | Coordinate commits, DLQ, and checkpoints |
| Using `eventId` instead of offset on parse failures | `eventId` may not be readable yet | Store envelope/source position |
| Treating duplicates as invalid data | Artificially inflates source error rates | Count duplicates separately by semantics |
| Overwriting on same ID with different payload | Breaks invariants and hides conflicts | Quarantine conflicts; handle via versions |
| Calling SKU missing even when DB timed out | Confuses infra outages with bad source data | Distinguish lookup misses from lookup failures |
| Mutating raw payload directly in quarantine | Destroys auditability and reproducibility | Keep raw immutable; link fixes/versions |
| Replaying without idempotency | Revenue or state gets updated twice | Use idempotency keys, safe sinks/versions/replays |
| Monitoring only `accepted` counts | Hides errors and growing backlogs | Reconcile and dashboard all branches |
| Quarantine without quotas or owners | Backlog grows unbounded until memory/disk exhaustion | Assign owners, SLAs, quotas, alerts |

## 12. Self-Check

### Questions

1. `quantity="abc"` is excluded from the revenue stream. Why can't you simply use `filter()` and forget this record?
2. Record `eventId=E-01` arrives twice with identical content. Should it be classified as **invalid**, **duplicate**, or **accepted twice**?
3. An event has `sku=UNKNOWN`. Why distinguish **not found in catalog** from **catalog lookup timeout**?
4. In a 9-record batch with 3 accepted, 1 duplicate, and 4 quarantined, does reconciliation pass? What should you do?
5. A worker writes a bad record to the DLQ successfully then crashes before acking the original message. What mechanism handles redelivery?
6. Why does `rowId`/offset remain essential even when a system has an `eventId` field?
7. R-08 shares `eventId` with R-01 but has a different quantity. Why must it not be treated as an identical replay?
8. A bad record is fixed and replayed after the period report was published. What must be specified to avoid silently altering the report?
9. In inventory streaming requiring strict sequence order, a mid-sequence record is quarantined. How should subsequent events be handled?
10. If 70% of incoming records go to quarantine, which metrics and operational decisions take priority?

### Suggested Answers

1. Because you would lack counts, reasons, source positions, and remediation paths; reports could undercount unnoticed. Quarantine and reconciliation are needed.
2. **Duplicate**, provided keys and payload match the contract; it contributes to results only once.
3. A successful lookup miss points to a bad code or lagging catalog; a timeout is an infrastructure fault eligible for retries. Conflating them slows fixing the real root cause.
4. **Fails:** `3 + 1 + 4 = 8`, leaving one record unaccounted for. Investigate before publishing complete results.
5. Use **idempotent DLQ writes** keyed by source position or proper commit/transaction coordination so error cases are not duplicated; reprocess messages per policy.
6. Decode/parse failures may prevent extracting `eventId`, and one `eventId` may appear across multiple deliveries; `rowId`/offset traces individual source deliveries.
7. Differing payloads indicate a **conflict** needing investigation; picking the later delivery makes data depend on arrival order.
8. Define **correction/backfill rules, report versions, provisional/final status, idempotency, and reconciliation**.
9. Block or mark **INCOMPLETE** per key, use bounded buffers, and fix/replay the missing update; never declare the latest state accurate blindly.
10. Track `quarantine_count_by_reason`, error rate, storage, oldest age, DLQ failures, source lag, and throughput; alert owners, inspect producers, and apply backpressure/quotas per contract.

## Key Takeaways

- **Quarantine is a contracted handling path**, not record deletion.
- **Invalid, duplicate, filtered, pending, and retryable failures are distinct cases** requiring classification aligned with business rules.
- Every error record needs a **reason code, source lineage, contract version, state, and resolution path**.
- Reconciling across **non-overlapping** state buckets catches silent data loss.
- Remediation, replays, and result updates must be **idempotent**, preserve raw records, and follow report-amendment rules.
- Across **batch, streaming, and distributed processing**, quarantine must coordinate with **offsets/checkpoints, state, time windows, ordering, retries, and backpressure** to avoid losing data or corrupting aggregations.

In **DATA_PROCESSING**, the goal of normalization is not to keep as many records as possible at any cost, but to **determine which records qualify for the normalize, filter, transform, join, group, and aggregate pipeline**, while **preserving non-qualifying records in a stream that can be inspected, fixed, and reconciled**.

# Defining Inputs and Outputs for Each Stage

> **Chapter:** Flow Design  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while addressing state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Translate a business requirement into a **sequence of stages with explicit input/output contracts**, rather than describing a pipeline using a few generic operation names.
2. Specify for every stage: **schema, grain (unit of record), identifier keys, time semantics, preconditions, output invariants, cardinality, error branch, and owner**.
3. Distinguish **one-to-one transformations, one-to-zero filtering, one-to-many expansion, joins, deduplication, and many-to-one aggregations**; predict record counts and risks of data loss or row multiplication.
4. Use Java Collections and the Stream API to express a bounded data pipeline step by step, then identify what must be added for batch, micro-batch, or distributed streaming.
5. Design checkpoints, late data handling, idempotency, traceability, and test suites so any stage can be replaced while preserving its handoff contract.

## 2. From Business Requirement to Stage Boundaries

Suppose the analytics team needs **total transaction amount with status PAID per account, per transaction minute, broken down by customer segment**. In this example, `PAID` is *assumed* to be the business-approved status for computing the metric; a production system must explicitly confirm whether this means ordered amount, collected amount, or settled amount.

Inputs are raw payment messages. An account lookup table provides `segment`. After processing, outputs are aggregated rows readable by a dashboard.

~~~mermaid
flowchart LR
    S["Event source\nRawPayment"] --> N["1. Normalize\nPayment"]
    N --> V["2. Validate\nValidPayment"]
    V --> F["3. Business filter\nPaidPayment"]
    F --> D["4. Deduplicate\nUniquePayment"]
    D --> J["5. Join customer segment\nEnrichedPayment"]
    J --> A["6. Aggregate by minute\nWindowTotal"]
    A --> O["7. Write results\nServing table"]
    N -->|"Parse error"| Q["Quarantine / DLQ"]
    V -->|"Contract violation"| Q
    D -->|"Same ID different content"| Q
    J -->|"Missing mapping"| Q
    O -->|"Transient write error"| R["Bounded retry"]
~~~

The diagram is a **logical design**. In a production system, physical execution boundaries may differ: two stages might merge into one job, a filter might be pushed down to the source, or deduplication state might live in a separate store. Regardless of optimization, **preconditions and output guarantees must remain intact**.

### 2.1. Sample Dataset Verifiable by Hand

All timestamps below are **UTC**; amounts are in **integer VND**.

| Arrival Row | eventId | paymentId | accountId | occurredAt | amountVnd | status | Interpretation |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| 1 | E101 | P01 | A | 10:00:10 | 120000 | PAID | Valid |
| 2 | E102 | P02 | A | 10:00:50 | 80000 | PAID | Valid |
| 3 | E103 | P03 | B | 10:01:03 | 50000 | PAID | Valid |
| 4 | E102 | P02 | A | 10:00:50 | 80000 | PAID | Duplicate delivery of same event |
| 5 | E104 | P04 | A | 10:01:25 | 70000 | PENDING | Excluded from metric |
| 6 | E105 | P05 | B | 10:01:40 | -10000 | PAID | Violates amount rule |

Reference table `AccountSegment` has two mappings: **A → Retail**, **B → Wholesale**.

Expected results computed by **transaction time**:

| accountId | segment | windowStartUtc | totalAmountVnd |
| --- | --- | --- | ---: |
| A | Retail | 10:00:00 | 200000 |
| B | Wholesale | 10:01:00 | 50000 |

Window rules are `[10:00:00, 10:01:00)` and `[10:01:00, 10:02:00)`; start inclusive, end exclusive. Replayed E102 is counted once; PENDING is excluded; negative amounts in this example are quarantined. Changing any of these assumptions requires updating both results and contracts.

## 3. Structure of a Stage Contract

A stage can be specified using the following checklist:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Name and responsibility** | What exact job does the stage perform, and who owns it? | `NormalizePayment` converts types and normalizes timezones |
| **Input schema** | Which data types are accepted, and which fields are required? | `RawPayment` with `amountVnd: string` |
| **Input grain** | What unit does one record represent? | One message emitted by the source |
| **Key / version** | What identifies and orders records? | `eventId`; if updates exist, add `paymentId + revision` |
| **Precondition** | What may the consumer assume? | Timestamp strings adhere to published format |
| **Permitted transformations** | What type conversions, filters, splits, joins, or calculations happen? | Convert `amountVnd` to `long` |
| **Output schema and grain** | What type is returned, and what does each record mean? | `Payment` with `Instant occurredAt` |
| **Postcondition** | What holds true for every successful record? | No unparseable timestamps remain |
| **Cardinality** | How many outputs can one input produce? | Successful normalization: 1→1; error: 1→0 + error record |
| **Error branch** | Where do invalid records go, and are they retried? | Parse error → quarantine, preserving payload and reason |
| **State, time, and guarantees** | Does it retain state, watermarks, or checkpoints? | Dedup must remember processed `eventId`s |
| **Traceability and metrics** | How is it verified? | Input/output/error counts, contract version, offset |

This contract goes beyond a plain `input → output` function signature. It also defines **semantics** and cases where a function cannot produce a valid output. In multi-step pipelines, this catches conflicts before implementation begins.

### 3.1. Grain and Cardinality Are Mandatory Details

**Grain** is the meaning of *one row*: a single event delivery, a valid transaction, a line item, an account, or an aggregated window. **Cardinality** tells how many output records one input record can generate.

| Operation | Typical Cardinality | Risk |
| --- | --- | --- |
| Type normalization or field renaming | 1→1 when valid | Losing units or timezones |
| Validation with quarantine | 1→1 on success; 1→0 plus error log on failure | Silently dropping data |
| Filter | 1→0 or 1→1 | Filtering the wrong business status |
| Deduplication | Multiple deliveries → one logical event | Confusing an update with a duplicate event |
| Flatten/explode array | 1→N | Multiplying row counts and sums |
| Many-to-one join | 1→1 if reference is unique and complete | Missing keys or duplicate reference rows |
| One-to-many join | 1→N | Multiplying amounts from the "1" side |
| Group/aggregate | N→1 per group/window key | Losing lineage or double-counting |

A `join` step cannot be documented simply as "preserves record count" unless the contract **guarantees uniqueness** on the joined side. A `groupBy` step cannot be described as "preserves transaction key" because the output grain shifts to the **group key**.

### 3.2. Type Boundaries and Trust Boundaries

Logical type names suggest the guarantee level after each stage:

~~~text
RawPayment
  -- normalize -->
Payment
  -- validate -->
ValidPayment
  -- filter PAID -->
PaidPayment
  -- dedup -->
UniquePayment
  -- join -->
EnrichedPayment
  -- aggregate -->
WindowTotal
~~~

These are **logical type names in contract documentation**; creating seven actual Java classes is not mandatory. What must be preserved is that a consumer of `ValidPayment` can trust required fields, amounts, and statuses have been checked; a consumer of `UniquePayment` can trust **replays within the committed dedup scope** no longer appear twice.

If the same `Payment` record passes through every step without documenting its guarantee level, developers easily repeat null/validation checks—or worse, **miss critical checks**.

## 4. Writing Contracts for Each Stage of the Sample Pipeline

### 4.1. Stage 0 — Reading the Source

**Input:** raw messages from a topic, file, or API; includes payload and source metadata such as `sourceSystem`, `partition`, `offset`, `ingestedAt`, and `schemaVersion`.

**Output:** `RawPayment` retaining source-formatted values (e.g., string amount and timestamp), plus metadata supporting replays or traceability. **Grain:** one message delivery.

The read step is responsible for establishing **the range of data read**, recording source positions, and handling transport errors. It must not decide on its own that `PENDING` equals `PAID` or substitute ingestion time for transaction time when business rules require otherwise.

**Points to align:** does the source guarantee per-partition ordering; can it replay after failures; can snapshots mutate mid-read; how do producers announce schema versions; what is the payload size limit?

### 4.2. Stage 1 — Normalize

**Input:** `RawPayment(eventId, paymentId, accountId, occurredAt: string, amountVnd: string, status: string)`.

**Success output:** `Payment(eventId, paymentId, accountId, occurredAt: Instant, amountVnd: long, status: canonical enum/string)`. Records must preserve source event identifiers and semantics.

**Permitted transformations:** specified whitespace trimming; uppercasing `status`; parsing ISO-8601 timestamps with explicit offset to `Instant`; parsing integer VND amounts. Do not convert currencies using an ad-hoc exchange rate; do not substitute server time if `occurredAt` is missing.

**Cardinality:** 1→1 on parse success; unparseable records go to `ParseError`. For example, if the source sends `amountVnd="abc"`, do not silently coerce it to 0.

**Postcondition:** timestamp and amount fields now have types that subsequent stages can process; business validation is still required separately.

### 4.3. Stage 2 — Validate

**Input:** successfully parsed `Payment`.

**Success output:** `ValidPayment` satisfying published constraints: non-blank IDs, `amountVnd > 0` for the sample payment type, `status ∈ {PAID, PENDING}`, valid `occurredAt`.

**Error output:** `ValidationError` containing `eventId` if present, source position, offending field, error code, contract version, and original data protected per security policy. Invalid records can go to **quarantine/DLQ** for correction or investigation.

**Cardinality:** 1→1 or 1→0 plus one error record. **Never retry indefinitely** on intrinsically invalid data; retries suit only transient, recoverable causes.

For example, E105 has `amountVnd=-10000`; though parseable as a `long`, it fails here. That illustrates the boundary between **well-typed** and **business-valid**.

### 4.4. Stage 3 — Business Filter

**Input:** `ValidPayment`, already certified that `status` belongs to the valid domain.

**Output:** `PaidPayment` with `status=PAID` only. PENDING is excluded **from this metric**, which does not mean the source record is deleted or flagged as erroneous.

**Cardinality:** 1→0 or 1→1. **Invariant:** all outputs are PAID; `amountVnd` and `occurredAt` of retained records remain unchanged.

For example, E104 is schema-valid yet excluded from the sum because its status is PENDING. By separating validation from filtering, operational dashboards can report **"1 record excluded by business rule"** instead of misreporting it as an "error record".

### 4.5. Stage 4 — Deduplicate

**Input:** `PaidPayment`, carrying source-supplied `eventId`.

**Output:** `UniquePayment` containing one representative per **logical event** within the committed key/time horizon. In the example, E102 appears twice with **identical content**, so only one advances to the join step.

**Mandatory contract decisions:**

- **Dedup key:** `eventId`, or `(source, eventId)` if IDs are unique only per source? Do not assume `paymentId` is the delivery key.
- **Time horizon:** how long IDs are remembered—long enough to cover late replays?
- **Conflicts:** two deliveries sharing an ID with different `amountVnd` or `occurredAt` must **report a conflict**, never arbitrarily pick first or last.
- **Updates:** if one `paymentId` has multiple valid `revision`s, that is not duplicate delivery; a dedicated versioning/upsert or adjustment stage is required.
- **Durability:** in streaming, deduplication must persist state and recover consistently with offsets/checkpoints.

**Cardinality:** N duplicate deliveries → 1 event; E102 reduces the record count from **4 down to 3** at this stage.

### 4.6. Stage 5 — Join Reference Data (Enrich)

**Primary input:** `UniquePayment`; **secondary input:** `AccountSegment(accountId, segment, validFrom, validTo?)` table or designated snapshot.

**Output:** `EnrichedPayment` containing all original attributes plus `segment`. For the sample set: A → Retail, B → Wholesale.

**Contract clarifications needed:**

1. **Join key:** exact `accountId`, and whether case/tenant normalization applies.
2. **Cardinality:** each `accountId` at a point in time needs **one** customer segment; if the reference table has two overlapping active rows, resolve conflict rather than duplicating the transaction.
3. **Time semantics:** use *current* `segment` or segment *at `occurredAt`* ? Historical reporting reflecting segment at transaction time requires a **temporal/as-of join**.
4. **Missing mapping:** wait for reference data, assign `UNKNOWN` per rule, quarantine, or route separately; a business decision is required before coding.
5. **Reference freshness:** which snapshot is used, how often it refreshes, and how reruns work if mappings change.

**Expected cardinality:** 1→1 when lookup is complete and unique. If 3 input transactions turn into 5 outputs due to duplicate reference rows, totals will be wrong.

### 4.7. Stage 6 — Windowed Grouping and Aggregation

**Input:** `EnrichedPayment` with VND amount, `accountId`, `segment`, and `occurredAt`.

**Group key:** `(accountId, segment, windowStartUtc)`. **Window:** one-minute tumbling window determined by **event time** `occurredAt`, half-open interval `[start, end)`.

**Output:** `WindowTotal(accountId, segment, windowStartUtc, totalAmountVnd, outputRevision?)`. **Grain:** one result per group/window key, potentially re-emitted under a new revision if corrections are allowed.

**Transformation:** sum `amountVnd` of valid, unique transactions in the same group. Example: A/Retail at 10:00 yields 120000 + 80000 = 200000; B/Wholesale at 10:01 yields 50000.

**Cardinality:** N transactions → one result per **group**; you cannot count "transactions" by counting "output rows".

**State and time:** batch can compute from a pinned snapshot; streaming must retain running sums per key. Watermarks and allowed-lateness policies decide when to emit/finalize results and handle revisions. **Watermarks do not guarantee** every older event has arrived. If an event arrives past publication, the stage needs a contract for corrections or reconciliation/backfill.

### 4.8. Stage 7 — Write Results (Sink)

**Input:** `WindowTotal` alongside metadata such as `contractVersion`, `sourceSnapshot/offsetRange`, `jobRunId` or `checkpointId`, and `outputRevision` when needed.

**Business output:** queryable rows in a table/dashboard by defined key. The contract must state whether to **upsert by group key**, append versioned result events, or replace immutable partitions. Never assume every sink handles replays safely.

**Guarantees to decide:**

- When writes succeed but the consumer crashes before checkpointing, messages can be re-read. The sink must tolerate **duplicate writes**, e.g., **idempotent upsert by key and revision** or suitable transactions.
- When writes fail due to network issues, use bounded retries with backoff; if still failing, transition to an error state and **do not acknowledge processing success**.
- If reports distinguish preliminary and final results, define `PRELIMINARY/FINAL/CORRECTED` statuses or revisions. Never publish preliminary results as finalized.
- If a sink only supports "add delta", replays can double totals; transactions or write-deduplication controls are required.

**Postcondition:** readers see the committed result per key/revision along with data status and traceability.

## 5. Inter-Stage Handoff Contract Matrix

The table below can serve as a **design review document** before writing Java or SQL.

| Boundary | Input | Successful Output | Invariant / Check |
| --- | --- | --- | --- |
| Source → Normalize | `RawPayment`, source metadata | Parsed & normalized `Payment` | Preserves `eventId`; explicit offset on time; parse errors separated |
| Normalize → Validate | Typed `Payment` | `ValidPayment` | Non-blank IDs; positive amount; valid status |
| Validate → Filter | `ValidPayment` | `PaidPayment` | Only PAID; amount and event time unchanged |
| Filter → Dedup | `PaidPayment` | `UniquePayment` | One logical event per ID; same ID different payload flags conflict |
| Dedup → Join | `UniquePayment` and account snapshot | `EnrichedPayment` | Exactly one segment per transaction; no row multiplication |
| Join → Aggregate | `EnrichedPayment` | `WindowTotal` | Sum by key and UTC minute with late-data policy |
| Aggregate → Sink | `WindowTotal` + revision/provenance | Output table | Idempotent write; known publish/checkpoint state |

**Structured contract document example:** this is purely a design illustration, not lesson metadata YAML or a specific framework config.

~~~yaml
stage: aggregate-payment-per-minute
owner: data-processing
contractVersion: 1
inputs:
  payments:
    type: EnrichedPayment
    grain: one-unique-paid-event
    required: [eventId, accountId, segment, occurredAt, amountVnd]
    assumptions:
      - validated-and-deduplicated
      - amount-is-positive-VND-integer
      - segment-joined-uniquely
time:
  eventTimeField: occurredAt
  timezone: UTC
  window: tumbling-1-minute
  lateEventPolicy: business-approved-correction-or-backfill
output:
  type: WindowTotal
  grain: one-account-segment-minute-window
  key: [accountId, segment, windowStartUtc]
  fields: [accountId, segment, windowStartUtc, totalAmountVnd, outputRevision]
  writeSemantics: idempotent-versioned-upsert
invariants:
  - amount-sum-conserved-within-eligible-events
  - no-unapproved-join-multiplication
  - replay-does-not-increase-final-total
errors:
  invalid-input: quarantine-with-lineage
  state-failure: restore-from-consistent-checkpoint
observability:
  - input-records
  - emitted-windows
  - rejected-records
  - processing-lag
  - corrected-windows
~~~

In production systems, `lateEventPolicy`, state retention duration, lag thresholds, transaction types, and output schemas must be **concretely** specified—listing generic policy names alone is insufficient to operate.

## 6. Checking Record Counts Across Every Boundary

On the dataset in section 2:

| Stage | In | Out (Success) | Dropped/Diverted | Reason |
| --- | ---: | ---: | ---: | --- |
| Read source | 6 | 6 | 0 | All read successfully |
| Normalize | 6 | 6 | 0 | All parsed |
| Validation | 6 | 5 | 1 | E105 has negative amount |
| Filter `PAID` | 5 | 4 | 1 | E104 has status PENDING |
| Deduplicate | 4 | 3 | 1 | Replay of E102 |
| Join segment | 3 | 3 | 0 | A and B have unique mappings |
| Aggregate | 3 | 2 groups | — | Three transactions grouped into two windows |
| Write sink | 2 groups | 2 target rows | 0 | Upsert succeeded |

For **one-to-one or record-dropping steps**, we can reconcile:

~~~text
6 source records
= 1 invalid record
+ 1 valid record outside metric
+ 1 duplicate delivery
+ 3 valid, unique, counted events
~~~

For the **aggregation** step, do not assert input row count equals output row count; reconcile by **value**, **group key**, and **component counts**:

~~~text
3 counted events
= 2 events for A/Retail in minute 10:00
+ 1 event for B/Wholesale in minute 10:01

Total amount before aggregate = 120000 + 80000 + 50000 = 250000 VND
Total amount across output groups = 200000 + 50000 = 250000 VND
~~~

These equations hold under the lesson's conditions: source data is exhaustively classified, no uncounted branch exists, the join does not multiply rows, and each transaction is counted once. If a valid `explode` or one-to-many join occurs, reconcile at the **appropriate grain** rather than comparing raw row counts directly.

## 7. Java 17 Example with Explicit Input/Output Contracts

The program below simulates the pipeline over **a bounded dataset**. Records are internal data structures; each list and map represents a stage boundary. The example retains intermediate outputs to make checking and reconciliation easy to follow.

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.Collectors;

public class StageContractsExample {
    // Input: record decoded from transport.
    record RawPayment(
        String eventId, String paymentId, String accountId,
        String occurredAt, String amountVnd, String status
    ) {}

    // After normalize: amount and timestamp have concrete types.
    record Payment(
        String eventId, String paymentId, String accountId,
        Instant occurredAt, long amountVnd, String status
    ) {}

    // After enrich: customer segment added.
    record EnrichedPayment(Payment payment, String segment) {}

    // After aggregate: one row per group key and minute.
    record WindowKey(String accountId, String segment, Instant minuteStartUtc) {}

    static String trimOrEmpty(String text) {
        return text == null ? "" : text.strip();
    }

    static Payment normalize(RawPayment raw) {
        return new Payment(
            trimOrEmpty(raw.eventId()),
            trimOrEmpty(raw.paymentId()),
            trimOrEmpty(raw.accountId()),
            Instant.parse(trimOrEmpty(raw.occurredAt())),
            Long.parseLong(trimOrEmpty(raw.amountVnd())),
            trimOrEmpty(raw.status()).toUpperCase(Locale.ROOT)
        );
    }

    static boolean valid(Payment p) {
        return !p.eventId().isEmpty()
            && !p.paymentId().isEmpty()
            && !p.accountId().isEmpty()
            && p.amountVnd() > 0
            && (p.status().equals("PAID") || p.status().equals("PENDING"));
    }

    static Map<String, Payment> deduplicate(List<Payment> payments) {
        Map<String, Payment> uniqueByEvent = new LinkedHashMap<>();
        for (Payment payment : payments) {
            Payment prior = uniqueByEvent.putIfAbsent(payment.eventId(), payment);
            // If two records share an eventId with different content, do not
            // arbitrarily pick one to include in business results.
            if (prior != null && !prior.equals(payment)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + payment.eventId()
                );
            }
        }
        return uniqueByEvent;
    }

    public static void main(String[] args) {
        List<RawPayment> input = List.of(
            new RawPayment("E101", "P01", "A",
                "2026-11-29T10:00:10Z", "120000", "PAID"),
            new RawPayment("E102", "P02", "A",
                "2026-11-29T10:00:50Z", "80000", "PAID"),
            new RawPayment("E103", "P03", "B",
                "2026-11-29T10:01:03Z", "50000", "PAID"),
            new RawPayment("E102", "P02", "A",
                "2026-11-29T10:00:50Z", "80000", "PAID"),
            new RawPayment("E104", "P04", "A",
                "2026-11-29T10:01:25Z", "70000", "PENDING"),
            new RawPayment("E105", "P05", "B",
                "2026-11-29T10:01:40Z", "-10000", "PAID")
        );

        // 1. Normalize. Parse errors go to quarantine.
        List<Payment> normalized = new ArrayList<>();
        List<String> quarantine = new ArrayList<>();
        for (RawPayment raw : input) {
            try {
                normalized.add(normalize(raw));
            } catch (RuntimeException ex) {
                quarantine.add(raw.eventId() + ": parse failed");
            }
        }

        // 2. Validate. Parseable data can still violate business rules.
        List<Payment> validPayments = new ArrayList<>();
        for (Payment p : normalized) {
            if (valid(p)) {
                validPayments.add(p);
            } else {
                quarantine.add(p.eventId() + ": invalid payment");
            }
        }

        // 3. Filter. PENDING is valid but outside this metric.
        List<Payment> paid = validPayments.stream()
            .filter(p -> p.status().equals("PAID"))
            .toList();

        // 4. Dedup. Duplicate E102 is retained once.
        Map<String, Payment> unique = deduplicate(paid);

        // 5. Join with unique reference snapshot by accountId.
        Map<String, String> segmentByAccount = Map.of(
            "A", "Retail", "B", "Wholesale"
        );
        List<EnrichedPayment> enriched = unique.values().stream()
            .map(payment -> {
                String segment = segmentByAccount.get(payment.accountId());
                if (segment == null) {
                    throw new IllegalStateException(
                        "Missing segment: " + payment.accountId()
                    );
                }
                return new EnrichedPayment(payment, segment);
            })
            .toList();

        // 6. Aggregate by event time, UTC minute.
        // Math.addExact detects long overflow instead of silently wrapping.
        Map<WindowKey, Long> totals = enriched.stream()
            .collect(Collectors.groupingBy(
                ep -> new WindowKey(
                    ep.payment().accountId(),
                    ep.segment(),
                    ep.payment().occurredAt()
                        .truncatedTo(ChronoUnit.MINUTES)
                ),
                Collectors.reducing(
                    0L,
                    ep -> ep.payment().amountVnd(),
                    Math::addExact
                )
            ));

        // 7. Demo prints results; production uses an idempotent sink.
        System.out.printf(
            "raw=%d normalized=%d valid=%d paid=%d unique=%d "
                + "enriched=%d windows=%d quarantined=%d%n",
            input.size(), normalized.size(), validPayments.size(),
            paid.size(), unique.size(), enriched.size(),
            totals.size(), quarantine.size()
        );
        totals.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<WindowKey, Long> e) ->
                    e.getKey().minuteStartUtc())
                .thenComparing(e -> e.getKey().accountId()))
            .forEach(e -> System.out.printf(
                "%s | %s | %s | %d%n",
                e.getKey().accountId(),
                e.getKey().segment(),
                e.getKey().minuteStartUtc(),
                e.getValue()
            ));
    }
}
~~~

Expected output:

~~~text
raw=6 normalized=6 valid=5 paid=4 unique=3 enriched=3 windows=2 quarantined=1
A | Retail | 2026-11-29T10:00:00Z | 200000
B | Wholesale | 2026-11-29T10:01:00Z | 50000
~~~

### 7.1. Intentional Limitations of the Sample Code

- `java.util.stream.Stream` here processes **bounded collections inside one JVM**. It does not automatically provide offsets, checkpoints, backpressure, watermarks, or exactly-once guarantees in streaming systems.
- This is a **single data snapshot**: all events are already present in the input. The code does not handle **late-arriving data, transaction update revisions, or refunds**. Those require business contracts and additional state.
- `normalize` and `valid` are separated so learners clearly see **parsing/type conversion** versus **validation**. With production data, errors must preserve source metadata and detailed error codes per policy rather than just creating a message string.
- Deduplication uses an **in-memory single-run map**. Surviving restarts requires durable state storage and appropriate deduplication key retention.
- The example **aborts the job** if two deliveries share an ID with different payloads or if a join misses a mapping. A production pipeline normally routes those records to quarantine or emits alerts per approved policy.
- Results are **printed to stdout**, not written to a real sink. When writing to a sink, define keys, revisions, transactions, retries, and duplicate-write handling.
- The code joins `segment` from a current snapshot. If business rules require **customer segment at transaction time**, the reference table must support time-effective versions.
- For groups with millions of events, manage overflow, state size, and partitioning; `Math.addExact` catches overflow but does not itself expand the numeric range.

The key takeaway is that **the recipient of each list does not have to guess which checks the list has already passed**. Explicit boundary names and invariants enable local testing, clear ownership, and faster bug detection.

## 8. How Contracts Differ Across Batch, Micro-Batch, and Streaming

**Business contracts** for `PAID`, `amountVnd`, dedup, joins, and windows should stay unified; **execution contracts** add guarantees specific to each runtime mode.

| Topic | Batch | Micro-batch | Continuous Streaming |
| --- | --- | --- | --- |
| Input scope | Clearly pinned snapshot/files/partitions | Incoming stream split into small batches | Potentially unbounded event stream |
| Processing boundary | One job over a bounded set | Run with batch ID and offsets | Events + continuously updated state |
| Dedup | Can hold ID set per job or query | Dedup state must persist across batches | Durable state across events/restarts |
| Join | Snapshot or pinned reference table | Both sides may land in different batches | Temporal/stream-stream join with state retention |
| Window | Computed on snapshot with time range | Business window may span micro-batches | Watermarks, window state, late events |
| Recovery | Rerun job/partition from fixed source | Replay batch from checkpoint/offset | Replay event log + restore state |
| Sink write | Versioned write or safe partition replace | Consistent upsert/transaction and checkpoint | Idempotent sink or transactions per platform capability |

### 8.1. Do Not Confuse Execution Batches with Business Windows

A micro-batch processes a group of messages **received during an operational interval**, such as 2 seconds. Business window `[10:00, 10:01)` groups events by **occurredAt**. One business window can receive events from multiple micro-batches; one micro-batch can likewise span multiple event-time minutes.

When writing totals after each micro-batch, the sink stage must know whether the output is an **accumulated value to upsert** or a **delta to add**. Confusing the two creates subtle double-counting bugs.

### 8.2. Metadata Used to Maintain Consistency in Distributed Runs

Consider at least:

- **`sourcePartition` / `sourceOffset` / `snapshotId`:** uniquely identifies the range read.
- **`eventId`, `paymentId`, `revision`:** distinguishes duplicate deliveries from valid updates.
- **`eventTime`, `ingestedAt`, `processedAt`:** assigns windows and measures latency without mixing business time with arrival time.
- **`contractVersion` / `schemaVersion`:** applies the right transformation logic and validates after source format changes.
- **`checkpointId` / `batchId` / `runId` / `outputRevision`:** supports recovery, reconciliation, and output rewrites.

Not every piece of metadata needs to become a column in every final table; some can live in manifests, state, or lineage systems. However, **there must be a way to trace outputs back to the exact input range that contributed to them**.

### 8.3. Backpressure and Load Throttling

If the source emits **10,000 events/sec** while the pipeline only processes **7,000 events/sec**, backlog grows by roughly **3,000 events/sec** at sustained rates. A slow join stage or a single account with high transaction volume can create a bottleneck.

At each boundary, specify: queue limits, processing capacity, maximum batch size, scaling strategy for consumers/partitions, retry policy, and memory/state bounds. **Never drop financial data** to shed load unless the contract explicitly permits it. Growing lag and queue depth are direct signals to engage backpressure.

## 9. Designing Error Branches as First-Class Outputs

Drawing only a "happy path" arrow is insufficient. Each stage can have **multiple output ports**:

~~~mermaid
flowchart TD
    I["Stage input + source metadata"] --> C{"Validate against contract"}
    C -->|"Valid"| O["Success output"]
    C -->|"Permanent data error"| Q["Quarantine + reason"]
    C -->|"Transient dependency error"| R["Bounded retry + backoff"]
    R --> C
    R -->|"Retries exhausted"| F["Incident / failed batch"]
~~~

Examples:

| Cause | Appropriate Output | Automatic Retry? |
| --- | --- | --- |
| Malformed `occurredAt` | `ParseError` / quarantine | Generally no, unless source is fixed |
| Negative `amountVnd` under sample contract | `ValidationError` / quarantine | Do not retry inherently bad data |
| `PENDING` excluded from metric | Filtered count / observability branch | Not an error |
| Duplicate `eventId`, same payload | Dedup metric | Produces no additional output |
| Duplicate `eventId`, different payload | Conflict record / alert | Needs adjudication; do not pick randomly |
| Missing segment | Quarantine, wait for join, or `UNKNOWN` per contract | May wait if reference data arrives shortly |
| Sink timeout | Retry/backoff with write control | Yes, using idempotent mechanisms |
| Corrupted checkpoint | Fail/recover per state backend design | Never arbitrarily report success |

A quarantined record should capture **source position, error code, contract version, timestamp, and safe replay identifiers**. Avoid logging sensitive raw payloads wholesale; storing raw payloads and access rights must obey the system's data protection policy.

## 10. Testing Individual Contracts and End-to-End Pipelines

### 10.1. Per-Step Contract Tests

| Stage | Test Input | What to Verify |
| --- | --- | --- |
| Normalize | `amountVnd=" 80000 "`, timestamp with `Z` | Parses to 80000 and `Instant` |
| Normalize | `occurredAt="not-a-time"` | Routes to parse error without emitting invalid Payment |
| Validate | `amountVnd=-10000` | Quarantined, never reaches filter/aggregate |
| Filter | Valid `status=PENDING` | Excluded from metric, still counted in filtered metrics |
| Dedup | Two identical deliveries of E102 | Only one UniquePayment |
| Dedup | E102 same ID, different amount | Alert/conflict raised, no arbitrary choice |
| Join | A has exactly one segment | EnrichedPayment preserves amount and event time |
| Join | Account with two overlapping active segments | Does not duplicate rows; detects cardinality violation |
| Aggregate | E101 + E102 for A in same minute | Sum equals 200000 VND |
| Aggregate | E103 for B in minute 10:01 | Not mixed into minute 10:00 |
| Sink | Write succeeds then crash before checkpoint | Replay does not double-count |
| End-to-end | Six initial sample rows | 2 output rows, 1 invalid, 1 filtered, 1 duplicate |

**Contract tests** should rely only on guarantees that upstream actually commits to. If upstream allows `segment` to be missing, downstream cannot assert "segment always present" unless the join stage adds an explicit fallback policy.

### 10.2. End-to-End Invariants

Several crucial invariants:

1. **Exhaustive classification on 1:1/filter steps:** input = success + rejected/filtered/duplicate by reason, when every record traverses exactly one branch.
2. **Identifier preservation:** steps performing only normalization, validation, or enrichment must not alter `eventId` or `paymentId`.
3. **Conservation of eligible amounts:** after removing invalid, out-of-scope, and duplicate records, total eligible input amount equals total output amount if joins are 1:1 and no other monetary transform applies.
4. **Time-semantics preservation:** if a metric uses `eventTime`, every stage must preserve `occurredAt` or an equivalent converted value; never silently replace it with processing time.
5. **No join multiplication:** for a many-to-one join with unique reference keys, output count equals input count when all keys match.
6. **Consistent replay:** the same input snapshot, contract version, and reference data must yield the same final output; in streaming, checkpoint recovery must not double-count.
7. **Resource bounds:** stateful stages or 1:N expansions must have appropriate size bounds, TTLs, or backpressure policies.

### 10.3. Questions to Resolve Before Handing Off a Pipeline

- Are field names and semantics clear enough for consumers to distinguish **raw, normalized, and derived values**?
- Do we know **what one output record represents** after every step?
- Are identity keys, dedup keys, and business revision keys being conflated into a single key?
- How are dropped, invalid, or late records **counted, stored, and processed**?
- Can **counts and total values** be checked before and after joins or explodes?
- When a step changes schema, metrics, or calculations, have the contract version and downstream consumers been updated?
- If a worker stops between write and checkpoint, is there a way to verify and recover without losing or double-counting results?

## 11. Practice Exercises

**Exercise 1 — Identify grain.** A pipeline receives order JSON with an `items[]` array. Before `flatMap`, one record is one order; after `flatMap`, what is each record? What happens if you count orders using `count()` on the result?

**Answer:** After `flatMap`, each record is one **line item**. `count()` counts line items rather than orders, and orders with empty arrays may vanish. To count orders, count distinct parent keys or keep the order set separate.

**Exercise 2 — Clarify join contract.** A customer segment table has two effective versions for account A: Retail active before 10:00, Premium active from 10:00 onward. A transaction for A occurs at 10:00:10. Which segment should be selected?

**Answer:** If the contract requires **segment at transaction time**, select Premium via a temporal/as-of join, provided effective boundaries are defined precisely. If it requires current segment at run time, the answer depends on the designated reference snapshot. You cannot choose solely from the word "join".

**Exercise 3 — Check record counts.** There are 100 valid records, 7 filtered out, and 3 duplicate deliveries in the remainder; a many-to-one join has complete mappings. At most how many events reach the aggregate step?

**Answer:** **90** if the 7 excluded and 3 duplicate records are distinct counts tracked separately: `100 - 7 - 3 = 90`. A valid many-to-one join does not increase record count.

**Exercise 4 — Error outputs.** One record has `amountVnd="xyz"`, and another has `amountVnd="-100"`. Do they fail at the same stage?

**Answer:** Not necessarily. `"xyz"` fails at **normalize/parse** because it cannot be parsed as an integer; `"-100"` parses cleanly yet fails **validation** for violating positive amount under the sample contract.

**Exercise 5 — Late events.** After emitting the 10:00 minute result, the system receives a new PAID transaction with `occurredAt=10:00:45`. What must be defined before adding this to the pipeline?

**Hint:** Watermark and late-event policy; state retention duration; preliminary vs. finalized states; ability to revise totals; output revisions and idempotent sinks; reconciliation if the event arrives past allowed lateness.

**Exercise 6 — Design review.** A stage doc only states "Input: payments; Output: payments cleaned". Add at least five missing details.

**Hint:** Schema and currency unit; input/output grain; `eventId`/`paymentId` keys; normalization and validation rules; postconditions; cardinality; error branches; lineage metadata; version; time semantics and test cases.

---

**Takeaway:** Reliable flow design starts by stating explicitly **what data each stage accepts, what it returns, which invariants it preserves, and how anomalous records are handled**. When schema, grain, keys, time, cardinality, state, and recovery are written into contracts, normalization, filtering, transformation, joining, and aggregation can be verified independently, connected safely, and operated reliably in DATA_PROCESSING.

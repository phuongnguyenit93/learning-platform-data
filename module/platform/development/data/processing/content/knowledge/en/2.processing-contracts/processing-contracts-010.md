# Documenting Data Assumptions and Out-of-Contract Cases

> **Chapter:** Processing Contracts  
> **Module:** DATA_PROCESSING  
> **Focus:** Explicitly document input assumptions, output commitments, how out-of-contract cases are detected, and handling decisions so pipelines can be verified, operated, and evolved safely.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **assumptions**, **data contract rules**, **invariants**, and **out-of-contract cases**.
2. Document assumptions covering schema, types, nulls, units, keys, uniqueness, ordering, timestamps, quality, and reference data.
3. Specify policies for out-of-contract data: reject, quarantine, retry, halt processing, reprocess, or migrate to another contract version.
4. Write input/output example tables and reconciliation metrics proving consistent pipeline behavior.
5. Practice contract enforcement using Java 17, Collections, and the Stream API; recognize additional requirements for batch, streaming, or distributed execution.

## 1. Why Document Assumptions?

A pipeline may execute **normalize → filter → transform → join → group → aggregate**. Every stage makes implicit decisions:

- Is a CSV row missing quantity **dropped**, **filled with 0**, or **flagged as an error**?
- Are two records sharing `eventId` a **redelivery of the same event** or a **data conflict**?
- Does price `"5,000"` mean **five thousand** or **five point zero**? Is the currency VND or USD?
- Is a product code missing from the catalog bad data or a lagging catalog sync?
- Should an event arriving after report cutoff alter previously published results?

Without a contract, two engineers can write code that runs cleanly yet outputs **two different total revenues**.

A processing contract aligns the **producer**, **pipeline (consumer/processor)**, and **downstream consumer**: which data is supported, how fields are interpreted, what results mean, and what the system does upon violation.

~~~mermaid
flowchart LR
    A["Producer: input data"] --> B["Validate contract"]
    B -->|Valid| C["Normalize, filter, transform, join"]
    C --> D["Group and aggregate"]
    D --> E["Sink: results + metadata"]
    B -->|Out-of-contract| F["Classify error"]
    F --> G["Quarantine / request source fix"]
    F --> H["Conditional retry / halt"]
    C -->|Processing or dependency error| H
    E --> I["Reconcile and monitor"]
    G --> I
    H --> I
~~~

**Core principle:** A contract enables **intentional detection and handling**. Choosing defaults silently, dropping records quietly, or coercing types implicitly are **business decisions** that must be declared openly.

## 2. Distinguishing Four Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Assumption** | A condition the design relies upon, needing confirmation from the data owner | “Each transaction keeps a stable `eventId` across redeliveries” |
| **Contract rule** | A confirmed rule clearly stated so it can be verified | “`eventId` is required, non-empty, and identifies a sale event” |
| **Invariant** | A property that must always hold at a stage or in the output | “A valid `eventId` contributes to revenue at most once” |
| **Out-of-contract** | An input, operational scenario, or request outside the committed scope | “Receiving a `REFUND` event in a pipeline supporting only `SALE`” |

An **unconfirmed assumption** should never be presented as a committed source guarantee. In design docs, every key assumption needs **confirmation status, an owner, and a verification method**. Once confirmed, an assumption can become a contract rule or boundary.

An out-of-contract case also **does not automatically mean bad data**. For instance, `REFUND` may be completely valid in the broader sales platform while sitting outside **the scope of pipeline v1, which sums sale transactions only**. Solutions include routing to a refund pipeline or releasing a new contract version.

## 3. Categories of Assumptions to Clarify

Before writing a single `filter()` or `groupingBy()`, review these categories:

| Category | Common assumption | Consequence if assumption fails |
| --- | --- | --- |
| **Source & scope** | Data contains completed transactions only; no drafts | Revenue includes unconfirmed transactions |
| **Schema & version** | Required fields exist and schema version is supported | Parser misreads fields or rejects valid data |
| **Types & encoding** | Quantity is a decimal integer; strings are UTF-8 | Wrong type conversion, parse failure, or garbled text |
| **Null / missing / empty** | `eventId`, `sku`, `occurredAt` always carry values | NPEs, blank keys, or untraceable outputs |
| **Units / precision** | Prices stored as integer VND; temperatures in °C | Aggregation error from unit mismatch or rounding |
| **Normalization** | SKU codes are case-insensitive; event IDs are case-sensitive | Keys accidentally merged or split |
| **Keys & uniqueness** | `eventId` stays unchanged on retry | Same event counted twice |
| **Ordering** | Events for an `orderId` follow logical or keyed sequence order | Wrong state when arriving out of order |
| **Time & timezones** | Timestamps carry explicit offsets and normalize to UTC | Wrong business day or reporting window |
| **Late data** | Records may arrive after occurrence; cutoff policy exists | Dropped events or uncontrolled report mutations |
| **Joins & reference data** | SKU exists in the right catalog version | Dropped products, wrong prices, or wrong categories |
| **Replay & delivery** | Source may redeliver records on retry | Double-counting if sink is not idempotent |
| **Scale / distribution** | Key counts, event rates, error rates stay within bounds | OOM, hot-key bottlenecks, growing backlogs |
| **Outputs & freshness** | Downstream accepts provisional outputs or only final ones | Misleading dashboards or unawareness of missing data |
| **Recovery / operations** | Records and checkpoints can be re-read on failure | Impossible to reconcile or reprocess |

### 3.1. Being Precise About Null, Absent, and Default Values

These three payloads can carry distinct meanings:

~~~json
{"quantity": null}
{}
{"quantity": 0}
~~~

- `null`: field is present without a value.
- **Absent:** source omitted the field altogether.
- `0`: source supplied the numeric value zero.

**Never default all three to 0** unless the business explicitly confirms that rule. For sales volume, `quantity = 0` may be invalid; for inventory snapshots, `0` can be valid and critical.

### 3.2. Every Assumption Needs Verification Evidence

A useful assumptions table records:

| ID | Statement | Status | Confirmer | Verification method |
| --- | --- | --- | --- | --- |
| A-01 | `eventId` is stable across retries | **Needs confirmation** | Producer owner | Replay identical event in test environment |
| A-02 | `unitPriceDong` is the price at time of sale | **Needs confirmation** | Payments business team | Reconcile against invoices and historical prices |
| A-03 | `sku` is case-insensitive | **Proposed** | Catalog owner | Check SKU naming standard |
| A-04 | Every timestamp includes an explicit timezone | **Needs confirmation** | Event source owner | Inspect schema and production samples |

These are **illustrative statuses**, not claims that any real system has verified them. While unconfirmed, flag the risk and decide whether launch is acceptable.

## 4. Contract Example v1: Aggregating Sales Revenue

Suppose pipeline `SALES_REVENUE_V1` processes only **completed sale events** (`SALE`). The goal is gross revenue by SKU over valid received events. This example focuses on processing and reconciliation, excluding refunds, discounts, and taxes.

### 4.1. Inputs and Scope

| Field | Type / representation | Constraint |
| --- | --- | --- |
| `eventId` | String | Required, non-empty; stable across retries; case-sensitive |
| `orderId` | String | Required, non-empty; one order may emit multiple events |
| `eventType` | String | This version supports only `SALE` |
| `sku` | String | Required; trim whitespace and uppercase with `Locale.ROOT` |
| `quantity` | Long integer as input string | Required; after parsing must be `> 0` |
| `unitPriceDong` | Long integer as input string | Required; non-negative; **VND**, price recorded at sale time |
| `occurredAt` | ISO-8601 timestamp string with offset | Required; parses to `Instant`; used as event time |

**Assumptions chosen for this illustration:**

1. Source emits `SALE` once the business recognizes the transaction; `ORDER_CREATED`, `REFUND`, and `CANCEL` are **excluded** in v1.
2. Each `eventId` represents one sale event. Identical redeliveries count once; same ID with different business payload is a **conflict**.
3. `orderId` is not the deduplication key: one order can contain multiple valid sale line events.
4. SKUs belong to a catalog version pinned for the run. Unit prices come from the **original event**, not current catalog prices.
5. Money is **integer VND**; record total = `quantity × unitPriceDong`; check overflow on multiplication and addition.
6. Arrival order does not alter **reconciled revenue totals** because sales only add amounts, yet deduplication, missing data, and conflicts still apply.
7. A batch has a bounded input scope; outputs only claim to cover **records within that batch**, not every event emitted externally.

In real systems, these assumptions must be confirmed by business and producer owners alongside contract versioning and compatibility plans.

### 4.2. Outputs and Invariants

Primary output is revenue by `sku` within batch scope, plus record counts:

- `accepted`: count of **unique** valid events included.
- `duplicate`: count of redeliveries with identical key and normalized payload.
- `quarantined`: count of out-of-contract or conflicting records stored for handling.
- `totalRevenueDong`: total revenue across all accepted SKUs.
- `contractVersion`, `batchId`, processing timestamp, and catalog source/snapshot should be attached in production for reproducibility and lineage.

Reconciliation invariant **for one batch and non-overlapping classification**:

\[
N_{\text{input}}=N_{\text{accepted}}+N_{\text{duplicate}}+N_{\text{quarantined}}
\]

In addition:

\[
\text{totalRevenueDong}
=\sum_{\text{unique valid events}}(\text{quantity}\times\text{unitPriceDong})
=\sum_{\text{SKU}}\text{revenueBySku}
\]

If the system supports refunds, model them explicitly with **their own contract version and rules** rather than turning `REFUND` records into sales with negative quantities.

## 5. Out-of-Contract Cases and Handling Policies

**Detecting** violations is not enough; each case needs an **action, retained context, reporting mechanism, and owner**.

| Case | Signal | Suggested initial action | Who handles it? |
| --- | --- | --- | --- |
| Missing required field | No `eventId` or `occurredAt` | **Quarantine**, record error code, request source fix | Producer |
| Wrong type / syntax | `quantity = "two"` or unparseable timestamp | **Quarantine**, retain original value with access control | Producer |
| Out of business domain | `quantity = 0` on `SALE` | **Quarantine**, do not substitute 1 | Business + producer |
| Unsupported event type | `eventType = REFUND` | **Route to supporting flow** or quarantine with code | Contract owner / downstream |
| Missing SKU reference | `sku = UNKNOWN` | **Quarantine/hold**, check catalog freshness | Catalog owner |
| Identical redelivery | Same `eventId`, identical normalized content | **Suppress duplicate effect**, increment duplicate metric | Pipeline |
| Duplicate ID, different content | Same `eventId`, different quantity or price | **Quarantine conflict**, notify reconciliation | Producer + business |
| Amount out of range | `quantity × unitPriceDong` overflows | **Reject record**, inspect data/numeric type | Business + pipeline |
| Aggregate out of range | Batch total overflows or inconsistent state | **Halt stage**, do not publish wrong totals | Pipeline/on-call |
| Auxiliary source unavailable | Network error fetching catalog | **Bounded retry with backoff**; escalate incident if persistent | Ops + auxiliary source owner |
| Late data | Event for an already closed reporting period | Follow **allowed lateness and adjustment policy** | Reporting business owner |
| Missing sequence or out-of-order | Unable to apply state update in order | **Bounded buffer**, flag gap, block incomplete state | Producer + pipeline |
| Unsupported new schema | Breaking field addition or semantic change | **Reject unknown version**, negotiate migration | Contract owner |
| Arrival rate exceeds capacity | Backlog steadily rising, buffers filling | **Backpressure/throttling**, durable buffering, or targeted scaling | Operations |

**Never collapse all errors into a single “skip” branch.** Invalid data, transient infrastructure failures, and valid late events are three distinct problems requiring distinct policies.

### 5.1. Distinguishing Actions

| Action | When appropriate | Conditions |
| --- | --- | --- |
| **Reject at ingress** | Producer can receive immediate feedback and fix | Return stable error codes; never falsely ack success |
| **Quarantine** | Need to keep bad records for inspection or later repair | Retain reason, reference ID, timestamp, version; protect sensitive data |
| **Logged skip** | Contract *explicitly permits* dropping a class of data without skewing results | Maintain counters and disclose scope transparently |
| **Retry with backoff** | Transient faults like connection timeouts | Bound retries, control load, ensure idempotency |
| **Fail fast / halt batch** | Overall output untrustworthy, e.g., global schema break or total overflow | Never publish partial output as official |
| **Reprocess / backfill** | Corrected data or late arrivals post-processing | Maintain lineage, versions, idempotency, and safe replacement |
| **Upgrade contract version** | New event types or fields need long-term support | Approvals, compatibility tests, and migration plan |

In streaming, quarantining a record does not mean it is resolved from a business perspective. Systems must track **received**, **classified**, **successfully applied**, and **awaiting repair**.

### 5.2. Be Careful with Retries

Retries only help recoverable faults: flaky networks, brief reference-service outages, transient contention. Retrying endlessly **cannot turn `quantity = "two"` into a valid integer**. Conversely, if a write succeeded before the worker lost connection awaiting acknowledgment, retrying can double-count revenue unless protected by idempotency keys or proper transactions.

### 5.3. Precedence Rules When Multiple Errors Occur Together

A single record might simultaneously have bad `quantity`, missing `occurredAt`, and an unknown `sku`. The contract should specify **validation order** and reporting style:

- **Fail-first:** report the first violation per fixed check order; simple and fast.
- **Collect-all:** gather every safely detectable violation; convenient for producers fixing multiple issues at once.

Both are valid when consistent. Never let `HashMap` iteration order or parallel worker races decide which error code gets reported.

## 6. Example Inputs, Classification, and Outcomes

Suppose a batch has **9 records**, using a fixed SKU catalog containing `PEN` and `BOOK`. VND prices come inside each event.

| Record | Key contents | Classification | Reason |
| ---: | --- | --- | --- |
| 1 | `S-001, SALE, pen, qty=2, price=5000` | Accepted | Normalized `pen` to `PEN` |
| 2 | `S-002, SALE, BOOK, qty=1, price=20000` | Accepted | Valid |
| 3 | `S-002` redelivered identically | Duplicate | Not counted again |
| 4 | `S-003, SALE, PEN, qty=0` | Quarantine | `INVALID_QUANTITY` |
| 5 | `S-004, REFUND, PEN` | Quarantine | `UNSUPPORTED_EVENT_TYPE` |
| 6 | `S-005, SALE, UNKNOWN` | Quarantine | `UNKNOWN_SKU` |
| 7 | `S-006, SALE, PEN`, malformed timestamp | Quarantine | `INVALID_EVENT_TIME` |
| 8 | `S-007, SALE, PEN, qty=3, price=5000` | Accepted | Valid |
| 9 | `S-001` resent with `qty=4` | Quarantine | `EVENT_ID_CONFLICT` |

After classification:

| Metric | Value |
| --- | ---: |
| Total input records | **9** |
| Unique valid events | **3** |
| Duplicate records | **1** |
| Quarantined records | **5** |
| `BOOK` revenue | **20,000 VND** |
| `PEN` revenue | **25,000 VND** |
| **Total revenue** | **45,000 VND** |

Reconciliation check: **9 = 3 + 1 + 5** and **45,000 = 20,000 + 25,000**. Quarantining does not mean official enterprise revenue is certainly 45,000 VND: it is the **result over valid v1 events in this batch**; pending repairs and other event types may trigger later adjustments per contract.

## 7. Java 17: Implementing Contract Validation at Pipeline Ingress

The example below uses **Java Collections and the Stream API** to validate, normalize, deduplicate, look up the SKU catalog, group, and sum revenue. It runs on **Java 17 or newer**, with illustrative data defined inline.

Save as **ProcessingContractDemo.java**:

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ProcessingContractDemo {
    // Raw: preserves source strings to classify parse errors.
    record RawEvent(
        String eventId, String orderId, String eventType, String sku,
        String quantity, String unitPriceDong, String occurredAt
    ) {}

    // Sale: validated and normalized data.
    record Sale(
        String eventId, String orderId, String sku, String category,
        long quantity, long unitPriceDong, Instant occurredAt
    ) {}

    record Rejection(String eventId, String reason) {}

    static String required(String value, String reason) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(reason);
        }
        return value.trim();
    }

    static long readLong(String raw, String missingReason, String invalidReason) {
        String text = required(raw, missingReason);
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(invalidReason);
        }
    }

    static Sale validateAndNormalize(
        RawEvent raw, Map<String, String> categoryBySku
    ) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_RECORD");
        }

        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String orderId = required(raw.orderId(), "MISSING_ORDER_ID");
        String type = required(raw.eventType(), "MISSING_EVENT_TYPE")
            .toUpperCase(Locale.ROOT);
        if (!type.equals("SALE")) {
            throw new IllegalArgumentException("UNSUPPORTED_EVENT_TYPE");
        }

        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        String category = categoryBySku.get(sku);
        if (category == null) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = readLong(
            raw.quantity(), "MISSING_QUANTITY", "INVALID_QUANTITY_FORMAT");
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = readLong(
            raw.unitPriceDong(), "MISSING_PRICE", "INVALID_PRICE_FORMAT");
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAt(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }

        return new Sale(id, orderId, sku, category, qty, price, time);
    }

    public static void main(String[] args) {
        // Catalog snapshot pinned for one batch.
        Map<String, String> categoryBySku = Map.of(
            "PEN", "VAN_PHONG_PHAM",
            "BOOK", "SACH"
        );

        List<RawEvent> input = List.of(
            new RawEvent("S-001", "O-01", "SALE", " pen ", "2",
                "5000", "2026-11-01T09:01:00Z"),
            new RawEvent("S-002", "O-02", "SALE", "BOOK", "1",
                "20000", "2026-11-01T09:02:00Z"),
            new RawEvent("S-002", "O-02", "SALE", "BOOK", "1",
                "20000", "2026-11-01T09:02:00Z"),
            new RawEvent("S-003", "O-03", "SALE", "PEN", "0",
                "5000", "2026-11-01T09:03:00Z"),
            new RawEvent("S-004", "O-04", "REFUND", "PEN", "1",
                "5000", "2026-11-01T09:04:00Z"),
            new RawEvent("S-005", "O-05", "SALE", "UNKNOWN", "1",
                "5000", "2026-11-01T09:05:00Z"),
            new RawEvent("S-006", "O-06", "SALE", "PEN", "1",
                "5000", "2026-13-01T09:06:00Z"),
            new RawEvent("S-007", "O-07", "SALE", "PEN", "3",
                "5000", "2026-11-01T09:07:00Z"),
            new RawEvent("S-001", "O-01", "SALE", "PEN", "4",
                "5000", "2026-11-01T09:01:00Z")
        );

        Map<String, Sale> accepted = new LinkedHashMap<>();
        List<Rejection> quarantined = new ArrayList<>();
        int duplicates = 0;

        for (RawEvent raw : input) {
            try {
                Sale sale = validateAndNormalize(raw, categoryBySku);
                Sale previous = accepted.putIfAbsent(sale.eventId(), sale);
                if (previous != null) {
                    if (previous.equals(sale)) {
                        duplicates++;
                    } else {
                        quarantined.add(new Rejection(
                            sale.eventId(), "EVENT_ID_CONFLICT"));
                    }
                }
            } catch (IllegalArgumentException ex) {
                quarantined.add(new Rejection(
                    raw == null ? "<null>" : raw.eventId(),
                    ex.getMessage()));
            }
        }

        // Aggregate after validation and deduplication.
        Map<String, Long> revenueBySku = accepted.values().stream()
            .collect(Collectors.toMap(
                Sale::sku,
                sale -> Math.multiplyExact(
                    sale.quantity(), sale.unitPriceDong()),
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        long totalDong = revenueBySku.values().stream()
            .reduce(0L, (a, b) -> Math.addExact(a, b));

        // Verify invariants; never publish results if reconciliation fails.
        if (input.size() != accepted.size() + duplicates + quarantined.size()
                || accepted.size() != 3 || duplicates != 1
                || quarantined.size() != 5 || totalDong != 45000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, dong) ->
            System.out.printf("%s=%d VND%n", sku, dong));
        System.out.printf("input=%d accepted=%d duplicates=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicates, quarantined.size());
        System.out.println("total=" + totalDong + " VND");

        Map<String, Long> reasons = quarantined.stream()
            .collect(Collectors.groupingBy(
                Rejection::reason, TreeMap::new, Collectors.counting()));
        reasons.forEach((reason, count) ->
            System.out.printf("quarantine.%s=%d%n", reason, count));
    }
}
~~~

Run:

~~~bash
javac ProcessingContractDemo.java
java ProcessingContractDemo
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
quarantine.UNKNOWN_SKU=1
quarantine.UNSUPPORTED_EVENT_TYPE=1
~~~

### 7.1. What the Example Clarifies

- `RawEvent` keeps source strings to catch type errors and emit error codes; `Sale` holds validated data.
- `required()` separates missing/blank required fields from valid values; the program **never silently coerces null to 0**.
- `sku` normalizes with `Locale.ROOT`; `eventId` only trims whitespace and **remains case-sensitive** per the example contract.
- `Instant.parse()` requires timestamps parseable with offsets; never guess a timezone when missing.
- `categoryBySku` serves as reference data to **look up/join category** and verify SKU existence; unit price still comes from the sale record.
- `putIfAbsent()` ensures each valid `eventId` contributes once; `.equals()` separates identical replays from conflicting payloads.
- `Math.multiplyExact()` and `Math.addExact()` catch overflow instead of silently wrapping around.
- `reasons` supplies counts by **error code** for reconciliation and fixing source data.

### 7.2. Limitations to Disclose

The code runs **an in-memory batch**, suitable for illustrating clauses. It does **not** yet provide durable quarantine storage, monitoring, checkpoints, error-rate threshold gating, or sink transactions. In real systems:

- If an event replays after a restart, in-memory `accepted` is gone; use durable state, sink idempotency keys, or consistent transactions.
- The catalog is assumed fixed for one run; when reference data changes, version or snapshot it for reproducibility.
- `Sale.equals()` compares normalized fields including joined `category`. That comparison holds only under the same catalog version; production systems should define a **canonical business fingerprint of the original event** independent of mutable enrichment attributes.
- Never treat `quarantined` solely as a count: persist IDs/correlation, payload or secure reference, reason, timestamp, version, and remediation status.
- If records replay across runs or events are dropped upstream, **single-batch** invariants do not prove complete sales coverage.
- `Instant.parse()` validates **syntax**; constraints like not-too-far-in-the-future, not-too-old, or belonging to the right period require dedicated rules.
- `Long.parseLong()` accepts Java integer representations (including `+` signs); if the contract strictly allows unsigned ASCII digits only, add regex validation before parsing.

**Important:** Never compute revenue over the three valid events and mark all remaining records as done. Quarantined records need their own lifecycle and business resolution.

## 8. How Batch, Streaming, and Distributed Change Contract Execution

A clear contract must preserve **data semantics** across different execution modes.

| Factor | Batch | Streaming | Distributed |
| --- | --- | --- | --- |
| **Data scope** | Batch ID, snapshot, period, and cutoff time | Continuous events, windows, progress state | Partitioning data/keys across multiple nodes |
| **Uniqueness** | Deduplicate within batch, reconcile across periods if needed | Maintain state or idempotent sink writes across retries | Maintain consistent idempotency keys across workers |
| **Ordering** | Can group/sort before applying | Needs per-key rules, buffers, and gap handling when order matters | Key partitioning and state movement must preserve logic |
| **Latency & freshness** | Batch completion time, data period covered | Event-to-publish, ingest-to-publish, consumer lag, watermarks | Measure network, partition routing, and sink latency |
| **Out-of-contract errors** | Fail batch or quarantine per record per policy | Dead-letter/quarantine, retries, never block an entire partition forever | Aggregate and reconcile error counts across all nodes |
| **Recovery** | Controlled reruns, versioned output writes | Checkpoints, replays, state TTL, result updates | Recover state and consistent sink writes after node failure |
| **Resources** | Batch size, RAM, I/O | State size, buffers, backpressure | Key distribution, skew, CPU/network, shuffle |

For instance, reprocessing past-day events in **batch** is easy to control by creating a report per `batchId` and replacing the prior version. In **streaming**, a late old event can modify an already emitted window, requiring **watermarks, allowed lateness, and revision emissions**. In **distributed processing**, a duplicate `eventId` landing on two workers must still be counted once when the contract demands it.

### 8.1. Impact on Throughput, Latency, and Resources

Stricter contract policies often require more state and extra checks:

- Retaining `eventId` longer catches late replays, yet increases state size and checkpoint cost.
- Waiting for catalog synchronization improves join accuracy, yet can raise publication latency.
- Buffering out-of-order events preserves keyed logic, yet consumes RAM/disk; permanent gaps need limits and exception paths.
- Quarantining bad records and continuing keeps throughput flowing for good records, yet downstream must know outputs cover **accepted records only**, not all source events.

Never cite **high processing speed** as proof that a pipeline meets its contract. Measure correctness, latency, throughput, and resource usage together.

## 9. Lifecycle of Managing Assumptions and Exceptions

Contracts must evolve when sources, business rules, or pipeline designs change. A practical lifecycle:

~~~mermaid
flowchart LR
    A["Discover assumption"] --> B["Document condition & risk"]
    B --> C["Confirm with owner"]
    C --> D["Assign version + validation rules"]
    D --> E["Monitor & reconcile"]
    E --> F{"Violation / change?"}
    F -->|Yes| G["Classify, fix source, or bump contract"]
    G --> C
    F -->|No| E
~~~

In contract documentation, every major rule should carry:

| Field | Meaning |
| --- | --- |
| `contractId` / `version` | Name and active version |
| `owner` | Person or team authorized to confirm data semantics |
| `assumptionId` | Assumption ID linking discussions and decisions |
| `status` | Proposed, Confirmed, Rejected, or Deprecated |
| `rule` | Testable condition without vague phrasing |
| `evidence` | Schema, tests, sample data, or producer confirmation |
| `violationCode` | Stable error code for violation scenarios |
| `action` | Reject, quarantine, retry, fail, or reprocess |
| `destination` | Where invalid data and processing outputs go |
| `metrics` | Counts, rates, error age, fix time, output impact |
| `compatibility` | Rules when the producer moves to a new version |
| `changeLog` | Date, rationale, approver, and effective scope |

### 9.1. Example Clause Specification

~~~yaml
contractId: SALES_REVENUE
version: 1
ruleId: S-DEDUP-001
owner: sales-data-owner
rule: "Within v1 scope, eventId uniquely identifies a SALE event."
condition: "eventId non-empty; stable across retries."
onExactReplay: "Do not recount; increment duplicate_count."
onConflictingReplay: "Quarantine; record EVENT_ID_CONFLICT."
verification:
  - "Replay same eventId with identical payload."
  - "Replay same eventId with altered quantity."
  - "Restart consumer and replay events."
metrics:
  - accepted_count
  - duplicate_count
  - quarantine_count
  - conflict_count
status: proposed
~~~

This is an **illustrative template** for design docs, not a mandatory schema for any specific tool. `owner` and `status` are illustrative placeholders to replace once confirmed.

### 9.2. Compatible vs. Breaking Changes

If a producer adds an optional `sourceChannel` field: likely compatible if consumers do not depend on field order and ignore unknown fields. Changing `unitPriceDong` from integer VND to **cents or USD**, or changing how `eventId` is generated, can silently break calculations even though field names stay identical.

Therefore, when changing a contract:

1. Document the **new meaning** and affected versions.
2. Assess the producer and all downstream consumers, including reports and backfill jobs.
3. Provide sample data and compatibility tests for old/new versions.
4. Define cutover dates, parallel run plans, and reconciliation procedures.
5. Never silently accept new data types or event types by default without valid rules.

## 10. Verifying Contracts with Practical Scenarios

A verification suite should test both valid paths and **out-of-contract paths**:

| Scenario | Expected result |
| --- | --- |
| Valid `SALE` event | Accepted; revenue counted once |
| `sku = " pen "` | Normalized to `PEN` if contract permits |
| `eventId` null or whitespace-only | Quarantined with missing event ID code |
| `quantity = "abc"` | Quarantined parse error; not coerced to 0 |
| `quantity = 0` | Quarantined `INVALID_QUANTITY` |
| `eventType = REFUND` in v1 pipeline | Routed/quarantined; excluded from `SALE` revenue |
| SKU missing from catalog | Quarantined/held for catalog update per policy |
| Identical event redelivery | Increments duplicate; revenue unchanged |
| Same `eventId` with different payload | Flags conflict; never blindly takes later record |
| Multiplication or sum overflow | Never publishes corrupted totals |
| Timestamp missing timezone or invalid syntax | Rejected per time rules |
| Late data past allowed window | Tagged per correction/cutoff policy |
| Consumer restarts after sink write | Replay does not double-apply effects |
| High data error rate | Triggers alerts per threshold and reporting policy |
| Producer changes schema/currency unit | Incompatible version detected, never silently computed |

### Recommended Operational Metrics

| Metric | Purpose |
| --- | --- |
| `input_count`, `accepted_count` | Total received vs. applied |
| `duplicate_count`, `conflict_count` | Distinguishes normal retries from key conflicts |
| `quarantine_count` and `quarantine_by_reason` | Tracks error categories, frequency, and trends |
| `quarantine_oldest_age` | Shows how long unresolved error data sits |
| `reference_lookup_miss_rate` | Monitors catalog join misses |
| `event_to_publish_latency` / `consumer_lag` | Confirms freshness requirements are met |
| `replay_count`, `checkpoint_age`, `recovery_time` | Verifies safety across crashes/restarts |
| `source_count_vs_accepted_and_exceptions` | Reconciles source records against applied outcomes |

Every metric must tie to a **scope and time window**. For example, today's daily error rate cannot be compared directly against cumulative `accepted` totals since system launch. Nor does `quarantine_count = 0` prove clean data if the pipeline fails to classify errors properly.

## 11. Self-Check

### Questions

1. A pipeline assumes `quantity` is always a positive integer, yet the producer sends `"2.5"`. Is this out-of-contract data or should it just round to 3? What should be done?
2. `eventId = "SALE-9"` arrives twice with identical content. How should the second arrival affect revenue and metrics?
3. Same `eventId`, but the second arrival has a different `unitPriceDong`. Why shouldn't you automatically keep the latest record?
4. A new SKU is absent from the catalog snapshot. When should you quarantine versus retry?
5. A program works cleanly with one worker, yet when deployed distributed, one event gets counted twice. Which assumption or invariant needs re-examination?
6. A daily report needs complete data, yet yesterday's events arrive after report cutoff. What decisions must the contract clarify?
7. If `input_count = 120`, `accepted_count = 100`, `duplicate_count = 5`, and `quarantine_count = 12`, does reconciliation pass? What should be done?
8. A new schema adds `discountDong` and changes revenue meaning to net-of-discount. Why can this be a breaking change?

### Suggested Answers

1. It is **out-of-contract** if the contract allows integers only. Quarantine or ask the producer to fix it; round only if the business approved rounding rules and tolerances.
2. Does not increase revenue; increments **`duplicate_count`** and preserves traceability metadata.
3. Same ID with different content may indicate a source bug or an undefined data edit. Flag a **`conflict`** and follow an authoritative correction/versioning process.
4. **Quarantine** when the SKU is genuinely invalid or has no enrichment policy. **Bounded retry** when reference data is temporarily unavailable/syncing and the contract allows waiting; still protect resources.
5. Inspect **idempotency keys, partitioning, durable deduplication state, retries, and sink writes**; the invariant “each valid event contributes once” must hold system-wide.
6. Specify **event time, timezone, allowed lateness, cutoff time, and report adjustment or republication rules**.
7. **Fails** because `100 + 5 + 12 = 117`, leaving 3 records unaccounted for. Trace unclassified states or counting bugs before publishing as complete.
8. Older consumers may still parse the schema without errors while misinterpreting the revenue formula, producing semantically inconsistent figures. Needs versioning and a migration plan.

## Key Takeaways

- **Assumptions must be documented, confirmed, and verified**; contract rules are enforceable specifications, and invariants are output properties to preserve.
- **Out-of-contract does not mean “discard”**: classify scenarios, handling rules, owners, and lineage paths.
- **Never impose implicit defaults** for nulls, type errors, currency units, timezones, duplicate keys, ordering, or late events.
- **Reconciliation is mandatory:** received counts must equal the sum of non-overlapping processing buckets, and aggregated totals must match accepted events.
- **V1 of a contract must define clear versions, scope, and exception behavior** so producers, pipelines, and downstream consumers can sign off together.
- When moving from Java Collections/Stream API in batch to **streaming or distributed execution**, preserve contract semantics while adding **durable state, idempotency, windows/watermarks, backpressure, checkpoints, retries, and end-to-end verification**.

In **DATA_PROCESSING**, documenting contracts gives every step—**normalization, filtering, transformation, joining, grouping, and aggregation**—an explicit rationale. A trustworthy pipeline can always explain **which data was processed**, **which data was not**, **why**, and **what the output means within its exact committed scope**.

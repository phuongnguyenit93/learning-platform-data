# Measuring Counts and Reasons for Dropped Records at Each Branch

> **Chapter:** Filtering and Routing  
> **Module:** DATA_PROCESSING  
> **Goal:** Design how to record counts of accepted, filtered, invalid, duplicate, too-late, and per-branch routed records; preserve exclusion reasons and reconcile without loss; apply across Java Collections, the Stream API, batch, streaming, and stateful distributed systems with time windows, backpressure, and recovery.

A payment-event pipeline might log "processed 1 million records", while the revenue table contains only 740 thousand valid records. The 260 thousand difference could be unpaid data, redeliveries, too-late transactions, formatting errors, or messages dropped before reaching the sink. Without measuring each **branch** and **reason**, you cannot tell whether data was excluded per contract or lost unintentionally.

This lesson builds a classifier with **transparent outputs** for every record, produces verifiable statistics, and connects those metrics to DATA_PROCESSING pipeline operations: normalization, filtering, transformation, joining, grouping, and aggregation in Java Collections/Stream API, then extending to batch, streaming, and distributed systems.

## 1. Business Problem: Why Are There 15 Rows Yet Only 4 Counted?

Suppose a source emits payment events. The pipeline must:

- Count only payment events with status **PAID**, a recognized product, a valid amount, an `eventId`, and an `eventTime`.
- For valid paid events, route amounts of **100.00 USD or more** to `HIGH_VALUE`; smaller amounts to `STANDARD`.
- Exclude `PENDING`, `CANCELLED`, and `FAILED` statuses from revenue under the illustrative contract.
- Never double-process an event re-sent by the source; if the same `eventId` has different contents, record a conflict.
- Route events before an illustrative cutoff to `TOO_LATE` for inspection; never silently add them to a closed window.
- Report both **per-branch counts** and **specific reasons**.

Verification dataset:

| # | eventId | productId | amountText | status | Event time (UTC) | Expected Outcome |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | E01 | SP1 | 150.00 | PAID | 09:11 | HIGH_VALUE |
| 2 | E02 | SP2 | 80.00 | PAID | 09:12 | STANDARD |
| 3 | E03 | SP1 | 20.00 | PENDING | 09:13 | FILTER_PENDING |
| 4 | E04 | SP2 | 30.00 | CANCELLED | 09:14 | FILTER_CANCELLED |
| 5 | E05 | SP1 | abc | PAID | 09:15 | INVALID_AMOUNT_FORMAT |
| 6 | E06 | *(blank)* | 11.00 | PAID | 09:16 | INVALID_MISSING_FIELD |
| 7 | E02 | SP2 | 80.00 | PAID | 09:12 | DUPLICATE_REPLAY |
| 8 | E02 | SP2 | 90.00 | PAID | 09:12 | CONFLICT_EVENT_ID |
| 9 | E07 | SP1 | 50.00 | PAID | 08:59 | TOO_LATE |
| 10 | E08 | SP3 | 60.00 | PAID | 09:17 | INVALID_PRODUCT |
| 11 | E09 | SP2 | 100.00 | PAID | 09:18 | HIGH_VALUE |
| 12 | E10 | SP1 | 99.99 | PAID | 09:19 | STANDARD |
| 13 | E11 | SP1 | 0 | PAID | 09:20 | INVALID_AMOUNT_RANGE |
| 14 | E12 | SP2 | 17.00 | FAILED | 09:20 | FILTER_FAILED |
| 15 | E13 | SP2 | 17.00 | ARCHIVED | 09:20 | INVALID_STATUS |

In this example, the fixed cutoff is **09:00 UTC on 2026-11-29**; currency is USD; only SP1 and SP2 exist in the valid catalog. The cutoff is an **illustrative rule for testing**, not the dynamic watermark model of all streaming systems.

Expected summary:

| Terminal Branch | Row Count | Meaning |
| --- | ---: | --- |
| HIGH_VALUE | 2 | Valid PAID, amount ≥ 100.00 |
| STANDARD | 2 | Valid PAID, amount less than 100.00 |
| FILTERED | 3 | Valid status excluded by business rules |
| INVALID | 6 | Schema/value error or `eventId` conflict |
| DUPLICATE | 1 | Valid event re-sent with identical payload |
| TOO_LATE | 1 | Event time before cutoff |
| **Total** | **15** | Each row lands in exactly one terminal branch |

The two accepted branches have 4 rows totaling **429.99 USD**, comprising SP1 = **249.99 USD** and SP2 = **180.00 USD**. Amounts from filtered, invalid, or too-late data **are not added to this report's total**.

## 2. Distinguishing Stage Counters from Terminal Branch Counters

Not all counters share the same meaning.

**Stage counters** show how many rows pass through a step: received, parsed, normalized, deduplicated, routed, written. The same record can be counted across **multiple stages** as it travels down a pipeline.

**Terminal branch counters** show the final classification outcome of each input row within the considered scope: `HIGH_VALUE`, `STANDARD`, `FILTERED`, `INVALID`, `DUPLICATE`, or `TOO_LATE`. When designed so **each row enters exactly one branch**, terminal counters sum to the input row count.

**Attempt counters** record every time the program receives/processes or writes a record, including retries. They can exceed unique logical events or unique source rows. Never add attempt counts into terminal counts without explaining the denominator.

Example:

~~~text
received_attempts = 16
raw_rows_in_snapshot = 15
terminal_classifications = 15
accepted_unique_paid = 4
~~~

If a worker re-receives a row after a crash, received attempts may be 16 even though the source snapshot holds only 15 rows. Counters chosen for reconciliation must state explicitly **whether they count logical records, source rows, or processing attempts**.

### Illustrating Stages and Branching Paths

~~~mermaid
flowchart TD
    A["15 input rows"] --> B["Parse + validate"]
    B -->|"Schema/value error"| I["INVALID"]
    B -->|"Valid"| C["Dedup by eventId"]
    C -->|"Replay"| D["DUPLICATE"]
    C -->|"Same ID, different payload"| I
    C -->|"New event"| E["Check cutoff"]
    E -->|"Too late"| L["TOO_LATE"]
    E -->|"In range"| F["Check status"]
    F -->|"PENDING/CANCELLED/FAILED"| X["FILTERED"]
    F -->|"PAID"| G{"amount ≥ 100?"}
    G -->|"Yes"| H["HIGH_VALUE"]
    G -->|"No"| S["STANDARD"]
~~~

This is a **one-terminal-branch-per-row** classification flow. Targets like audit logs or monitoring may receive **copies** of an event, yet those copies should not be counted as new source rows in the classification invariant.

## 3. Building a Meaningful Reason Vocabulary

Counting "rejected = 11" is not enough to investigate root causes. Every excluded row needs a stable, well-defined **reason code**.

| Outcome Group | Example Reason Code | Meaning | Common Action |
| --- | --- | --- | --- |
| Accepted | `ACCEPT_PAID_HIGH` | Valid PAID, amount ≥ threshold | Send to `HIGH_VALUE` branch |
| Accepted | `ACCEPT_PAID_STANDARD` | Valid PAID, amount below threshold | Send to `STANDARD` branch |
| Business filter | `FILTER_PENDING` | Unpaid transaction | Exclude from PAID report; optionally monitor status |
| Business filter | `FILTER_CANCELLED` | Cancelled transaction | Exclude per report contract |
| Business filter | `FILTER_FAILED` | Failed transaction | Exclude per report contract |
| Invalid data | `INVALID_MISSING_FIELD` | Missing key or required field | Quarantine, inspect source |
| Invalid data | `INVALID_AMOUNT_FORMAT` | Unparseable amount/scale violation | Quarantine |
| Invalid data | `INVALID_AMOUNT_RANGE` | Amount outside allowed domain | Quarantine |
| Invalid data | `INVALID_PRODUCT` | Product ID absent from allowed catalog | Quarantine or wait for reference per contract |
| Invalid data | `INVALID_STATUS` | Status outside published code set | Quarantine, check schema version |
| Invalid data | `INVALID_TIMESTAMP` | Unparseable event time | Quarantine |
| Conflicting data | `CONFLICT_EVENT_ID` | Same `eventId` with differing normalized content | Needs investigation/upstream correction |
| Redelivery | `DUPLICATE_REPLAY` | Same `eventId` and normalized content | Discard repeat effect |
| Late arrival | `TOO_LATE_FOR_REPORT` | Event outside finalized scope | Correction/reprocess stream or quarantine per policy |

**Separate "valid business filtering" from "invalid data".** `PENDING` may be completely valid yet outside the PAID revenue metric. A value `"abc"` that fails parsing is a data-quality error. Lumping both into `ERROR` triggers false alarms and obscures the true source error rate.

**Separate "replay" from "conflict".** Two messages with identical `eventId` and identical contents may be a normal at-least-once replay. Two differing contents with the same `eventId` usually violate the contract or require separate versioning logic. Treating both as duplicates and dropping them hides data bugs.

## 4. Pick One Primary Reason, Keep Secondary Findings When Needed

One row can simultaneously lack `productId`, have a malformed amount, and be too late. Incrementing **all three terminal reason counters** for one row causes total reasons to exceed error row counts. Decide how to measure:

**Approach A — One primary reason:** Establish a validation priority order. Each row gets one route and one primary reason. This is straightforward to reconcile over a dataset, especially when each record stops at the first failing check.

**Approach B — Multiple observed findings (all findings):** Collect a list of violations per row, e.g., `MISSING_PRODUCT` and `INVALID_AMOUNT`. One row still goes to **one terminal route**, yet carries multiple findings. Total findings can exceed `INVALID` row counts; never treat total findings as total rows.

| Counter Type | Can Occur Multiple Times per Row? | Used For |
| --- | --- | --- |
| Primary terminal reason | No | Reconciling row counts by outcome |
| Secondary validation finding | Yes | Multidimensional data-quality analysis |
| Stage passed/failed | Yes, across different steps | Monitoring pipeline conversion rates |
| Delivery attempt | Yes | Inspecting retries and infrastructure errors |
| Event delivery success | Depends on semantics; must define key and commit point | Tracking actual write outcomes |

This lesson's example priority order: **validate → dedup/conflict → check lateness → filter status → route PAID by threshold**.

Thus, a record with an unparseable timestamp whose `eventId` matches a valid record may be recorded as `INVALID_TIMESTAMP` rather than `DUPLICATE`. If you want "every repeated `eventId` recognized before parsing", change the order or define deduplication on envelope/raw IDs; that is **a different counting contract**, neither inherently right nor wrong.

## 5. Metadata That Must Accompany Routing Outcomes

A classified event should carry enough metadata for traceability:

| Field | Purpose |
| --- | --- |
| `eventId` | Identify logical events and replays |
| `source`, `partition`, `offset`, or `file/row` | Know where the record was read |
| `ingestionAt` and `eventTime` | Measure source lag, compare against cutoff/window |
| `schemaVersion` and `ruleVersion` | Explain which rule set classified the record |
| `route` | Selected terminal branch |
| `reasonCode` | Primary reason with stable value |
| `reasonDetails` | Controlled diagnostic info |
| `originalReference` | Reference to original payload or quarantined data |
| `decisionAt` | Timestamp when classification decision occurred |
| `batchId`/`windowId` | Scope used for reconciliation |

Never use `eventId`, customer email, payloads, or free-form exception messages containing user data as **metric labels**. Unbounded label values cause cardinality explosions and high memory usage in monitoring systems. Reason codes should come from a **finite, versioned set**, while event-level details belong in access-controlled logs/quarantine.

## 6. Java 17: Single-Branch Classification per Record

The following example runs on Java 17+. It includes:

- Records for raw events, normalized events, and final decisions.
- Validation of each field, product, and currency unit per the illustrative contract.
- Post-normalization deduplication by `eventId`, detecting conflicting payloads.
- Event-time cutoff check and `HIGH_VALUE`/`STANDARD` routing.
- Java Collections to hold within-batch state and the Stream API to count per branch, per reason, and sum amounts per product.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class FilteringRoutingMetricsDemo {
    enum Route {
        HIGH_VALUE, STANDARD, FILTERED,
        INVALID, DUPLICATE, TOO_LATE
    }

    enum Status {
        PAID, PENDING, CANCELLED, FAILED
    }

    record RawEvent(
        String eventId,
        String productId,
        String amountText,
        String statusText,
        String eventTimeText
    ) {}

    record Event(
        String eventId,
        String productId,
        BigDecimal amount,
        Status status,
        Instant eventTime
    ) {}

    record Decision(
        RawEvent raw,
        Route route,
        String reason,
        Event canonical
    ) {}

    static class BadData extends RuntimeException {
        BadData(String reason) {
            super(reason);
        }
    }

    static final Set<String> PRODUCTS =
        Set.of("SP1", "SP2");

    static final BigDecimal HIGH_THRESHOLD =
        new BigDecimal("100.00");

    // Fixed cutoff used solely for this batch example.
    static final Instant CUTOFF =
        Instant.parse("2026-11-29T09:00:00Z");

    static String required(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new BadData("INVALID_MISSING_FIELD");
        }
        return text.trim();
    }

    static Event parse(RawEvent raw) {
        if (raw == null) {
            throw new BadData("INVALID_NULL_RECORD");
        }

        String eventId = required(raw.eventId(), "eventId");
        String productId = required(raw.productId(), "productId");

        if (!PRODUCTS.contains(productId)) {
            throw new BadData("INVALID_PRODUCT");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(
                required(raw.amountText(), "amountText")
            ).setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException e) {
            throw new BadData("INVALID_AMOUNT_FORMAT");
        }

        if (amount.signum() <= 0) {
            throw new BadData("INVALID_AMOUNT_RANGE");
        }

        Status status;
        try {
            status = Status.valueOf(
                required(raw.statusText(), "statusText")
                    .toUpperCase(Locale.ROOT)
            );
        } catch (IllegalArgumentException e) {
            throw new BadData("INVALID_STATUS");
        }

        Instant eventTime;
        try {
            eventTime = Instant.parse(
                required(raw.eventTimeText(), "eventTimeText")
            );
        } catch (DateTimeParseException e) {
            throw new BadData("INVALID_TIMESTAMP");
        }

        return new Event(
            eventId, productId, amount, status, eventTime
        );
    }

    static Decision decide(
            RawEvent raw, Map<String, Event> seen) {
        Event event;

        try {
            event = parse(raw);
        } catch (BadData e) {
            return new Decision(raw, Route.INVALID,
                                e.getMessage(), null);
        }

        // Count replays on normalized data.
        Event first = seen.putIfAbsent(event.eventId(), event);
        if (first != null) {
            if (first.equals(event)) {
                return new Decision(
                    raw, Route.DUPLICATE,
                    "DUPLICATE_REPLAY", event
                );
            }
            return new Decision(
                raw, Route.INVALID,
                "CONFLICT_EVENT_ID", event
            );
        }

        if (event.eventTime().isBefore(CUTOFF)) {
            return new Decision(
                raw, Route.TOO_LATE,
                "TOO_LATE_FOR_REPORT", event
            );
        }

        return switch (event.status()) {
            case PAID -> {
                if (event.amount().compareTo(HIGH_THRESHOLD) >= 0) {
                    yield new Decision(
                        raw, Route.HIGH_VALUE,
                        "ACCEPT_PAID_HIGH", event
                    );
                }
                yield new Decision(
                    raw, Route.STANDARD,
                    "ACCEPT_PAID_STANDARD", event
                );
            }
            case PENDING -> new Decision(
                raw, Route.FILTERED,
                "FILTER_PENDING", event
            );
            case CANCELLED -> new Decision(
                raw, Route.FILTERED,
                "FILTER_CANCELLED", event
            );
            case FAILED -> new Decision(
                raw, Route.FILTERED,
                "FILTER_FAILED", event
            );
        };
    }

    static RawEvent raw(
        String id, String product, String amount,
        String status, String at
    ) {
        return new RawEvent(
            id, product, amount, status,
            "2026-11-29T" + at + ":00Z"
        );
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            raw("E01", "SP1", "150.00", "PAID", "09:11"),
            raw("E02", "SP2", "80.00", "PAID", "09:12"),
            raw("E03", "SP1", "20.00", "PENDING", "09:13"),
            raw("E04", "SP2", "30.00", "CANCELLED", "09:14"),
            raw("E05", "SP1", "abc", "PAID", "09:15"),
            raw("E06", " ", "11.00", "PAID", "09:16"),
            raw("E02", "SP2", "80.00", "PAID", "09:12"),
            raw("E02", "SP2", "90.00", "PAID", "09:12"),
            raw("E07", "SP1", "50.00", "PAID", "08:59"),
            raw("E08", "SP3", "60.00", "PAID", "09:17"),
            raw("E09", "SP2", "100.00", "PAID", "09:18"),
            raw("E10", "SP1", "99.99", "PAID", "09:19"),
            raw("E11", "SP1", "0", "PAID", "09:20"),
            raw("E12", "SP2", "17.00", "FAILED", "09:20"),
            raw("E13", "SP2", "17.00", "ARCHIVED", "09:20")
        );

        // Loop with explicit input-ordered dedup state.
        Map<String, Event> seen = new LinkedHashMap<>();
        List<Decision> decisions = new ArrayList<>();
        for (RawEvent event : input) {
            decisions.add(decide(event, seen));
        }

        // Count each row into exactly one terminal route.
        Map<Route, Long> perRoute = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::route,
                () -> new EnumMap<Route, Long>(Route.class),
                Collectors.counting()
            ));

        // Count finite reason codes for quality analysis.
        Map<String, Long> perReason = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::reason,
                TreeMap::new,
                Collectors.counting()
            ));

        // Aggregate only genuinely accepted branches.
        Map<String, BigDecimal> totals = decisions.stream()
            .filter(d -> d.route() == Route.HIGH_VALUE
                      || d.route() == Route.STANDARD)
            .map(Decision::canonical)
            .collect(Collectors.groupingBy(
                Event::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Event::amount,
                    BigDecimal::add
                )
            ));

        long terminalCount = perRoute.values().stream()
            .mapToLong(Long::longValue).sum();

        long reasonCount = perReason.values().stream()
            .mapToLong(Long::longValue).sum();

        if (terminalCount != input.size()
                || reasonCount != input.size()) {
            throw new IllegalStateException(
                "Routing accounting mismatch"
            );
        }

        System.out.println("raw=" + input.size());
        System.out.println("routes=" + perRoute);
        System.out.println("byProduct=" + totals);
        System.out.println("reasons=" + perReason);
    }
}
~~~

Key output lines:

~~~text
raw=15
routes={HIGH_VALUE=2, STANDARD=2, FILTERED=3, INVALID=6, DUPLICATE=1, TOO_LATE=1}
byProduct={SP1=249.99, SP2=180.00}
~~~

The `reasons` map covers 15 decisions. `FILTER_PENDING`, `FILTER_CANCELLED`, and `FILTER_FAILED` have one row each. `INVALID` has six rows: two amount errors, one missing field, one invalid product ID, one unsupported status, and one `eventId` conflict. The two `ACCEPT_PAID` branches have four rows.

### Why Use a Loop First and the Stream API Afterward?

Classification maintains **seen state by `eventId`**. A sequential loop makes deduplication evaluation order explicit. Once every row has been tagged with a Route and Reason, the Stream API fits **groupingBy, counting, map, filter, and reducing** cleanly over immutable decisions.

Avoid incrementing side-effecting counters inside a `parallelStream` pipeline and assuming everything runs once. In distributed systems, counting and decision storage must synchronize with checkpoints/commits or be recomputable from durably persisted decisions.

### Limitations of the Example

- `CUTOFF` is a static milestone for the illustrative dataset; in streaming systems, lateness is typically governed by watermarks, allowed lateness configuration, and corresponding window state.
- `PRODUCTS` is a small in-memory reference set; real pipelines need catalog versioning and policies for missing or late-arriving keys.
- `seen` exists only for a single Java run; there is no durable state across restarts and no TTL. Re-running the entire batch reproduces identical results, whereas streaming requires recovering appropriate dedup state.
- Fail-fast parsing per row produces an `INVALID` decision; the code does not actually write to dead-letter storage or transactionally commit to sinks.
- `INVALID` records are not added to `seen` because the rule runs **validate before dedup**. Resending the same invalid payload counts `INVALID` each time rather than `DUPLICATE`. This is a specific measurement policy that must be documented for operators.
- `ReasonCode` uses strings here for readability; production systems should manage them via enums or versioned config tables without allowing arbitrary ad-hoc values.
- Exception catching applies strictly to expected data errors. Never catch all `RuntimeException`s and mark them `INVALID`; programming or infrastructure errors require a separate system-error path.

## 7. Count and Amount Reconciliation Invariants

Given a **fixed input** and a pipeline assigning **exactly one terminal branch per record**, we have:

\[
N_{\mathrm{input}} = \sum_{r \in Routes}N_r
\]

For the example:

\[
15 = 2 + 2 + 3 + 6 + 1 + 1
\]

At the same time:

\[
N_{\mathrm{input}} = \sum_{reason \in PrimaryReasons} N_{reason}
\]

when every row has exactly one primary reason. When multiple secondary findings are permitted, **do not** apply this equality to secondary finding counts.

### Per-Stage Invariants

Suppose validation receives 15 rows and flags 5 rows as invalid due to schema/value errors before deduplication:

~~~text
validated_input = 15
invalid_at_parse_or_schema = 5
valid_for_dedup = 10
~~~

Among the 10 successfully parsed rows, there is 1 replay and 1 conflict, leaving 8 new rows to continue. Among those 8 new rows, 1 is too late, 3 are filtered, and 4 are accepted.

~~~text
15 = 5 invalid at validation + 10 valid for dedup
10 = 1 duplicate + 1 conflict + 8 new events
8  = 1 too late + 3 business filtered + 4 accepted
4  = 2 high value + 2 standard
~~~

Notice total terminal `INVALID` is **6** because it combines 5 initial invalid rows plus 1 conflict from deduplication. The stage flow makes clear that **each stage** has both inputs and dropout branches, preventing confusion between pipeline-wide invalid totals and validation-only invalid counts.

### Aggregation Invariants

Taking only accepted records:

\[
\sum_{product}\mathrm{paidAmount}(product)
=
\sum_{e:\,route(e)\in\{HIGH,STANDARD\}}\mathrm{amount}(e)
\]

In the example:

\[
249{.}99 + 180{.}00 = 429{.}99\ \mathrm{USD}
\]

With multiple currencies, reconcile per currency or define an explicit FX contract. Systems with refunds, amendment records, or multi-state payments need different formulas; never blindly sum every event carrying an amount field.

## 8. Fan-Out Routing: One Event Sent to Multiple Places

Not every flow has a **single destination**. A `PAID` event may go to the revenue branch, audit branch, and alerting branch:

~~~mermaid
flowchart LR
    A["Valid PAID"] --> B["Revenue sink"]
    A --> C["Audit sink"]
    A --> D["Notification sink"]
~~~

If one event is sent to three targets, **delivery attempts = 3** while **source records = 1**. At least two distinct counter concepts exist:

- **Terminal decision:** whether the event was accepted or excluded by business logic, typically one logical outcome.
- **Destination delivery:** which sinks received the event, how many attempts, successes, and failures.

Under fan-out, **source rows = sum of records across sinks** no longer holds because a single row can go to multiple destinations. Instead, reconcile one terminal decision per source row and track **each `(eventId, destination)` pair** to spot any sink missing data.

For instance, an `ACCEPT_PAID_HIGH` decision may emit two writes: revenue and audit. If revenue succeeds while audit fails, the **accepted** metric can remain 1, while **delivered_audit** must reflect the failure or retry per the defined commit boundary. Never record "delivered to all destinations" merely because classification succeeded.

## 9. Exclusion Reasons: Choosing Storage and Remediation Policies

Not every excluded record needs its full raw payload stored forever. Yet with counters alone, reproducing a rare bug becomes difficult.

A common architecture divides outputs as follows:

| Branch | Output | Retention / Action |
| --- | --- | --- |
| ACCEPTED | Clean transaction table, aggregates, next topic | Per business contract |
| FILTERED | Count + reason; sample logs or storage if audit requires | Per traceability requirements |
| INVALID | Structured quarantine or dead-letter store | Enables inspection and source fixes |
| DUPLICATE | Count + idempotency record/state | Per dedup/replay window |
| TOO_LATE | Side output / correction queue | Per late-data / backfill policy |
| CONFLICT | Data investigation stream, alerts | Never silently pick a value |

**Quarantine** should retain enough metadata to fix issues—source, offset, reason, `schemaVersion`, and payload reference. Restrict access and avoid unauthorized storage of sensitive data. A dead-letter store is a **managed error-data handling mechanism**, not simply a dumping ground for every code exception.

Records legitimately excluded by business rules like `PENDING` usually do not need retries. Schema-invalid data usually needs data or schema fixes followed by **controlled reprocessing**. Transient sink errors need **retry/backoff** rather than renaming the reason to `INVALID_AMOUNT`.

## 10. Choosing Metrics to Observe Data Quality and Flow

A monitoring setup should use a **small, bounded** label set such as `service`, `stage`, `route`, `reason`, `ruleVersion`, or `sourceType` with controlled cardinality.

Neutral example metric names:

| Metric | Type | Interpretation |
| --- | --- | --- |
| `records_received_total` | Counter | Input units/deliveries received per metric contract |
| `records_classified_total{route,reason}` | Counter | Classification decisions by route/reason |
| `records_delivered_total{destination,result}` | Counter | Write successes/failures or defined logical deliveries |
| `records_retry_total{destination}` | Counter | Retry attempts |
| `records_inflight` | Gauge | Rows currently processing/waiting |
| `quarantine_size` | Gauge | Records currently backlogged in error storage |
| `routing_latency_seconds` | Histogram | Latency from receipt to decision |
| `delivery_latency_seconds` | Histogram | Latency from decision to durable write |
| `event_time_lag_seconds` | Histogram/Gauge per setup | Lag of event time behind processing time |
| `watermark_lag_seconds` | Gauge | Watermark lag per stream/partition |
| `checkpoint_failure_total` | Counter | Failed checkpoints |

**Counters** typically increase only within a process. If a worker restarts, in-memory counters reset; monitoring systems handle resets when computing rates. Do not treat an individual process's in-memory counter as a committed data ledger.

Illustrative Prometheus-style query for the **rate of terminal INVALID rows** over 5 minutes:

~~~promql
sum(rate(records_classified_total{route="INVALID"}[5m]))
/
sum(rate(records_classified_total[5m]))
~~~

The denominator here is **all terminal decisions** in the same scope where each row records exactly one logical counter increment. If metrics increment again on replays or multiple decision versions for one record, the ratio reflects **classification attempts**, not **unique source events**. When the denominator has zero events, handle the undefined ratio cleanly rather than reporting 0% as if sufficient data were measured.

Grouping by reason reveals which error is climbing:

~~~promql
sum by (reason) (
  rate(records_classified_total{route="INVALID"}[5m])
)
~~~

**Strictly avoid labels like `eventId`, `orderId`, free-form `exceptionMessage`, or payloads**, as label counts can grow per record. When event-level detail is required, use record storage with its own retention policy.

## 11. Alerting on Rates, Volume, and Volatility

A high error percentage alone is inconclusive if volume is tiny. For example, 1 error in 1 received row is 100%, yet hardly proves widespread system failure. Depending on the business, alerts can combine:

1. **Error rate:** `invalid / total terminal decisions` over a sufficiently long monitoring window.
2. **Absolute volume:** at least a meaningful count of errors within the same interval.
3. **Trend:** compare against baselines by source, schema version, and hour of day.
4. **Reason breakdown:** did `INVALID_AMOUNT` surge after a producer deploy, or did `FILTER_PENDING` rise due to user behavior?
5. **Latency and backlog:** low `invalid` alongside huge pending backlogs can mean data is **not yet classified**, not that data is clean.
6. **Delivery health:** 100% accepted yet records missing from sinks indicates transport failure, not filtering failure.

When values shift unexpectedly, investigate in order: ingestion → parsing → classification → branching → sink writes → publish. A sudden drop in errors might mean **the pipeline stopped receiving data**, not that every row is suddenly valid.

### Suggesting a Testable SLO

Example operational target: "For finalized batches, at least 99.9% of input rows obtain a durable terminal decision within 5 minutes; 100% of `INVALID` rows carry a valid reason; accepted rows are reflected in sinks or in an active delivery-retry state."

This is merely an example of phrasing an SLO. The 99.9% and 5-minute numbers **do not suit every pipeline by default**; agree on targets based on business needs and operational cost.

## 12. Batch: Per-Batch Reconciliation and Rerun Handling

In batch, a finite data snapshot forms a solid basis for reconciliation. Design for:

- **`batchId` and input fingerprint:** row count, file checksum/version, time bounds, and reference data.
- **`ruleVersion`:** validation/filter/routing rules evolve. Same input with different `ruleVersion` can yield different classifications.
- **Decision table:** one row per classified source record containing source row key, route, reason, policy version.
- **Summary table:** counts by `batchId`/route/reason; recomputable via SQL/Stream API from the decision table.
- **Publish gate:** mark batch complete only when row counts and sink outputs reconcile.
- **Idempotent rerun:** replace/upsert by `batchId + source row key`, or write a new version and swap the publish pointer atomically.

One way to store decisions:

~~~text
batch_id | source_row_key | event_id | route       | reason
B-001    | row-0001       | E01      | HIGH_VALUE  | ACCEPT_PAID_HIGH
B-001    | row-0005       | E05      | INVALID     | INVALID_AMOUNT_FORMAT
B-001    | row-0007       | E02      | DUPLICATE   | DUPLICATE_REPLAY
...
~~~

**`source_row_key` differs from `eventId`**: a replayed `eventId` is still a **distinct physical row** in the batch and may be recorded as `DUPLICATE`. Using only `eventId` as the decision table's primary key would let the replay row overwrite the accepted row and break source row-count reconciliation.

If the same batch is re-run, never **append 15 more decisions** each run while still claiming `raw=15`. Separate job execution attempts from the published dataset version, and never double-count logical totals.

### A Reconciliation SQL Query

~~~sql
SELECT batch_id, route, reason, COUNT(*) AS decision_count
FROM classified_records
WHERE batch_id = :batch_id
GROUP BY batch_id, route, reason
ORDER BY route, reason;
~~~

Reconcile total classified rows against source metadata for the same `batchId`:

~~~sql
SELECT COUNT(*) AS terminal_decisions
FROM classified_records
WHERE batch_id = :batch_id;
~~~

Compare this count strictly against **input rows within the exact same scope**, after confirming the decision table holds exactly one row per `source_row_key` in the published version.

## 13. Streaming: Watermarks, Late Events, and Windowed Counting

In streaming, data has no natural end. An event can be processed at a different time from its event time. Distinguish window types:

| Window | Time Used | Goal |
| --- | --- | --- |
| Operational metric window | Usually processing/observation time | Know errors happening right now |
| Business window | Event time | Count/sum by when events occurred |
| Publish/cutoff window | Watermark and policy | Determine provisional vs. final |
| Dedup/state TTL window | Per processing guarantees | Guard against replays within needed horizon |

For example, E07 has event time **08:59**, arriving after the report finalized data before 09:00. If the contract forbids late additions before cutoff, E07 goes to `TOO_LATE`. Yet in real streaming engines, a watermark signals event-time progress per partition and configuration—it is **not automatically identical** to the fixed cutoff in the Java example. Define allowed lateness, window finalization, and correction policies.

### What Happens When Results Are Updated?

Suppose at 09:05 the `[09:00, 09:05)` window emits `ACCEPTED=120`. At 09:07 an event belonging to that window arrives. If the system allows updates:

- Emit a new result `ACCEPTED=121` with `windowId` and revision.
- Emit a **`+1` delta** applied exactly once by the consumer.
- Send late events to a correction queue and re-run a batch.

Do not re-increment terminal counters for the same source record merely when **republishing an aggregate revision**; use a separate `publish_attempt` metric if counting publishes. If a late event is processed for the first time, clarify whether it counts as `ACCEPTED` in a reopened window or `TOO_LATE` for a finalized report.

### State and Counter Durability

A streaming processor may need state:

~~~text
Key: (source, eventId)
Value: canonical payload hash, firstSeenAt, previousDecision

Key: (windowId, route, reason)
Value: committedCount, lastUpdatedVersion
~~~

Size TTLs to cover replay horizons and allowed lateness. If dedup state expires before an older event is replayed, the replay can look new. For delta counts, that corrupts counts; for materialized upsert outputs, versioning/keys can limit impact yet still require end-to-end verification.

## 14. Distributed Processing and Failures: How Can Counts Be Double-Counted?

When running multiple workers, a record can:

1. Be read by worker A.
2. Be classified and have worker A increment an in-memory counter.
3. Be written to the sink, or partially written.
4. Worker A crashes before acknowledging the offset.
5. Worker B re-reads the record after rebalance.

If worker B increments the counter again, total metrics by **attempt** equal 2. Reporting that as **committed unique events** is wrong. Separate counters into categories:

- **Diagnostic processing counters:** allowed to reflect retries; helpful for operations and not expected to reconcile 1:1 with source data.
- **Logical committed counts:** must maintain exactly one durable decision per source row/event key and version; recomputable from a decision table, transactional state, or sink upserts.
- **Sink delivery counters:** reflect success per sink commit boundaries, separate from classification.

Enabling checkpoints **does not automatically guarantee** end-to-end exactly-once when external sinks lack transactional/idempotent coordination. In distributed processing, enforce uniform `ruleVersion`, schemas, reference catalogs, and time boundaries so workers decide consistently.

### Partitioning, Backpressure, and Slow Side Branches

- Dedup by `eventId` may require partitioning by `eventId` or using a suitable shared state store.
- Aggregating by `productId` may require shuffling after deduplication; route/reason counts can merge partial counts by key.
- If quarantine is slower than accepted, never look solely at accepted throughput and declare the whole pipeline healthy.
- Unbounded buffers for invalid messages can exhaust RAM during mass source errors; use backpressure, bounded queues, and clear error policies.
- If one sink branch goes down, decide whether to **block the entire pipeline, retry independently, or spill to durable staging**. That choice affects provable zero-loss guarantees.
- When summing per-worker counts, distinguish interval metrics with retries from committed state; summed worker metrics never replace reconciliation against source keys.

## 15. Testing Routing Statistics Accuracy

A test suite should verify **counts, reasons, output records, and recovery**.

| Test | Required Result |
| --- | --- |
| 15-row fixture | Total terminal = 15 |
| HIGH_VALUE / STANDARD | 2 / 2; threshold 100.00 lands in HIGH_VALUE |
| FILTERED | 3; one reason each for PENDING/CANCELLED/FAILED |
| INVALID | 6; includes both schema/value errors and `CONFLICT_EVENT_ID` |
| DUPLICATE | 1; E02 replay excluded from revenue |
| TOO_LATE | 1; E07 before cutoff |
| Status filtering | Valid PENDING is not labeled invalid |
| Missing `productId` | `INVALID_MISSING_FIELD` |
| Amount `"abc"` or `0` | `INVALID_AMOUNT_FORMAT` or `INVALID_AMOUNT_RANGE` |
| Unknown product ID | `INVALID_PRODUCT` |
| Out-of-set status value | `INVALID_STATUS` |
| `eventId` conflict | Does not silently keep 90.00 in revenue |
| Amount total reconciliation | SP1=249.99, SP2=180.00; total=429.99 USD |
| Swap order of two amounts for different products | Grouping stays identical |
| Swap order of same `eventId` with different payloads | May change which record is kept; must detect conflict |
| Replay after restart | Logical results not double-counted when state recovers properly |
| Quota/backpressure violation | No silent record loss; backlog/failure recorded |
| Quarantine branch failure | Shows retry/delivery failure state; does not report delivered |
| Fan-out accepted + audit | One source decision counted; multiple separate deliveries |
| Reprocess with new `ruleVersion` | New report carries version; never mixes into old counts |

**Note on determinism:** With identical `eventId` and two different payloads, the example keeps the first seen content and marks the second as conflict. Reversing arrival order changes which record gets accepted before conflict detection. When conflicts matter to the business, production systems should **quarantine the entire conflicting key or use reliable business versioning precedence**, rather than relying on arrival order. Conflict counters must still be preserved for investigation.

### Two-Layer Verification

**Decision layer:** Every source row key in a batch/snapshot receives exactly one route and primary reason. Route sum equals row count; reasons are valid and traceable to source records.

**Delivery layer:** Each decision goes to its policy-defined sinks; each sink tracks success/failure under idempotent keys. Do not publish finalized figures while required write paths remain incomplete.

These two layers separate **filtering-rule bugs** from **transport or storage bugs**.

## 16. Progressive Practice Exercises

### Exercise 1 — Classify by Hand

Take the 15-row table and manually assign route and `reasonCode`. Count rows by route, rows by reason, and total amount across the two accepted branches.

**Done when:** Terminal total = 15, amount total = 429.99 USD; you can explain why E02 appears three times yet contributes only once to revenue.

### Exercise 2 — Build a Verifiable Java Router

Implement section 6's code, extend it to print all reasons and export the quarantine list. Add one row missing timestamp and one PAID row right at threshold 100.00. Reorder validation checks if desired to observe how primary reasons change.

**Done when:** Every row has exactly one decision; route/reason summary tables stay consistent with individual row decisions.

### Exercise 3 — Separate Primary Reason and Secondary Findings

Create a record missing `productId` while also having an invalid amount. Collect secondary findings yet pick a single primary reason. Report the two counts separately.

**Done when:** Primary decision count still equals source count; total findings can be larger and are properly labeled.

### Exercise 4 — Fan-Out Routing

Send every `HIGH_VALUE` transaction to both a revenue sink and an audit sink, and `STANDARD` transactions only to the revenue sink. Simulate audit failing once and retrying. Record logical decision count vs. delivery attempt count.

**Done when:** Source counts do not inflate across multiple sinks; each destination reconciles independently and missing audits are visible.

### Exercise 5 — Streaming, Late Events, and State

Bucket events by event time into 5-minute windows. Add watermarks, allowed lateness, and an event arriving after provisional emission. Replay E02 after a restart with dedup state persisted across checkpoints.

**Done when:** You can identify which events enter a window vs. `TOO_LATE`, which counters measure attempts, and which reflect committed decisions.

### Exercise 6 — Benchmark and Distributed Failures

Partition the source across multiple partitions, raise ingestion rate to slow down sinks, and crash after writing decisions before committing offsets. Design idempotent keys, checkpoints/replays, and backpressure; compare against the reference batch run.

**Done when:** Committed snapshot decision counts match the baseline, sink errors have dedicated metrics, and zero business data is lost or double-counted.

## 17. Production Readiness Checklist

- [ ] Distinguished stage counters, terminal decisions, attempts, and delivery metrics.
- [ ] Every terminal route has clear semantics; every row enters one route or follows an explicit fan-out contract.
- [ ] Have a finite, versioned `reasonCode` set and primary-reason precedence rules.
- [ ] Business filtering differs from invalid data; duplicates differ from conflicts; too-late differs from timestamp errors.
- [ ] Recorded sufficient source metadata, `ruleVersion`, `batchId`/cutoff, and traceability.
- [ ] Quarantine/dead-letter storage has access controls, retention, and reprocessing paths.
- [ ] Terminal counts by route and reason reconcile with the input snapshot.
- [ ] Accepted counters do not substitute for successful sink-write counts.
- [ ] Error rates specify denominator, time interval, and volume thresholds.
- [ ] Metrics avoid `eventId` or payloads as high-cardinality labels.
- [ ] Batch retries/upserts do not create extra logical decisions.
- [ ] Streaming defines event time, watermarks, allowed lateness, windows, and TTLs.
- [ ] Dedup state, checkpoints, offsets, and sinks stay consistent across restarts.
- [ ] Slow branches have backpressure, bounded queues, and delivery lag metrics.
- [ ] Distributed partitioning matches keys; per-worker counters aggregate with matching semantics.
- [ ] Tested replays, conflicts, invalid data, late events, fan-out, and sink failures.

**Core takeaway:** Measuring counts and reasons for dropped data at every branch is part of the **processing contract**, not mere decorative logging. When every record has an explicit decision, stable `reasonCode`, well-defined count denominators, and reconciled outputs, a DATA_PROCESSING pipeline can prove its filtering, routing, normalization, joining, and aggregation steps work correctly. Those principles must hold when moving from Java Collections/Stream API to batch, streaming, or stateful, recoverable distributed processing.

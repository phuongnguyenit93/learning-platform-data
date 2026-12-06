# Splitting Data into Processing Groups by Conditions

> **Chapter:** Filtering and Routing  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation, combining Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **conditional routing** and distinguish it from **record filtering**, **grouping for aggregation**, and **partitioning for parallel processing**.
2. Design rule sets so records go to **exactly one branch** (exclusive routing) or **multiple branches concurrently** (multicast/fan-out), with priority order and a default branch.
3. Define conditions based on a **data contract**: event type, status, values, identifiers, units, time, version, and reference data.
4. Handle **invalid, unmatched, multi-matched, duplicate, late-arriving records, or destination-branch errors** explicitly.
5. Implement routing examples using **Java 17, Collections, and the Stream API**; measure input/output counts per branch and verify correctness.
6. Understand when **state, checkpoints, backpressure, key partitioning, and transactions/idempotency** are required in micro-batch, streaming, or distributed processing.

## 2. Real-World Problem: One Event Stream, Multiple Jobs

Suppose a payment system emits events with the following fields:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `eventId` | Stable identifier of an event, used to recognize retries | EVT-101 |
| `eventType` | Business event type | CAPTURED, FAILED |
| `accountId` | Associated account | A01 |
| `eventTime` | Time the event occurred, in UTC | 2026-11-29T10:00:05Z |
| `amountVnd` | Transaction amount or attempted payment amount in VND per contract | 100000 |
| `currency` | Currency unit code | VND |

The system needs to perform distinct tasks:

- **AGGREGATE:** send captured payment events (`CAPTURED`) into the pipeline summing totals per account/minute.
- **RISK_REVIEW:** additionally send `CAPTURED` events with amount **10,000,000 VND or higher** to risk review.
- **FAILURE_MONITOR:** track failed payment events (`FAILED`); do not add attempted payment amounts to captured revenue.
- **AUDIT:** record all valid events for traceability and reconciliation, subject to access controls.
- **QUARANTINE:** isolate events missing required fields, failing schema, having wrong types, or using unsupported currency units.

Four illustrative events:

| Event | Type | Amount | Valid? | Receiving Branches |
| --- | --- | ---: | --- | --- |
| EVT-101 | CAPTURED | 100,000 VND | Yes | AGGREGATE, AUDIT |
| EVT-102 | CAPTURED | 12,000,000 VND | Yes | AGGREGATE, RISK_REVIEW, AUDIT |
| EVT-103 | FAILED | 50,000 VND | Yes | FAILURE_MONITOR, AUDIT |
| EVT-104 | CAPTURED | 80,000 **USD** | No, outside example scope | QUARANTINE |

Here **EVT-102 is intentionally routed to three destinations**. Total deliveries received across branches can exceed the number of source events because that is **valid fan-out**, not automatically duplicate data.

Visualizing the paths:

~~~mermaid
flowchart LR
    S["Event source"] --> V["Parse, validate, normalize"]
    V -->|"Valid"| R["Rule-based router"]
    V -->|"Invalid"| Q["QUARANTINE"]
    R -->|"CAPTURED"| A["AGGREGATE"]
    R -->|"CAPTURED and amount >= threshold"| H["RISK_REVIEW"]
    R -->|"FAILED"| F["FAILURE_MONITOR"]
    R -->|"All valid events"| U["AUDIT"]
~~~

**Critical business constraint:** high-value captured events must still enter the aggregation branch in addition to the review branch. Using a misordered `if/else if` chain so high-value transactions go **only** to RISK_REVIEW would leave the captured-revenue report missing those transactions.

## 3. Distinguishing Filtering, Routing, Grouping, and Partitioning

Four operations commonly use conditions or keys yet have **different targets and semantics**.

| Operation | Question Answered | Typical Result |
| --- | --- | --- |
| **Filter** | May this record continue down the pipeline? | Keep or drop record |
| **Conditional routing** | Which processing branch(es) does this record go to? | One or more processing destinations |
| **Group-by / aggregation** | Which records share a key to compute together? | Groups, accumulators, or aggregated results |
| **Partitioning** | Which worker/partition receives this key? | Load distribution and state colocation |
| **Join** | Which record in another source does this record combine with? | Combined records; may increase row count |

Example with the same `CAPTURED` event:

1. `filter` selects captured events.
2. `route` sends it to **AGGREGATE**, and possibly also **RISK_REVIEW**.
3. `groupBy(accountId, minuteWindow)` inside the AGGREGATE branch computes totals.
4. `partitionBy(accountId)` sends events for the same account to the same stateful partition, if the infrastructure uses that rule.

**Routing** means selecting **processing paths**. It does not automatically aggregate records, nor does it necessarily create a dedicated physical partition. A branch might execute in the same JVM, via a dedicated queue, a topic, an output table, or another service.

## 4. Two Branching Styles: Exclusive and Multi-Target

### 4.1. Exclusive Routing

**Each record belongs to exactly one branch** within a rule set. Commonly used when assigning a single final status:

~~~text
if record invalid       -> QUARANTINE
else if event CAPTURED  -> CAPTURED_PROCESSING
else if event FAILED    -> FAILURE_MONITOR
else                    -> UNSUPPORTED_EVENT
~~~

Here you must decide **priority order**. For example, data-validity checks must happen before amount-threshold comparisons. If conditions overlap, a record must have a **unique, predictable** selection rule.

Priority-score bucket example:

~~~text
score >= 90           -> PRIORITY_HIGH
70 <= score < 90      -> PRIORITY_MEDIUM
score < 70            -> PRIORITY_LOW
score null/invalid    -> QUARANTINE
~~~

Intervals are **non-overlapping**. A score of exactly 90 goes to HIGH, exactly 70 goes to MEDIUM; **boundary** values must be tested.

### 4.2. Multi-Target Routing (Fan-Out / Multicast)

**One record can travel to multiple branches** because independent tasks all need it.

Example rules:

~~~text
If valid                              -> AUDIT
If CAPTURED                           -> AGGREGATE
If CAPTURED and amountVnd >= 10000000 -> RISK_REVIEW
If FAILED                             -> FAILURE_MONITOR
If invalid data                       -> QUARANTINE (error branch only)
~~~

Conditions are evaluated **independently**, producing a set of destinations. When multiple rules map to the same destination, deduplicate destinations using a **set** or equivalent mechanism so you do not emit two unwanted copies within **the same decision pass**.

Fan-out does not mean copying the full payload everywhere. You can send a **reference event with a stable key** or a trimmed projection per each consumer's contract. For instance, an alerting service may only need `eventId`, `accountId`, `amountVnd`, and `eventTime`, rather than automatically receiving all sensitive fields from the original event.

### 4.3. Quick Comparison

| Criterion | Exclusive | Fan-Out |
| --- | --- | --- |
| Destinations per valid record | Exactly one within the classification scope | One or more; possibly zero if contract permits |
| Completeness check | Sum of branch counts equals classified input count | Emitted copies may exceed input count |
| Overlapping rules | Requires priorities or mutually exclusive conditions | May intentionally overlap |
| Example | Order status classification: valid / invalid / unsupported | Updating report, auditing, and alerting simultaneously |
| Risks | Earlier branch swallows records meant for later branches | Duplicate writes at same destination; one slow branch stalls the whole stream |

Do not mix both styles arbitrarily: first use **exclusive** routing to split **valid / invalid**, then **fan-out** valid events to business branches.

## 5. Writing Conditions from a Data Contract

### 5.1. From Business Requirement to Predicate

A **predicate** is a function returning true or false for a normalized record.

Example:

~~~text
isCaptured(e)  = e.eventType == CAPTURED
isFailed(e)    = e.eventType == FAILED
isHighValue(e) = e.eventType == CAPTURED
                 AND e.currency == VND
                 AND e.amountVnd >= 10000000
~~~

The condition `amountVnd >= 10000000` **only makes sense** when the amount is in VND and is a **valid integer**. If an input source carries `amountInCents` or `currency=USD`, a direct numeric comparison misclassifies records.

Routing rules must specify:

| Component | Questions to Confirm |
| --- | --- |
| **Data source** | Which system verified the fields? Have they passed schema validation? |
| **Types and nullability** | Can fields be null/missing/wrong-type? If so, which branch handles them? |
| **Semantics** | Does `FAILED` mean failed payment or a data-transmission failure? |
| **Units and domain** | VND or another currency? Does threshold include equality? |
| **Contract version** | Did the producer change field names, types, or meanings? |
| **Priority order** | Do rules overlap? Is there a default branch? |
| **Expected destinations** | Exclusive or fan-out? Is zero destinations allowed? |
| **Time basis** | Do conditions use event time, ingestion time, or processing time? |
| **Replay safety** | Are results stable when replaying the same event? |

### 5.2. Invalid Records Must Not Be Blindly Coerced to "False"

Suppose an event is missing `amountVnd`. If code writes:

~~~java
// Risk breaking the contract if null is interpreted as 0.
long amount = rawAmount == null ? 0L : rawAmount;
boolean highValue = amount >= 10_000_000L;
~~~

The record missing an amount gets classified as "not high value" instead of **insufficient data to decide**. For revenue, a missing amount also corrupts sums. Therefore:

- **Valid data not matching a rule**: send to a default branch or skip with counters, per contract.
- **Invalid data**: route to quarantine/reject or halt processing, per policy.
- **Temporary destination-system failure**: retry or apply backpressure; do not treat it as bad source data.

Error categories have different remediation paths. Dumping all failures into one "skip branch" hampers reconciliation and risks data loss.

### 5.3. Default Branches and Completeness

With exclusive routing, every valid state must match **a branch or a well-defined default branch**. For instance, if the source unexpectedly adds `REFUNDED`:

- If the pipeline **does not yet support that event type**, route to `UNSUPPORTED_EVENT` or quarantine per contract.
- If the pipeline permits ignoring it per KPI scope, explicitly mark `REFUNDED` as out of scope and **count filtered records**.
- If the new event alters metric definitions, update rules and contract version; never silently lump it into `FAILED`.

With fan-out, define the **zero-destination** case. In this example, every valid record always goes to **AUDIT**, so the destination set for valid records is non-empty. That is an easily testable invariant.

## 6. Java 17: Multi-Target Router with Validation

The following example is a **self-contained** program simulating a small set of events. It uses **records**, **enums**, **EnumSet**, the **Stream API**, and **Collectors** to illustrate independent branching. Every event is validated first; invalid ones go only to QUARANTINE, while valid ones can go to one or multiple branches.

For this example, assume `eventId` represents a unique event, amounts are whole VND, `CAPTURED` events have positive amounts, and `FAILED` events may carry non-negative attempted amounts. The program **does not yet handle cross-run deduplication** or writing to external systems.

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ConditionalRoutingExample {
    enum EventType {
        CAPTURED, FAILED
    }

    enum Destination {
        AGGREGATE,
        RISK_REVIEW,
        FAILURE_MONITOR,
        AUDIT,
        QUARANTINE
    }

    record RawEvent(
        String eventId,
        String eventType,
        String accountId,
        String occurredAt,
        String amountVnd,
        String currency
    ) {}

    record PaymentEvent(
        String eventId,
        EventType eventType,
        String accountId,
        Instant eventTime,
        long amountVnd
    ) {}

    record RoutingDecision(
        String eventId,
        PaymentEvent event,
        Set<Destination> destinations,
        String errorCode
    ) {}

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
        return value;
    }

    static PaymentEvent validate(RawEvent raw) {
        String id = required(raw.eventId(), "EVENT_ID");
        String account = required(raw.accountId(), "ACCOUNT_ID");

        EventType type;
        try {
            type = EventType.valueOf(
                required(raw.eventType(), "EVENT_TYPE")
            );
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TYPE", ex
            );
        }

        if (!"VND".equals(required(raw.currency(), "CURRENCY"))) {
            throw new IllegalArgumentException("UNSUPPORTED_CURRENCY");
        }

        long amount;
        try {
            amount = Long.parseLong(
                required(raw.amountVnd(), "AMOUNT_VND")
            );
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "INVALID_AMOUNT", ex
            );
        }

        if (amount < 0 || (type == EventType.CAPTURED && amount == 0)) {
            throw new IllegalArgumentException("INVALID_AMOUNT_RANGE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAt(), "OCCURRED_AT")
            );
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "INVALID_EVENT_TIME", ex
            );
        }

        return new PaymentEvent(id, type, account, time, amount);
    }

    static Set<Destination> routesFor(PaymentEvent event) {
        // Apply multiple independent conditions (fan-out).
        EnumSet<Destination> routes =
            EnumSet.of(Destination.AUDIT);

        switch (event.eventType()) {
            case CAPTURED -> {
                routes.add(Destination.AGGREGATE);
                if (event.amountVnd() >= 10_000_000L) {
                    routes.add(Destination.RISK_REVIEW);
                }
            }
            case FAILED ->
                routes.add(Destination.FAILURE_MONITOR);
        }
        return Set.copyOf(routes);
    }

    static RoutingDecision decide(RawEvent raw) {
        try {
            PaymentEvent event = validate(raw);
            return new RoutingDecision(
                event.eventId(), event, routesFor(event), null
            );
        } catch (IllegalArgumentException ex) {
            // Output only ID and error code; raw data must be
            // quarantined via the source's dedicated protection mechanism.
            return new RoutingDecision(
                raw.eventId(),
                null,
                Set.of(Destination.QUARANTINE),
                ex.getMessage()
            );
        }
    }

    public static void main(String[] args) {
        List<RawEvent> input = List.of(
            new RawEvent(
                "EVT-101", "CAPTURED", "A01",
                "2026-11-29T10:00:05Z", "100000", "VND"
            ),
            new RawEvent(
                "EVT-102", "CAPTURED", "A01",
                "2026-11-29T10:00:40Z", "12000000", "VND"
            ),
            new RawEvent(
                "EVT-103", "FAILED", "B02",
                "2026-11-29T10:01:15Z", "50000", "VND"
            ),
            new RawEvent(
                "EVT-104", "CAPTURED", "A01",
                "2026-11-29T10:02:00Z", "80000", "USD"
            )
        );

        List<RoutingDecision> decisions = input.stream()
            .map(ConditionalRoutingExample::decide)
            .toList();

        decisions.forEach(decision ->
            System.out.println(
                decision.eventId() + " -> "
                    + decision.destinations().stream()
                        .sorted().toList()
            )
        );

        Map<Destination, Long> counts = decisions.stream()
            .flatMap(decision ->
                decision.destinations().stream()
            )
            .collect(Collectors.groupingBy(
                Function.identity(),
                () -> new EnumMap<>(Destination.class),
                Collectors.counting()
            ));

        long capturedAmount = decisions.stream()
            .filter(decision ->
                decision.destinations().contains(Destination.AGGREGATE)
            )
            .mapToLong(decision -> decision.event().amountVnd())
            .reduce(0L, Math::addExact);

        System.out.println("Counts: " + counts);
        System.out.println("Captured total: " + capturedAmount);
    }
}
~~~

Expected output:

~~~text
EVT-101 -> [AGGREGATE, AUDIT]
EVT-102 -> [AGGREGATE, RISK_REVIEW, AUDIT]
EVT-103 -> [FAILURE_MONITOR, AUDIT]
EVT-104 -> [QUARANTINE]
Counts: {AGGREGATE=2, RISK_REVIEW=1, FAILURE_MONITOR=1, AUDIT=3, QUARANTINE=1}
Captured total: 12100000
~~~

### 6.1. Analyzing the Design Choices

- **`validate`** checks ID, account, event type, currency, amount, and event time before routing. `USD` in this example violates the contract and goes to QUARANTINE.
- **`routesFor`** accepts only a validated `PaymentEvent` and returns a **destination set**; it is a pure function, independently testable and reproducible.
- **`EnumSet`** prevents duplicate destination names within the same decision. `Set.copyOf` supplies an unmodifiable set to consumers; display order is sorted via `sorted()`.
- **AUDIT** is added for every valid event, including `FAILED`. **QUARANTINE** is an exclusive branch for validation errors and never co-occurs with AGGREGATE.
- **`flatMap`** expands multi-target decisions into individual destinations to **count logical deliveries** to send. Delivery count can exceed event count.
- **Captured total** includes only the AGGREGATE branch. `FAILED` is not a captured amount; `EVT-102` is added **once** despite appearing at three different destinations.
- Calling `toList()` only fits small datasets; it **holds all decisions in memory**. For large sources, process one decision at a time and write to sinks or use bounded buffers.

**Example limitations:** uses no broker, database, or checkpoints; has no schema registry, durable deduplication, or real multi-target delivery jobs. If the same `eventId` appears twice in input, current code produces **two corresponding RoutingDecisions**. Deduplicating replays is a responsibility that must be added in a production pipeline and cannot be solved solely by `Set<Destination>`.

### 6.2. If You Need Exclusive Branching

Another pipeline might need **only one** branch by priority level:

~~~java
enum PriorityBucket {
    HIGH, NORMAL, INVALID
}

// Post-validation; example for CAPTURED events:
static PriorityBucket classifyCaptured(Long amountVnd) {
    if (amountVnd == null || amountVnd < 0) {
        return PriorityBucket.INVALID;
    }
    if (amountVnd >= 10_000_000L) {
        return PriorityBucket.HIGH;
    }
    return PriorityBucket.NORMAL;
}
~~~

This is a standalone illustrative snippet, not an added `enum` definition inside section 6's complete program. It highlights **check ordering** and boundary points. `10,000,000` goes to HIGH; `9,999,999` goes to NORMAL; null/negative goes to INVALID. For the payment-capture business logic in the prior example, you also need `CAPTURED > 0` before applying this classification.

## 7. SQL and Java Streams: Expressing Conditions

### 7.1. `CASE WHEN` Typically Produces an Exclusive Label

Suppose a validated table has `event_type`, `amount_vnd`, and `currency`:

~~~sql
SELECT
    event_id,
    CASE
        WHEN event_type = 'CAPTURED'
             AND amount_vnd >= 10000000
            THEN 'HIGH_CAPTURED'
        WHEN event_type = 'CAPTURED'
            THEN 'NORMAL_CAPTURED'
        WHEN event_type = 'FAILED'
            THEN 'FAILURE_MONITOR'
        ELSE 'UNSUPPORTED_EVENT'
    END AS route_name
FROM validated_payment_events
WHERE currency = 'VND';
~~~

`CASE` picks the **first matching branch** in condition order. The high-value condition must precede the general `CAPTURED` condition; reversing them would label all high-value transactions as NORMAL_CAPTURED.

This SQL snippet only illustrates **assigning a single route label** to a record; it **does not yet dispatch** records to multiple tables or topics, and `WHERE currency='VND'` merely filters rows. If amounts are invalid or missing, perform validation/quarantine per contract instead of letting `CASE` quietly fall into ELSE.

### 7.2. Fan-Out Can Be Expressed with Multiple Query Branches

If a high-value CAPTURED transaction must go to **two outputs**, you can define two independent selections over the same validated dataset:

~~~sql
-- Aggregation branch: all captured payments.
SELECT event_id, account_id, occurred_at, amount_vnd
FROM validated_payment_events
WHERE event_type = 'CAPTURED';

-- Review branch: subset of captured payments.
SELECT event_id, account_id, occurred_at, amount_vnd
FROM validated_payment_events
WHERE event_type = 'CAPTURED'
  AND amount_vnd >= 10000000;
~~~

Records appearing in **both result sets** is intentional by business design. Writing both outputs into **the same table without a destination-distinguishing key** risks duplicate records; separate sinks or keep `routeName`/an appropriate publication key.

### 7.3. Predicates in the Stream API

Given a normalized `List<PaymentEvent>`, this expression creates a subset:

~~~java
List<PaymentEvent> captured = events.stream()
    .filter(e -> e.eventType() == EventType.CAPTURED)
    .toList();
~~~

This snippet simply **uses the types defined in section 6 within the same class/scope**, not as a standalone program. When all branches are needed, create a **RoutingDecision** once per record and expand `destinations` with `flatMap` as in section 6. Avoid re-running validation or calling external APIs repeatedly inside multiple predicates, which can introduce discrepancies across branches.

## 8. Responsibility Boundaries and Error Handling

Each routing branch should have its own **input/output contract**. For example:

| Branch | Admission Condition | Output / Sink | Typical Errors |
| --- | --- | --- | --- |
| AGGREGATE | Valid CAPTURED | Input data for per-account/minute totals | State/window errors, sink write failures |
| RISK_REVIEW | Valid CAPTURED, ≥ risk threshold | Review queue with just enough ID/metadata | Slow consumer, duplicate alerts |
| FAILURE_MONITOR | Valid FAILED | Failure-tracking queue | Missing expected latency, misclassification |
| AUDIT | All valid events | Access-controlled audit ledger | Missing writes, unauthorized field leakage |
| QUARANTINE | Invalid/unsupported records | Quarantine store with error code, time, source ID | Poison records, unbounded storage, no reprocessing |

### 8.1. Three Error Categories That Must Not Be Merged

1. **Data error:** schema mismatch, missing required field, unsupported currency. Can be quarantined for investigation or source remediation.
2. **Transient system error:** network glitch, overloaded broker or sink. Requires bounded retries, backoff, throttling, or offset replay.
3. **Business rule error (rule conflict/drift):** changed status definitions, new event type added, two exclusive rules matching without published priority. Requires monitoring, contract updates, and owner confirmation.

Retrying a permanently malformed record endlessly creates a **poison message** stalling a partition. Dumping all sink write failures into QUARANTINE while marking the offset complete drops valid data. Error paths must reflect **root cause and recoverability**.

### 8.2. Sensitive Data and Access Control

Different branches have different data needs. For instance, RISK_REVIEW needs the amount and a reference identifier, whereas AGGREGATE only needs fields for summing. Never broadcast full sensitive customer details to every consumer simply because fan-out exists.

Apply **allowlist projection** at each destination boundary, restrict access permissions, and maintain audit trails. Error logs should contain error code, `eventId`, version, and source position rather than printing entire payloads; if QUARANTINE stores raw payloads, protect them and enforce retention limits.

## 9. Ensuring No Dropped or Double-Counted Records on Re-Runs

### 9.1. Keeping Routing Decisions Stable

A routing decision should depend on **validated attributes and an explicit rule version**. For example, if the RISK_REVIEW threshold changes from 10M to 5M VND:

- Old events re-run with the **old `ruleVersion`** must yield the same decisions as before when the goal is historical reproduction.
- If the goal is **recomputing under the new rule**, announce the backfill scope and handle idempotency/output versioning so you do not fire false alerts or duplicate results.
- Rules reading **current system clock** can yield different outputs between initial run and replay; specify which clock is used.

You can represent a decision key such as `(eventId, ruleVersion)`. That helps track policy versions, though it **does not by itself solve exactly-once across multiple sinks**.

### 9.2. At-Least-Once and Fan-Out

Suppose EVT-102 must go to AGGREGATE, RISK_REVIEW, and AUDIT. The system writes AGGREGATE and AUDIT successfully yet **crashes before confirming RISK_REVIEW**.

On replay, the following can happen:

- AGGREGATE receives EVT-102 again and **double-counts** if the sink merely performs an additive increment.
- AUDIT writes two rows for the same event if an idempotency key is missing.
- RISK_REVIEW receives the first or re-sent copy, potentially triggering duplicate alerts.

A safe design can use:

1. **Stable event keys:** `eventId` or business key with revision when records update.
2. **Per-destination delivery keys:** e.g., `(eventId, destination, ruleVersion)` when suited to result management and replays.
3. **Outbox/transactional publish** where infrastructure supports it so decisions are not lost after updating source progress.
4. **Every consumer is idempotent:** sinks use upserts/unique keys, processed-ID state, or consistent transactions/checkpoints.
5. **Per-branch observability and reconciliation:** received, succeeded, retrying, and DLQ states per destination.

**End-to-end exactly-once** does not appear automatically just because the router creates one `RoutingDecision` per record or a framework supports internal checkpoints. Consistency must be verified across **source, state, delivery paths, and every sink**.

### 9.3. Fan-Out Is Not Duplicate Data

With the four sample events:

~~~text
Source:                      4 events
  Valid:                     3 events
  Invalid:                   1 event

Deliveries per branch:
  AGGREGATE:                 2
  RISK_REVIEW:               1
  FAILURE_MONITOR:           1
  AUDIT:                     3
  QUARANTINE:                1
  Total logical deliveries:  8
~~~

**There is no contradiction between 4 source events and 8 logical deliveries.** A single valid event can belong to multiple branches; when reconciling, distinguish **unique events** from **per-destination deliveries**.

Key invariants:

- Each source event passing through validation is classified as **valid or invalid**, never both.
- Every valid event in the example has **AUDIT**; every invalid event goes only to **QUARANTINE**.
- Every valid `CAPTURED` has **AGGREGATE**; every valid `FAILED` has **FAILURE_MONITOR** and not AGGREGATE.
- Every valid `CAPTURED` with `amountVnd >= 10_000_000` has **RISK_REVIEW**; below threshold does not.
- Within a single decision, **each destination appears at most once**, even if multiple conditions point to the same destination.

## 10. Event Time, Windows, and Stateful Conditions

The examples so far use **single-record** conditions that can be evaluated independently. Some rules require **state across multiple events**, such as "account has three or more failed transactions within five minutes" or "total transactions exceed 50M VND in a window".

### 10.1. Windowed Rules Are Aggregations Before Routing

~~~text
FAILED event stream
    -> group by accountId
    -> 5-minute event-time window
    -> count valid failures
    -> if count >= 3 -> ALERT
       else          -> update state only
~~~

This is no longer a pure single-event `filter` predicate. You must define **state key, window, late events, window-closing policy, and how updated results are handled**.

Avoid using `List.stream().filter(...)` with a shared global counter across threads without synchronization design; outcomes can depend on ordering and concurrency. In distributed systems, per-`accountId` state must be consistently partitioned/synchronized.

### 10.2. Event Time Differs from Processing Time

Suppose a transaction occurs at 10:00:55 UTC but reaches the processor at 10:02:20 UTC. If the rule says "count failures in the transaction's minute", you must use validated source **event time**. Grouping by arrival time puts the event into minute 10:02, changing alert outcomes.

In streaming, watermarks typically assist in deciding when to emit/close windows based on event-time progress; **they do not prove all older data has arrived**. When late events arrive after an alert was emitted, define a policy to **update/retract alerts, emit supplements, quarantine, or backfill**. Thresholds and rule versions must be persisted to explain why an alert fired.

### 10.3. Using Reference Data for Routing

For example, "VIP customers go to the priority lane" requires **joining** with customer-tier data. Define VIP membership by:

- Customer's **current state** when processing the event.
- State **effective at the transaction's event time** (temporal/as-of join).
- **Finalized snapshot** per reporting day/run.

All three choices can yield different destinations when a customer's tier changes. If the join key is missing or two reference rows are simultaneously effective, the router needs a waiting rule, error branch, or approved precedence—never guess a tier.

## 11. Running on Batch, Micro-Batch, and Distributed Systems

### 11.1. Batch

In batch, you can read a fixed-scope dataset, validate, and split into files/tables per branch. Manage:

- **Source manifest and rule version** for reproducibility.
- **Deterministic output writes**: overwrite/upsert by scope or key, avoiding duplicate appends on re-runs.
- **Reconciliation** of unique event counts and per-branch delivery counts.
- **Safe publishing**: never expose a partially written output file as complete.

If a job contains 100 million records, do not use `groupingBy(route, toList())` to hold all records on the heap. Route record by record, buffer small batches per sink, or write intermediate partitions.

### 11.2. Micro-Batch

Micro-batch processes events in consecutive small batches. Destination branches may receive multiple batches sharing the same key/window; rules must remain consistent across batches or be explicitly versioned.

**Batch size** only bounds a single execution slice and does not guarantee low total memory if multiple batches wait to be written. Limit concurrent batches, queued records, retries, and post-routing join/window state memory.

### 11.3. Streaming and Distributed Processing

When events arrive continuously, routers typically operate per record and dispatch across multiple sinks/topics. Key design decisions:

| Question | Decision Required |
| --- | --- |
| **Ordering** | Must ordering be preserved per `accountId`, `paymentId`, or only per partition? |
| **Partition key** | Are events with the same key routed to the same worker for state? |
| **Fan-out** | Are branches sent synchronously or asynchronously? Must any branch succeed before commit? |
| **Retry** | Does a transient failure in one branch force replaying the event to all other branches? |
| **Backpressure** | Does a slow consumer stall the entire pipeline or get isolated by durable buffers? |
| **Checkpoint** | How are routing state and per-branch write progress recovered? |
| **Rule deployment** | Do all workers run the same rule version or is there a managed version-overlap phase? |

For example, if AGGREGATE sustains 10,000 events/sec while RISK_REVIEW handles only 200 events/sec, you cannot simply create an **unbounded in-RAM queue** for the risk branch. Use durable queues, cap in-flight messages, scale out consumers, or pause ingestion per policy. If risk events are only a fraction of inputs, measure **actual per-branch rates** rather than assuming total source rate applies to every destination.

Whether one slow branch affects other branches depends on implementation (synchronous fan-out, shared queue, separate brokers, shared checkpoints, etc.). Explicitly document behavior when **one sink fails while other sinks have succeeded**.

### 11.4. Key Partitioning Differs from Condition Grouping

Suppose RISK_REVIEW is split into 8 partitions by `accountId`. **Routing to RISK_REVIEW** answers "does this need review?"; **hashing `accountId` to a partition** answers "which worker handles this account's state?".

If changing the hash function or partition count, consider ordering, state redistribution, and replay behavior. In particular, a hot account can create load skew; splitting streams at the routing level does not automatically solve skew inside a branch.

## 12. Testing and Observing Branched Pipelines

### 12.1. Rule Test Matrix

| Scenario | Expected | Bug to Catch |
| --- | --- | --- |
| CAPTURED 100,000 VND | AGGREGATE, AUDIT | Misclassified as high-value event |
| CAPTURED 9,999,999 VND | AGGREGATE, AUDIT | Wrong comparison operator `>` vs `>=` |
| CAPTURED **10,000,000 VND** | AGGREGATE, RISK_REVIEW, AUDIT | Missed right at threshold boundary |
| CAPTURED 12,000,000 VND | AGGREGATE, RISK_REVIEW, AUDIT | Sent only to RISK_REVIEW, missing AGGREGATE |
| FAILED 50,000 VND | FAILURE_MONITOR, AUDIT | Added failed amount to captured total |
| Missing `eventId` | QUARANTINE only | Auto-generated ID breaking deduplication |
| Invalid amount or time | QUARANTINE only | Defaulted to 0 or current time |
| Out-of-contract `currency=USD` | QUARANTINE only | Compared VND threshold against USD |
| New unsupported event type | Unsupported/error branch per contract | Coerced into FAILED or CAPTURED |
| Same `eventId` re-sent | Routed to same targets; sinks avoid duplicate effects | Duplicate alerts/totals after replay |
| One sink branch transiently fails | Retry/recovery per destination policy | Missing one branch while still committing "success" |
| Threshold version change | Versioned and explainable replay/backfill | Same event emitting different destinations uncontrolled |
| Window receives late event | Applies correction/late-event policy | Assigned to wrong window or dropped valid event |
| Input surge with one slow branch | Bounded queues/buffers and lag metrics | Unbounded heap growth from queuing |

### 12.2. Instrumentation Must Distinguish Records from Deliveries

Measure at least:

- **Input count:** physical records received, separated from unique event counts when keys are stable.
- **Validation count:** valid, invalid, and error reasons.
- **Decision count:** records decided, records matching each rule.
- **Output count per destination:** decisions dispatched, confirmed, retrying, and sent to DLQ.
- **Fan-out factor:** total logical deliveries divided by source records, explainable by rules.
- **Lag/backpressure:** lag from source to each destination, queue depth, pause counts, publish errors, retry age.
- **State/window:** open keys/windows, late data, checkpoint size, recovery time.
- **Rule drift:** unsupported event types or schema versions and unusual shifts in branch ratios.

Do not conclude "data loss" just because total branch deliveries exceed inputs; nor conclude "completeness" just because one branch has high record counts while another branch may be missing records.

### 12.3. Reconciling the Example Set

For the four events in section 2:

~~~text
Source events:                       4
  Valid:                             3
  Invalid:                           1

Deliveries per branch:
  AGGREGATE:                         2
  RISK_REVIEW:                       1
  FAILURE_MONITOR:                   1
  AUDIT:                             3
  QUARANTINE:                        1
  Total logical deliveries:          8

Total valid CAPTURED amount:
  EVT-101 + EVT-102 = 100000 + 12000000
                    = 12100000 VND
~~~

If another requirement asks for **total failed payment attempts**, use the FAILURE_MONITOR branch; **attempted** amounts in that branch must never be summed with `CAPTURED` unless the metric contract specifically requires it.

Invariants must be tested against **real data and sink behavior**, not merely `routesFor` output on a small list.

## 13. Practice Exercises

**Exercise 1 — Identifying fan-out.** A `CAPTURED` transaction of 15M VND must update reporting, write audit, and undergo risk review. Is using `if/else if` ordered "risk first, report second" correct?

**Suggested answer:** No. `else if` skips the report branch once risk matches. Use independent conditions to build a destination set, or design explicit fan-out.

**Exercise 2 — Distinguishing filter and route.** One pipeline drops all `FAILED` events; another routes `FAILED` to FAILURE_MONITOR. How do the two pipelines differ?

**Suggested answer:** The first pipeline **filters out** events from that stream; the second **routes** them to a dedicated branch for continued handling. Which to choose depends on business contracts and reconciliation requirements.

**Exercise 3 — Condition boundaries.** The HIGH rule is `amountVnd >= 10_000_000`. Where do 9,999,999, 10,000,000, and 10,000,001 go?

**Answer:** 9,999,999 does not enter HIGH; 10,000,000 and 10,000,001 enter HIGH. If valid CAPTURED under this lesson's fan-out, all three still go to AGGREGATE and AUDIT.

**Exercise 4 — Anomalous data.** A record has `amountVnd=null` and `eventType=CAPTURED`. May it default to 0 and go to the NORMAL branch?

**Suggested answer:** No. A missing required field renders the record ineligible for classification. Send it to quarantine or an approved error policy rather than fabricating business values.

**Exercise 5 — Replay after failure.** The router sent EVT-102 to AGGREGATE and lost connection before sending to AUDIT. After restart, the source replays EVT-102. How do you prevent double counting or missing audit?

**Suggested answer:** Maintain `eventId` keys and replay-capable state/delivery paths; each sink needs idempotency or consistent transactions/checkpoints. You can use an outbox and track per-destination acknowledgments; end-to-end accuracy must be verified across the entire chain.

**Exercise 6 — Time-based conditions.** An alert requires "at least 3 failures in 5 minutes by event time". Is this a pure single-record predicate?

**Answer:** No. It requires **group-by account**, **event-time windows**, counting state, and late-data policies before routing an alert decision.

**Exercise 7 — Distributed processing.** A system routes records to RISK_REVIEW and then uses `hash(accountId)` to split across 16 partitions. Do these two splits have the same meaning?

**Answer:** No. Routing determines **processing type**; partitioning determines **where processing/state lives** within that branch. Choose keys and load limits appropriately.

---

**Key takeaway:** Splitting data into processing groups by conditions starts with the **data contract and the purpose of each destination**. Decide explicitly between **exclusive and fan-out**, rule order/priority, default branches, error handling, deduplication keys, and reconciliation. With Java Collections and the Stream API, you can model this using `filter`, `switch`, `EnumSet`, and `flatMap`; when deploying to batch, streaming, or distributed processing, add **backpressure, state, checkpoints, and idempotent destination writes** to preserve accuracy across failures and replays.

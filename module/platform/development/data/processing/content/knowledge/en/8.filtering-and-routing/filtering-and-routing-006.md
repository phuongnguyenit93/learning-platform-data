# Routing Valid, Rejected, and Review-Required Records

## 1. Purpose of Routing in a Data Pipeline

In the **DATA_PROCESSING** module, a pipeline reads data from collections, files, queries, or event streams, then normalizes, filters, transforms, joins, groups, and aggregates it. Not every input record is eligible to continue to the final output. Some records are completely valid, some definitely fail the contract or policy, and some require additional evidence or manual review.

**Record routing** is the process of evaluating a record against a published rule set and directing it to the appropriate processing branch. In this lesson, we use three business branches:

1. **VALID:** has all required fields, meets constraints, and is permitted to continue processing.
2. **REJECTED:** has a definite basis for exclusion from the result stream; the rejection reason must be explicit.
3. **REVIEW:** cannot yet reach a final decision or shows signals requiring review per policy; holds the record in a pending stream for supplemental processing.

Example of a payment ingestion system:

| Record | Condition | Route | Action |
| --- | --- | --- | --- |
| USD transaction with ID, positive amount, risk score 10 | Meets contract and policy | VALID | Proceed to join/aggregation and write to target |
| Transaction missing `eventId` | Missing key for duplicate control | REJECTED | Persist error info and quarantine per policy |
| Transaction from a blocked account | Policy confirms it must not be processed | REJECTED | Record rejection decision; exclude from amount totals |
| Valid transaction with risk score 90 | Requires review per risk threshold | REVIEW | Send to review queue |
| Transaction missing risk score with complete other info | Policy allows review when evaluation score is missing | REVIEW | Wait for supplemental information or decision |
| Risk-scoring data store temporarily disconnected | Infrastructure error; decision cannot be made yet | Not yet business-routed | Retry with backoff, pause, or halt per policy |

The essential principle is that **each branch has its own meaning and lifecycle**. A record entering REVIEW is not yet a valid transaction; a record REJECTED for violating the contract differs from a record rejected by business rules. Therefore, besides the route name, preserve the **reason code** and origin metadata.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish `filter`, `validate`, `classify`, and `route`; design unambiguous classification results.
- Build decision tables with priority order, missing-data conditions, and error-handling paths.
- Write a three-way router using Java 17, Java Collections, and the Stream API.
- Maintain metadata, reason codes, auditability, and re-evaluation capabilities.
- Design output paths, checkpoints, and idempotency for batch, streaming, and distributed processing.
- Reconcile record counts, test boundary cases, and detect dropped records across routes.

## 2. Distinguishing Filtering, Validation, Classification, and Routing

These operations are often chained together yet answer different questions.

| Operation | Question | Typical Output |
| --- | --- | --- |
| `filter(predicate)` | Does the record satisfy the condition to stay in this stream? | Keep or drop from the current Stream |
| Validation | Does the record conform to schema, types, domains, and cross-field rules? | Valid or list of violations |
| Classification | Which group does the record belong to under policy? | VALID, REJECTED, REVIEW with reason |
| Routing | Which sink/queue/waiting store must that decision go to? | Write record, outcome, and metadata to corresponding target |

Example:

~~~java
List<Payment> accepted = payments.stream()
    .filter(p -> p.amount().signum() > 0)
    .toList();
~~~

This snippet **does not store reasons** why a transaction was dropped from the result set; if used as a production validation step, reconciling failed transactions becomes very difficult. When every record must be tracked, use a **classification function returning a structured decision**, then split branches based on that decision.

For strictly **two groups** and simple policy, `Collectors.partitioningBy` may fit. For **three routes**, `Collectors.groupingBy` keyed by an `enum` or a structured collector is clearer. `Stream.filter` remains useful **after** classification to extract records belonging to a specific branch.

### 2.1. "Rejected" Is Not Synonymous with "Technical Failure"

Distinguish at least four situations:

- **Non-conforming data:** missing required fields, unparseable values, invalid timestamps. Can route to REJECTED and quarantine for source remediation or re-ingestion.
- **Business policy rejection:** structurally valid information, yet the transaction violates a confirmed rule. Needs a reason code and audit record.
- **Needs review:** enough data to identify the event, yet insufficient to approve/decline, or reaches a review threshold. Route to REVIEW.
- **Transient operational error:** broker disconnect, database timeout, dependent service unavailable. Should **retry/pause** per policy rather than turning it into a business reason to reject a record.

An implementation may have multiple physical sinks such as an accepted topic, rejected archive, review queue, technical retry queue, and DLQ. Using **three business routes** in this lesson does not mean every error must be forced into one of those three sinks.

## 3. Input and Output Contracts of a Router

For consistent routing, publish an **input contract**:

- `eventId` identifies the event and supports idempotency.
- `customerId` is a normalized customer key per contract.
- `amount` is represented as an exact decimal with an explicit currency unit.
- `currency` belongs to the permitted code set.
- `riskScore` may be missing per the example contract; when present, must be within 0–100.
- `blocked` is the block status confirmed by policy at evaluation time.
- `eventTime` specifies when the event occurred, not implicitly when the system received it.

**Output** is not just a `boolean`. A classification result should include:

| Component | Role |
| --- | --- |
| `route` | VALID, REJECTED, or REVIEW |
| `reasonCode` | Machine-readable code such as `INVALID_AMOUNT`, `BLOCKED_ACCOUNT`, `HIGH_RISK` |
| `sourceId` / `eventId` | For tracing and matching against source records |
| `normalizedRecord` | Record converted into canonical model, when conversion succeeds |
| `schemaVersion` | Schema version of the payload |
| `policyVersion` | Rule version used to route |
| `sourcePosition` | File + line, query + cursor, or topic/partition/offset |
| `decisionTime` | Time of decision for auditing; should not implicitly alter the decision content |
| `errorDetails` | Bounded diagnostics with sensitive data redacted |

Example routing envelope:

~~~json
{
  "eventId": "pay-102",
  "route": "REVIEW",
  "reasonCode": "HIGH_RISK",
  "schemaVersion": 2,
  "policyVersion": "risk-policy-v3",
  "source": {
    "type": "event",
    "topic": "payments",
    "partition": 1,
    "offset": 10520
  }
}
~~~

This is only illustrative metadata and **does not replace the original payload**, which must be safely stored if re-inspection requires that data. Do not write full payment details or sensitive personal data into open logs.

## 4. Designing Classification Rules and Priority Order

A router must produce exactly one **final decision at evaluation time** for each record eligible for classification. When multiple conditions hold simultaneously, you must know which takes precedence.

Illustrative policy in this lesson:

1. **Missing or violating core contract** such as blank `eventId` or invalid amount: REJECTED.
2. **Prohibited by business rules** such as blocked account: REJECTED.
3. **Missing supplementable assessment result** such as `riskScore == null`: REVIEW.
4. **Risk score within valid range and >= 80**: REVIEW.
5. **Otherwise**: VALID.

This is a hypothetical educational example. In real products, risk scores, block conditions, missing-value semantics, and approval authority must be confirmed by business, security, and operations teams.

### 4.1. Decision Table

| Core Conditions | Blocked Account | Risk Score | Decision | Reason |
| --- | --- | --- | --- | --- |
| Invalid | Any | Any | REJECTED | `INVALID_* / MISSING_FIELD` |
| Valid | Yes | Any | REJECTED | `BLOCKED_ACCOUNT` |
| Valid | No | Missing (`null`) | REVIEW | `MISSING_RISK_SCORE` |
| Valid | No | Outside 0–100 | REJECTED | `INVALID_RISK_SCORE` |
| Valid | No | 80 to 100 | REVIEW | `HIGH_RISK` |
| Valid | No | 0 to 79 | VALID | `ACCEPTED` |

If a record has both an invalid `amount` and a blocked account, the **core contract violation branch** wins under this policy. Secondary reasons can still be safely recorded for investigation, yet only one **primary reason code** is emitted to keep decisions clear. If the business wants all violations recorded, return a list of `Violation` items alongside a `primaryReason` selected by published precedence.

Note that `riskScore` is an optional field **under the example contract**. Missing `amount` yields REJECTED, while missing risk score yields REVIEW. There is no universal rule that `null` is always an error or always replaced by a default.

### 4.2. Exhaustive, Non-Overlapping, and Deterministic

A well-designed rule set needs three properties:

- **Exhaustive:** every classifiable input reaches either a valid route or a defined technical error branch.
- **Exclusive at evaluation time:** never emit a record to both VALID and REVIEW due to competing rules; if multiple delivery targets are needed, place them downstream of one unified decision.
- **Deterministic** for the same input and `policyVersion`: avoid outcomes depending on `HashMap` iteration order, default locale, `LocalDate.now()`, or unversioned mutable reference data.

A decision may change **once new information arrives** or after review; that change is a new state event, not permission for a single evaluation to return two routes simultaneously.

~~~mermaid
flowchart TD
    A["Record + source metadata"] --> B["Parse / normalize / validate"]
    B -->|Contract violation| R["REJECTED: reason + quarantine"]
    B -->|Passed| C{"Blocked by policy?"}
    C -->|Yes| R2["REJECTED: business decision"]
    C -->|No| D{"Missing riskScore?"}
    D -->|Yes| Q["REVIEW: needs supplement"]
    D -->|No| E{"Score outside 0–100?"}
    E -->|Yes| R
    E -->|No| F{"Score >= 80?"}
    F -->|Yes| Q
    F -->|No| V["VALID: continue processing"]
~~~

## 5. Java 17 Implementation: Three-Way Decision

The following example uses Java 17 `record`, `enum`, `BigDecimal`, `List`, and the Stream API. **Only USD is supported**, positive amounts up to two decimal places, and review threshold 80. This is the lesson's hypothetical contract.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class ThreeWayRoutingExample {

    enum Route { VALID, REJECTED, REVIEW }

    enum Reason {
        ACCEPTED,
        NULL_RECORD,
        MISSING_REQUIRED_FIELD,
        INVALID_AMOUNT,
        UNSUPPORTED_CURRENCY,
        MISSING_EVENT_TIME,
        BLOCKED_ACCOUNT,
        INVALID_RISK_SCORE,
        MISSING_RISK_SCORE,
        HIGH_RISK
    }

    record RawPayment(
        String eventId,
        String customerId,
        String amountText,
        String currency,
        Integer riskScore,
        boolean blocked,
        Instant eventTime
    ) {}

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Integer riskScore,
        Instant eventTime
    ) {}

    record Decision(
        Route route,
        Reason reason,
        RawPayment source,
        Payment normalized
    ) {}

    static boolean missing(String text) {
        return text == null || text.isBlank();
    }

    static Decision rejected(RawPayment row, Reason reason) {
        return new Decision(Route.REJECTED, reason, row, null);
    }

    static Decision classify(RawPayment row) {
        if (row == null) {
            return rejected(null, Reason.NULL_RECORD);
        }
        if (missing(row.eventId()) || missing(row.customerId())
                || missing(row.amountText()) || missing(row.currency())) {
            return rejected(row, Reason.MISSING_REQUIRED_FIELD);
        }
        if (row.eventTime() == null) {
            return rejected(row, Reason.MISSING_EVENT_TIME);
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(row.amountText());
        } catch (NumberFormatException ex) {
            return rejected(row, Reason.INVALID_AMOUNT);
        }
        if (amount.signum() <= 0 || amount.scale() > 2) {
            return rejected(row, Reason.INVALID_AMOUNT);
        }
        if (!"USD".equals(row.currency())) {
            return rejected(row, Reason.UNSUPPORTED_CURRENCY);
        }
        if (row.blocked()) {
            return rejected(row, Reason.BLOCKED_ACCOUNT);
        }

        Integer risk = row.riskScore();
        if (risk != null && (risk < 0 || risk > 100)) {
            return rejected(row, Reason.INVALID_RISK_SCORE);
        }

        Payment normalized = new Payment(
            row.eventId(), row.customerId(), amount,
            row.currency(), risk, row.eventTime()
        );
        if (risk == null) {
            return new Decision(
                Route.REVIEW, Reason.MISSING_RISK_SCORE, row, normalized
            );
        }
        if (risk >= 80) {
            return new Decision(
                Route.REVIEW, Reason.HIGH_RISK, row, normalized
            );
        }
        return new Decision(
            Route.VALID, Reason.ACCEPTED, row, normalized
        );
    }

    static Map<Route, List<Decision>> routeBatch(
            List<RawPayment> rows) {
        // Each input is classified once before splitting into routes.
        return rows.stream()
            .map(ThreeWayRoutingExample::classify)
            .collect(Collectors.groupingBy(Decision::route));
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T01:00:00Z");
        List<RawPayment> rows = List.of(
            new RawPayment("p-1", "c-1", "12.50",
                "USD", 10, false, time),
            new RawPayment("p-2", "c-1", "7.25",
                "USD", 20, false, time),
            new RawPayment("p-3", "c-2", "9.00",
                "USD", 10, true, time),
            new RawPayment("p-4", "c-2", "abc",
                "USD", 10, false, time),
            new RawPayment("p-5", "c-3", "20.00",
                "USD", 90, false, time),
            new RawPayment("p-6", "c-3", "15.00",
                "USD", null, false, time)
        );

        Map<Route, List<Decision>> buckets = routeBatch(rows);
        for (Route route : Route.values()) {
            System.out.println(route + ": "
                + buckets.getOrDefault(route, List.of()).size());
        }
        // VALID: 2
        // REJECTED: 2
        // REVIEW: 2

        BigDecimal acceptedTotal = buckets
            .getOrDefault(Route.VALID, List.of()).stream()
            .map(d -> d.normalized().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(acceptedTotal); // 19.75
    }
}
~~~

### 5.1. Why Does the Example Use `Decision`?

`Decision` holds the **route**, **reason code**, **source record**, and **normalized record when available**. This structure helps:

- Decouple business decisions from writing to files, databases, or topics.
- Compute metrics by `route` and `reason` rather than merely counting elements surviving a `filter`.
- Send REVIEW records to an enrichment/review step while still knowing their origin.
- Distinguish unparseable records (`normalized == null`) from normalized records awaiting review.
- Test `classify` as a side-effect-free transformation.

**Do not print or log raw `Decision` objects in production** if `RawPayment` contains sensitive data. The example uses synthetic data and prints only counts and totals.

### 5.2. Why Not Write to Sinks Inside `map`?

You could write:

~~~java
rows.stream().map(row -> {
    Decision result = classify(row);
    sendToDestination(result); // Side effect; illustrative, not implemented.
    return result;
});
~~~

However, an intermediate `map` **does not execute** without a terminal operation; furthermore, on retries or parallel runs, side effects can re-execute, run out of order, or remain incomplete. A better design **classifies first**, then uses an explicit output-writing stage with proper retries, transactions, and idempotency. For large datasets or streaming, you do not have to collect all `Decision` objects into an in-RAM `Map`; process in bounded batches or via a streaming framework.

### 5.3. Avoiding Holding All Records in Memory

`routeBatch` uses `groupingBy` to clearly illustrate the three branches, yet keeps all results in RAM. A large-file ingestion pipeline can instead:

1. Read one record.
2. Call `classify` exactly once.
3. Put the `Decision` into a bounded buffer for its corresponding route.
4. Flush buffers to sinks in batches; advance progress only after all relevant routes have persisted durably.
5. Update metrics and continue to the next record.

If one route like REVIEW writes more slowly than the other two, apply **backpressure or bounded buffers**; never silently discard REVIEW records to let VALID run ahead unchecked.

## 6. Decision Rules: Precedence, Multiple Errors, and Unknown Cases

### 6.1. Pick One Primary Reason or Multiple Reasons?

A record can violate multiple conditions simultaneously: missing `customerId`, invalid `amount`, and out-of-range `riskScore`. Two strategies:

- **Fail-fast:** return the first reason by priority order. Simple, cheap, and deterministic.
- **Collect-all:** collect all safely determinable violations, then select `primaryReason` using a fixed priority order. Useful for bulk data repair.

When collecting all violations, avoid calling expensive or side-effecting dependency services just to gather extra reasons if the record already failed core contract checks. Also avoid exposing detailed risk-scoring internals in responses to unauthorized parties.

### 6.2. Distinguishing Unknown from Invalid

For `riskScore`, three states differ:

- `riskScore = 20`: result present and valid.
- `riskScore = null`: assessment result missing; e.g., eligible for REVIEW.
- `riskScore = -10`: value present yet violates domain bounds; REJECTED.

If any missing field were converted to 0, unassessed records would appear low-risk and enter the VALID route by mistake.

**Temporary dependency failures** also differ from `riskScore = null` declared in the payload. If `riskScore` cannot be fetched due to an API timeout, first apply retry/timeout/circuit-breaker policies; only route to REVIEW if the business permits creating a pending decision from that dependency outage.

### 6.3. When Policy Changes

If the REVIEW threshold drops from 80 to 70, the same record with `riskScore = 75` shifts from VALID to REVIEW. Therefore you must:

- Attach `policyVersion` to decisions, storing effective dates and policy approvers.
- When replaying, decide whether to reproduce **historical decisions** under old rules or re-evaluate under current rules.
- Test the impact on record counts per route and published aggregates.
- Define how previously written VALID records are handled if they need retraction after re-evaluation.

Never update thresholds locally on individual distributed workers while other nodes keep running old rules without coordination.

## 7. Organizing Outputs and Lifecycles of the Three Routes

### 7.1. VALID: The Route Continuing into Data Processing

VALID records can proceed to:

- Final normalization, transformation, and derived-attribute calculation.
- Joins with reference data, grouping by keys or time.
- Aggregation by currency, customer, or window.
- Writing to databases, export files, or output topics.

Admission criteria for VALID must be strong enough for downstream operations. For example, payments with `currency == "USD"` and valid amounts can be summed into USD totals; if EUR is also supported, group by currency or apply a defined FX conversion step. Never add USD and EUR together simply because both use `BigDecimal`.

### 7.2. REJECTED: Reasons and Investigation

The REJECTED route may require different storage depending on reason type:

| Rejection Type | Suggested Storage | Reprocessability |
| --- | --- | --- |
| Schema/format error | Quarantine with source metadata and error info | Can reprocess after fixing parser/data |
| Definite constraint violation | Data-error table and counters | Reprocess after controlled source fix |
| Blocked by policy | Rejection decision audit log | Requires a new decision/conditions before changing route |
| Already-processed duplicate | Duplicate/dedup trail by key | Do not add again; may return idempotent result |

A **DLQ (Dead Letter Queue)** typically holds messages that cannot be processed normally after retry policies or permanent errors. It is an operational mechanism, not synonymous with business "rejection". You can use a DLQ for parse failures, but do not automatically send all blocked transactions to a DLQ with infinite default retries.

### 7.3. REVIEW: Review Queue and Decision States

REVIEW records need their own lifecycle, such as:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_REVIEW
    PENDING_REVIEW --> NEEDS_INFORMATION: Missing documents
    NEEDS_INFORMATION --> PENDING_REVIEW: Supplemented
    PENDING_REVIEW --> APPROVED: Approval decision
    PENDING_REVIEW --> DECLINED: Decline decision
    PENDING_REVIEW --> EXPIRED: Expired per policy
    APPROVED --> [*]
    DECLINED --> [*]
    EXPIRED --> [*]
~~~

When **APPROVED**, the system must apply approved conditions to release the record downstream **exactly once per business key**, rather than merely copying the record into VALID while skipping checks for changed record versions. When **DECLINED**, record the decision with a reason code; when **EXPIRED**, handle per published policy rather than defaulting to approval.

REVIEW records should carry `reviewId`, `eventId`, `policyVersion`, status, creation timestamp, deadline, evidence, and authorized reviewer/system audit trails. Prevent concurrent approvals by two reviewers using versioning/optimistic locking or proper transactions.

If a user/staff member edits source data during review, track the reviewed record version; when data changes, re-evaluation may be needed instead of reusing the conclusion from an older version.

## 8. Routing in Batch: Ensuring No Record Is Lost

Batches typically receive a finite set: a file, query snapshot, or `List`. The goal is that once the batch is marked complete, every read record has an explicit outcome.

A viable design:

~~~mermaid
flowchart LR
    S["Batch input + batchId"] --> C["Classify once"]
    C --> V["VALID sink"]
    C --> R["REJECTED archive"]
    C --> Q["REVIEW queue"]
    V --> K["Reconcile + commit batch"]
    R --> K
    Q --> K
~~~

The **commit batch** step should execute only once required sinks have confirmed durable writes. If writing VALID succeeds yet writing REVIEW fails, marking the entire batch complete loses those REVIEW records.

Infrastructure-dependent solutions include single-database transactions, staging + atomic publish, outbox, or idempotency keys per sink allowing safe overwrites/retries. No universal transaction spans three independent systems; explicitly document the **atomicity scope** you actually have.

### 8.1. Count Reconciliation Formula

If each read record is **routed exactly once on its final processing pass** and no branch is awaiting retry, we have:

\[
N_{\mathrm{input}}
= N_{\mathrm{VALID}}
+ N_{\mathrm{REJECTED}}
+ N_{\mathrm{REVIEW}}
\]

For the 6-record batch in section 5's Java code:

\[
6 = 2 + 2 + 2
\]

If some records are temporarily unclassified due to infrastructure errors, the formula must include `N_pending` and an incomplete state; if duplicate events exist in input, distinguish counting **record occurrences** from counting **unique `eventId`s**.

In systems with retries, a record may be read multiple times; `processing_attempts` cannot substitute for `unique_input_records`. Reconcile using batch ID + source position or contract key, while maintaining a separate counter for retry attempts.

### 8.2. Value Reconciliation

Beyond record counts, verify **amount totals by currency** for valid transactions before/after transformation or aggregation steps. Totals on the VALID route must not include items pending REVIEW or REJECTED records. If REVIEW records are later approved, aggregate results need idempotent update or supplement mechanisms aligned with the appropriate date/window.

A report must state clearly whether figures represent **approved**, **pending review**, or **total received requests**, avoiding blending states with different meanings.

## 9. Routing on Event Streams and Distributed Systems

### 9.1. At-Least-Once, Offsets, and Writing to Multiple Destinations

In streaming, a broker can redeliver an event after a restart, consumer rebalance, or retry. With **at-least-once** delivery, a record can be processed multiple times even if logically there was only one event.

Suppose a consumer reads offset 128:

1. Read record and `topic/partition/offset` metadata.
2. Decode schema and classify into a `Decision`.
3. Write decision to the target route using an idempotent key, e.g., `eventId + policyVersion` per contract.
4. Wait for durable sink write confirmation.
5. Commit offset/checkpoint in partition-processed order.

If the consumer stops after step 3 but before step 5, the record may be replayed; the sink must recognize the duplicate write instead of creating another transaction or redundant REVIEW case.

**You cannot infer exactly-once across all sinks just because the broker supports transactions.** Define the boundary of transactionally protected operations, how external databases/queues integrate, and whether an outbox or idempotent upsert is required.

### 9.2. Ordering, Keyed State, and Changing Conclusions

The same `eventId` can have different state versions: initially REVIEW, later APPROVED or DECLINED. These are **distinct business events**, not duplicates to blindly drop.

Key state by `reviewId` or an appropriate business key, paired with an update version number to reject stale messages arriving after newer ones. For instance, `reviewVersion=3` must not be overwritten by a late `reviewVersion=2` message.

In distributed systems:

- Classification rules must be uniform across workers, including policy versions and reference data.
- Partition keys must be stable if decisions for the same entity must be ordered.
- Rebalances or scale-outs must not lose pending REVIEW state or uncommitted records.
- Systems may need to separate **source offset** from **business event identity**: the same event can appear at a different offset on replay or re-publish.
- If a branch experiences backpressure/full buffers, never drop records from memory and commit offsets before durable persistence.

### 9.3. Event Time, Windows, and Late-Arriving Data

When routing involves time windows, distinguish:

- `eventTime`: when the event occurred.
- `ingestTime`: when the system received it.
- `decisionTime`: when the rule engine or human reviewer made the decision.

Suppose an order is placed at 09:02 and approved at 09:20. If revenue is reported by **order creation time**, that amount may need to adjust window `[09:00,09:05)`; if by **approval time**, it belongs to a different window. Pick one meaning and publish it; never conflate the two timestamps.

Streaming frameworks can use **watermarks**, allowed lateness, and updates/retractions to handle results arriving after window closure. Do not assume simply calling `filter` and `groupingBy` in the Java Stream API provides those capabilities.

### 9.4. Backpressure and Slow REVIEW Branches

REVIEW is often slow due to supplemental services or human handling. If the system writes to the REVIEW queue faster than it is drained, queue depth grows. Monitor queue depth, record age, expiration rate, and completion throughput; define TTL/SLAs and escalation strategies.

If ingestion outpaces any sink, bound buffers, batch sizes, concurrency, or pause consumption. **Dropping REVIEW records or auto-promoting them to VALID when the queue is full** is unacceptable unless the business contract explicitly declares that behavior and accepts its consequences.

## 10. Running Modifiable and Verifiable Rules

### 10.1. Pinning Versions and Parameters

Parameters such as `riskThreshold=80`, supported currency sets, blocked account sets, or missing-risk-score rules should be treated as **versioned policies**. To ensure reproducible results:

- Pass the policy into the classifier or attach `policyVersion` to each batch/checkpoint.
- Avoid calling `Locale.getDefault()` or `LocalDate.now()` as hidden conditions unless required.
- For reference tables (e.g., block status), store `snapshotId` or how effective time is determined.
- If policy changes mid-batch, define the cutover point to avoid a batch containing unexplainable mixed results.

### 10.2. Separating Pure Logic from External Calls

`classify(row)` in the example is a **pure transformation** over the provided data: no database writes, no HTTP calls, and no global mutable state. If block status must be checked via an external service, fetch that result in a separate enrichment step with controlled timeouts/retries and feed the result plus version into the classifier.

This structure enables fast tests, consistency between batch and streaming, and avoids having every replay query a live service and receive different results without knowing why.

### 10.3. Data Protection and Access Control

REVIEW or REJECTED records may hold invalid data, sensitive fields, or details revealing fraud-detection logic. Therefore:

- Record reasons using machine-readable codes; avoid dumping full payloads into open logs.
- Restrict read permissions on queues and REVIEW cases; audit viewers and decision makers.
- Do not expose detailed risk-scoring rationale in responses to unauthorized actors.
- Define retention periods, deletion handling, and retry caps per internal policy.

## 11. Common Design Mistakes

**Using `filter` and losing the trail.** Contract-violating data disappears from the Stream; reports show only VALID counts with no clue why records are missing.

**Treating REVIEW as temporarily VALID.** Unapproved records enter aggregates, making later removal hard if declined.

**Treating all errors as REJECTED.** Connection timeouts are counted as business rejections; infinite retries can corrupt metrics and inflate costs.

**Overlapping rules without precedence.** Two branches both receive a transaction that is simultaneously blocked and high-risk; results get double-counted.

**Defaulting null to a falsely safe value.** Missing risk score gets turned into 0; instead of REVIEW it lands in VALID.

**Committing offsets too early.** Consumer acknowledges reading before the REVIEW queue persists successfully, losing records if the worker crashes.

**Ignoring duplicate records.** Replays create multiple REVIEW cases and can even double-count revenue once approved.

**Not persisting policy versions.** A transaction gets approved in one run and rejected in another with no way to explain the difference.

**Lumping schema errors and business rejections onto one dashboard without reason codes.** Operators cannot tell whether to fix the producer or review business rules.

## 12. Routing Test Matrix

Tests should verify **route, reason code, emission counts, sink data**, and re-run behavior.

| Test | Input or Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | USD, amount `12.50`, risk `10`, not blocked | VALID / `ACCEPTED` |
| T02 | USD, amount `7.25`, risk `20`, not blocked | VALID / `ACCEPTED` |
| T03 | Blocked account, other inputs valid | REJECTED / `BLOCKED_ACCOUNT` |
| T04 | Amount is `"abc"` | REJECTED / `INVALID_AMOUNT` |
| T05 | Risk `90` | REVIEW / `HIGH_RISK` |
| T06 | Risk `null` per contract | REVIEW / `MISSING_RISK_SCORE` |
| T07 | Risk `-1` or `101` | REJECTED / `INVALID_RISK_SCORE` |
| T08 | Missing `eventId`, also high risk | REJECTED / `MISSING_REQUIRED_FIELD`; respects priority order |
| T09 | `eventTime == null` | REJECTED / `MISSING_EVENT_TIME` |
| T10 | Unsupported currency | REJECTED / `UNSUPPORTED_CURRENCY` |
| T11 | Zero or negative amount | REJECTED / `INVALID_AMOUNT` |
| T12 | Amount exceeding two decimal places per format policy | REJECTED / `INVALID_AMOUNT` |
| T13 | Batch of the 6 example records | VALID 2, REJECTED 2, REVIEW 2; VALID total 19.75 USD |
| T14 | Duplicate event on broker replay | No duplicate decision writes or double counting in sinks |
| T15 | VALID write succeeds, REVIEW write fails | Do not commit entire batch; safe retry |
| T16 | Approving the same REVIEW case twice | Downstream applies once via idempotent key |
| T17 | Older-version review message arrives after newer one | Does not overwrite newer decision |
| T18 | Policy threshold changes from 80 to 70 | Results change with reason and `policyVersion` |
| T19 | Late data arrives for closed window | Updates/retracts/quarantines per event-time contract |
| T20 | REVIEW queue full or sink slow | Backpressure, retry, metrics; no silent branch switching |

### 12.1. Checking Invariants and Metrics

Besides individual test cases, monitor:

- `input_records`, `classified_valid`, `classified_rejected`, `classified_review`.
- `invalid_schema_count`, `blocked_count`, `missing_risk_count`, `high_risk_count`.
- `retry_attempts`, `pending_unclassified`, `route_write_failures`, `duplicate_events`.
- `review_queue_depth`, `review_age_p95`, `review_approved`, `review_declined`, `review_expired`.
- `valid_amount_total` by currency, pre/post-join record counts, lag and backlog per partition.
- Decision counts by `policyVersion` and `schemaVersion`.

A strong invariant for the classifier is **each classified input emits exactly one classification result whose route belongs to the three-value set**. Another invariant at completed-batch level is that total decisions across the three routes equal input records within batch scope, once duplicate counting and unreadable pre-classification errors are clearly defined.

Metrics by **attempt** and metrics by **unique business event** must be separated: retries can increase attempt counts without increasing actual transactions.

## 13. Practice Exercise: Transaction System Requiring Review

An e-commerce platform receives payment events from three sources: historical batch files, database queries, and a live event topic. Each event has `eventId`, `orderId`, `customerId`, `amount`, `currency`, `eventTime`, and risk-scoring data.

Hypothetical business policy:

- Records missing keys or with invalid amounts: REJECTED.
- Transactions from confirmed blocked accounts: REJECTED.
- Records missing verification documents, or risk score >= 80: REVIEW.
- Remaining records: VALID.

**Practice requirements:**

1. Design `Payment`, `Decision`, `Route`, `ReasonCode`, and a prioritized decision table.
2. Implement the classification function in pure Java without writing to sinks inside the function.
3. Use the Stream API to classify a sample set and group by route; prove no record is lost.
4. Design sinks for each route, define idempotency keys, and specify progress commits when files/DB/brokers reprocess.
5. Define the REVIEW workflow from pending to approved, declined, or expired.
6. Test scenarios for duplicate events, updated risk info, threshold policy changes, and one failing sink.
7. Verify VALID amount totals by currency, business time, and approval status.

**Solution hints:**

- Place parsers and validators ahead of the classifier; keep `sourcePosition` and `schemaVersion` for traceability.
- Prioritize REJECTED for contract violations or definite bans, REVIEW for supplementable missing info; when all criteria pass, VALID.
- Do not include REVIEW amounts in revenue until an APPROVED decision exists and the record is emitted through an idempotent sink.
- When approved much later, explicitly choose reporting by `eventTime` or `approvalTime`; if by event time, include a mechanism to update older windows.
- Mark batch/checkpoint complete only once all required outputs are durably saved, or use transactions/outbox meeting published guarantees.

## 14. Pre-Production Routing Checklist

- [ ] Published clear definitions of VALID, REJECTED, REVIEW and how they differ from technical retry errors.
- [ ] Have schema contracts, business rules, thresholds, missing-value handling, and priority order.
- [ ] Each evaluation produces a `Decision` with `route`, `reasonCode`, and tracing metadata.
- [ ] Parse, normalize, validate, and enrich steps sit properly ahead of routing.
- [ ] Classification function is deterministic given input + policy version, free of side effects.
- [ ] Appropriate sink/quarantine/DLQ/review queue exists per outcome with access controls.
- [ ] Defined REVIEW workflow, terminal states, SLA, and conditions for re-releasing to VALID.
- [ ] Have idempotency, retries, and atomicity/checkpoints suitable for multi-target writes.
- [ ] Handle event time, late data, state, partitions, and backpressure when streaming.
- [ ] Tested decision table, overlapping conditions, missing data, sink failures, replays, and policy versions.
- [ ] Reconcile record counts across all three branches and post-approval business aggregates.

**Conclusion:** Proper routing preserves **valid results**, **rejection reasons**, and **records awaiting supplemental decisions** across data processing pipelines. By building prioritized classification rules, persisting reasons and metadata, controlling multi-route writes, and supporting replays/idempotency, filtering, transformation, join, and aggregation stages in Java Collections, the Stream API, batch, or distributed streaming have a solid foundation for trustworthy results.

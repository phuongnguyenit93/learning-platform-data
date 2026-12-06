# Recording Dropped Records for Inspection and Auditing

## 1. Why Must Deduplication Record Rejection Decisions?

In the **DATA_PROCESSING** module, data is read from collections, files, queries, or event streams, then normalized, filtered, transformed, grouped, joined, and aggregated using Java Collections, the Stream API, or distributed batch/streaming engines. A transaction can appear multiple times due to source redeliveries, consumer retries, batch reruns, or overlapping imports. Adding every occurrence as a brand-new transaction inflates revenue.

**Deduplication** identifies multiple records representing the same event or entity under **a defined key and policy**, then retains or handles them per contract. Yet “filtering out extras” is not enough: whenever a record is excluded, engineering and operations still need to know **which record was dropped, why, which record was kept, which rule applied, and how to verify it**.

Consider a six-row batch normalized to the same schema:

| Source Position | eventId | customerId | amount (USD) | Classification |
| --- | --- | --- | ---: | --- |
| Line 2 | `pay-101` | `c-1` | 12.50 | Kept as representative record |
| Line 3 | `pay-102` | `c-2` | 3.00 | Kept |
| Line 4 | `pay-101` | `c-1` | 12.50 | Exact duplicate of line 2 |
| Line 5 | `pay-101` | `c-1` | 99.00 | **Conflict**: same `eventId`, different amount |
| Line 6 | `pay-103` | `c-1` | 7.25 | Kept |
| Line 7 | `pay-103` | `c-1` | 7.25 | Exact duplicate of line 6 |

Illustrative policy: keep the first valid occurrence in **committed batch order**, drop copies with equivalent business content, and **quarantine** records sharing an ID with conflicting data.

Outcome:

- **6 records read**, **3 records kept**, **2 duplicate copies dropped**, **1 conflicting record sent to inspection**.
- Total amount of the three kept records is **22.75 USD**; summing all six rows yields the wrong total.
- The decision log must link line 4 to line 2, line 5 to line 2, and line 7 to line 6.

Simply writing `stream().distinct()` and printing “3 elements” leaves no evidence explaining to an auditor why three other rows disappeared. Moreover, `distinct()` defaults to `equals/hashCode`, which may not match the business deduplication key.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Distinguish duplicate copies, same-key conflicts, valid updates, and contract-violating records.
2. Design an **audit record** for each drop/quarantine decision and link it to the retained record.
3. Implement a batch deduplicator using Java Collections, and use the Stream API to summarize audit metrics.
4. Design traceability that captures enough detail while limiting sensitive data exposure and retention.
5. Explain how retries, checkpoints, TTL, partitions, and watermarks affect audit trail completeness in streaming.
6. Build tests and reconciliation equations to detect dropped valid records or duplicated outputs.

## 2. First Define “Duplicate” by Contract

Two records that look alike are not necessarily one transaction, and two records sharing an ID do not necessarily agree in content. The definition of **duplication** must state source scope, key, time horizon, and event type.

### 2.1. Duplicate Types and Similar-Looking Cases

| Situation | Example | Typical Handling |
| --- | --- | --- |
| **Exact duplicate** | Same `eventId`, same normalized business content | Keep one, log reason `EXACT_DUPLICATE` for dropped occurrences |
| **Conflict on key** | Same `eventId`, different `amount` | Quarantine, report `KEY_CONFLICT`; never silently pick a value |
| **Business duplicate** | Two distinct `eventId`s sharing a source-guaranteed unique `externalTransactionId` | Dedup by external transaction key if confirmed by contract |
| **Repeated legitimate event** | Two purchases of the same amount by one customer | Both valid when representing two distinct transactions; never merge solely by amount |
| **State update / CDC** | Same `orderId`, `revision` moves from 2 to 3 | A new update, not a duplicate copy; handle versioning/state |
| **Retry of same operation** | Broker redelivers same event after restart | Detect via stable ID and idempotency mechanism |
| **Invalid record** | Missing key, invalid amount, unsupported schema | Data error branch; insufficient basis to call it a duplicate |
| **Late event** | Older event arrives after newer event | Check ID, event time, window, and contract; “late” does not default to duplicate |

A **technical key** like `eventId` works when the source guarantees uniqueness across the right scope. If `eventId` is unique only per subsystem, add a namespace such as `(sourceSystem, eventId)` or define another business key. Conversely, if the same event is emitted by two sources, adding `sourceSystem` to the key can make the pipeline **miss** those duplicates. No single key suits every architecture.

### 2.2. Choosing a Representative-Retention Policy

Common policies:

- **First-wins:** keep the first occurrence **under a committed source order**, recording subsequent copies in the audit trail.
- **Latest-wins:** pick the record with the highest priority `revision` or timestamp per contract, recording clearly that the prior record was superseded.
- **Highest-quality-wins:** prefer the record with highest data quality measured by published rules, such as verified field count.
- **Reject-on-conflict:** when same ID carries differing content, quarantine for manual or controlled resolution.

First-wins over a fixed-order `List` is reproducible. First-wins based on whichever record a **distributed worker sees first** can vary with network timing and processing speed. When deterministic output is needed in distributed batch, specify a selection order with tie-breakers—such as `sourcePriority`, `eventTime`, `sourceRecordId`—then check conflicts.

**Selecting the retained record** and **recording unselected records** are two halves of the same decision. If switching from first-wins to latest-wins, the audit trail must capture representative replacement rather than calling every non-latest record an “exact duplicate.”

## 3. Distinguishing Drop Disposition From Rejection Reason

For inspection, separate **action/disposition** from **reason code**.

| Disposition | Reason Code | Meaning | Destination |
| --- | --- | --- | --- |
| `KEEP` | `FIRST_ACCEPTED` | Representative record after validation | Main pipeline |
| `DROP_DUPLICATE` | `EXACT_DUPLICATE` | Content duplicates representative | Drop audit pointing to retained record |
| `QUARANTINE` | `KEY_CONFLICT` | Same key with conflicting business payload | Inspection queue, alert |
| `REJECT_INVALID` | `MISSING_DEDUP_KEY` | Fails contract required to evaluate duplication | Data-error audit / quarantine |
| `RETRY_PENDING` | `DEPENDENCY_UNAVAILABLE` | Cannot conclude due to infra failure | Retry; do not mark as business-dropped |
| `SUPERSEDED` | `NEWER_REVISION` | Older state replaced by newer revision | Supersession audit and state update |

“Dropped” in the lesson title means **not forwarded into the main processing branch under the current decision**, yet records can be excluded for very different reasons. A boolean `isDuplicate = true/false` cannot capture conflicts, invalid data, edits/deletes, or state replacements.

### 3.1. Why Not Automatically Drop Every Record With the Same Key?

Given one record:

~~~json
{"eventId":"pay-101","amount":"12.50","currency":"USD"}
~~~

and another record:

~~~json
{"eventId":"pay-101","amount":"99.00","currency":"USD"}
~~~

using `putIfAbsent` to keep the first avoids double-counting, yet **does not resolve conflicting data**. Retaining one value does not prove that value is right. The system needs at least an audit entry with `KEY_CONFLICT`, linked to the retained record, routing the conflicting content to an access-controlled inspection stream.

Likewise, a valid `UPDATE` for `orderId` cannot be treated as a duplicate simply because that order key already exists. Event type, version, and status belong in the dedup contract.

## 4. Designing an Audit Record for Drop/Quarantine Decisions

A good audit record answers six questions: **what, where, when, why, compared to which record, and under which rule**.

| Audit Field | Illustrative Value | Role |
| --- | --- | --- |
| `auditId` | Deterministic ID from source position + policy version | Prevents duplicate audit rows on retry |
| `batchId` or `runId` | `payments-2026-11-29` | Groups results of one run |
| `sourceSystem` | `gateway-a` | Traces origin |
| `sourceRecordId` | `payments.tsv:4` or topic/partition/offset | Identifies the dropped occurrence |
| `eventId` / `dedupKey` | `pay-101` | Key used for deduplication |
| `action` | `DROP_DUPLICATE` | What happened to the record |
| `reasonCode` | `EXACT_DUPLICATE` | Classification rule |
| `retainedRecordRef` | `payments.tsv:2` | Retained representative record |
| `schemaVersion` | `payment-v2` | Selects matching adapter/schema |
| `dedupPolicyVersion` | `event-id-nfc-v1` | Enables decision reproducibility |
| `observedAt` / `decisionAt` | Timestamp with explicit timezone | Operations, auditing, and retention |
| `payloadFingerprint` | Versioned HMAC/digest when allowed | Aids comparison without storing raw payloads in general logs |
| `details` | `same business fields after normalization` | Brief description, limiting sensitive data |

**`sourceRecordId` and `eventId` are not the same thing.** Multiple occurrences of the same event share one `eventId` yet have different offsets or line numbers. To audit **every dropped occurrence**, each occurrence needs a stable identifier.

### 4.1. Illustrative Audit JSON

~~~json
{
  "auditId": "payments-2026-11-29:line-4:dedup-v1",
  "batchId": "payments-2026-11-29",
  "sourceRecordId": "payments.tsv:4",
  "dedupKey": "pay-101",
  "action": "DROP_DUPLICATE",
  "reasonCode": "EXACT_DUPLICATE",
  "retainedRecordRef": "payments.tsv:2",
  "schemaVersion": "payment-v1",
  "dedupPolicyVersion": "dedup-v1",
  "eventTime": "2026-11-29T10:00:00Z",
  "decisionAt": "2026-11-29T10:10:00Z"
}
~~~

This is sample data, not a mandatory format. `decisionAt` is audit metadata: never use rerun execution time to pick a representative if the policy requires invariant outputs.

If two records share `sourceRecordId` due to unstable export generation, fix the source identification contract before using that field as an audit key. Do not rely ambiguously on line numbers when files can be regenerated in different orders.

### 4.2. Keeping Enough Information to Verify Without Exposing Data

Do not dump full payment cards, phone numbers, personal identifiers, or sensitive payloads into application logs merely to debug dedup. Instead, use:

- Reference keys pointing to originals inside an access-controlled store.
- Reason codes, schema/policy versions, and location metadata.
- Checksums/HMACs of **versioned canonical representations** when content comparison is needed; manage HMAC keys and access controls properly.
- Masked or redacted fields on dashboards, retrieving raw payloads only through authorized workflows.
- Retention policies aligned with audit, legal, and business purposes; delete securely upon expiration.

**Hashing does not automatically anonymize data.** When inputs come from a small domain or contain guessable identifiers, unkeyed hashes can be reversed via guessing attacks. Also, differing fingerprints can stem from canonicalization rule updates; log the fingerprint generation version for accurate comparisons.

## 5. Placing Deduplication and Auditing in the Pipeline

A typical processing sequence:

~~~mermaid
flowchart LR
    A["Collection / file / DB / event"] --> B["Parse + identify schema"]
    B --> C["Validate + normalize"]
    C --> D{"Key already exists?"}
    D -->|No| E["Keep record + continue"]
    D -->|Yes| F{"Canonical content matches?"}
    F -->|Yes| G["DROP_DUPLICATE"]
    F -->|No| H["QUARANTINE: KEY_CONFLICT"]
    G --> I["Audit: dropped -> kept"]
    H --> I
    B --> J["Unreadable data"]
    C --> J
    J --> K["Data error / quarantine"]
    E --> L["Filter, join, group, aggregate"]
    L --> M["Sink + reconciliation"]
~~~

Note that stage ordering can vary by business needs. For meaningful duplicate detection, **fields participating in comparison must normalize to the same model**: Unicode, schema version, numeric types, currency units, and timestamps. Still, changing representation must never erase valid business distinctions.

A classic trap: `BigDecimal("12.5").equals(BigDecimal("12.50"))` evaluates to `false` because `BigDecimal.equals` checks scale. If the contract defines both as 12.50 USD, normalize both to scale 2 before comparing. On the other hand, if currencies differ or one value is in cents, conversion must resolve **units** first rather than merely changing scale.

### 5.1. Choosing Duplicate Keys by Data Type

- **Payment events:** `eventId` unique per contract; compare canonical payloads of the same event.
- **Order lines:** `(orderId, lineNumber, revision)` when identifying a specific line version.
- **CDC records:** semantic key such as `(table, primaryKey, sourceLogPosition)` for replays of the same change; `primaryKey` alone is usually insufficient due to multiple valid updates.
- **Sensor logs:** `(deviceId, measurementId)`, not `(deviceId, eventTime)` by default if a device can emit multiple readings at the same timestamp.
- **File imports:** `(fileId, rowId)` for import idempotency, though that key identifies **occurrences within one file**, not necessarily the same event across files.

**Dedup keys**, **state keys**, **partition keys**, and **audit keys** are related yet not necessarily identical. Publish the scope of each key explicitly.

## 6. Java 17 Implementation: Retaining Records and Writing Audits

The following example uses Java 17, `record`, `Map`, `List`, and the Stream API. The input is an **order-fixed `List`** of `Payment` objects already parsed, validated, and normalized per contract:

- `eventId` is non-null/non-blank, unique per business event.
- `amount` is a non-negative `BigDecimal` in USD at scale 2; every record has `currency="USD"`.
- `eventTime` is an `Instant` matching the source's recorded time.
- `sourcePosition` uniquely identifies each occurrence in the batch; the first in the `List` is the representative under **first-wins**.

When `eventId` matches, if all `Payment` fields equal under `record.equals`, treat as a duplicate; if they differ, route to conflict inspection.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class DuplicateAuditExample {

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime
    ) {}

    record SourceRecord(
        String sourcePosition,
        Payment payment
    ) {}

    enum Disposition {
        DROP_DUPLICATE,
        QUARANTINE_CONFLICT
    }

    enum Reason {
        EXACT_DUPLICATE,
        KEY_CONFLICT
    }

    record AuditRecord(
        String eventId,
        String rejectedSourcePosition,
        String keptSourcePosition,
        Disposition disposition,
        Reason reason,
        String policyVersion
    ) {}

    record DedupResult(
        List<SourceRecord> kept,
        List<AuditRecord> audits
    ) {}

    static DedupResult deduplicate(List<SourceRecord> inputs) {
        Map<String, SourceRecord> firstByEventId = new HashMap<>();
        List<SourceRecord> kept = new ArrayList<>();
        List<AuditRecord> audits = new ArrayList<>();

        for (SourceRecord current : inputs) {
            Objects.requireNonNull(current, "source record");
            Objects.requireNonNull(
                current.sourcePosition(), "sourcePosition");
            Payment payment = Objects.requireNonNull(
                current.payment(), "payment");
            String eventId = Objects.requireNonNull(
                payment.eventId(), "eventId");
            if (eventId.isBlank()) {
                throw new IllegalArgumentException("Blank eventId");
            }

            SourceRecord previous = firstByEventId.get(eventId);
            if (previous == null) {
                firstByEventId.put(eventId, current);
                kept.add(current);
                continue;
            }

            boolean sameBusinessPayload =
                previous.payment().equals(payment);

            audits.add(new AuditRecord(
                eventId,
                current.sourcePosition(),
                previous.sourcePosition(),
                sameBusinessPayload
                    ? Disposition.DROP_DUPLICATE
                    : Disposition.QUARANTINE_CONFLICT,
                sameBusinessPayload
                    ? Reason.EXACT_DUPLICATE
                    : Reason.KEY_CONFLICT,
                "dedup-v1"
            ));
        }

        return new DedupResult(
            List.copyOf(kept),
            List.copyOf(audits)
        );
    }

    static SourceRecord row(
            String sourcePosition, String eventId,
            String customerId, String amountText, Instant time) {
        return new SourceRecord(
            sourcePosition,
            new Payment(
                eventId, customerId,
                new BigDecimal(amountText), "USD", time
            )
        );
    }

    public static void main(String[] args) {
        Instant t1 = Instant.parse("2026-11-29T10:00:00Z");
        Instant t2 = Instant.parse("2026-11-29T10:01:00Z");
        Instant t3 = Instant.parse("2026-11-29T10:02:00Z");

        List<SourceRecord> inputs = List.of(
            row("payments.tsv:2", "pay-101", "c-1", "12.50", t1),
            row("payments.tsv:3", "pay-102", "c-2", "3.00", t2),
            row("payments.tsv:4", "pay-101", "c-1", "12.50", t1),
            row("payments.tsv:5", "pay-101", "c-1", "99.00", t1),
            row("payments.tsv:6", "pay-103", "c-1", "7.25", t3),
            row("payments.tsv:7", "pay-103", "c-1", "7.25", t3)
        );

        DedupResult result = deduplicate(inputs);

        Map<Disposition, Long> auditsByType =
            result.audits().stream().collect(Collectors.groupingBy(
                AuditRecord::disposition,
                Collectors.counting()
            ));

        BigDecimal acceptedTotal = result.kept().stream()
            .map(row -> row.payment().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Input: " + inputs.size()); // 6
        System.out.println("Kept: " + result.kept().size()); // 3
        System.out.println("Exact duplicates: "
            + auditsByType.getOrDefault(
                Disposition.DROP_DUPLICATE, 0L)); // 2
        System.out.println("Conflicts: "
            + auditsByType.getOrDefault(
                Disposition.QUARANTINE_CONFLICT, 0L)); // 1
        System.out.println("Accepted total: "
            + acceptedTotal); // 22.75
    }
}
~~~

### 6.1. What the Example Demonstrates Properly

- **`firstByEventId`** keeps the first record in `List` order; `kept` feeds downstream processing.
- **`AuditRecord`** captures both the dropped record's position and the representative's position, along with `reason` and `policyVersion`.
- **`Disposition`** separates droppable copies from conflicting data needing inspection.
- **`List.copyOf`** returns unmodifiable collections, preventing accidental mutation after classification.
- **`Collectors.groupingBy`** merely summarizes audit statistics by type; it does not itself prove durable log persistence.
- Monetary totals sum only `kept`, avoiding double-counting duplicates or adding conflicting records.

### 6.2. Limitations to Remember for Production

The code above is an **in-memory batch simulation**. It does not persist audits to durable storage, lacks transactions, handles only minimal invalid-input checks, and does not guarantee correctness across concurrent workers.

If `Payment` is not normalized to a common schema/unit, `record.equals` can treat equivalent records as different or miss important differences. For events with retry-varying metadata (like `ingestTime`), exclude volatile metadata from business payload comparison. Use a **canonical projection** containing only the fields contracted as invariant for the same event.

For deterministic decisions on batch reruns, **the order of `inputs` must be fixed**. Reading from a `HashSet`, an unordered SQL query, or parallel workers without a global order can cause first-wins to pick a different representative on every run.

### 6.3. Using the Stream API for Inspection Metrics

Once `AuditRecord` entries are collected, you can filter by reason or group by source:

~~~java
Map<Reason, Long> reasons = result.audits().stream()
    .collect(Collectors.groupingBy(
        AuditRecord::reason,
        Collectors.counting()
    ));

List<AuditRecord> conflicts = result.audits().stream()
    .filter(a -> a.reason() == Reason.KEY_CONFLICT)
    .toList();
~~~

This snippet sits within the scope of `DuplicateAuditExample` above, where `Reason`, `AuditRecord`, and `result` are already defined. Never write `filter(isNotDuplicate)` and discard all dropped records without a trace. For huge inputs, stream audits directly to a sink or process in bounded batches instead of accumulating every `AuditRecord` in one `List`.

## 7. Durable Audit Persistence and Preventing Duplicate Writes on Retry

A deduplication function can work in RAM while the pipeline still fails if **main writes succeed yet audit writes fail**, or vice versa.

### 7.1. The “Write Results and Evidence Together” Rule

For each processed occurrence, maintain consistency among:

1. The retained record or corresponding dedup state.
2. The audit record for the dropped/quarantined occurrence and its reference to the kept record.
3. The checkpoint or source read-progress marker.

**Do not commit source progress before required outputs are durably saved.** If a consumer writes money to the sink yet fails before writing the audit, a rerun must recognize the prior decision and finish writing the audit without adding funds a second time.

When using **the same database**, a transaction can write both the output table and the audit table atomically. Across independent sinks, pick an appropriate pattern such as transactional outbox, batch staging published after reconciliation, or per-sink idempotent upserts paired with compensation workflows. Using the Java Stream API gives no automatic distributed transactions.

### 7.2. Audit Record Idempotency Key

Every source occurrence should carry a stable ID, for example:

~~~text
auditKey = (datasetId, sourceRecordId, dedupPolicyVersion)
~~~

If a record is reprocessed due to retries, **the same logical decision** uses the same audit key for an upsert, avoiding multiple audit rows for one occurrence. If business rules require logging every retry attempt, use a **separate attempt table** rather than overloading the decision table to count processing attempts.

`runId` can change on every attempt; avoid injecting a new `runId` into the logical audit key and creating duplicate identical decisions. When `policyVersion` changes, clarify whether it is an intentional new decision or a replay under the old policy.

### 7.3. Sample Audit Table Schema

Reference schema:

~~~sql
CREATE TABLE dedup_audit (
    audit_key VARCHAR(300) PRIMARY KEY,
    dataset_id VARCHAR(120) NOT NULL,
    source_record_id VARCHAR(200) NOT NULL,
    dedup_key VARCHAR(200),
    retained_record_ref VARCHAR(200),
    disposition VARCHAR(40) NOT NULL,
    reason_code VARCHAR(60) NOT NULL,
    schema_version VARCHAR(40),
    policy_version VARCHAR(40) NOT NULL,
    decision_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

Exact SQL syntax and `TIMESTAMP WITH TIME ZONE` support depend on the database engine. Index the audit table on `dataset_id`, `dedup_key`, or `reason_code` per query needs and data policies. To protect sensitive payloads, store references rather than copying every input field into the audit table.

If using `INSERT ... ON CONFLICT DO NOTHING` as in PostgreSQL, verify whether a duplicate audit key truly reflects the exact same decision. If a new write shares `audit_key` yet differs in content, raise an **audit conflict** instead of silently ignoring it.

## 8. Batch: Reconciling Before Marking Complete

In batch processing, every parsed and classified input occurrence must end in exactly one outcome:

\[
N_{\mathrm{input\_classified}}
= N_{\mathrm{kept}}
+ N_{\mathrm{exact\_duplicate}}
+ N_{\mathrm{key\_conflict}}
\]

Per the example:

\[
6 = 3 + 2 + 1
\]

If records fail schema checks, extend the formula with `N_{\mathrm{invalid}}`, and specify whether `input\_classified` includes them. If infra errors prevent classification, track `pending` and do not mark the batch complete.

Other key reconciliations:

- **Kept** record count must match valid non-conflicting keys chosen as representatives per contract.
- Every `EXACT_DUPLICATE` audit entry must link to a retained record with equivalent content.
- Every `KEY_CONFLICT` audit entry must carry evidence of differences under the schema/policy and route to inspection.
- Post-dedup monetary totals and transaction counts per currency/customer/time window must match a verified baseline dataset.
- Durably written audits must match committed drop/quarantine decisions without duplication from retries.

`count(distinct eventId)` alone cannot prove accurate deduplication: matching IDs with conflicting payloads get hidden inside that count.

### 8.1. Batch Processing Order Must Be Deterministic

Under first-wins, fix ordering via file manifests and numeric `lineNumber`, or SQL queries with an `ORDER BY` over enough columns to break ties. Never assume directory listing order, `HashMap` iteration order, or unordered SQL returns are stable.

When running distributed batches across partitions, replace first-wins with a **deterministic** selection policy using priority keys and tie-breakers. Audits must then state why a record won, and handle records sharing equal priority yet differing content.

### 8.2. Batch Reruns With Modified Source Data

Suppose an input file is altered after the initial run. Reusing the old `datasetId` while file contents or row counts change can misalign audits with different data. Identify **dataset versions** via manifest ID, checksum, or immutable snapshots, and store explicit lineage.

An intentional backfill rerun under a new policy can produce different dedup outcomes; publish a new **result version** and diff before/after rather than overwriting history without explanation.

## 9. Streaming: Replayed Events, State, TTL, and Late Data

Streaming differs from batch in that sources can run indefinitely, records arrive out of event-time order, and events can replay hours later. Processors must write audits while staying accurate across **replays**, **rebalances**, and **checkpoint recovery**.

### 9.1. Storing State by Dedup Key

A minimal state entry might hold:

~~~text
state[dedupKey] = {
    retainedRecordRef,
    canonicalFingerprint,
    schemaVersion,
    policyVersion,
    firstSeenAt,
    expiresAt
}
~~~

When a new event arrives:

~~~text
if parse/validate fails:
    send data error and metadata to quarantine
else if dedupKey has no state:
    create state, emit representative record
else if canonical payload matches:
    write EXACT_DUPLICATE audit, do not write business effect again
else:
    write KEY_CONFLICT audit, route case for inspection
once outputs and state are durable:
    checkpoint/commit source per runtime mechanism
~~~

This is a **logical model**, not code sufficient to claim exactly-once delivery. Frameworks such as Kafka Streams, Flink, or Spark differ in state and checkpoint mechanics; verify the target sink's contract as well.

### 9.2. TTL and Deduplication Horizon

You cannot retain every event key in RAM forever on an unbounded stream. Typically you pick a **dedup window** or state retention horizon aligned with replay capabilities and business needs.

For instance, keeping seen keys for 24 hours means a duplicate of `pay-101` arriving after 25 hours may be treated as a new record unless another protection layer exists. Thus, “24-hour dedup” **is not equivalent** to “never process duplicates.” If the source can replay 90 days, extend retention or use a durable key store / sink with unique constraints.

Distinguish:

- **Processing-time TTL**: state expires after a processing duration; simpler, yet sensitive to late arrivals and replays.
- **Event-time windows**: groups by business timestamp with watermarks/allowed lateness; requires explicit out-of-window policies.
- **Durable unique constraints at sink**: protects operations needing long-term dedup, usually keyed by source ID with atomic writes.

Once state expires, audits should note the inability to verify duplication past retention if required by contract, rather than claiming every unseen ID was never processed before.

### 9.3. Partitions and Race Conditions

If two workers concurrently see `eventId=pay-101` while neither local cache holds the key, both may decide `KEEP`. Prevent this with one of:

- Routing the same `dedupKey` to one partition/owner with serialized processing.
- Using a state store or database offering atomic **insert-if-absent** by key.
- Using transactions/unique constraints so only one representative commits.
- Routing concurrent conflicts into traceable retries and audits.

Partition keys must use the **exact same normalization rules** as dedup keys. Changing encoding/Unicode rules after state exists requires a state migration, repartition, or backfill plan; otherwise the same event looks like a different key.

### 9.4. Replays and Checkpoints

Under at-least-once delivery, a consumer can:

1. Receive a record at offset `N`.
2. Classify duplicate status and write audit or business outputs.
3. Crash before committing offset `N`.
4. Redeliver the exact record on restart.

Ensure **audits are not duplicated** and **already-written events do not add into aggregates again**. An audit key combining source position and `policyVersion` supports idempotent upserts. When source offsets change upon republishing the same event, business `dedupKey` must still catch duplicates across emissions.

Never label writing audits + checkpointing as “exactly-once” unless they share a transaction scope or an equivalent protocol guarantee. The true yardstick is **actual end-to-end behavior**, including sinks and failure recovery.

### 9.5. Backpressure and Slow Inspection Streams

Audit and quarantine outputs are resource-consuming sinks too. If the audit stream slows or fills while the pipeline still commits source records, drop evidence can be lost. Use bounded buffers, backoff retries, lag metrics, and pause/throttle rules. Never buffer payloads unboundedly in RAM or skip audits as “just logs” when policy mandates full auditing.

## 10. Workflow for Investigating and Reprocessing Dropped Records

Audits pay off when operations can use them to diagnose root causes and take proper action.

### 10.1. From Audit to Investigation Case

A reference workflow:

1. Dashboard alerts an unusual jump in `EXACT_DUPLICATE` or `KEY_CONFLICT` rates.
2. Investigator filters by `datasetId`, `reasonCode`, `dedupPolicyVersion`, and time range.
3. System traces `sourceRecordId` of the dropped record and `retainedRecordRef`.
4. Authorized personnel inspect required payload slices in raw/quarantine storage and compare under canonical schema.
5. Confirm whether it was a legitimate retry, conflicting source emission, normalization bug, misdefined dedup key, or genuine business update.
6. Record investigation resolution, fix version, and reprocessing plan if needed.
7. Rerun in a controlled way, reconcile outputs, and close the case.

An **exact duplicate** usually needs only evidence and metrics. A **same-key conflict** warrants higher priority, especially when amounts, currencies, or payment statuses differ.

### 10.2. Never Blindly “Restore” Dropped Records

If the deduplicator picked the wrong representative, simply replaying all dropped records can create new **duplicate transactions**. Determine which prior decisions hit which sinks, whether to **retract/correct/upsert**, or whether to backfill from a snapshot.

A reprocessing workflow should record:

- `reprocessId` and a new `policyVersion` when rules changed.
- Source scope to recompute, covering both retained and previously dropped records.
- Mechanisms preventing duplicate writes and comparing before/after by business key.
- Provenance of who/what approved, timestamp, and reconciliation results.
- Rollback capability or publishing a new result version if impact is wide.

If the same `eventId` carries two differing amounts, neither can automatically be assumed right simply for arriving first. Resolve conflicts using an authoritative data source or business workflow.

## 11. Monitoring Metrics and Alerts

Clearly separate source record counts, processing attempts, retained records, and audit decisions.

| Metric | Meaning |
| --- | --- |
| `source_records_read` | Occurrences read within a defined batch/offset scope |
| `records_validated`, `records_invalid` | Records passing contract checks vs. rejected for bad data |
| `dedup_kept` | Representative records retained |
| `dedup_exact_dropped` | Exact duplicates dropped |
| `dedup_key_conflict` | Records sharing keys with non-equivalent payloads |
| `dedup_audit_written` | Audit decisions durably persisted |
| `dedup_audit_write_failures` | Audit write failures needing retry/alerting |
| `unique_dedup_keys` | Distinct keys seen within processing scope |
| `dedup_state_size`, `dedup_state_evictions` | State cost and expiration exposure |
| `late_duplicates`, `replay_attempts` | Late duplicates and reprocessing attempts |
| `aggregate_total_after_dedup` | Post-dedup business aggregates, separated by currency |
| `conflict_review_backlog` | Unresolved conflict cases awaiting review |

**Example alert:** a duplicate rate jumping from 1% to 25% after a release can indicate excessive producer retries or broken consumer offset commits. High conflict rates can point to an overly broad dedup key or broken schema normalization. Alert thresholds must come from real baselines rather than treating illustrative ratios as universal standards.

Separate metrics for **attempts** vs. **unique source occurrences**: a record retried three times can trigger three executions yet only one logical audit decision when the sink supports idempotency.

## 12. Functional and Recovery Test Matrix

| Test Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Single valid event | `KEEP`, no drop audit created |
| T02 | Two copies sharing ID and canonical content | 1 `KEEP`, 1 `EXACT_DUPLICATE`, referencing kept record |
| T03 | Same ID, differing amount | 1 `KEEP` per policy, 1 `KEY_CONFLICT` quarantined |
| T04 | Two transactions with distinct IDs, same amount and customer | Both kept if contract uses `eventId` |
| T05 | Missing `eventId` | Data error branch; not classified as duplicate |
| T06 | `12.5` and `12.50` USD | Identical payload if schema standardizes scale 2 |
| T07 | `12.50 USD` and `12.50 EUR` | Content conflict if sharing ID; never equate currencies |
| T08 | Unicode NFC and NFD in key | Behaves per published normalization policy |
| T09 | One `eventId` appearing via two sources | Deduplicated or kept depending on confirmed key scope |
| T10 | Same `orderId`, revision 2 and revision 3 | Processed as valid update, not dropped as exact duplicate |
| T11 | Six-row example batch | KEEP=3, EXACT=2, CONFLICT=1, USD total=22.75 |
| T12 | Reorder `List` under first-wins | Representative can change; test clarifies snapshot/order requirement |
| T13 | Modified file reusing `datasetId` | Source version/checksum mismatch detected |
| T14 | Main output succeeds, audit write fails | Batch not committed; retry finishes audit without doubling main output |
| T15 | Audit sink receives same decision twice | Single logical audit via unique key/upsert |
| T16 | Two workers concurrently see unseen key | Only one `KEEP` commits via atomic/partitioned mechanism |
| T17 | Kafka replay after failed checkpoint | No double-counted revenue, no duplicate audits |
| T18 | Copy arrives after state TTL | Behavior matches published window; alerts risk outside dedup horizon |
| T19 | Conflicting payloads sharing audit key | Consistency error raised, never silently discard one decision |
| T20 | Reprocess with new `policyVersion` | Traces new policy, reconciles without ambiguous history overwrites |

### 12.1. Checking Invariants

For the six-record example parsed, classified cleanly, and free of technical errors:

\[
N_{\text{input}} =
N_{\text{kept}} + N_{\text{duplicate}} + N_{\text{conflict}}
\]

For each duplicate audit record, the verification invariant is:

\[
\text{dedupKey}_{\text{discarded}}
=
\text{dedupKey}_{\text{retained}}
\]

and for `EXACT_DUPLICATE`, canonical payloads must match per policy. For `KEY_CONFLICT`, there must be at least one difference deemed meaningful by contract, and the case routed for inspection.

Avoid writing naive equations like `sum(input amounts) - sum(duplicates) = sum(output)` when inputs contain `KEY_CONFLICT`, multiple currencies, refunds, or update events; explicitly define calculation rules and data scope.

## 13. Practice Exercise: Checking Duplicate Transactions Across Two Sources

A payment system receives:

- **Batch files** containing historical transactions, eligible for reruns.
- **Event topic** emitting new transactions, occasionally replaying after reconnects.
- **Database** storing aggregated totals by `customerId` and `currency`.

Expected contract: `eventId` is globally unique and never reused, `amount` is decimal per currency, and `eventTime` is business timestamp. Historical files and the topic can contain overlapping transactions.

Requirements:

1. Define the dedup key and canonical payload comparison, explicitly listing fields excluded from comparison (e.g., ingestion time).
2. Design the audit structure including occurrence identifier, drop reason, representative record, and `policyVersion`.
3. Write a batch classifier using a Java `Map`, then use the Stream API to count records by reason.
4. Prove an exact duplicate does not inflate totals, while an amount conflict routes to inspection.
5. Propose a deduplication mechanism across files and topic when both sources run in parallel.
6. Handle failures where the database write succeeds yet the audit write fails; define when offsets/batches may commit.
7. Choose dedup state scope and retention to support 30-day historical replays.
8. Set up alerts for sudden spikes in duplicate and conflict rates.

**Solution hints:**

- If `eventId` is genuinely globally unique, both sources can share the same namespace; otherwise verify a replacement business key.
- `sourceRecordId` must distinguish file occurrences (`fileId + rowId`) from topic occurrences (`topic + partition + offset`).
- Use unique keys/idempotent upserts for event representatives and audits. Without a shared transaction, consider an outbox or compensating write flow with safe checkpoints.
- For 30-day replays, a 24-hour state TTL cannot claim full-horizon deduplication; extend state or enforce a durable unique-key layer at the sink.
- Conflicts can be detected and resolved by comparing retained vs. quarantined records, then executing a controlled backfill if the representative changes.

## 14. Pre-Production Checklist

- [ ] Dedup key, uniqueness scope, schema, and canonical comparison policy published.
- [ ] Exact duplicates, key conflicts, valid updates, invalid records, and late events distinguished.
- [ ] Clear representative selection rules, with tie-breakers if distributed.
- [ ] Every dropped/quarantined record produces an audit pointing to `sourceRecordId`, `dedupKey`, `reasonCode`, and `retainedRecordRef`.
- [ ] Audits store schema version, policy version, decision timestamp, and lineage sufficient for reproduction.
- [ ] Sensitive payloads kept out of open logs; access control, retention, and raw-record lookup in place.
- [ ] Idempotent keys exist for both business records and audit records across retries.
- [ ] Mechanisms guarantee required outputs persist before committing batches/offsets.
- [ ] TTL, dedup windows, watermarks, late-data handling, and dedup horizon defined.
- [ ] Tested for replays, concurrency, crashes between sinks, audit failures, and same-key conflicts.
- [ ] Reconciled kept counts, dropped counts, conflicts, and post-dedup aggregates.
- [ ] Workflow exists for investigation, correction, reprocessing, and recording new decision trails.

**Conclusion:** In deduplication, excluding a record from the main processing branch is **a data decision that must be explainable**. Recording the reason, source position, representative record, policy version, and supporting evidence helps `DATA_PROCESSING` pipelines prevent double counting, surface conflicts, and verify results when batch or streaming jobs rerun. Java Collections and the Stream API support implementing classification and summaries, while production systems must add durable auditing, idempotency, state control, and reconciliation to guarantee end-to-end correctness.

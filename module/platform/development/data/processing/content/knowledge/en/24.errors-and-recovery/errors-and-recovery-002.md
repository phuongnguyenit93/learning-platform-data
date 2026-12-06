# Deciding to Stop, Skip, or Quarantine by Contract

A DATA_PROCESSING pipeline reads revenue events from a message broker, normalizes category codes, filters records, joins a reference table, groups them, and sums amounts. In a batch of 100,000 events, the system encounters three situations: a heartbeat carrying no transaction; a sales record missing `eventId`; and an event with a `schemaVersion` not yet supported by the application. If every error stops the job, the pipeline easily stalls over a single record. Yet if every error is caught with `catch (...)` and skipped, reports can silently miss revenue. Sending every error to a dead-letter queue (DLQ) is also wrong: an unreachable database does not turn thousands of valid records into bad data.

The solution is **defining an error decision contract**: which conditions force **stopping** (*stop/fail*), which may be **skipped** (*skip*), and which must be **quarantined** (*quarantine*) for repair or replay. These behaviors must be decided before an incident occurs, tied to business criticality, recoverability, result integrity, commit scope, and observability.

This lesson belongs to the **Errors and Recovery** chapter of the **DATA_PROCESSING** module. It connects directly to normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections/Stream API, while distinguishing batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **data** errors, **contract/schema** errors, **business** errors, **transient infrastructure** errors, **logic** bugs, and **consistency** errors.
2. Build a STOP, SKIP, QUARANTINE policy matrix by error type, severity, and business requirements.
3. Know when **bounded retry** is needed instead of immediately stopping, skipping, or quarantining.
4. Define evidence for skipping/quarantining, data quality budgets, and thresholds that must stop an entire batch or partition.
5. Design a replayable quarantine/DLQ flow that protects sensitive data and links to source offsets and schema/logic versions.
6. Explain why **writing results, recording quarantine/skip markers, and confirming source progress** must be coordinated to avoid losing or duplicating events.
7. Write a Java 17 example with strongly typed outcomes, decision rules, and aggregations that never silently swallow exceptions.
8. Apply the contract to batch, streaming, event-time windows, and multi-worker systems; measure, test crash/replay, and reconcile metrics.

## 2. Three Final Actions That Are Not Equivalent

| Action | Meaning | Preconditions | Impact on Progress |
|---|---|---|---|
| **STOP / FAIL** | Do not proceed in the affected scope; report failure for intervention/recovery | Continuing risks wrong numbers, data loss, or unsafe classification | **Do not** mark unprocessed parts as succeeded |
| **SKIP** | Intentionally produce no output effect for an identified record | Contract **explicitly allows** not processing; has reason and evidence | Source may advance **after** the skip decision is safely recorded per contract |
| **QUARANTINE** | Isolate the record from the main path, storing data/evidence for investigation, repair, or replay | Error record is isolatable, quarantine store is available, and policy allows main path to continue | Advance source only after quarantine is **durably written** and reconcilable |

**RETRY** is a recovery strategy **before a final decision**, not one of the three data-processing outcomes. Retrying makes sense when the failure can self-resolve, such as timeouts, bounded 429/503 responses, or retryable transaction deadlocks. Once the retry budget is exhausted, the error may need to **STOP** rather than QUARANTINE.

### Same-Pipeline Example

```text
Input v1 | H-01 | HEARTBEAT            --> SKIP by contract
Input v1 | E-02 | SALE, missing eventId --> QUARANTINE
Input v2 | E-03 | SALE                 --> STOP: unsupported schema
DB timeout writing E-04                 --> Bounded RETRY; STOP if budget exhausted
```

Allowing a heartbeat to be skipped **does not** mean a transaction with a parse error may also be skipped. The two record types carry different risk levels.

## 3. What Does "By Contract" Mean to Write Down?

An error-handling contract should contain at least:

| Contract Field | Example | Meaning |
|---|---|---|
| `sourceName` / `sourceVersion` | `sales-events / snapshot-42` | Which source is being processed |
| `schemaVersion` | `v1` | Which data structures are supported |
| `logicVersion` | `sales-pipeline-v3` | Version of normalization/aggregation rules |
| `recordType` | `SALE/CORRECTION/HEARTBEAT` | Event type and allowed effects |
| `businessKey` / `eventId` | `order-73 / E-204` | Business key and event identity |
| `validationRules` | Required ID, valid amount, valid currency | Invariants that must hold |
| `errorCode -> action` | `UNKNOWN_SCHEMA -> STOP` | Explicit decision rules |
| `qualityBudget` | At most 20 quarantined events per 10,000-event batch | Quality threshold and measurement scope |
| `retryPolicy` | 3 attempts, exponential backoff and jitter | How transient failures are handled |
| `quarantineDestination` | Transactional table or DLQ | What is stored, how it commits, retention |
| `progressPolicy` | Commit source offset only after effect/quarantine/skip marker | Prevent losing events on crash |
| `replayPolicy` | Quarantine retains original source ID/version | Safely return repaired data to main path |
| `owner` / `SLA` | Data ops team; respond within 1 hour | Who is accountable on failure |

Do not merely store a config table mapping names to actions; state **why** an action is permitted. For financial revenue data, missing money cannot be considered "accurate" just because a 0.5% error budget was configured. An error budget is an **approved risk-governance mechanism**, not a license to delete arbitrary rows for throughput.

### Sample Contract

```yaml
contractVersion: sales-errors-v1
inputSchema: v1
logicVersion: sales-aggregate-v3
currencyPolicy: USD_ONLY
rules:
  HEARTBEAT: SKIP
  MISSING_EVENT_ID: QUARANTINE
  INVALID_AMOUNT_FORMAT: QUARANTINE
  UNSUPPORTED_CURRENCY: QUARANTINE
  UNKNOWN_SCHEMA: STOP
  UNKNOWN_EVENT_TYPE: STOP
  DUPLICATE_IDENTICAL_EVENT: SKIP
  DUPLICATE_CONFLICT: STOP
  AGGREGATE_OVERFLOW: STOP
  SINK_UNAVAILABLE: RETRY_THEN_STOP
quarantine:
  maxRecordsPerBatch: 2
  requireDurableWrite: true
progress:
  advanceOnlyAfterDurableDecision: true
```

This is **illustrative YAML representing a business contract**, not a configuration automatically recognized by Java/Jackson/Kafka libraries. Real systems need parsers, version tests, and policy enforcement mechanisms. When changing the contract version, record the version in markers and outputs for reproducibility.

## 4. Classifying Errors by Cause and Safety Level

| Error Type | Example | Typically Appropriate Decision | Key Considerations |
|---|---|---|---|
| **Valid control event** | Heartbeat, health-check marker | SKIP | Contract explicitly permits skipping record type |
| **Exact duplicate record** | Same event ID and already-committed content | SKIP duplicate effect | Verify marker and ID scope |
| **Isolated data error** | Missing required field, unparseable date | QUARANTINE | Cause no side effects prior to quarantine |
| **Isolated business value error** | Unsupported currency, unrecognized product code | QUARANTINE or STOP | Depends on report criticality |
| **Unsupported schema version** | Producer emits `v2`, consumer only understands `v1` | STOP | May affect bulk records; do not guess parsing |
| **Uniqueness cannot be guaranteed** | Same eventId with differing payloads | STOP or controlled scope-wide isolation | May indicate a bug or unsupported revisions |
| **Aggregation overflow** | `SUM(long)` overflow | STOP | Never continue with negative wraparound totals |
| **Sink timeout / connection error** | Database unavailable | RETRY, then STOP | Do not turn all records into "bad input" |
| **429 / rate limit** | API exceeds QPS | RETRY per quota; backpressure | Unbounded retry creates request storms |
| **Programming bug** | NPE from wrong code assumption, bad comparator | STOP | Do not swallow exceptions and write incomplete data |
| **Very late data** | Event belonging to a FINAL window | SIDE OUTPUT/QUARANTINE or other policy | Watermark/retention/business correction |
| **Checksum/checkpoint mismatch** | Output or state disagrees with snapshot | STOP/restore valid checkpoint | Never self-mark as succeeded |

**No single action mapping fits every business.** The same "missing IP address" error may be SKIP in analytics not using IPs, QUARANTINE in fraud detection, or STOP if the contract mandates IPs on every event. Decisions must reflect **data semantics and the cost of omission or duplication**.

## 5. Decision Flow: Error or Just a State Requiring Waiting?

```mermaid
flowchart TD
    A[Receive record or processing error] --> B{Unsupported/changed schema, logic, or snapshot?}
    B -->|Yes, cannot prove safety| S[STOP affected scope]
    B -->|No| C{Transient recoverable failure?}
    C -->|Yes| R[Bounded retry + backoff/backpressure]
    R --> D{Succeeded?}
    D -->|Yes| E[Commit result per contract]
    D -->|No, budget exhausted| S
    C -->|No| F{Allowed to produce no effect?}
    F -->|Yes, explicit contract| K[SKIP + audit/marker]
    F -->|No| G{Isolated error and quarantine available?}
    G -->|No| S
    G -->|Yes| H{Quality budget still allows?}
    H -->|No| S
    H -->|Yes| Q[Durable QUARANTINE + reason]
    K --> I[Commit progress safely]
    Q --> I
    E --> I
```

This workflow is a **check priority order**, not a rule engine replacing business logic. In practice, a record missing a field is not automatically free of systemic risk; if 50% of records fail identically due to a broken parser rollout, the quality gate must halt rather than mass-quarantining and reporting "success".

### At What Scope Should You Stop?

"Stopping" does not always mean killing the whole cluster. You can:

- Stop **a single record** and return an error for upstream handling (synchronous API).
- Stop **a partition/shard** because its offset cannot safely advance.
- Stop **a batch/work unit** and roll back that unit's output.
- Stop **the entire job** because a shared schema/version is invalid.
- Stop **publishing the report** even if other work units continue staging.

The scope must be explicit; if one worker stops while the coordinator assumes the whole batch committed, the error still corrupts final results.

## 6. When Must You STOP?

STOP is the **integrity-preserving** choice when continuing risks producing untrustworthy results or violating the contract.

Typical situations:

1. **Unreadable schema/logic version** leaving no way to know which rules decode the event.
2. **Duplicate ID with conflicting data** when the source declares no revision mechanism.
3. **Overflow or algorithmic error** in SUM/COUNT, hash join, sort, dedup, or conversions, rendering outputs untrustworthy.
4. **Unable to write quarantine** while policy requires retaining all invalid records for investigation.
5. **Uncertain transaction commit status** without idempotency/ID lookup; never blindly retry delta additions.
6. **Error count exceeds the quality threshold** within the configured evaluation window.
7. **Unversioned/unsnapshotted source mutation** so replaying a unit could read different data.
8. **Lost required state/checkpoint** for dedup, joins, or windows; never resume from a new offset with empty state.
9. **Absolute legal/business rules**: e.g., never drop confirmed transactions or sum unconverted multi-currency amounts.

### Fail Fast Without Losing Evidence

On critical failures, stop **before writing new side effects**, while preserving appropriate evidence: contract version, source partition/offset, input fingerprint, error code, sanitized stack trace, attempt ID, and current checkpoint.

Do not log full card numbers/PII/tokens just for "easy debugging". Audits only need enough to locate and re-read the source safely. STOP also does not mean deleting staging data or committing offsets to skip the offending record.

### How Do STOP and Retry Relate?

For configuration errors or unsupported schemas, retrying the same data with the same binary usually **changes nothing**; STOP early and wait for parser deployment or contract fixes.

For transient failures like network timeouts, retry first. Once the deadline/retry budget is exhausted, you must still STOP or transition to a defined durable mechanism; do not auto-quarantine every event simply because the database is overloaded.

## 7. When May You SKIP?

SKIP is **intentionally producing no effect**, not a synonym for "catch the exception and carry on".

Eligible cases:

- **Control events carrying no business data**, such as schema-defined heartbeats/keepalives.
- **Already-committed duplicates** sharing identity and content per contract; produce no second effect.
- **Data outside the declared filter scope**: e.g., a report counting only `eventType=SALE` where other types are routed per contract.
- **Best-effort telemetry** where the contract allows sampling/dropping events with error-margin tracking.

SKIP must answer:

1. **Specific reason:** `CONTROL_RECORD`, `DUPLICATE_COMMITTED`, `OUT_OF_SCOPE`, never merely `UNKNOWN`.
2. **Evidence:** offset/ID/logic version, dedup or filter check result.
3. **Data impact:** whether the event affects counts/sums or enters the QA denominator.
4. **Progress:** skip decision is recorded sufficiently so the source can be acked without losing real events.
5. **Auditability:** accepted/filtered/skipped counts reconcile against source counts.

### "Skipping Error Records" Is a Dangerous Policy

For example, missing `amountCents` silently treated as 0:

```java
// WRONG if contract does not allow default amount = 0:
long cents;
try {
    cents = Long.parseLong(rawAmount);
} catch (NumberFormatException ex) {
    cents = 0L; // turns an error into a zero-amount transaction
}
```

The report looks complete because record counts match, yet total revenue is short. If a required field is invalid, you must QUARANTINE or STOP per contract—never "repair" via guessed defaults.

### Duplicate Events Are Not Duplicate Business Keys

`orderId=O-7` may appear in `OrderCreated` and `OrderCorrected` with different revisions; deduping strictly by `orderId` drops valid corrections. Distinguish:

- `eventId`: identity of an immutable event.
- `businessKey`: the related business entity.
- `sourceOffset`: position in the source partition.
- `revision`: change sequence of an entity.
- `outputKey`: identity of a join pair or aggregation window.

Skip duplicates only if **key, retention scope, and content** match the contract.

## 8. When to QUARANTINE?

QUARANTINE retains records ineligible for the main path **without losing the ability to reprocess them**.

Usually suitable when:

- An isolated record lacks an ID or required field but can be located by source partition/offset.
- A timestamp is unparseable or out of valid bounds.
- A currency/product code lacks mapping, and the contract allows temporarily omitting such records with an accompanying quality report.
- Payload violates supported schema yet can be isolated **by defined version**, provided it is an isolated error rather than widespread schema drift.
- Very late events past the final watermark require a separate correction/backfill workflow outside the main streaming path.

### Quarantine Is Not a Dumping Ground

A quarantined record should attach at minimum:

| Field | Why Needed |
|---|---|
| `quarantineId` | Idempotency when the same record is redelivered |
| `sourceName` / `partition` / `offset` | Locate the exact source record |
| `sourceSnapshotVersion` | Ensure the source is reproducible |
| `eventId` (if parseable) | Link business record |
| `errorCode` / `fieldPath` | Know what failed and in which field |
| `contractVersion` / `logicVersion` | Know which rules applied |
| `payloadRef` or protected raw copy | Sufficient data for repair/replay |
| `payloadHash` | Detect uncontracted payload changes |
| `firstSeenAt` / `attempt` | Track backlog age |
| `status` | OPEN, TRIAGED, FIXED, REPLAYED, CLOSED |
| `owner` / `resolutionReason` | Accountability and closure evidence |

If data contains sensitive fields, store payloads only in permission-controlled/encrypted storage with proper retention; logs/metrics should carry only safe IDs/hashes/summaries.

### What Happens After Quarantine?

A closed-loop workflow:

```text
QUARANTINE (durable)
   -> classify root cause
   -> fix source or update mapping/schema
   -> replay with same event identity or new revision per contract
   -> verify sink idempotency
   -> reconcile results + version
   -> close quarantine with evidence
```

**Writing to a DLQ does not mean the data has been processed successfully.** The system can only claim "the main path finished all *accepted* records" within policy; it must report how much business value remains quarantined and excluded from the report.

## 9. RETRY: Transient Failures Are Not Bad Data

Recoverable failures:

- Database connection reset; query timeout.
- API returns `429 Too Many Requests` or `503 Service Unavailable`.
- Transaction deadlock/serialization conflict where **the whole transaction** can safely retry.
- Object storage returns a transient error.
- Checkpoint upload interrupted with a recovery mechanism.

A bounded retry policy includes:

| Property | Example | Purpose |
|---|---|---|
| `maxAttempts` | 3 attempts | Avoid infinite loops |
| `perAttemptTimeout` | 2 seconds | Avoid waiting on unresponsive calls |
| `overallDeadline` | 10 seconds | Cap total retry duration |
| `backoff` | 200 ms → 400 ms → 800 ms | Reduce load during failure |
| `jitter` | Add controlled randomness | Prevent all workers retrying simultaneously |
| `retryableCodes` | 429/503/timeout | Do not retry permanent schema errors |
| `idempotencyKey` | `source+partition+offset+version` | Prevent duplicate side effects on lost responses |
| `fallback` | STOP or route to durable backlog | Clear action after budget exhaustion |

Numbers are illustrative only; calculate against actual target quotas and processing SLAs. When an external dependency supplies `Retry-After`, evaluate and respect it per contract.

### Timeout After Write Is a Special Case

An HTTP/DB request may have **committed on the server** even though the client lost the response. Retrying an unguarded `UPDATE total = total + amount` double-counts. Before retrying, you need:

- A durable idempotency key supported by the server;
- Or transaction status lookup by request ID;
- Or delta recording via transaction/unique event ID;
- Or halting and reconciling if the target cannot report whether the effect occurred.

**Retry-safety** is a property of the full operation and commit protocol, not something gained by wrapping three lines in `try/catch`.

## 10. Data Quality Budgets: How Many Errors Before Stopping?

If the contract permits quarantining some records, set a **quality gate** so the pipeline halts when errors become systemic.

Ways to define it:

- Absolute error count: at most 2 quarantined records per work unit.
- Percentage: at most 0.1% of batch records quarantined.
- By error type: `UNKNOWN_SCHEMA = 0 tolerance`; `MISSING_OPTIONAL_FIELD` has its own threshold.
- Over time: at most 5 error events/minute in a steady measurement window.
- By key/tenant: no single customer or sub-source exceeds a critical threshold.
- By business value: total monetary amount **potentially affected** by quarantined records, not just record counts.

### Denominator and Warm-up Thresholds

Suppose 2 of the first 10 records fail: 20% error rate. After processing all 100,000 records, still only 2 errors: 0.002%. If policy relies purely on instantaneous ratios, the pipeline may stop prematurely or miss a notable burst.

Specify:

1. **Measurement scope:** per batch, per partition, per source, sliding event-time or processing-time window.
2. **Denominator:** all source records, parseable records, or business records? Do heartbeats enter the denominator?
3. **Minimum sample size:** e.g., evaluate ratio only after receiving at least 1,000 records, while absolute/critical limits apply immediately.
4. **Action on breach:** block publishing, stop input partition, or stop entire job.
5. **Retry counting:** if one bad event is redelivered three times, does it count as **one error record** or three attempts? Usually metrics track both, while quality budgets align on record identity.

**Never adjust quality budgets just to "turn dashboards green".** If revenue is missing due to quarantined data, mark the report **INCOMPLETE/PROVISIONAL** or block publishing when completeness is required.

### Combined Rules

Example:

```text
STOP immediately on UNKNOWN_SCHEMA or DUPLICATE_CONFLICT.

QUARANTINE at most 2 format-error records per unit.
On the 3rd error: STOP unit, do not self-mark the 3rd error as handled.

SKIP HEARTBEAT is excluded from the sales data denominator.

Publish FINAL revenue only if:
  - all required units have committed;
  - OPEN quarantines stay within the reporting contract;
  - source/accepted/skipped/quarantined reconciliation succeeds.
```

Thresholds must be versioned, logged in audits, and applied consistently across retries/restarts.

## 11. Distinguishing "Excluded from Aggregation" from "Never Lost"

In financial pipelines, a quarantined record **must not contribute to interim totals**; yet its data must be preserved for repair and later accounting. If a report may be published while quarantines remain, state clearly:

```text
reportStatus = PROVISIONAL
acceptedSales = 9998
quarantinedSales = 2
currency = USD
logicVersion = sales-v3
```

Never add **unparseable** amounts as 0 and claim the total is exact. If the source provides control totals, reconcile:

```text
sourceRecords
  = appliedRecords + filtered/skippedRecords
    + quarantinedRecords + recordsNotYetCommitted
```

This equation requires defining **unique record identity** so replays do not inflate `sourceRecords`. For STOP errors, the failing record remains in `recordsNotYetCommitted` or a held failed state for retry, never counted as processed.

## 12. Atomicity: Never ACK Before Quarantine Is Durably Persisted

Common broken sequence:

```text
1. Read event E-9 from broker.
2. Send E-9 to DLQ using an asynchronous API.
3. ACK offset immediately.
4. Process crashes before DLQ actually writes E-9.

=> Source has advanced, DLQ lacks E-9.
=> E-9 is lost.
```

**An asynchronous send returning a Future is not proof the record committed.** You must await durable confirmation and coordinate with source progress, or use an appropriate transactional protocol.

### 12.1. All Three Decision Types Need Commit Semantics

| Decision | What Must Be Durable Before Advancing Source |
|---|---|
| APPLY | Output and state/marker committed per contract |
| SKIP | Skip decision is auditable/dedupable and drops no required effect |
| QUARANTINE | Error record/evidence committed at target store |
| STOP | **Do not** advance past unprocessed records; preserve recovery state |

If a **transactional database** stores progress, aggregates, and quarantine, they can be written **in the same transaction**. If the source broker and DLQ are Kafka topics, broker transactions can cover outputs/offsets within supported bounds and proper consumer isolation settings. If the DLQ is an external SaaS API sharing no transaction with the source, use **outbox/inbox, idempotency, or a checkpoint/commit protocol** to close the uncertainty window.

### 12.2. Suggested SQL Schema for Quarantine

```sql
-- PostgreSQL example; quarantineId must remain stable across retries.
CREATE TABLE quarantined_events (
    quarantine_id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    source_partition TEXT NOT NULL,
    source_offset BIGINT NOT NULL,
    source_version TEXT NOT NULL,
    contract_version TEXT NOT NULL,
    error_code TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    protected_payload_ref TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE UNIQUE INDEX quarantined_source_identity
ON quarantined_events (
    source_name, source_partition, source_offset, source_version
);
```

If source sequence numbers can be reused across snapshots, `source_version` must distinguish snapshots. If sources identify records differently or connectors alter offsets, design identity around the real protocol rather than forcing one default key everywhere.

### 12.3. Writing in the Same Transaction

```text
BEGIN
  - Read source partition progress and lock to prevent races.
  - Compute processing decision under contract version.
  - If APPLY: write output/idempotency marker.
  - If QUARANTINE: upsert quarantine record by source identity.
  - If SKIP: write required marker/audit.
  - Only when all succeed: update next source position.
COMMIT
```

On rollback, none of output/quarantine/progress is exposed. If commit succeeds but source ACK is lost, replay detects the existing marker/progress and creates no duplicate effects. This is a **concrete design** for resources within the same transaction; it does not automatically make external non-DB systems atomic.

## 13. Java 17: Typed Decisions, Never Swallowing Errors or Silently Dropping Records

This example simulates **a finite batch partition inside one JVM**, with input rows formatted as `|`-delimited strings:

```text
schemaVersion|eventId|kind|category|currency|amountCents
```

Illustrative contract:

- Supports `v1`; unsupported `v2` triggers STOP for contract inspection.
- Valid `HEARTBEAT` carries no monetary contribution: SKIP.
- `SALE`: amount must be non-negative; `CORRECTION` may be negative and still contributes to totals if valid.
- Only `USD` is supported; other currencies are QUARANTINED in this example (could be STOP in real business rules).
- Missing ID, invalid amount, or bad format: QUARANTINE while under **2 quarantined records/unit**.
- Already-applied event ID with identical normalized content: SKIP duplicate; same ID with different content: STOP.
- Any overflow when summing totals: STOP.
- Offsets in the example are **contiguous from 0** within the same partition; STOP does not advance the cursor past the offending record.

This is an **in-memory decision and state model** to illustrate the algorithm. It **does not provide durable quarantine, transactions, or exactly-once guarantees**. Production must pair this with the protocols in Section 12.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public class ErrorDecisionContractDemo {
    enum Action {
        APPLIED, SKIPPED, QUARANTINED, STOPPED
    }

    enum Reason {
        NONE,
        CONTROL_RECORD,
        DUPLICATE_EVENT,
        REPLAY_OFFSET,
        BAD_FORMAT,
        MISSING_FIELD,
        INVALID_AMOUNT,
        NEGATIVE_SALE,
        UNSUPPORTED_CURRENCY,
        UNKNOWN_SCHEMA,
        UNKNOWN_KIND,
        DUPLICATE_CONFLICT,
        OFFSET_GAP,
        NUMERIC_OVERFLOW,
        QUALITY_BUDGET_EXCEEDED
    }

    record SourceRow(String partition, long offset, String payload) {}
    record Event(
            String eventId,
            String kind,
            String category,
            String currency,
            long amountCents
    ) {}
    record Stats(long count, long amountCents) {}
    record Decision(Action action, Reason reason, String note) {}
    record Quarantine(
            String partition, long offset, String payload,
            Reason reason, String contractVersion
    ) {}
    record Parsed(Event event, Decision decision) {}

    static final class Processor {
        private static final String CONTRACT_VERSION = "sales-errors-v1";
        private static final int MAX_QUARANTINED = 2;

        private final Map<String, Long> nextOffset = new HashMap<>();
        private final Map<String, Event> acceptedById = new HashMap<>();
        private final Map<String, Stats> totals = new TreeMap<>();
        private final List<Quarantine> quarantine = new ArrayList<>();

        private int applied;
        private int skipped;
        private int stopped;

        static Decision decision(Action action, Reason reason,
                                 String note) {
            return new Decision(action, reason, note);
        }

        static Parsed classify(String payload) {
            if (payload == null) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.BAD_FORMAT,
                        "Empty/null payload"));
            }

            String[] fields = payload.split("\\|", -1);
            if (fields.length != 6) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.BAD_FORMAT,
                        "Requires exactly 6 columns"));
            }
            if (!"v1".equals(fields[0])) {
                return new Parsed(null, decision(
                        Action.STOPPED, Reason.UNKNOWN_SCHEMA,
                        "Unsupported schema version"));
            }

            String id = fields[1].trim();
            String kind = fields[2].trim()
                    .toUpperCase(Locale.ROOT);
            String category = fields[3].trim()
                    .toUpperCase(Locale.ROOT);
            String currency = fields[4].trim()
                    .toUpperCase(Locale.ROOT);

            if (id.isBlank()) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.MISSING_FIELD,
                        "Missing eventId"));
            }

            if (!kind.equals("SALE") && !kind.equals("CORRECTION")
                    && !kind.equals("HEARTBEAT")) {
                return new Parsed(null, decision(
                        Action.STOPPED, Reason.UNKNOWN_KIND,
                        "Undefined event kind"));
            }

            long amount;
            try {
                amount = Long.parseLong(fields[5].trim());
            } catch (NumberFormatException ex) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.INVALID_AMOUNT,
                        "Amount is not a valid long"));
            }

            if (kind.equals("HEARTBEAT")) {
                if (amount != 0L) {
                    return new Parsed(null, decision(
                            Action.STOPPED, Reason.UNKNOWN_KIND,
                            "HEARTBEAT must not carry amount"));
                }
                return new Parsed(null, decision(
                        Action.SKIPPED, Reason.CONTROL_RECORD,
                        "Heartbeat does not contribute to revenue"));
            }

            if (category.isBlank()) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.MISSING_FIELD,
                        "Missing category"));
            }
            if (!currency.equals("USD")) {
                return new Parsed(null, decision(
                        Action.QUARANTINED,
                        Reason.UNSUPPORTED_CURRENCY,
                        "Currency lacks handling policy"));
            }
            if (kind.equals("SALE") && amount < 0L) {
                return new Parsed(null, decision(
                        Action.QUARANTINED, Reason.NEGATIVE_SALE,
                        "SALE does not allow negative amount"));
            }

            return new Parsed(
                    new Event(id, kind, category, currency, amount),
                    decision(Action.APPLIED, Reason.NONE, "Valid"));
        }

        private Decision stop(Reason reason, String note) {
            stopped++;
            return decision(Action.STOPPED, reason, note);
        }

        private void advance(SourceRow raw) {
            nextOffset.put(raw.partition(),
                    Math.addExact(raw.offset(), 1L));
        }

        Decision handle(SourceRow raw) {
            Objects.requireNonNull(raw);
            if (raw.partition() == null
                    || raw.partition().isBlank()
                    || raw.offset() < 0L
                    || raw.offset() == Long.MAX_VALUE) {
                return stop(Reason.BAD_FORMAT,
                        "Invalid source identity");
            }

            long expected = nextOffset.getOrDefault(
                    raw.partition(), 0L);
            if (raw.offset() < expected) {
                // Demo assumes an immutable source snapshot.
                // Production must verify source/offset/version,
                // not merely compare smaller offset numbers.
                skipped++;
                return decision(Action.SKIPPED,
                        Reason.REPLAY_OFFSET,
                        "Offset already processed in demo");
            }
            if (raw.offset() > expected) {
                return stop(Reason.OFFSET_GAP,
                        "Cannot jump past unprocessed offset");
            }

            Parsed classified = classify(raw.payload());
            Decision result = classified.decision();
            if (result.action() == Action.STOPPED) {
                return stop(result.reason(), result.note());
            }
            if (result.action() == Action.SKIPPED) {
                skipped++;
                advance(raw);
                return result;
            }
            if (result.action() == Action.QUARANTINED) {
                if (quarantine.size() >= MAX_QUARANTINED) {
                    return stop(Reason.QUALITY_BUDGET_EXCEEDED,
                            "Exceeded unit quarantine budget");
                }
                quarantine.add(new Quarantine(
                        raw.partition(), raw.offset(),
                        raw.payload(), result.reason(),
                        CONTRACT_VERSION));
                advance(raw);
                return result;
            }

            Event event = classified.event();
            Event old = acceptedById.get(event.eventId());
            if (old != null) {
                if (!old.equals(event)) {
                    return stop(Reason.DUPLICATE_CONFLICT,
                            "Same eventId with differing content");
                }
                skipped++;
                advance(raw);
                return decision(Action.SKIPPED,
                        Reason.DUPLICATE_EVENT,
                        "Already applied same eventId/content");
            }

            String groupKey =
                    event.currency() + "/" + event.category();
            Stats current = totals.getOrDefault(
                    groupKey, new Stats(0L, 0L));
            final Stats updated;
            try {
                updated = new Stats(
                        Math.addExact(current.count(), 1L),
                        Math.addExact(
                                current.amountCents(),
                                event.amountCents()));
            } catch (ArithmeticException ex) {
                return stop(Reason.NUMERIC_OVERFLOW,
                        "Aggregate cannot be represented as long");
            }

            // Single thread, no external side effects.
            totals.put(groupKey, updated);
            acceptedById.put(event.eventId(), event);
            applied++;
            advance(raw);
            return result;
        }

        int appliedCount() { return applied; }
        int skippedCount() { return skipped; }
        int quarantinedCount() { return quarantine.size(); }
        int stoppedCount() { return stopped; }
        Map<String, Stats> totals() { return Map.copyOf(totals); }
        List<Quarantine> quarantine() {
            return List.copyOf(quarantine);
        }
        long nextOffset(String partition) {
            return nextOffset.getOrDefault(partition, 0L);
        }
    }

    public static void main(String[] args) {
        List<String> payloads = List.of(
                "v1|E-01|SALE|phone|USD|1200",
                "v1|H-01|HEARTBEAT|-|-|0",
                "v1|E-02|SALE|laptop|USD|2500",
                "v1|E-03|SALE|phone|USD|300",
                "v1|X-01|SALE|phone|EUR|99",
                "v1|E-03|SALE|phone|USD|300",
                "v1|E-04|CORRECTION|phone|USD|-100",
                "v2|E-05|SALE|book|USD|500",
                "v1|E-06|SALE|book|USD|600"
        );

        Processor processor = new Processor();
        for (int offset = 0; offset < payloads.size(); offset++) {
            Decision result = processor.handle(
                    new SourceRow("sales-0", offset,
                            payloads.get(offset)));
            System.out.println(offset + ": " + result.action()
                    + " / " + result.reason());
            if (result.action() == Action.STOPPED) {
                // Unprocessed halting offset and subsequent offsets.
                break;
            }
        }

        System.out.println(
                "applied=" + processor.appliedCount());
        System.out.println(
                "skipped=" + processor.skippedCount());
        System.out.println(
                "quarantined=" + processor.quarantinedCount());
        System.out.println(
                "nextOffset=" + processor.nextOffset("sales-0"));
        System.out.println(
                "totals=" + new TreeMap<>(processor.totals()));
    }
}
```

Expected output:

```text
0: APPLIED / NONE
1: SKIPPED / CONTROL_RECORD
2: APPLIED / NONE
3: APPLIED / NONE
4: QUARANTINED / UNSUPPORTED_CURRENCY
5: SKIPPED / DUPLICATE_EVENT
6: APPLIED / NONE
7: STOPPED / UNKNOWN_SCHEMA
applied=4
skipped=2
quarantined=1
nextOffset=7
totals={USD/LAPTOP=Stats[count=1, amountCents=2500], USD/PHONE=Stats[count=3, amountCents=1400]}
```

The record at offset `8` is **not** processed because schema `v2` at offset `7` forced STOP. The cursor stays at `nextOffset=7`, not skipping the failing record. The illustrative sum of APPLIED events is `2500 + 1400 = 3900` cents; the heartbeat and redelivered E-03 are not added; the quarantined EUR event is neither auto-converted nor treated as 0 USD.

### 13.1. Why Does the Code Return a Typed Result?

`Decision(Action, Reason, note)` tells the caller both the **action** and the **reason**. This is better than `boolean success` because:

- `SKIPPED` is a valid action, not an accidental "no output".
- `QUARANTINED` requires a transaction storing evidence, not to be treated the same as `APPLIED`.
- `STOPPED` must prevent progress commits and escalate failure to the coordinator.
- Stable reason codes aid auditing, quality metrics, and alert classification.

In production, a `sealed interface` can represent results with typed payloads per variant, or `Result<T, Error>` forms; the main goal is **never burying errors inside `catch(Exception) {}`**.

### 13.2. Illustrative Limitations to Note Explicitly

1. **All data lives in RAM**, with no transactions, durable DLQ, or real broker consumer. Incrementing `nextOffset` in code **is not** a crash-safe source commit.
2. Does not support gaps in source offsets caused by source mechanics. Real Kafka can have gaps in delivered offsets due to control records, compaction, read isolation, etc.; the adapter must provide an appropriate prefix contract rather than mechanically copying contiguous-offset rules.
3. `acceptedById` lives only within the JVM. After restart, redeliveries could double-count; production must keep dedup markers in transactions/state checkpoints.
4. `quarantine` is an `ArrayList` for demonstration. In unbounded streaming, write a durable side output with quotas/retention and keep sensitive raw payloads out of logs.
5. The code caps only the **absolute quarantine count** per unit, without ratios, rolling windows, per-type quotas, or monetary-value quality gates.
6. One unit is single-threaded and handles a single source partition; multi-worker setups need locking/fencing/atomic progress and source-version-scoped identity.
7. The `|`-delimited string is just for readability; real data should use versioned serializers/schemas with escaping/handling for fields containing delimiters.
8. Negative `CORRECTION` values are accepted under the illustrative contract without **linking to a prior SALE**. Real businesses may require correction IDs, revisions, permissions, and exact retraction rules.
9. There are no transient retries in the code because sink I/O errors are not simulated; retry policies must be implemented at the I/O/transaction layer with idempotency.
10. On STOP, prior APPLY operations remain RAM state inside the same program; production must decide whether to roll back **the whole unit** or commit the completed prefix with clear evidence.

## 14. Data Invariants to Prove Correct Decisions

Suppose every source record has a **unique versioned identity**, and we examine only the committed prefix.

```text
SourceRecordsInCommittedPrefix
   = AppliedRecords
   + ContractuallySkippedRecords
   + DurablyQuarantinedRecords
```

This equality holds only if the sets **do not overlap**, every record has exactly one terminal state, and counts are based on identity rather than attempts. With replays, `recordsReadFromBroker` can exceed `sourceRecordsInCommittedPrefix`; never use read attempts as the natural denominator for quality budgets.

### Invariants to Test

- **No record is both APPLIED and QUARANTINED** within the same projection/logic version.
- **No STOPPED record is marked completed** without a post-recovery decision.
- **SKIP has a reason within the allowed catalog**, never arising from an unclassified exception.
- **Each accepted event contributes exactly once** to `SUM/COUNT` per corresponding identity/revision.
- **Quarantines are traceable back** via source partition/offset/snapshot and reason code.
- **No source is ACKed without an output/skip/quarantine marker** within the committed transaction scope.
- **Quality budgets are measured per unique record identity**, not inflated merely by broker replays.
- **FINAL reports are published only** when data quality/completeness satisfies the contract; any omissions must be explicitly represented.

For `SUM/COUNT` over valid inputs, use `Math.addExact` or appropriate numeric types to prevent silent overflow. For `COUNT(DISTINCT)`, maintain scoped dedup state; never add distinct counts across overlapping partitions.

## 15. Batch: Stop by Work Unit Without Breaking the Whole Dataset

Finite batches typically process files or data partitions:

```text
File A  -> parse -> normalize -> process -> committed result A
File B  -> parse -> BAD_FORMAT -> quarantine evidence
File C  -> unknown schema -> STOP work unit C
```

To make restarts safe:

1. Each unit has an ID, source fingerprint, and logic/contract version.
2. Mark **COMMITTED** only when outputs and error-handling state are durable.
3. If a unit requires **100% of valid records**, a single quarantine may block publishing even if other workers finished.
4. If the contract permits provisional reports, include quarantined record counts/values and the PROVISIONAL status.
5. One unit hitting STOP does not turn other units into errors, yet the global report must not declare FINAL while a required unit remains uncommitted.
6. On retry, never replay side effects of already-committed units; staging/output manifests must carry attempt IDs and verify checksums.

### 15.1. Commit Partial Batch or Roll Back Whole Batch?

Two valid approaches depending on design:

| Approach | Behavior | When Suitable? |
|---|---|---|
| **Atomic work unit** | Entire unit commits or rolls back, including quarantine | Consistency required and units are small enough to retry |
| **Committed prefix** | Commit per micro-batch/record with progress, stop at error record | Replayable sequential source where committed parts are independent |

With committed prefix, progress must point to the **contiguous completed prefix**, never the highest offset any worker touched. With multiple parallel units, persist the set of committed units/partitions rather than assuming all IDs below `maxCommittedId` succeeded.

### 15.2. Quarantine After Running a Batch

A batch computing day D's revenue has 10,000 records, 3 of which have bad currencies. If the contract permits at most two quarantines/unit, the batch must STOP at the third error; **never silently drop the third error** and publish the total. If the contract is later raised to five errors, create a new logic/contract version and re-evaluate the validity of old results.

## 16. Streaming: Poison Pills and Partition Progress

In streaming, a bad record can become a **poison pill**: the consumer re-reads the same offset, throws an error, and restarts endlessly. Correct handling depends on the contract:

- STOP the partition, alert, and wait for a new schema/mapping deployment.
- QUARANTINE the record durably, commit safe progress, and proceed to subsequent records.
- SKIP if the record is permitted to have no effect, with auditing.
- Bounded RETRY when failures are transient sink/source issues; never retry permanent parser errors endlessly.

### 16.1. Do Not Let Retry Loops Wreck the System

If a consumer restarts hundreds of times per second:

- Source and broker request rates spike.
- The DLQ may receive duplicate records without idempotency.
- Logs flood with identical stack traces.
- Backpressure/queues stall and watermarks stop advancing.
- Other partitions may be impacted if they share thread pools.

Use retry budgets, backoff/jitter, owner notifications, and a **PAUSED/BLOCKED** partition state. When classifying records, record the reason code once per source identity while counting attempts separately.

### 16.2. Watermarks and Very Late Data

A payment with a valid event time arriving after interval join state was purged by watermark/allowed lateness is not necessarily "bad schema". That is **late-data policy**:

| Situation | Appropriate Handling Path |
|---|---|
| Out-of-order event still within accepted window | Enter keyed state and emit update/retraction if permitted |
| Event too late after FINAL | Side output/quarantine for reconciliation/backfill |
| Unparseable timestamp | Quarantine/STOP per data quality |
| Watermark skewed by anomalous timestamp | STOP/investigate source and state, don't just drop late |

**Exactly-once effect** does not mean arbitrarily late events automatically enter FINAL windows. If business requires historical corrections, use a versioned backfill/upsert workflow tied to the proper source snapshot.

### 16.3. State Requiring Recovery

If a job maintains dedup state, keyed joins, and window aggregates, proper recovery must bind together:

```text
source position(s)
  + dedup state / processed event IDs
  + keyed aggregate / join state
  + watermarks and timers
  + committed quarantine/skip decisions
  + sink transaction/revision state
```

Restoring only source offsets without restoring state causes missed joins or double-counted aggregates. Restoring state while advancing offsets inconsistently creates missing or duplicated effects.

## 17. Parallel and Distributed: Who Holds Decision Authority?

When multiple workers process the same dataset, STOP/SKIP/QUARANTINE decisions must remain consistent:

- **Same contract version** and same schema/reference snapshot for a logical job.
- **Stable record identity** across partitions/workers.
- Quality budgets defined globally or clearly partitioned—never let each worker allow 2% errors totaling 20% across the cluster.
- Quarantine must enforce a **unique key** at the sink so multiple attempts do not create duplicate quarantine rows.
- A worker hitting STOP must propagate its state to the coordinator, never appearing as "task finished with 0 output".
- **Lease/fencing** if an old worker might commit after ownership moved to a new worker.
- If individual workers fail and retry, cluster-wide backpressure/rate limiting is needed to avoid storms.

### 17.1. A Small Inconsistency Can Become a Cluster-Wide Defect

Suppose product normalization uses mapping table `v7`. One worker runs `v6`, producing outputs inconsistent with other workers. Simply QUARANTINING a few records for "unmatched mapping" misses the real cause: **workers are running mismatched versions**. In this case, STOP the affected scope and pin the mapping version before publishing results.

### 17.2. Stopping Does Not Mean Dropping Other Workers' State

In distributed streaming, pausing one partition/hot key can impact the stage-wide watermark. You should:

- Preserve/checkpoint state per the engine's protocol.
- Never evict valid active state just to free RAM while a partition is stalled.
- Monitor watermark lag and backlog.
- Continue independent partitions only when the execution model and contract permit.
- Never emit final windows while valid events remain stalled on a paused partition.

## 18. Pipeline Processing Errors: Parse, Normalize, Filter, Join, and Aggregate

| Stage | Example Error | Question the Contract Must Answer |
|---|---|---|
| Parse | JSON fails schema, invalid UTF-8 | Quarantine single record or STOP due to source-wide format change? |
| Normalize | Unknown category code, missing timezone | Is an approved fallback mapping allowed, or must it quarantine? |
| Filter | Out-of-scope event, heartbeat | Is SKIP an intentional filter or an error drop? |
| Dedup | Duplicate ID, differing payload | Are revisions supported or does identity conflict force STOP? |
| Transformation | Overflow, NPE, undefined division | Never silently substitute 0/NaN into sums |
| Join | Missing reference key, duplicate mapping | Contracted outer join/default or quarantine/STOP? |
| GroupBy | Null/blank group key | Is an UNKNOWN group valid or must it quarantine? |
| Aggregate | Mixed-currency sum, long overflow | Never mix units or silently wrap |
| Window | Very late timestamp | Side output/retraction/backfill per allowed lateness |
| Sink | Timeout, unique constraint, DB unavailable | Retry/idempotency, rollback/STOP, never classify as record error |

### 18.1. Some Defaults Can Be Valid — If Declared

For example, an `UNKNOWN_CATEGORY` bucket can be an **official, approved business group** tracked separately. A record without a product code can then be **APPLIED to the UNKNOWN group** per contract without quarantining. However, if joining the product table is mandatory for tax calculation, using UNKNOWN could misstate tax liabilities—in which case STOP or QUARANTINE is required.

Never invent fallbacks in code without contract backing and tests. A "convenient default" makes reports look complete while destroying their meaning.

### 18.2. Repair Data Instead of Masking Errors

If parsing officially supports two date formats, normalizing both is valid. If you encounter an invalid date like `2026-99-88`, "fixing" it to today's date fabricates data.

When an event needs enrichment whose mapping has not arrived, QUARANTINE/defer it to await the reference table and reprocess; never emit a wrong join just to keep the pipeline moving.

## 19. Observability: Don't Just Count Exceptions

Measure separately:

| Metric | Meaning |
|---|---|
| `source_unique_records_seen` | Unique record identities observed |
| `records_applied` | Events with committed effects |
| `records_skipped_by_reason` | Intentionally skipped records and reasons |
| `records_quarantined_by_reason` | Records awaiting repair/reconciliation |
| `records_stopped_by_reason` | Errors preventing scope progress |
| `transient_retry_attempts` | Attempt count, separate from record count |
| `quality_error_rate` | Error rate against the defined denominator |
| `quarantine_open_age_p95` | How long error records sit unresolved |
| `quarantine_replay_success` | Reprocessing success rate |
| `source_offset_lag` | Progress held back by errors/STOP |
| `late_event_count` | Late events per window/time policy |
| `sink_commit_failures` | Infrastructure/transaction issues |
| `backpressure_seconds` | Duration source intake was throttled |
| `checkpoint_restore_failures` | Unrecoverable state/progress |
| `reconciliation_diff` | Discrepancy between source and final output |
| `publish_blocked_by_quality` | How often reports were blocked by thresholds |

Metrics must carry bounded-cardinality labels such as **errorCode, sourceName, schemaVersion, contractVersion**. Never attach individual `eventId`s or raw payloads as metric labels. Sensitive data belongs only in protected audit logs/stores with proper retention and access controls.

### Alerts Should Be Impact-Driven

- STOP due to UNKNOWN_SCHEMA: notify deployment/producer owners immediately.
- QUARANTINE rising from 0.01% to 4%: likely schema drift; trigger quality gate.
- DLQ unwritable: critical alert due to risk of losing evidence if acked.
- Continuous retry timeouts: inspect sink/circuit breaker/backpressure; do not raise retries endlessly.
- Stalled watermark: inspect halted partitions or hot keys/queues; never advance watermarks artificially to "clean up" lag.
- FINAL report missing a required unit: block publishing / mark incomplete.

## 20. Intentional Testing Plan

### 20.1. Decision Test Table

| Input/Failure | Expected Decision | Invariant |
|---|---|---|
| Valid heartbeat | SKIP | Adds no revenue |
| Redelivery with same eventId and canonical payload | SKIP | Not added twice |
| Missing eventId | QUARANTINE | Keeps raw/source offset, adds no revenue |
| Bad amount / parse overflow | QUARANTINE | Never substitutes 0 |
| Negative SALE violating contract | QUARANTINE | Never auto-flips to positive |
| Valid negative CORRECTION | APPLY | Contributes properly per correction rule |
| Unsupported currency | QUARANTINE or STOP per version | Never mixed into USD |
| Schema `v2` when only `v1` supported | STOP | Cursor does not advance past record |
| Same eventId with differing payload | STOP | Never masks conflict via dedup |
| Quality budget exceeded | STOP | Never commits over-budget records as processed |
| Long overflow during aggregate | STOP | Never publishes wrapped number |
| Transient DB timeout | RETRY with budget | Never labels input as bad |
| Ambiguous DB timeout after commit | Query idempotency/status | Never blindly adds delta |
| Quarantine sink unavailable | STOP | Never ACKs unquarantined record |
| Event past FINAL watermark | Side output/quarantine per policy | Never silently mutates final result |
| Restart before ACK | Replay respects effect/skip/quarantine markers | No duplicate/lost records |
| Two workers on same offset | One valid commit | Enforced via lock/fencing/unique constraint |

### 20.2. Testing Failures at Every Commit Point

Establish **ground truth** for an input dataset, then inject faults:

1. Before parsing a record.
2. After classifying but before writing output.
3. After writing quarantine staging but before committing.
4. After writing aggregates but before committing markers.
5. After transaction commit but before source ACK.
6. When an old worker returns after lease expiration.
7. When the DLQ is overloaded or locked.
8. When restarting from checkpoints containing state/windows/timers and replaying the source.

Each time, verify **committed record counts**, aggregated values, skip/quarantine markers, source progress, and source replay counts. Having an event appear in logs multiple times must never inflate `recordsApplied`.

### 20.3. Configuration Change Tests

Also test:

- Contract version upgrades from `sales-errors-v1` to `v2`, changing one reason code from QUARANTINE to STOP.
- Adding missing mappings/currencies and replaying quarantined records.
- Scaling workers up/down while events are queued.
- Error rates skewed heavily across partitions, verifying cluster-wide thresholds.
- Same event ID appearing on two partitions.
- A very hot group key with many corrections and rollbacks/retries.
- Growing buffers and source backlogs while the DLQ is congested.

A system is considered correct only if **each versioned contract** yields its expected decisions and effects; a new config having different behavior does not justify re-evaluating previously committed results without proper versioning/backfill.

## 21. Replaying Quarantined Data Without Breaking Audit Trails

Suppose an event at source partition 3/offset 120 was quarantined because `productCode` lacked a mapping. The next day, the mapping is updated.

A safe workflow:

```text
Quarantine key:
  sales-events / partition-3 / offset-120 / snapshot-v5

Old reason:
  UNKNOWN_PRODUCT_CODE, contract=sales-errors-v1

Remediation:
  mapping-v8 includes matching productCode
  replay with published logicVersion/revision

On success:
  - write business effect idempotently
  - record replay/commit evidence
  - transition quarantine status => RESOLVED
  - reconcile updated totals
```

**Do not delete the quarantine row after replay and erase evidence that the error occurred.** Keep states/traces linking the original and repaired records, including who or which process authorized replay. If business rules forbid mutating past reports, publish a revision/adjustment rather than overwriting a FINAL report.

### Watch Out for Dedup During Replay

If quarantine initially **marked the event as completely processed**, replay could be skipped by dedup. The design must distinguish:

- `QUARANTINED`: event was safely routed, yet **created no business effect**.
- `APPLIED`: event created its corresponding effect.
- `REPLAYED/RESOLVED`: quarantine was successfully processed and its idempotent effect committed.

Never share a single `processed=true` boolean for both quarantine and apply if records must later re-enter the business path. Use versioned business states and idempotency keyed by `(eventId, projectionVersion, revision)` or equivalent.

## 22. Handling an Exhausted Error Budget

Suppose a unit's contract permits at most two quarantined records:

```text
Record A: BAD_FORMAT       -> QUARANTINE #1
Record B: UNSUPPORTED_CODE -> QUARANTINE #2
Record C: MISSING_ID       -> STOP (budget exceeded)
```

What happens to A and B?

- If the unit uses an **atomic transaction for the whole unit**, A/B/C can all roll back and retry once the contract/data fix is complete.
- If the unit commits a per-record **prefix**, A/B may already be durably quarantined while progress halts before C. Retries must not duplicate A/B.
- If the system wants to keep consuming other partitions, verify whether the report can still be deemed FINAL and whether watermarks/state are affected.

**A quality gate can block publishing** even if most records processed cleanly. Never mark a job SUCCESS simply because 99.99% passed if the missing portion includes mandatory transactions.

## 23. Common Design Mistakes

1. **`catch (Exception ignored)` and continuing.** Makes both data errors and infrastructure failures vanish.
2. **Retrying every error.** A schema-invalid record does not fix itself after 1,000 reruns.
3. **Sending every error to the DLQ.** A database outage turns into millions of falsely quarantined valid records.
4. **STOPing the entire cluster on every error.** One isolated bad record causes unnecessary downtime.
5. **SKIPping without evidence.** Leaves no explanation during number reconciliation.
6. **Non-durable quarantine followed by ACK.** Crashes lose records.
7. **Omitting quality thresholds.** A broken rollout quarantines 50% of records while the report still claims "done".
8. **Using percentages without defining the denominator.** Quality metrics become incomparable.
9. **Counting retry attempts as new error records.** Replays inflate error budgets.
10. **Using the same key for business entities and event identity.** Drops valid corrections.
11. **Setting `processed=true` for both quarantine and apply.** Prevents later re-ingesting quarantined records.
12. **Unversioned contracts/schemas/mappings.** Retries produce untracked decision changes.
13. **Defaulting bad amounts to 0 or bad currencies to USD.** Corrupts reports silently.
14. **Forgetting overflow and ordered aggregation state.** Produces wrong results without I/O errors.
15. **Leaving quarantine capacity/quotas unprotected.** Full DLQs cause backlog growth or data loss.
16. **Confusing single-partition STOP with global report publish STOP.** Publishes results missing shards.
17. **Retrying without idempotency.** Causes duplicate effects on ambiguous commit timeouts.
18. **Advancing watermarks to trim state after errors.** Turns valid events into too-late drops.
19. **Logging sensitive raw payloads to metrics or consoles.** Creates security and operational risks.
20. **Testing only the happy path.** Fails to catch gaps between DLQ commits, output commits, and source ACKs.

## 24. Practice Exercises

**Exercise 1 — Error classification.** In a sales pipeline, classify heartbeats, unsupported currencies, new schemas, DB timeouts, and duplicate event IDs. Assign STOP/SKIP/QUARANTINE/RETRY with reasons based on your own written contract.

**Exercise 2 — Default values.** A `SALE` event is missing `amountCents`. Why can defaulting amount=0 corrupt metrics? When can a missing field legitimately receive a contract default?

**Exercise 3 — Durable quarantine.** The broker delivered E-7, the app sent E-7 to the DLQ asynchronously and ACKed, then crashed. Describe the data-loss scenario and how to fix it via commits/transactions/idempotency.

**Exercise 4 — Replay.** An event was quarantined due to a missing mapping, and later the mapping becomes available. Design record states and idempotency keys so replay applies the effect once while preserving audit history.

**Exercise 5 — Error budget.** A 10,000-record unit allows at most 0.2% quarantine and at most 10 records absolute. What is the maximum quarantined count if **both conditions** must hold? What happens to a record exceeding the cap?

**Exercise 6 — Small sample.** The first 10 records of a stream have 2 errors, yet after 10,000 records there are still only 2 errors. Why can checking ratios from the very first record cause premature STOPs? Propose a minimum sample size and critical-error rule.

**Exercise 7 — Java.** Modify the demo dataset to include two events with identical `eventId` but differing `amountCents`. Verify that the program STOPs, does not update totals, and does not advance past the offending offset.

**Exercise 8 — Java quality budget.** Add three records with unsupported currencies to one unit. Verify the first two are quarantined and the third triggers STOP under budget=2; explain why budgets must count **unique records** in real replay systems.

**Exercise 9 — Overflow.** A running total nears `Long.MAX_VALUE`. A new event causes `Math.addExact` to fail. Why must wraparound addition never be allowed to continue? Propose using `BigInteger`/`BigDecimal` or business bounds.

**Exercise 10 — Sink timeout.** The database committed, yet the client lost the response. Why is retrying `total=total+delta` dangerous? Design a transaction with processed markers or result-keyed upserts.

**Exercise 11 — Join.** A reference table unexpectedly has two rows sharing `productId`. Can you quarantine each order post-join, or must you STOP to fix uniqueness? Explain how to verify cardinality before emitting output.

**Exercise 12 — Window.** An event belonging to a FINAL window arrives very late. Compare permanent skip, quarantine/side output, and backfill revisions. Which business criteria determine the choice?

**Exercise 13 — Streaming poison pill.** A consumer hits a schema-invalid record at offset 200 and restarts in a loop. Design a STOP/Pause or transactional quarantine strategy to prevent an infinite loop.

**Exercise 14 — Batch.** Three files A/B/C: A is COMMITTED, B has three errors exceeding budget, C has not run. On restart, which file is skipped and when can the final report be published?

**Exercise 15 — Multi-worker.** Two workers both retry a quarantined record after a lease timeout. Design unique keys, attempt IDs, and fencing so only one quarantine entry takes effect.

**Exercise 16 — Privacy.** A DLQ stores payloads containing customer info. Propose encrypted `payloadRef`, access controls, retention, and error logging that exposes no sensitive data.

**Exercise 17 — Quality reconciliation.** A source has 10,000 identities: 9,980 APPLIED, 10 SKIPPED, and 10 QUARANTINED. If the broker redelivers 100 events producing no new effects, how should identity reconciliation and attempt metrics change?

**Exercise 18 — Partial publish.** A revenue report has 2% unprocessed records due to quarantine. When can PROVISIONAL be published, and when must publishing FINAL be STOPPED? What missing-data metadata must be displayed?

**Exercise 19 — Versioning.** A record missing category is quarantined under contract v1, yet placed into valid group UNKNOWN under contract v2. Design reprocessing and version recording so historical results remain verifiable.

**Exercise 20 — Retry budget.** An API returns 429 with `Retry-After`. 100 workers retry simultaneously. Design cluster-wide limits, jitter/backpressure, and deadline-exhaustion behavior.

**Exercise 21 — Fault injection test.** List crash points around quarantine writes, totals writes, and source progress commits. At each point, state what outcomes are permitted after recovery.

**Exercise 22 — Detailed contract.** Write policies for telemetry allowing sampling and financial transactions forbidding drops; compare actions and SLOs/metrics between the two pipelines.

### Hint for Exercise 5

If both a 0.2% ratio limit and a 10-record absolute limit apply simultaneously:

```text
10,000 × 0.2% = 20 records
Min(20, 10) = 10 records
```

Thus at most **10 quarantined records** are permitted under both limits. The 11th record must trigger STOP or block publishing within the declared scope, never silently skipped. If the ratio is evaluated over a rolling window rather than the whole batch, redefine the denominator and policy accordingly.

### Hint for Exercise 17

Identity reconciliation:

```text
9,980 + 10 + 10 = 10,000 identities
```

After 100 redeliveries, **source read attempts** increase by 100, while final APPLIED/SKIPPED/QUARANTINED identity counts **must not increase** solely due to replay. If an uncommitted marker causes a record to be reprocessed, final results must still respect the same identity and idempotency.

## 25. Key Takeaways

**Stopping, skipping, and quarantining are not three ways to arbitrarily "handle exceptions" at runtime.** They are **three contract-driven business-operational decisions** bound to schemas, versions, source IDs, data criticality, quality budgets, and commit capabilities. STOP when safety cannot be proven; SKIP only when the contract permits a record to have no effect; QUARANTINE when a record can be isolated with durable evidence for repair/replay. Transient infrastructure failures require bounded retries rather than conversion into bad data.

In **DATA_PROCESSING**, error decisions must coordinate with normalization, dedup, joins, aggregates, windows, source progress, and sinks. Never ACK sources before outputs/skips/quarantines commit per protocol; never corrupt revenue totals with guessed defaults; never publish FINAL when quality gates fail. Record stable reason codes, monitor error rates and quarantine age, test crashes/retries, and reconcile by **unique record identity**. A reliable pipeline is not one that never fails, but one that **knows when to stop, skips only what is allowed, and preserves everything worth recovering**.

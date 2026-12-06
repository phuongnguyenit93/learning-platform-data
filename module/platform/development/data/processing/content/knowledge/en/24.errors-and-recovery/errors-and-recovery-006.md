# Recording Root Cause, Data Location, and Rule Version

> **Chapter:** Errors and Recovery  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a log saying merely "processing failed" or a raw stack trace is insufficient to **locate, reproduce, and repair** a failing record.
2. Record at minimum three linked dimensions: **structured cause**, **retrievable data location**, and **the exact rule version applied**.
3. Classify parse/schema, business validation, enrichment/join, transformation, state, infrastructure, and sink errors to choose **quarantine, retry, fail-fast, or replay**.
4. Distinguish physical locations (byte offset, file line, object version) from logical locations (record ID, broker partition/offset, group key, event time, and window).
5. Build an **error envelope** that avoids exposing sensitive data while providing retry-stable IDs, provenance, and fields for reprocessing.
6. Write Java 17 code reading simple CSV data, generating error records with `stage/errorCode/field/sourceVersion/physicalLine/ruleVersion`, and reconciling valid, rejected, and aggregated rows.
7. Design DLQs/quarantine, retries, backfills, CDC, streaming, and distributed processing without losing or duplicating record effects after fixes.
8. Construct fault-injection tests, logging/metrics, investigative queries, and auditable incident workflows.

## 2. Why Must All Three Information Dimensions Be Recorded?

Suppose a pipeline reads `payments-2026-11-29.csv`, filters `PAID` transactions, and sums revenue by `customerId`. One event with amount `"NaN"` fails during numeric conversion. If it only logs:

```text
ERROR NumberFormatException: Character N is neither a decimal digit...
```

the operator is left hunting for answers:

- **Which record?** Which line, which file, which file version? If overwritten, can it still be retrieved?
- **Which stage failed?** CSV reading, amount parsing, status validation, profile join, or report writing?
- **Which rule rejected it?** `payment-validation/3.2.0` or an older version permitting another format?
- **Is it retryable?** Retrying the exact non-numeric string keeps failing, whereas an API timeout may succeed later.
- **Did it already enter SUM/COUNT?** Was it ACKed/checkpointed, quarantined, or partially sent to a sink?

A good error record answers **"what, where, by which rule, and how far did processing get?"**, instead of dumping raw Java exception text.

```mermaid
flowchart LR
    S[(Versioned source)] --> P["Reader + provenance"]
    P --> V["Parse / normalize / validate"]
    V -->|Valid| E["Enrich / filter / aggregate"]
    E --> O[(Result sink)]
    V -->|Deterministic error| R["Error envelope"]
    E -->|Contextual error| R
    R --> Q[(Quarantine / incident store)]
    Q --> D["Root cause analysis"]
    D --> F["Fix source / rule / reference"]
    F --> B["Versioned reprocessing"]
    B --> V
```

**Note:** the diagram does not imply every exception goes to quarantine and continues. Infrastructure outages, programming bugs, or inconsistent sinks may require **failing the job**, task-boundary retries, or halting publication to avoid wrong results.

## 3. Distinguishing Symptoms, Proximate Causes, and Root Causes

Three different levels of description:

| Level | Example | Purpose |
|---|---|---|
| **Symptom** | `TASK_FAILED`, HTTP 503, `NumberFormatException` | Reports what happened at runtime |
| **Proximate cause** | `amountUsd` contains `NaN`, unparseable as `BigDecimal` | Explains why a specific rule rejected the record |
| **Root cause (RCA)** | Upstream vendor changed schema without updating the contract | Used post-investigation to fix processes/systems |

**Do not assert a root cause from a single stack trace.** An error record captures the known proximate cause via standardized codes; RCA is added afterward once backed by evidence. Five thousand simultaneous parse errors may trace back to **one** schema change rather than 5,000 independent fixes.

### Stable Error Codes Beat Arbitrary Messages

```text
errorCode = INVALID_AMOUNT_FORMAT
stage     = parse
field     = amountUsd
reason    = Value cannot be parsed as a decimal number
```

`INVALID_AMOUNT_FORMAT` works reliably for dashboards, filters, retry policies, and per-version analytics. `reason` gives a brief human explanation; never parse English/Vietnamese exception text strings to drive business logic.

### Preserve the Cause Chain

During HTTP calls, a timeout may be wrapped in `CompletionException`, `ExecutionException`, or client-specific exceptions. Record **the stable error code and final classification** plus helpful metadata (HTTP status, dependency name, attempt, trace ID). Store full stack traces inside protected logging channels when needed for debugging, without copying secrets or raw responses into widely accessible error records.

## 4. Classifying Errors by Handling Strategy

| Error Group | Example | Default Reaction to Consider |
|---|---|---|
| **Parse/encoding** | Broken UTF-8, missing CSV columns, invalid ISO `eventTime` | Reject/quarantine record; if whole file/schema is broken, fail batch |
| **Schema/contract** | Missing required field, unsupported enum | Quarantine or fail per threshold/contract |
| **Business validation** | `amountUsd < 0`, blank customerId, invalid status | Reject/quarantine with rule code |
| **Reference data** | Profile not found at transaction time | Distinguish valid `NOT_FOUND` from failing lookups |
| **Transformation** | Overflow, invalid zone, data-driven divide-by-zero | Reject/fail depending on source and impact |
| **Join cardinality** | One transaction matches multiple profiles when 1-to-1 required | Never silently double amounts; check contract |
| **Transient dependency** | HTTP 429/503, DB timeout, connection reset | Budgeted retry/backoff; do not fabricate data errors |
| **State/ordering** | Old CDC revision arrives late, missing before-image | Wait, resync, or recover per protocol |
| **Resource/infrastructure** | OOM, disk full, checkpoint failure | Usually fail/recover job; do not quarantine individual payments |
| **Sink/commit** | Uncertain commit, write permission denied, partial publish | Halt publication, verify transactions/idempotency |
| **Programming bug** | Unexpected `NullPointerException`, broken merge function | Fail and investigate; never label all records "bad data" |

### There Is No "Retry Every Error" Rule

A row with `amountUsd="NaN"` does not become valid after ten retries under the same rules. Conversely, a `503` response does not prove a payment is invalid. Systems need stable **error classification** to avoid:

- **Poison-message loops:** the exact bad record reads, fails, and redelivers endlessly.
- **Retry storms:** multiple workers retrying together push failing dependencies deeper into overload.
- **False success:** substituting defaults or dropping records and publishing incomplete reports as full.

### Record-Level Errors vs. Whole-Batch Failures

A 1-million-row file with 3 rows breaking an expected rule may quarantine those rows within quality thresholds. Yet if **100% of rows** suddenly fail to parse post-deploy, schema drift is likely; fail fast or block publication until investigated. Acceptable rejection rates are **business policies**, not arbitrary "skip on error" constants.

## 5. "Data Location" Must Be Enough to Re-Open the Exact Record

Never store just `lineNumber=42`. Line 42 of which file? The file could be overwritten or re-ingested.

### For Files / Object Storage

| Field | Purpose |
|---|---|
| `sourceUri` / `objectKey` | File path or object key |
| `sourceVersion` / `generationId` | Immutable version of the object |
| `sourceSnapshotId` / `batchId` | Consistent input dataset read by the job |
| `byteOffsetStart` | Starting byte offset of the record, if reader provides it |
| `byteLength` / `byteOffsetEnd` | Extracts exact byte slice if format supports it |
| `physicalLine` | Physical line number (typically 1-based) when determinable |
| `logicalRecordIndex` | Parser record ordinal, not necessarily equal to physical line |
| `recordId` / `paymentId` | Business identity when parseable |
| `rawRecordChecksum` | Integrity check for retrieved data, **not security encryption** |

**Byte offset is not character index.** In UTF-8, Vietnamese characters span multiple bytes. Java's `String.length()` counts **UTF-16 code units**, neither byte offsets nor Unicode code points directly. Record byte positions **from a byte-oriented reader/parser at read time**, never recomputing them from string lengths after normalization.

### CSV with Embedded Newlines Inside Quotes

```csv
paymentId,description,amount
p-01,"Giao dịch có
hai dòng",10.00
```

This is **one data record** spanning two physical lines. With a proper CSV parser supporting quotes and embedded newlines, `recordIndex` diverges from `physicalLine`. `String.split(",")` or `readLine()` + split is not a general-purpose CSV parser.

Store the **record start position** reported by the parser alongside the file version. If the parser only gives logical record ordinals, label that location type accurately; never fabricate byte offsets or line numbers from parsed strings.

### Compressed / Columnar Files

For standard gzip streams, compressed byte offsets do not support random access to an uncompressed record. For Parquet/ORC, capture file version, row group, row index, or reader-supported locators. **Never assume byte offsets are universally seekable**; choose locators matching the format and re-read mechanism.

## 6. Data Locations in Brokers and Change Streams

In streaming, a record can be located by:

```text
cluster/topic/partition/offset
sourceSchemaVersion
eventId/paymentId
eventTime
processingAttempt/checkpointId
```

Illustrative example:

```json
{
  "sourceType": "kafka",
  "clusterAlias": "payments-prod",
  "topic": "payment-events",
  "partition": 7,
  "offset": 125048,
  "eventId": "e-00042"
}
```

`partition=7,offset=125048` locates the record within **a specific topic/cluster**, yet offsets are not permanent business identities. When replayed to another topic, partition/offset can change; `eventId` must remain stable for effect deduplication.

For CDC sources, also consider transaction ID, log sequence, table primary key, operation type, revision, and before/after images. For paginated APIs, locators may require endpoint, cursor/page token, and snapshot/as-of version; bare page numbers shift as upstream data mutates.

### Source Location Differs from Failure Location

A payment originating at broker partition 7 offset 125048 can fail at:

- Stage `parse_payment` on task 3.
- Stage `enrich_customer` on worker 12.
- Stage `aggregate_window` updating `(customerId,windowStart)` state.
- Stage `commit_report` on sink timeout.

Therefore record **both the source record locator** and **the failing stage/operator/attempt**. Storing only "worker 12" cannot locate the record once tasks reassign.

## 7. Rule Versions: More Dimensions Than a Single `appVersion`

An outcome can depend on:

| Component | Example | Why Store It |
|---|---|---|
| `schemaVersion` | `payment-csv/1` | Defines columns, types, encoding |
| `ruleId` | `payment.amount.scale` | Identity of the specific validation |
| `ruleVersion` | `payment-validation/3.2.0` | Which rule rejected or accepted the row |
| `pipelineBuild` / `gitCommit` | `data-processing/2026.11.29.1` | Exact executable code |
| `configVersion` / digest | `config-7a41` | Thresholds, filters, parsing options, timezone |
| `referenceSnapshotId` | `customers-snapshot-20261129` | Which data join/enrichment used |
| `windowDefinitionVersion` | `event-time-5m-utc-v2` | Origin, timezone, allowed lateness |
| `sourceSnapshotId` | `batch-payments-20261129-v3` | Which input cut was processed |

**Code version alone does not determine output.** With the exact same binary, changing currency rounding, timezone, allowed lateness, or customer profiles can shift a payment between groups or flip valid into invalid.

### An Auditable Versioning Scheme

```text
ruleId                 = payment.amount.decimal2
ruleVersion            = 3.2.0
schemaVersion          = payment-csv/1
pipelineBuild          = data-processing/2026.11.29.1
configDigest           = sha256:<digest of canonical config>
referenceSnapshotId    = customer-ref/2026-11-29T00:00Z
```

SemVer helps as human labeling, yet real reproducibility requires **immutable, retrievable artifacts**. Never alter rule behavior without bumping `ruleVersion`. If config holds secrets, **never** embed secrets in error records to prove config versions; use safe IDs/digests and controlled config stores.

### Version Must Bind to the **Processing Execution**

An event received on Nov 29 and reprocessed on Dec 1 may run newer rules. The new error record must capture **the rules actually executed**. Reproducing the original error requires retrieving the old rule/build/config/reference rather than guessing from "current version".

## 8. Error Envelope: Structure of an Error Record

Suggested error record:

```json
{
  "errorId": "err:batch-v3:row-3:INVALID_AMOUNT_FORMAT:rules-3.2.0",
  "classification": "DATA_QUALITY",
  "stage": "parse",
  "operator": "parseAmountUsd",
  "errorCode": "INVALID_AMOUNT_FORMAT",
  "field": "amountUsd",
  "safeReason": "Amount does not match valid decimal format",
  "source": {
    "type": "file",
    "sourceId": "payments-2026-11-29.csv",
    "sourceVersion": "batch-v3",
    "physicalLine": 3,
    "logicalRecordIndex": 3
  },
  "recordId": "p-003",
  "schemaVersion": "payment-csv/1",
  "ruleId": "payment.amount.decimal2",
  "ruleVersion": "payment-validation/3.2.0",
  "pipelineBuild": "data-processing/2026.11.29.1",
  "configVersion": "config-7a41",
  "firstSeenAt": "2026-11-29T10:10:00Z",
  "jobId": "payments-daily-20261129",
  "attemptId": "attempt-1",
  "retryability": "PERMANENT_UNTIL_CORRECTED",
  "disposition": "QUARANTINED",
  "traceId": "trace-example-001"
}
```

This is a **contract template**, not a mandatory schema for every system. Unknown fields must use meaningful `null`/`unknown` values—**never invent** `recordId` when parsing failed at byte 0.

### Core and Extensions

**Minimum:** `errorId`, `stage`, `errorCode`, `safeReason`, **versioned source locator**, `ruleId/ruleVersion`, `disposition`, and job context. Add dependency/status/timeout for external calls; partition/offset/checkpoint for streaming; key/revision for CDC; and worker/task/attempt for distributed jobs.

`errorId` should remain stable for **the same logical failure on the same input and rule** so retries do not create thousands of duplicate entries in investigation stores. Track **attempt count** separately: two attempts share an `errorId` while representing two execution tries.

### Do Not Use Raw Payloads as Error IDs

Payloads may carry PII, payment info, or low-entropy domains vulnerable to guessing. Hashing does not automatically anonymize low-entropy data against dictionary attacks. Key by source/position/rule within appropriate scope; if a payload fingerprint is needed, enforce strict access and security controls.

## 9. Attach Provenance at the Reader—Don't Wait for an Exception

As rows flow through parse, normalize, filter, join, and aggregate, downstream exceptions may lose visibility into:

- Which file/object version the row came from.
- Which line/byte offset produced the record.
- How the record changed type, keys, or formatting.
- Which reference version a join used.

Carry metadata alongside the payload, e.g.:

```text
RecordEnvelope<PaymentRaw>:
  payload
  origin: SourceLocator
  schemaVersion
  ingestionId
  recordId (if parseable)
  ruleContext
```

Downstream stages preserve `origin` and attach `stageName` and stage version. When recording errors, use metadata **captured by the reader**, never reconstructing paths from current filenames or re-querying overwritten files.

### At the Join Step

An output record can originate from **multiple source records**. For one-to-one joins, the error envelope should capture both:

```text
leftSource=(payment file version, row)
rightSource=(customer reference snapshot, customer key/version)
joinRuleVersion=...
```

In many-to-many joins, lineage can grow huge; store a **lineage reference/manifest** or input-set identity rather than stuffing every row into one log entry. Never leak sensitive reference tables into general error logs.

### At the Aggregation Step

When rolling one million events into one aggregate, you cannot retain one million locators in state. Instead store:

- Input snapshot + covered partition/offset ranges.
- Input/output/error counts and checksums/manifests.
- Detailed per-record errors in separate quarantine storage.
- `groupKey`, `windowStart`, `ruleVersion`, and committed partial ID.

This preserves pinpoint error isolation, range replay, and reconciliation without blowing up window/state memory.

## 10. Sample Data: Which Line Failed, Under Which Rule?

Choose a **simple** CSV contract (no headers, quotes, or embedded commas):

```text
paymentId,customerId,status,amountUsd,eventTime
```

This describes **column order of the 5 fields**, not a header row inside the input below. Each string in the Java example's `List<String>` represents exactly **one physical line** from one immutable file, 1-based.

| Line | paymentId | customerId | status | amountUsd | eventTime | Outcome |
|---:|---|---|---|---|---|---|
| 1 | `p-001` | `c-01` | PAID | 100.00 | `2026-11-29T10:01:00Z` | Valid, contributes |
| 2 | `p-002` | `c-02` | PAID | 25.00 | `2026-11-29T10:04:00Z` | Valid, contributes |
| 3 | `p-003` | `c-03` | PAID | NaN | `2026-11-29T10:05:00Z` | `INVALID_AMOUNT_FORMAT` |
| 4 | `p-004` | `c-02` | PENDING | 10.00 | `2026-11-29T10:06:00Z` | Valid but filtered |
| 5 | `p-005` | *(empty)* | PAID | 20.00 | `2026-11-29T10:07:00Z` | `REQUIRED_FIELD` |
| 6 | `p-006` | `c-01` | PAID | 5.00 | `not-a-time` | `INVALID_EVENT_TIME` |
| 7 | `p-007` | `c-01` | PAID | 15.00 | `2026-11-29T10:09:00Z` | Valid, contributes |
| 8 | `p-008` | `c-01` | PAID | -1.00 | `2026-11-29T10:08:00Z` | `NEGATIVE_AMOUNT` |
| 9 | `p-009` | `c-01` | UNKNOWN | 20.00 | `2026-11-29T10:11:00Z` | `INVALID_STATUS` |

This input has **9 lines read**, **4 valid rows** (**3 PAID contributing** and **1 PENDING filtered**), plus **5 error rows**.

Valid revenue results:

| customerId | sumUsd | count |
|---|---:|---:|
| `c-01` | 115.00 | 2 |
| `c-02` | 25.00 | 1 |

**Reconciliation invariants:** `9 = 4 + 5`; `4 = 3 + 1`; total `groupCount = 3`; total amount `115 + 25 = 140.00 USD`.

## 11. Complete Java 17: Emitting Errors with Location and Rule Version

This program uses only Java SE 17, `BigDecimal`, `Instant`, Collections, and `Map.merge`. Its goal is **preserving source location identity and stable error codes** even when fields fail parsing.

**Disclosed limitations:** sample rows are simple CSV without quoted fields/embedded newlines. Production needs a real CSV parser providing provenance and byte offsets if required. The program writes no sensitive data, performs no network I/O, does no automatic broker ACKs, and does no checkpointing.

Save as `ErrorProvenanceExample.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class ErrorProvenanceExample {
    private static final String SOURCE_ID =
        "payments-2026-11-29.csv";
    private static final String SOURCE_VERSION = "batch-v3";
    private static final String SCHEMA_VERSION = "payment-csv/1";
    private static final String RULE_VERSION =
        "payment-validation/3.2.0";

    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record ErrorRecord(
        String errorId,
        String sourceId,
        String sourceVersion,
        long physicalLine,
        String schemaVersion,
        String stage,
        String field,
        String errorCode,
        String ruleVersion,
        String safeReason
    ) {}

    static final class DataProblem extends Exception {
        final String stage;
        final String field;
        final String code;

        DataProblem(
                String stage, String field,
                String code, String safeMessage) {
            super(safeMessage);
            this.stage = stage;
            this.field = field;
            this.code = code;
        }
    }

    static String required(String value, String field)
            throws DataProblem {
        if (value == null || value.isBlank()) {
            throw new DataProblem(
                "validate", field, "REQUIRED_FIELD",
                "Required field is missing");
        }
        return value.strip();
    }

    static Payment parseRow(String raw) throws DataProblem {
        String[] columns = raw.split(",", -1);
        if (columns.length != 5) {
            throw new DataProblem(
                "parse", "record", "CSV_COLUMN_COUNT",
                "Requires exactly 5 data columns");
        }

        String paymentId = required(columns[0], "paymentId");
        String customerId = required(columns[1], "customerId");

        Status status;
        try {
            status = Status.valueOf(columns[2]);
        } catch (IllegalArgumentException ex) {
            throw new DataProblem(
                "parse", "status", "INVALID_STATUS",
                "Status must be PAID or PENDING");
        }

        BigDecimal amount;
        try {
            amount = new BigDecimal(columns[3]);
        } catch (NumberFormatException ex) {
            throw new DataProblem(
                "parse", "amountUsd", "INVALID_AMOUNT_FORMAT",
                "Cannot parse amountUsd as decimal");
        }
        if (amount.scale() != 2) {
            throw new DataProblem(
                "validate", "amountUsd", "INVALID_AMOUNT_SCALE",
                "Amount must have exactly two decimal places");
        }
        if (amount.signum() < 0) {
            throw new DataProblem(
                "validate", "amountUsd", "NEGATIVE_AMOUNT",
                "Amount must be non-negative");
        }

        Instant eventTime;
        try {
            eventTime = Instant.parse(columns[4]);
        } catch (DateTimeParseException ex) {
            throw new DataProblem(
                "parse", "eventTime", "INVALID_EVENT_TIME",
                "Event time must follow valid ISO-8601 format");
        }
        return new Payment(
            paymentId, customerId, status, amount, eventTime);
    }

    static ErrorRecord toError(
            long physicalLine, DataProblem problem) {
        String errorId =
            SOURCE_ID + ":" + SOURCE_VERSION + ":line-" + physicalLine
            + ":" + problem.code + ":" + RULE_VERSION;

        return new ErrorRecord(
            errorId, SOURCE_ID, SOURCE_VERSION, physicalLine,
            SCHEMA_VERSION, problem.stage, problem.field,
            problem.code, RULE_VERSION, problem.getMessage());
    }

    public static void main(String[] args) {
        List<String> rows = List.of(
            "p-001,c-01,PAID,100.00,2026-11-29T10:01:00Z",
            "p-002,c-02,PAID,25.00,2026-11-29T10:04:00Z",
            "p-003,c-03,PAID,NaN,2026-11-29T10:05:00Z",
            "p-004,c-02,PENDING,10.00,2026-11-29T10:06:00Z",
            "p-005,,PAID,20.00,2026-11-29T10:07:00Z",
            "p-006,c-01,PAID,5.00,not-a-time",
            "p-007,c-01,PAID,15.00,2026-11-29T10:09:00Z",
            "p-008,c-01,PAID,-1.00,2026-11-29T10:08:00Z",
            "p-009,c-01,UNKNOWN,20.00,2026-11-29T10:11:00Z"
        );

        Map<String, Stats> byCustomer = new HashMap<>();
        List<ErrorRecord> errors = new ArrayList<>();
        long valid = 0;
        long filtered = 0;
        long paid = 0;

        for (int i = 0; i < rows.size(); i++) {
            try {
                Payment p = parseRow(rows.get(i));
                valid++;
                if (p.status() != Status.PAID) {
                    filtered++;
                    continue;
                }
                paid++;
                byCustomer.merge(
                    p.customerId(),
                    new Stats(p.amountUsd(), 1L),
                    Stats::plus
                );
            } catch (DataProblem problem) {
                errors.add(toError(i + 1L, problem));
            }
        }

        long grouped = byCustomer.values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal total = byCustomer.values().stream()
            .map(Stats::sum)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);

        if (rows.size() != valid + errors.size()
                || valid != paid + filtered
                || grouped != paid
                || rows.size() != 9 || valid != 4
                || filtered != 1 || paid != 3
                || errors.size() != 5
                || total.compareTo(new BigDecimal("140.00")) != 0
                || !new Stats(new BigDecimal("115.00"), 2)
                    .equals(byCustomer.get("c-01"))
                || !new Stats(new BigDecimal("25.00"), 1)
                    .equals(byCustomer.get("c-02"))) {
            throw new AssertionError("RECONCILIATION_FAILED");
        }

        System.out.println(
            "Read=" + rows.size()
            + " Valid=" + valid
            + " Rejected=" + errors.size()
            + " Paid=" + paid
            + " Filtered=" + filtered);
        new TreeMap<>(byCustomer).forEach((customer, stats) ->
            System.out.println(customer
                + " sum=" + stats.sum().toPlainString()
                + " count=" + stats.count()));
        for (ErrorRecord error : errors) {
            System.out.println("Error line=" + error.physicalLine()
                + " code=" + error.errorCode()
                + " rule=" + error.ruleVersion());
        }
        System.out.println("Reconciled=true");
    }
}
```

Expected output:

```text
Read=9 Valid=4 Rejected=5 Paid=3 Filtered=1
c-01 sum=115.00 count=2
c-02 sum=25.00 count=1
Error line=3 code=INVALID_AMOUNT_FORMAT rule=payment-validation/3.2.0
Error line=5 code=REQUIRED_FIELD rule=payment-validation/3.2.0
Error line=6 code=INVALID_EVENT_TIME rule=payment-validation/3.2.0
Error line=8 code=NEGATIVE_AMOUNT rule=payment-validation/3.2.0
Error line=9 code=INVALID_STATUS rule=payment-validation/3.2.0
Reconciled=true
```

## 12. Interpreting the Example and Its Limitations

1. `split(",", -1)` preserves trailing empty strings, catching empty `customerId` on line 5; default `split(",")` strips trailing empties and alters column counts.
2. `DataProblem` stores `stage,field,code` explicitly, **never** forcing downstream consumers to parse exception messages.
3. `physicalLine=i+1` holds **only in this example** because each element of `rows` is one physical line. With real quoted multiline CSV, obtain positions from the parser.
4. `SOURCE_VERSION=batch-v3` and `RULE_VERSION=payment-validation/3.2.0` are static constants for the sample job. Pipelines ingesting multiple source versions must carry provenance **per record**.
5. `PENDING` rows still undergo full parsing/validation without entering `SUM/COUNT`; that is this example's contract, not a universal rule.
6. The program **catches only `DataProblem`**—anticipated data errors. `NullPointerException` or unexpected system/code bugs are never silently routed to quarantine.
7. `ErrorRecord` excludes raw `NaN`, raw rows, customer PII, or stack traces. Raw data for repair comes from controlled versioned sources/quarantine stores.
8. `errorId` stays stable for the same file-version, line, code, and rule. This models **one chosen error per record**; if storing multiple errors per row, add `ruleId/field/errorOrdinal` to avoid collisions.
9. `BigDecimal` and `Math.addExact` enforce exact monetary math and overflow checks; `Stream` reconciles counts/amounts across valid rows.
10. The example **does not publish to a DLQ, ACK a broker, retry, or use transactions**. Real deployments must wire those decisions to recovery policies.

### Why Not Catch `Exception` for Every Record?

```java
// DO NOT DO THIS: masks programming bugs and infrastructure failures.
try {
    process(row);
} catch (Exception ex) {
    errors.add(new ErrorRecord(/* map every failure to "bad row" */));
}
```

A bug-induced `RuntimeException` can hit every record and get "quarantined" as bad data, losing a whole day's data while the pipeline reports green. Separate **known data errors** from **unexpected system errors**; error handling must never turn systemic failure into fake success.

## 13. Quarantine, DLQ, and Error-Record States

**Quarantine** is a controlled storage area holding references or protected copies of records ineligible to proceed; a **dead-letter queue (DLQ)** is a specific mechanism routing failed messages to a dedicated stream/queue. Both require an **operational, security, and recovery workflow**, not just a folder or topic named "errors".

A state machine might look like:

```mermaid
flowchart TD
    N["RECEIVED"] --> V{"Parse / validate"}
    V -->|Pass| P["PROCESSING"]
    V -->|Known data error| Q["QUARANTINED"]
    P -->|Transient dependency error| R["RETRY_PENDING"]
    R -->|Backoff elapsed, budget left| P
    R -->|Budget exhausted| E["FAILED / ESCALATED"]
    P -->|Effect committed| S["COMPLETED"]
    Q -->|Data/rule fixed and approved| B["READY_TO_REPROCESS"]
    B --> T["REPROCESSING"]
    T -->|Pass + valid new commit| C["RESOLVED"]
    T -->|Still failing| Q
```

### Four Situations Never to Conflate

| State | Meaning | Considered "Successfully Processed"? |
|---|---|---|
| `COMPLETED` | Required output committed per contract | Yes |
| `QUARANTINED` | Error recorded and record retained/locatable | **Only if** policy permits omitting from report and omission is disclosed |
| `RETRY_PENDING` | Awaiting retry after transient failure | No |
| `FAILED/ESCALATED` | Requires intervention or halting pipeline | No |

For a full revenue report, **putting a broken payment in the DLQ does not turn it into "counted revenue"**. Alert, block publication, or publish a partial report with explicit scope disclosure per business rules.

### Quarantine Handoff Protocol

A sound flow:

1. Determine error code and source locator while the record is still in reader context.
2. Durably persist the error envelope and **protected raw input/reference** sufficient for repair or replay.
3. Confirm quarantine persistence succeeded (or transaction/send acknowledged per protocol).
4. ACK the source only after ownership safely transferred and policy allows.
5. Monitor waiting counts, age, and resolution; never let the DLQ become a "data graveyard".

If writing to the DLQ fails yet the source is ACKed, **error records are lost**. If DLQ send succeeds yet source ACK fails, the message may redeliver to the DLQ; handle via stable `errorId` or duplicate suppression.

### One Failure Can Be Observed Multiple Times

With `errorId` fixed by `sourceVersion, recordPosition, errorCode, ruleVersion`, retries can update the same error row and increment `observedAttempts`. However, when a new rule triggers a **different error**, distinguish the new reprocessing failure from the old error record to preserve audit history.

## 14. Retry Transient Errors, Never Infinitely Retry Bad Data

A retry policy considers **error class**, **operation**, **idempotency**, and **deadlines**.

| Situation | Retry same payload/rule? | Suggested Handling |
|---|---|---|
| `INVALID_AMOUNT_FORMAT` | Futile | Quarantine and request source/schema/rule fix |
| `REQUIRED_FIELD` | Futile | Reject/quarantine; never generate random IDs |
| `CUSTOMER_NOT_FOUND` in valid snapshot | Usually no, unless reference updates intentionally | Quarantine or await reference per contract |
| HTTP `429` | Possible | Respect `Retry-After` and rate limits |
| HTTP `503` / network timeout | Possible | Exponential backoff + jitter + budget |
| Database deadlock / serialization failure | Possible | Retry whole transaction if operation is safe |
| Worker crash | Replay from checkpoint | Preserve idempotent sink and source position |
| `NullPointerException` from bug | Do not retry blindly | Fail job, investigate/fix build |
| Lost commit response | Unknown if committed | Query status/idempotency key; never blindly add delta |

### Per-Attempt Timeout Differs from Overall Deadline

`connectTimeout=2s`, `readTimeout=5s`, and `retry=5` do not cap total job latency at 5 seconds. An **overall deadline** must cover requests, backoff, scheduling, queuing, and remaining budget.

Illustrative exponential backoff:

\[
d_n=\min(d_{\max},d_0 2^n),
\qquad
\mathrm{sleep}_n\sim U(0,d_n)
\]

where `U` selects uniformly within the bounded range (*full jitter*). Enforce `maxAttempts`, retry budgets, and dependency hints; **every retry is still a request that must pass through rate limiters**.

### Choosing Retry Scope

- **Record retry** when failure affects one record whose state is independent.
- **Task/chunk retry** on file read, checkpoint, or worker failures; use stable `chunkId` and deduplicated partial commits.
- **Whole-job retry** when consistent output cannot be assembled from partials; control report versions.
- **Manual reprocess** when data/rules need fixes; record cause and appropriate ticket/approval.

Do not escalate a single-record retry into a whole-job retry if doing so multiplies dependency HTTP traffic by thousands unnecessarily.

## 15. Reproducing Old Errors Differs from Reprocessing Under New Rules

The same record can be run with three distinct goals:

| Mode | Input | Rules/Config/Reference | Goal |
|---|---|---|---|
| **Reproduce** | Exact old source version | Exact versions that caused failure | Prove error and root cause |
| **Repair/reprocess** | Repaired input or approved overlay | Selected rule version for the fix | Produce new valid output |
| **Rebuild/backfill** | Pinned source snapshot | One consistent new version set for whole period | Recompute results / report version |

### What Must Reproduction Preserve?

An ideal reproduction manifest captures:

```text
sourceSnapshotId=payments-20261129-v3
sourceId=payments-2026-11-29.csv
sourceObjectGeneration=object-version-123
position=physicalLine:3
schemaVersion=payment-csv/1
ruleId=payment.amount.decimal2
ruleVersion=payment-validation/3.2.0
pipelineBuild=data-processing/2026.11.29.1
configVersion=config-7a41
referenceSnapshot=customers-snapshot-20261129
timezone=UTC
```

Rerunning with rule 3.3.0 allowing another format and seeing the record **succeed** proves behavior changed—**not** that the old log was wrong.

### Reprocessing Requires New Version Identity

Suppose line 3 is fixed by the vendor from `amountUsd="NaN"` to `amountUsd="30.00"`. If the source file is overwritten while still called `batch-v3`, the system loses the ability to verify which version was processed.

A safe approach:

```text
sourceVersion=batch-v3  → original, failed
sourceVersion=batch-v4  → corrected value, with provenance
reportVersion=report-v2 → rebuild or correction per contract
```

The old error record transitions to `RESOLVED` referencing `reprocessJobId`, without deleting error history or rewriting its source locator to the new version as if the failure never occurred.

### Avoid "Mixing Versions" Within One Report

If half of the partitions ran `rule-v1` and half ran `rule-v2`, totals cannot reconcile under a single consistent policy. On backfill, pin rule/build/config/reference for **the entire reportVersion**, or explicitly document segmentation in an accepted migration protocol.

## 16. Structured Error Store: SQL Example

For batches or incident management services, persist error envelopes in a dedicated table. PostgreSQL example:

```sql
CREATE TABLE processing_errors (
    error_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_version TEXT NOT NULL,
    source_locator JSONB NOT NULL,
    stage TEXT NOT NULL,
    field_name TEXT,
    error_code TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    schema_version TEXT,
    safe_reason TEXT NOT NULL,
    disposition TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    observed_attempts BIGINT NOT NULL DEFAULT 1,
    resolved_by_job_id TEXT
);

CREATE INDEX errors_by_source_position
ON processing_errors (
    source_id, source_version, error_code
);

CREATE INDEX errors_by_job_rule
ON processing_errors (
    job_id, rule_version, stage
);
```

When retrying the same failure, update `last_seen_at` and `observed_attempts` **without creating a second business effect**:

```sql
INSERT INTO processing_errors (
    error_id, job_id, source_id, source_version,
    source_locator, stage, field_name, error_code,
    rule_version, schema_version, safe_reason, disposition
)
VALUES (
    :error_id, :job_id, :source_id, :source_version,
    :source_locator, :stage, :field_name, :error_code,
    :rule_version, :schema_version, :safe_reason, :disposition
)
ON CONFLICT (error_id)
DO UPDATE SET
    last_seen_at = now(),
    observed_attempts =
        processing_errors.observed_attempts + 1;
```

This is an **illustrative template**: `:parameter` placeholders must bind via prepared statements; `observed_attempts` counts **persisted error writes**, not necessarily every handler attempt. Under concurrent retries and uncertain transactions, add an observation ID or idempotent update if attempt counts themselves must be exact.

### Designing Investigative Queries

Query errors by rule within a job:

```sql
SELECT
    rule_version,
    stage,
    error_code,
    COUNT(*) AS distinct_error_records,
    SUM(observed_attempts) AS observed_error_writes
FROM processing_errors
WHERE job_id = :job_id
GROUP BY rule_version, stage, error_code
ORDER BY distinct_error_records DESC;
```

**Never infer lost record counts solely from row counts in the error store**: one record might emit multiple errors under different rules, one error might retry multiple times, or old errors may have expired per retention.

## 17. Batch: Record Errors in Parallel Without Losing Source Context

In large batches, multiple workers process different chunks:

```mermaid
flowchart LR
    S[(Immutable input snapshot)] --> C["Split chunk/range"]
    C --> W1["Worker A"]
    C --> W2["Worker B"]
    W1 --> P["Partial SUM/COUNT + error manifest"]
    W2 --> P
    P --> V["Reconcile every chunk"]
    V --> ST[(Versioned staging)]
    ST --> PUB["Publish per quality policy"]
```

Each partial should carry:

```text
jobId
sourceSnapshotId
chunkId / partitionId / exact input range
attemptId / routingEpoch
ruleVersion / schemaVersion / configVersion
recordsRead / recordsValid / recordsRejected / recordsFiltered
partialStatsByGroup
errorManifestId / checksum
```

### Pre-Publish Reconciliation

If every input row belongs to exactly one chunk:

\[
\mathrm{recordsRead}
=\sum_{\mathrm{chunks}}\mathrm{chunkRecordsRead}.
\]

With deterministic record-level policies where each record is classified once:

\[
\mathrm{recordsRead}
=\mathrm{recordsValid}+\mathrm{recordsRejected}.
\]

Next:

\[
\mathrm{recordsValid}
=\mathrm{recordsPaid}+\mathrm{recordsFilteredOther},
\]

\[
\sum_{\mathrm{groups}}\mathrm{groupCount}
=\mathrm{recordsPaid}.
\]

These equations **depend on the contract**: deduplication, one-to-many joins, corrections, or non-payment events require additional accounting layers.

### Worker Retries Must Not Duplicate Manifests

`chunkId=C-07` executes attempts A, B, and C after failures. The coordinator must accept **one** valid partial per chunk along with its matching error manifest—never summing `recordsRejected` or `SUM` three times just because three attempts wrote staging.

A safe model stages by `(jobId,chunkId,attemptId)`, **atomically selects one winner**, and then publishes the final manifest. If an error surfaces after publication, a new job produces a distinct report version or follows a strict overwrite protocol rather than unconditionally adding onto published numbers.

### Quality Thresholds Can Block Publication

Suppose a 100,000-payment batch has 5,000 error rows (5%). Even if the other 95,000 finished computing, the report is not automatically "complete"; a `qualityPolicyVersion` must define:

- Maximum overall and per-error-code rejection thresholds.
- Error codes that **force failure** even on a single occurrence.
- Whether partial numbers may publish and with which completeness flag.
- Deadlines for corrections, approval authority, and version re-issuance.

**Low error rates can still have huge impact:** a single high-value payment with a malformed amount can materially skew monetary totals despite a tiny record-error percentage.

## 18. Streaming: Offsets, ACKs, Checkpoints, and Data Errors

A streaming consumer typically maintains at least three states:

1. **Source position:** topic/partition/offset, or stream checkpoint.
2. **Processing state:** keyed state, window state, cache/dedup/retry metadata.
3. **Sink state:** outputs/error records actually committed.

If an error record goes to the DLQ and the source offset is ACKed before the DLQ commits durably, a crash **loses retrievability** of that record. If the sink commits while the source remains un-ACKed, redelivery requires idempotency.

```text
Source offset 125048
   ↓
Parse invalid
   ↓
Write error envelope + locatable source
   ↓
Wait for durable DLQ/quarantine commit
   ↓
ACK/checkpoint offset per policy
```

**Never confuse broker position with event identity:** different offsets can carry the same `eventId` via replays or duplicate producers; conversely, the same event routed to another topic gets a new offset. Effect dedup must use business-appropriate keys.

### Poison Events on a Partition

If a schema-invalid event repeatedly crashes the consumer, the partition stalls. A policy may:

- Halt and alert if every event is strictly required to pass.
- Route the bad event to a durably verified DLQ and advance the offset.
- Pause the partition for investigation when systemic schema drift is suspected.

Never auto-skip an event without provenance/error locators; never retry permanently invalid payloads endlessly under unchanged rules.

### Async Enrichment

An event at source offset A may finish enrichment after offset B. A's error envelope must preserve **its original source locator** and event time, never taking the position of whichever callback completed nearby. If per-key ordering is required, enforce sequence/version at the state layer rather than trusting async completion order.

## 19. Event Time and Windows: Timestamp Errors Are Routing Errors

In 5-minute event-time tumbling windows:

```text
10:00:00 <= eventTime < 10:05:00 → window [10:00,10:05)
10:05:00 <= eventTime < 10:10:00 → window [10:05,10:10)
```

If `eventTime="not-a-time"`, the pipeline **cannot know which business window** owns the event. Never substitute `Instant.now()` just to "keep it moving" unless backed by an explicit published fallback contract; otherwise revenue shifts to the wrong day/window.

### Event-Time Errors vs. Late Events Are Distinct

| Situation | Nature | What to Record? |
|---|---|---|
| Unparseable timestamp | Invalid data/schema | `INVALID_EVENT_TIME`, original location, `ruleVersion` |
| Valid timestamp trailing watermark/policy | Late event | `EVENT_TOO_LATE` or dedicated disposition, window and watermark context |
| Valid timestamp past future-skew limit | Violates business-time rule | `EVENT_TIME_OUT_OF_RANGE`, clock policy/version |
| Lookup finishes after window end | Dependent processing delay | Original `eventTime` + elapsed/enrichment stage and late policy |
| Window state purged by TTL | Recovery/state lifecycle | `WINDOW_STATE_EXPIRED` and window/cleanup version |

For example, a payment has `eventTime=10:04` while enrichment completes at 10:08; it still belongs to `[10:00,10:05)`. If that window already emitted, apply late-update/retraction, side output, or backfill policies. Watermarks **never** deduplicate events or turn invalid timestamps into valid ones.

### Include Window Versions in Provenance

An error envelope may attach:

```text
windowDefinition=event-time-5m-utc-v2
windowStart=2026-11-29T10:00:00Z
windowEnd=2026-11-29T10:05:00Z
watermarkAtDecision=2026-11-29T10:07:00Z
allowedLateness=2m
latePolicyVersion=late-events/1
```

These values must capture **observed/stored context at decision time**, never recomputed from the current watermark a week later to justify an old failure.

## 20. CDC, Data Repairs, and Error Record Responsibility

In CDC streams, a payment can span multiple revisions:

```text
p-01 rev=1: c-01, PAID, 100.00
p-01 rev=2: c-01, PAID, 120.00
p-01 rev=3: c-02, PAID, 120.00
```

If revision 2 has a malformed payload, you cannot simply **drop rev 2 and apply rev 3** unless the CDC contract guarantees rev 3 carries a **complete after-image** sufficient to establish current state independently. With partial updates, missing a revision corrupts state.

### Which Fields Should Be Recorded?

- `sourceTable`, primary key/`paymentId`, and `operation` (INSERT/UPDATE/DELETE).
- `changeId`, transaction/log position, and sequence/revision.
- `beforeImageRef/afterImageRef` with proper access controls.
- `currentAppliedRevision` in state if known.
- `ruleVersion` that rejected it.
- `disposition`: wait for gap, quarantine, resnapshot, or fail partition.

### When Amounts or Customers Change

If rev 1 was already applied to reports and rev 2 changes the amount, proper recovery may perform:

```text
retract(c-01, amount=100, count=1)
add(c-01, amount=120, count=1)
```

If rev 3 reassigns the customer:

```text
retract(c-01, amount=120, count=1)
add(c-02, amount=120, count=1)
```

**Never** sum all revisions like three separate payments. Preserve identity/version sufficient to retract old contributions even when the first event ran days earlier.

## 21. Join and Distributed Processing Errors Need Richer Lineage

An error need not belong to a single source row. Examples:

- `JOIN_CARDINALITY_VIOLATION`: one payment matched two profiles while contract mandates one.
- `REFERENCE_VERSION_MISSING`: no customer snapshot found matching event time.
- `PARTIAL_MERGE_CONFLICT`: same `chunkId` produced differing checksums across two attempts.
- `SHUFFLE_PARTITION_CORRUPT`: worker-to-worker shuffle failed checksum verification.
- `SINK_COMMIT_UNCERTAIN`: unclear whether the report was written.

Error context here can include:

```text
jobId / stageId / taskId / attemptId
sourceSnapshotId / inputPartitions / inputRanges
sourcePrimaryLocator / referenceSnapshotId / referenceKey
joinRuleVersion / groupKey / windowStart
partialId / partialChecksum / routingEpoch
sinkTransactionId / reportVersion / commitStatus
```

### On Join Cardinality

If payment `p-01` from file version V line 17 matches two customer profiles in snapshot R, investigation requires **both p-01's locator and reference version R**. Logging only `customerId=c-01` is insufficient once the reference mutates later.

If a join produces 100,000 rows, you cannot embed full lineage inside a log string. Reference input-range identities, reference snapshots, checksums, or a separate lineage table.

### On Partial Aggregation

A worker may retry a chunk after crashing. If `INVALID_AMOUNT_FORMAT` appears in the error manifests of **both attempt A and B**, the coordinator must not count two bad data records. Accept one valid attempt per chunk and reconcile:

```text
Input chunk C-07:
  1 logical record INVALID_AMOUNT_FORMAT

Attempt A:
  errors=1, failed before final commit
Attempt B:
  errors=1, committed manifest

Final accepted error count for C-07 = 1
```

The failure was **observed twice**, yet only **one source record** violated the contract. Track attempt/error-write counts separately from distinct rejected source records.

## 22. Data Security in Logs, DLQs, and Error Stores

Detailed error records must still respect **data minimization**:

- Never log raw payment lines containing PANs, emails, phone numbers, addresses, access tokens, or sensitive PII.
- Never print HTTP `Authorization` headers, cookies, connection strings with passwords, or full customer responses.
- Separate access permissions for `quarantineRawRef` from general error summary dashboards.
- When retaining originals for repair, encrypt per organizational standards with strict retention and access audits.
- Never assume SHA-256 of low-cardinality fields (e.g., phone numbers or ZIP codes) is anonymous; dictionary attacks can reverse them.
- Avoid putting `recordId` or `customerId` into common **metric labels**: explodes cardinality and leaks data.
- Keep stack traces/exception causes only in protected channels with secret scrubbing and bounded retention.

### Example Redacted Structured Log

```json
{
  "level": "WARN",
  "jobId": "payments-daily-20261129",
  "errorId": "err:batch-v3:row-3:INVALID_AMOUNT_FORMAT:rules-3.2.0",
  "stage": "parse",
  "errorCode": "INVALID_AMOUNT_FORMAT",
  "field": "amountUsd",
  "sourceId": "payments-2026-11-29.csv",
  "sourceVersion": "batch-v3",
  "physicalLine": 3,
  "ruleVersion": "payment-validation/3.2.0",
  "disposition": "QUARANTINED"
}
```

This log enables investigative routing **without** broadcasting the raw row. If filenames/source IDs themselves are sensitive, use controlled aliases/IDs. Accessing original raw data goes through a separate permissioned store.

## 23. Metrics and Alerts: Count Causes, Not Just Exceptions

| Metric | Meaning |
|---|---|
| `recordsRead` | Logical records read |
| `recordsValidated` | Records passing parse and validation |
| `recordsRejectedDistinct` | Distinct source error records acknowledged in this job version |
| `errorsObservedAttempts` | Handler error observations/writes, including retries |
| `errorCountByCode` | Error code distribution; tag with stage/ruleVersion |
| `errorRateBySourceVersion` | Detects schema drift on a source snapshot |
| `quarantineBacklog` / `quarantineOldestAge` | Unrepaired backlog lingering in quarantine |
| `retryAttemptsByDependency` | Whether retries are amplifying load |
| `DLQPublishFailure` | Risk of losing error records during handoff |
| `reprocessSuccessRate` | Ratio of repaired records re-applied cleanly |
| `ruleVersionMismatch` | Whether workers run differing rules/configs |
| `sourceLocatorMissing` | Failures lacking enough location info to replay |
| `recordCoverageMismatch` | Read/valid/rejected/group counts disagree |
| `sinkCommitUncertain` | Unable to confirm whether sink effect committed |

**Keep metric labels low-cardinality:** `errorCode`, `stage`, `ruleVersion`, `sourceType`, and controlled job groups. High-cardinality `eventId`/`sourceUri` values belong in queryable logs/traces/error stores, never time-series labels.

### Alert on Error Patterns, Not Just Total Error Counts

- **Schema error spike** post-deploy: compare `INVALID_STATUS` or `CSV_COLUMN_COUNT` across `pipelineBuild` and `sourceVersion`.
- **Reference error surge** when a customer snapshot is incomplete: track `REFERENCE_NOT_FOUND` by reference version.
- **Retry/timeout spike** with flat data-quality errors: suspect dependency or queue issues rather than repairing raw payments.
- **Stale DLQ backlog**: saving without repairing is insufficient.
- **Output published with low completeness**: a business-correctness failure typically more severe than throughput dips.

### Preserve Evidence for RCA

Link incidents to `errorCode`, failing source subset, deploy timestamps, rule/config/reference snapshots, metrics, traces, and reprocess actions. RCA may confirm later; never edit historical error records to erase old rule-version trails.

## 24. Error Recording and Recovery Test Matrix

| Case | Input/Behavior | Expected Outcome |
|---|---|---|
| Zero rows | Empty batch | 0 errors, 0 groups, no fake locators |
| CSV missing column | Only 4 fields | `CSV_COLUMN_COUNT` with exact source version/line |
| CSV blank column | `customerId=""` | `REQUIRED_FIELD`, position preserved |
| Unparseable amount | `NaN` | `INVALID_AMOUNT_FORMAT`, excluded from SUM |
| Negative amount | `-1.00` | `NEGATIVE_AMOUNT` naming field `amountUsd` |
| Bad timestamp | `not-a-time` | `INVALID_EVENT_TIME`, never substitutes `Instant.now()` |
| Invalid status | `UNKNOWN` | `INVALID_STATUS`, never silently defaults to PENDING |
| Valid PENDING record | Matches schema, non-PAID | Valid then filtered; no error logged |
| Quoted multiline CSV | One record spanning 2 physical lines | Reader preserves logical record index and start physical line |
| Multibyte UTF-8 | Values with Vietnamese characters | Byte offset never derived from `String.length()` |
| Overwritten file | Same path, new object version | Error locator still retrieves exact version read |
| Gzip compressed | Record mid-compressed stream | Locator matches parser capabilities, no fabricated random-access offset |
| Message broker retry | Same topic/partition/offset redelivered | Stable `errorId`, attempt count tracked separately |
| Retry generates new offset | Same `eventId` in another topic | Recognized by business identity, not offset alone |
| Same rule, changed config | Different threshold | Different config/version in error context |
| New rule permits old value | Reprocess on new version | Writes new result linking old error, keeps history |
| Repaired source record | Incremented source version | New locator/version, new report with provenance |
| HTTP 503 | Transient dependency failure | Retry within budget, never quarantined as `INVALID_AMOUNT` |
| Repeated poison message | Permanent data error | Quarantine/stop per policy, no infinite retry |
| DLQ write failure | Error record not yet durable | Do not ACK source as safely handled |
| DB commit response lost | Uncertain write status | Retry with same idempotency key / query status |
| Two tasks on same chunk | Speculation/retry | One manifest/error count recognized per chunk |
| Bad join profile version | Payment matches multiple references | Record both input and reference locators, never double money |
| Valid yet late eventTime | Arrives past watermark | Apply late policy; never tag `INVALID_EVENT_TIME` |
| Out-of-order CDC revision | rev 3 arrives before rev 2 | Never overwrite newer state with stale revision |
| Crash after quarantine before ACK | Source replays | No duplicate logical error records or lost records |
| Batch 100% parse error | Schema drift | Fail/alert per quality policy, no fake success publish |
| Sensitive field in raw row | API error includes token | Log safe reason, no token leak |
| Missing source version | Filename only | Detect `LOCATOR_INCOMPLETE`, never claim reliable replay |

### Deterministic Testing

To test error envelopes, use a small fixture like Section 10 with fixed `SOURCE_VERSION` and `RULE_VERSION`. Assert **errorCode, stage, field, line**, and error counts rather than millisecond wall-clock timestamps. For clock-derived timestamps/IDs, inject fake clocks in unit tests.

### Reproducibility Tests

```text
originalError = run(sourceVersion=V3, ruleVersion=R3)
assert originalError.code == INVALID_AMOUNT_FORMAT
assert originalError.locator points to V3 row 3

reproducedError = rerun(exactSnapshot=V3, exactRules=R3)
assert same logical cause and source location

repairedResult = rerun(correctedSnapshot=V4, ruleVersion=R4)
assert repairedResult matches new agreed business oracle
assert original error history still exists
```

This is **test pseudocode**. Whenever rules depend on reference snapshots, timezones, current dates, or nondeterministic inputs, pin them so replay expectations remain deterministic.

## 25. Auditable Investigation and Repair Workflow

1. **Assess blast radius:** only a few records, one file, a stage, or the sink? Has a report already published?
2. **Halt risky actions:** block publishing new versions until completeness is known; never wipe sources/markers to "rerun from scratch" arbitrarily.
3. **Classify the failure:** stable code, stage, transient/permanent, data error vs. system failure, retryability, and deadline.
4. **Locate the exact record:** source URI/object generation/topic partition-offset/log position, record ID, schema version.
5. **Restore processing context:** rule/build/config/reference snapshot, timezone, window definition, job/attempt/checkpoint.
6. **Reproduce safely:** re-run the old source and rules in isolation to confirm the failure; preserve evidence before modifying sources.
7. **Choose remediation:** data correction, schema/rule update, reference backfill, dependency retry, or code rollback.
8. **Create new versions:** tag new source/config/rule/report clearly; keep links to `errorId` and ticket/approval.
9. **Reprocess in staging:** never add duplicate deltas onto published reports; preserve idempotency and source ownership.
10. **Reconcile:** verify read/valid/rejected/filtered counts, `eventId` effects, per-key `SUM/COUNT`, and remaining quarantine rows.
11. **Publish safely:** atomic version/manifest or transaction per contract; avoid exposing half-finished reports to consumers.
12. **Close incident with evidence:** document resolution, `reprocessJobId`, confirmed root cause, fix versions, and post-fix metrics.

### Three Questions Before Accepting a Reprocessed Result

**(1) Was the exact source record fixed?** The locator must resolve the exact version previously read, and the repaired version must be approved.

**(2) Do we know which rules ran?** If versions/configs/references changed, reconcile against the new output version's contract.

**(3) Were dropped or duplicated effects prevented?** Prove the fixed record contributed the exact expected number of times alongside already-valid records.

Without answering all three, a technically green retry run does not prove the report has recovered.

## 26. Practice Exercises

**Exercise 1 — Designing an error envelope.** A CSV file fails `amountUsd="NaN"` at the 125th logical record, starting at physical line 130 due to earlier quoted multilines. List the source locator fields, error code, field, schema/rule versions, and safe reason; explain why `line=125` would be wrong.

**Exercise 2 — Versioning and replay.** A payment passes under `rule-v1` yet fails under `rule-v2` requiring exact two decimal places. Describe how to reproduce the failure under `rule-v2`, compare with `rule-v1`, and explain why storing only `appVersion=latest` fails.

**Exercise 3 — Java 17.** Run `ErrorProvenanceExample`. Change line 8 from `-1.00` to `1.00`, set `SOURCE_VERSION=batch-v4`, and update expectations. Verify valid/rejected/paid and `SUM/COUNT` shift accurately; keep old error history in a separate store (describe the protocol without modifying real sources).

**Exercise 4 — Location types.** Compare source locators for UTF-8 CSV with quoted newlines, Parquet with row groups, Kafka with partition/offset, and CDC with transaction log positions. Which fields suffice to relocate records after source overwrites or broker retention expiry?

**Exercise 5 — Error classification.** Given HTTP `429`, `503`, `404`, `INVALID_AMOUNT_FORMAT`, `SINK_COMMIT_UNCERTAIN`, and `NullPointerException`, design a retry/quarantine/fail/escalate table stating reasons, deadlines, and idempotency needs.

**Exercise 6 — DLQ and ACK.** A consumer reads a bad message at offset 500. The DLQ accepts it yet source ACK fails; on restart, the consumer sends the failure again. Design `errorId` and the error store so **logical error records** do not double-count while real attempt counts remain tracked.

**Exercise 7 — Streaming windows.** An event with `eventTime=10:04` finishes enrichment at 10:08; window `[10:00,10:05)` already emitted. Describe the error/late context to record if allowed lateness expired, and pick a correction or backfill policy without shifting the event into 10:05–10:10.

**Exercise 8 — CDC corrections.** Payment `p-01` rev1 `(c-01,100)`; rev2 has amount 120 with malformed payload; rev3 `(c-02,120)` carries a full after-image. Analyze the difference between CDC partial updates and full after-images, which version metadata to retain, and how to apply valid revisions without doubling `SUM`.

**Exercise 9 — Quarantine and completeness.** A batch reads 100,000 records: 500 parse errors, 2,000 valid PENDING, remainder PAID. Write the reconciliation equations, compute expected `SUM(groupCount)`, and state conditions for publishing FULL vs. PARTIAL reports. If parse errors occur on high-value transactions, why is a 0.5% error rate insufficient to decide?

**Exercise 10 — Distributed processing.** Chunk `C-07` has one validation error; attempts A and B both write error manifests, yet only B commits. Design the manifest key/attempt winner and `recordsRejectedDistinct` equation so the logical error counts once. What happens if attempt A's merge still enters the sum?

**Exercise 11 — Security and observability.** Design metrics by `errorCode/stage/ruleVersion` and a safe log entry carrying `errorId` to trace back to the source. Explain why `customerId`, raw card numbers, or access tokens must stay out of metric labels/standard logs, and why hashing PII does not automatically make it harmless.

**Exercise 12 — Fault injection.** Construct four scenarios: crash before DLQ write, DLQ committed yet source un-ACKed, totals DB committed yet worker lost response, and report version staged yet unpublished. Identify work ownership post-crash, how sources replay, and how to prove zero dropped or duplicated contributions.

### Key Takeaways

**Useful error recording answers three questions: why it failed, where the record lives, and which rule version decided the outcome.** Propagate provenance from readers across stages using structured error codes, immutable versioned source locators, rule/schema/config/reference context, and transparent dispositions. Separate data errors from infrastructure outages to choose quarantine vs. retry; ACK/checkpoint only once data or error states are safely persisted; preserve history when reprocessing with new sources/rules. In `DATA_PROCESSING`, recovered outputs are trustworthy only when record counts and per-key `SUM/COUNT` reconcile without drops or duplicates across retries, replays, and distributed execution.

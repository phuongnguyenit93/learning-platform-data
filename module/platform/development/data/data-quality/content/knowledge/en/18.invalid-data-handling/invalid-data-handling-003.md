# Storing Invalid Data with Root Causes and Source Provenance

## Learning Objectives

After this lesson, learners can:

1. Distinguish **input record**, **invalid record**, **rule finding**, **reason code**, **evidence**, **source provenance**, and **handling state**; understand why one record can violate multiple rules simultaneously.
2. Design an audit trail model that can answer: *Which record? From which source/batch/file/topic/offset? When was it received and checked? Where is the original? Which rule/version concluded the error? Why? Who handled it and when?*
3. Preserve **immutable raw data or non-overwriting history**, storing **access-controlled evidence pointers** rather than copying sensitive data into error tables and logs.
4. Build a **reason taxonomy**, distinguishing **verified data defects**, **anomalies needing review**, **missing reference data**, and **check execution failures**.
5. Design secure **quarantine/dead-letter** handling, identity/idempotency keys, multi-error recording per record, lifecycle triage → remediation → re-evaluation → release or close without fix; control retries and reprocessing without losing lineage.
6. Practice **PostgreSQL** to create source tables, quarantined records, findings, state history, and queries retrieving reasons, incident groups, metrics, and reconciliations.
7. Practice **Java 17+** to validate a record with multiple issues, emit **structured findings**, and pass full lineage to storage without "fixing" the original record in place.
8. Build **testing, monitoring, retention policies, access control, reproducibility, and incident handling** for `DATA_QUALITY` pipelines.

**Context:** This lesson belongs to the **Invalid Data Handling** chapter of the **DATA_QUALITY** module. The module evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than just format checks. Learners use data profiling, rules/metrics, SQL/Java, anomaly detection, error-record handling, and pipeline monitoring. The immediate focus here is **storing invalid data with reasons and provenance**, so a DQ conclusion can be investigated and resolved rather than merely incrementing an `"invalid rows"` counter.

> **Operational Principle:** *Preserve original traces; store structured reasons; trace back to source; remediate via new versions; never treat check errors or missing reference sources as user data defects.*

## 1. Scenario: 10,000 Partner Orders with 120 Rejected Records

A partner delivers an overnight sales CSV file. The pipeline receives:

```text
source_system = partner_portal
source_batch_id = ingest-20261209-001
source_object = restricted://raw/partner/2026-12-09/orders.csv
object_checksum_sha256 = <digest computed by storage>
received_at = 2026-12-10T01:05:00+07:00
expected_logical_records = 10,000
```

A simulated CSV row might look like:

```csv
order_id,customer_id,country,currency,quantity,unit_price_minor,total_minor,event_at
ORD-0009,,VN,VND,3,100000,500000,2026-12-09T22:00:00+07:00
```

Each number parses successfully, yet under the contract **`total_minor = quantity × unit_price_minor`**, this row has a discrepancy of **200,000** minor units. `customer_id` is blank and assumed mandatory, so the same row has **two independent defects**.

The system outputs:

```text
total_received_records = 10,000
passed_records         = 9,880
quarantined_records    = 120
failed_rule_findings   = 185
```

**Why are 185 findings greater than 120 records?** One record can violate two or more rules, such as `MISSING_CUSTOMER_ID` and `AMOUNT_MISMATCH`. **Counting affected records differs from counting rule violations.**

If the system stores only:

```text
invalid_count = 120
error = "bad data"
```

it cannot answer: **which 120 rows**, which file/version they came from, which rules failed, whether the cause lies in **source data or transformation code**, whether they were fixed, or **which original** to fetch on rerun. One mistaken fix could silently drop 120 rows or load duplicates.

### 1.1. One Record, Many Distinct Concepts

| Concept | Example | Role |
|---|---|---|
| **Raw record** | Physical line 10 (including header) of CSV | Input evidence before normalization |
| **Logical record key** | `partner_portal/ORD-0009` | Business entity the pipeline aims to produce |
| **Source record identity** | `batch_id + object checksum + logical line ordinal` | Exact location of a source record in a snapshot |
| **Record version** | `ORD-0009@source-batch-001` | Content version at receipt time |
| **Validation run** | `dq-run-20261210-v1` | Evaluation run with rule/policy snapshot |
| **Finding** | `DQ.ORDER.AMOUNT_MISMATCH` | Conclusion on one specific rule |
| **Evidence** | `expected=300000, actual=500000, delta=200000` | Explains why the rule FAILed |
| **Quarantine case** | `case-q-0009` | Collection of violations and record handling |
| **Remediation decision** | `SOURCE_CORRECTION_REQUIRED` | Accountable business decision |
| **Re-evaluation** | `dq-run-20261211-v2` | Re-checking new record/snapshot, keeping history |

**Do not conflate IDs:** partner-issued `order_id` can be duplicated, blank, changed, or mistyped. Therefore, **never use `order_id` alone as the unique key for source errors**. Records must be locatable via **source namespace + batch/partition + position/offset + raw version**, even when the business key itself is what is broken.

### 1.2. Errors Can Occur at Multiple Pipeline Layers

```mermaid
flowchart TD
    A["Source / manifest / raw bytes"] --> B["Capture with source locator"]
    B --> C{"Decode + parse succeeded?"}
    C -->|"No"| D["RAW_PARSE_FAILURE: raw ref + parser evidence"]
    C -->|"Yes"| E["Schema + domain + cross-field checks"]
    E --> F{"Applicable rules pass?"}
    F -->|"No"| G["INVALID_RECORD: findings + evidence"]
    F -->|"Yes"| H["Reference + reconciliation + distribution checks"]
    H --> I{"Reference source ready?"}
    I -->|"No"| J["REFERENCE_NOT_READY: evaluation pending"]
    I -->|"Yes"| K["PASS / anomaly candidate / other outcomes"]
    D --> L["Controlled quarantine / review"]
    G --> L
    J --> M["Hold / retry evaluation"]
    K --> N["Publish only under product policy"]
    L --> O["Source correction / reviewed handling"]
    O --> P["New version + re-evaluate"]
    P --> E
```

**Not every waiting branch is "invalid data".** If a SQL rule fails due to timeout, store `EVALUATION_ERROR` and retry; if a reference source has not reached cutoff, store `REFERENCE_NOT_READY`. Lumping them into `invalid_count` corrupts source quality KPIs.

## 2. What Information Must Be Stored for an Error?

An error record may require **four distinct layers of information**:

1. **Provenance:** file/topic/API, batch/snapshot, partition, offset/line, checksum, source name, and timestamps.
2. **Rule-determined finding:** `rule_id`, `rule_version`, dimension, observed/expected when permitted, comparator, threshold, severity, evidence.
3. **Handling lifecycle (case):** current state, owner, state-transition history, reviewer decision, ticket, SLA.
4. **Re-evaluation and release:** corrected record version, new run, new outcome, before/after mapping, release scope, and downstream impact.

Do not cram all four into a single text column `error_message`:

```text
"Record 9 broken, please fix"
```

Instead, at minimum use a structured shape:

```json
{
  "record_version_id": "rec-partner-001-line-10-v1",
  "source": {
    "system": "partner_portal",
    "batch_id": "ingest-20261209-001",
    "object_ref": "restricted:raw-file-orders-20261209",
    "line_number": 10,
    "object_checksum_ref": "restricted:sha256-orders-20261209"
  },
  "evaluation": {
    "run_id": "dq-run-20261210-v1",
    "rule_id": "DQ.ORDER.AMOUNT_RECONCILIATION",
    "rule_version": "2.0.0",
    "outcome": "FAIL",
    "reason_code": "AMOUNT_MISMATCH",
    "dimension": "CONSISTENCY"
  },
  "evidence": {
    "currency": "VND",
    "expected_total_minor": "300000",
    "observed_total_minor": "500000",
    "delta_minor": "200000"
  },
  "case": {
    "case_id": "case-q-0009",
    "state": "QUARANTINED",
    "owner": "partner-data-steward"
  }
}
```

**ID/URL values here are purely illustrative.** Filenames, accounts, emails, phone numbers, or personal data may be sensitive in practice. When PII is involved, use **references to access-restricted storage** rather than pushing full payloads or account numbers into public logs/error queues.

### 2.1. Questions an Error Store Must Answer

- Was the error detected **before or after** normalization? Did the rule run on raw or canonicalized fields?
- What are the **received**, **event occurrence**, **evaluation**, and **cutoff** timestamps?
- Which source file or message had the issue? Can raw be re-fetched with exact bytes from that time?
- How many invalid records are in a batch? How many findings? Which errors are most common?
- Which records are fixed, which are still pending, and **who verified them**?
- If a rule is updated, can we **re-run on the same raw snapshot** and compare the two outputs?
- Is there enough evidence to state whether the defect comes from the **producer**, **pipeline transformation**, **reference**, or is only suspected?
- After correction, which reports/caches/downstream consumers must be replaced?

## 3. Root-Cause Classification: "Check Failure Reason" Differs from "Root Cause"

Two concepts are frequently mixed:

| Information type | Known when? | Example |
|---|---|---|
| **Rule failure reason** | When evaluator has evidence | `AMOUNT_MISMATCH` |
| **Root-cause hypothesis** | When investigation starts | `POSSIBLE_SOURCE_MAPPING_ERROR` |
| **Verified root cause** | After investigation and approval | `PRODUCER_USED_GROSS_TOTAL_IN_NET_TOTAL_FIELD` |
| **Remediation action** | After determining fix path | `REQUEST_SOURCE_CORRECTION` |
| **Final disposition** | When closing case/releasing | `CORRECTED_AND_REEVALUATED` or `ACCEPTED_AS_VALID` |

**Never automatically treat `AMOUNT_MISMATCH` as proof that the partner entered wrong data.** In the example, the SQL/Java total calculation might omit shipping fees, taxes, or a new discount policy. In that case, **the rule is wrong**, not the source data. Findings must store rule versions and evidence for backward investigation.

### 3.1. Machine-Readable Reason Code Taxonomy

| Group | Illustrative reason code | Condition / signal | Initial conclusion |
|---|---|---|---|
| Decode | `INVALID_UTF8`, `DECOMPRESSION_FAILED` | Bytes fail decoding per contract | Raw processing failure; no canonical fields yet |
| Parse | `CSV_COLUMN_COUNT_MISMATCH`, `INVALID_TIMESTAMP_LITERAL` | Row/field unparsable | Input malformed |
| Completeness | `REQUIRED_FIELD_MISSING` | Mandatory field NULL/blank | Rule FAIL within scope |
| Validity | `OUT_OF_DOMAIN_CODE`, `INVALID_CURRENCY` | Value outside active valid domain | Rule FAIL |
| Consistency | `AMOUNT_MISMATCH`, `STATUS_TIME_CONTRADICTION` | Fields violate relation | Rule FAIL or review per contract |
| Accuracy | `REFERENCE_VALUE_MISMATCH` | Diverges from verified authoritative source | FAIL if reference has sufficient basis |
| Uniqueness | `DUPLICATE_BUSINESS_KEY` | Multiple active records share key/grain | Group-level error, may affect multiple rows |
| Timeliness | `LATE_ARRIVAL`, `MISSING_EXPECTED_PERIOD` | Arrived past cutoff or period absent | Error may be at batch/partition level |
| Referential | `ORPHAN_REFERENCE` | Key absent from finalized reference | FAIL if reference is genuinely complete |
| Anomaly | `RARE_COMBINATION_CANDIDATE` | Rare against baseline version | **Do not yet conclude bad data** |
| Reference | `REFERENCE_NOT_READY` | Authoritative source/manifest unfinalized | Wait; do not count as invalid source |
| Execution | `SQL_TIMEOUT`, `MODEL_NOT_AVAILABLE` | Evaluator failed | Infrastructure retry/incident |
| Unknown | `UNKNOWN_CAUSE` | Insufficient evidence | Pending investigation |

**Reason codes must be stable, versioned, and owned.** New codes may be added as needs grow; never repurpose an existing code from "missing value" to "invalid value", as historical dashboards and remediation workflows will break.

### 3.2. One Record Violating Multiple Rules

Example `ORD-0009` has:

```text
Finding F1:
  rule = DQ.ORDER.REQUIRED_CUSTOMER_ID@v1
  reason = REQUIRED_FIELD_MISSING
  field_path = $.customer_id

Finding F2:
  rule = DQ.ORDER.AMOUNT_RECONCILIATION@v2
  reason = AMOUNT_MISMATCH
  observed = 500000
  expected = 300000

Quarantine case:
  one record version, one case, two findings
```

**Do not create two raw records** just because there are two errors. Raw record version and source locator must have **one stable identifier**; each finding links to it. If the same rule is re-evaluated by a new run, results belong to the **new run** without overwriting old findings.

### 3.3. Severity and Disposition Are Not One Field

`severity='CRITICAL'` expresses risk or priority. `outcome='FAIL'` says the rule failed. `case_state='OPEN'` tracks handling progress. `release_eligibility='BLOCKED'` states publication rights. These fields are distinct:

```text
Rule FAIL, severity=LOW, case=OPEN, release=ALLOWED_WITH_WARNING
Rule FAIL, severity=CRITICAL, case=QUARANTINED, release=BLOCKED
Rule PASS after correction, historical case=RESOLVED, old FAIL kept
Evaluation ERROR, severity=HIGH, case=RETRY_PENDING, not source-invalid
```

**One critical rule FAIL can block an entire batch.** A low-impact record error can be quarantined individually if policy permits. Do not decide automatically from severity or an average DQ score while ignoring the data product contract.

## 4. Storing Source Provenance Properly: Traceable to Original Bytes

At minimum, source provenance must record both the **container unit** and **record position**:

| Source type | Appropriate source pointer | Additional fields to store |
|---|---|---|
| CSV/JSONL in object store | `bucket/key + object version/ETag + line/byte range` | Checksum, encoding, compression, header/schema, batch |
| Kafka/event stream | `cluster/topic/partition/offset` | Event key, message timestamp, producer metadata, retention/source snapshot |
| Database CDC | `source_db/table + commit LSN/SCN + row/change identity` | Schema version, transaction/change type, snapshot/watermark |
| HTTP/API | `provider + request_id + response/item ordinal` | Request time, response version/idempotency key, raw response ref |
| RDBMS batch snapshot | `snapshot_id + primary key + version/recorded time` | Transaction snapshot/watermark, extraction job |
| SFTP/partner drop | `partner_id + file version + row ordinal` | Checksum, arrival time, expected manifest |
| XML/document | `document version + element path/ordinal` | Parser version, namespace, byte evidence ref |

**Choose a source locator contract unique within scope.** `line_number=10` alone is insufficient because every file has a line 10. `order_id=ORD-0009` alone is insufficient because the order ID itself may be wrong/duplicated. An object path alone is insufficient if the object can be **overwritten**; store the object version or storage-backed checksum/immutable snapshot evidence.

### 4.1. Time Types That Must Not Be Mixed

```text
event_at       = business time when the order occurred
source_sent_at = when the producer sent the file/message
received_at    = when ingestion received it
evaluated_at   = when rules checked it
as_of          = source and policy cutoff used for conclusion
resolved_at    = when the case was closed/resolved
```

For instance, a record occurs at `2026-12-09 23:50 +07` yet arrives at the warehouse at `2026-12-10 08:00 +07`. A freshness rule at cutoff `2026-12-10 07:00 +07` may report missing/missed timeliness; do not use the record's later arrival to **rewrite the old cutoff conclusion**. Create a new `evaluation_run_id` if recomputing.

For scheduled periods, completely missing events **have no record source locator**. Store an **expected manifest/partition-level incident** with `missing_period_id` and expected source, rather than fabricating a nonexistent row ID.

### 4.2. Proving "Exact Original"

A raw store can provide:

```text
raw_object_ref
object_version_id
sha256_digest
source_batch_id
byte_offset_start/end (if supported)
logical_record_ordinal
parser_schema_version
```

Checksums verify **byte integrity of an object**; they do not prove the content is business-correct or authenticate the sender. SHA-256 is merely a digest; if tamper-resistance proof is required, use **source authentication, authorization, and proper signing/reconciliation processes**. Never use checksums as public customer IDs.

### 4.3. Do Not Copy Full Payloads into Every System

Storing raw payloads in an **access-restricted zone** and keeping references in DQ tables helps:

- Limit sensitive data exposure via monitoring, incident tickets, alerts, and DLQ viewers.
- Avoid duplicating personal data across dozens of copies with unmanaged retention.
- Ensure originals have a relatively stable retrieval source.
- Enable versioning/immutability, access control, and audited access.

However, **storing only references** is insufficient if the raw store TTL is shorter than case resolution time. Align **retention, legal holds where warranted, replay capability, and compliant data deletion**. If raw has been legitimately purged per policy, error records must mark **`EVIDENCE_EXPIRED`/replay limited**, rather than promising recovery of data that no longer exists.

## 5. Storing Records, Findings, and Cases at Distinct Levels

A manageable design is:

```mermaid
erDiagram
    SOURCE_BATCH ||--o{ SOURCE_RECORD : contains
    SOURCE_RECORD ||--o{ DQ_FINDING : has
    EVALUATION_RUN ||--o{ DQ_FINDING : produces
    SOURCE_RECORD ||--o{ QUARANTINE_CASE : governed_by
    QUARANTINE_CASE ||--o{ CASE_STATE_EVENT : history
    QUARANTINE_CASE ||--o{ REMEDIATION_LINK : revised_to
    SOURCE_RECORD ||--o{ REMEDIATION_LINK : corrected_version
```

**Note:** Relationships may require different cardinalities/keys depending on policy (a record may be investigated across multiple runs). The diagram shows **the entity types to distinguish**, not complete DDL.

### 5.1. Record Envelopes Differ from Findings

**Record envelopes** store `record_version_id`, batch/ref/offset, and immutable raw metadata. **Findings** store `rule_id`, version, outcome, field path, reason code, metric/evidence, and `evaluation_run_id`.

One record:

```text
source_record_version_id = R001
  -> finding run-1/rule-A = FAIL (MISSING_CUSTOMER_ID)
  -> finding run-1/rule-B = FAIL (AMOUNT_MISMATCH)
  -> finding run-2/rule-A = PASS after corrected source version R002?
```

**Watch out with versions:** If re-running **the exact raw version R001** after fixing a **rule**, the new finding belongs to `run-2` yet still points to `R001`. If the partner fixes the data, that is a **new raw/source record version R002**; never pretend R001 changed. Both cases have different causes and audit trails.

### 5.2. Cases Are Handling State, Not a New Source of Truth

A case can hold:

```text
case_id
opened_from_run_id
source_record_version_id
case_state = QUARANTINED
primary_reason_code (for routing only)
owner_team
opened_at
release_scope
priority
latest_review_event
```

Do not use a `primary_reason_code` to **hide remaining findings**. It only supports routing/prioritization. If there are 120 records and 185 findings, dashboards must show separate metrics for case count, record count, and finding count.

### 5.3. How to Store "Expected" Values?

| Rule type | Reasonable evidence |
|---|---|
| Required field | `field_path`, `observed_state=NULL/BLANK`, rule version |
| Enum | `observed_code` or mask/ref, `allowed_domain_version` |
| Monetary amount | `observed_minor`, `expected_minor`, `delta_minor`, currency, rounding policy |
| Duplicate | Qualified business key ref, duplicate group ID, group size, member refs |
| Referential | Foreign-key ref, reference snapshot ID, state FINALIZED |
| Timeliness | Event/arrival/expected deadline, timezone, cutoff |
| Anomaly | Cohort, baseline version, score, sample size, and threshold; label REVIEW |
| Decode/parse | Raw ref, parser version, byte/line range, sanitized exception class |

**Do not store only `"value invalid"`.** For sensitive data, `observed_value` can be a **mask, token/ref, or count**, not necessarily plaintext. Sufficiently explanatory reasons can use `field_path` + `reason_code` + `reference_version` without exposing personal details.

## 6. States That Should Be Separated in the Pipeline

### 6.1. Distinguishing Check Outcome from Case State

| Layer | State | Meaning |
|---|---|---|
| Evaluation | `PASS` | Rule passes within scope and evidence |
| Evaluation | `FAIL` | Rule violated with sufficient evidence |
| Evaluation | `REVIEW_REQUIRED` | Unverified anomaly/suspicion |
| Evaluation | `REFERENCE_NOT_READY` | Authoritative source not ready to conclude |
| Evaluation | `EVALUATION_ERROR` | Execution engine failed |
| Case | `OPEN` | Error/alert opened, undecided |
| Case | `QUARANTINED` | Record placed in quarantine per policy |
| Case | `TRIAGED` | Routed to owner/triaged severity |
| Case | `AWAITING_SOURCE_CORRECTION` | Producer fix requested |
| Case | `READY_FOR_REEVALUATION` | New data/rule version available to check |
| Case | `RESOLVED_CORRECTED` | Re-checked successfully and approved |
| Case | `CLOSED_VALID_AS_IS` | Review proved original valid, rule/baseline wrong |
| Case | `CLOSED_REJECTED` | Record rejected from use per policy |
| Case | `ESCALATED` | Requires higher authority/owner handling |

**No state automatically erases historical findings.** For instance, `CLOSED_VALID_AS_IS` does not mean the initial run never returned `FAIL`; it means a reviewer verified a rule/interpretation flaw or valid exception, and the post-check decision is audited.

### 6.2. Lifecycle with Evidence and Rerun Capability

```mermaid
flowchart TD
    A["Raw envelope captured"] --> B["Versioned validation run"]
    B --> C{"Outcome"}
    C -->|"PASS"| D["Eligible for downstream policy"]
    C -->|"FAIL"| E["Open case + findings + quarantine"]
    C -->|"REVIEW"| F["Review queue, no auto-correction"]
    C -->|"EVALUATION_ERROR"| G["Retry evaluator, not source-invalid"]
    C -->|"REFERENCE_NOT_READY"| H["Wait for approved reference snapshot"]
    E --> I["Triage owner + source/evidence"]
    F --> I
    G --> B
    H --> B
    I --> J{"Disposition"}
    J -->|"Source corrected"| K["New source record version"]
    J -->|"Rule bug fixed"| L["New validation rule/run over same raw"]
    J -->|"Confirmed invalid"| M["Reject/hold with reason"]
    J -->|"Valid as is"| N["Close case + documented approval"]
    K --> O["Re-evaluate full applicable rule set"]
    L --> O
    O --> P{"Checks and publish policy pass?"}
    P -->|"No"| I
    P -->|"Yes"| Q["Release new output version"]
    Q --> R["Lineage + downstream reconciliation"]
```

**Do not skip re-evaluation.** Changing an amount can affect uniqueness, referential, timeliness, and batch reconciliation outcomes. Never transition a case to `RESOLVED` based only on a user action without re-running checks across the appropriate scope.

### 6.3. Record Errors vs. Batch Errors

A record with `amount_minor=NULL` can be quarantined individually. However, situations such as:

- A file missing 5,000 rows compared to its manifest.
- A schema change causing all rows to fail parsing.
- A batch whose debit/credit totals do not balance.
- An unfinalized reference table.

must have **incident/batch-level evidence**, rather than creating a fake record to hold a set-level failure. Nor should millions of individual cases be generated when there is **one producer root cause**; group them into a shared incident while still preserving record-level lineage where needed.

## 7. Storage Model: Immutability for Source Data and Evaluation Results

A practical design uses these table/log groups:

| Object | Purpose | Key units and identifiers |
|---|---|---|
| `source_batches` | Source manifest and file/topic snapshot version | `source_batch_id`; source system, checksum, cutoff |
| `source_record_versions` | Locates raw records, including parse failures | `record_version_id` and source locator |
| `evaluation_runs` | One execution of a rule set over a source snapshot | `run_id`, rule set version, as-of, state |
| `expected_rule_manifest` | List of rules expected to run per context | `run_id + rule_id + version` |
| `record_rule_results` | Outcomes with reasons/evidence per record/rule | `run + record + rule + ordinal` |
| `quarantine_cases` | Handling state of quarantined sources | `case_id`, record version, owner |
| `case_state_events` | Audit history of state transitions | `case_id + event_seq` |
| `remediation_links` | Links original and corrected/verified runs | `case_id + corrected_record_version` |
| `batch_incidents` | File/partition/source-level incidents | `incident_id + batch_id` |

**Separate rule results from cases.** A raw record can be re-evaluated with a new rule set and yield different outcomes each time. A case can be resolved while **historical FAIL findings must be retained** for auditing. Merging the two layers risks erasing FAIL trails when setting a case to `RESOLVED`.

### 7.1. Idempotency Keys Are Not Business Keys

A key used for retry handling can be built from:

```text
source_system
source_batch_id / immutable source version
source_locator_type + source_locator_value
raw_content_digest
```

In streams, `topic + partition + offset` locates a message within a cluster/retention context; in files, `object_version + line/byte offset` locates a row. For APIs, use a provider request/message ID **with sufficient uniqueness**. These fields identify *the same event being reprocessed*.

**Do not conflate retry and correction:**

- **Retry:** reprocess **the same bytes/source/version**; do not create a duplicate "new" error unnecessarily.
- **Correction:** receive a **different record/raw version**, even with the same `order_id`; retain the new version, link it to the old one, and re-evaluate.
- **Verification replay:** run a new `rule_set_version` over the **same raw version**; create new evaluation runs/results without altering the original.

### 7.2. Do Not Rely Solely on Current Status as Evidence

A case table can store `case_state='RESOLVED_CORRECTED'` for fast queries. Yet current state must be derivable from an **audited event sequence**:

```text
OPEN -> QUARANTINED -> TRIAGED ->
AWAITING_SOURCE_CORRECTION ->
READY_FOR_REEVALUATION -> RESOLVED_CORRECTED
```

Each transition stores `actor/role`, `occurred_at`, `reason_code`, `evidence_ref`, `from_state`, and `to_state`. Updating current state and appending history must happen in **one transaction** or an event-sourced model with appropriate consistency guarantees. Never allow updating `case_state` while bypassing audit.

### 7.3. "One Record – Many Findings" Must Not Hide Missing Validation

If a record lacks a `record_rule_results` row for `RULE_A`, **that does not mean `RULE_A` PASSED**. It may not have run, timed out, been skipped by applicability, or failed a join.

Keep an **expected rule manifest** and track:

```text
expected_rule_count
evaluated_rule_count
pass_count
fail_count
review_count
not_evaluated_count
evaluation_error_count
```

Never conclude a record is eligible for release simply because no FAIL row exists: verify that **all applicable rules were evaluated** or that policy permits evidenced N/A.

## 8. PostgreSQL: Source Tables, Evaluation Runs, and Error Data

The SQL below runs in **PostgreSQL** on a practice database. It illustrates key constraints, **not a complete production schema**. Real systems need partitioning by `batch_id/run_id`, indexes, privilege boundaries, object store verification, retention policies, and verified event transactions.

### 8.1. Batches and Raw Records with Source Locators

```sql
CREATE TABLE dq_source_batches (
    source_batch_id    TEXT PRIMARY KEY,
    source_system      TEXT NOT NULL,
    source_kind        TEXT NOT NULL,
    source_object_ref  TEXT NOT NULL,
    source_object_version TEXT NOT NULL,
    object_checksum_sha256 TEXT,
    expected_record_n  BIGINT CHECK (expected_record_n >= 0),
    source_snapshot_id TEXT NOT NULL,
    batch_state        TEXT NOT NULL
        CHECK (batch_state IN (
            'RECEIVING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    received_at        TIMESTAMPTZ NOT NULL,
    finalized_at       TIMESTAMPTZ
);

CREATE TABLE dq_source_record_versions (
    record_version_id   TEXT PRIMARY KEY,
    source_batch_id     TEXT NOT NULL
        REFERENCES dq_source_batches(source_batch_id),
    locator_type        TEXT NOT NULL,
    locator_value       TEXT NOT NULL,
    raw_evidence_ref    TEXT NOT NULL,
    raw_record_sha256   TEXT,
    observed_business_key TEXT,
    received_at         TIMESTAMPTZ NOT NULL,
    content_state       TEXT NOT NULL
        CHECK (content_state IN (
            'RAW_CAPTURED', 'PARSED', 'PARSE_FAILED'
        )),
    UNIQUE (source_batch_id, locator_type, locator_value),
    UNIQUE (source_batch_id, record_version_id)
);
```

**Why have both `record_version_id` and a locator?**

- `record_version_id` is a stable internal key for DQ joins.
- `(source_batch_id,locator_type,locator_value)` points to the exact source position in an immutable batch.
- `observed_business_key` **may be null, wrong, or duplicated**; it is not required to retrieve the raw record.
- `raw_evidence_ref` points to an access-controlled raw zone. If raw bytes were lawfully purged, how much metadata/evidence remains depends on policy; do not promise indefinite replay.

**Locator caveat:** For multiline CSVs caused by newlines inside quoted fields, physical `line 10` is not necessarily **record ordinal 10**. Define `locator_type` such as `CSV_LOGICAL_RECORD_ORDINAL` or `BYTE_RANGE`, along with parser version and header, rather than assuming one physical line is always one record.

### 8.2. Runs and Expected Rule Manifest

```sql
CREATE TABLE dq_evaluation_runs (
    run_id              TEXT PRIMARY KEY,
    source_batch_id     TEXT NOT NULL
        REFERENCES dq_source_batches(source_batch_id),
    rule_set_version    TEXT NOT NULL,
    reference_snapshot_id TEXT,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    started_at          TIMESTAMPTZ NOT NULL,
    finalized_at        TIMESTAMPTZ,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'RUNNING', 'FINALIZED', 'FAILED', 'REVOKED'
        )),
    UNIQUE (run_id, source_batch_id)
);

CREATE TABLE dq_run_expected_rules (
    run_id              TEXT NOT NULL
        REFERENCES dq_evaluation_runs(run_id),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    required            BOOLEAN NOT NULL DEFAULT TRUE,
    scope_type          TEXT NOT NULL,
    evaluation_grain    TEXT NOT NULL,
    PRIMARY KEY (run_id, rule_id, rule_version)
);
```

**Do not infer `expected_rules` from existing results.** If the job never ran `AMOUNT_RECONCILIATION`, that rule must still appear in the manifest. Add **per-record or per-scope applicability states** when rules apply only to subsets (e.g., COD-only). An evidenced `NOT_APPLICABLE` rule is not `NOT_EVALUATED`.

### 8.3. Individual Rule Results and Violation Locations

```sql
CREATE TABLE dq_record_rule_results (
    run_id              TEXT NOT NULL,
    source_batch_id     TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    finding_ordinal     INTEGER NOT NULL DEFAULT 1
        CHECK (finding_ordinal >= 1),
    outcome             TEXT NOT NULL
        CHECK (outcome IN (
            'PASS', 'FAIL', 'REVIEW_REQUIRED',
            'REFERENCE_NOT_READY', 'EVALUATION_ERROR',
            'NOT_APPLICABLE'
        )),
    reason_code         TEXT,
    field_path          TEXT,
    observed_state      TEXT,
    evidence_json       JSONB NOT NULL DEFAULT '{}'::jsonb,
    evidence_ref        TEXT,
    evaluator_build     TEXT NOT NULL,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id, record_version_id,
        rule_id, rule_version, finding_ordinal
    ),
    FOREIGN KEY (run_id, source_batch_id)
        REFERENCES dq_evaluation_runs(run_id, source_batch_id),
    FOREIGN KEY (source_batch_id, record_version_id)
        REFERENCES dq_source_record_versions(
            source_batch_id, record_version_id
        ),
    FOREIGN KEY (run_id, rule_id, rule_version)
        REFERENCES dq_run_expected_rules(
            run_id, rule_id, rule_version
        ),
    CHECK (
        outcome <> 'FAIL'
        OR (reason_code IS NOT NULL AND BTRIM(reason_code) <> '')
    )
);
```

**One rule – many findings:** `finding_ordinal` allows one rule to emit multiple violation locations within one record. When a rule PASSes, there is typically **one row with `ordinal=1`**. With multiple violations, there can be `FAIL` rows with `ordinal=1,2,...` and distinct `field_path`s. Production should normalize a stable `finding_key` by field/item identity instead of an ordinal that shifts if error order changes; if using ordinals, enforce deterministic ordering per rule contract.

**Constraint needing validation/service logic or triggers:** One record should not simultaneously hold `PASS` and `FAIL` for the **same rule/run** unless the contract explicitly defines multi-item results; before publishing, aggregate per policy (any FAIL ⇒ FAIL, missing results ⇒ inconclusive) and alert on conflicting results. This illustrative schema **does not yet enforce** cross-row consistency.

### 8.4. Cases, Audit Events, and Remediation Links

```sql
CREATE TABLE dq_quarantine_cases (
    case_id             TEXT PRIMARY KEY,
    opened_run_id       TEXT NOT NULL,
    source_batch_id     TEXT NOT NULL,
    record_version_id   TEXT NOT NULL,
    case_state          TEXT NOT NULL,
    owner_team          TEXT NOT NULL,
    primary_reason_code TEXT NOT NULL,
    opened_at           TIMESTAMPTZ NOT NULL,
    last_state_event_seq INTEGER NOT NULL DEFAULT 0,
    UNIQUE (opened_run_id, record_version_id),
    FOREIGN KEY (opened_run_id, source_batch_id)
        REFERENCES dq_evaluation_runs(run_id, source_batch_id),
    FOREIGN KEY (source_batch_id, record_version_id)
        REFERENCES dq_source_record_versions(
            source_batch_id, record_version_id
        )
);

CREATE TABLE dq_case_state_events (
    case_id             TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    event_seq           INTEGER NOT NULL CHECK (event_seq >= 1),
    from_state          TEXT NOT NULL,
    to_state            TEXT NOT NULL,
    transition_reason   TEXT NOT NULL,
    actor_role          TEXT NOT NULL,
    actor_ref           TEXT NOT NULL,
    evidence_ref        TEXT,
    occurred_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_id, event_seq)
);

CREATE TABLE dq_remediation_links (
    case_id             TEXT NOT NULL
        REFERENCES dq_quarantine_cases(case_id),
    new_record_version_id TEXT NOT NULL
        REFERENCES dq_source_record_versions(record_version_id),
    remediation_kind    TEXT NOT NULL,
    verification_run_id TEXT
        REFERENCES dq_evaluation_runs(run_id),
    decision_ref        TEXT NOT NULL,
    linked_at           TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (case_id, new_record_version_id)
);
```

**This schema lacks triggers preventing history tampering:** `UPDATE/DELETE` privileges on raw, findings, and state events must be restricted. In production, use **append-only history**, treat current state as a projection or transaction-controlled update, maintain independent auditing, and detect unauthorized tampering.

**No batch-level incident table included yet:** `dq_quarantine_cases` fits only individual records. For an entire missing data period, design a separate `dq_batch_incidents` table with `source_batch_id/expected_partition_id`, `incident_type`, `expected/observed`, owner, cutoff, and evidence; never create fake record rows.

### 8.5. Transaction Boundaries and Preventing Record Loss

Operational rule:

```text
1. Capture raw bytes + stable locator; confirm raw durability.
2. Persist source envelope/manifest.
3. Evaluate rule set; produce structured results.
4. Persist results and quarantine case in the same transaction when in
   the same database, or use outbox/ledger across multiple storages.
5. Mark input offset/file checkpoint processed ONLY AFTER
   raw and evidence/quarantine are durable per contract.
```

In retryable flows, the practical goal is usually **at-least-once processing + idempotent writes**, without claiming "exactly-once across every system". If an offset is committed before errors are persisted, records can be **lost**; if written twice without dedupe, one record becomes two new errors. Both distort `DATA_QUALITY` metrics.

## 9. PostgreSQL: Loading a Small Dataset with Multiple Errors on One Record

To illustrate, we use **three raw record versions** in one batch: one record with two FAILs, one passing record, and one parse-failed record. The full 10,000-row dataset from Section 1's scenario is only context, **not the same 3-row sample set here**.

```sql
INSERT INTO dq_source_batches (
    source_batch_id, source_system, source_kind,
    source_object_ref, source_object_version,
    object_checksum_sha256, expected_record_n,
    source_snapshot_id, batch_state,
    received_at, finalized_at
) VALUES (
    'ingest-example-001', 'partner_portal', 'CSV',
    'restricted:raw/orders-20261209',
    'object-version-v1', NULL, 3,
    'partner-orders-snap-v1', 'FINALIZED',
    TIMESTAMPTZ '2026-12-10 01:05:00+07',
    TIMESTAMPTZ '2026-12-10 01:10:00+07'
);

INSERT INTO dq_source_record_versions (
    record_version_id, source_batch_id,
    locator_type, locator_value,
    raw_evidence_ref, raw_record_sha256,
    observed_business_key, received_at, content_state
) VALUES
('R001','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','1',
 'restricted:raw/record-R001',NULL,'ORD-0009',
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSED'),
('R002','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','2',
 'restricted:raw/record-R002',NULL,'ORD-0010',
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSED'),
('R003','ingest-example-001','CSV_LOGICAL_RECORD_ORDINAL','3',
 'restricted:raw/record-R003',NULL,NULL,
 TIMESTAMPTZ '2026-12-10 01:05:00+07','PARSE_FAILED');

INSERT INTO dq_evaluation_runs (
    run_id, source_batch_id, rule_set_version,
    reference_snapshot_id, evaluation_as_of,
    started_at, finalized_at, run_state
) VALUES (
    'dq-example-run-v1', 'ingest-example-001', 'orders-rules-v3',
    NULL, TIMESTAMPTZ '2026-12-10 12:00:00+07',
    TIMESTAMPTZ '2026-12-10 12:01:00+07',
    TIMESTAMPTZ '2026-12-10 12:02:00+07',
    'FINALIZED'
);

INSERT INTO dq_run_expected_rules (
    run_id, rule_id, rule_version, required,
    scope_type, evaluation_grain
) VALUES
('dq-example-run-v1','DQ.RAW.CSV_PARSE','1.0.0',
 TRUE,'RAW_RECORD','CSV_LOGICAL_RECORD'),
('dq-example-run-v1','DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',
 TRUE,'PARSED_RECORD','ORDER'),
('dq-example-run-v1','DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',
 TRUE,'PARSED_RECORD','ORDER');
```

When a record **fails parsing**, parsed-record rules **do not apply because no valid fields exist to measure**; an evidenced applicability state or clear pipeline ordering is required. In the example below, R003 only has `CSV_PARSE=FAIL`; the two parsed-record rules must not be counted as PASS. To report full rule coverage accurately, per-record applicability/skip reasons or a rule-dependency DAG configuration is needed.

```sql
INSERT INTO dq_record_rule_results (
    run_id, source_batch_id, record_version_id,
    rule_id, rule_version, finding_ordinal,
    outcome, reason_code, field_path, observed_state,
    evidence_json, evidence_ref, evaluator_build, evaluated_at
) VALUES
-- R001: raw parse succeeded.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.RAW.CSV_PARSE','1.0.0',1,'PASS',NULL,NULL,'PARSED',
 '{}'::jsonb,'restricted:parse-R001','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:10+07'),
-- R001: required customer missing.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',1,
 'FAIL','REQUIRED_FIELD_MISSING','$.customer_id','NULL',
 '{"is_null":true}'::jsonb,
 'restricted:missing-customer-R001','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:11+07'),
-- R001: total mismatches contract multiplication.
('dq-example-run-v1','ingest-example-001','R001',
 'DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',1,
 'FAIL','AMOUNT_MISMATCH','$.total_minor','PRESENT',
 jsonb_build_object(
     'quantity',3,
     'unit_price_minor','100000',
     'expected_minor','300000',
     'actual_minor','500000',
     'delta_minor','200000'
 ),
 'restricted:amount-R001','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:12+07'),
-- R002: all three rules pass.
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.RAW.CSV_PARSE','1.0.0',1,'PASS',NULL,NULL,'PARSED',
 '{}'::jsonb,'restricted:parse-R002','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:13+07'),
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.ORDER.REQUIRED_CUSTOMER_ID','1.0.0',1,
 'PASS',NULL,'$.customer_id','PRESENT',
 '{}'::jsonb,'restricted:customer-R002','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:14+07'),
('dq-example-run-v1','ingest-example-001','R002',
 'DQ.ORDER.AMOUNT_RECONCILIATION','2.0.0',1,
 'PASS',NULL,'$.total_minor','PRESENT',
 '{"delta_minor":"0"}'::jsonb,
 'restricted:amount-R002','validator-v3',
 TIMESTAMPTZ '2026-12-10 12:01:15+07'),
-- R003: bytes unparsable per contract.
('dq-example-run-v1','ingest-example-001','R003',
 'DQ.RAW.CSV_PARSE','1.0.0',1,
 'FAIL','CSV_COLUMN_COUNT_MISMATCH',NULL,'RAW_ONLY',
 '{"expected_columns":8,"actual_columns":6}'::jsonb,
 'restricted:parse-R003','parser-v2',
 TIMESTAMPTZ '2026-12-10 12:01:16+07');
```

**Runnability check:** `jsonb_build_object(...)` builds `JSONB` directly in PostgreSQL, avoiding concatenating string literals and casting. In the example, JSON fields hold only **permitted numbers and aggregates**, no PII. These sample tables do not prove real source bytes exist; `raw_evidence_ref` is an illustrative reference.

### 9.1. Opening Cases for the Two Failing Raw Records

```sql
INSERT INTO dq_quarantine_cases (
    case_id, opened_run_id,
    source_batch_id, record_version_id,
    case_state, owner_team, primary_reason_code,
    opened_at, last_state_event_seq
) VALUES
('Q001','dq-example-run-v1',
 'ingest-example-001','R001',
 'QUARANTINED','partner-data-steward','AMOUNT_MISMATCH',
 TIMESTAMPTZ '2026-12-10 12:03:00+07',1),
('Q003','dq-example-run-v1',
 'ingest-example-001','R003',
 'QUARANTINED','ingestion-operations','CSV_COLUMN_COUNT_MISMATCH',
 TIMESTAMPTZ '2026-12-10 12:03:00+07',1);

INSERT INTO dq_case_state_events (
    case_id, event_seq, from_state, to_state,
    transition_reason, actor_role, actor_ref,
    evidence_ref, occurred_at
) VALUES
('Q001',1,'OPEN','QUARANTINED',
 'MANDATORY_RULE_FAILURE','DQ_WORKER','dq-example-run-v1',
 'restricted:case-open-Q001',
 TIMESTAMPTZ '2026-12-10 12:03:00+07'),
('Q003',1,'OPEN','QUARANTINED',
 'RAW_PARSE_FAILURE','DQ_WORKER','dq-example-run-v1',
 'restricted:case-open-Q003',
 TIMESTAMPTZ '2026-12-10 12:03:00+07');
```

At this point:

| Record | FAIL findings count | Case state | Meaning |
| --- | ---: | --- | --- |
| R001 | 2 | QUARANTINED | Missing customer and amount mismatch |
| R002 | 0 | No case opened | Three rules PASSED |
| R003 | 1 | QUARANTINED | Parse failed, parsed fields unevaluated |
| **Total** | **3** | **2 cases** | Do not equate findings count with invalid record count |

**Do not assume R002 is publishable solely from these three PASSes in the lab** if the data product still has batch/manifest, reference, or policy gates. The example simulates only three rules in a small run.

## 10. PostgreSQL: Tracing Root Causes and Source Provenance

Once a case opens, the first question is usually: **"Why was R001 rejected and where do I find the original?"**. The query below joins the case with source record, batch, and every finding from the opening run.

```sql
SELECT
    c.case_id,
    c.case_state,
    c.owner_team,
    b.source_system,
    b.source_batch_id,
    b.source_object_ref,
    b.source_object_version,
    b.source_snapshot_id,
    r.record_version_id,
    r.locator_type,
    r.locator_value,
    r.raw_evidence_ref,
    f.run_id,
    f.rule_id,
    f.rule_version,
    f.outcome,
    f.reason_code,
    f.field_path,
    f.evidence_json,
    f.evidence_ref AS rule_evidence_ref
FROM dq_quarantine_cases AS c
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = c.source_batch_id
 AND r.record_version_id = c.record_version_id
JOIN dq_source_batches AS b
  ON b.source_batch_id = r.source_batch_id
LEFT JOIN dq_record_rule_results AS f
  ON f.run_id = c.opened_run_id
 AND f.source_batch_id = c.source_batch_id
 AND f.record_version_id = c.record_version_id
WHERE c.case_id = 'Q001'
ORDER BY f.rule_id, f.finding_ordinal;
```

**Expected:** R001 produces **3 result rows** if displaying both the parse PASS and the two FAILs. If only errors are wanted, add `AND f.outcome='FAIL'` in the **JOIN condition or WHERE clause depending on purpose**; putting `WHERE f.outcome='FAIL'` turns the `LEFT JOIN` into a filter dropping cases with no FAILs, which suits error reporting but not finding **cases missing findings**.

**Retrieval principle:** The `raw_evidence_ref` output is only a **pointer**. Reading actual bytes/PII must go through an authorized, audited API/role, never letting everyone with DQ dashboard access read full raw data.

### 10.1. Counting Invalid Records and Findings Accurately

```sql
WITH scoped AS (
    SELECT *
    FROM dq_record_rule_results
    WHERE run_id = 'dq-example-run-v1'
)
SELECT
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_finding_n,
    COUNT(DISTINCT record_version_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_invalid_record_n,
    COUNT(DISTINCT rule_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_rule_type_n,
    COUNT(DISTINCT record_version_id) FILTER (
        WHERE outcome = 'REVIEW_REQUIRED'
    ) AS review_candidate_record_n,
    COUNT(*) FILTER (
        WHERE outcome = 'EVALUATION_ERROR'
    ) AS execution_error_result_n
FROM scoped;
```

**Expected on sample:** `failed_finding_n=3`, `distinct_invalid_record_n=2`, `failed_rule_type_n=3`. Invalid record count **must not** be computed as `SUM(number_of_failed_rules)`.

To count records in the batch even before results exist:

```sql
SELECT
    b.source_batch_id,
    b.expected_record_n,
    COUNT(r.record_version_id) AS captured_record_n,
    COUNT(r.record_version_id) FILTER (
        WHERE r.content_state = 'PARSE_FAILED'
    ) AS source_parse_failed_n,
    CASE
        WHEN b.batch_state <> 'FINALIZED'
            THEN 'BATCH_NOT_FINALIZED'
        WHEN b.expected_record_n IS NULL
            THEN 'EXPECTED_COUNT_UNKNOWN'
        WHEN COUNT(r.record_version_id) <> b.expected_record_n
            THEN 'SOURCE_COUNT_MISMATCH'
        ELSE 'RECORD_COUNT_MATCH'
    END AS count_check
FROM dq_source_batches AS b
LEFT JOIN dq_source_record_versions AS r
  ON r.source_batch_id = b.source_batch_id
WHERE b.source_batch_id = 'ingest-example-001'
GROUP BY b.source_batch_id, b.expected_record_n, b.batch_state;
```

**Expected:** `captured_record_n=3`, `parse_failed_n=1`, `count_check='RECORD_COUNT_MATCH'`. However, **a count match does not prove the source is complete/accurate** if missing and duplicate records cancel out. Reconcile against **source manifests, ID/offset/record checksums, and partition/key ranges** where appropriate.

### 10.2. Summarizing Error Reasons by Rule and Source

```sql
SELECT
    b.source_system,
    r.source_batch_id,
    f.rule_id,
    f.rule_version,
    f.reason_code,
    COUNT(*) AS finding_n,
    COUNT(DISTINCT f.record_version_id)
        AS affected_record_n
FROM dq_record_rule_results AS f
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = f.source_batch_id
 AND r.record_version_id = f.record_version_id
JOIN dq_source_batches AS b
  ON b.source_batch_id = r.source_batch_id
WHERE f.run_id = 'dq-example-run-v1'
  AND f.outcome = 'FAIL'
GROUP BY
    b.source_system, r.source_batch_id,
    f.rule_id, f.rule_version, f.reason_code
ORDER BY finding_n DESC, f.rule_id;
```

For the 3 test records, there is one row each for `REQUIRED_FIELD_MISSING`, `AMOUNT_MISMATCH`, and `CSV_COLUMN_COUNT_MISMATCH`. In large batches, grouping errors by `source_system,producer_version,schema_version,rule_id,reason_code` helps reveal **a single parser change** causing thousands of identical row errors.

**When comparing over time:** If `rule_version` changes, `finding_n` may increase because rules catch more, not because the source suddenly worsened. Analyze **rule/policy versions** alongside source versions.

### 10.3. Multiple Findings, One Case

```sql
SELECT
    c.case_id,
    c.record_version_id,
    c.case_state,
    COUNT(f.rule_id) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS failed_findings_in_opening_run,
    ARRAY_AGG(DISTINCT f.reason_code) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS reason_codes
FROM dq_quarantine_cases AS c
LEFT JOIN dq_record_rule_results AS f
  ON f.run_id = c.opened_run_id
 AND f.source_batch_id = c.source_batch_id
 AND f.record_version_id = c.record_version_id
WHERE c.opened_run_id = 'dq-example-run-v1'
GROUP BY c.case_id, c.record_version_id, c.case_state
ORDER BY c.case_id;
```

**Expected:** case Q001 has 2 FAIL findings; Q003 has 1. Even after a case is fixed/closed, the query returns reasons **at the time the case opened**, thanks to `opened_run_id`. To display reasons **for a new run**, select the new run/version without erasing old history.

## 11. PostgreSQL: Detecting Missing or Conflicting Rule Results

Counting FAIL findings **is not enough to conclude a run checked every rule**. This query builds the **record × expected rule** pairs:

- `RAW_RECORD` rules apply to **every** captured record.
- `PARSED_RECORD` rules apply to records with `content_state='PARSED'`.
- Parse-failed record R003 has no parsed fields to check; skipping is governed by the example's **rule dependency contract**.

```sql
WITH required_pairs AS (
    SELECT
        v.run_id, v.source_batch_id,
        r.record_version_id,
        m.rule_id, m.rule_version, m.scope_type
    FROM dq_evaluation_runs AS v
    JOIN dq_source_record_versions AS r
      ON r.source_batch_id = v.source_batch_id
    JOIN dq_run_expected_rules AS m
      ON m.run_id = v.run_id
     AND m.required
    WHERE v.run_id = 'dq-example-run-v1'
      AND (
          m.scope_type = 'RAW_RECORD'
          OR (
              m.scope_type = 'PARSED_RECORD'
              AND r.content_state = 'PARSED'
          )
      )
),
rolled_results AS (
    SELECT
        run_id, record_version_id,
        rule_id, rule_version,
        COUNT(*) AS result_rows,
        BOOL_OR(outcome = 'PASS') AS has_pass,
        BOOL_OR(outcome = 'FAIL') AS has_fail,
        BOOL_OR(outcome IN (
            'REFERENCE_NOT_READY', 'EVALUATION_ERROR',
            'REVIEW_REQUIRED'
        )) AS has_unresolved,
        BOOL_OR(outcome = 'NOT_APPLICABLE')
            AS has_not_applicable
    FROM dq_record_rule_results
    WHERE run_id = 'dq-example-run-v1'
    GROUP BY run_id, record_version_id,
             rule_id, rule_version
)
SELECT
    e.record_version_id,
    e.rule_id, e.rule_version,
    COALESCE(r.result_rows, 0) AS result_rows,
    CASE
        WHEN r.result_rows IS NULL
            THEN 'NOT_EVALUATED'
        WHEN r.has_pass AND (
            r.has_fail OR r.has_unresolved OR r.has_not_applicable
        ) THEN 'CONFLICTING_RESULTS'
        WHEN r.has_fail THEN 'FAIL'
        WHEN r.has_unresolved THEN 'UNRESOLVED'
        WHEN r.has_not_applicable
            THEN 'N_A_REQUIRES_SCOPE_EVIDENCE'
        WHEN r.has_pass THEN 'PASS'
        ELSE 'INDETERMINATE'
    END AS rule_coverage_outcome
FROM required_pairs AS e
LEFT JOIN rolled_results AS r
  ON r.run_id = e.run_id
 AND r.record_version_id = e.record_version_id
 AND r.rule_id = e.rule_id
 AND r.rule_version = e.rule_version
ORDER BY e.record_version_id, e.rule_id;
```

**Expected:** 7 required rule pairs: R001 has 3, R002 has 3, R003 has 1. Zero `NOT_EVALUATED` if sample data is loaded completely. If you intentionally delete R002's `AMOUNT_RECONCILIATION` result in a test, the query must return `NOT_EVALUATED` **rather than inferring PASS due to no FAIL**.

**Limits of the applicability check:** `content_state='PARSED'` is only a simple example. If a rule applies only when `country='VN'` or `payment_method='CARD'`, a **versioned and evidenced applicability policy/manifest** is needed. Never use the absence of a rule result row to infer `NOT_APPLICABLE`. Parse-failed records must also count in **batch-wide coverage**, even if field-level rules cannot run on them.

**A FAIL result with multiple findings** is not itself a conflict. `has_fail=true` with two FAIL rows is valid. However, having both PASS and FAIL for the same rule/run without a multi-item aggregation contract is **`CONFLICTING_RESULTS`** and must be resolved before release.

### 11.1. Query Detecting Results in the Wrong Scope

```sql
SELECT
    f.run_id, f.record_version_id,
    f.rule_id, m.scope_type,
    r.content_state,
    f.outcome
FROM dq_record_rule_results AS f
JOIN dq_source_record_versions AS r
  ON r.source_batch_id = f.source_batch_id
 AND r.record_version_id = f.record_version_id
JOIN dq_run_expected_rules AS m
  ON m.run_id = f.run_id
 AND m.rule_id = f.rule_id
 AND m.rule_version = f.rule_version
WHERE f.run_id = 'dq-example-run-v1'
  AND m.scope_type = 'PARSED_RECORD'
  AND r.content_state <> 'PARSED';
```

**Expected:** zero rows. If an evaluator ever attached `AMOUNT_MISMATCH` to R003 when it failed parsing, **inspect the engine and provenance** — the amount may have been misread or pulled from another version.

## 12. PostgreSQL: Consistent Case History and Duplicate Prevention

### 12.1. A State Transition Must Update Case and Append Event

For instance, the owner triages Q001 from `QUARANTINED` to `TRIAGED`. Inside a transaction:

```sql
BEGIN;

WITH changed AS (
    UPDATE dq_quarantine_cases
    SET case_state = 'TRIAGED',
        last_state_event_seq = 2
    WHERE case_id = 'Q001'
      AND case_state = 'QUARANTINED'
      AND last_state_event_seq = 1
    RETURNING case_id
)
INSERT INTO dq_case_state_events (
    case_id, event_seq, from_state, to_state,
    transition_reason, actor_role, actor_ref,
    evidence_ref, occurred_at
)
SELECT
    case_id, 2, 'QUARANTINED', 'TRIAGED',
    'ROOT_CAUSE_REVIEW_STARTED',
    'DATA_STEWARD', 'restricted:user-reviewer-01',
    'restricted:review-ticket-Q001',
    TIMESTAMPTZ '2026-12-10 13:00:00+07'
FROM changed;

-- Application must verify exactly 1 row was INSERTed from changed.
-- If 0 rows: rollback + report stale state/concurrent change.
COMMIT;
```

**Important:** This SQL is **an illustrative pattern inside a transaction**; if the `UPDATE` fails to match the old state, the `INSERT` also appends no event. The application must **check the affected row count/`RETURNING`** before `COMMIT`. If zero rows changed, `ROLLBACK` and re-read the case to handle the concurrent transition. Never treat a `COMMIT` with 0 updated rows as a successful triage.

**With multiple workers:** The `(case_id,last_state_event_seq)` key and state condition implement optimistic concurrency. Alternatively use `SELECT ... FOR UPDATE` or an event-store expected version. Never let two people write `event_seq=2` with two different `to_state`s; handle conflicts with auditing.

### 12.2. Handling Retry INSERTs of the Same Finding

Under at-least-once delivery, the same finding may be written by a new attempt. To prevent duplicates:

```text
dedup_key = (
    run_id,
    record_version_id,
    rule_id,
    rule_version,
    deterministic_finding_identity
)
```

`finding_ordinal` in the sample schema represents `deterministic_finding_identity` if the engine maintains stable violation ordering. In production, use a **field/item-qualified finding key** when rules have multiple violations.

Avoid doing:

```sql
INSERT ... ON CONFLICT DO NOTHING;
-- and then assuming every conflict is a successful replay.
```

Because a conflict could have the **same key yet different evidence/values** due to a nondeterministic evaluator, rule edits without version bumps, or overwritten raw. If using `ON CONFLICT DO NOTHING`, **verify the existing row has the same content fingerprint**; if different, return `CONFLICTING_RESULT` and raise an incident rather than silently swallowing it.

### 12.3. Close Cases Only After Verifying the New Version

`source_correction_received` does not mean data is valid. Workflow:

```text
new_source_batch/version captured
   -> corrected record_version_id
   -> link old case to new record via dq_remediation_links
   -> run applicable DQ rules over new version
   -> check batch and downstream gates
   -> review/approve disposition
   -> append case_state_event RESOLVED_CORRECTED
```

If only one field changed, re-run dependent rules per an approved dependency DAG **or the entire rule set** to guarantee coverage. With payment data, a correction can affect **total amounts, duplicate keys, and ledger reconciliation**; never close a case as resolved just because `AMOUNT_MISMATCH` cleared.

**Do not delete old findings.** To compare versions:

| Run | Raw record version | Rule | Outcome |
| --- | --- | --- | --- |
| R1 | R001 | REQUIRED_CUSTOMER_ID v1 | FAIL |
| R1 | R001 | AMOUNT_RECONCILIATION v2 | FAIL |
| R2 | R004 (new fixed version) | REQUIRED_CUSTOMER_ID v1 | PASS |
| R2 | R004 | AMOUNT_RECONCILIATION v2 | PASS |

`R004` is only an example new version, not in the sample tables. There must be an `R001 → R004` link and new source evidence; never rely on identical `order_id` alone to replace the old record.

### 12.4. Linking Missing Sources and Late-Arriving Data

A completeness/timeliness rule can detect an **entirely absent expected period**; at that moment there is no `record_version_id` for `dq_source_record_versions`. Use a **batch/partition incident** table with:

```text
expected_manifest_id
source_system
expected_partition_id
expected_count
observed_count
data_as_of
source_lag_state
reason_code = MISSING_EXPECTED_PARTITION
incident_state = OPEN / RESOLVED
```

Only when the source arrives later do the new raw records get locators. Link the "late data arrived" event to the missing-period incident while preserving initial cutoff history. **Never use eventual data arrival to erase SLA breaches.**

## 13. Java 17+: Producing Structured Findings and Preserving Original Lineage

The following Java example illustrates an **in-memory validation and journal layer**. It does not directly write to databases or object storage; production repositories must persist DTOs to the tables in Section 8 within a transactional/idempotent workflow. The goal is to prevent three common mistakes:

1. Throwing `RuntimeException("bad data")` so neither **rule nor source** is identifiable.
2. Recording **only one error per record**, losing other violations.
3. On job retry, writing a new set of findings even though **source record version + rule version + run ID did not change**.

Inputs to the validator are an **envelope with source locator** and a **field map extracted by an independent parser**. The code **does not** use `String.split(",")` to parse CSV: that fails on quoted commas, multiline fields, and encodings. When parsing fails, we retain the **raw source locator**, emit `CSV_PARSE=FAIL`, and **do not** fabricate parsed fields.

```java
import java.math.BigInteger;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class InvalidRecordEvidenceExample {
    enum Outcome { PASS, FAIL }

    record SourceLocator(
        String sourceSystem,
        String sourceBatchId,
        String objectVersion,
        String locatorType,
        String locatorValue,
        String rawEvidenceRef,
        String rawSha256
    ) {}

    record RawRecordVersion(
        String recordVersionId,
        SourceLocator locator,
        boolean parseSucceeded,
        String parserReasonCode,
        Map<String, String> fields
    ) {
        RawRecordVersion {
            Objects.requireNonNull(recordVersionId);
            Objects.requireNonNull(locator);
            Objects.requireNonNull(fields);
            fields = Map.copyOf(fields);
        }
    }

    record RunContext(
        String runId,
        String ruleSetVersion,
        String sourceBatchId,
        Instant asOf,
        Instant evaluatedAt
    ) {}

    record FindingKey(
        String runId,
        String recordVersionId,
        String ruleId,
        String ruleVersion,
        int findingOrdinal
    ) {}

    record Finding(
        FindingKey key,
        SourceLocator source,
        Outcome outcome,
        String reasonCode,
        String fieldPath,
        Map<String, String> evidence,
        String evidenceRef,
        Instant evaluatedAt
    ) {}

    record ValidationResult(
        String recordVersionId,
        SourceLocator locator,
        List<Finding> ruleResults,
        String initialDisposition
    ) {
        long failureCount() {
            return ruleResults.stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .count();
        }
    }

    static final String PARSE_RULE =
        "DQ.RAW.CSV_PARSE";
    static final String CUSTOMER_RULE =
        "DQ.ORDER.REQUIRED_CUSTOMER_ID";
    static final String AMOUNT_RULE =
        "DQ.ORDER.AMOUNT_RECONCILIATION";

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    private static Finding finding(
        RunContext run,
        RawRecordVersion raw,
        String ruleId,
        String ruleVersion,
        Outcome outcome,
        String reasonCode,
        String fieldPath,
        Map<String, String> evidence
    ) {
        FindingKey key = new FindingKey(
            run.runId(), raw.recordVersionId(),
            ruleId, ruleVersion, 1
        );
        // Illustrative pointer requiring authorization; not a public URL.
        String evidenceRef = "restricted:validation/"
            + run.runId() + "/"
            + raw.recordVersionId() + "/"
            + ruleId;

        return new Finding(
            key, raw.locator(), outcome,
            reasonCode, fieldPath,
            Map.copyOf(evidence),
            evidenceRef,
            run.evaluatedAt()
        );
    }

    private static BigInteger exactIntegerOrNull(String text) {
        if (blank(text)) return null;
        try {
            return new BigInteger(text);
        } catch (NumberFormatException invalid) {
            return null;
        }
    }

    private static String safeParserReason(
        String rawParserReason
    ) {
        // Do not place uncontrolled exception messages/stack traces
        // directly into reason_code or logs.
        return "CSV_COLUMN_COUNT_MISMATCH".equals(
            rawParserReason
        ) ? "CSV_COLUMN_COUNT_MISMATCH"
          : "PARSER_REJECTED_INPUT";
    }

    static ValidationResult validate(
        RunContext run, RawRecordVersion raw
    ) {
        Objects.requireNonNull(run);
        Objects.requireNonNull(raw);
        if (!Objects.equals(
                run.sourceBatchId(),
                raw.locator().sourceBatchId()
            )
            || blank(raw.locator().sourceSystem())
            || blank(raw.locator().rawEvidenceRef())
            || blank(raw.locator().locatorType())
            || blank(raw.locator().locatorValue())
            || blank(raw.recordVersionId())) {
            throw new IllegalArgumentException(
                "Untrusted or missing source locator"
            );
        }

        List<Finding> findings = new ArrayList<>();
        if (!raw.parseSucceeded()) {
            findings.add(finding(
                run, raw, PARSE_RULE, "1.0.0",
                Outcome.FAIL,
                safeParserReason(raw.parserReasonCode()),
                null,
                Map.of(
                    "parser_state", "PARSE_FAILED",
                    "record_locator", raw.locator().locatorValue()
                )
            ));
            return new ValidationResult(
                raw.recordVersionId(), raw.locator(),
                List.copyOf(findings),
                "QUARANTINE_CANDIDATE"
            );
        }

        findings.add(finding(
            run, raw, PARSE_RULE, "1.0.0",
            Outcome.PASS, null, null,
            Map.of("parser_state", "PARSED")
        ));

        String customerId = raw.fields().get("customer_id");
        if (blank(customerId)) {
            // Do not log plaintext customer IDs.
            findings.add(finding(
                run, raw, CUSTOMER_RULE, "1.0.0",
                Outcome.FAIL, "REQUIRED_FIELD_MISSING",
                "$.customer_id", Map.of(
                    "presence", "MISSING_OR_BLANK"
                )
            ));
        } else {
            findings.add(finding(
                run, raw, CUSTOMER_RULE, "1.0.0",
                Outcome.PASS, null,
                "$.customer_id", Map.of(
                    "presence", "PRESENT"
                )
            ));
        }

        BigInteger quantity = exactIntegerOrNull(
            raw.fields().get("quantity")
        );
        BigInteger unitPrice = exactIntegerOrNull(
            raw.fields().get("unit_price_minor")
        );
        BigInteger actualTotal = exactIntegerOrNull(
            raw.fields().get("total_minor")
        );

        boolean componentsValid =
            quantity != null
            && unitPrice != null
            && actualTotal != null
            && quantity.signum() > 0
            && unitPrice.signum() >= 0
            && actualTotal.signum() >= 0;

        if (!componentsValid) {
            findings.add(finding(
                run, raw, AMOUNT_RULE, "2.0.0",
                Outcome.FAIL, "INVALID_AMOUNT_COMPONENT",
                "$.quantity,unit_price_minor,total_minor",
                Map.of("component_validity", "FAIL")
            ));
        } else {
            BigInteger expectedTotal =
                quantity.multiply(unitPrice);
            BigInteger delta = actualTotal.subtract(
                expectedTotal
            );
            if (delta.signum() != 0) {
                findings.add(finding(
                    run, raw, AMOUNT_RULE, "2.0.0",
                    Outcome.FAIL, "AMOUNT_MISMATCH",
                    "$.total_minor", Map.of(
                        "quantity", quantity.toString(),
                        "unit_price_minor", unitPrice.toString(),
                        "expected_minor", expectedTotal.toString(),
                        "actual_minor", actualTotal.toString(),
                        "delta_minor", delta.toString()
                    )
                ));
            } else {
                findings.add(finding(
                    run, raw, AMOUNT_RULE, "2.0.0",
                    Outcome.PASS, null, "$.total_minor",
                    Map.of("delta_minor", "0")
                ));
            }
        }

        boolean failed = findings.stream()
            .anyMatch(f -> f.outcome() == Outcome.FAIL);

        return new ValidationResult(
            raw.recordVersionId(), raw.locator(),
            List.copyOf(findings),
            failed ? "QUARANTINE_CANDIDATE"
                   : "RULE_SET_PASSED"
        );
    }

    // In-memory repository: not thread-safe, not durable.
    static final class InMemoryJournal {
        private final Map<String, SourceLocator> sources =
            new HashMap<>();
        private final Map<FindingKey, Finding> results =
            new HashMap<>();

        private static boolean sameLogicalFinding(
            Finding left, Finding right
        ) {
            // For retries in the same run, evaluatedAt may differ.
            return Objects.equals(left.key(), right.key())
                && Objects.equals(left.source(), right.source())
                && left.outcome() == right.outcome()
                && Objects.equals(
                    left.reasonCode(), right.reasonCode()
                )
                && Objects.equals(
                    left.fieldPath(), right.fieldPath()
                )
                && Objects.equals(
                    left.evidence(), right.evidence()
                )
                && Objects.equals(
                    left.evidenceRef(), right.evidenceRef()
                );
        }

        void persist(ValidationResult evaluation) {
            Objects.requireNonNull(evaluation);
            SourceLocator existingSource =
                sources.get(evaluation.recordVersionId());
            if (existingSource != null
                    && !existingSource.equals(
                        evaluation.locator()
                    )) {
                throw new IllegalStateException(
                    "Record version changed its source"
                );
            }
            // Check all conflicts before writing, avoiding partial
            // writes in the single-thread example.
            for (Finding next : evaluation.ruleResults()) {
                if (!Objects.equals(
                        next.key().recordVersionId(),
                        evaluation.recordVersionId()
                    )
                    || !Objects.equals(
                        next.source(), evaluation.locator()
                    )) {
                    throw new IllegalStateException(
                        "Finding has mismatched lineage"
                    );
                }
                Finding previous = results.get(next.key());
                if (previous != null
                        && !sameLogicalFinding(
                            previous, next
                        )) {
                    throw new IllegalStateException(
                        "Conflicting result for same key"
                    );
                }
            }
            sources.putIfAbsent(
                evaluation.recordVersionId(),
                evaluation.locator()
            );
            for (Finding next : evaluation.ruleResults()) {
                results.putIfAbsent(next.key(), next);
            }
        }

        int storedFindingCount() {
            return results.size();
        }

        int distinctFailedRecords() {
            return (int) results.values().stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .map(f -> f.key().recordVersionId())
                .distinct().count();
        }

        long failedFindingCount() {
            return results.values().stream()
                .filter(f -> f.outcome() == Outcome.FAIL)
                .count();
        }
    }

    public static void main(String[] args) {
        RunContext run = new RunContext(
            "dq-example-run-v1", "orders-rules-v3",
            "ingest-example-001",
            Instant.parse("2026-12-10T05:00:00Z"),
            Instant.parse("2026-12-10T05:01:00Z")
        );

        RawRecordVersion r001 = new RawRecordVersion(
            "R001",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "1",
                "restricted:raw/record-R001", "digest-R001"
            ),
            true, null,
            Map.of(
                "customer_id", "",
                "quantity", "3",
                "unit_price_minor", "100000",
                "total_minor", "500000"
            )
        );

        RawRecordVersion r002 = new RawRecordVersion(
            "R002",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "2",
                "restricted:raw/record-R002", "digest-R002"
            ),
            true, null,
            Map.of(
                "customer_id", "internal-customer-ref",
                "quantity", "1",
                "unit_price_minor", "100000",
                "total_minor", "100000"
            )
        );

        RawRecordVersion r003 = new RawRecordVersion(
            "R003",
            new SourceLocator(
                "partner_portal", "ingest-example-001",
                "object-version-v1",
                "CSV_LOGICAL_RECORD_ORDINAL", "3",
                "restricted:raw/record-R003", "digest-R003"
            ),
            false, "CSV_COLUMN_COUNT_MISMATCH", Map.of()
        );

        List<ValidationResult> evaluated = List.of(
            validate(run, r001),
            validate(run, r002),
            validate(run, r003)
        );
        InMemoryJournal journal = new InMemoryJournal();

        for (ValidationResult result : evaluated) {
            journal.persist(result);
            System.out.println(
                result.recordVersionId()
                + " => " + result.initialDisposition()
                + ", failed_findings=" + result.failureCount()
            );
        }

        // Retry on the same run/raw creates no extra findings.
        journal.persist(validate(run, r001));

        System.out.println(
            "distinct_failed_records="
                + journal.distinctFailedRecords()
        ); // 2
        System.out.println(
            "failed_findings=" + journal.failedFindingCount()
        ); // 3
        System.out.println(
            "all_rule_result_rows="
                + journal.storedFindingCount()
        ); // 7 = 3 + 3 + 1
    }
}
```

### 13.1. Reading the Java Output

| Record | Parser outcome | Customer outcome | Amount outcome | FAIL findings | Initial disposition |
| --- | --- | --- | --- | ---: | --- |
| R001 | PASS | FAIL | FAIL | 2 | QUARANTINE_CANDIDATE |
| R002 | PASS | PASS | PASS | 0 | RULE_SET_PASSED |
| R003 | FAIL | Skipped due to parse fail | Skipped due to parse fail | 1 | QUARANTINE_CANDIDATE |

**`QUARANTINE_CANDIDATE` is a proposal for the policy workflow.** A Java function has no authority to declare that every data product must quarantine; for some errors, a correction is requested from the producer, while for others, the entire batch must be blocked.

### 13.2. Intentional Design Choices in the Example

1. `SourceLocator` contains batch, version, locator, and raw ref; it **does not depend on a business ID** that may be wrong or missing.
2. `BigInteger` computes money in exact minor units, avoiding `double` for financial reconciliation. The formula `quantity × unit_price` is an **assumed contract**; if business rules include taxes/fees/discounts, use the approved formula.
3. `Map.copyOf(fields)` forbids `null` values. Missing fields are represented by absent keys or blank strings. If a parser returns `null`, convert it to a controlled missingness representation before constructing the DTO.
4. `safeParserReason` accepts only known codes; never emit raw `Exception.getMessage()` or stack traces containing raw/PII into public logs.
5. `FindingKey` binds `run_id + record_version_id + rule_id/version + ordinal`, so retries do not duplicate rows.
6. `sameLogicalFinding` allows re-saving the same logical result with a different `evaluatedAt`; it **forbids changing outcome, evidence, or lineage** without a new run/revision.
7. `InMemoryJournal` is not thread-safe, not durable, and lacks access checks. Production needs **transactions, unique constraints, immutable evidence, and an outbox**.
8. The code only runs three rules: parse, required customer, and amount. It **does not prove source manifest completeness, check reference sources, score quality, or trigger publishing**; those layers belong to the pipeline.
9. `rawSha256` in the example is an illustrative string `digest-R001`, not a real SHA-256 digest. In real systems, digests must be computed and verified over exact bytes using standard libraries.
10. If the same raw is re-checked with a **new rule set**, create a new `run_id`. If the partner corrects raw, create a new `record_version_id` and a remediation link without mutating R001.

### 13.3. Protecting Sensitive Data When Emitting Findings

A dangerous anti-pattern:

```java
// DO NOT use in production:
// logger.error("Invalid customer: " + rawCustomerId);
// throw new RuntimeException("Bad row: " + rawCsvLine);
```

Replace with:

```text
rule_id        = DQ.ORDER.REQUIRED_CUSTOMER_ID
reason_code    = REQUIRED_FIELD_MISSING
field_path     = $.customer_id
observed_state = MISSING_OR_BLANK
raw_ref        = restricted:raw/record-R001
source_locator = ingest-example-001 / ordinal 1
```

**Explainability does not require everyone to see plaintext.** Authorized reviewers can retrieve originals through an audited evidence service; dashboards only need reason codes, field paths, counts, timestamps, and sufficient scoping.

## 14. Quarantine and Dead-Letter Architecture: Store to Resolve, Not as a Dumping Ground

### 14.1. Three Data Zones with Distinct Responsibilities

An auditable architecture can separate:

| Zone | Contents | Permissions and workflow |
| --- | --- | --- |
| **Raw evidence store** | Original source bytes by object/message version, checksums, source metadata | Highly restricted, audited on every read, controlled retention |
| **DQ metadata / finding store** | Record locator, run, rule/version, outcome, reason, sanitized evidence, and refs | Role-based read access, used for dashboards/triage |
| **Quarantine / remediation workflow** | Case, owner, state, decision, correction version, release eligibility | Dedicated transition permissions, audit, and approval |

Storing invalid data does not mean **copying full raw payloads into quarantine tables**. You can store raw once and have cases point to the record version. However, verify that pointers **retrieve the exact version**; never point to a `latest.csv` file that can be overwritten.

### 14.2. What Should a Dead-Letter Queue (DLQ) Contain?

A dedicated DLQ/event is usually suitable for transporting notifications:

```json
{
  "event_type": "DATA_QUALITY_REJECTED_RECORD",
  "message_version": "1.0.0",
  "source_system": "partner_portal",
  "source_batch_id": "ingest-example-001",
  "record_version_id": "R001",
  "raw_evidence_ref": "restricted:raw/record-R001",
  "evaluation_run_id": "dq-example-run-v1",
  "finding_refs": [
    "restricted:missing-customer-R001",
    "restricted:amount-R001"
  ],
  "primary_reason_code": "AMOUNT_MISMATCH",
  "case_id": "Q001",
  "quarantine_state": "QUARANTINED",
  "published_at": "2026-12-10T05:03:00Z"
}
```

This is a **sourced notification with refs**, not a "full raw bundle" broadcast to every subscriber. DLQs need retention, ACLs, a DLQ consumer policy, and replay controls; they may still contain PII via metadata or linked IDs, so do not assume they are non-sensitive.

**Do not push an event to DLQ and commit the source offset before metadata/raw evidence is safely persisted** if investigation depends on it. Conversely, if the two writes are not in the same transaction, use the **outbox pattern**, reconciliation, and idempotent retries so no case lacks an event or vice versa.

### 14.3. Quarantine Must Not Corrupt DQ Denominators

An anti-pattern:

```text
Raw expected 10,000
  -> filter invalid 120
  -> store 9,880 records only
  -> compute completeness/validity on 9,880 "clean" rows
  -> dashboard says 100%
```

A "100% over the cleaned subset" rate does not measure input quality. Track:

\[
\text{Invalid record rate}
=\frac{\#\text{distinct rejected record versions}}
{\#\text{eligible captured record versions}},
\]

\[
\text{Quarantine share}
=\frac{\#\text{distinct quarantined records}}
{\#\text{eligible captured records}}.
\]

In the 120/10,000 scenario, the quarantined rate is **1.2%**. `failed_findings=185` is the **rule violation count**; do not compute `185/10,000` and call it the invalid record rate. For manifest-missing data, also track **expected records never captured** separately; they do not belong in the captured denominator.

### 14.4. When to Quarantine a Record vs. Block the Whole Batch?

| Error | Potentially appropriate decision | Condition |
| --- | --- | --- |
| Contact missing an optional field | Attach warning, continue some use cases | Policy permits and no rights/meaning lost |
| Order missing critical payment key | Quarantine record or block partition | Risk tier and reconciliation |
| File 100% parse failed | Block whole batch; parsing/producer incident | Do not treat all rows as independent unrelated failures |
| Unbalanced ledger sum | Block batch/data product | Never drop rows to make sums match |
| Reference source unfinalized | Hold/retry evaluation | Do not conclude source rows are invalid |
| Rare combination per baseline | Review candidate, do not auto-block | Evaluate error margins and intended usage |
| Buggy rule implementation | `EVALUATION_ERROR`, fix engine and replay | Do not blame source data |

One quarantined record **does not always allow the remaining 9,999 records to publish**. Gates on **batch completeness, source coverage, monetary totals, and data periods** may require all records to be valid. The data product contract defines what is permitted.

### 14.5. A Retry Window Must Not Erase Evidence

If a check times out 3 times:

```text
attempt 1: EVALUATION_ERROR
attempt 2: EVALUATION_ERROR
attempt 3: successful FAIL on amount mismatch
```

Store **execution attempts** separately from **logical evaluation results**:

```text
evaluation_run_id
evaluation_attempt_id
started_at, ended_at
execution_state
error_class_sanitized
retryable
source/raw checksum
final_logical_outcome
```

An infrastructure-failed attempt **is not** three invalid findings. When an attempt succeeds, record one logical `FAIL` result for the record/rule/run while preserving attempt history for pipeline stability analysis.

## 15. Data Security, Privacy, and Retention Policies

### 15.1. Why Are Error Stores Often More Sensitive Than Regular Data Stores?

Error data can contain values that the main system **already rejected**:

- Malformed emails/addresses/phone numbers or unusual characters.
- Account numbers or identifiers placed into the wrong field.
- Very long text containing user data, tokens, or system internals.
- Parser-failed payloads with unsanitized content.
- Duplicate records risking exposure of two people's profiles if merged mistakenly.

A log line `"invalid input: " + rawPayload` can turn a widely readable logging system into a **data leak vector**.

**Safeguards:**

1. Raw store **encrypted and access-controlled**, accessed via audited services.
2. DQ metadata holds **reason codes, field paths, masked/aggregated data** instead of plaintext raw when unnecessary.
3. Review UI enforces **role-based/attribute-based access**, separating viewing evidence from approving corrections.
4. Log parser errors using **controlled error codes**; do not dump stack traces/raw into broad telemetry.
5. Apply compliant retention/deletion across **raw, quarantine, DLQs, backups, caches, exports, and ticket attachments**.
6. Do not assume hashing emails/IDs makes them anonymous; small domains risk reversal.
7. Protect source refs/object paths too if filenames or keys contain PII.

### 15.2. Auditability Does Not Mean Keeping PII Forever

There may be a need to audit DQ results months later while raw is retained for a shorter approved window. Distinguish:

```text
record-level raw evidence: may expire under retention policy
aggregated metrics + redacted reason codes: may be retained
decision provenance: retained if lawful and necessary
replay capability: limited once raw/reference snapshots expire
```

When raw is lawfully purged, update evidence status to `EXPIRED` or `REDACTED` per audit policy. **Never restore from DLQs/backups against policy.** If auditing requires keeping data, establish legal basis, owner, scope, and retention window **before designing**, rather than waiting for an incident to keep everything.

### 15.3. Preventing Overwrites and Fake Historical Reconstruction

A `dq_record_rule_results` table is not automatically immutable just by having a `PRIMARY KEY`. To protect history:

- Restrict `UPDATE/DELETE` on raw envelopes, rule results, and case audit events; append new versions instead.
- Combine **object versioning/immutability controls** where applicable with checksums.
- Separate **latest** results from results **as of cutoff**.
- Keep `supersedes`/`corrected_from` when fixing sources or rules.
- Record actor, process identity, and timestamp for key operations.
- Separate policy-management and exception-approval roles from pipeline execution accounts.
- Test the ability to **reproduce** outcomes from the same raw/rule/reference snapshots while retention allows.

**A common mistake:** editing `raw_payload` of an invalid record directly until the rule PASSes. That destroys proof that the input was ever wrong. The right approach is a **new source correction with lineage** and a new evaluation result.

## 16. Metrics and Lifecycle Monitoring for Invalid Data

A DQ dashboard should answer **how many errors, where, from what cause, how long backlogged, and whether fixes actually cleared the errors**.

### 16.1. Metric Definitions and Denominators

| Metric | Definition | Notes |
|---|---|---|
| `expected_source_records` | Records/periods per finalized manifest | Distinguish missing source vs captured invalid |
| `captured_source_records` | Source record versions received by cutoff | Includes parse failures |
| `evaluated_record_versions` | Records with complete rule coverage | Never infer from `0 FAIL` |
| `distinct_invalid_records` | Records with ≥ 1 FAIL in run | Do not sum findings |
| `failed_findings` | FAIL rows by rule/field | Multiple findings possible per record |
| `review_candidate_records` | Records with unverified suspicion | Keep separate from confirmed invalid |
| `evaluation_error_records` | Records unevaluated due to engine failure | Do not report as source defects |
| `reference_not_ready_records` | Records awaiting authoritative source | Separate from invalid |
| `quarantined_record_count` | Distinct records currently quarantined in scope | May differ from distinct FAIL per policy |
| `open_cases_by_age` | Open cases bucketed by age | Backlog, SLA, prioritization |
| `reopened_case_count` | Previously resolved cases with new issues | Distinguish same vs new version |
| `correction_recheck_pass_rate` | Corrections passing all checks / completed reviews | Not just one rule |
| `source_origin_coverage` | Error records with valid locator and raw ref / total errors | Refs may expire |
| `evidence_retrieval_success` | Evidence refs retrievable under ACL / valid attempts | Do not expose raw publicly |
| `duplicate_processing_conflicts` | Same dedup key yet different payload/evidence | Detect replay/nondeterminism |
| `source_frame_mismatch_count` | Batches with expected ≠ captured | Do not report solely as record-level fails |

For 10,000 captured and 120 distinct invalid:

\[
\text{Invalid Record Rate}
=\frac{120}{10{,}000}=1.2\%.
\]

With 185 FAIL findings:

\[
\text{Findings per Invalid Record}
=\frac{185}{120}\approx 1.54.
\]

The metric `1.54` **does not** mean every record has 1.54 errors — it is a per-run average. It can rise if new rules are added even when source data quality is unchanged. Always show **`rule_set_version`** and applicable rule counts when comparing over time.

### 16.2. SQL: Case Counts by State and Age

Example evaluated at a fixed cutoff:

```sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-12-11 12:00:00+07'
        AS evaluation_as_of
),
scoped AS (
    SELECT
        c.case_id, c.owner_team, c.case_state,
        c.opened_at, r.source_batch_id,
        b.source_system,
        p.evaluation_as_of,
        p.evaluation_as_of - c.opened_at AS case_age
    FROM dq_quarantine_cases AS c
    JOIN dq_source_record_versions AS r
      ON r.source_batch_id = c.source_batch_id
     AND r.record_version_id = c.record_version_id
    JOIN dq_source_batches AS b
      ON b.source_batch_id = r.source_batch_id
    CROSS JOIN params AS p
    WHERE c.opened_at <= p.evaluation_as_of
      AND c.case_state NOT IN (
          'RESOLVED_CORRECTED',
          'CLOSED_VALID_AS_IS',
          'CLOSED_REJECTED'
      )
)
SELECT
    source_system,
    owner_team,
    case_state,
    COUNT(*) AS open_case_n,
    COUNT(*) FILTER (
        WHERE case_age >= INTERVAL '24 hours'
    ) AS open_over_24h_n,
    MAX(case_age) AS oldest_open_age
FROM scoped
GROUP BY source_system, owner_team, case_state
ORDER BY open_over_24h_n DESC, open_case_n DESC;
```

**Historical caveat:** `dq_quarantine_cases.case_state` is the **current state**, not the state **that existed at a past cutoff**. If using a historical `evaluation_as_of`, reconstruct state at cutoff from `dq_case_state_events` or historical snapshots. The query above fits **current open-case reporting** against a passed current cutoff, not automatic historical snapshot reconstruction.

### 16.3. SQL: Errors by Source and Run Without Counting Retries

```sql
SELECT
    b.source_system,
    f.run_id,
    COUNT(*) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS fail_findings,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'EVALUATION_ERROR'
    ) AS evaluator_error_records,
    COUNT(DISTINCT f.record_version_id) FILTER (
        WHERE f.outcome = 'REFERENCE_NOT_READY'
    ) AS reference_pending_records
FROM dq_record_rule_results AS f
JOIN dq_source_batches AS b
  ON b.source_batch_id = f.source_batch_id
JOIN dq_evaluation_runs AS v
  ON v.run_id = f.run_id
 AND v.source_batch_id = f.source_batch_id
WHERE v.run_state = 'FINALIZED'
GROUP BY b.source_system, f.run_id
ORDER BY b.source_system, f.run_id;
```

**PASS-only rows also reside in the results table**, without increasing FAIL finding counts. Results from `FAILED` runs must not be used to judge source quality; report errored runs/attempts separately so incomplete evaluations are never hidden.

### 16.4. Actionable Alerts

| Signal | Recommended alert / owner |
|---|---|
| Source suddenly spikes in `CSV_COLUMN_COUNT_MISMATCH` | Schema/producer release incident; ingestion owner |
| `AMOUNT_MISMATCH` spikes while `rule_version` changed | Compare shadow runs of both rules; rule owner + partner |
| `REFERENCE_NOT_READY` past SLA | Reference freshness; master/reference owner |
| `OPEN` cases exceed threshold | Backlog escalation by severity/owner |
| One case retried 1,000 times | Idempotency/backoff bug; do not open 1,000 cases |
| Raw evidence ref unretrievable | Lineage/evidence retention incident |
| Correction received yet un-reevaluated | Workflow gap; remediation owner |
| Same dedup key with two different payloads | Integrity conflict; block and investigate |
| Very low quarantined records yet large expected manifest gap | Source coverage incident; do not view low error rate as good |

Findings sharing `(source_system,producer_version,rule_id,reason_code,window)` can be grouped into one incident; however, maintain a **mapping from the group incident to record versions** for reconciliation or remediation.

## 17. Common Pitfalls

| Pitfall | Consequence | Better practice |
|---|---|---|
| Storing only `error_count` | Cannot trace source rows or causes | Record locators, findings, and case refs |
| Using `business_key` as unique key for raw errors | Keys themselves may be NULL/duplicated | Qualified source locator + immutable record version |
| Storing file path without object version/checksum | Overwritten files corrupt replays | Immutable object version/ref and digest |
| Treating CSV physical line as logical record ordinal | Quoted multiline fields shift positions | Parser contract, logical ordinal/byte offset |
| Collapsing multiple findings on a record into `"bad data"` | Loses per-rule evidence | One source record – many rule results |
| Treating exception `error_message` as root cause | May leak raw or misdiagnose | Controlled reason codes, sanitized metadata |
| Equating rule failure with producer root cause | Misplaced blame when rules have bugs | Separate failure reason, hypothesis, verified cause |
| Treating `REFERENCE_NOT_READY` as invalid source data | Inflates source error KPIs falsely | Separate reference-pending outcome |
| Treating `EVALUATION_ERROR` as record FAIL | One SQL outage makes "all data bad" | Infrastructure retries, separate evaluation incident |
| Rule missing result ⇒ default PASS | Misses defects from timeouts/skips | Expected rule manifest and coverage |
| `COALESCE(...,0)` on `NULL` treated as zero errors | Turns unmeasured into 0 | `INDETERMINATE`/`NOT_EVALUATED` |
| Counting 185 findings as 185 invalid records | Overstates invalid record rate | `COUNT(DISTINCT record_version_id)` |
| Filtering 120 errors then computing KPIs on 9,880 rows | Artificial "clean" rate | Report raw/eligible/invalid/quarantined separately |
| Using `ON CONFLICT DO NOTHING` without payload comparison | Drops genuine conflicts | Compare checksum/evidence and emit CONFLICT |
| Creating a new case on every retry | Multiplies backlog | Idempotency key, logical runs vs attempts |
| Committing Kafka offset before raw/quarantine is durable | Unreplayable record loss | Outbox/checkpoint ordering |
| Updating raw records directly on correction | Loses original source history | New raw version + remediation link |
| Marking case `RESOLVED` without re-evaluating | Defects may persist | Re-run full applicable rule set |
| Deleting FAIL findings after rule fix | Cannot audit past blocks | Preserve run history and `supersedes` |
| Creating a fake record for a missing source partition | Wrong incident grain | Batch/partition-level incident |
| Copying plaintext raw into DLQs, alerts, and tickets | Sensitive data leak | Source refs, ACLs, sanitized evidence |
| Keeping raw forever "for audit" | Violates retention and increases risk | Lawful retention, redacted audit, limited replay |
| Comparing errors across periods without rule versions | Rule changes look like quality shifts | Partition by source/model/rule version |
| Counting one parser fail across all field-level rules | Inflates FAIL counts | Rule dependencies and scope applicability |
| Counting arrived records and calling manifest complete | Missing + duplicates can cancel out | Source locators, IDs, checksums, and manifests |
| Treating expired raw refs as full evidence | Cannot prove source later | Evidence availability/expiry status |
| Letting workers auto-lower severity/waive on red dashboards | Hides critical bugs | Governance/approval/versioning |

## 18. Functional, Data, and Workflow Testing

Proper tests must cover **source location, reason codes, replayability, and post-handling states**, not just "inserted 120 rows into quarantine".

| Test ID | Input / scenario | Expected |
|---|---|---|
| T01 | Record with two FAIL rules | One raw version, **two findings**, one case per policy |
| T02 | Record with null business ID | Still stored via source locator |
| T03 | Two different sources with same `order_id` | Never overwrite each other's raw/evidence |
| T04 | One source batch has two rows with same business ID | Two distinct physical records; uniqueness rule checks later |
| T05 | CSV quoted field containing newline | Locator uses parser's logical record/byte range |
| T06 | File overwritten at same path | Different object version/checksum; no mis-replay |
| T07 | Record parse fails | Only raw parse rule FAILs; field rules skipped/applicable properly |
| T08 | Source expected file but file never arrived | Batch/partition incident, no fabricated record |
| T09 | Reference snapshot not FINALIZED | `REFERENCE_NOT_READY`, not confirmed orphan |
| T10 | SQL timeout | `EVALUATION_ERROR` and retry, not counted as invalid source |
| T11 | Rule missing result | `NOT_EVALUATED` via expected manifest |
| T12 | Rule emits two FAIL findings for different fields | Persist two findings with stable identity, one affected record |
| T13 | Identical retry of same run/record/rule/field | Idempotent: finding count does not increase |
| T14 | Same dedup key yet outcome/evidence changed | `CONFLICTING_RESULT`, never silently ignored |
| T15 | Quarantine write succeeds yet DLQ publish fails | Outbox/retry, no lost event or duplicated case |
| T16 | Consumer offset commit when DB error persistence fails | Offset not committed; idempotent replay |
| T17 | Two reviewers transition same case from old state | One transaction wins; other receives conflict |
| T18 | Editing original inside same source object version | Reject overwrite; require new version/correction |
| T19 | Re-evaluate old raw version with new rule version | New run, preserve historical findings |
| T20 | Producer sends correction for same order ID | New raw version and remediation link |
| T21 | Correction clears `AMOUNT_MISMATCH` yet triggers orphan FK | Case unresolved for data products requiring FK |
| T22 | Reviewer proves rule bug, source right | `CLOSED_VALID_AS_IS` with evidence; keep historical FAIL |
| T23 | Record quarantined then excluded from data product | Coverage and excluded count still reported |
| T24 | Source record contains email/account number | Telemetry has only reason/mask/ref; raw access-restricted |
| T25 | Raw evidence ref expired under retention | Mark unavailable; replay limitation, no fake raw |
| T26 | Source 100% fails after schema rollout | Batch-level incident, group mapping to records |
| T27 | Same error across 100,000 records | Do not send 100,000 emails; grouped alert + per-record evidence |
| T28 | FAIL count rises across runs after rule update | Report rule version, shadow comparison, and source |
| T29 | Batch expected 10,000, captured 9,800, FAIL 0 | Do not declare whole source clean; coverage incident |
| T30 | Case resolved yet historical as-of report needs pre-correction | Read as-of history, not current `case_state` |
| T31 | Both PASS and FAIL for same rule/run without multi-item contract | Report conflict, block release |
| T32 | Missing source batch ID while record remains | Reject envelope lacking provenance; do not just write `"unknown"` |

### 18.1. SQL–Java Parity Testing

To ensure the same rule and raw snapshot produce equivalent results:

1. Prepare fixtures with `raw_ref,source_batch_id,source_locator,record_version_id` and all field versions.
2. Compare `expected_rules`, `rule_id/version`, applicability, outcome, and `reason_code`.
3. Compare `field_path`, monetary units, rounding rules, NULL/blank handling, and parser semantics.
4. Compare `affected_record_n` independently from `failed_finding_n`.
5. When one record has multiple violations, compare **sets of findings** by stable identity, not arbitrary order.
6. Test retry/dedupe in the same run and re-evaluation in a **new run**, keeping raw versions.
7. Test that unauthorized users **cannot read raw**, even when viewing error counts.
8. Test building **as-of views** or clearly stating limitations when source/evidence passed retention.

If the two engines disagree, never pick whichever yields fewer errors and call it right. Raise `EVALUATOR_DISAGREEMENT` and reconcile rule semantics and inputs.

### 18.2. Operational and Performance Testing

- **Load:** Can findings for a 1-million-record batch be stored without writing a huge JSON payload per row?
- **Hot keys:** Does one heavily failing source choke all partitions/case queues?
- **Indexes:** Do queries on `record_version_id, source_batch_id, run_id, rule_id, case_state` meet SLAs?
- **Storage growth:** Are finding growth from more rules, raw object retention, and archived runs capacity-planned?
- **Backpressure:** When the quarantine sink slows down, are checkpoints held accurately without dropping inputs?
- **Retries:** Do backoff, idempotent writes, poison messages, and alert escalations work?
- **PII/security:** Do error files, UI, logs, DLQs, and exports enforce access controls and retention?
- **Recovery:** Can case projections be rebuilt from audit events, and can missing events in projections be detected?

## 19. Practice Exercises

### 19.1. Scenario 1 — Invalid Records vs. Findings Count

Batch `B2026` arrives from a partner via object store:

```text
batch_id = B2026
source_system = partner_orders
source_object_ref = restricted:raw/orders-20261210
source_object_version = v1
expected_record_n = 1,000
captured_record_n = 1,000
rule_set_version = orders-rules-v3
```

Among the 1,000 record versions:

| Group | Record count | Findings per record |
| --- | ---: | --- |
| Missing customer ID yet valid amount | 8 | 1 |
| Wrong amount yet valid customer | 10 | 1 |
| Both missing customer and wrong amount | 5 | 2 |
| CSV unparsable | 2 | 1 parse FAIL; no field-level outcomes |
| Passed lesson rules | 975 | 0 FAIL |

Assume groups **do not overlap beyond those listed**, passed records have full coverage, and all 25 failing records are quarantined individually.

**Questions:**

1. How many **distinct invalid records**? How many **failed findings**?
2. What is the invalid record rate over **captured**? Can `findings/captured` replace it?
3. How many quarantine cases if policy opens one case per FAIL record version?
4. File is overwritten at the same `source_object_ref` yet object version becomes `v2`. How should new IDs/versions be created?
5. A row has `order_id=NULL`. Which fields still trace back to the source record?
6. If the parser fails on record 35, may `AMOUNT_MISMATCH` be inferred from the unparsable bytes?
7. If the expected manifest says 1,200 records instead of 1,000, what coverage conclusion must be recorded? Can you report 2.5% defects for the whole expected source?
8. Write SQL counting `COUNT(DISTINCT record_version_id) FILTER (WHERE outcome='FAIL')` and compare against `COUNT(*) FILTER (WHERE outcome='FAIL')`.

### 19.2. Scenario 2 — Tracing Source Provenance

A record has:

```text
source_system: checkout_partner
source_batch_id: ingest-20261210-07
source_object_ref: restricted:raw/batch-07.csv
source_object_version: obj-v5
locator_type: CSV_LOGICAL_RECORD_ORDINAL
locator_value: 113
record_version_id: RV-113-v1
rule: DQ.ORDER.AMOUNT_RECONCILIATION@2.0.0
reason_code: AMOUNT_MISMATCH
expected_minor: 300000
observed_minor: 500000
```

9. Draft a JSON **error envelope** with full source locator, run/rule/version, reason, observed/expected, raw/evidence refs, and cutoff.
10. Why not use `order_id` or `line_number=113` alone as the record key?
11. If raw sits in `restricted:raw`, and a reviewer can view dashboards but **not** read raw, how should the API respond?
12. If the source owner says "partner was wrong", yet it is later found the validator forgot tax, what is the **rule failure reason** and what is the **verified root cause**?
13. If a new partner uses a different customer ID format valid under a new policy version, should FAIL findings from old runs be deleted?
14. Would you use `source_sent_at` or `evaluated_at` as business `event_at` when measuring timeliness?

### 19.3. Scenario 3 — Retry, Correction, and Case Lifecycle

A consumer receives the same Kafka record `topic=T, partition=4, offset=77` three times due to timeouts:

```text
Attempt A1: check FAILs yet quarantine DB times out.
Attempt A2: case persisted, outbox message not yet published.
Attempt A3: retry after restart.
```

15. Which idempotency key avoids creating three raw record versions or three cases?
16. State the required ordering across capturing raw, writing findings/case, emitting DLQ event, and committing input offset.
17. If `ON CONFLICT DO NOTHING` triggers yet the payload checksum differs, what is the proper handling?
18. If the producer sends a correction with different content yet the same `order_id`, which record version and relation must be created?
19. Case R001 is `QUARANTINED`. Two reviewers simultaneously try to transition it to two different states. How do you prevent lost updates?
20. After correction, the amount rule PASSes yet the referential rule FAILs. Can it become `RESOLVED_CORRECTED` immediately?
21. Distinguish `REVIEW_REQUIRED`, `REFERENCE_NOT_READY`, and `EVALUATION_ERROR` across runs and cases.
22. If an entire source period is missing, do you create a faulty record with a fabricated ID or create an incident at what scope?

### 19.4. Scenario 4 — Security, Monitoring, and Reproducibility

There are 120 distinct invalid records yet 185 failed findings out of 10,000 captured.

23. Compute both metrics: invalid record rate and findings per invalid record.
24. Many new findings appear right after validator v4 rollout. Is that sufficient proof that producer v4 broke the data?
25. Design fields for a grouped incident including source, rule, reason, window, affected rows, owner, producer version, and evidence refs.
26. If the raw object hits 30-day retention expiry while the case is still open at day 45, what limitation must the system show?
27. Why not copy full emails/account numbers into DLQs and Jira tickets on failure?
28. Design a dashboard separating **source quality** from **quality-evaluation system health**.
29. Write a query counting `OPEN` cases by source and age, separating current state from historical as-of state.
30. List at least eight fields required for a reviewer to reproduce a finding with the same rule on the same raw snapshot.

### 19.5. Suggested Answers

**Questions 1–8:**

- Distinct invalid records: `8+10+5+2=25`.
- FAIL findings: `8×1 + 10×1 + 5×2 + 2×1 = 30`. They differ because 5 records violate **two** rules.
- Invalid record rate `25/1000 = 2.5%`; findings over captured is `30/1000 = 3%` yet **is not** the invalid record rate.
- Opening one case per invalid source record version yields **25 cases**.
- File `v2` needs a **new batch/source object version and new raw record versions**, preserving `v1` with lineage or `supersedes`. Never overwrite old records.
- A blank business key still traces via `source_system + batch_id + object version + locator_type/value + raw evidence ref/checksum`.
- Parse failure lacks trustworthy field-level values; store `CSV_PARSE_FAIL` and rule scope/dependencies for parsed rules without fabricating amounts.
- If manifest `expected=1,200` and `captured=1,000`, there is a **source coverage gap of 200** on counts; **2.5% is only over captured**. Do not claim an error rate for the whole expected source while 200 records never arrived.

**Questions 9–14:**

- Error envelope needs `source_system`, `source_batch_id`, `source_object_ref/version`, `locator_type/value`, `record_version_id`, `raw_evidence_ref`, `evaluation_run_id`, `rule_id/version`, `reason_code`, `field_path`, `observed/expected/delta + unit`, `evidence_ref`, `as_of`, `evaluated_at`, `outcome`, and `owner/case_id`; protect PII separately.
- `order_id` can be wrong, blank, or duplicated; `line_number` repeats across files and shifts if parsers disagree on record ordinals.
- Unauthorized users must be **denied access to raw**, not handed raw via an error URL or message; provide only permitted metadata.
- Rule failure reason remains `AMOUNT_MISMATCH` in the old run; verified root cause may be **`VALIDATION_RULE_BUG_MISSING_TAX_COMPONENT`**, not a producer defect.
- When policy changes, create a new rule/version/run and retain historical findings from the old run, with decision supersession if needed.
- `event_at` uses the verified business occurrence time per contract. `source_sent_at` and `evaluated_at` serve other purposes and do not silently substitute.

**Questions 15–22:**

- Kafka-layer idempotency relies on **cluster/topic/partition/offset + source namespace/version** and stable raw identity; run/rule/version extend the findings dedupe key.
- Raw and metadata/quarantine must be durable per contract; outbox events are written in the same DB transaction as the case, then published idempotently by workers; source offsets/checkpoints are committed only after safe durability.
- Conflicts sharing a key with differing checksums/evidence require **`CONFLICTING_RESULT`** and investigation, never silent ignore.
- A new correction with the same business key is a **different raw version**, linked via `dq_remediation_links` to the case and old source version.
- Use optimistic version/CAS transactions or row locks; only one transition matching the prior state/version succeeds.
- Recheck with amount PASS yet FK FAIL means the data product is not yet valid; continue handling under full policy.
- `REVIEW_REQUIRED` means unverified defect; `REFERENCE_NOT_READY` means authoritative source unavailable; `EVALUATION_ERROR` means engine failed. Never inflate invalid source counts with the latter two.
- Entire missing source period → **batch/partition incident**, never fabricate raw records.

**Questions 23–30:**

- `120/10,000 = 1.2%` invalid record rate; `185/120 ≈ 1.54` findings per invalid record.
- Rising findings after validator rollout can stem from **rule versions, field definitions, classification, or actual source errors**. Run shadow comparisons/rule lineage and inspect the source.
- Grouped incident needs `incident_id, source_system, source_batch/partition, producer_version, rule_id/version, reason_code, business_window, affected_record_count, findings_count, evidence_refs, owner, severity, state`.
- When raw expires under retention, report `EVIDENCE_EXPIRED`, limit replayability, do not promise reproduction, and never restore against policy.
- Raw containing PII stays in restricted stores; DLQs/tickets should hold only source/evidence refs, error codes, and minimal permitted metadata.
- Dashboards should separate `FAIL/invalid/quarantine/source coverage` from `EVALUATION_ERROR/retry/ref-not-ready/processing latency`.
- SQL in Section 16.2 measures current backlog; to count OPEN cases at a historical cutoff, replay audit events/snapshot history instead of current state.
- Minimum fields needed: `raw_ref + immutable version/checksum, source batch/locator, record_version_id, evaluation_run_id, rule_id/version, reference_snapshot/as_of, normalized feature/parser version, evidence/reason, policy scope`.

## 20. Checklist for Implementing Invalid Data Storage

- [ ] Defined **intended usage**, data products, error types to retain, and risk levels under `DATA_QUALITY`.
- [ ] Defined **source grain/unit**: record, retry attempt, logical order, file, partition, or batch.
- [ ] Have an **expected manifest** and qualified source snapshot; not just successfully parsed row counts.
- [ ] Record `source_system`, `source_batch_id`, object/topic/table, version, locator, and source timestamps.
- [ ] Never use business key alone as raw error key; that key itself may be the defective field.
- [ ] Preserve **immutable raw evidence refs** or change history, checksums, and parser/schema versions.
- [ ] Verify evidence refs are retrievable under proper permissions within approved retention windows.
- [ ] Distinguish **rule FAIL reason**, **root-cause hypothesis**, **verified root cause**, and **remediation action**.
- [ ] Use an owned/versioned `reason_code` taxonomy, not free-form strings alone.
- [ ] Allow **many findings** per raw version; each finding specifies run, rule/version, field path, and evidence.
- [ ] Separate outcomes: `PASS, FAIL, REVIEW_REQUIRED, REFERENCE_NOT_READY, EVALUATION_ERROR, NOT_APPLICABLE`.
- [ ] Maintain `expected_rule_manifest`; missing results never default to PASS, and N/A requires scope justification.
- [ ] On parse failure, store errors at the **raw/parser level**; never fabricate field values for downstream rules.
- [ ] Maintain **sample denominators**: expected, captured, eligible, evaluated, distinct invalid, findings, quarantined.
- [ ] Never equate total findings with distinct invalid records; never treat cleaned subsets as input quality rates.
- [ ] Explicitly specify which errors quarantine a record versus block a partition/batch/data product.
- [ ] Maintain **case state** and **append-only audit events** with owner, SLA, reason, and evidence on transitions.
- [ ] Protect concurrent transitions using transactions/CAS/expected state versions.
- [ ] Apply **at-least-once + idempotency**, separating logical runs from attempts and detection keys from business keys.
- [ ] When a dedup key sees a differing payload, raise a conflict instead of skipping via `DO NOTHING`.
- [ ] With queues/DLQs, design outbox/checkpoints to prevent losing records or duplicating cases on retries.
- [ ] Never edit raw directly on correction; create a new version and link `corrected_from/supersedes`.
- [ ] Re-evaluate scope-appropriate rules/gates before setting `RESOLVED_CORRECTED` or publishing fixes.
- [ ] Preserve historical results, reference snapshots, as-of times, and calculations to separate originals from corrections.
- [ ] For missing source periods, log a **batch/partition incident** rather than creating fake records.
- [ ] Limit PII/raw in metadata, DLQs, logs, and tickets; use controlled evidence refs where possible.
- [ ] Enforce separated access for raw/review/approval, access auditing, and lawful retention/erasure.
- [ ] Monitor source-level invalid rates, finding rates, case backlogs, infrastructure errors, and evidence availability separately.
- [ ] Measure and report `event_at,received_at,evaluated_at,as_of,resolved_at` with exact semantics.
- [ ] When comparing batches/runs, preserve `rule_set_version,source_schema_version,producer_version` and assess rule-change impacts.
- [ ] Write tests for missing keys, multi-findings, parse failures, conflict retries, corrections, unresponsiveness, replays, and privacy.
- [ ] Never equate **"case resolved"** with **"original raw had no defect"** or **"data product approved for release"**.

## 21. Key Takeaways

**Storing invalid data properly means storing a complete chain of evidence: source provenance → raw/record version → evaluation run → rules and reasons → handling case → fix/re-evaluation.** An `invalid_count` counter is not enough to investigate; a `"bad data"` string does not prove an error; and dropping failing records from outputs does not improve source quality.

In **`DATA_QUALITY`**, prioritize **traceable source provenance, stable identifiers, structured versioned findings, separating verified defects from inconclusive states, idempotency, and historical auditing**. PostgreSQL anchors sources/findings/cases and accurate denominator metrics; Java produces sourced check results and prevents duplicate writes; and **access control, retention, evidenced remediation, and pre-release revalidation** keep pipelines resilient, transparent, and accurate while handling invalid data.

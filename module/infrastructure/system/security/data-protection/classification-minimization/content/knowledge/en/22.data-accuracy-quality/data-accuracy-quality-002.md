# Data completeness

## 1. Opening scenario: is "missing" data actually an error?

An online learning platform needs to publish a quarterly report of **learners completing courses**. The `learners` table lacks birth dates and phone numbers for many learners. The `assessment_results` table has some records without `score` because the assignments have not been graded yet. Meanwhile, the `completion_summary` report has fewer rows than the `course_completed` events emitted by the learning service.

The development team receives three requests:

1. "Backfill all phone numbers and birth dates so profiles are 100% complete."
2. "Fill score 0 for every `score = NULL` so there is no missing data."
3. "Reconcile completion events to ensure the report does not drop eligible learners."

The first two requests can **increase data protection risk and distort results**. If phone numbers/birth dates are unneeded for enrollment or statistics, their absence may reflect **proper minimization**. If an assignment is ungraded, a non-existent score is a valid business state; filling 0 turns "unknown" into "graded with 0 points."

Only the third request directly touches **data completeness** risk: are all the results **expected to be present** actually included for a truthful report? An event may have been dropped, wrongly filtered out, delayed, duplicated, or not yet met completion criteria. Simply counting `NULL` cells cannot answer that.

**Data completeness** is the degree to which records, fields, relationships, events, or time periods **expected and required for a defined purpose** are actually present in usable form. "Complete" always requires an **expected set, evaluation timestamp, business state, and acceptance criteria**.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Data completeness** lesson belongs to the **Accuracy and quality** chapter. It supports designing policies for inventory, classification, and minimization—from purpose definition to controlling sharing, masking, retention, deletion, logs, copies, and test data across the lifecycle.

### Learning objectives

After this lesson, learners can:

1. Distinguish **data completeness**, **accuracy**, **validity**, **consistency**, **freshness**, **uniqueness**, and **integrity**.
2. Define the **expected dataset** by purpose, conditions, and time, rather than demanding "every field must be populated."
3. Recognize **missing**, **not applicable**, **not collected intentionally**, **not yet available**, **withheld**, **deleted by policy**, **invalid**, and **unknown**.
4. Calculate and interpret completeness rates for fields, records, events, entities, periods, and relationships using proper denominators.
5. Design **conditional requiredness**, data contracts, quality rules, quality gates, and late-arriving data handling.
6. Reconcile source–target pipelines, CDC/event streams, aggregations, exports, and lineage without duplicating unnecessary personal data.
7. Build SQL, Java/Spring Boot, and DataFrame checks accounting for business states, permissions, and access control.
8. Protect privacy when measuring quality, without "curing missingness" by forcing extra collection or fabricating dummy values.
9. Plan investigation, measurement, and testing of completeness for learning reports, support data, and derived data.

## 2. What does data completeness mean in data quality?

### 2.1. Not synonymous with other quality dimensions

| Quality dimension | Key question | Example in the learning platform |
| --- | --- | --- |
| **Completeness** | Is all required data present? | Do all eligible final results appear in the report? |
| **Accuracy** | Does the value reflect reality or an authoritative source? | Is score 86 the actual graded score? |
| **Validity** | Does the value conform to type, structure, and rules? | Is `score` a valid number within the grading scale? |
| **Consistency** | Do records/sources contradict one another? | Does learner status in reporting match the training service? |
| **Uniqueness** | Are there duplicates? | Was a final result counted twice due to retries? |
| **Timeliness/Freshness** | Is data available soon enough for when it is needed? | Did the course report update final results before cutoff? |
| **Integrity** | Are data and relationships protected from unauthorized loss/modification? | Were records altered in score or dropped in transit? |
| **Lineage/Traceability** | Are source, transformations, and version known? | Can aggregate counts be traced to period, source, and rule version? |

A `score=100` field can be **present** yet not **accurate** if the real score is 80. Conversely, a true score of 80 in the source that fails to reach the report creates a **record completeness** problem at the target. A properly formatted email does not prove the address exists or was authorized for collection.

### 2.2. "Complete per requirements" rather than "everything populated"

A course enrollment form may only need `account_ref` and `course_id`. If payment uses an external provider flow, the app may only need `payment_reference` and `payment_status`, without collecting card numbers. A technical support record may need `ticket_ref` and `safe_error_code`, without copying request bodies or passwords.

In these scenarios, **the absence of unnecessary fields is the right state**. Completeness must be designed alongside **purpose limitation and data minimization**, rather than using a "100% phone number coverage" KPI to coerce users into providing unjustified data.

### 2.3. Units of evaluation can differ

Completeness can be measured at multiple levels:

- **Field/attribute:** whether a required field holds a proper value on eligible records.
- **Record:** whether an expected object/event has a record at the source or target.
- **Entity:** whether the required set of attributes for an entity is sufficient for its current state.
- **Relationship:** whether links between records exist when the workflow requires them.
- **Dataset:** whether source sets/partitions/tenants/periods cover the declared scope.
- **Pipeline:** whether valid source records reach the target within the processing window.
- **Temporal:** whether required cycles, days, hours, or snapshots are present for the purpose.
- **Lineage/governance metadata:** whether source, owner, label, version, and purpose are sufficient for safe use/sharing.

Do not combine rates across different levels into a single overall number without defining weights and conditions.

## 3. Missingness states: do not collapse everything into a single NULL

### 3.1. State and action table

| State | Meaning | Potentially appropriate handling |
| --- | --- | --- |
| `PRESENT` | Value exists in the field/scope under review | Check validity and accuracy separately |
| `MISSING_REQUIRED` | Missing data that ought to be present | Alert, retry, fix at source, quality gate |
| `NOT_APPLICABLE` | Field does not apply to this record | Exclude from completeness denominator |
| `NOT_COLLECTED_BY_DESIGN` | Intentionally uncollected per minimization | Do not treat as a defect |
| `NOT_YET_AVAILABLE` | Occurrence time not yet reached | Wait for milestone, do not fill fake values |
| `WITHHELD_BY_POLICY` | Data exists at source, but consumer lacks permission | Do not demand recipient collect more |
| `DELETED_BY_POLICY` | Data deleted per retention/rights appropriately | Do not re-collect or restore unlawfully to meet metrics |
| `REDACTED/MASKED` | Content-reduced representation per permissions | Evaluate completeness on authorized view, not raw |
| `INVALID` | String/value present but fails rules | Log validity issue; depending on rule, treat as unusable |
| `UNKNOWN` | Cause not yet sufficiently determined | Classify cause before fixing |
| `LOST_IN_TRANSIT` | Present at source, missing in transit/target | Pipeline reconciliation, controlled replay |
| `ARRIVED_LATE` | Arrived after closing window | Backfill/restate rules and audit |

Systems do not necessarily have to use these exact enums; this is a learning and governance model. What matters is **not collapsing distinct states into a single default value**.

### 3.2. Distinguish NULL, empty, zero, and not present

Suppose:

```json
{
  "learnerRef": "L-101",
  "score": null,
  "attemptCount": 0,
  "feedback": "",
  "gradingStatus": "PENDING"
}
```

- `score = null` may be valid because grading is pending.
- `attemptCount = 0` is **meaningful information**, not a missing value.
- `feedback = ""` may mean no comments yet, or a rule violation if graded and feedback is mandatory.
- If the `certificateIssuedAt` key does not exist, it may be because no certificate has been issued yet; clear rules are needed rather than assuming an error.

**Do not:** run `COALESCE(score, 0)` in all score calculations if `NULL` means ungraded; a genuine 0 becomes indistinguishable from no result yet.

### 3.3. Missing not at random

Missing data can be **non-random**. For example:

- Learners skip optional surveys.
- Learners on weak networks frequently drop video-watched events.
- Users opting out of a tracking category lack an analytics identifier.
- Access-restricted users are excluded from BI exports.

Therefore, calculations over remaining records can suffer **selection bias**; never assume missing records share the same distribution as present ones. Analyzing missingness causes and data accountability is a vital part of completeness.

### 3.4. Do not use completeness as an excuse to bypass permissions

If an instructor report omits learner emails due to field-level access policy, the reporting team must not conclude "missing email—grant SELECT permission" when the purpose is solely scores. Completeness of an **authorized view** must be measured against **that view's contract**, not compared to the full source schema.

## 4. Defining the right denominator: what is actually expected

### 4.1. Field completeness rate

For a field `f` across eligible records `E`, define:

\[
C_f = \frac{\#\{r \in E : f(r)\ \text{is present and usable per rules}\}}{\#E}
\]

Where:

- `E` is the set of records where the field **must exist** in the current state/purpose.
- "Present and usable" must be defined: `NOT NULL` may be insufficient when empty strings, whitespace, or sentinel values count as missing.
- Records that are `NOT_APPLICABLE` or intentionally uncollected per policy must be **handled per contract**, not automatically placed in the denominator as errors.
- If `#E = 0`, the ratio is **not applicable/undefined**—do not automatically assign 100% or 0%.

**Example:** Out of 240 `FINALIZED` submissions, 235 have a valid `score` per rules. `C_score = 235/240 ≈ 97.92%`. The 60 `PENDING` submissions are excluded from the denominator for the rule "graded submissions must have a score."

### 4.2. Record-level completeness

\[
C_{\text{record}}=\frac{\#\text{expected units with a valid record at target}}{\#\text{expected units}}
\]

Units must be clear: learner, submission, unique event, certificate, or `(tenant, course, term, learner)` tuple. **Row counts** can mislead when duplicates exist: a target can have 100 rows while missing 10 events and receiving 10 duplicates of others.

### 4.3. Completeness across required attribute sets

If a record has a state-dependent set of required fields `R(r)`, one can measure:

\[
C_{\text{required fields}} = \frac{\sum_r \#\{f\in R(r):f(r)\text{ is usable}\}}{\sum_r \#R(r)}
\]

This is the rate of **required cells** satisfied, not the rate of complete records. A record missing one of ten fields might score 90% at cell level yet remain **invalid for certificate issuance** if that field is critical.

### 4.4. Period / time-window completeness

Suppose a system generates daily reports. Across 30 expected days, the pipeline fails to produce reports for 2 days. `28/30` measures **day coverage** (if every day requires output), without proving record completeness **within** those 28 days.

### 4.5. Set thresholds by criticality and obligations

| Data | Potential quality rule |
| --- | --- |
| `certificate_ref` of an `ISSUED` certificate | Cannot be missing for records permitted to be published |
| `score` of a `FINALIZED` submission | Must be present per workflow; absence can block certificate issuance |
| Completion event count for term-end reconciliation | Thresholds per SLA, lateness window, evidence, and reconciliation |
| `phone` in an online learning account | Can be completely optional if unused |
| `birth_date` of a learner | Must not be forced just to increase "completeness" |
| `tracking_id` of users opting out of analytics | Intentionally absent; not treated as missing under disallowed analytics rules |

Do not apply a single 100% threshold to all data. Conversely, for states with significant legal/business effect, even a single missing required field on one record can block a specific action.

## 5. Conditional completeness: when is it required?

### 5.1. State-machine-based rules

A learning result record may transition through:

```mermaid
flowchart LR
    D["DRAFT / unsubmitted"] --> S["SUBMITTED"]
    S --> G["GRADING"]
    G --> F["FINALIZED"]
    F --> C["CERTIFIED if eligible"]
    G --> R["RETURNED_FOR_REVISION"]
    R --> S
```

Field requirements change by state:

| Field | `DRAFT` | `SUBMITTED` | `GRADING` | `FINALIZED` | `CERTIFIED` |
| --- | --- | --- | --- | --- | --- |
| `learner_ref` | Once record created | Required | Required | Required | Required |
| `submission_ref` | May not exist yet | Required | Required | Required | Required |
| `submitted_at` | Not applicable | Required | Required | Required | Required |
| `score` | Not applicable | Not applicable | May not exist yet | Required | Required |
| `finalized_at` | Not applicable | Not applicable | Not applicable | Required | Required |
| `certificate_ref` | Not applicable | Not applicable | Not applicable | May not exist yet | Required |

This is an illustrative workflow. Organizations must define actual states, required fields, exceptions, and transitions. Do not use this table to force collection of unrelated personal data.

### 5.2. Required-if instead of required-always

Example rules:

```text
IF result.status = FINALIZED
THEN score IS PRESENT AND finalized_at IS PRESENT

IF result.status = CERTIFIED
THEN certificate_ref IS PRESENT
     AND issuance_timestamp IS PRESENT

IF result.status = DRAFT
THEN score IS NOT REQUIRED

IF notification_channel = EMAIL AND delivery_requested = TRUE
THEN approved_contact_route MUST BE AVAILABLE
     -- Not necessarily sending raw email to the service caller.
```

"Available" does not necessarily mean raw values exist in every service. A notification service can deliver via `account_ref` without the caller being authorized to read the email address.

### 5.3. Required rules must align with permissions

If a principal may only view aggregates, they must not demand source datasets add identifiers to achieve report completeness. Rules are evaluated at a **stage authorized to process**, emitting check results or safe aggregates without transferring raw PII to unauthorized units.

### 5.4. Optional fields can be complete by design

A profile lacking `secondaryPhone` when the user did not supply one can be entirely compliant. KPIs should measure:

- `optional_field_coverage` if there is a specific business purpose and valid usage permission;
- **never** label it a "40% quality failure" as if everyone ought to supply more data.

Do not use coercive red indicators/warnings in UI to pressure users into revealing unnecessary fields.

## 6. Measuring completeness without sacrificing correctness

### 6.1. Missing value differs from invalid value

Examples:

| Value | Missing? | Valid? | Notes |
| --- | --- | --- | --- |
| `score = NULL` when `PENDING` | No per conditional rule | N/A | Valid state |
| `score = NULL` when `FINALIZED` | Yes | Insufficient to publish result | Needs investigation |
| `score = 0` when `FINALIZED` | No | Potentially valid | Do not replace 0 with NULL |
| `score = 120` on 0–100 scale | No | No | Validity error; may count as "unusable" if defined |
| `email = ""` in optional field | Not required | Per contract | Do not coerce collection |
| `course_id = ""` on finalized record | Potentially missing per rule | No | Empty string is not a valid ID |
| `learner_ref = "L-101"` pointing wrongly | Present | Potentially bad referential integrity | Presence count is insufficient |

Report **missingness** and **invalidity** separately to avoid conflating root causes. A "usable completeness" metric can be added when clearly defined to include validity conditions.

### 6.2. Do not replace NULL with fake business values

Anti-patterns:

```sql
-- Wrong in many workflows: turns ungraded into score 0.
SELECT COALESCE(score, 0) AS score
FROM assessment_results;
```

```text
if email is missing then create fake_email = "unknown@example.com"
if completed_at is missing then completed_at = now()
if birth_date is missing then birth_date = "2000-01-01"
```

These practices may raise `NOT NULL` rates yet **degrade accuracy, mislead audits, or harm learners**. If a default is needed, it must carry formal approved semantics (e.g., `attempt_count=0` before any attempt), not be used to "pretty up" metrics.

### 6.3. Imputation only where justified

In statistical analysis, **imputation** (estimating missing values) may sometimes be used with transparent methodology, assumptions, and bias testing. Estimated values **do not become true observed data**; flag them as `imputed` and never use imputed scores to auto-issue certificates or substantiate legal bases.

In operational workflows with direct impact, missing required info should generally lead to **pending/review/retry**, not filling averages.

## 7. Designing a data completeness contract

### 7.1. Components of a quality rule

| Component | Meaning |
| --- | --- |
| `rule_id` | Stable identifier for the rule |
| `owner` | Person/role accountable for business/quality |
| `purpose_id` | Purpose making the field/record expected |
| `source/target` | Dataset, stream, version, and location |
| `eligible_population` | Which records must be evaluated |
| `expected_fields` | Which fields are required per state |
| `missing_semantics` | Defines `NULL`, blank, not applicable, withheld |
| `completeness_unit` | Cell, record, entity, event, period, relationship |
| `time_window` | When to measure and how long to wait for late data |
| `threshold` | Acceptance level, rationale, and failure consequence |
| `severity/action` | Monitor, review, retry, quarantine, block publish |
| `data_categories` | Labels and sensitivity of data used in checks |
| `evidence_retention` | What to store to prove checks ran without exposing raw data |

### 7.2. Illustrative YAML rule

```yaml
data_completeness_contract:
  contract_id: final-grade-completeness-v1
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner: assessment-data-owner
  purpose_id: publish_authoritative_final_grade
  dataset_ref: assessment-results-v4
  classification: CONFIDENTIAL
  eligible_population:
    where:
      grading_status: FINALIZED
      tenant_scope: server_authorized
      term_scope: approved_reporting_term
  required_fields:
    - learner_ref
    - course_ref
    - final_score
    - finalized_at
    - grading_rule_version
  not_required_when:
    - grading_status: DRAFT
    - grading_status: PENDING
  missing_semantics:
    null: MISSING_IF_REQUIRED
    score_zero: VALID_VALUE
    redacted_for_unauthorized_recipient: NOT_A_SOURCE_DEFECT
  target:
    unit: eligible_finalized_result
    required_completeness: 1.0
  failure_action: BLOCK_CERTIFICATE_PUBLICATION_AND_REVIEW
  monitoring:
    emit_aggregated_counts_only: true
    no_raw_submission_content: true
  evidence_retention_ref: grade-quality-audit-lifecycle
  review_triggers:
    - schema_changed
    - grading_state_machine_changed
    - scoring_policy_changed
    - data_access_scope_changed
```

This is a **conceptual contract** for learning, not ready-to-run config for a specific library. The `required_completeness: 1.0` value illustrates **not issuing final results when key fields are missing**; do not apply a 100% threshold to every dataset or purpose.

### 7.3. Contracts must define what must not be collected

A good quality rule not only lists required fields but also records fields **unneeded or disallowed for this purpose**, preventing completeness metrics from incentivizing over-collection.

```yaml
course_completion_reporting:
  purpose_id: count_finalized_learners_per_course
  required_dependencies:
    - tenant_id
    - course_id
    - term_id
    - learner_ref
    - finalized
    - completed
  output_fields:
    - course_id
    - period
    - completed_count
  do_not_collect_for_this_job:
    - learner_email
    - phone
    - birth_date
    - identity_document_ref
    - authentication_secret
    - support_notes
```

`learner_ref` may be needed in a restricted processing zone for deduplication, yet omitted from outputs. A job wishing to export emails must have a **separate purpose and permission**, never citing "completeness reporting" to add fields.

## 8. SQL: checking conditional field completeness

### 8.1. Counting eligible and missing records

PostgreSQL example or SQL dialect supporting `FILTER`:

```sql
SELECT
    COUNT(*) AS finalized_results,
    COUNT(*) FILTER (
        WHERE final_score IS NOT NULL
          AND finalized_at IS NOT NULL
          AND grading_rule_version IS NOT NULL
    ) AS complete_results,
    COUNT(*) FILTER (
        WHERE final_score IS NULL
           OR finalized_at IS NULL
           OR grading_rule_version IS NULL
    ) AS incomplete_results
FROM assessment_results
WHERE tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id
  AND grading_status = 'FINALIZED'
  AND course_id IN (:server_authorized_course_ids);
```

`verified_tenant_id` and `server_authorized_course_ids` must come from trusted authorization. If the course set is empty, the query runner must handle it explicitly per deny/empty rules rather than dropping the filter.

### 8.2. Calculating ratios, handling a zero denominator

```sql
WITH eligible AS (
    SELECT final_score,
           finalized_at,
           grading_rule_version
    FROM assessment_results
    WHERE tenant_id = :verified_tenant_id
      AND term_id = :approved_term_id
      AND grading_status = 'FINALIZED'
),
summary AS (
    SELECT
        COUNT(*) AS eligible_count,
        SUM(
            CASE
                WHEN final_score IS NOT NULL
                 AND finalized_at IS NOT NULL
                 AND grading_rule_version IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS complete_count
    FROM eligible
)
SELECT
    eligible_count,
    complete_count,
    CASE
        WHEN eligible_count = 0 THEN NULL
        ELSE 1.0 * complete_count / eligible_count
    END AS completeness_ratio
FROM summary;
```

This illustrative query assumes query permissions have verified tenant and term scope. For multi-tenant jobs, enforce course/unit scope directly at the source. `NULL` when the denominator is 0 means **no eligible population exists to evaluate**, not 0% or 100%.

### 8.3. Empty strings do not mean content is present

```sql
SELECT
    COUNT(*) AS eligible_count,
    SUM(CASE
        WHEN course_ref IS NOT NULL
         AND TRIM(course_ref) <> ''
        THEN 1 ELSE 0
    END) AS course_ref_present_count
FROM assessment_results
WHERE grading_status = 'FINALIZED'
  AND tenant_id = :verified_tenant_id;
```

`TRIM` is only a basic check. If values like `"N/A"`, `"UNKNOWN"`, or `"-"` are used as placeholders, the contract must specify when they count as missing without arbitrarily excluding valid values.

### 8.4. Separating missing and invalid

```sql
SELECT
    COUNT(*) FILTER (WHERE final_score IS NULL) AS missing_score,
    COUNT(*) FILTER (
        WHERE final_score IS NOT NULL
          AND (final_score < 0 OR final_score > 100)
    ) AS invalid_score
FROM assessment_results
WHERE grading_status = 'FINALIZED'
  AND tenant_id = :verified_tenant_id
  AND term_id = :approved_term_id;
```

This example assumes a 0–100 scale. If an organization uses another scale or rubric with special values, adjust the rule accordingly. **Never conflate missing errors with invalid-value errors.**

### 8.5. Constraints at the source

Some invariants can be encoded as database constraints:

```sql
-- Illustrative PostgreSQL; syntax and enforcement depend on DBMS.
ALTER TABLE assessment_results
ADD CONSTRAINT finalized_requires_score
CHECK (
    grading_status <> 'FINALIZED'
    OR (
        final_score IS NOT NULL
        AND finalized_at IS NOT NULL
        AND grading_rule_version IS NOT NULL
    )
);
```

This is not a statement to run immediately in production: existing data, schemas, transactions, migrations, and states must be inspected first. Database constraints block one class of errors, yet do not by themselves prove record completeness in pipelines or report counts.

## 9. Record completeness: finding missing records requires an expected set

### 9.1. Why counting source and target rows is not enough

Suppose the source has 1,000 events and the target has 1,000 rows. The target might be **missing 20 events** while **receiving 20 duplicates of others**. Comparing `COUNT(*)` still yields 1,000/1,000, yet completeness by event key fails.

Define:

- Expected unit: `event_id`, `assessment_ref`, or unique business key.
- Eligibility condition: status, period, tenant, not cancelled or lawfully deleted.
- Snapshot/watermark: has the source window closed?
- Duplicate/retraction: should a replayed or retracted event still be counted?

### 9.2. Reconciling via source–target keys

```sql
-- Illustrative query: uses only keys needed for reconciliation.
WITH expected AS (
    SELECT DISTINCT event_id
    FROM source_completion_events
    WHERE tenant_id = :verified_tenant_id
      AND event_time >= :window_start
      AND event_time < :window_end
      AND event_state = 'ACCEPTED'
),
observed AS (
    SELECT DISTINCT source_event_id AS event_id
    FROM reporting_ingest_events
    WHERE tenant_id = :verified_tenant_id
      AND event_time >= :window_start
      AND event_time < :window_end
      AND ingest_state = 'APPLIED'
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(o.event_id) AS observed_expected_events,
    COUNT(*) - COUNT(o.event_id) AS missing_events
FROM expected AS e
LEFT JOIN observed AS o
  ON e.event_id = o.event_id;
```

Note: this query measures **expected events seen at target**, not events outside the expected set. Add an `unexpected/orphan` check via reverse join where needed. Target `event_time` must share equivalent semantics (event time, not processing time); otherwise adjust window logic accurately.

### 9.3. Reconciling when copying personal identifiers is disallowed

A system can reconcile inside a restricted zone, then emit only:

```json
{
  "windowRef": "2026-Q4-course-completion",
  "expectedEvents": 1000,
  "observedExpectedEvents": 998,
  "missingEvents": 2,
  "unexpectedEvents": 0,
  "status": "REVIEW_REQUIRED"
}
```

Simulated figures. No need to push `learner_id` lists or raw event payloads onto public dashboards. If tracing the two missing keys is needed, do so inside an investigation zone with proper permissions, auditing, and retention.

### 9.4. Choosing an independent expected source

If both "expected" and "observed" come from **the same target table**, the measurement cannot detect data lost before the target. An expected set can come from an authoritative business source, reliable outbox, ledger, or partition manifest—though you must still evaluate whether those sources themselves can drop or duplicate records.

There is no naturally "perfect counter." Disclose **assumptions and blind spots** of the measurement.

### 9.5. Completeness and uniqueness are a paired check

A good check typically reports:

| Metric | Meaning |
| --- | --- |
| `expected_unique` | Expected valid source units |
| `observed_unique` | Unique target units |
| `matched_unique` | Expected units found |
| `missing_unique` | In source but missing at target |
| `unexpected_unique` | At target but not in expected source set |
| `duplicate_count` | Extra records due to duplicate keys/ingestion |
| `late_count` | Arrived late relative to SLA |
| `excluded_by_policy_count` | Records excluded with valid basis/policy, reported separately |

Do not treat every record "absent from target" as a data-loss defect if retention, deletion, or purpose filtering excluded it intentionally.

## 10. Completeness across ETL/CDC/event-driven pipelines

### 10.1. An event is not simply a report row

In event-driven systems:

```mermaid
flowchart LR
    APP["Learning service"] --> OUTBOX[("Transactional outbox / source ledger")]
    OUTBOX --> BROKER["Broker / CDC"]
    BROKER --> CONSUMER["Consumer: validate + dedup + transform"]
    CONSUMER --> DB[("Reporting store")]
    DB --> AGG["Aggregate/quality gate"]
    AGG --> REPORT["Published report"]
    CONSUMER --> DLQ[("Authorized DLQ / retries")]
    OUTBOX --> REC["Reconciliation by manifest/keys"]
    DB --> REC
```

An event may be duplicated by retries, rejected due to schema, delayed, lost due to pipeline errors, or retracted by another event. Completeness must measure the **settled set of valid events**, not simply demand equal row counts at every layer.

### 10.2. Time windows, watermarks, and eventual consistency

At report time 09:00, an 08:58 event may still sit in a queue en route to the target. If the SLA allows 10-minute latency, checking at 09:00 can mark it **pending**, not declare an error.

Define:

- `event_time` vs. `ingest_time`.
- Business window, e.g., quarter/term.
- Watermark or source close timestamp.
- Allowed lateness.
- Reopen/restate rules if late events arrive.
- Report versions and adjustment history.

An early report may be **provisional**; when closing a period, declare cutoff milestones and restatement procedures when reconciliation uncovers missing items.

### 10.3. Retries and idempotency

Retries can improve completeness during transient failures, yet non-idempotent handling creates duplicates and inflated counts. Use `event_id`/`business_key` and application state to deduplicate. Storing dedup keys must be reviewed for labels, purpose, and retention; never dump full personal payloads into logs just to debug retries.

### 10.4. DLQs are not "completed data"

A record in a dead-letter queue may be:

- **Received at ingress**, yet **absent from the reporting store**.
- Rejected as invalid.
- Undecodable under the schema.

Do not mark processing complete merely because the record exists in another queue. Assign an owner, error reason, controlled retry/triage, retention limit, and closure evidence. Also do not retain DLQs containing PII indefinitely in pursuit of "100% data retention."

### 10.5. Event retractions and deletion

A `course_completed` event may be corrected/retracted upon regrading. Completeness of a **final-state** report does not require "every historical event still counted"; apply proper compensating-event or data-versioning semantics. Policy-driven deletion may also cause a record to legitimately cease existing. All reconciliations must recognize these transitions so they do not demand restoring data that should not be kept.

## 11. Completeness of relationships and reference data

### 11.1. Referenced record missing

An `assessment_results` record has a `course_id` pointing to a course that was wrongly deleted or moved across environments. `course_id` itself is not `NULL`, yet the relationship is incomplete.

Example orphan check within valid scope:

```sql
SELECT COUNT(*) AS orphan_result_count
FROM assessment_results AS r
LEFT JOIN courses AS c
  ON c.tenant_id = r.tenant_id
 AND c.course_id = r.course_id
WHERE r.tenant_id = :verified_tenant_id
  AND c.course_id IS NULL
  AND r.grading_status = 'FINALIZED';
```

The query must distinguish truly lost keys from **records hidden by permissions/retention** or versioned keys. If `courses` has valid soft-deletes, an appropriate reference source may be needed to resolve historical quality without reopening personal data.

### 11.2. Workflow-based relationship completeness

| Expected relationship | When required | Error outcome if absent |
| --- | --- | --- |
| Enrollment → Course | Once enrollment is confirmed | Orphan enrollment |
| Assessment → Learner ref | Once submission is accepted | Cannot attribute result to right person |
| Finalized result → Grading rule version | Upon releasing final score | Cannot explain/audit score |
| Issued certificate → Verified issuance record | While certificate is valid | Certificate lacks issuance evidence |
| Payment completed → Ledger reference | Once payment status is recorded | Cannot reconcile |
| Deleted source → Deletion event/lineage handling | Upon deletion completion | Risk of copies resurfacing |

Not every relationship requires joining raw PII to verify. Use reference keys and aggregates within authorized zones.

### 11.3. Optional schemas and referential integrity

Do not turn every optional relationship into a mandatory foreign key just to silence warnings. For instance, a learner may lack a certificate simply because they have not finished yet. Foreign keys and business constraints must reflect actual state and semantics.

## 12. Data contracts at API input and Spring Boot

### 12.1. Purpose-scoped required requests

A course enrollment API may require `courseId` and derive `accountId` from the security context, without forcing clients to send email/phone. Example:

```java
package com.example.learning.enrollment;

import jakarta.validation.constraints.NotBlank;

public record EnrollInCourseRequest(
        @NotBlank String courseId
) {}
```

Here `@NotBlank` validates `courseId`, **not** unrelated personal data. The server must verify the caller has enrollment permission and the course exists/is open; validation does not replace authorization or consistency.

### 12.2. State-based conditional validation

A command transitioning a result to `FINALIZED` requires score and rule version:

```java
package com.example.learning.grading;

import java.math.BigDecimal;
import java.time.Instant;

public record GradeTransition(
        String assessmentRef,
        GradeState targetState,
        BigDecimal finalScore,
        Instant finalizedAt,
        String gradingRuleVersion
) {}

enum GradeState {
    DRAFT, SUBMITTED, GRADING, FINALIZED
}

final class GradeTransitionValidator {
    static void validate(GradeTransition command) {
        if (command == null || command.assessmentRef() == null
                || command.assessmentRef().isBlank()) {
            throw new IllegalArgumentException("assessmentRef is required");
        }
        if (command.targetState() == null) {
            throw new IllegalArgumentException("targetState is required");
        }
        if (command.targetState() == GradeState.FINALIZED) {
            if (command.finalScore() == null
                    || command.finalizedAt() == null
                    || command.gradingRuleVersion() == null
                    || command.gradingRuleVersion().isBlank()) {
                throw new IllegalArgumentException(
                        "Finalized grade requires score, time and rule version");
            }
        }
    }
}
```

This illustrates **state-based requiredness**; it omits authorization, score-range checks, valid state transitions, clock synchronization, idempotency, or persistence transactions. Real Spring Boot projects must integrate appropriate services, security contexts, and database constraints.

### 12.3. Do not trust caller input for quality gates

Client-sent `status=FINALIZED` does not prove an instructor graded the submission. State transitions require valid authority, workflow checks, authoritative sources, and required conditions. Do not let callers fill `score=0` just to pass validation when no real score exists.

### 12.4. API response completeness and field-level access

An instructor endpoint might return only:

```json
{
  "learnerDisplayCode": "L-101",
  "courseCode": "C-07",
  "gradingStatus": "FINALIZED",
  "score": 86
}
```

Under this contract, **the absence of email in the response is not a defect**. Output completeness checks only verify authorized and required fields. `learnerDisplayCode` can still link to a learner, so restrict role/course/tenant access accordingly.

## 13. Completeness in aggregations and reporting

### 13.1. Do not confuse incomplete data with incomplete computation

A `completed_count` report can be short because:

- A source event has not entered the pipeline yet.
- The query filtered `term_id`/`course_id` wrongly.
- Counting attempts instead of unique learners.
- An `INNER JOIN` with a missing reference table dropped records.
- Grouping dropped groups with `NULL` or zero-data entries.
- The report ran before cutoff.
- The report runner only had permission to view certain courses, restricting results.

Specifically, **row-level authorization** may intentionally exclude out-of-scope data. A correct report for actor A need not contain every course across the entire system.

### 13.2. Term completion report pattern

```sql
WITH authorized_results AS (
    SELECT
        r.course_id,
        r.learner_ref,
        r.completed
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:server_authorized_course_ids)
      AND r.grading_status = 'FINALIZED'
      AND r.is_effective_result = TRUE
)
SELECT
    course_id,
    COUNT(DISTINCT CASE
        WHEN completed = TRUE THEN learner_ref
    END) AS completed_learners
FROM authorized_results
GROUP BY course_id;
```

Assumes `is_effective_result` is governed so each learner has at most one effective result per course/term. If completion records are missing at the source, a logically sound query still yields an undercounted report. Reconcile against authoritative sources or term manifests.

### 13.3. Do not declare "100% complete" from one side alone

A data warehouse can count its own `COUNT(*)`, find zero `NULL`s, and claim completeness. That **does not prove** all source data arrived, no learners were dropped in joins, or post-term edits are reflected. Separate checks are needed for:

1. Field completeness in existing records.
2. Record completeness against the expected set.
3. Period/partition completeness.
4. Transformation completeness (no erroneous filtering).
5. Permission/metadata completeness so recipients can use data properly.

### 13.4. Completeness and privacy-preserving suppression

A public report may **intentionally suppress very small groups** to prevent individual inference. Do not label suppressed rows as pipeline errors; reports should indicate **coverage, suppressed_count, or appropriate status** within allowed scope rather than exposing PII to fill gaps.

If an auditor is authorized to receive finer detail, design a separate contract and channel instead of removing suppression on public sites.

## 14. Quality gates: warn, block, or publish provisionally?

### 14.1. Four common actions

| Action | When appropriate? | What to avoid |
| --- | --- | --- |
| **MONITOR** | Low-criticality fields, known fluctuations | Long-term ignoring of rising errors |
| **WARN/REVIEW** | Uncertain if error or approaching cutoff | Prematurely marking FAILED |
| **RETRY/RECONCILE** | Pipeline lag, missing batch, network errors | Non-idempotent retries creating duplicates |
| **BLOCK/PENDING** | Missing mandatory conditions for certificates or high-impact decisions | Filling dummy data to pass gate |

No single threshold fits every product. Thresholds must derive from purpose, impact severity, and remediability.

### 14.2. Example batch state machine

```mermaid
flowchart TD
    B["Batch received"] --> C["Validate schema + authorized scope"]
    C --> D{"Contract valid?"}
    D -->|"No"| Q["QUARANTINE / REVIEW"]
    D -->|"Yes"| E["Check expected keys + field completeness"]
    E --> F{"Data complete by watermark?"}
    F -->|"Not yet due"| P["PENDING / RETRY"]
    F -->|"Missing required"| Q
    F -->|"Pass"| G["Aggregate + validate output"]
    G --> H{"Disclosure + policy pass?"}
    H -->|"No"| Q
    H -->|"Yes"| I["Publish approved version + audit"]
    P --> E
```

Illustrative diagram; implementations must manage retry counts, timeouts, idempotency, and processing permissions across every branch. If data must be dropped by policy, do not retain it indefinitely in quarantine.

### 14.3. Grace periods and watermarks

Pipelines frequently receive late data. Measuring missing rates at time `T` without knowing whether the source has closed easily triggers **false alarms**. Define:

- `expected_until`: expected data period.
- `source_commit_watermark`: point confirmed processed by source.
- `target_applied_watermark`: point received by target.
- `allowed_lateness`: wait window threshold.
- `report_state`: `PROVISIONAL`, `FINALIZED`, or `REVISED`.

Watermark information must come from authoritative systems, not client machine clocks.

### 14.4. Assign accountability when a gate fails

A gate reporting two missing records should open a **case with owner and action**: wrong filtering, schema error, recovery from authorized source, or owner confirming the records are no longer expected. Never "fix" it by altering expected counts to match the target without evidence.

## 15. PySpark/DataFrame: counting missingness without expanding processed data

### 15.1. Selecting only columns needed for quality checks

A Spark job reads a results table that also contains profile info. Measuring final-score completeness only needs:

- `tenant_id`, `term_id`, `course_id` to establish scope.
- `grading_status` and `finalized_at` to determine state and conditions.
- `final_score`, `grading_rule_version` to check mandatory fields.

Email, phone number, submission body, and verification documents are unneeded.

```python
from pyspark.sql import functions as F

# verified_tenant_id, approved_term_id, and authorized_course_ids
# must be established beforehand by a trusted authorization system.
source = spark.read.parquet("approved://assessment-results")

eligible = (
    source
    .where(
        (F.col("tenant_id") == verified_tenant_id)
        & (F.col("term_id") == approved_term_id)
        & (F.col("course_id").isin(authorized_course_ids))
        & (F.col("grading_status") == "FINALIZED")
    )
    .select(
        "course_id",
        "final_score",
        "finalized_at",
        "grading_rule_version"
    )
)

checked = eligible.withColumn(
    "is_complete",
    F.col("final_score").isNotNull()
    & F.col("finalized_at").isNotNull()
    & F.col("grading_rule_version").isNotNull()
)

summary = (
    checked
    .groupBy("course_id")
    .agg(
        F.count("*").alias("eligible_count"),
        F.sum(
            F.when(F.col("is_complete"), 1).otherwise(0)
        ).alias("complete_count")
    )
)

result = summary.withColumn(
    "completeness_ratio",
    F.when(
        F.col("eligible_count") > 0,
        F.col("complete_count") / F.col("eligible_count")
    ).otherwise(F.lit(None).cast("double"))
)
```

`approved://` paths and variables are placeholders; this example is not a standalone runnable program. Verify engine, dataset schema, job role, and output destination. `select` narrows the logical intermediate schema, while `where` still processes predicate columns. If the reader parses wide files, logical column projection alone does not prove other data wasn't read at the physical layer.

### 15.2. Do not create quality tables containing full personal records

Anti-pattern:

```python
# Do not export full profiles just to inspect missing scores.
bad_quality_dump = source.where(F.col("final_score").isNull())
bad_quality_dump.write.mode("overwrite").parquet("public://quality-errors")
```

The output can carry all source fields, including sensitive data. Alternatives:

- Aggregate `eligible_count` and `missing_count` by course/term.
- If a list of defective records is needed for remediation, create a **reference-only error queue** in a restricted zone with permissions, purpose, and TTL.
- Do not surface raw source rows on broad-audience dashboards.
- Review the necessity of every field in error tables.

### 15.3. Inspect query plans and cache locations

If Spark caches a source DataFrame before projection, it may retain many irrelevant fields. For sensitive data, consider:

1. Reading only authorized datasets.
2. Filtering scope and selecting needed columns before caching/checkpointing where logic allows.
3. Inspecting `explain` and physical execution for column pruning/predicate pushdown.
4. Protecting shuffle spills, temporary files, and logs.
5. Setting retention limits to purge data after quality checks.

**Quality monitoring itself is data processing**; quality checks are not an exemption to copy all of production.

## 16. Data completeness in unstructured sources

### 16.1. Documents and files can miss "parts", not columns

For PDFs, DOCX, images, audio, and video:

- A file exists yet is missing pages.
- Metadata says 12 pages, yet only 10 parse.
- An appendix was not stored alongside the main document.
- An image crops out an essential region.
- OCR fails to extract text from a scanned page.
- A transcript covers only part of the duration.
- A ZIP archive is missing a file listed in its manifest.
- A document has attachments, yet the publishing pipeline drops them.

"File exists" does not equal "contains all content needed for the purpose." Conversely, **omitting sensitive metadata or unneeded attachments from a published copy** can be valid minimization, not a completeness defect of the public artifact.

### 16.2. Manifest-based completeness

A workflow receives 10 verification documents with an approved manifest. Checks can look like:

```yaml
document_ingest_manifest:
  case_ref: CASE-017
  purpose_id: restricted_verification_review
  expected_artifacts:
    - artifact_type: enrollment_confirmation
      required: true
    - artifact_type: completion_certificate
      required: true
    - artifact_type: additional_identity_proof
      required_when: enhanced_verification_approved
  actual_artifact_refs:
    - DOC-014
    - DOC-015
  document_status: REVIEW_REQUIRED
  audit_policy_ref: restricted-document-quality-evidence
```

This is a conceptual schema. **Do not add identity verification documents just to "hit the count"** when the purpose does not require them and lacks a basis. Manifests should describe expected asset types, not copy personal content.

### 16.3. Checksums only prove one aspect

Checksums/hashes help compare a received file with a sent file or detect byte corruption. However:

- Matching hashes do not prove the source file has all pages/documents.
- Intact bytes do not prove content accuracy.
- A redacted file can differ from the source **by design**.
- Hashes do not replace signatures, provenance, or authorization when source authentication is needed.

Content completeness, transit integrity, and sharing permissions are distinct requirements.

### 16.4. OCR and parser "blanks" may need review, not extra PII collection

When OCR captures only 80% of text regions in a valid document, report the unreadable range and verify via an authorized human if business requires. Never unilaterally send photos/documents to unapproved third-party services just to boost OCR completeness rates.

## 17. Data completeness and data minimization: seemingly conflicting yet complementary

### 17.1. "Sufficient for purpose" is the intersection

**Data minimization** asks: *What can we avoid collecting, using, storing, or sharing?*

**Data completeness** asks: *For the data that is necessary and authorized, is enough present to do the job accurately?*

Both principles can be expressed as:

```text
Required and authorized data
    = data justified by purpose + workflow + permission

Completeness obligation
    = all expected eligible units of required authorized data

Minimization obligation
    = no additional unnecessary data in source, processing,
      telemetry, output, copies and retention
```

A well-designed system neither **lacks critical fields to issue certificates** nor **forces birth date/phone to count completions**.

### 17.2. Three cases not to "fill in"

| Case | Mistake | Proper approach |
| --- | --- | --- |
| Course enrollment not needing phone | Making it required because profiles look "incomplete" | Keep optional or uncollected if no purpose |
| Learner has not submitted yet | Auto-generating `submitted_at=now()` | Use unsubmitted state |
| Aggregate report lacking email | Adding email to output to "satisfy schema" | Keep output aligned with minimal data contract |

### 17.3. Retention and completeness are not synonymous

Once records are validly deleted per retention, the original purpose does not automatically require restoring them to keep datasets "historically complete." Certain records/audits may carry retention obligations, which are **explicit policy decisions** with defined scope.

For closed reports:

- Determine whether aggregate metrics may still be retained.
- Determine whether personal data must be deleted/de-identified once purpose ends.
- Manage versions/restatements if deletions change calculations.
- Never alter report numbers by unlawfully restoring deleted records.

### 17.4. Masking/redaction and completeness of authorized views

A document approved for public release after redaction may lack names or personal details in the final version. **The published copy remains complete under the public contract** if all permitted public content is present. Never measure it by comparing field counts of the public copy against the private source.

### 17.5. Do not use KPIs to incentivize over-collection

A target like "100% of learners have phone, DOB, and device fingerprint" can conflict with minimization and real purpose. If support channels are needed, offer contact options rather than mandating every detail for quality metrics.

## 18. Completeness, access control, and measurement privacy

### 18.1. Access-control principles

A report reviewer may only need to see:

```json
{
  "ruleRef": "final-grade-completeness-v1",
  "termRef": "2026-Q4",
  "eligibleCount": 240,
  "completeCount": 235,
  "missingRequiredCount": 5,
  "result": "REVIEW_REQUIRED"
}
```

They do not automatically need names/emails/scores of those five learners. Staff responsible for remediation can receive **minimal references** to relevant records inside a controlled zone, rather than exporting entire data tables to the quality team.

### 18.2. Quality metrics can also allow individual inference

If a public dashboard says "Class C-ONE has a single incomplete learner", viewers may infer private facts. Quality report granularity must match its audience:

- Aggregate at class/term level when groups are sufficiently large.
- Combine or suppress small groups per policy.
- Only authorized personnel drill down to records.
- Do not allow public exports of defective IDs or payloads.
- Consider filter combinations that could reveal information.

There is no universal safe group-size threshold for every dataset; review based on real risk.

### 18.3. Do not conflate withheld with missing

When an instructor API omits `email` by policy, instructor-side quality checkers must know **that field is outside the contract**. Otherwise, the system may fire false alerts to owners and pressure them into opening access.

For masked data, completeness can be measured:

1. At the authoritative source, by jobs authorized to process raw values.
2. On the masked view, against the view's requirements.

These two results differ and must not share the label "source data missing."

### 18.4. Log error events proportionally

```json
{
  "eventType": "completeness_rule_failed",
  "datasetRef": "assessment-results-v4",
  "ruleRef": "final-grade-completeness-v1",
  "windowRef": "2026-Q4",
  "missingCount": 5,
  "qualityRunRef": "DQ-028",
  "outcome": "REVIEW_REQUIRED"
}
```

Do not put full raw rows, scores, emails, or credentials into telemetry. References can still link to sensitive datasets, so audit logs require their own permissions, retention, and policies.

## 19. Deleted data, copies, restores, and lifecycle completeness

### 19.1. "Deletion completeness" is a separate problem

In lifecycle governance, there is also the question: **have all copies targeted for deletion been handled?** This is not the same KPI as "percentage of populated fields."

Places that may require verification:

- Source tables, partitions, and versions.
- Caches, search indexes, previews.
- Object stores, CSV/PDF exports, shared files.
- Queues/retries/DLQs.
- Logs/APM to the extent retention permits.
- Warehouses/feature stores/test clones.
- Backups, snapshots, and restore procedures.
- Authorized recipients or processors.

Deleting a record from the source table while skipping caches and exports completes the SQL statement yet **leaves copy-disposal goals incomplete**.

### 19.2. Policy deletion is not a missing defect

If a learner requests deletion under valid rights and applicable conditions, a historical report snapshot may lack that raw learner row. Quality rules must distinguish **intentional deletion** from **records dropped by pipeline failure**. Never re-import records from backups merely because reconciliation flags "missing rows."

### 19.3. Restores can create "false completeness"

An old backup holds records from before deletion, yet restoring it verbatim can:

- Recreate data that had to be deleted.
- Reopen old permissions or labels.
- Overwrite grading states/adjustments.
- Create duplicates relative to newer events.

After a restore, reconcile against **post-snapshot changes**: retention/deletion events, label changes, corrections, approvals, and state transitions. Never use higher row counts to conclude a restore is "better."

### 19.4. Test data

To test completeness, create synthetic records with:

- `PENDING` status and `score=NULL`.
- `FINALIZED` with valid score and with missing score.
- Duplicate events and late events.
- An intentionally deleted record.
- Missing FK, unknown schema version.
- Submissions from a learner in another tenant.
- Records containing only fields masked per permissions.

There is no need to copy all of production just to create missing-data cases. If exceptional cases require real data, ensure justified purpose/authorization, scope, and retention; a `test` tag does not make data less sensitive.

## 20. Root-cause analysis when missing data is detected

### 20.1. Classify root causes before fixing

| Root cause category | Signs | Action |
| --- | --- | --- |
| Field not yet at required state | `score=NULL` when `GRADING` | Do not edit if workflow-valid |
| Missing required at source | `FINALIZED` lacks score | Triage in domain service, block release |
| Schema drift | Column renamed, consumer fails mapping | Update contract/validation, authorized replay |
| Event lost | Event in outbox, missing at target | Key reconciliation, controlled retry/replay |
| Duplicate/reordering | Target count high or wrong state | Idempotency, version/ordering handling |
| Late arrival | Valid event time, delayed ingestion | Watermark/allowed lateness, restatement |
| Wrong filter/join | Records dropped after query transform | Review row scope, join type, predicate |
| Permission/redaction | Field hidden from this user | Evaluate authorized view, do not open access arbitrarily |
| Legitimate deletion | Record deleted per retention | Exclude from expected set if policy specifies |
| Data entry error | Blank ID or wrong status | Fix at source with audit, never fabricate values |
| Parser/OCR incomplete | File has pages yet extraction misses items | Review processing zone, parser, and document |
| Wrong source manifest | Expected set includes invalid events | Fix expected source with evidence |

### 20.2. Triage workflow

```mermaid
flowchart TD
    A["Completeness alert"] --> B["Check purpose, rule, window, eligible set"]
    B --> C{"Actually missing or intentional?"}
    C -->|"Optional / not-yet / withheld / deleted"| D["Reclassify per contract; do not force collection"]
    C -->|"Missing required"| E["Trace lineage, source, pipeline, transform"]
    E --> F{"Valid record exists at source?"}
    F -->|"Yes"| G["Check ingest, schema, lag, filter, join"]
    F -->|"No"| H["Domain owner resolves gap at source"]
    G --> I["Remediate/replay authorized and idempotent"]
    H --> I
    I --> J["Rerun checks + verify accuracy/uniqueness"]
    J --> K["Update results, audit, policy, and tests"]
    D --> K
```

For sensitive pipelines, replay/backfill can introduce personal data into new environments; limit permissions, copies, retention, and outputs. Do not grant `SELECT *` to every team just because investigating two missing records is needed.

### 20.3. Evidence without duplicating payloads

A quality ticket can contain:

```yaml
quality_incident:
  case_ref: DQ-028
  rule_ref: final-grade-completeness-v1
  data_window_ref: 2026-Q4
  source_snapshot_ref: source-watermark-317
  expected_count: 240
  complete_count: 235
  missing_required_count: 5
  severity: REVIEW_REQUIRED
  investigation_scope: restricted_grade_data
  owner_ref: assessment-data-owner
  evidence_ref: protected-quality-audit-DQ-028
  retention_policy_ref: quality-incident-evidence-lifecycle
```

Do not attach raw grade sheets/PII in tickets. If specific records need fixing, keep references in an authorized governance tool and audit access.

## 21. End-to-end case study: missing learners in completion report

### 21.1. Context

A learning platform uses:

- `enrollment-service` managing course enrollments.
- `assessment-service` storing graded submissions.
- `completion-service` determining completers.
- An event broker/CDC propagating events.
- `reporting-service` generating quarterly metrics.
- `certificate-service` issuing certificates upon eligibility.
- A data governance catalog tracking purpose, category, label, and lineage.

Academic administration requests a report of completion counts by `course_id` and `term_id`, without needing names, emails, phones, or verification documents.

### 21.2. Contract and expected set

The organization defines a valid completion when:

1. The learner holds a valid enrollment in the course/term.
2. Completion rules verified eligibility at closing time.
3. The final result has a valid version and timestamp.
4. Revoked/cancelled cases are handled per rules.

An expected set is generated from the completion service's authoritative source at an approved snapshot; the target set is taken from the reporting store. Do not treat every raw `course_completed` event as a distinct individual.

### 21.3. Example check results

Suppose the reporting period has closed:

| Metric | Simulated value |
| --- | ---: |
| Expected valid unique results at source | 1,200 |
| Unique target results matching source | 1,196 |
| Expected units missing at target | 4 |
| Duplicate records at target (beyond unique) | 3 |
| Target events outside expected set | 2 |
| Events arriving after SLA | 6 |

The **matched completeness** rate is `1196/1200 ≈ 99.67%`. **Never** substitute `(1196+3)/1200` or use total target rows as the rate, because three duplicates do not fill four missing units. Two events outside the expected set need separate investigation; six late events may overlap other groups and **must not be arbitrarily added/subtracted** without evaluating set intersections.

### 21.4. Risk assessment

| Risk | Potential consequence |
| --- | --- |
| Missing completion event | Report undercounts learners |
| Duplicate | Report overcounts if not keyed uniquely |
| Late events | Report accurate at a different point, causing snapshot mismatch |
| Missing score on `FINALIZED` record | Wrongful certificate issuance or blocking eligible learners |
| Wrong scope | Counting learners from unauthorized tenants/courses |
| Inserting PII into quality logs | Out-of-purpose copies and exposure risk |
| Filling NULL with 0 | Distorts score distributions and grading states |
| Restoring old snapshot | Reintroduces deleted data or stale states |

### 21.5. Reconciliation workflow design

```mermaid
sequenceDiagram
    participant O as Completion owner
    participant S as Authorized source
    participant R as Reporting store
    participant Q as Quality gate
    participant P as Publication
    O->>S: Lock expected set and watermark
    O->>R: Lock target snapshot with same scope
    Q->>S: Fetch authorized references/manifest
    S-->>Q: Expected unique keys
    Q->>R: Reconcile unique keys in trusted zone
    R-->>Q: Matched, missing, extra, duplicate counts
    Q->>Q: Check lateness, policy exclusions, and rule version
    alt Missing required items
        Q-->>O: REVIEW_REQUIRED with minimal evidence
        O->>S: Investigate source / authorized retry / correction
    else Gate passed
        Q-->>P: Reviewed aggregate
        P-->>O: Publish approved report version
    end
```

There is no path automatically forwarding raw user profiles to dashboards. The reconciler can use `learner_ref` in a restricted zone and emit only counts, statuses, and quality run references.

### 21.6. Practical root-cause analysis

Suppose the four missing units stem from:

- Two events stuck in DLQ because the consumer lacked support for a new schema.
- One event arriving past the watermark.
- One record dropped by joining `courses` on a key missing tenant.

Steps:

1. Verify each event belongs to the expected set per the closed snapshot.
2. Update the consumer schema under change control.
3. Replay the two events with `event_id` and idempotency; verify no duplicates created.
4. Apply late-arrival/restatement rules for the delayed event.
5. Fix the join key to include `tenant_id` and add a regression test.
6. Re-reconcile results and verify uniqueness/accuracy.
7. Publish an updated report version and audit the change.

These causes are **hypothetical for the training scenario**, not deduced from the summary counts in the table; real investigations must rely on authorized lineage/logs/schemas.

### 21.7. Case where a record intentionally no longer exists

Suppose the expected source set still includes a record validly deleted before snapshot creation. This may be an **expected-set definition or deletion-sync bug**, not a reason to replay deleted records unlawfully. Owners must review retention obligations, manifest adjustments, and aggregate outputs rather than simply bumping record counts.

### 21.8. Published report output

Output may look like:

```json
{
  "reportType": "course_completion_summary",
  "period": "2026-Q4",
  "sourceSnapshotRef": "completion-final-watermark-317",
  "metricDefinitionVersion": "completion-rule-v2",
  "qualityStatus": "VALIDATED",
  "rows": [
    {"courseId": "C-07", "completedCount": 138},
    {"courseId": "C-12", "completedCount": 92}
  ]
}
```

Numbers are entirely simulated, not derived from the 1,200 reconciliation table (which may span other courses). Passing the gate, checking small groups, and verifying recipient permissions must occur before `VALIDATED`. **QualityStatus must never be self-asserted by the client.**

### 21.9. What does not need to be collected to solve this?

No need to:

- Ask learners for birth dates or phone numbers.
- Export verification records or submission documents.
- Turn on raw HTTP request logging across all services.
- Copy the entire database to test environments.
- Display learner names on public dashboards.
- Replace missing scores with 0.

Focus on fixing **event contracts, expected sources, reconciliation logic, joins, retries, watermarks, and business correctness**.

## 22. Acceptance and regression testing

### 22.1. Test suite

| Case | Condition | Expectation |
| --- | --- | --- |
| `PENDING` submission with `score=NULL` | Not yet graded | Not treated as missing required |
| `FINALIZED` submission with `score=NULL` | Missing required field | Gate fails/reviews per policy |
| `FINALIZED` submission with valid `score=0` | Actual score is zero | Counted as present, unaltered |
| `score=120` on 0–100 scale | Value present yet out of range | Validity error, not confused with missing |
| Whitespace-only ID string | Required field | Treated as missing/invalid per contract |
| Optional phone field absent | No mandatory purpose | No completeness penalty |
| Zero events in closed window | Valid empty expected set | Ratio N/A, not auto-set to 100% |
| Source 100 IDs, target 100 rows with duplicates | Two units missing | Detected via unique-key reconciliation |
| Late event before SLA | Watermark not yet reached | PENDING, no false alert |
| Late event after cutoff | Needs restatement/exception | Follows versioning rules |
| Event in DLQ | Not yet applied at target | Still counted missing at target, triaged separately |
| Retracted/cancelled event | Changes expected per rule version | Excluded from current completions |
| Missing FK | Orphan reference | Reports missing or invalidated relationship |
| API omits email due to authorization | View only shows progress | Not treated as source data defect |
| Valid data deletion | Source record gone | Not replayed against policy |
| New schema lacking mapping | Consumer rejects/misses field | Gate and schema-drift review |
| Report job reads only a few columns | No PII needed | Does not load full profile/raw logs |
| Quality dashboard group of one learner | Inference risk | Restrict audience or suppress |
| Restoring old backup | Newer deletion/label changes exist | Does not re-expose old data against policy |
| Failure/exception test | Contains canary PII/secret | Quality logs/events contain no raw values |

### 22.2. Positive and negative tests

**Positive tests** confirm:

- Required fields are present at the right milestone.
- Aggregations include all approved source records.
- Scores and statuses align with workflow.
- Late data is handled in the proper report version.
- Permissions and view minimization still serve the use case.

**Negative tests** confirm:

- `FINALIZED` without score is rejected.
- `NULL` is not converted to score 0.
- Duplicates do not mask missing records.
- Policy-masked/deleted data is not treated as an error to restore.
- Emails/passwords/tokens never enter quality dashboards or logs.
- Full completeness is not claimed before the expected source closes.

### 22.3. Property-based test pseudocode

```text
for each generatedAssessment:
    if status == FINALIZED:
        require(finalScore != null)
        require(finalizedAt != null)
        require(gradingRuleVersion != null)
    else:
        allow(finalScore == null) when workflow says not yet available

for each expectedUniqueEventId in approvedSnapshot:
    assert downstreamCount(eventId) <= 1
    if expected and dueByWatermark:
        assert downstreamHasApplied(eventId) or
               qualityGateStatus == REVIEW_REQUIRED

assert qualityMetrics do not contain:
    email, phone, password, token, submissionBody
```

These statements are **pseudocode**, not an off-the-shelf library. Verifying `downstreamCount <= 1` depends on architecture: multiple delivery attempts may exist in audits, while **one application state change is applied**. Do not erase valid retry traces just to force physical log rows to one.

### 22.4. Canary and permission tests

Use synthetic fixtures:

```json
{
  "learnerRef": "L-TEST-01",
  "gradingStatus": "FINALIZED",
  "finalScore": null,
  "privateEmail": "canary-private@example.test",
  "secretForTest": "CANARY-NOT-FOR-LOG"
}
```

Verify:

1. Gate detects missing score per rule.
2. Tickets and audits log **references**, without canary email/secret.
3. General dashboards show only counts/quality status, not full records.
4. Authorized investigators access the exact record in a restricted zone.
5. Quality-rule exports do not add unapproved fields beyond the schema.

Use synthetic data only; never export production tables just to test missing fields.

## 23. Data quality measurement and SLOs

### 23.1. Purpose-scoped metrics

| Metric | Formula/meaning | Interpretation caveat |
| --- | --- | --- |
| `required_field_completeness` | Present required cells / eligible required cells | Depends on requiredness/state |
| `complete_record_ratio` | Eligible records with all required fields / eligible records | Not the average of individual fields |
| `matched_record_completeness` | Matched expected unique keys / expected unique keys | Requires independent expected source |
| `unexpected_record_count` | Target keys outside expected set | May be lag/version mismatch, not necessarily wrong |
| `duplicate_application_count` | Duplicate state applications at target | Distinguish retry logs from state |
| `late_arrival_count` | Events arriving past SLA | May overlap missing counts at closing time |
| `period_coverage` | Periods/batches with output / expected periods/batches | Does not guarantee each batch has all rows |
| `referential_missing_count` | Missing required links | Account for soft deletes/versions/authorization |
| `schema_contract_coverage` | Streams with verified contract/owner/purpose | Having a contract does not ensure data completeness |
| `policy_excluded_count` | Records intentionally excluded due to permissions/purpose | Must not mask real data loss |
| `quality_gate_blocked_count` | Releases blocked due to quality errors | May rise when checks improve |
| `time_to_reconcile` | Lag from detection to resolution | Does not substitute for accurate remediation basis |

### 23.2. Do not publish a single context-free "quality score"

For instance, 98% completeness may suffice for validly sampled RUM telemetry, yet be **insufficient** for issuing end-of-term certificates if two records miss mandatory fields. Metrics must state:

- Population and denominator.
- Field/record/unit.
- Purpose and state.
- Permission set and version.
- Time window/watermark.
- Threshold and failure consequences.
- Counts not applicable or policy-excluded.

Do not use grand averages to hide a critical defect behind a large dataset.

### 23.3. Sampling affects completeness measurement

If telemetry is sampled at 10%, received event counts reflect only **the sample**, and cannot directly imply 90% event loss. Distinguish:

- **Intentional sampling** per operational policy.
- **Missing due to failure** outside design.
- **Aggregation** at source instead of raw events.

For sampled sources, completeness can measure **sufficient sample per design** or **statistical target coverage**, rather than demanding 100% raw events when policy does not collect them.

### 23.4. Late data and reporting consistency

An SLO might include:

- "`FINALIZED` reports are released only after passing watermark and gate."
- "Overly late data is handled via restatement procedures."
- "Critical rule failures have assigned owners and documented resolution."
- "No raw PII emitted in quality monitoring."

Do not specify universal latency numbers without knowing infrastructure, business needs, and obligations. The goal is **measuring exactly what is expected**.

## 24. Organizational evolution and accountability

### 24.1. Who is responsible?

| Role | Responsibility |
| --- | --- |
| Domain/data owner | Define expected objects, required fields, and business decisions |
| Data steward/governance | Taxonomies, quality contracts, metadata, lineage, retention |
| Engineering producer | Emit records/events conforming to contracts and states |
| Data engineering/consumer | Ingest, dedup, validate, reconcile, authorized backfills |
| Security | Permissions, integrity/audit, log/copy protection, incident response |
| Privacy/legal in scope | Review collection purpose, sensitive fields, and retention/deletion obligations |
| SRE/operations | SLOs, queue lag, DLQs, runtime, alerts, and recovery |
| Reporting/BI owner | Metric definitions, watermarks, disclosure, and report statuses |
| QA/reviewer | Test rules, contracts, source–target, negative/positive cases |

Do not let dashboard teams unilaterally change the definition of `completed` or add PII fields to resolve incidents without owner/policy approval.

### 24.2. Change controls

Review triggers:

- New fields, renamed fields, or type changes.
- Changes to state machines, grading rules, or completion definitions.
- Changes to event/record identifier keys.
- Changes to joins, filters, partitions, windows, or watermarks.
- Changes to purpose, recipients, public release, or retention.
- Enabling sampling or deleting raw events.
- Changing providers/SDKs/parsers or data ingestion paths.
- Changing permissions/labels/source ownership.
- Detecting missing data, source conflicts, or numerical discrepancies.

Each trigger requires identifying affected rules, re-testing scope, and approval responsibilities.

### 24.3. Technical evidence

A quality run can store:

```yaml
quality_run:
  run_ref: DQ-RUN-028
  rule_ref: final-grade-completeness-v1
  source_snapshot_ref: assessment-snapshot-317
  target_ref: reporting-snapshot-119
  authorized_scope_ref: term-2026-Q4-reporting
  expected_units: 1200
  matched_units: 1196
  missing_units: 4
  extra_units: 2
  duplicate_target_rows: 3
  run_state: REVIEW_REQUIRED
  policy_version: quality-policy-v3
  evidence_access: restricted
  evidence_retention_ref: quality-run-evidence-lifecycle
```

Such a quality run proves **the measured result**, not that every assumption about the expected set or source is true. Retain versions and minimal evidence sufficient to reproduce checks under proper permissions.

## 25. Common pitfalls

| Pitfall | Why is it wrong? | Appropriate understanding |
| --- | --- | --- |
| "A profile missing phone is poor quality data." | Phone may not be needed for the purpose | Assess requiredness by use case |
| "Every field must be non-null for 100%." | Optional, not-applicable, and not-yet have valid reasons | Define conditional requiredness and denominator |
| "Replacing NULL with 0 fixes missing data." | Turns ungraded into score 0, corrupting accuracy | Preserve semantics, use explicit statuses |
| "Source and target both have 1,000 rows so nothing is missing." | Target may drop 5 records and duplicate 5 others | Reconcile unique keys against expected set |
| "Missing ratio 0/0 equals 100%." | No eligible population to measure | Return N/A or undefined |
| "Teacher API lacks email—missing data bug." | Field excluded by field-level access policy | Measure completeness per authorized view contract |
| "Record deleted by retention must be restored to complete report." | Conflicts with deletion policy and purpose limits | Distinguish policy deletion from pipeline loss |
| "Record sitting in DLQ counts as already received." | Not yet applied in reporting store | Count as missing at target, triage DLQ |
| "Dump all defective records into public table to fix quickly." | Exposes personal data outside scope | Aggregate counts + restricted reference queues |
| "Force users to enter DOB to complete profile." | Violates minimization and purpose limitation | Do not collect unjustified fields |
| "Checksum matches so PDF has all content." | Only verifies byte match with sent file | Check manifest, pages, and OCR extraction |
| "An 80% complete dataset is always unusable." | Depends on purpose, criticality, and missingness cause | Set thresholds and gates by impact |

## 26. Applied exercise

A Spring Boot system manages learners, scores, and certificates. The `assessment_results` table has `learner_ref`, `course_ref`, `term_ref`, `grading_status`, `final_score`, `finalized_at`, `grading_rule_version`. Services emit `course_completed` events to a reporting store via Kafka/CDC. Analytics wants a report of completion counts by course/term; the system protects email, phone, and verification records via data labels.

### Requirements

1. Define completeness for three cases: course enrollment form, `FINALIZED` result, and term-end completion report.
2. Explain why a missing `phone` on an account may not be an error.
3. Distinguish `NULL`, empty string, value 0, absent field, and masked field.
4. Build a required-fields matrix across `DRAFT/SUBMITTED/GRADING/FINALIZED/CERTIFIED`.
5. Compute field completeness if 235 of 240 `FINALIZED` records have all required fields; explain zero-denominator handling.
6. Write SQL counting missing `final_score` and `grading_rule_version`, restricted by authorized tenant/term.
7. Explain why `COALESCE(final_score, 0)` is not a valid default fix.
8. Design an expected-set source to know which records must exist in reporting.
9. Explain why source and target both having 1,000 rows can still mean missing records.
10. Write a query using `LEFT JOIN` to reconcile unique event IDs.
11. Distinguish `missing_unique`, `duplicate_count`, `unexpected_unique`, and `late_count`.
12. Determine how watermarks/allowed lateness affect alert timing.
13. Design handling when consumers do not understand a new schema and events sit in DLQ.
14. Explain how to prevent retries from inflating `completed_count`.
15. Write a YAML contract for the missing-score rule under `FINALIZED`.
16. Design Spring Boot validation for transitioning to `FINALIZED`.
17. Design a Spark/DataFrame job reading only needed columns without caching full profiles.
18. Describe when a PDF document exists yet still lacks content required by business.
19. Explain why an aggregate report with one learner in a group needs review before public release.
20. Design a quality dashboard containing only counts/statuses, without raw PII.
21. Handle cases where data was lawfully deleted yet reconciliation still demands replay.
22. Create negative tests for adding `privateAssessmentNote` to an entity.
23. Propose at least three quality metrics and how to avoid misinterpretation.
24. Establish an investigation workflow for two missing records after the source closes a term.
25. State criteria to block certificate issuance and when provisional reports can be released.

### Guided answer

A strong answer does more than list `NOT NULL` fields. It must:

- Define **purpose and eligible population**.
- Distinguish mandatory gaps from intentional non-collection.
- Avoid filling fake values that break accuracy.
- Use an authoritative expected source and match **unique keys**.
- Handle late events, duplicates, corrections, and lawful deletions.
- Ensure quality jobs/telemetry do not copy excessive personal info.
- Include quality gates and owner accountability proportional to impact.

### Data completeness implementation checklist

- [ ] Described use case and business outcome to achieve.
- [ ] Identified which fields/records/relationships/periods are actually expected.
- [ ] Distinguished required, conditional, optional, not applicable, and withheld.
- [ ] Refrained from requiring extra personal data just to meet completeness KPIs.
- [ ] Agreed on semantics for `NULL`, blank, zero, absent, and sentinel values.
- [ ] Defined denominator as **eligible population** by state and time.
- [ ] When denominator is 0, result is N/A/undefined rather than auto-setting 100%.
- [ ] Separated missingness from invalidity, inaccuracy, inconsistency, and duplicates.
- [ ] Defined data contracts with owner, purpose, scope, version, and threshold.
- [ ] Workflow requiredness rules enforced at API/service/DB where appropriate.
- [ ] No fake scores, timestamps, or identifiers filled to bypass gates.
- [ ] Identified trustworthy expected-set source, independent from target when needed.
- [ ] Reconciled unique keys rather than relying solely on total row counts.
- [ ] Checked for extra/unexpected, duplicate, late, and policy exclusions.
- [ ] Clear watermarks, grace periods, and versioning/restatement rules.
- [ ] Retries/replays have idempotency and proper source permissions.
- [ ] Accounted for schema drift, filters, joins, RLS, and access limits.
- [ ] Quality jobs read only rule-relevant columns; never load full profiles by default.
- [ ] Quality dashboards and logs do not leak emails, tokens, submission contents, or excess PII.
- [ ] Drill-down to defective records is role-authorized by assignment.
- [ ] Assessed derived data, small groups, and inference risks when sharing.
- [ ] Inventoried temp/cache/DLQ/exports/backups/tests and retention/deletion policies.
- [ ] Never replay validly deleted data just to increase record counts.
- [ ] Positive/negative tests cover field completeness, event completeness, schema drift, and permissions.
- [ ] Owner triage, root-cause verification, remediation, and re-reconciliation process exists.
- [ ] Evidence maintained for source, rule version, snapshot, closing time, and confidence level.

## 27. Takeaways

**Data completeness is not "every data cell is populated."** It is the degree to which **data needed and authorized for a specific purpose** is actually present, in the right state, right scope, and right point in time. A field not needing collection can be left blank completely validly; a record needed for reporting that is lost in the pipeline remains missing even with zero `NULL` cells at the target.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, proper practice is: **define purpose and eligible population → design state-based requiredness → establish data contracts and expected sets → measure missing/late/duplicate/extra accurately → enforce row/field permissions, minimization, and data lineage → owner-backed quality gates → remediate/reconcile with audit → govern retention, deletion, logs, copies, and test data**.

The goal is not collecting the most data, but having **enough real data for right decisions, generating no superfluous data, and never faking "completeness" by fabricating values or restoring records meant to be deleted**.

**Guiding references:** data quality dimensions (completeness, accuracy, validity, consistency, timeliness), data contracts, and reconciliation in data governance; OWASP Authorization, API Security, and Logging Cheat Sheets on permissions, field-level protection, and logging; NIST Privacy Framework on minimization and purpose governance; NIST SP 800-53 on access control, integrity, audit, and information processing; official documentation of the Spring Boot/Jakarta Bean Validation, SQL DBMS, Spark, and event platforms in use to verify syntax and semantics. Schemas, numbers, SQL, Java, PySpark, and diagrams in this lesson are for learning; production deployments must rely on actual data contracts, business models, technology versions, and applicable obligations.

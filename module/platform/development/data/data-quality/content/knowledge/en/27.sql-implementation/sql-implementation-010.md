# Storing Check Results and Traceable Error Samples

## Lesson Objectives

In the **DATA_QUALITY** system, detecting missing, malformed, or duplicate data is only the first step. If a pipeline merely prints a log line such as `invalid_count=9` and overwrites the result table on the next run, operators cannot answer: **which record failed, under which rule version, from which snapshot, who fixed it, when was it re-checked, and which consumers might be affected?** A better metric after remediation also does not prove that the original data never violated an SLA or was never published incorrectly.

The topic **“Storing Check Results and Traceable Error Samples”**, part of the **SQL Implementation** chapter, guides you through building an **identifiable, versioned check-result ledger**, storing **findings** independently from **error samples**, linking to source evidence, and organizing reconciliation, audit, and access control. The lesson uses **PostgreSQL 14+** to build a fixture runnable within a single session and **Java 17** to cross-check logic, combining all six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

After this lesson, you will be able to:

1. Distinguish **source records**, **rule verdicts**, **verified findings**, **error samples**, **run summaries**, **reconciliation decisions**, and **audit events**.
2. Define a traceability key from **run → snapshot → tenant → logical business key/revision → rule/version → reason/evidence → action**.
3. Store **PASS/FAIL/UNKNOWN/NOT_APPLICABLE** results with accurate scope, eligibility, denominators, and provenance; without letting missing measurements disappear.
4. Write SQL that preserves history across retries, reprocessing, and corrections; distinguish **write-once**, **idempotent replay**, and **modifying a business state**.
5. Build **purposively selected error samples** for investigation without **confusing** them with total error counts or statistical samples for population inference.
6. Use an independent source manifest and an expected-rules matrix to detect source/key gaps, JOIN fanout, and unexecuted rules.
7. Verify before/after correction using **12 orders × 2 source snapshots × 7 rules**, linking the same event IDs while retaining both evidence versions.
8. Build a quality gate from source coverage, unknown evidence, hard findings, and quarantined records; preserve audit trails when reopening incidents.
9. Design PII protection, ACL/tenant isolation, retention, deletion, encryption, and sensitivity-aware disclosure permissions.
10. Verify logic with Java 17, golden tests, and runbooks for missing evidence, duplicate retries, tombstones, and source corrections.

**Scope and assumptions:** The IDs, tenants, amounts, rule thresholds, timestamps, checksum/refs, and events in this lesson are **synthetic data** for instructional purposes. The source reference codes in the fixture are **illustrative opaque identifiers**, not paths to real data or cryptographic evidence. The program does not by itself establish an immutable audit store, production access control, or business truth-source verification; these capabilities must be built and evaluated separately.

---

## 1. Why Is Storing Only the Total FAIL Count Not Enough?

Suppose on 09/12, the pipeline records `9 rule findings`; after a correction on 10/12, only `5 findings` remain. If you overwrite the same record:

- You cannot trace the **initial 9 findings**, or which events were published or quarantined.
- You do not know whether the drop from 9→5 came from a **source correction**, a **rule change**, a **denominator shift**, or a **job failure where rules did not run**.
- One event failing **two rules** cannot be distinguished from two events each failing one rule.
- You do not know whether the **remaining 5 findings** are unfixed old errors or newly introduced ones.
- You cannot prove that the two runs used the same expected IDs, tenant scope, and reference snapshot.
- There is no reconciliation source to fix the right records, confirm a rollback, or pass an audit.

A result storage model should preserve **two time axes**:

- **Business/event time:** when the event occurred in the business domain; used to select the applicable SLA and effective reference data.
- **Processing/assessment time:** when the source was received, the rule was executed, and the verdict was recorded.

If a correction arrives after the deadline, do not turn a late event into an on-time one by mutating the historical timestamp column. Store the correction revision and the new decision alongside the old result record.

### 1.1. Three Result Levels, Three Different Questions

| Level | Key example | Question |
| --- | --- | --- |
| **Run** | `run_id=R1`, `snapshot=S1`, `policy=v1` | What ran, on which source, was evidence sufficient, and did it complete? |
| **Event–rule verdict** | `(R1,A,E03,AMOUNT_POSITIVE)` | Did the rule return PASS/FAIL/UNKNOWN/N/A for which logical event, and why? |
| **Error sample** | `(R1,A,E03)` linked to two findings | Which event was placed in the investigation pack, why was it chosen, and are all reason codes present? |

A **finding** is a verified rule violation (`verdict=FAIL`) and must be stored **in full** for the committed scope. An **error sample** is a subset of findings/events for operational investigation, which may be selected by risk severity. Never reduce the underlying finding count simply because the sample size is capped.

### 1.2. Verdict States and Evidence Conditions

| Verdict | Meaning | Included in eligible? | Is it a verified finding? |
| --- | --- | --- | --- |
| **PASS** | Rule properly evaluated, evidence complete, and no violation. | Yes | No |
| **FAIL** | Violation under valid applicability conditions, with reason/evidence. | Yes | **Yes** |
| **UNKNOWN** | In scope, but missing source/reference/rule evidence to conclude. | Yes | **Not yet** |
| **NOT_APPLICABLE** | Rule does not apply to this business unit. | No | No |
| **NOT_EVALUATED** | Should have had a verdict, but the engine did not produce/run it. | Must reconcile against the expected set. | Must not default to PASS |

In this lesson, the **customer foreign key** rule returns **NOT_APPLICABLE** for a record missing `customer_id`, while the **customer required** rule returns **FAIL**. The two results do not contradict each other: the required rule checks presence, whereas the FK rule only makes sense when there is a key to check.

### 1.3. Minimum Traceability Guarantees

A sufficiently useful result needs to link:

1. `run_id` + run attempt/processing version.
2. `source_snapshot_id`, source manifest version, source offset/checkpoint.
3. `tenant_id` and namespace/source system.
4. `logical_event_id`, `source_revision`, event/ingest time.
5. `rule_id`, `rule_version`, and applicability/grain.
6. `verdict`, `reason_code`, evidence reference, evaluator version.
7. `rule_owner`, CDE criticality, downstream consumer scope.
8. `sample_selection_version` if the event is included in the sample pack.
9. `quarantine/correction/exception status` and approver.
10. `published_revision`/consumer ACK if the data was previously shared.

If you store only the SQL query text without the source version, **you cannot reproduce the exact result** when upstream data changes. If you store only source rows without the rule version, a replay may produce a different verdict.

---

## 2. Data Design: Separating Source, Verdicts, Samples, and Audit

### 2.1. Relationship Diagram

~~~mermaid
flowchart TD
    M["Source manifest / expected IDs"] --> R["DQ run registry"]
    S["Versioned source snapshots"] --> V["Event x rule verdicts"]
    P["Versioned rule catalog"] --> V
    A["Reference authority snapshot"] --> V
    R --> V
    V --> F["All verified findings (FAIL)"]
    F --> Q["Record-level risk-ranked sample"]
    R --> U["Run summary and coverage / gate"]
    V --> U
    M --> U
    R --> L["Append-only audit events"]
    F --> L
    Q --> L
    U --> C["Quarantine / corrected publish / consumer ACK"]
    C --> L
~~~

This is a **conceptual** diagram: the demo stores everything in TEMP tables without a real message broker or ACL. In production, one event can have multiple findings and multiple samples across run versions; never confuse the **logical record key** with the **rule evaluation attempt key**.

### 2.2. Tables and Keys

| Table | Grain / primary key | Role |
| --- | --- | --- |
| `dq_source_manifest` | `(snapshot_id,tenant_id)` | Expected IDs and finality provided independently by the source. |
| `dq_source_orders` | `(snapshot_id,tenant_id,event_id)` | Synthetic source snapshot with version and opaque ref. |
| `dq_rule_catalog` | `(rule_id,rule_version)` | Business definition, risk, ownership. |
| `dq_run_registry` | `run_id` | Snapshot, policy/ref version, as-of, lifecycle. |
| `dq_rule_results` | `(run_id,tenant_id,event_id,rule_id)` | One verdict per expected event×rule. |
| `dq_findings` | `(run_id,tenant_id,event_id,rule_id)` | All verified FAILs and stable finding ID. |
| `dq_error_samples` | `(run_id,tenant_id,event_id)` | Set of records selected for investigation. |
| `dq_run_summary` | `(run_id,tenant_id)` | Counters, rates, hard vetoes, coverage. |
| `dq_audit_events` | `audit_event_id` | Status/correction/decision trail with actor/time. |

**One row in `dq_rule_results` does not equal one business record**, because each record has multiple rules. **One finding does not equal one sample**; a sample can aggregate multiple reason codes on the same record. **One run does not necessarily equal one source snapshot** in production: you can replay the same snapshot under a new policy version, which must create a new run with its own run ID.

### 2.3. Preventing History Overwrites Through Proper Identity

In a real system:

- `run_id` identifies **an immutable evaluation attempt** with a fixed source snapshot, evaluator version, and policy version.
- The same source record can appear in R1 and R2; **both verdicts must exist**.
- A correction creates a **new source_revision** and a new snapshot; do not UPDATE `R1` into the results of R2.
- A retry write for the same `run_id + event_id + rule_id` must be **idempotent**, but if the content differs it must **BLOCK_CONFLICT**, not silently ignore it.
- When an old conclusion needs to be revoked/amended, use a **superseding decision record** with reason/approver; do not delete published findings.
- Retention/redaction follows law and security contracts; “append-only” **does not mean retaining PII indefinitely**.

---

## 3. Two-Check Fixture Before and After Correction

We use **12 SETTLED orders** from two tenants A/B within the same business window 09/12/2026, **6 events** per tenant. There are two source snapshots:

| Snapshot | Run ID | As-of | Meaning |
| --- | --- | --- | --- |
| **S1** | **R1** | 09/12/2026 09:30 +07 | Initial source, uncorrected. |
| **S2** | **R2** | 10/12/2026 10:20 +07 | Source after 3 approved corrections. |

In both snapshots, the manifest lists expected IDs **E01–E06** for A and **E07–E12** for B. Each snapshot still totals **12 logical events**. That **does not mean** payloads and source revisions are identical.

### 3.1. Seven Rules Representing Six Dimensions

| Rule ID | DQ Dimension | Applicability | FAIL when | Illustrative risk |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | Completeness | All SETTLED orders | customer_id is missing/empty. | P1 review |
| `AMOUNT_POSITIVE` | Validity | All SETTLED orders | amount is NULL or ≤0. | **P0 hard** |
| `CURRENCY_ALLOWED` | Validity | All SETTLED orders | currency is NULL or outside VND/USD. | P1 review |
| `LEDGER_MATCH` | Accuracy | Ledger authority available | amount differs from ledger_amount. | **P0 hard** |
| `CUSTOMER_FK` | Consistency | customer_id present and master has sufficient evidence | No valid parent within tenant. | P1 review |
| `ORDER_KEY_UNIQUE` | Uniqueness | All SETTLED orders | business_order_key duplicated in snapshot/tenant namespace. | P1 quarantine |
| `RECEIVED_ON_TIME` | Timeliness | Event/received time has evidence | received_at > event_time + 10 minutes. | P1 review |

The example assumes `ledger_amount=100` is the truth authority for all orders. In production, you must verify the independent ledger source, currency, precision, and business time; never fabricate “truth” from the same source amount under test and then claim 100% accuracy.

### 3.2. Records with Violations

| Event | Tenant | S1 (R1) | S2 (R2) |
| --- | --- | --- | --- |
| **E02** | A | Missing customer ID → CUSTOMER_REQUIRED FAIL, FK N/A. | ID corrected to A01 → rules PASS. |
| **E03** | A | Amount=-20, ledger=100 → **AMOUNT_POSITIVE + LEDGER_MATCH FAIL**. | Amount corrected to 100 → both PASS. |
| **E05, E06** | A | Same business key A-DUP → one ORDER_KEY_UNIQUE FAIL per event. | **Uncorrected**, two findings remain. |
| **E08** | B | Amount=90, ledger=100 → LEDGER_MATCH FAIL. | **Uncorrected**, still FAIL. |
| **E09** | B | Currency=XXX → CURRENCY_ALLOWED FAIL. | Corrected to VND → PASS. |
| **E10** | B | Customer=C999 not in master B → CUSTOMER_FK FAIL. | **Uncorrected**, still FAIL. |
| **E11** | B | Received 09:25, event 09:00 → RECEIVED_ON_TIME FAIL. | **Uncorrected**, still FAIL. |

**E03 has two findings but only one affected event**. Keep all reason codes in findings; when selecting E03 into the error sample, create only **one sample record** and link both findings.

### 3.3. Pre-Designed Counts for Testing

| Item | S1 / R1 | S2 / R2 |
| --- | ---: | ---: |
| Business events | **12** | **12** |
| Rule families | **7** | **7** |
| Verdict rows | **84** | **84** |
| PASS verdicts | **74** | **79** |
| FAIL / finding occurrences | **9** | **5** |
| UNKNOWN | **0** | **0** |
| NOT_APPLICABLE | **1** | **0** |
| Eligible rule observations | **83** | **84** |
| Distinct affected events | **8** | **5** |
| Distinct all-rules-clean events | **4** | **7** |
| P0 hard findings | **3** | **1** |

Combining both runs yields **168 verdict rows**, **153 PASS**, **14 FAIL**, **1 N/A**. These are **two evaluations across two snapshots**, not 24 independent business orders. Do not add 12+12 and report 24 orders in the source if the scope is a single business window.

### 3.4. Error Samples for Investigation

*Purposive* sampling rule, not random: select at most **3 affected events per run**, prioritizing **having a hard failure**, then **descending reason-code count**, and finally a stable tenant/event ID order.

| Run | Selected sample events | Findings linked to samples | Total findings in run |
| --- | --- | ---: | ---: |
| R1 | **E03, E08, E02** | **4** | **9** |
| R2 | **E08, E05, E06** | **3** | **5** |

**This sample is not used to estimate population error rates**, because it intentionally prioritizes severity. The dashboard must display `sampled_event_count=3` and `full_finding_count=9/5` separately. Findings not selected into the sample **must still be stored** and retrievable.

---

## 4. PostgreSQL: Creating Source Snapshots and Independent Manifest

The SQL snippets use PostgreSQL 14+, **TEMP tables/views**, run sequentially **within the same session**; they do not create production tables or write real data. Before running, the system must have permission to create TEMP objects. To avoid modifying a real environment, do not use credentials or table names that collide with the production domain.

### 4.1. Manifest with Source ID Set, Not Just COUNT

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_unique integer NOT NULL
        CHECK (expected_unique>=0),
    expected_event_ids text[] NOT NULL,
    source_snapshot_ref text NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id),
    CHECK (
        expected_unique
          = CARDINALITY(expected_event_ids)
    )
);

INSERT INTO dq_source_manifest VALUES
    ('S1','A',6,
     ARRAY['E01','E02','E03','E04','E05','E06'],
     'manifest-ref:S1:A',
     TIMESTAMPTZ '2026-12-09 09:27:00+07'),
    ('S1','B',6,
     ARRAY['E07','E08','E09','E10','E11','E12'],
     'manifest-ref:S1:B',
     TIMESTAMPTZ '2026-12-09 09:27:00+07'),
    ('S2','A',6,
     ARRAY['E01','E02','E03','E04','E05','E06'],
     'manifest-ref:S2:A',
     TIMESTAMPTZ '2026-12-10 10:10:00+07'),
    ('S2','B',6,
     ARRAY['E07','E08','E09','E10','E11','E12'],
     'manifest-ref:S2:B',
     TIMESTAMPTZ '2026-12-10 10:10:00+07');
~~~

In the fixture, `expected_event_ids` is a **small independently declared list**. In production, do not store hundreds of millions of IDs in a single array; use manifest segments, Merkle/index/checksums, and source offsets with a mechanism to look up exact keys. **Do not generate expected values by counting the target under test.** Having enough array elements does not guarantee uniqueness: to verify the expected ID set, you must also detect duplicate IDs within the array.

### 4.2. Source with Source Revision and Opaque Reference

~~~sql
CREATE TEMP TABLE dq_source_orders (
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL
        CHECK (source_revision>=1),
    business_order_key text NOT NULL,
    customer_id text,
    amount numeric(14,2),
    ledger_amount numeric(14,2),
    currency text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (snapshot_id,tenant_id,event_id)
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS event_id,
        CASE WHEN n<=6 THEN 'A'
             ELSE 'B'
        END AS tenant_id
    FROM generate_series(1,12) AS x(n)
),
snapshots AS (
    SELECT 'S1'::text AS snapshot_id
    UNION ALL
    SELECT 'S2'
),
source_rows AS (
    SELECT
        s.snapshot_id,
        n.tenant_id,n.event_id,
        CASE
            WHEN s.snapshot_id='S2'
             AND n.n IN (2,3,9) THEN 2
            ELSE 1
        END AS source_revision,
        CASE WHEN n.n IN (5,6) THEN 'A-DUP'
             ELSE 'ORD-'||n.event_id
        END AS business_order_key,
        CASE
            WHEN n.n=2 AND s.snapshot_id='S1'
                THEN NULL::text
            WHEN n.n=10 THEN 'C999'
            WHEN n.tenant_id='A' THEN 'A01'
            ELSE 'B01'
        END AS customer_id,
        CASE
            WHEN n.n=3 AND s.snapshot_id='S1'
                THEN -20.00::numeric
            WHEN n.n=8 THEN 90.00::numeric
            ELSE 100.00::numeric
        END AS amount,
        100.00::numeric AS ledger_amount,
        CASE
            WHEN n.n=9 AND s.snapshot_id='S1'
                THEN 'XXX'
            ELSE 'VND'
        END AS currency,
        TIMESTAMPTZ '2026-12-09 09:00:00+07'
            AS event_time,
        CASE
            WHEN n.n=11 THEN
                TIMESTAMPTZ '2026-12-09 09:25:00+07'
            ELSE
                TIMESTAMPTZ '2026-12-09 09:05:00+07'
        END AS received_at
    FROM numbered n
    CROSS JOIN snapshots s
)
INSERT INTO dq_source_orders
SELECT
    snapshot_id,tenant_id,event_id,source_revision,
    business_order_key,customer_id,amount,
    ledger_amount,currency,event_time,received_at,
    'record-ref:'||snapshot_id||':'||tenant_id
        ||':'||event_id||':rev'||source_revision::text
FROM source_rows;
~~~

`source_record_ref` is an **illustrative opaque pointer**, not a checksum, PII download path, or digital signature. In production, you need an immutable ID generator and/or versioned object handle; actual content must be protected by ACLs, encryption, and retention policies. Do not use plain hashes of email/phone to pretend anonymization: low-entropy identifiers can be guessed.

### 4.3. Checking Exactly 12 Business Keys per Snapshot

~~~sql
SELECT
    snapshot_id,tenant_id,
    COUNT(*) AS received_rows,
    COUNT(DISTINCT event_id) AS unique_events,
    MIN(source_revision) AS min_revision,
    MAX(source_revision) AS max_revision
FROM dq_source_orders
GROUP BY snapshot_id,tenant_id
ORDER BY snapshot_id,tenant_id;

SELECT
    snapshot_id,COUNT(*) AS source_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM dq_source_orders
GROUP BY snapshot_id
ORDER BY snapshot_id;
~~~

Each group `(S1,A)`, `(S1,B)`, `(S2,A)`, `(S2,B)` has **6 rows**. S1 has all revision1; S2 has revision2 only for E02/E03/E09. Because `event_id` is scoped to the tenant namespace, `COUNT(DISTINCT event_id)` is globally meaningful only in the **fixture**; real data requires a composite business key.

### 4.4. Checking Exact Source IDs: Two-Way Anti-Join

~~~sql
WITH expected AS (
    SELECT m.snapshot_id,m.tenant_id,
           k.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS k(event_id)
),
observed AS (
    SELECT
        snapshot_id,tenant_id,event_id
    FROM dq_source_orders
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM observed
),
unexpected AS (
    SELECT * FROM observed
    EXCEPT
    SELECT * FROM expected
)
SELECT 'MISSING_SOURCE_EVENT' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_SOURCE_EVENT',* FROM unexpected;
~~~

**Expected result: 0 discrepancy rows.** `EXCEPT` uses **set semantics** and does not catch duplicate IDs in the manifest array; you must separately check uniqueness of the expected list and uniqueness of the source key. With real sources, you must also evaluate completeness of the **manifest itself** against expected tenants/partitions and handle versioned source corrections/late arrivals.

### 4.5. Source Revision ≠ Event Time

E02/E03/E09 in S2 have revision2, yet `event_time` is still 09/12: that is a **correction to an old business event**, not three new orders. If you compute the source event population by summing all revisions, it will be wrong (**12→24**). To measure business records at a point in time, select the **snapshot/corrected revision state**; to audit history, store both snapshots and link them.

---

## 5. PostgreSQL: Rule Catalog and Reference Authority

### 5.1. Versioned and Owned Rule Catalog

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL CHECK (
        dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS'
        )
    ),
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    effective_from timestamptz NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','v1','COMPLETENESS',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('AMOUNT_POSITIVE','v1','VALIDITY',
     TRUE,'payment-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CURRENCY_ALLOWED','v1','VALIDITY',
     FALSE,'commerce-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('LEDGER_MATCH','v1','ACCURACY',
     TRUE,'payment-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('CUSTOMER_FK','v1','CONSISTENCY',
     FALSE,'identity-steward',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('ORDER_KEY_UNIQUE','v1','UNIQUENESS',
     FALSE,'orders-owner',
     TIMESTAMPTZ '2026-12-01 00:00:00+07'),
    ('RECEIVED_ON_TIME','v1','TIMELINESS',
     FALSE,'pipeline-oncall',
     TIMESTAMPTZ '2026-12-01 00:00:00+07');
~~~

The two Validity rules are preserved separately. Do not aggregate “Validity pass” by averaging two percentages without specifying overlap and hard vetoes. A rule version is meaningful only when its **predicate, eligibility, normalization, thresholds, and reference mapping** are immutable for that version.

### 5.2. Master/Reference Finalized in the Fixture

~~~sql
CREATE TEMP TABLE dq_customer_master (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    active boolean NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('A','A01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','B01',TRUE,
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_reference_snapshots (
    snapshot_id text PRIMARY KEY,
    reference_snapshot_id text NOT NULL,
    finalized boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_reference_snapshots VALUES
    ('S1','customer-master-v1',TRUE,
     TIMESTAMPTZ '2026-12-09 09:09:00+07'),
    ('S2','customer-master-v1',TRUE,
     TIMESTAMPTZ '2026-12-10 10:09:00+07');
~~~

`C999` does not belong to tenant B; because the reference in the fixture is marked final and the source ID is present, `CUSTOMER_FK` on E10 is a **verified FAIL**. If the master is not yet finalized or a lookup yields multiple candidates due to overlapping validity windows, **do not default to FAIL**; you need an UNKNOWN/AMBIGUOUS state and a quality hold.

### 5.3. Run Registry Must Exist Before Writing Verdicts

~~~sql
CREATE TEMP TABLE dq_run_registry (
    run_id text PRIMARY KEY,
    snapshot_id text NOT NULL,
    policy_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    evaluator_version text NOT NULL,
    assessment_as_of timestamptz NOT NULL,
    state text NOT NULL CHECK (
        state IN (
            'RUNNING','RECONCILED',
            'HOLD_EVIDENCE','FAILED'
        )
    ),
    completed_at timestamptz
);

INSERT INTO dq_run_registry VALUES
    ('R1','S1','v1','customer-master-v1',
     'evaluator-v1',
     TIMESTAMPTZ '2026-12-09 09:30:00+07',
     'RUNNING',NULL),
    ('R2','S2','v1','customer-master-v1',
     'evaluator-v1',
     TIMESTAMPTZ '2026-12-10 10:20:00+07',
     'RUNNING',NULL);
~~~

**A Run ID must not be reused for different inputs.** The same snapshot can be checked under a different rule version using a new run. Upon a crash, you may retry the same `run_id` **only if** you confirm the source/versions/expected records and outcome digest have not changed; if the definition changed, create a new run and record the supersession relationship.

## 6. PostgreSQL: Generating Verdicts with Reasons and Per-Event–Rule Traceability

### 6.1. Computing Duplicate-Group Features Before Evaluation

~~~sql
CREATE TEMP VIEW dq_source_features AS
SELECT
    s.*,
    COUNT(*) OVER (
        PARTITION BY
            s.snapshot_id,s.tenant_id,s.business_order_key
    ) AS business_key_group_size
FROM dq_source_orders s;
~~~

The `business_key_group_size` of E05/E06 is **2** in each snapshot; all other records are 1. If E05 is later deleted, an incremental engine must re-evaluate **E06** even though E06's payload did not change. Uniqueness groups must be defined at the exact tenant/business grain; do not use `COUNT(DISTINCT)` after an accidental fanout JOIN and thereby hide duplicate status.

### 6.2. Creating the Computation View Before Inserting into the Ledger

~~~sql
CREATE TEMP VIEW dq_computed_verdicts AS
SELECT
    r.run_id,f.snapshot_id,f.tenant_id,f.event_id,
    f.source_revision,f.source_record_ref,
    c.rule_id,c.rule_version,c.dimension,c.hard_block,
    r.assessment_as_of AS checked_at,
    v.verdict,v.reason_code,
    CASE
        WHEN c.rule_id='LEDGER_MATCH'
            THEN 'ledger-ref:'||f.snapshot_id||':'
                         ||f.tenant_id||':'||f.event_id
        WHEN c.rule_id='CUSTOMER_FK'
            THEN r.reference_snapshot_id
        ELSE f.source_record_ref
    END AS evidence_ref
FROM dq_source_features f
JOIN dq_run_registry r
  ON r.snapshot_id=f.snapshot_id
 AND r.state='RUNNING'
LEFT JOIN dq_reference_snapshots rs
  ON rs.snapshot_id=f.snapshot_id
CROSS JOIN LATERAL (
    VALUES
      (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'REQUIRED_ID_MISSING'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'AMOUNT_POSITIVE',
        CASE
            WHEN f.amount IS NULL OR f.amount<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.amount IS NULL OR f.amount<=0
                THEN 'AMOUNT_NOT_POSITIVE'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'CURRENCY_ALLOWED',
        CASE
            WHEN f.currency IS NULL
              OR f.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.currency IS NULL
              OR f.currency NOT IN ('VND','USD')
                THEN 'CURRENCY_NOT_ALLOWED'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'LEDGER_MATCH',
        CASE
            WHEN f.ledger_amount IS NULL
                THEN 'UNKNOWN'
            WHEN f.amount IS DISTINCT FROM f.ledger_amount
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.ledger_amount IS NULL
                THEN 'LEDGER_EVIDENCE_MISSING'
            WHEN f.amount IS DISTINCT FROM f.ledger_amount
                THEN 'AMOUNT_LEDGER_MISMATCH'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'CUSTOMER_FK',
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN rs.finalized IS DISTINCT FROM TRUE
              OR rs.finalized_at>r.assessment_as_of
                THEN 'UNKNOWN'
            WHEN NOT EXISTS (
                SELECT 1
                FROM dq_customer_master m
                WHERE m.tenant_id=f.tenant_id
                  AND m.customer_id=f.customer_id
                  AND m.active
                  AND f.event_time>=m.valid_from
                  AND f.event_time<m.valid_to
            ) THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.customer_id IS NULL
              OR BTRIM(f.customer_id)=''
                THEN 'NO_PARENT_KEY_TO_CHECK'
            WHEN rs.finalized IS DISTINCT FROM TRUE
              OR rs.finalized_at>r.assessment_as_of
                THEN 'REFERENCE_NOT_FINAL'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=f.tenant_id
                  AND m.customer_id=f.customer_id
                  AND m.active
                  AND f.event_time>=m.valid_from
                  AND f.event_time<m.valid_to
            ) THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'ORDER_KEY_UNIQUE',
        CASE
            WHEN f.business_key_group_size>1
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.business_key_group_size>1
                THEN 'DUPLICATE_ORDER_KEY'
            ELSE 'CHECK_OK'
        END
      ),
      (
        'RECEIVED_ON_TIME',
        CASE
            WHEN f.received_at >
                 f.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN f.received_at >
                 f.event_time+INTERVAL '10 minutes'
                THEN 'SLA_LATE_ARRIVAL'
            ELSE 'CHECK_OK'
        END
      )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version=r.policy_version
 AND c.effective_from<=f.event_time;
~~~

**Every verdict must always have a reason code**, even for PASS or N/A, but a reason code is not a raw payload description. For sensitive data, `reason_code='PARENT_NOT_FOUND'` is safer than putting emails, ID document numbers, or full payloads into error logs.

**Caveat:** The `ledger-ref:...` code is an **illustrative identifier**; it does not prove an independent real ledger. Only in the fixture do we assume the ledger and customer master are finalized. In production, you need an authority snapshot, evidence tamper protection, reference temporal coverage, checksums, and access control. If the reference is not yet final, return UNKNOWN rather than labeling a missing parent as a verified FAIL.

### 6.3. Verdict Storage Table: Primary Key Prevents Duplicate Replay

~~~sql
CREATE TEMP TABLE dq_rule_results (
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    checked_at timestamptz NOT NULL,
    verdict text NOT NULL CHECK (
        verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (run_id,tenant_id,event_id,rule_id),
    FOREIGN KEY (rule_id,rule_version)
        REFERENCES dq_rule_catalog(rule_id,rule_version)
);

INSERT INTO dq_rule_results (
    run_id,snapshot_id,tenant_id,event_id,
    source_revision,source_record_ref,
    rule_id,rule_version,dimension,checked_at,
    verdict,reason_code,evidence_ref
)
SELECT
    run_id,snapshot_id,tenant_id,event_id,
    source_revision,source_record_ref,
    rule_id,rule_version,dimension,checked_at,
    verdict,reason_code,evidence_ref
FROM dq_computed_verdicts;
~~~

There are no `DELETE` or `UPDATE` statements on `dq_rule_results` in this lesson. One run has **one verdict per event×rule**; a new run gets its own rows. To recover from a crash, do not simply use `ON CONFLICT DO NOTHING` when content may have changed: you must verify the checksum/fingerprint of source/rule/evidence versions and reconcile against the **entire expected verdict set**, otherwise conflicting evaluations could be silently skipped.

In production, you should also enforce FKs to source version/tenant and rule assignment version constraints. The demo applies only policy `v1` across two runs to keep the DDL concise.

### 6.4. Reading Back Counts and Denominators for Each Run

~~~sql
SELECT
    run_id,verdict,
    COUNT(*) AS result_rows
FROM dq_rule_results
GROUP BY run_id,verdict
ORDER BY run_id,verdict;

SELECT
    run_id,
    COUNT(*) AS verdict_rows,
    COUNT(DISTINCT (tenant_id,event_id)) AS unique_events,
    COUNT(DISTINCT rule_id) AS applied_rules
FROM dq_rule_results
GROUP BY run_id
ORDER BY run_id;
~~~

Expected:

| Run | PASS | FAIL | UNKNOWN | N/A | Total verdicts |
| --- | ---: | ---: | ---: | ---: | ---: |
| R1 | **74** | **9** | 0 | **1** | **84** |
| R2 | **79** | **5** | 0 | **0** | **84** |
| **Both runs** | **153** | **14** | **0** | **1** | **168** |

The denominator 84 is **12 source events × 7 rules** per run; the count of **eligible rule observations** is R1=83, R2=84. Do not confuse the total of 168 verdicts with 168 business records.

### 6.5. SQL to Inspect the Exact Source Lineage of One Event

~~~sql
SELECT
    v.run_id,v.snapshot_id,
    v.tenant_id,v.event_id,
    v.source_revision,v.source_record_ref,
    v.rule_id,v.rule_version,
    v.verdict,v.reason_code,
    v.evidence_ref,v.checked_at
FROM dq_rule_results v
WHERE v.event_id='E03'
ORDER BY v.run_id,v.rule_id;
~~~

The result has **14 verdict rows** (7 rules in R1 and 7 in R2). The two hard rules `AMOUNT_POSITIVE` and `LEDGER_MATCH` are FAIL in R1; in R2 both PASS. `source_revision` increments from 1→2 and `source_record_ref` points to S2; **this is a source correction**, not a change to rule v1.

---

## 7. Storing Every Finding, Not Just Errors Selected as Samples

### 7.1. Findings Are the Verified FAIL Subset of the Verdict Ledger

~~~sql
CREATE TEMP TABLE dq_findings (
    finding_id text PRIMARY KEY,
    run_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    hard_block boolean NOT NULL,
    reason_code text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    evidence_ref text NOT NULL,
    found_at timestamptz NOT NULL,
    UNIQUE (run_id,tenant_id,event_id,rule_id),
    FOREIGN KEY (run_id,tenant_id,event_id,rule_id)
        REFERENCES dq_rule_results(
            run_id,tenant_id,event_id,rule_id
        )
);

INSERT INTO dq_findings (
    finding_id,run_id,tenant_id,event_id,
    rule_id,rule_version,hard_block,
    reason_code,source_revision,source_record_ref,
    evidence_ref,found_at
)
SELECT
    'finding:'||v.run_id||':'||v.tenant_id
        ||':'||v.event_id||':'||v.rule_id,
    v.run_id,v.tenant_id,v.event_id,
    v.rule_id,v.rule_version,c.hard_block,
    v.reason_code,v.source_revision,
    v.source_record_ref,v.evidence_ref,v.checked_at
FROM dq_rule_results v
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version=v.rule_version
WHERE v.verdict='FAIL';
~~~

The Finding ID contains `run_id`, so **the same unfixed error** in R1 and R2 has two **distinct observation IDs**. To group them into a long-lived incident, use an `issue_fingerprint` based on **tenant + logical key + rule identity + normalized reason** and manage episode open/close state separately. **Do not use the finding ID as a permanent business incident key**, because each run generates a new observation.

**Production note:** `finding_id` in the example is a concatenation of non-sensitive synthetic IDs; if the business key is PII, use an opaque generated ID and keep the mapping under ACL protection rather than embedding emails/phone numbers in URLs or logs.

### 7.2. Checking Finding Counts and Affected Event Identities

~~~sql
SELECT
    run_id,tenant_id,
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT event_id) AS affected_events,
    COUNT(*) FILTER (WHERE hard_block)
        AS hard_findings
FROM dq_findings
GROUP BY run_id,tenant_id
ORDER BY run_id,tenant_id;
~~~

| Run / tenant | Findings | Distinct affected IDs | Hard findings |
| --- | ---: | ---: | ---: |
| R1 / A | **5** | **4** | **2** |
| R1 / B | **4** | **4** | **1** |
| R2 / A | **2** | **2** | **0** |
| R2 / B | **3** | **3** | **1** |

In total, R1 has **9 findings across 8 distinct affected event IDs**, and R2 has **5 across 5**. A SQL query counting `COUNT(*)` of findings is not `COUNT(DISTINCT event_id)` when an event has multiple violations.

### 7.3. Source and Rule References Must Be Distinguished

A finding requires all of:

- **Source lineage:** `source_snapshot_id` (via run), `source_revision`, `source_record_ref`, tenant, and event ID.
- **Rule lineage:** `rule_id/version`, applicability, owner, evaluator version.
- **Evidence lineage:** `evidence_ref` to ledger/master/manifest with source/effective time.
- **Finding event:** when observed, normalized reason, severity, remediation status (in a separate workflow).
- **Downstream lineage:** which consumers received which data version; if a correction requires retraction.

In the fixture, `source_record_ref` and `evidence_ref` are **illustrative strings** and must not be treated as artifact proof. **Traceability does not mean implicitly trusting the source**: you must verify the immutability/authority of evidence and access permissions.

---

## 8. Creating Per-Record Error Samples for Investigation

### 8.1. One Sample Event Retains All Reason Codes

You should not select the top 3 **finding rows** if a single event can have multiple findings, because you might store only a partial list of reasons. Group by `(run_id,tenant_id,event_id)`, rank by severity, and then select three **event identities**.

~~~sql
CREATE TEMP TABLE dq_error_samples (
    sample_id text PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    sample_rank integer NOT NULL CHECK (sample_rank>=1),
    selection_policy text NOT NULL,
    has_hard_finding boolean NOT NULL,
    finding_count integer NOT NULL CHECK (finding_count>0),
    reason_rule_ids text[] NOT NULL,
    finding_refs text[] NOT NULL,
    source_record_ref text NOT NULL,
    selected_at timestamptz NOT NULL,
    UNIQUE (run_id,tenant_id,event_id),
    UNIQUE (run_id,sample_rank)
);

WITH by_event AS (
    SELECT
        f.run_id,f.tenant_id,f.event_id,
        BOOL_OR(f.hard_block) AS has_hard,
        COUNT(*)::integer AS finding_count,
        ARRAY_AGG(f.rule_id ORDER BY f.rule_id)
            AS reason_rule_ids,
        ARRAY_AGG(f.finding_id ORDER BY f.rule_id)
            AS finding_refs,
        MIN(f.source_record_ref) AS source_record_ref
    FROM dq_findings f
    GROUP BY f.run_id,f.tenant_id,f.event_id
),
ranked AS (
    SELECT
        b.*,
        ROW_NUMBER() OVER (
            PARTITION BY b.run_id
            ORDER BY b.has_hard DESC,
                     b.finding_count DESC,
                     b.tenant_id,b.event_id
        ) AS rank_in_run
    FROM by_event b
)
INSERT INTO dq_error_samples (
    sample_id,run_id,tenant_id,event_id,
    sample_rank,selection_policy,
    has_hard_finding,finding_count,
    reason_rule_ids,finding_refs,
    source_record_ref,selected_at
)
SELECT
    'sample:'||a.run_id||':'||a.tenant_id
        ||':'||a.event_id,
    a.run_id,a.tenant_id,a.event_id,
    a.rank_in_run::integer,
    'RISK_RANKED_V1',
    a.has_hard,a.finding_count,
    a.reason_rule_ids,a.finding_refs,
    a.source_record_ref,r.assessment_as_of
FROM ranked a
JOIN dq_run_registry r
  ON r.run_id=a.run_id
WHERE a.rank_in_run<=3;
~~~

**The result has exactly 6 sample rows**, three for R1 and three for R2. `ARRAY_AGG` keeps all `reason_rule_ids` of the selected event rather than splitting E03 into two sample records. In a real system, sample quotas can also be allocated by tenant/risk group, privacy class, incident severity, and reviewer capacity.

### 8.2. Sample Checks and Total Counts Must Be Reported Separately

~~~sql
SELECT
    run_id,sample_rank,tenant_id,event_id,
    has_hard_finding,finding_count,
    reason_rule_ids,finding_refs,
    source_record_ref
FROM dq_error_samples
ORDER BY run_id,sample_rank;

SELECT
    r.run_id,
    (SELECT COUNT(*)
     FROM dq_findings f
     WHERE f.run_id=r.run_id) AS full_findings,
    (SELECT COUNT(*)
     FROM dq_error_samples s
     WHERE s.run_id=r.run_id) AS sampled_events,
    (SELECT COALESCE(SUM(s.finding_count),0)
     FROM dq_error_samples s
     WHERE s.run_id=r.run_id) AS sampled_findings
FROM dq_run_registry r
ORDER BY r.run_id;
~~~

Expected:

| Run | Sample rank 1 | Rank 2 | Rank 3 | Full findings | Sampled findings |
| --- | --- | --- | --- | ---: | ---: |
| **R1** | E03 (2 hard) | E08 (1 hard) | E02 (required) | **9** | **4** |
| **R2** | E08 (1 hard) | E05 (unique) | E06 (unique) | **5** | **3** |

**This is a purposive risk sample**, **not an SRS sample**. Because hard violations were intentionally prioritized, you must not take the 3 sampled events and extrapolate the FAIL rate of the 12-event source; nor should you say “only 3 errors remain” because `sampled_events=3`. Every finding outside the sample still resides in `dq_findings`.

### 8.3. Samples Must Trace Back to Full Findings

~~~sql
SELECT
    s.run_id,s.sample_rank,
    s.tenant_id,s.event_id,
    s.finding_count,
    f.rule_id,f.reason_code,f.hard_block,
    f.source_revision,f.source_record_ref,
    f.evidence_ref
FROM dq_error_samples s
JOIN dq_findings f
  ON f.run_id=s.run_id
 AND f.tenant_id=s.tenant_id
 AND f.event_id=s.event_id
ORDER BY s.run_id,s.sample_rank,f.rule_id;
~~~

The result has **7 rows**: **4 selected findings from R1** and **3 from R2**, across **6 sample event identities**. If `sample.finding_count` differs from the number of findings joined by source/run, that is a **sample lineage bug**. Do not store copies of raw customer data in samples when not strictly necessary; reviewers can inspect the source via `source_record_ref` with ACL enforcement and audit logging.

### 8.4. Why Version the Sampling Policy?

If R3 changes `RISK_RANKED_V1` to `RANDOM_STRATIFIED_V2`, a change in sampled IDs **does not mean** the underlying source errors changed. Store the selection policy, seed/inclusion probabilities if used for statistical inference, quota per stratum, and reviewer obligations. For risk-ranked samples like in this lesson, **do not** fabricate confidence intervals, because there are no statistical inclusion probabilities across all records.

---

## 9. Integrity Reconciliation Before Confirming a Run

### 9.1. Checking Exact Expected IDs and Uniqueness on Both Sides

~~~sql
WITH expected AS (
    SELECT m.snapshot_id,m.tenant_id,
           x.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS x(event_id)
),
expected_duplicates AS (
    SELECT snapshot_id,tenant_id,event_id
    FROM expected
    GROUP BY snapshot_id,tenant_id,event_id
    HAVING COUNT(*)>1
),
source_duplicates AS (
    SELECT snapshot_id,tenant_id,event_id
    FROM dq_source_orders
    GROUP BY snapshot_id,tenant_id,event_id
    HAVING COUNT(*)>1
)
SELECT 'DUPLICATE_MANIFEST_ID' AS issue,*
FROM expected_duplicates
UNION ALL
SELECT 'DUPLICATE_SOURCE_ID',*
FROM source_duplicates;
~~~

Expected result: **0 rows**. In the demo, `dq_source_orders` already has a PRIMARY KEY, yet this check highlights that the **manifest array has no per-element uniqueness constraint**. If the expected list contains duplicates, checking that `CARDINALITY` equals expected_count is not enough.

### 9.2. Run-Scoped Source and Verdict Coverage

~~~sql
CREATE TEMP VIEW dq_scope_coverage AS
WITH expected AS (
    SELECT
        r.run_id,r.assessment_as_of,
        m.snapshot_id,m.tenant_id,
        m.expected_unique,m.finalized_at
    FROM dq_run_registry r
    JOIN dq_source_manifest m
      ON m.snapshot_id=r.snapshot_id
),
received AS (
    SELECT
        r.run_id,s.tenant_id,
        COUNT(*) AS source_rows,
        COUNT(DISTINCT s.event_id) AS unique_events
    FROM dq_run_registry r
    JOIN dq_source_orders s
      ON s.snapshot_id=r.snapshot_id
    GROUP BY r.run_id,s.tenant_id
),
evaluated AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(DISTINCT event_id) AS evaluated_events
    FROM dq_rule_results
    GROUP BY run_id,tenant_id
)
SELECT
    e.run_id,e.snapshot_id,e.tenant_id,
    e.expected_unique,
    COALESCE(src.source_rows,0) AS source_rows,
    COALESCE(src.unique_events,0) AS unique_events,
    COALESCE(v.verdict_rows,0) AS verdict_rows,
    COALESCE(v.evaluated_events,0) AS evaluated_events,
    q.required_rules,
    CASE
        WHEN e.finalized_at>e.assessment_as_of
            THEN 'HOLD_MANIFEST_NOT_FINAL'
        WHEN COALESCE(src.source_rows,0)<>e.expected_unique
          OR COALESCE(src.unique_events,0)<>e.expected_unique
            THEN 'BLOCK_SOURCE_GAP_OR_DUPLICATE'
        WHEN COALESCE(v.evaluated_events,0)<>e.expected_unique
          OR COALESCE(v.verdict_rows,0)
                 <>e.expected_unique*q.required_rules
            THEN 'HOLD_RULE_EXECUTION_INCOMPLETE'
        ELSE 'COVERED'
    END AS coverage_state
FROM expected e
LEFT JOIN received src
  ON src.run_id=e.run_id
 AND src.tenant_id=e.tenant_id
LEFT JOIN evaluated v
  ON v.run_id=e.run_id
 AND v.tenant_id=e.tenant_id
CROSS JOIN LATERAL (
    SELECT COUNT(*) AS required_rules
    FROM dq_rule_catalog c
    JOIN dq_run_registry r
      ON r.run_id=e.run_id
    WHERE c.rule_version=r.policy_version
) q;
~~~

Expect all four scopes `(R1,A)`, `(R1,B)`, `(R2,A)`, `(R2,B)` to be **COVERED**, with **6 source IDs and 42 verdicts per scope**, expected rules=7.

**Four counters do not prove every event×rule pair is right.** You must compare the **matrix of expected event IDs × approved rule IDs** against actual result keys, checking for any missing/extra keys and duplicates. `COVERED` in the view is a preliminary preflight check, not sufficient authority to publish on its own.

### 9.3. Reconciling Event×Rule Identity via Set Operations

~~~sql
WITH expected AS (
    SELECT
        r.run_id,m.tenant_id,
        e.event_id,c.rule_id
    FROM dq_run_registry r
    JOIN dq_source_manifest m
      ON m.snapshot_id=r.snapshot_id
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
    JOIN dq_rule_catalog c
      ON c.rule_version=r.policy_version
),
actual AS (
    SELECT
        run_id,tenant_id,event_id,rule_id
    FROM dq_rule_results
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
)
SELECT 'MISSING_VERDICT' AS issue,*
FROM missing
UNION ALL
SELECT 'UNEXPECTED_VERDICT',*
FROM unexpected;
~~~

**Expected result: 0 rows.** For any run missing a rule, the query must report MISSING_VERDICT even if all other rules PASS 100%. PostgreSQL `EXCEPT` removes duplicates; PK and count checks remain necessary to detect duplicate sources/manifests rather than relying solely on set operations.

### 9.4. Finding Count Must Equal Verified FAIL Count

~~~sql
WITH expected AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS expected_findings
    FROM dq_rule_results
    WHERE verdict='FAIL'
    GROUP BY run_id,tenant_id
),
actual AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS persisted_findings
    FROM dq_findings
    GROUP BY run_id,tenant_id
)
SELECT
    e.run_id,e.tenant_id,
    e.expected_findings,
    COALESCE(a.persisted_findings,0) AS persisted_findings
FROM expected e
LEFT JOIN actual a
  ON a.run_id=e.run_id
 AND a.tenant_id=e.tenant_id
WHERE e.expected_findings
      <>COALESCE(a.persisted_findings,0);
~~~

Result: **0 discrepancy rows**. If you only verify by counts, a finding with a wrong reason/ref could be swapped with another finding while the totals still match; add **exact key + field/evidence comparison** in production (source ref, rule version, reason, source_revision, evidence_ref).

### 9.5. Sample Count Must Match All `finding_refs`

~~~sql
SELECT
    s.run_id,s.tenant_id,s.event_id,
    s.finding_count,
    CARDINALITY(s.finding_refs) AS refs_in_sample,
    COUNT(f.finding_id) AS findings_joined
FROM dq_error_samples s
LEFT JOIN dq_findings f
  ON f.run_id=s.run_id
 AND f.tenant_id=s.tenant_id
 AND f.event_id=s.event_id
GROUP BY
    s.run_id,s.tenant_id,s.event_id,
    s.finding_count,s.finding_refs
HAVING s.finding_count<>CARDINALITY(s.finding_refs)
    OR s.finding_count<>COUNT(f.finding_id);
~~~

Expected: **0 rows**. You should also verify that every ref in `finding_refs` actually exists in `dq_findings`, not just cardinality; the sample set must never contain references from another tenant.

## 10. Storing the Run Summary and Publication Gate Decision

### 10.1. Run Summary Differs from Sample Summary

The `dq_run_summary` view has grain **(run_id, tenant_id)**. It is computed by aggregating the **full verdict ledger** and independent source coverage, never from `dq_error_samples`.

~~~sql
CREATE TEMP VIEW dq_run_summary AS
WITH counts AS (
    SELECT
        v.run_id,v.tenant_id,
        COUNT(*) AS verdict_rows,
        COUNT(*) FILTER (
            WHERE v.verdict='PASS'
        ) AS pass_count,
        COUNT(*) FILTER (
            WHERE v.verdict='FAIL'
        ) AS fail_count,
        COUNT(*) FILTER (
            WHERE v.verdict='UNKNOWN'
        ) AS unknown_count,
        COUNT(*) FILTER (
            WHERE v.verdict='NOT_APPLICABLE'
        ) AS na_count,
        COUNT(DISTINCT v.event_id) FILTER (
            WHERE v.verdict='FAIL'
        ) AS affected_events,
        COUNT(*) FILTER (
            WHERE c.hard_block AND v.verdict='FAIL'
        ) AS hard_findings
    FROM dq_rule_results v
    JOIN dq_rule_catalog c
      ON c.rule_id=v.rule_id
     AND c.rule_version=v.rule_version
    GROUP BY v.run_id,v.tenant_id
),
sample_counts AS (
    SELECT
        run_id,tenant_id,
        COUNT(*) AS sampled_events,
        SUM(finding_count) AS sampled_findings
    FROM dq_error_samples
    GROUP BY run_id,tenant_id
)
SELECT
    q.run_id,q.snapshot_id,q.tenant_id,
    q.expected_unique,q.source_rows,q.unique_events,
    q.verdict_rows AS coverage_verdict_rows,
    q.required_rules,q.coverage_state,
    COALESCE(c.pass_count,0) AS pass_count,
    COALESCE(c.fail_count,0) AS fail_count,
    COALESCE(c.unknown_count,0) AS unknown_count,
    COALESCE(c.na_count,0) AS na_count,
    COALESCE(c.affected_events,0) AS affected_events,
    COALESCE(c.hard_findings,0) AS hard_findings,
    COALESCE(s.sampled_events,0) AS sampled_events,
    COALESCE(s.sampled_findings,0) AS sampled_findings,
    ROUND(
        100.0*COALESCE(c.pass_count,0)
        /NULLIF(
            COALESCE(c.pass_count,0)
             +COALESCE(c.fail_count,0)
             +COALESCE(c.unknown_count,0),
            0
        ),2
    ) AS verified_pass_share_pct,
    CASE
        WHEN COALESCE(c.hard_findings,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN q.coverage_state<>'COVERED'
          OR COALESCE(c.unknown_count,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(c.fail_count,0)>0
            THEN 'HOLD_RECORD_QUARANTINE'
        ELSE 'PASS_FULL'
    END AS publication_gate
FROM dq_scope_coverage q
LEFT JOIN counts c
  ON c.run_id=q.run_id AND c.tenant_id=q.tenant_id
LEFT JOIN sample_counts s
  ON s.run_id=q.run_id AND s.tenant_id=q.tenant_id;
~~~

**This is a computed view, not yet an immutable production report**. In production, you should freeze `run_summary` or store an immutable report revision after reconciliation, complete with checksum/digest, source manifest, policy version, and consumer approvals. Never let a dashboard query “current state” and retroactively mutate R1's report when source S2 is corrected.

### 10.2. Auditable Four-Scope Report

~~~sql
SELECT
    run_id,tenant_id,
    expected_unique,source_rows,
    coverage_verdict_rows,required_rules,
    pass_count,fail_count,unknown_count,na_count,
    affected_events,hard_findings,
    sampled_events,sampled_findings,
    verified_pass_share_pct,
    coverage_state,publication_gate
FROM dq_run_summary
ORDER BY run_id,tenant_id;
~~~

| Run / tenant | PASS | FAIL | N/A | Affected events | Hard findings | Selected events | Gate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **R1/A** | 36 | 5 | **1** | **4** | **2** | **2** | BLOCK_PUBLISH |
| **R1/B** | 38 | 4 | 0 | **4** | **1** | **1** | BLOCK_PUBLISH |
| **R2/A** | 40 | 2 | 0 | **2** | **0** | **2** | HOLD_RECORD_QUARANTINE |
| **R2/B** | 39 | 3 | 0 | **3** | **1** | **1** | BLOCK_PUBLISH |

Explanation: each tenant has 6 events×7 rules=42 verdicts/run. R1/A consists of **36 PASS + 5 FAIL + 1 N/A**, R1/B **38 PASS + 4 FAIL**, R2/A **40 PASS + 2 FAIL**, R2/B **39 PASS + 3 FAIL**. Selecting 3 sample events per run is distributed by risk: R1 picks **2 from A, 1 from B**; R2 picks **2 from A, 1 from B**.

In R2/A, there are no remaining P0 hard failures, but E05/E06 are still duplicates ⇒ HOLD_RECORD_QUARANTINE. In R2/B, E08 still has amount≠ledger ⇒ BLOCK_PUBLISH, even though the total finding count dropped from R1/B=4 down to 3.

### 10.3. Why Can a RECONCILED Run Still Be BLOCK_PUBLISH?

- `RECONCILED` means **the check report is complete, matches the source/rule scope, and retains full evidence**.
- `BLOCK_PUBLISH` means **verified hard-rule violations were found**, forbidding publication under policy.
- `HOLD_RECORD_QUARANTINE` means soft findings exist, requiring affected records/scopes to be held or partial release approval.
- `HOLD_EVIDENCE` means there is not yet enough evidence to classify data quality.
- `PASS_FULL` requires every required control to be evaluated with sufficient evidence and zero publication-blocking violations.

**Do not confuse run execution state with publication decision.** A properly completed run can uncover severe bad data. Conversely, a run missing rules cannot be granted PASS merely because it has zero findings.

### 10.4. Comparing Two Evaluations by the Same Logical Keys

~~~sql
WITH before AS (
    SELECT tenant_id,event_id,rule_id
    FROM dq_findings WHERE run_id='R1'
),
after AS (
    SELECT tenant_id,event_id,rule_id
    FROM dq_findings WHERE run_id='R2'
),
comparison AS (
    SELECT
        COALESCE(b.tenant_id,a.tenant_id) AS tenant_id,
        COALESCE(b.event_id,a.event_id) AS event_id,
        COALESCE(b.rule_id,a.rule_id) AS rule_id,
        CASE
            WHEN b.rule_id IS NOT NULL
             AND a.rule_id IS NULL THEN 'RESOLVED'
            WHEN b.rule_id IS NULL
             AND a.rule_id IS NOT NULL THEN 'NEW'
            ELSE 'STILL_FAILING'
        END AS transition
    FROM before b
    FULL OUTER JOIN after a
      ON a.tenant_id=b.tenant_id
     AND a.event_id=b.event_id
     AND a.rule_id=b.rule_id
)
SELECT transition,COUNT(*) AS findings
FROM comparison
GROUP BY transition
ORDER BY transition;
~~~

Result:

| Transition | Finding occurrences | Explanation |
| --- | ---: | --- |
| **RESOLVED** | **4** | E02 required, E03 amount+ledger, E09 currency. |
| **STILL_FAILING** | **5** | E05/E06 uniqueness, E08 ledger, E10 FK, E11 timeliness. |
| **NEW** | **0** | No new findings occurred in the fixture. |

This comparison holds when **policy v1/eligibility and business scope** remain unchanged. If the rule version changes, you need a **fixed-policy replay/bridge**; you cannot call a finding's disappearance a source correction simply because it no longer appears in the new run.

### 10.5. Comparing Source Revisions of Corrected Events

~~~sql
SELECT
    a.tenant_id,a.event_id,
    a.source_revision AS before_revision,
    b.source_revision AS after_revision,
    a.source_record_ref AS before_ref,
    b.source_record_ref AS after_ref
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
WHERE a.snapshot_id='S1'
  AND b.snapshot_id='S2'
  AND a.source_revision<>b.source_revision
ORDER BY a.tenant_id,a.event_id;
~~~

Expect only **E02, E03, E09** to increment `source_revision=1→2`. R1 still retains its errors, while R2 stores new verdicts without overwriting the originals. E08 and E10 **remain invalid** in both snapshots; a system reporting “R2 improved by 44%” without distinguishing resolved vs remaining is insufficient to drive remediation.

---

## 11. Audit Ledger, Run Reconciliation, and Publication Permissions

### 11.1. Verifying Conditions Before Transitioning a Run to RECONCILED

~~~sql
DO $$
DECLARE
    r1_count bigint;
    r2_count bigint;
    r1_fail bigint;
    r2_fail bigint;
    r1_sample bigint;
    r2_sample bigint;
BEGIN
    SELECT COUNT(*) INTO r1_count
    FROM dq_rule_results WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_count
    FROM dq_rule_results WHERE run_id='R2';

    SELECT COUNT(*) INTO r1_fail
    FROM dq_findings WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_fail
    FROM dq_findings WHERE run_id='R2';

    SELECT COUNT(*) INTO r1_sample
    FROM dq_error_samples WHERE run_id='R1';

    SELECT COUNT(*) INTO r2_sample
    FROM dq_error_samples WHERE run_id='R2';

    IF r1_count<>84 OR r2_count<>84
      OR r1_fail<>9 OR r2_fail<>5
      OR r1_sample<>3 OR r2_sample<>3 THEN
        RAISE EXCEPTION
            'DQ fixture counts do not match oracle';
    END IF;

    IF EXISTS (
        SELECT 1 FROM dq_scope_coverage
        WHERE coverage_state<>'COVERED'
    ) THEN
        RAISE EXCEPTION
            'Source or rule execution not covered';
    END IF;

    IF EXISTS (
        SELECT 1 FROM dq_rule_results
        GROUP BY run_id,tenant_id,event_id,rule_id
        HAVING COUNT(*)<>1
    ) THEN
        RAISE EXCEPTION
            'Duplicate event-rule outcome';
    END IF;

    RAISE NOTICE
        'DQ fixture is reconciled: R1=9 and R2=5 findings';
END $$;
~~~

The conditions above are **minimal fixture checks** and do not replace the set-equality checks in Section 9 or field/evidence parity. Production requires **atomic batch writes, reviewer approval, source/checksum validation, and canary replay** before considering a run reconciled.

### 11.2. Updating Run State Without Altering Historical Verdicts/Findings

~~~sql
UPDATE dq_run_registry
SET state='RECONCILED',
    completed_at=assessment_as_of
WHERE run_id IN ('R1','R2')
  AND state='RUNNING';

SELECT
    run_id,snapshot_id,policy_version,
    state,completed_at
FROM dq_run_registry
ORDER BY run_id;
~~~

Expect both runs to be `RECONCILED`. `completed_at=assessment_as_of` in the fixture is the **declared** processing timestamp; production must use the actual transaction completion time and never backdate it to hide an SLA breach.

**Important detail:** The `dq_computed_verdicts` view in Section 6 filters `state='RUNNING'` because it is used to compute data during write preparation. After updating the state, that view returns no rows for R1/R2; **the evidence remains in `dq_rule_results` and `dq_findings`**, and subsequent queries use the persisted tables. This is intentional: a staging computation query is not an immutable ledger.

### 11.3. Append-Only Audit Events for Runs and Corrections

~~~sql
CREATE TEMP TABLE dq_audit_events (
    audit_event_id bigint GENERATED ALWAYS
        AS IDENTITY PRIMARY KEY,
    run_id text NOT NULL REFERENCES dq_run_registry(run_id),
    business_event_id text NOT NULL,
    event_type text NOT NULL,
    actor_id text NOT NULL,
    audit_time timestamptz NOT NULL,
    details jsonb NOT NULL,
    UNIQUE (run_id,business_event_id,event_type)
);

INSERT INTO dq_audit_events (
    run_id,business_event_id,event_type,
    actor_id,audit_time,details
)
SELECT
    r.run_id,'__RUN__','RUN_RECONCILED',
    'fixture-runner',r.completed_at,
    JSONB_BUILD_OBJECT(
        'source_snapshot',r.snapshot_id,
        'rule_policy',r.policy_version,
        'reference_snapshot',r.reference_snapshot_id,
        'evaluator',r.evaluator_version
    )
FROM dq_run_registry r
WHERE r.state='RECONCILED';

INSERT INTO dq_audit_events (
    run_id,business_event_id,event_type,
    actor_id,audit_time,details
)
SELECT
    'R2',b.event_id,'SOURCE_CORRECTION_OBSERVED',
    'fixture-runner',r.assessment_as_of,
    JSONB_BUILD_OBJECT(
        'old_revision',a.source_revision,
        'new_revision',b.source_revision,
        'old_source_ref',a.source_record_ref,
        'new_source_ref',b.source_record_ref
    )
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
JOIN dq_run_registry r
  ON r.run_id='R2'
WHERE a.snapshot_id='S1'
  AND b.snapshot_id='S2'
  AND b.source_revision>a.source_revision;

SELECT
    run_id,event_type,COUNT(*) AS audit_count
FROM dq_audit_events
GROUP BY run_id,event_type
ORDER BY run_id,event_type;
~~~

Result: **1 RUN_RECONCILED event in R1**, **1 RUN_RECONCILED and 3 SOURCE_CORRECTION_OBSERVED in R2**. The actor/time values are **fixture assumptions**, with no digital signatures or tamper-resistance guarantees. Production requires an audit service/protected write credentials, access logs, immutable storage or WORM where applicable, retention/legal hold, and approver verification rather than accepting an arbitrary `actor_id` from the client.

### 11.4. Recording Remediation State Must Not Delete Findings

A separate incident workflow can use:

| Field | Example | Principle |
| --- | --- | --- |
| `issue_id` | ISSUE-A-E03-AMOUNT | Stable across multiple runs for the same business violation. |
| `finding_refs` | R1/E03/AMOUNT + R1/E03/LEDGER | One event can have multiple findings. |
| `state` | OPEN → CORRECTION_APPLIED → VERIFIED → CLOSED | Do not auto-transition to CLOSED merely when a job receives a new payload. |
| `correction_ref` | record-ref:S2:A:E03:rev2 | Opaque link to the new source revision. |
| `verified_by` | business owner/steward | Requires approval, not self-asserted by the engine. |
| `consumer_ack` | ACK_PENDING/ACKED | Previously published results may require restatement. |
| `exception/waiver` | Scope and expiry | Does not erase original violation counters. |

**Avoid workflows that update findings to PASS**. Findings are evidence that **R1 had a FAIL**; R2 records a PASS verdict under the new run. An incident can be CLOSED once corrected data and downstream ACKs are verified, without erasing R1's history.

---

## 12. Access Control Governance and Evidence Lifecycle

### 12.1. Store Minimal Metadata; Keep Raw Payloads in a Protected Store

An error sample is often read by many people. If you copy the entire order JSON containing PII into dashboards or chat alerts, sharing permissions and retention become difficult to control. Minimum approach:

- Keep `tenant_id`, opaque `source_record_ref`, revision, and rule/reason IDs.
- Keep only field-level **safe aggregates**, e.g. `amount_negative=true`, without needing to store account numbers.
- Place raw evidence in an encrypted store with ACLs, access auditing, and purpose limitations.
- When a reviewer opens a ref, re-check tenant authorization and permission to view sensitive fields.
- Never put raw source data in URL query strings, logs, error pages, or high-cardinality metrics labels.
- Maintain clear procedures for redaction/dedup, deletion requests, retention, and legal holds.
- Never call unsalted MD5/SHA256 on email/phone “anonymization”; small-domain identifiers can be guessed.
- If integrity verification is required, use source-native signed metadata or keyed digests aligned with policy and key management.

### 12.2. Role-Based and Tenant-Scoped Access Control

| Role | Permissions to consider |
| --- | --- |
| **Data quality service** | Write runs/verdicts/findings and read authorized inputs; never mutate business data. |
| **Data steward** | View findings/related evidence for assigned scope, assign reasons/adjudication. |
| **Business owner** | Approve rules/thresholds/exceptions and publication risk within scope. |
| **On-call operator** | View run health and safe metadata, trigger replays/corrections; does not necessarily view PII. |
| **Consumer** | View gate status, approved aggregates, and correction manifests; does not see raw samples by default. |
| **Auditor** | Read-only historical lineage with retention and purpose controls. |

In production PostgreSQL, you can use **RLS**, masked views, scoped roles, KMS, and audit extensions depending on architecture; **do not copy the TEMP statements from this lesson and assume tenant isolation is protected**. Real controls require a threat model and privilege-escalation testing, including indirect leakage via counts or labels.

### 12.3. Retention Must Not Break Reproducibility

A policy may have different tiers:

- **Run summaries and quality decisions:** retain per audit/business contract requirements.
- **Rule verdict/finding metadata:** retain long enough for reproducibility and RCA; controlled partitioning/TTL.
- **Raw payload/reference blobs:** shorter retention if sensitive; encryption, ACLs, and legal holds.
- **Error samples:** limited to reviewer purpose, purge upon expiration, avoid unintended copies.
- **Source manifests/offsets/version hashes:** sufficient to verify historical completeness and lineage.
- **Correction/consumer acknowledgements:** retain per financial/contractual data obligations.

When original payloads cannot be retained due to privacy requirements, store **authoritative substitute evidence** (versioned source attestations, signed hashes, or redacted canonical features) and state **replay limitations**. Do not promise “reproducible forever” if required inputs have been lawfully deleted.

### 12.4. True Immutability Requires More Than a PRIMARY KEY

A PRIMARY KEY only prevents two rows with the same key; **it does not prevent UPDATE or DELETE**. Achieving write-once/tamper-resistant guarantees requires storage design, roles, append-only enforcement, WORM/retention, transaction logs, approvals, audit integrity, and separation of duties. **`dq_rule_results` simulates append-only because this lesson executes no UPDATE/DELETE on it**, which does not mean TEMP tables are inherently immutable.

---

## 13. Idempotency, Crash Recovery, and Versioning

### 13.1. Same Run ID: Identical Replay or Conflict?

| Scenario | Safe handling |
| --- | --- |
| Retry resends an **identical** verdict row | Allow no-op **after** verifying matching source/rule/evidence/version. |
| Same key but different verdict/reason | **CONFLICT**, HOLD, and open an incident; do not silently overwrite. |
| Source correction with same event ID | **New run** linked to the new source revision; do not modify R1. |
| Rule predicate/threshold changes | New rule version and new run; preserve old/new outcomes. |
| Reference snapshot changes | New run/evidence version; invalidate affected child checks. |
| CDC delete/tombstone | Retract active state, store deletion evidence, and re-evaluate related groups. |
| Crash after writing verdicts, before writing findings | Do not promote run state; idempotent retry or atomic rebuild. |
| Crash after checkpoint, before writing output | Must recover/replay from a consistent checkpoint without losing output. |

### 13.2. Avoid Blindly Using `ON CONFLICT DO NOTHING`

Example of **conflict checking before retry** with the same persisted key:

~~~sql
-- Check if the recomputed view for RUNNING attempts
-- differs from persisted verdicts. After RECONCILED, a replay
-- must create a new attempt/run or access the snapshot
-- with an independent engine, not reuse the state-filtered view.
SELECT
    old.run_id,old.tenant_id,old.event_id,old.rule_id,
    old.verdict AS persisted_verdict,
    new.verdict AS recomputed_verdict,
    old.reason_code AS persisted_reason,
    new.reason_code AS recomputed_reason
FROM dq_rule_results old
JOIN dq_computed_verdicts new
  ON new.run_id=old.run_id
 AND new.tenant_id=old.tenant_id
 AND new.event_id=old.event_id
 AND new.rule_id=old.rule_id
WHERE old.verdict IS DISTINCT FROM new.verdict
   OR old.reason_code IS DISTINCT FROM new.reason_code
   OR old.source_revision<>new.source_revision
   OR old.source_record_ref IS DISTINCT FROM
      new.source_record_ref;
~~~

**After Section 11.2**, R1/R2 are already RECONCILED so the `dq_computed_verdicts` view returns no rows; the query above only illustrates the **conflict-comparison technique while a run is still RUNNING**, not a retroactive replay proof after running the entire lesson. To test after completion, run an independent evaluator on the source snapshots under a new run ID/attempt and compare exact output sets/fields. Do not call a 0-row result a “verified replay” if there were actually no rows to compare.

### 13.3. Transaction Outline for Production

~~~text
BEGIN TRANSACTION
  1. Claim run ID + fixed source snapshot/manifest/version
  2. Validate expected scope and reference finality
  3. Stage event-rule verdicts with unique immutable keys
  4. Compare staged conflicts against committed rows
  5. Persist every verdict and full verified finding set
  6. Build risk-ranked investigation samples
  7. Reconcile exact expected IDs and rule assignments
  8. Persist coverage/run summary and publication gate
  9. Append audit event / outbox for consumer notifications
 10. Commit data, checkpoint and run state consistently
COMMIT
~~~

In distributed systems, a single transaction spanning DB/Kafka/object store is rarely feasible, so you need **outbox/inbox, idempotent sinks, checkpoint fencing, retries, and independent reconciliation**. Never claim exactly-once merely because a PK blocks duplicate inserts; duplicate source effects or lost notifications can still occur.

## 14. Java 17: Independent Evaluation and Traceability Checks

The program below uses **Java 17 and the standard library** to independently build the 12 logical orders across two snapshots and emit **verdicts**, **findings**, and **sample events** under the same policy, **without reading the SQL results**. The goal is to cross-check logic and key invariants, not to replace PostgreSQL, a truth source, or a production audit management system.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class TraceableQualityResultLedger {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Rule(
        String id,String dimension,boolean hard
    ) {}

    record Order(
        String snapshot,String tenant,String eventId,
        int sourceRevision,String businessKey,
        String customerId,BigDecimal amount,
        BigDecimal ledgerAmount,String currency,
        Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {}

    record Outcome(Verdict verdict,String reason) {}

    record Result(
        String run,String tenant,String eventId,
        String ruleId,Verdict verdict,String reason,
        int sourceRevision,String sourceRef
    ) {}

    record Finding(
        String run,String tenant,String eventId,
        String ruleId,String reason,boolean hard,
        int sourceRevision,String sourceRef
    ) {}

    record Sample(
        String run,int rank,String tenant,
        String eventId,boolean hard,
        int findingCount,List<String> reasonRuleIds
    ) {}

    record Candidate(
        String run,String tenant,String eventId,
        boolean hard,int findingCount,
        List<String> reasonRuleIds
    ) {}

    static class Counts {
        int pass,fail,unknown,notApplicable;

        void add(Verdict v) {
            switch (v) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
                case NOT_APPLICABLE -> notApplicable++;
            }
        }

        int total() {
            return pass+fail+unknown+notApplicable;
        }

        int eligible() {
            return pass+fail+unknown;
        }
    }

    static final List<Rule> RULES = List.of(
        new Rule(
            "CUSTOMER_REQUIRED","COMPLETENESS",false
        ),
        new Rule(
            "AMOUNT_POSITIVE","VALIDITY",true
        ),
        new Rule(
            "CURRENCY_ALLOWED","VALIDITY",false
        ),
        new Rule(
            "LEDGER_MATCH","ACCURACY",true
        ),
        new Rule(
            "CUSTOMER_FK","CONSISTENCY",false
        ),
        new Rule(
            "ORDER_KEY_UNIQUE","UNIQUENESS",false
        ),
        new Rule(
            "RECEIVED_ON_TIME","TIMELINESS",false
        )
    );

    static void require(boolean condition,String message) {
        if (!condition)
            throw new AssertionError(message);
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    static String eventId(int n) {
        return String.format(
            java.util.Locale.ROOT,"E%02d",n
        );
    }

    static Order create(String snapshot,int n) {
        String tenant=n<=6 ? "A" : "B";
        String id=eventId(n);
        boolean corrected=snapshot.equals("S2")
            && (n==2 || n==3 || n==9);
        int revision=corrected ? 2 : 1;

        String businessKey=(n==5 || n==6)
            ? "A-DUP" : "ORD-"+id;

        String customer=n==2 && snapshot.equals("S1")
            ? null : n==10 ? "C999"
                : tenant.equals("A") ? "A01" : "B01";

        BigDecimal amount=n==3
                && snapshot.equals("S1")
            ? money("-20.00")
            : n==8 ? money("90.00")
            : money("100.00");

        String currency=n==9 && snapshot.equals("S1")
            ? "XXX" : "VND";

        Instant eventAt=Instant.parse(
            "2026-12-09T02:00:00Z"
        );
        Instant receivedAt=Instant.parse(
            n==11 ? "2026-12-09T02:25:00Z"
                  : "2026-12-09T02:05:00Z"
        );

        String sourceRef="record-ref:"+snapshot+":"
            +tenant+":"+id+":rev"+revision;

        return new Order(
            snapshot,tenant,id,revision,
            businessKey,customer,amount,money("100.00"),
            currency,eventAt,receivedAt,sourceRef
        );
    }

    static List<Order> sourceRows() {
        List<Order> rows=new ArrayList<>();
        for (String snapshot : List.of("S1","S2")) {
            for (int n=1;n<=12;n++) {
                rows.add(create(snapshot,n));
            }
        }
        return List.copyOf(rows);
    }

    static String key(Order e) {
        return e.snapshot()+"|"+e.tenant()
            +"|"+e.businessKey();
    }

    static Map<String,Integer> duplicateGroupSizes(
        List<Order> rows
    ) {
        Map<String,Integer> counts=new HashMap<>();
        for (Order e:rows)
            counts.merge(key(e),1,Integer::sum);
        return counts;
    }

    static Outcome out(Verdict v,String reason) {
        return new Outcome(v,reason);
    }

    static Outcome evaluate(
        Order e,Rule rule,
        Map<String,Integer> duplicateSizes,
        boolean referenceFinal
    ) {
        return switch (rule.id()) {
            case "CUSTOMER_REQUIRED" -> {
                boolean missing=e.customerId()==null
                    || e.customerId().trim().isEmpty();
                yield missing
                    ? out(Verdict.FAIL,"REQUIRED_ID_MISSING")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "AMOUNT_POSITIVE" -> {
                boolean invalid=e.amount()==null
                    || e.amount().signum()<=0;
                yield invalid
                    ? out(Verdict.FAIL,"AMOUNT_NOT_POSITIVE")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "CURRENCY_ALLOWED" -> {
                boolean invalid=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield invalid
                    ? out(Verdict.FAIL,"CURRENCY_NOT_ALLOWED")
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "LEDGER_MATCH" -> {
                if (e.ledgerAmount()==null)
                    yield out(
                        Verdict.UNKNOWN,
                        "LEDGER_EVIDENCE_MISSING"
                    );
                boolean mismatch=e.amount()==null
                    || e.amount().compareTo(
                        e.ledgerAmount()
                    )!=0;
                yield mismatch
                    ? out(
                        Verdict.FAIL,
                        "AMOUNT_LEDGER_MISMATCH"
                    )
                    : out(Verdict.PASS,"CHECK_OK");
            }

            case "CUSTOMER_FK" -> {
                if (e.customerId()==null
                        || e.customerId().trim().isEmpty())
                    yield out(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY_TO_CHECK"
                    );
                if (!referenceFinal)
                    yield out(
                        Verdict.UNKNOWN,
                        "REFERENCE_NOT_FINAL"
                    );
                boolean parentExists =
                    e.tenant().equals("A")
                    && e.customerId().equals("A01")
                    || e.tenant().equals("B")
                    && e.customerId().equals("B01");
                yield parentExists
                    ? out(Verdict.PASS,"CHECK_OK")
                    : out(Verdict.FAIL,"PARENT_NOT_FOUND");
            }

            case "ORDER_KEY_UNIQUE" ->
                duplicateSizes.getOrDefault(key(e),0)>1
                    ? out(
                        Verdict.FAIL,
                        "DUPLICATE_ORDER_KEY"
                    )
                    : out(Verdict.PASS,"CHECK_OK");

            case "RECEIVED_ON_TIME" ->
                e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                )
                    ? out(
                        Verdict.FAIL,
                        "SLA_LATE_ARRIVAL"
                    )
                    : out(Verdict.PASS,"CHECK_OK");

            default -> throw new IllegalArgumentException(
                "UNKNOWN_RULE_"+rule.id()
            );
        };
    }

    static String runId(String snapshot) {
        return snapshot.equals("S1") ? "R1" : "R2";
    }

    static List<Result> verdicts(
        List<Order> rows,
        Map<String,Integer> groupSizes
    ) {
        List<Result> result=new ArrayList<>();
        for (Order e:rows) {
            for (Rule rule:RULES) {
                Outcome outcome=evaluate(
                    e,rule,groupSizes,true
                );
                result.add(new Result(
                    runId(e.snapshot()),
                    e.tenant(),e.eventId(),rule.id(),
                    outcome.verdict(),outcome.reason(),
                    e.sourceRevision(),e.sourceRef()
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Finding> findings(List<Result> rows) {
        Map<String,Boolean> hardByRule=
            new HashMap<>();
        for (Rule r:RULES)
            hardByRule.put(r.id(),r.hard());

        List<Finding> findings=new ArrayList<>();
        for (Result r:rows) {
            if (r.verdict()!=Verdict.FAIL) continue;
            findings.add(new Finding(
                r.run(),r.tenant(),r.eventId(),
                r.ruleId(),r.reason(),
                hardByRule.get(r.ruleId()),
                r.sourceRevision(),r.sourceRef()
            ));
        }
        return List.copyOf(findings);
    }

    static List<Sample> samples(
        List<Finding> allFindings
    ) {
        Map<String,List<Finding>> byRunEvent=
            new TreeMap<>();

        for (Finding f:allFindings) {
            String k=f.run()+"|"+f.tenant()
                    +"|"+f.eventId();
            byRunEvent.computeIfAbsent(
                k,x->new ArrayList<>()
            ).add(f);
        }

        Map<String,List<Candidate>> byRun=
            new TreeMap<>();

        for (List<Finding> group:byRunEvent.values()) {
            Finding first=group.get(0);
            List<String> reasons=group.stream()
                .map(Finding::ruleId)
                .sorted().toList();

            Candidate c=new Candidate(
                first.run(),first.tenant(),
                first.eventId(),
                group.stream().anyMatch(Finding::hard),
                group.size(),reasons
            );
            byRun.computeIfAbsent(
                c.run(),x->new ArrayList<>()
            ).add(c);
        }

        List<Sample> chosen=new ArrayList<>();
        for (Map.Entry<String,List<Candidate>>
                entry:byRun.entrySet()) {
            List<Candidate> ranked=entry.getValue();
            ranked.sort((a,b)->{
                int cmp=Boolean.compare(
                    b.hard(),a.hard()
                );
                if (cmp!=0) return cmp;

                cmp=Integer.compare(
                    b.findingCount(),a.findingCount()
                );
                if (cmp!=0) return cmp;

                cmp=a.tenant().compareTo(b.tenant());
                if (cmp!=0) return cmp;

                return a.eventId().compareTo(
                    b.eventId()
                );
            });

            for (int i=0;i<Math.min(3,ranked.size());i++) {
                Candidate c=ranked.get(i);
                chosen.add(new Sample(
                    c.run(),i+1,c.tenant(),
                    c.eventId(),c.hard(),
                    c.findingCount(),c.reasonRuleIds()
                ));
            }
        }
        return List.copyOf(chosen);
    }

    static Counts counts(
        List<Result> results,String run,String tenant
    ) {
        Counts c=new Counts();
        for (Result r:results) {
            if (r.run().equals(run)
                    && (tenant==null
                        || r.tenant().equals(tenant)))
                c.add(r.verdict());
        }
        return c;
    }

    static int hardFindings(
        List<Finding> findings,
        String run,String tenant
    ) {
        return (int)findings.stream()
            .filter(f->f.run().equals(run)
                && f.tenant().equals(tenant)
                && f.hard())
            .count();
    }

    static void checkScope(
        List<Result> results,
        List<Finding> findings,
        String run,String tenant,
        int pass,int fail,int na,int hard
    ) {
        Counts c=counts(results,run,tenant);
        require(
            c.pass==pass && c.fail==fail
            && c.unknown==0 && c.notApplicable==na
            && c.total()==42,
            "SCOPE_COUNTER_"+run+"_"+tenant
        );
        require(
            hardFindings(findings,run,tenant)==hard,
            "SCOPE_HARD_"+run+"_"+tenant
        );
    }

    static void checkRule(
        List<Result> results,String run,
        String ruleId,int pass,int fail,int na
    ) {
        Counts c=new Counts();
        for (Result r:results)
            if (r.run().equals(run)
                    && r.ruleId().equals(ruleId))
                c.add(r.verdict());

        require(
            c.pass==pass && c.fail==fail
            && c.unknown==0 && c.notApplicable==na
            && c.total()==12,
            "RULE_COUNTER_"+run+"_"+ruleId
        );
    }

    static int affectedIds(
        List<Finding> findings,String run
    ) {
        return (int)findings.stream()
            .filter(f->f.run().equals(run))
            .map(Finding::eventId)
            .distinct().count();
    }

    public static void main(String[] args) {
        List<Order> source=sourceRows();
        Map<String,Integer> duplicates=
            duplicateGroupSizes(source);
        List<Result> results=verdicts(source,duplicates);
        List<Finding> findings=findings(results);
        List<Sample> samples=samples(findings);

        require(source.size()==24,"SOURCE_SNAPSHOTS");
        require(RULES.size()==7,"RULE_CATALOG");
        require(results.size()==168,"RESULT_COUNT");

        Set<String> resultKeys=new HashSet<>();
        for (Result r:results) {
            String key=r.run()+"|"+r.tenant()
                +"|"+r.eventId()+"|"+r.ruleId();
            require(
                resultKeys.add(key),
                "DUPLICATE_EVENT_RULE_KEY"
            );
        }

        Counts r1=counts(results,"R1",null);
        Counts r2=counts(results,"R2",null);
        require(
            r1.total()==84 && r1.pass==74
            && r1.fail==9 && r1.unknown==0
            && r1.notApplicable==1,
            "R1_TOTALS"
        );
        require(
            r2.total()==84 && r2.pass==79
            && r2.fail==5 && r2.unknown==0
            && r2.notApplicable==0,
            "R2_TOTALS"
        );

        require(
            affectedIds(findings,"R1")==8
            && affectedIds(findings,"R2")==5,
            "DISTINCT_AFFECTED"
        );

        checkScope(results,findings,"R1","A",36,5,1,2);
        checkScope(results,findings,"R1","B",38,4,0,1);
        checkScope(results,findings,"R2","A",40,2,0,0);
        checkScope(results,findings,"R2","B",39,3,0,1);

        // Golden: each run has 12 evaluations for each rule.
        checkRule(
            results,"R1","CUSTOMER_REQUIRED",11,1,0
        );
        checkRule(
            results,"R1","AMOUNT_POSITIVE",11,1,0
        );
        checkRule(
            results,"R1","CURRENCY_ALLOWED",11,1,0
        );
        checkRule(
            results,"R1","LEDGER_MATCH",10,2,0
        );
        checkRule(
            results,"R1","CUSTOMER_FK",10,1,1
        );
        checkRule(
            results,"R1","ORDER_KEY_UNIQUE",10,2,0
        );
        checkRule(
            results,"R1","RECEIVED_ON_TIME",11,1,0
        );

        checkRule(
            results,"R2","CUSTOMER_REQUIRED",12,0,0
        );
        checkRule(
            results,"R2","AMOUNT_POSITIVE",12,0,0
        );
        checkRule(
            results,"R2","CURRENCY_ALLOWED",12,0,0
        );
        checkRule(
            results,"R2","LEDGER_MATCH",11,1,0
        );
        checkRule(
            results,"R2","CUSTOMER_FK",11,1,0
        );
        checkRule(
            results,"R2","ORDER_KEY_UNIQUE",10,2,0
        );
        checkRule(
            results,"R2","RECEIVED_ON_TIME",11,1,0
        );

        require(samples.size()==6,"SAMPLE_ROWS");
        List<String> r1Sample=samples.stream()
            .filter(s->s.run().equals("R1"))
            .map(Sample::eventId).toList();
        List<String> r2Sample=samples.stream()
            .filter(s->s.run().equals("R2"))
            .map(Sample::eventId).toList();

        require(
            r1Sample.equals(List.of("E03","E08","E02")),
            "R1_RISK_SAMPLE"
        );
        require(
            r2Sample.equals(List.of("E08","E05","E06")),
            "R2_RISK_SAMPLE"
        );

        int r1SampleFindings=samples.stream()
            .filter(s->s.run().equals("R1"))
            .mapToInt(Sample::findingCount).sum();
        int r2SampleFindings=samples.stream()
            .filter(s->s.run().equals("R2"))
            .mapToInt(Sample::findingCount).sum();

        require(
            r1SampleFindings==4
            && r2SampleFindings==3,
            "SAMPLE_REFERENCES"
        );

        // E03: two FAILs in R1, no FAIL remaining in R2.
        require(
            findings.stream().filter(
                f->f.run().equals("R1")
                    && f.eventId().equals("E03")
            ).count()==2,
            "E03_MULTI_RULE"
        );
        require(
            findings.stream().noneMatch(
                f->f.run().equals("R2")
                    && f.eventId().equals("E03")
            ),
            "E03_CORRECTION"
        );

        // Source correction: only E02/E03/E09 have revision2.
        List<String> revisions=source.stream()
            .filter(o->o.snapshot().equals("S2")
                    && o.sourceRevision()==2)
            .map(Order::eventId).sorted().toList();
        require(
            revisions.equals(List.of("E02","E03","E09")),
            "CORRECTION_REVISIONS"
        );

        // Missing truth/ref => UNKNOWN, no false PASS.
        Order original=create("S1",1);
        Order withoutLedger=new Order(
            original.snapshot(),original.tenant(),
            original.eventId(),original.sourceRevision(),
            original.businessKey(),original.customerId(),
            original.amount(),null,original.currency(),
            original.eventAt(),original.receivedAt(),
            original.sourceRef()
        );

        Rule ledger=RULES.stream().filter(
            r->r.id().equals("LEDGER_MATCH")
        ).findFirst().orElseThrow();

        Rule fk=RULES.stream().filter(
            r->r.id().equals("CUSTOMER_FK")
        ).findFirst().orElseThrow();

        require(
            evaluate(
                withoutLedger,ledger,duplicates,true
            ).verdict()==Verdict.UNKNOWN,
            "LEDGER_UNKNOWN_NOT_PASS"
        );
        require(
            evaluate(
                original,fk,duplicates,false
            ).verdict()==Verdict.UNKNOWN,
            "REF_UNKNOWN_NOT_PASS"
        );
        require(
            evaluate(
                create("S1",2),fk,duplicates,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "FK_MISSING_KEY_MUST_BE_NA"
        );

        System.out.printf(
            "R1 events=12 verdicts=%d PASS=%d FAIL=%d "
            +"NA=%d affected=%d samples=%d linked=%d%n",
            r1.total(),r1.pass,r1.fail,
            r1.notApplicable,affectedIds(findings,"R1"),
            r1Sample.size(),r1SampleFindings
        );
        System.out.printf(
            "R2 events=12 verdicts=%d PASS=%d FAIL=%d "
            +"NA=%d affected=%d samples=%d linked=%d%n",
            r2.total(),r2.pass,r2.fail,
            r2.notApplicable,affectedIds(findings,"R2"),
            r2Sample.size(),r2SampleFindings
        );
        System.out.println(
            "ALL_TRACEABILITY_FIXTURE_CHECKS_PASS"
        );
    }
}
~~~

### 14.1. Expected Java 17 Output

~~~text
R1 events=12 verdicts=84 PASS=74 FAIL=9 NA=1 affected=8 samples=3 linked=4
R2 events=12 verdicts=84 PASS=79 FAIL=5 NA=0 affected=5 samples=3 linked=3
ALL_TRACEABILITY_FIXTURE_CHECKS_PASS
~~~

Java **independently checks the pre/post-correction counts**, the four tenant/run scopes, all 14 run×rule pairs, revision2 sources, and sample ranks. The code does not actually write to PostgreSQL or certify source truth; storage/retrieval/supersession functionality can use these golden cases as **inputs for integration tests**. Production must add schema contracts, cross-partition source identities, evidence access control, failure recovery, and SQL/Java consistency checks.

### 14.2. Invariants to Compare at Record Level, Not Just Totals

- `(snapshot_id,tenant_id,event_id,source_revision)` from Java must match SQL's source snapshot.
- `(run_id,tenant_id,event_id,rule_id,verdict,reason)` must match row by row.
- For `LEDGER_MATCH`, NULL truth must yield UNKNOWN and `BigDecimal.compareTo` must compare currency/scale accurately.
- For `CUSTOMER_FK`, missing key ⇒ N/A; unfinalized reference ⇒ UNKNOWN; key absent in final master ⇒ FAIL.
- For `ORDER_KEY_UNIQUE`, group size must be scoped by **snapshot and tenant**, not just order-key text.
- For `RECEIVED_ON_TIME`, Java's UTC timestamps must correspond to `09:00+07` in PostgreSQL.
- For samples, both **selected event IDs and all reasonRuleIds** must match, not just sample count.
- For findings, one event can have multiple violations; do not multiply `affected_event_count`.
- For runs, expected event×rule coverage and the source manifest must be checked; 0 findings does **not** by itself prove the job ran.

If Java and SQL share the same wrong business definition, they will still agree. Therefore test truth must have an independent **business owner/reference authority**, not merely agreement between two programs.

---

## 15. Monitoring the Quality of the Result Storage System Itself

### 15.1. Four Layers of Metrics

| Layer | Metric | When to alert |
| --- | --- | --- |
| **Source/coverage** | expected IDs vs observed IDs, missing manifests, CDC gaps, late source versions | Data received, but source evidence is incomplete. |
| **Rule execution** | expected event×rule vs persisted verdict, unknown_count, rule version drift | Rule failed, timed out, was skipped, or evaluated the wrong scope. |
| **Evidence storage** | persisted findings vs FAIL verdicts, sample refs missing, write/retry conflicts, audit lag | Evaluated, but findings were lost or traceability broke. |
| **Outcome/remediation** | hard findings, affected keys, quarantine age, correction cycle time, consumer ACK lag | Real errors remain unresolved or consumers still use an invalid revision. |

### 15.2. Alert Query Pattern for Missing Findings/Samples

~~~sql
WITH finding_counts AS (
    SELECT run_id,COUNT(*) AS finding_rows
    FROM dq_findings GROUP BY run_id
),
verdict_fail_counts AS (
    SELECT
        run_id,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS fail_verdicts
    FROM dq_rule_results
    GROUP BY run_id
),
sample_counts AS (
    SELECT
        run_id,
        COUNT(*) AS sample_events,
        COALESCE(SUM(finding_count),0)
            AS linked_findings
    FROM dq_error_samples
    GROUP BY run_id
)
SELECT
    r.run_id,
    COALESCE(f.finding_rows,0) AS persisted_findings,
    COALESCE(v.fail_verdicts,0) AS evaluated_failures,
    COALESCE(s.sample_events,0) AS sampled_events,
    COALESCE(s.linked_findings,0) AS sampled_findings,
    CASE
        WHEN COALESCE(f.finding_rows,0)
             <>COALESCE(v.fail_verdicts,0)
            THEN 'ALERT_FINDING_LOSS'
        WHEN COALESCE(s.linked_findings,0)
             >COALESCE(f.finding_rows,0)
            THEN 'ALERT_SAMPLE_LINEAGE'
        ELSE 'STORAGE_COUNTERS_RECONCILED'
    END AS storage_state
FROM dq_run_registry r
LEFT JOIN finding_counts f
  ON f.run_id=r.run_id
LEFT JOIN verdict_fail_counts v
  ON v.run_id=r.run_id
LEFT JOIN sample_counts s
  ON s.run_id=r.run_id
ORDER BY r.run_id;
~~~

Expect both R1/R2 to return `STORAGE_COUNTERS_RECONCILED`. This is only a **counter-level guardrail**; ref mapping mismatches can still slip through when counts match. Exact set diffs, checksums, and independent integrity/audit checks are needed.

### 15.3. Operational SLA Metrics

Track:

- `time_to_detect`: from source event to finding emission.
- `time_to_persist`: from verdict computation to ledger append.
- `time_to_quarantine`: from verified FAIL to record hold.
- `time_to_correct`: from finding to approved new source revision.
- `time_to_verify`: from correction to new run PASS reconciliation/approved exception.
- `consumer_ack_lag`: from corrected release to consumer acknowledgement.
- `late_event_fraction` and `reference_staleness`.
- `orphan_sample_refs`, `missing_manifest_scopes`, `rule_execution_coverage`.
- `audit_integrity_checks` and retention violations.

Do not mark an incident “resolved” simply because R2 has fewer findings. Consumers may have already ingested source S1, still requiring a correction/retraction and ACK verification.

## 16. Runbook: Tracing and Remediating Four Scenarios

### 16.1. Scenario A — R1 Has 9 Findings, R2 Has 5

**Symptom:** The dashboard reports `FAIL 9→5` after a correction; the business owner asks “which errors were fixed, and where did the old data go?”.

Actions:

1. Pin `run_id=R1/R2`, source `S1/S2`, rule version `v1`, and reference snapshot.
2. Verify the source manifest of 12 expected IDs in both runs, and confirm all four tenant/snapshot manifests are final.
3. Compare `dq_rule_results` and `dq_findings`, **not** just total counts.
4. Use the full outer join in Section 10.4 to classify **4 resolved / 5 still failing / 0 new**.
5. Confirm E02/E03/E09 have `source_revision 1→2`, rather than being filtered out of the report.
6. For E03, verify both `AMOUNT_POSITIVE` and `LEDGER_MATCH` now PASS against source/ledger authority.
7. For E08/E10/E11, keep incidents OPEN and do not mark them resolved.
8. For E05/E06, confirm the duplicate key in tenant A still persists.
9. Check which consumers received S1; if any, publish a versioned correction/restatement.
10. Record owner approval, consumer ACK, and SLA history. Never delete R1 findings.

**Required output:** state-transition table by exact keys, list of refs for the 3 corrections, affected consumer set, and open-issue backlog.

### 16.2. Scenario B — Error Sample Has 3 Records, but Dashboard Reports 9 Findings

**Symptom:** A reviewer inspects R1's sample pack containing E03/E08/E02 and asks why only 3 records appear when the full report says 9 errors.

Actions:

1. Confirm `selection_policy=RISK_RANKED_V1` with a quota of 3 affected events/run.
2. Verify sample rows are keyed uniquely by **run/tenant/event**.
3. Expand `reason_rule_ids` and `finding_refs` for each event.
4. E03 carries **two findings**, so 3 sample events link to **4 findings**.
5. Verify all 9 findings still exist in `dq_findings`.
6. Query full findings outside the sample to remediate the remaining issues.
7. Clearly label **SAMPLED_FOR_TRIAGE**, never to be used to infer population rates.
8. Enforce source ACLs when dereferencing record refs; never paste raw payloads into group chat.
9. Preserve `sample_version` if ranking/quotas change.
10. Expand quotas via a review decision rather than “trimming” full findings.

### 16.3. Scenario C — Reference Not Finalized, Yet Engine Stored PASS

**Symptom:** A record has a customer ID while the master source is not finalized, yet `CUSTOMER_FK` was recorded as PASS or verified FAIL.

Actions:

1. Check `reference_snapshot_id` and `finalized_at` against `assessment_as_of`.
2. Check source `event_time`, parent `valid_from`/`valid_to`, and tenant.
3. If the reference is not final, return **UNKNOWN/REFERENCE_NOT_FINAL**; do not force PASS/FAIL.
4. Check whether there is one or multiple candidates in the temporal reference; ambiguous matches must be held separately.
5. Determine how many verdicts are affected, not just one sample record.
6. Hold the run in `HOLD_EVIDENCE` if a required rule has not been verified.
7. Once the master is finalized, create a **new run/version**; do not mutate the old verdict to PASS.
8. Run an exact event×rule comparison, verifying source/source revision remained unchanged.
9. Notify source/reference owners if there is a CDC gap or late master delivery.
10. Record the correction decision and audit who/which source certified it.

### 16.4. Scenario D — Retry Causes Findings to Be Written Twice

**Symptom:** A job crashes after writing partial verdicts/findings and is rerun with the same ID.

Actions:

1. Lock the inputs via `run_id + snapshot/ref/policy/evaluator version`.
2. Distinguish an **identical-content** retry from a re-evaluation producing a different verdict.
3. Check PK `(run_id,tenant_id,event_id,rule_id)` and source revision.
4. If the row is identical, a no-op write is safe after comparing checksums/evidence.
5. If reason/verdict/source ref differs, return **CONFLICT**; do not mask errors with an upsert.
6. Verify finding count matches FAIL verdict count; no half-committed transactions.
7. Verify sample refs still point cleanly to full findings.
8. Advance the checkpoint/run state **after** outputs and audit/outbox are committed.
9. Reconcile against the source manifest + exact event×rule expected set.
10. If consistency cannot be proven, rebuild from the immutable source snapshot under a new run and log an incident.

**Never call a system “exactly-once” merely because `UNIQUE` prevents duplicate rows**. You must also test source duplicates, partial writes, sink retries, DB crashes, and external consumer notifications.

---

## 17. Golden Tests, Property Tests, and Mutation Tests

### 17.1. Golden Cases

| Case | Simulated data / fault | Expected result to preserve |
| --- | --- | --- |
| G01 | S1 has 12 IDs, 6 each in A/B. | Source manifest exact keys match. |
| G02 | S2 has the same IDs, three incremented revisions. | Not counted as 24 business orders. |
| G03 | Seven rules applied to 12 events per run. | 84 verdict rows per run. |
| G04 | E02 S1 missing customer_id. | CUSTOMER_REQUIRED FAIL, CUSTOMER_FK N/A. |
| G05 | E02 S2 populated with A01. | Both required and FK PASS. |
| G06 | E03 S1 amount -20/ledger100. | Two P0 findings, one affected event. |
| G07 | E03 S2 amount100. | Both P0 failures R1→R2 resolved. |
| G08 | E08 amount90/ledger100 in both. | LEDGER_MATCH FAIL in R1/R2. |
| G09 | E09 S1 currency XXX, S2 VND. | Currency FAIL→PASS, revision2. |
| G10 | E10 customer C999 under B. | FK FAIL against final master. |
| G11 | E05/E06 same business key A-DUP. | Two uniqueness violations per run. |
| G12 | E11 received 09:25, event 09:00. | Timeliness FAIL in both runs. |
| G13 | Reference not yet final. | FK UNKNOWN, no false PASS/FAIL. |
| G14 | Ledger truth NULL. | Accuracy UNKNOWN, no automatic PASS. |
| G15 | S1 full counters. | PASS74, FAIL9, N/A1, UNKNOWN0. |
| G16 | S2 full counters. | PASS79, FAIL5, N/A0, UNKNOWN0. |
| G17 | Combined verdicts across both runs. | 168 rows, FAIL14, PASS153. |
| G18 | S1 distinct affected event IDs. | 8 IDs, not 9. |
| G19 | S2 distinct affected event IDs. | 5 IDs. |
| G20 | R1/A findings. | 5 findings, 4 affected, hard2. |
| G21 | R1/B findings. | 4 findings, 4 affected, hard1. |
| G22 | R2/A findings. | 2 findings, 2 affected, hard0. |
| G23 | R2/B findings. | 3 findings, 3 affected, hard1. |
| G24 | R1 sample. | E03,E08,E02, 4 linked findings. |
| G25 | R2 sample. | E08,E05,E06, 3 linked findings. |
| G26 | E03 has two reasons but one sample record. | No duplicate sample ID created. |
| G27 | Sample keeps only 3 events/R1. | All 9 full findings still exist. |
| G28 | R1→R2 finding transitions. | RESOLVED4, STILL_FAILING5, NEW0. |
| G29 | R2/A has no hard fail, still has duplicates. | HOLD_RECORD_QUARANTINE. |
| G30 | R1/A,R1/B,R2/B have hard failures. | BLOCK_PUBLISH. |
| G31 | One expected event has no result. | Source/rule coverage HOLD. |
| G32 | One verdict written twice. | PK or duplicate check FAILs. |
| G33 | One finding missing despite FAIL verdict existing. | Finding-loss reconciliation FAILs. |
| G34 | Sample holds ref to another tenant. | ACL/lineage test FAILs. |
| G35 | Expected manifest array contains duplicate ID. | Manifest duplicate check FAILs. |
| G36 | Rule v2 replay on S1. | New run, preserving R1/v1 immutably. |
| G37 | Retry with same key but different reason. | Conflict/HOLD, no overwrite. |
| G38 | Consumer already ingested S1. | Correction/ACK still required after S2. |
| G39 | Valid data subject deletion. | Raw payload retention handled, audit metadata follows policy. |
| G40 | Missing evidence yet zero findings. | Must not automatically PASS_FULL. |
| G41 | Reference join has two active parents. | Ambiguity/fanout detected. |
| G42 | Record has sensitive ID. | Error sample uses opaque reference and ACL. |
| G43 | State RECONCILED yet hard findings exist. | Gate can still BLOCK. |
| G44 | E11 receives late payload correction. | Does not erase historical timeliness breach. |

Cases G01–G30 are covered by the fixture, SQL, and Java; the remaining cases are **production testing requirements**, without claiming an integration environment already exists or that all have been executed.

### 17.2. Invariants to Protect with Constraints and Tests

- **No duplicate outcome:** at most one verdict per `(run_id,tenant_id,event_id,rule_id)`.
- **Conservation:** `PASS+FAIL+UNKNOWN+N/A = expected evaluated units` when rule scope is complete.
- **Scope coverage:** source manifest exact IDs match observed IDs, not just counts.
- **Finding subset:** every finding must point to a **FAIL** verdict of the same version.
- **Sample subset:** every sample must point to an affected event in the same run/tenant.
- **Reason completeness:** sample retains all reason/finding references of the selected event.
- **No cross-run overwrite:** R2 never erases R1 history.
- **Correction identity:** changing source revision does not create a new business event.
- **Version consistency:** never alter policy v1 while keeping the same version string.
- **Missing evidence handling:** UNKNOWN/HOLD, never infer PASS from 0 FAILs.
- **Hard veto:** verified P0 FAILs cannot be masked by an average score.
- **Audit lineage:** every run/decision/correction has actor, timestamp, and immutable reference.
- **Privacy:** samples/refs never leak raw PII; check authorization on dereference.
- **Recovery:** checkpoints remain consistent with persisted results and outbox.

### 17.3. Mutation Tests — Bugs That Easily Slip Through

Intentionally introduce faults so golden tests must catch them:

1. Change `COUNT(DISTINCT event_id)` to `COUNT(*)` in affected count ⇒ R1 reports 9 instead of 8.
2. Remove `run_id` from the findings PK ⇒ R1/R2 overwrite each other.
3. Select top 3 **finding rows** instead of **event identities** ⇒ E03 consumes multiple quota slots.
4. Store only sample rows and drop full findings ⇒ cannot prove R1 had 9 errors.
5. Omit `tenant_id` from the customer master lookup ⇒ faulty cross-tenant matching.
6. Change `customer_id IS NULL` to `customer_id=''` ⇒ misses E02.
7. Use `amount<>ledger_amount` when ledger is NULL ⇒ drops UNKNOWN.
8. Change `received_at > event_time+10m` to ≥ ⇒ wrong deadline boundary.
9. Use the current source record instead of the run-scoped source ref ⇒ R1 looks like R2.
10. Skip exact event×rule coverage ⇒ a run missing a rule still becomes RECONCILED.
11. Accept an unfinalized source manifest ⇒ source gaps are hidden.
12. Upsert `DO UPDATE SET verdict='PASS'` into R1 after correction ⇒ corrupts audit trail.
13. Forget E03's sample reason refs ⇒ only one of the two P0 findings is visible.
14. Treat `RECONCILED` as `PASS_FULL` ⇒ hard gate bypassed.
15. Fail to distinguish risk-ranked from random selection policy ⇒ statistical misuse.

---

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Storing only daily total error counts. | Cannot tell which record/rule/source failed. | Persist run×event×rule verdicts. |
| Storing samples while dropping full findings. | Wrong rates and coverage; full RCA impossible. | Full findings stored; sample is a subset. |
| Using one finding row for an entire record. | Loses individual reasons/rule versions. | Multi-finding per record. |
| Treating sample count as error count. | Under-counts and misses hard issues. | Report sample vs full counts separately. |
| Using severity-based top-N and calling it random. | Biased prevalence estimates. | Record selection design and limits. |
| Mutating R1 verdicts to PASS after S2. | Erases historical evidence. | Append a new run and source revision. |
| Omitting source snapshot/reference version. | Reruns are not reproducible. | Versioned provenance. |
| Omitting rule version/owner. | Unclear which policy was applied. | Rule catalog and effective intervals. |
| Skipping expected ID checks. | Missing records go unnoticed. | Independent source manifest. |
| `COUNT(*)` after JOIN fanout. | Findings/amounts are multiplied. | Unique grain and reference ambiguity QA. |
| Counting only `COUNT(DISTINCT)`, dropping rule identities. | Loses multiple errors on the same event. | Keep findings and distinct affected separate. |
| Treating missing source/ref evidence as PASS. | Erroneous publication. | UNKNOWN/HOLD_EVIDENCE. |
| Treating NULL FK as parent-not-found FAIL. | Double-counts completeness and consistency. | N/A for FK, FAIL for required. |
| Querying computation views instead of persisted ledger. | Completed runs lose historical evidence. | Write-once verdict store. |
| Advancing checkpoints before completing state. | Lost/duplicate events after crashes. | Atomicity/outbox/reconciliation. |
| `ON CONFLICT DO NOTHING` without payload comparison. | Masks conflicting outcomes. | Idempotency key + digest/evidence comparison. |
| Interpreting `RECONCILED` as quality PASS. | Bypasses hard gate. | Run state differs from publish decision. |
| Inspecting only R2 and ignoring R1. | Unknown if bad source was already published. | Supersession and consumer ACK. |
| Erasing timeliness breaches after backfill. | Artificially clean SLAs. | Preserve original event/receive/publish times. |
| Putting raw customer IDs in sample URLs. | PII exposure/cross-tenant leakage. | Opaque refs + scoped ACLs. |
| Treating PK as WORM/tamper-proof. | Data can still be UPDATEd/DELETEd. | Roles, immutable storage, audit integrity. |
| Deleting evidence without checking retention/holds. | Fails audit or privacy compliance. | Data lifecycle and legal policy. |
| Computing status only from persisted results. | Completely missing rule jobs never show up. | Expected rule×scope matrix. |
| Using a one-size-fits-all error sample quota. | Rare P0 groups lack representation. | Risk/tenant quotas + independent full store. |

---

## 19. Practice Exercises

Use the TEMP tables/views created in this lesson (`dq_source_manifest`, `dq_source_orders`, `dq_rule_catalog`, `dq_reference_snapshots`, `dq_run_registry`, `dq_rule_results`, `dq_findings`, `dq_error_samples`, `dq_scope_coverage`, `dq_run_summary`, and `dq_audit_events`). Run them sequentially in the same session. When simulating faults, use CTEs or create a separate test run so R1/R2 data is not altered.

1. **Concept:** explain why the metric `FAIL=9` is insufficient for RCA.
2. **Grain:** distinguish a logical source event from an event×rule verdict.
3. **Run ID:** why must R1 and R2 have different IDs even when checking the same 12 business events?
4. **Snapshot:** in which fields does `S1` differ from `S2`?
5. **Source revision:** list the events that have revision2 in S2.
6. **Reference:** what is `source_record_ref`? Why shouldn't raw payloads be copied into samples?
7. **Manifest:** what do expected IDs and expected count verify?
8. **Set equality:** explain why COUNT=6 can still have wrong expected IDs.
9. **Reference state:** under what conditions must `CUSTOMER_FK` return UNKNOWN?
10. **N/A:** why is E02 S1 FK N/A while customer required FAILs?
11. **Rules:** name the 7 rules and their 6 corresponding quality dimensions.
12. **Hard veto:** what are the two P0 rules in the fixture?
13. **Source counts:** count records grouped by `(snapshot_id,tenant_id)`.
14. **Verdicts:** why does each run have 84 verdict rows?
15. **Baseline:** how many PASS, FAIL, UNKNOWN, and N/A does R1 have?
16. **Corrected:** how many PASS, FAIL, UNKNOWN, and N/A does R2 have?
17. **Global:** what is the total number of verdicts across both runs?
18. **Eligible:** why does R1 have only 83 eligible rule observations?
19. **E03:** query E03's two FAILs in R1 and PASSes in R2.
20. **E08:** find the ledger mismatch that persists across both runs.
21. **E10:** why is C999 an FK FAIL rather than UNKNOWN in the fixture?
22. **Uniqueness:** how many duplicate groups and failed records do E05/E06 create?
23. **Timeliness:** by how many minutes did E11 exceed the SLA?
24. **Findings:** count findings by run, tenant, and rule.
25. **Affected IDs:** why does R1 have 9 findings but 8 affected IDs?
26. **After correction:** why does R2 have 5 findings / 5 affected IDs?
27. **Reason codes:** explain the meanings of `AMOUNT_LEDGER_MISMATCH`, `PARENT_NOT_FOUND`, and `SLA_LATE_ARRIVAL`.
28. **Finding ID:** why must it include the run ID or evaluation revision?
29. **Finding FK:** verify what status a finding's parent verdict must have.
30. **Sampling:** why select event identities instead of top-N finding rows?
31. **Sample R1:** list E03/E08/E02 by rank and reason count.
32. **Sample R2:** list E08/E05/E06 by rank and reason count.
33. **Sample links:** calculate the total `finding_refs` for each run.
34. **Bias:** why cannot a risk-ranked sample be used to estimate prevalence?
35. **Source lineage:** trace from sample E03 to its source revision/ref and all reason codes.
36. **Manifest duplicate:** write a query to find duplicate event IDs inside the manifest array.
37. **Missing event:** try excluding E12 from the observed CTE; what must reconciliation output?
38. **Missing rule:** simulate omitting one verdict from R1/E03; how does the expected matrix detect it?
39. **JOIN fanout:** what impact does a reference master having two active parent rows cause?
40. **Scope coverage:** why do all four tenant/run scopes have 42 verdicts each?
41. **R1 scope:** calculate hard findings for R1/A and R1/B.
42. **R2 scope:** why is R2/A HOLD while R2/B is BLOCK?
43. **Transitions:** identify the four RESOLVED findings.
44. **Still failing:** list the five unfixed findings in R2.
45. **New findings:** are there any new findings from R1→R2?
46. **Run state:** explain how RECONCILED differs from PASS_FULL.
47. **Audit:** how many `SOURCE_CORRECTION_OBSERVED` events does R2 have?
48. **Privacy:** if a real `customer_id` is a government ID number, how should sample and finding IDs be handled?
49. **Idempotency:** if a retry sends the same key/verdict but a different `source_ref`, may it be ignored?
50. **Crash:** if a job finishes writing verdicts but findings are incomplete, can the run become RECONCILED?
51. **Retention:** should raw evidence and metadata share the same retention period?
52. **Corrected publish:** if a consumer already received S1, what must S2 do besides re-checking?
53. **Unknown:** when `ledger_amount` is missing, can you conclude a mismatch FAIL?
54. **Cross-version:** if rule v2 is applied retroactively, how should runs and bridges be created?
55. **Java:** run `TraceableQualityResultLedger` and verify sample ranks, affected IDs, and golden counters.
56. **Property test:** propose a test for “finding count = FAIL verdict count” by exact key.
57. **Security:** propose an RLS/tenant isolation test for error samples.
58. **Efficiency:** choose indexes/partitions for `run_id`, `tenant_id`, `event_id`, and `rule_id`; discuss insert latency trade-offs.
59. **Metric:** why is 153 PASS / 167 eligible rule observations across both runs not the clean-order rate of 12 orders?
60. **Capstone:** design a complete report for R2 with full findings, 3 samples, source/ref/rule versions, hard gate, open issues, and consumer correction plan.

### Quick Answers

- **Source identity:** 12 business events per snapshot, 6 in tenant A and 6 in tenant B. S1/R1 and S2/R2 are two different evaluations of the **same 12 logical IDs**; S2 has source_revision2 for **E02/E03/E09**.
- **Seven rule families:** CUSTOMER_REQUIRED, AMOUNT_POSITIVE, CURRENCY_ALLOWED, LEDGER_MATCH, CUSTOMER_FK, ORDER_KEY_UNIQUE, RECEIVED_ON_TIME. AMOUNT_POSITIVE and LEDGER_MATCH are **hard P0 in the fixture**.
- **R1:** 84 verdicts comprising **74 PASS / 9 FAIL / 0 UNKNOWN / 1 N/A**, 83 eligible; **9 findings / 8 affected IDs**.
- **R2:** 84 verdicts comprising **79 PASS / 5 FAIL / 0 UNKNOWN / 0 N/A**, 84 eligible; **5 findings / 5 affected IDs**.
- **Combined runs:** 168 verdict rows, 153 PASS, 14 FAIL, 1 N/A, 0 UNKNOWN; however, this is not 24 distinct orders.
- **By scope:** R1/A 36 PASS, 5 FAIL, 1 N/A, 2 hard; R1/B 38 PASS, 4 FAIL, 0 N/A, 1 hard; R2/A 40 PASS, 2 FAIL, 0 N/A, 0 hard; R2/B 39 PASS, 3 FAIL, 0 N/A, 1 hard.
- **Samples:** R1 selects E03 (2 findings), E08 (1), E02 (1) ⇒ 3 events / 4 linked findings. R2 selects E08 (1), E05 (1), E06 (1) ⇒ 3 events / 3 linked findings. **All original findings** still remain at 9/5.
- **Resolved:** E02/CUSTOMER_REQUIRED, E03/AMOUNT_POSITIVE, E03/LEDGER_MATCH, E09/CURRENCY_ALLOWED = **4**. **Still failing 5:** E05/E06 uniqueness, E08 ledger, E10 FK, E11 timeliness; **new 0**.
- **Gate:** R1/A, R1/B, R2/B **BLOCK_PUBLISH** due to P0 hard findings; R2/A **HOLD_RECORD_QUARANTINE** due to unfixed duplicates. Both runs can be **RECONCILED** when evidence is fully verified, but that does not mean PASS_FULL.
- **Traceability:** from `sample_id` to `finding_refs`, via `run_id + tenant + event + rule/version`, and from there to `source_record_ref/source_revision` and `evidence_ref`. Sources/refs in the fixture are illustrative strings and require authorization on production dereference.
- **Audit events:** R1 has one RUN_RECONCILED event; R2 has one RUN_RECONCILED and three SOURCE_CORRECTION_OBSERVED.
- **Privacy/recovery:** keep raw payloads in an ACL-protected store, use opaque refs; verify source/rule/result lineage, versioned corrections, idempotency, atomic checkpoint/outbox, and downstream ACKs.

## Key Takeaways

**Storing data quality results does not mean storing a single FAIL number or a few sample rows.** Store **complete verdicts by run–event–rule**, turn verified FAILs into **findings with reason/evidence**, and then build **samples as subsets with explicit selection policies**. Every result must trace back to **source snapshot, manifest, tenant, revision, rule/version, reference authority, and assessment time**. When remediating data, **record a new run and source revision** rather than erasing violation history; on retries, verify exact content instead of blindly ignoring duplicate keys. Finally, **a RECONCILED run does not mean PASS_FULL data**, and **traceability must go hand in hand with access control, retention, sensitive-data protection, and audit integrity**. That is the foundation for making **DATA_QUALITY** SQL results trustworthy for investigation, monitoring, and data publication decisions.
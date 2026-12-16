# Building a Ruleset for the Core Quality Dimensions

## Integrated Practice Objective

Within the **DATA_QUALITY** module, a strong ruleset does not stop at validating individual column syntax. It must simultaneously answer: **has all data arrived completely, are the values valid, are they faithful to business truth, are they consistent across sources, are keys unique, and did records arrive on time?** Results must be measurable against exact denominators, traceable back to their source, capable of handling failing events, and able to block publication when risk remains.

This lesson belongs to the **Integrated Practice** chapter and is titled **“Building a Ruleset for the Core Quality Dimensions”**. You will take the role of a **data quality engineer**, executing the full lifecycle of a ruleset over an orders table:

1. Define business scope, **logical key**, sources of truth, and the dataset inventory requiring profiling.
2. Author **rule contracts** across all six dimensions: *completeness, validity, accuracy, consistency, uniqueness, timeliness*.
3. Distinguish `PASS`, `FAIL`, `UNKNOWN`, `NOT_APPLICABLE`, and **rules that were expected to run but produced no outcome**.
4. Construct a fixture containing **16 logical orders across two snapshots**, four tenant–window groups, cancelled records, and multi-violation events.
5. Declare an independent source manifest and check **missing / unexpected / duplicate deliveries** before concluding source completeness.
6. Evaluate using **PostgreSQL 14+**: source profiling, timeliness checks, customer/ledger authorities, duplicate groups, verdict ledger, findings, and metrics.
7. Build an equivalent oracle in **Java 17**, avoiding unbounded state growth during grouping and verifying reproducibility.
8. Reconcile two evaluation runs, identifying resolved defects, persistent SLA breaches, and downstream consumer implications.
9. Design a **quality gate**, quarantine, audit trail, alerting, and ruleset evolution procedures.
10. Self-verify via golden cases, fault-injection scenarios, and guided exercises with answer keys.

**Assumed Environment:** PostgreSQL 14+ and Java 17; SQL examples use `TEMP TABLE`/`VIEW` within **a single session**. All timestamps, VND amounts, orders, customers, and policies in this lesson are **synthetic fixture data**. There is no live access to production truth sources, no real financial transactions are executed, and these tables must not be marked production-ready. The academic scope focuses on the six data quality dimensions and the end-to-end rule lifecycle from design and measurement to operations.

---

## 1. Business Problem: Orders Table for Settlement Reporting

### 1.1. What Does the Consumer Need?

The settlement team needs valid orders from two tenants **A/B** across two event dates **W1/W2**, while preserving visibility into cancelled orders, late-arriving events, and gate-failing orders. A summary claiming “16 rows passed through the pipeline” is insufficient:

- **SETTLED** orders must carry a customer ID and a positive amount; **CANCELLED** orders are tracked at the source scope but excluded from payment rule denominators in this fixture.
- Allowed transaction currencies are **VND or USD**; the `amount_vnd` column holds the **normalized VND** figure from an authoritative reconciliation source, distinct from the declared currency tag. In production systems, never synthesize conversions from missing or invalid currency tags.
- `amount_vnd` must match the finalized `ledger_amount_vnd`; if the ledger is unfinalized, accuracy verdicts must be `UNKNOWN` rather than PASS.
- Customer must exist in the **matching tenant** and **effective validity interval** of the customer master; if the master is unfinalized, keep `UNKNOWN`.
- A single business order key must not appear on two SETTLED orders within the same **(run snapshot, window, tenant)** namespace.
- Latency from event time to received time may be at most **10 minutes**; arriving at exactly 10 minutes still **PASS**es (the predicate uses `>`, not `>=`).
- One event can violate multiple rules; quality metrics must keep **finding count** and **distinct affected event count** separate.
- The source declares 16 event IDs; the pipeline must prove receipt of the **exact IDs**, not merely matching row counts.
- Results must persist source, policy, and rule evaluation versions; fixing data must **create a new run**, never overwriting or deleting historical findings.

### 1.2. Four Independent Axes of “Correctness”

| Subject | Question | Required Evidence |
| --- | --- | --- |
| **Source coverage** | Did all expected logical IDs arrive? | Finalized manifest, exact key set, partition/offset. |
| **Rule execution** | Was every required rule evaluated on every in-scope event? | Expected event×rule assignments and persisted verdicts. |
| **Data quality** | Do the values satisfy business conditions? | PASS/FAIL/UNKNOWN/N/A with reason and evidence version. |
| **Publication readiness** | Which version may be released to consumers? | Source/rule coverage + hard/soft policy + approval/ACK. |

A run may accurately compute **19 findings** while raw ingestion is missing E12. Conversely, R2 receives all 16 IDs yet retains **two historical SLA breaches**. These two concerns must be reported on **separate axes**, never collapsed into a single blended score.

### 1.3. Grain, Denominators, and Identity

The grain of source data is:

`(run_id, window_id, tenant_id, event_id)`

The grain of a verdict is:

`(run_id, window_id, tenant_id, event_id, rule_id, rule_version)`

The grain of a delivery is:

`(run_id, delivery_id)`

A logical event may have multiple deliveries due to retries. A delivery may fall outside the source manifest. `event_id` is not assumed globally unique across tenants/sources; the fixture uses globally distinct IDs E01–E16 for readability, but SQL always joins on the composite key.

**Denominators that must accompany reports:**

- `source_expected` = total expected business events in the manifest.
- `source_observed_unique` = count of expected IDs with at least one raw delivery, excluding duplicate retries.
- `rule_expected` = count of event×rule assignments required by policy.
- `eligible_rule_observations` = PASS+FAIL+UNKNOWN; N/A does not enter the rate denominator.
- `affected_events` = distinct logical IDs with at least one FAIL.
- `clean_settled_events` = count of SETTLED events having **all required outcomes** with zero FAIL/UNKNOWN.
- `sampled_findings` = count of findings selected for triage preview, **never** substituting for total full findings.

If an event was never evaluated by a rule, that unit is **NOT_EVALUATED** — a missing verdict row — and must never default to PASS or N/A.

---

## 2. Designing a Rule Catalog Across Six Dimensions

### 2.1. Rule Specification Template

Before writing SQL or Java, each rule requires at minimum:

| Section | Content |
| --- | --- |
| **Identity** | `rule_id`, semantic version, owner, effective interval. |
| **Scope** | Dataset, tenant/window, order status, rule eligibility. |
| **Business assertion** | PASS/FAIL predicate, field mapping, normalization. |
| **Authority** | Source manifest, customer master, ledger, event-time clock, and finality. |
| **Grain** | Field, event, group, relationship, or pipeline. |
| **Evidence** | Reason code, source revision, reference version, and opaque evidence ref. |
| **Failure policy** | Hard-block/soft-review, quarantine, threshold, exception expiry. |
| **Unknown policy** | Missing truth, timeout, source gap, unfinalized reference. |
| **Aggregation** | Numerator, denominator, N/A, rule coverage, distinct affected. |
| **Tests** | PASS/FAIL/N/A/UNKNOWN/boundary, version drift, and replay. |
| **Operation** | Alert owner, SLA, correction procedure, consumer notification. |

A vague rule name like `notNullCheck` does not specify when it must execute. Prefer explicit names like `CUSTOMER_REQUIRED_FOR_SETTLED_v1` with crisp eligibility criteria. This lesson uses concise stable `rule_id`s paired with `rule_version='DQ-v1'`.

### 2.2. Seven Practice Rules Covering Six Dimensions

| Rule ID | Dimension | Scope | When FAIL? | Fixture Severity |
| --- | --- | --- | --- | --- |
| `CUSTOMER_REQUIRED` | **Completeness** | SETTLED | Customer NULL/blank | **HARD** |
| `AMOUNT_POSITIVE` | **Validity** | SETTLED | Amount NULL or ≤0 | **HARD** |
| `CURRENCY_ALLOWED` | **Validity** | SETTLED | Currency NULL or outside VND/USD | **HARD** |
| `LEDGER_MATCH` | **Accuracy** | SETTLED and ledger final | Amount differs from ledger truth | **HARD** |
| `CUSTOMER_FK` | **Consistency** | SETTLED with customer ID; master final | No effective parent in same tenant | **HARD** |
| `BUSINESS_KEY_UNIQUE` | **Uniqueness** | SETTLED within window/tenant | Group has more than one event sharing business key | **SOFT REVIEW** |
| `RECEIVED_ON_TIME` | **Timeliness** | SETTLED with time evidence | received_at > event_time+10 minutes | **SOFT REVIEW** |

**SOFT severity for uniqueness is an academic fixture assumption** designed to practice severity-based gating; in real ledgers or settlement pipelines, duplicate order keys are frequently **HARD P0**. Never copy fixture severities into production without rule-owner sign-off.

The two validity rules are **distinct assertions**; an event with both invalid amount and ledger mismatch must emit **two findings**, rather than merging them into one error.

### 2.3. Applicability and Evaluation States

| Condition | CUSTOMER_REQUIRED | CUSTOMER_FK | LEDGER_MATCH |
| --- | --- | --- | --- |
| CANCELLED | N/A | N/A | N/A |
| SETTLED missing customer ID | FAIL | **N/A** | Still evaluated if ledger final |
| SETTLED with customer, master not final | PASS | **UNKNOWN** | Evaluated independently |
| SETTLED wrong amount, ledger final | Per customer | Per customer | **FAIL** |
| SETTLED ledger truth unavailable | Per customer | Per master | **UNKNOWN** |
| Job never executed the rule | **NOT_EVALUATED** | **NOT_EVALUATED** | **NOT_EVALUATED** |

**N/A is not PASS**: there is no customer ID to check foreign-key referential integrity against, while the completeness rule still FAILs. **UNKNOWN is not a verified FAIL**: missing authority triggers HOLD rather than arbitrarily marking values right or wrong. **NOT_EVALUATED has no row** and must be caught via an independent expected assignment matrix.

### 2.4. Metric Formulas to Publish

For a verified set of event×rule units:

\[
N_{\text{verdict}}=N_{\text{PASS}}+N_{\text{FAIL}}+
N_{\text{UNKNOWN}}+N_{\text{NA}}.
\]

\[
N_{\text{eligible}}=N_{\text{PASS}}+N_{\text{FAIL}}+
N_{\text{UNKNOWN}}.
\]

\[
\text{Verified rule pass share}
=100\%\times\frac{N_{\text{PASS}}}{N_{\text{eligible}}}.
\]

If `eligible=0`, return **NULL/NO_ELIGIBLE**, never 100%. This formula cannot serve as a quality gate if expected verdict rows are missing. `COUNT(DISTINCT event_id)` over findings differs from `COUNT(*)` whenever one event violates multiple rules.

Subgroups have different denominators: **global ratio = SUM(PASS)/SUM(eligible)**. `AVG(tenant_ratio)` is an unweighted macro average giving each tenant equal weight, **not** the pass rate over all rule observations.

---

## 3. Data Story: Two Evaluation Runs S1 and S2

### 3.1. Scopes and Business Statuses

The source contains **16 logical orders E01–E16** in both snapshot S1/R1 and S2/R2. W1 is **2026-12-09**, W2 is **2026-12-10**. Each `(window, tenant)` scope contains four IDs.

| Scope | Event IDs | SETTLED | CANCELLED |
| --- | --- | --- | --- |
| W1/A | E01–E04 | E01, E02, E03 | E04 |
| W1/B | E05–E08 | E05, E06, E07 | E08 |
| W2/A | E09–E12 | E09, E10, E11 | E12 |
| W2/B | E13–E16 | E13, E14, E15 | E16 |
| **Per run** | **16 IDs** | **12 SETTLED** | **4 CANCELLED** |

In this fixture, **7/7** rules return N/A for CANCELLED. Real systems may enforce dedicated controls on cancellation, source identity, or lifecycle transitions; this N/A rule applies specifically to the seven specified rules.

### 3.2. S1/R1 Deliberately Contains Multi-Dimensional Defects

| Dimension / Issue | S1 Event IDs | Rule Findings |
| --- | --- | ---: |
| Missing customer | E02, E10 | **2** |
| Amount ≤0 | E03 (-300,000 VND), E14 (0 VND) | **2** |
| Invalid currency | E06 (XXX), E15 (EUR) | **2** |
| Amount differs from ledger | E03, E07 (650,000 vs 700,000), E14 | **3** |
| Orphan customer FK | E09 (A999), E13 (B999) | **2** |
| Duplicate business key per scope | E01/E03, E05/E07, E13/E15 | **6** |
| Received past 10-min SLA | E06 (18 min), E11 (24 min) | **2** |
| **R1 Total** | | **19 FAIL observations** |

**E03 produces three findings** (invalid amount, ledger mismatch, duplicate key); **E06 produces two findings** (currency, late arrival). Only **12 distinct SETTLED events are affected**, not 19. E08 is CANCELLED and arrives at 09:30, which is **N/A under fixture policy**; E14 arrives at exactly 09:10 and is an **on-time boundary PASS**.

### 3.3. S2/R2 Applies Authoritative Source Corrections

In S2, exactly **nine event IDs** receive source revision 2 (all other IDs remain at revision 1):

| Event | Approved Correction |
| --- | --- |
| E02 | Populate customer `A01`. |
| E03 | Amount -300,000 → 300,000; change duplicate business key to `ORD-E03`. |
| E06 | Currency `XXX` → `VND`, preserving **original 18-minute arrival delay**. |
| E07 | Amount 650,000 → 700,000; change business key to `ORD-E07`. |
| E09 | Customer `A999` → `A01`. |
| E10 | Populate customer `A01`. |
| E13 | Customer `B999` → `B01`. |
| E14 | Amount 0 → 1,400,000. |
| E15 | Currency `EUR` → `VND`, change business key to `ORD-E15`. |

**Corrections do not rewrite history:** E06 and E11 still arrived after the deadline in both R1 and R2. After correction, the seven rules yield **2 soft timeliness FAILs**, with zero hard findings or duplicate-key findings. Never overwrite R1 verdicts; R2 is a new run against the updated source snapshot/revisions.

### 3.4. Ingestion Delivery Traps Independent of Quality Rules

In R1, raw ingestion exhibits:

- **E12 missing** (CANCELLED, yet still an expected source ID).
- **E05 delivered twice** due to retry.
- **E99 unexpected** (outside the source manifest).

Consequently R1 has **17 raw deliveries**, **16 distinct delivered IDs** (including E99), yet only **15/16 expected IDs** were actually received. Source S1 still holds **all 16 canonical source records** to demonstrate rule evaluation, but the **target raw delivery is incomplete** and **must not be published**.

In R2, the pipeline receives exactly **16 raw deliveries = 16 expected IDs**, with no E99, retries, or missing IDs. This demonstrates why **“scoring source data quality”** must stay distinct from **“reconciling pipeline delivery completeness”**.

### 3.5. Golden Numbers for Self-Verification

| Metric | R1/S1 | R2/S2 |
| --- | ---: | ---: |
| Source logical orders | **16** | **16** |
| SETTLED / CANCELLED | **12 / 4** | **12 / 4** |
| Rule families | **7** | **7** |
| Expected verdict rows | **112** | **112** |
| PASS | **63** | **82** |
| FAIL | **19** | **2** |
| UNKNOWN | **0** | **0** |
| NOT_APPLICABLE | **30** | **28** |
| Eligible rule observations | **82** | **84** |
| Verified PASS share | **76.83%** | **97.62%** |
| Distinct SETTLED IDs with FAIL | **12** | **2** |
| Clean SETTLED IDs | **0** | **10** |
| Hard findings | **11** | **0** |
| Soft findings | **8** | **2** |
| Raw delivered physical rows | **17** | **16** |
| Expected IDs actually received | **15/16** | **16/16** |
| Source amount_vnd (illustrative) | **11,550,000** | **13,600,000** |
| Independent ledger total_vnd | **13,600,000** | **13,600,000** |

**Why does N/A drop from 30 to 28?** Four CANCELLED orders produce 4×7=28 N/As per run; in R1, two SETTLED orders missing customer IDs add 2 more N/As for `CUSTOMER_FK`. R2 populates those two IDs ⇒ FK shifts from N/A to PASS, raising eligible observations from 82 to 84. **Never compare PASS shares across periods without stating denominators and applicability.**

Both `amount_vnd` and `ledger_amount_vnd` are normalized VND amounts **provided by the assumed fixture authority**, whereas `currency` is the declared tag. When currency is invalid, a normalized VND figure can only be reconciled if an independent authority genuinely certifies it; production must never infer FX rates or sum mixed currencies. R1 raw source total 11.55M diverges from ledger total 13.6M due to three amount mismatches; do not confuse `ledger_amount_vnd` with an expected raw manifest sum.

### 3.6. Before-and-After Findings Comparison Under Identical Policy

Because source S2 corrects the same business IDs while `DQ-v1` and authority definitions remain unchanged:

- **RESOLVED = 17** event–rule findings.
- **STILL_FAILING = 2** (E06 and E11, both `RECEIVED_ON_TIME`).
- **NEW = 0**.
- Hard findings **11 → 0**.
- Distinct affected SETTLED **12 → 2**.
- Raw deliveries move from R1 missing/extra/duplicate to **reconciled** in R2.

Do not describe 17 resolved findings as 17 corrected records: **nine source events** were updated, and fixing one member of a duplicate pair causes **the partner record to PASS** without changing its own revision.

---

## 4. Practice Workflow and Submission Criteria

**The learner deliverable** must include the following evidence:

1. **Rule catalog** with ID, dimension, owner, version, scope, predicate, authority, status policy, and severity.
2. **Source profiling**: nulls, ranges, currency distributions, event counts, duplicate groups, outliers/late arrivals, and source/ledger deltas.
3. **Source/manifest verification**: exact expected key sets, missing, unexpected, retry multiplicity, and source finality.
4. **Persisted verdict/finding model**: one verdict per expected event×rule with reason and provenance; R1 history preserved.
5. **SQL report**: outcomes by run, rule, scope, distinct affected, hard/soft findings, and publish gate.
6. **Java 17 oracle** computed independently, asserting source/readiness, eligibility, rule totals, and correction transitions.
7. **Correction run**: R2 source revisions, before/after comparison, without deleting R1 findings.
8. **Runbook**: quarantine, evidence access, SLA history preservation, quality gate, consumer ACK.
9. **Testing evidence**: expected vs actual fixture counts and fault injections caught.
10. **Decision memo**: if releasable, specify **which scope/version**, under what approval, and which IDs are excluded.

Never submit a dashboard displaying only “quality 98%” as the sole artifact. A metric lacking **denominators, applicability, source finality, and quality gates** leads to bad release decisions.

---

## 5. PostgreSQL: Snapshot, Source, and Rule Catalog Setup

All statements use **PostgreSQL 14+** and `TEMP` tables prefixed `dq_`. Run them sequentially in **the same session**. To re-run from scratch, start a new session or clean up the TEMP tables in your sandbox; never touch production data.

### 5.1. Two Evaluation Runs Freezing Source and Policy

~~~sql
CREATE TEMP TABLE dq_runs (
    run_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL UNIQUE,
    rule_policy_version text NOT NULL,
    reference_snapshot_id text NOT NULL,
    assessment_as_of timestamptz NOT NULL
);

INSERT INTO dq_runs VALUES
    ('R1','S1','DQ-v1','CUSTOMER-v1',
     TIMESTAMPTZ '2026-12-10 10:00:00+07'),
    ('R2','S2','DQ-v1','CUSTOMER-v1',
     TIMESTAMPTZ '2026-12-10 11:00:00+07');
~~~

**R1 does not mean “data valid”**: it simply identifies a run over snapshot S1. S2 applies nine source corrections; R2 re-evaluates under the exact same rule policy. `assessment_as_of` is a fixed fixture timestamp; never arbitrarily backdate a real job's completion timestamp.

### 5.2. Deterministic Order Source Generation

~~~sql
CREATE TEMP TABLE dq_source_orders (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    business_status text NOT NULL CHECK (
        business_status IN ('SETTLED','CANCELLED')
    ),
    source_revision integer NOT NULL CHECK (
        source_revision>=1
    ),
    business_order_key text NOT NULL,
    customer_id text,
    amount_vnd numeric(16,0) NOT NULL,
    ledger_amount_vnd numeric(16,0) NOT NULL,
    currency text,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (
        run_id,window_id,tenant_id,event_id
    )
);

WITH source_numbered AS (
    SELECT
        i,
        'E'||LPAD(i::text,2,'0') AS event_id,
        CASE WHEN i<=8 THEN 'W1' ELSE 'W2' END
            AS window_id,
        CASE WHEN i BETWEEN 1 AND 4
               OR i BETWEEN 9 AND 12
            THEN 'A' ELSE 'B'
        END AS tenant_id,
        CASE WHEN i<=8
            THEN DATE '2026-12-09'
            ELSE DATE '2026-12-10'
        END AS business_date
    FROM GENERATE_SERIES(1,16) AS n(i)
),
seed AS (
    SELECT
        r.run_id,s.*,
        CASE
            WHEN r.run_id='R2'
             AND s.i IN (2,3,6,7,9,10,13,14,15)
                THEN 2
            ELSE 1
        END AS source_revision
    FROM dq_runs r
    CROSS JOIN source_numbered s
)
INSERT INTO dq_source_orders (
    run_id,window_id,tenant_id,event_id,
    business_status,source_revision,
    business_order_key,customer_id,
    amount_vnd,ledger_amount_vnd,currency,
    event_time,received_at,source_record_ref
)
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    CASE WHEN s.i IN (4,8,12,16)
         THEN 'CANCELLED' ELSE 'SETTLED' END,
    s.source_revision,
    CASE
        WHEN s.run_id='R2'
         AND s.i IN (3,7,15)
            THEN 'ORD-'||s.event_id
        WHEN s.i IN (1,3) THEN 'DUP-W1-A'
        WHEN s.i IN (5,7) THEN 'DUP-W1-B'
        WHEN s.i IN (13,15) THEN 'DUP-W2-B'
        ELSE 'ORD-'||s.event_id
    END,
    CASE
        WHEN s.run_id='R1'
         AND s.i IN (2,10) THEN NULL::text
        WHEN s.run_id='R1'
         AND s.i=9 THEN 'A999'
        WHEN s.run_id='R1'
         AND s.i=13 THEN 'B999'
        WHEN s.tenant_id='A' THEN 'A01'
        ELSE 'B01'
    END,
    CASE
        WHEN s.run_id='R1'
         AND s.i=3 THEN -300000::numeric
        WHEN s.run_id='R1'
         AND s.i=7 THEN 650000::numeric
        WHEN s.run_id='R1'
         AND s.i=14 THEN 0::numeric
        ELSE (s.i*100000)::numeric
    END,
    (s.i*100000)::numeric,
    CASE
        WHEN s.run_id='R1'
         AND s.i=6 THEN 'XXX'
        WHEN s.run_id='R1'
         AND s.i=15 THEN 'EUR'
        ELSE 'VND'
    END,
    (s.business_date::text||' 09:00:00+07')
        ::timestamptz,
    CASE
        WHEN s.i=6 THEN
            (s.business_date::text||' 09:18:00+07')
                ::timestamptz
        WHEN s.i=11 THEN
            (s.business_date::text||' 09:24:00+07')
                ::timestamptz
        WHEN s.i=8 THEN
            (s.business_date::text||' 09:30:00+07')
                ::timestamptz
        WHEN s.i=14 THEN
            (s.business_date::text||' 09:10:00+07')
                ::timestamptz
        ELSE
            (s.business_date::text||' 09:05:00+07')
                ::timestamptz
    END,
    'source:'||s.run_id||':'||s.event_id||
        ':rev'||s.source_revision
FROM seed s;
~~~

This inserts **32 physical rows into the source table** = 16 logical orders for R1 + 16 for R2. These are **two snapshots of the same business identities**, not 32 distinct orders. Both R1 and R2 have 12 SETTLED and 4 CANCELLED orders.

**Amounts:** `ledger_amount_vnd` = `i×100,000 VND` per the fixture reconciliation source. `amount_vnd` is the normalized value in each source snapshot and does not imply E06/E15's transaction currency is valid. **S1 source amount sum is 11,550,000**, **S2 source amount sum is 13,600,000**, and ledger truth sums to **13,600,000** per run.

### 5.3. Effective-Dated Customer Master and Authority State

~~~sql
CREATE TEMP TABLE dq_customer_master (
    reference_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (
        reference_snapshot_id,tenant_id,customer_id
    ),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('CUSTOMER-v1','A','A01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('CUSTOMER-v1','B','B01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_authority_state (
    run_id text PRIMARY KEY REFERENCES dq_runs(run_id),
    master_final boolean NOT NULL,
    ledger_final boolean NOT NULL,
    finalized_at timestamptz NOT NULL
);

INSERT INTO dq_authority_state VALUES
    ('R1',TRUE,TRUE,
     TIMESTAMPTZ '2026-12-10 09:40:00+07'),
    ('R2',TRUE,TRUE,
     TIMESTAMPTZ '2026-12-10 09:40:00+07');
~~~

Authority state in this fixture is **assumed confirmed by the truth source**; in production it should never be derived from the table under evaluation. Whenever master/ledger is not final, corresponding eligible verdicts must be **UNKNOWN**, never substituting zero/NULL to infer PASS. For effective-dated references, detect **overlapping intervals** and ambiguous parents; this example has one parent per tenant.

### 5.4. Versioned Rule Catalog

~~~sql
CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','DQ-v1',
     'COMPLETENESS',TRUE,'identity-steward'),
    ('AMOUNT_POSITIVE','DQ-v1',
     'VALIDITY',TRUE,'payment-owner'),
    ('CURRENCY_ALLOWED','DQ-v1',
     'VALIDITY',TRUE,'commerce-owner'),
    ('LEDGER_MATCH','DQ-v1',
     'ACCURACY',TRUE,'finance-owner'),
    ('CUSTOMER_FK','DQ-v1',
     'CONSISTENCY',TRUE,'identity-steward'),
    ('BUSINESS_KEY_UNIQUE','DQ-v1',
     'UNIQUENESS',FALSE,'orders-owner'),
    ('RECEIVED_ON_TIME','DQ-v1',
     'TIMELINESS',FALSE,'pipeline-oncall');
~~~

A production catalog should also store expression DSL, field versions, null/normalization policy, source/reference dependencies, severity, thresholds, effective dates, rollout/canary flags, and expiring exceptions. `hard_block` is a **versioned** business decision; never toggle it during bad-data retries to inflate scores.

### 5.5. Exact-ID Manifest Separate from Deliveries

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_event_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    expected_ledger_total_vnd numeric(16,0) NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (run_id,window_id,tenant_id),
    CHECK (
        expected_count=CARDINALITY(expected_event_ids)
    )
);

INSERT INTO dq_source_manifest (
    run_id,window_id,tenant_id,
    expected_event_ids,expected_count,
    expected_ledger_total_vnd,finalized_at
)
SELECT
    r.run_id,m.window_id,m.tenant_id,
    m.expected_event_ids,m.expected_count,
    m.expected_ledger_total_vnd,m.finalized_at
FROM dq_runs r
CROSS JOIN (
    VALUES
        ('W1'::text,'A'::text,
         ARRAY['E01','E02','E03','E04']::text[],
         4,1000000::numeric,
         TIMESTAMPTZ '2026-12-09 09:40:00+07'),
        ('W1','B',
         ARRAY['E05','E06','E07','E08'],
         4,2600000::numeric,
         TIMESTAMPTZ '2026-12-09 09:40:00+07'),
        ('W2','A',
         ARRAY['E09','E10','E11','E12'],
         4,4200000::numeric,
         TIMESTAMPTZ '2026-12-10 09:40:00+07'),
        ('W2','B',
         ARRAY['E13','E14','E15','E16'],
         4,5800000::numeric,
         TIMESTAMPTZ '2026-12-10 09:40:00+07')
) AS m(
    window_id,tenant_id,expected_event_ids,
    expected_count,expected_ledger_total_vnd,finalized_at
);
~~~

The manifest is an **independent declaration from the source**. Equality between `COUNT(source)` and `COUNT(target)` cannot substitute for exact key-set matching. Small arrays keep the lesson readable; at millions of IDs, use manifest partitions, an external key store, source offsets, and proper attestation. Check for duplicate IDs **inside the manifest**, since `CARDINALITY` does not guarantee unique elements.

---

## 6. Simulating the Ingestion Pipeline and Profiling

### 6.1. Raw Delivery Ledger with Retry, Missing, and Unexpected IDs

~~~sql
CREATE TEMP TABLE dq_raw_deliveries (
    run_id text NOT NULL REFERENCES dq_runs(run_id),
    delivery_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    delivery_type text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);

-- R1 missing E12; R2 receives its whole expected snapshot.
INSERT INTO dq_raw_deliveries
SELECT
    s.run_id,'raw-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    'ORIGINAL',s.source_revision,s.source_record_ref
FROM dq_source_orders s
WHERE NOT (
    s.run_id='R1' AND s.event_id='E12'
);

-- R1 E05 delivered twice, same business event.
INSERT INTO dq_raw_deliveries
SELECT
    'R1','retry-E05',
    window_id,tenant_id,event_id,
    'RETRY',source_revision,source_record_ref
FROM dq_source_orders
WHERE run_id='R1' AND event_id='E05';

-- R1 unexpected E99 is not an expected source ID.
INSERT INTO dq_raw_deliveries VALUES
    ('R1','raw-E99','W2','B','E99',
     'UNEXPECTED',1,'untrusted:unknown:E99');
~~~

Expected: R1 has **17 physical deliveries**, **16 distinct delivered IDs**, including **out-of-source E99**. R2 has **16 physical deliveries** and 16 distinct expected IDs. **Never use this raw table as the authority for field-level rules**; the frozen S1/S2 source snapshots live in `dq_source_orders`.

### 6.2. Pre-Rule Profiling

~~~sql
SELECT
    run_id,window_id,tenant_id,
    COUNT(*) AS source_rows,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_rows,
    COUNT(*) FILTER (
        WHERE business_status='CANCELLED'
    ) AS cancelled_rows,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND (
              customer_id IS NULL
              OR BTRIM(customer_id)=''
          )
    ) AS missing_customer,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND amount_vnd<=0
    ) AS nonpositive_amount,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND (
              currency IS NULL
              OR currency NOT IN ('VND','USD')
          )
    ) AS invalid_currency,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND received_at >
              event_time+INTERVAL '10 minutes'
    ) AS late_settled,
    SUM(amount_vnd) AS source_amount_vnd,
    SUM(ledger_amount_vnd) AS ledger_amount_vnd
FROM dq_source_orders
GROUP BY run_id,window_id,tenant_id
ORDER BY run_id,window_id,tenant_id;
~~~

This is **data profiling**, not rule evidence: a NULL column could belong to CANCELLED, a negative raw amount might lack source-truth confirmation, and parent lookups require a specific master version. Profiling surfaces anomalies; rules determine PASS/FAIL/N/A/UNKNOWN within exact scope.

### 6.3. Checking Duplicate Business Keys per Scope

~~~sql
SELECT
    run_id,window_id,tenant_id,business_order_key,
    COUNT(*) AS duplicate_members,
    ARRAY_AGG(event_id ORDER BY event_id) AS event_ids
FROM dq_source_orders
WHERE business_status='SETTLED'
GROUP BY
    run_id,window_id,tenant_id,business_order_key
HAVING COUNT(*)>1
ORDER BY run_id,window_id,tenant_id;
~~~

Expected: only R1 has **three groups**: W1/A E01–E03, W1/B E05–E07, W2/B E13–E15. Each group has **2 affected records**, so `BUSINESS_KEY_UNIQUE` emits **6 FAIL observations**, not 3. In R2, E03/E07/E15 switch to unique business keys, making all six members PASS. **Uniqueness cannot be deduced from tenant-wide totals**; members sharing the same business key must be identified.

### 6.4. Exact Source Manifest Parity

~~~sql
WITH expected AS (
    SELECT
        m.run_id,m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
actual AS (
    SELECT run_id,window_id,tenant_id,event_id
    FROM dq_source_orders
)
SELECT 'SOURCE_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
) a
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
) b;
~~~

Expected: **0 rows** — the source table for both R1/R2 matches the authoritative manifest. Uniqueness of source rows (enforced by PK) and manifest IDs must be checked separately. `EXCEPT` uses set semantics and **does not** catch duplicate raw deliveries.

### 6.5. Expected IDs Missing from the Delivery Pipeline

~~~sql
WITH expected AS (
    SELECT m.run_id,m.window_id,m.tenant_id,
           e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
delivered AS (
    SELECT DISTINCT
        run_id,window_id,tenant_id,event_id
    FROM dq_raw_deliveries
)
SELECT 'DELIVERY_MISSING' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM delivered
) a
UNION ALL
SELECT 'DELIVERY_UNEXPECTED',* FROM (
    SELECT * FROM delivered
    EXCEPT SELECT * FROM expected
) b
ORDER BY run_id,issue,event_id;
~~~

Expected: exactly **two rows in R1**:

- `DELIVERY_MISSING R1/W2/A/E12`.
- `DELIVERY_UNEXPECTED R1/W2/B/E99`.

R2 returns zero rows. Comparing `COUNT(DISTINCT event_id)=16` alone would falsely report R1 as “fully received” because E99 masks the missing E12.

### 6.6. Physical Delivery Duplicates (Distinct from Duplicate Business Keys)

~~~sql
SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS delivery_occurrences,
    ARRAY_AGG(delivery_id ORDER BY delivery_id)
        AS physical_delivery_ids
FROM dq_raw_deliveries
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>1;
~~~

Expected: **one row R1/E05/2 deliveries**, none in R2. This is an **ingestion retry**, not source business-key duplication: in R1, `BUSINESS_KEY_UNIQUE` flags E05 sharing a key with **E07**, not two deliveries of E05. Both rule families require separate evidence and correction paths.

### 6.7. Verifying Manifest Finalization Before Assessment

~~~sql
SELECT
    r.run_id,m.window_id,m.tenant_id,
    m.finalized_at,r.assessment_as_of
FROM dq_source_manifest m
JOIN dq_runs r ON r.run_id=m.run_id
WHERE m.finalized_at>r.assessment_as_of;

SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS manifest_occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_event_ids) AS e(event_id)
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>1;
~~~

Both queries expect **0 rows**. A finalized manifest and complete source authority **do not by themselves prove raw delivery completeness**, so steps 6.5–6.6 must run alongside them. If a reference source is unfinalized, keep UNKNOWN/HOLD; never coerce PASS just to meet a job deadline.

---

## 7. PostgreSQL: Translating Rule Contracts into a Verdict Ledger

### 7.1. Building a Stable Event and Authority Feature Layer

~~~sql
CREATE TEMP VIEW dq_event_features AS
SELECT
    s.*,
    a.master_final,a.ledger_final,
    COUNT(*) FILTER (
        WHERE s.business_status='SETTLED'
    ) OVER (
        PARTITION BY
            s.run_id,s.window_id,s.tenant_id,
            s.business_order_key
    ) AS settled_business_key_members,
    EXISTS (
        SELECT 1
        FROM dq_customer_master m
        WHERE m.reference_snapshot_id=r.reference_snapshot_id
          AND m.tenant_id=s.tenant_id
          AND m.customer_id=s.customer_id
          AND s.event_time>=m.valid_from
          AND s.event_time<m.valid_to
    ) AS has_parent_at_event_time
FROM dq_source_orders s
JOIN dq_runs r
  ON r.run_id=s.run_id
JOIN dq_authority_state a
  ON a.run_id=s.run_id;
~~~

The feature layer reads only the **frozen** source snapshot of each run, never querying a mutable `current` customer master. If the master has overlapping active rows, verify uniqueness/non-ambiguity before computing `has_parent_at_event_time`. `EXISTS` prevents join-fanout row multiplication, yet **does not report ambiguity**; production requires a dedicated master check.

### 7.2. Emitting One Outcome per Event × Rule

~~~sql
CREATE TEMP VIEW dq_calculated_verdicts AS
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version,c.dimension,
    c.hard_block,
    v.verdict,v.reason_code,
    s.source_revision,s.source_record_ref
FROM dq_event_features s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'CUSTOMER_MISSING'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.amount_vnd IS NULL
              OR s.amount_vnd<=0
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.amount_vnd IS NULL
              OR s.amount_vnd<=0
                THEN 'AMOUNT_NOT_POSITIVE'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.currency IS NULL
              OR s.currency NOT IN ('VND','USD')
                THEN 'CURRENCY_NOT_ALLOWED'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'LEDGER_MATCH',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN NOT s.ledger_final
              OR s.ledger_amount_vnd IS NULL
                THEN 'UNKNOWN'
            WHEN s.amount_vnd
                IS DISTINCT FROM s.ledger_amount_vnd
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN NOT s.ledger_final
              OR s.ledger_amount_vnd IS NULL
                THEN 'LEDGER_NOT_FINAL'
            WHEN s.amount_vnd
                IS DISTINCT FROM s.ledger_amount_vnd
                THEN 'AMOUNT_LEDGER_MISMATCH'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN NOT s.master_final
                THEN 'UNKNOWN'
            WHEN NOT s.has_parent_at_event_time
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NO_PARENT_KEY'
            WHEN NOT s.master_final
                THEN 'MASTER_NOT_FINAL'
            WHEN NOT s.has_parent_at_event_time
                THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'BUSINESS_KEY_UNIQUE',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.settled_business_key_members>1
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.settled_business_key_members>1
                THEN 'DUPLICATE_BUSINESS_KEY'
            ELSE 'CHECK_OK'
        END
    ),
    (
        'RECEIVED_ON_TIME',
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'NOT_APPLICABLE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'UNKNOWN'
            WHEN s.received_at >
                s.event_time+INTERVAL '10 minutes'
                THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.business_status<>'SETTLED'
                THEN 'OUT_OF_SCOPE'
            WHEN s.event_time IS NULL
              OR s.received_at IS NULL
                THEN 'TIME_EVIDENCE_MISSING'
            WHEN s.received_at >
                s.event_time+INTERVAL '10 minutes'
                THEN 'SLA_LATE_ARRIVAL'
            ELSE 'CHECK_OK'
        END
    )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version='DQ-v1';
~~~

**Condition ordering matters:** evaluate `business_status='CANCELLED'` first to scope N/A cleanly; check missing customer before `master_final` in FK so `UNKNOWN` is not assigned to a rule lacking a key. Accuracy only emits PASS/FAIL when ledger authority is final. `CURRENCY_ALLOWED` checks `IS NULL` explicitly because in SQL `NULL NOT IN (...)` does not evaluate to TRUE.

### 7.3. Persisting Verdicts at Fixed Grain Rather Than Counters Only

~~~sql
CREATE TEMP TABLE dq_rule_results (
    run_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    verdict text NOT NULL CHECK (
        verdict IN (
            'PASS','FAIL','UNKNOWN','NOT_APPLICABLE'
        )
    ),
    reason_code text NOT NULL,
    source_revision integer NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (
        run_id,window_id,tenant_id,event_id,
        rule_id,rule_version
    )
);

INSERT INTO dq_rule_results
SELECT
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version,dimension,hard_block,
    verdict,reason_code,
    source_revision,source_record_ref
FROM dq_calculated_verdicts;
~~~

Expected: **224 verdict rows total**, **112 rows** per run. The `PRIMARY KEY` prevents duplicate outcomes in this demo table, but **does not** automatically make the table immutable. Production needs append-only permissions/revisions, complete audit logs, and protected source references; **never UPDATE R1 verdicts to PASS** after S2 fixes the data.

### 7.4. Materializing Full Findings Without Confusing Them With Samples

~~~sql
CREATE TEMP TABLE dq_findings AS
SELECT
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version,dimension,hard_block,
    reason_code,source_revision,source_record_ref
FROM dq_rule_results
WHERE verdict='FAIL';

ALTER TABLE dq_findings
ADD PRIMARY KEY (
    run_id,window_id,tenant_id,event_id,
    rule_id,rule_version
);

SELECT
    run_id,COUNT(*) AS findings,
    COUNT(DISTINCT event_id) AS distinct_affected,
    COUNT(*) FILTER (WHERE hard_block)
        AS hard_findings,
    COUNT(*) FILTER (WHERE NOT hard_block)
        AS soft_findings
FROM dq_findings
GROUP BY run_id
ORDER BY run_id;
~~~

Expected: R1 **19 findings / 12 distinct affected / 11 hard / 8 soft**; R2 **2 findings / 2 affected / 0 hard / 2 soft**.

At large scale, you may generate a **triage sample** prioritized by hard severity and frequency, while the **full finding ledger must persist independently**, keyed with version, reason, and source evidence. Never extrapolate a population `failure_rate` from a non-random top-K sample.

---

## 8. Reconciling Denominators, Groups, and Quality Outcomes

### 8.1. Per-Rule Breakdown: Same Predicate, Two Snapshots

~~~sql
SELECT
    run_id,rule_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (WHERE verdict='PASS')
        AS pass_count,
    COUNT(*) FILTER (WHERE verdict='FAIL')
        AS fail_count,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN')
        AS unknown_count,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na_count
FROM dq_rule_results
GROUP BY run_id,rule_id
ORDER BY run_id,rule_id;
~~~

| Rule | R1 PASS / FAIL / N/A | R2 PASS / FAIL / N/A |
| --- | --- | --- |
| CUSTOMER_REQUIRED | **10 / 2 / 4** | **12 / 0 / 4** |
| AMOUNT_POSITIVE | **10 / 2 / 4** | **12 / 0 / 4** |
| CURRENCY_ALLOWED | **10 / 2 / 4** | **12 / 0 / 4** |
| LEDGER_MATCH | **9 / 3 / 4** | **12 / 0 / 4** |
| CUSTOMER_FK | **8 / 2 / 6** | **12 / 0 / 4** |
| BUSINESS_KEY_UNIQUE | **6 / 6 / 4** | **12 / 0 / 4** |
| RECEIVED_ON_TIME | **10 / 2 / 4** | **10 / 2 / 4** |
| **Total** | **63 / 19 / 30** | **82 / 2 / 28** |

`UNKNOWN=0` for both runs in this **finalized fixture**; this never justifies omitting `UNKNOWN` from the schema or metrics. Whenever a reference is missing, `UNKNOWN` must rise and the gate must HOLD.

### 8.2. Aggregation by Window × Tenant

~~~sql
SELECT
    run_id,window_id,tenant_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passes,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failures,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    COUNT(*) FILTER (
        WHERE verdict='FAIL' AND hard_block
    ) AS hard_findings,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE verdict='PASS'
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN (
                    'PASS','FAIL','UNKNOWN'
                )
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_results
GROUP BY run_id,window_id,tenant_id
ORDER BY run_id,window_id,tenant_id;
~~~

| Run / scope | PASS | FAIL | N/A | Eligible | Affected | Hard |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1 W1/A** | 15 | 5 | 8 | 20 | 3 | 3 |
| **R1 W1/B** | 16 | 5 | 7 | 21 | 3 | 2 |
| **R1 W2/A** | 17 | 3 | 8 | 20 | 3 | 2 |
| **R1 W2/B** | 15 | 6 | 7 | 21 | 3 | 4 |
| **R2 W1/A** | 21 | 0 | 7 | 21 | 0 | 0 |
| **R2 W1/B** | 20 | 1 | 7 | 21 | 1 | 0 |
| **R2 W2/A** | 20 | 1 | 7 | 21 | 1 | 0 |
| **R2 W2/B** | 21 | 0 | 7 | 21 | 0 | 0 |

Each scope has **4 source events × 7 = 28 verdict rows**. R1 W1/A and W2/A have **8 N/As** (7 from CANCELLED + 1 from missing customer FK). R1 W1/B and W2/B have **7 N/As**. All R2 scopes have **7 N/As** from CANCELLED alone.

### 8.3. Run-Level Aggregation Must Not Average Scope Rates

~~~sql
SELECT
    run_id,
    COUNT(*) AS verdict_rows,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS na,
    COUNT(*) FILTER (
        WHERE verdict IN ('PASS','FAIL','UNKNOWN')
    ) AS eligible,
    ROUND(
        100.0*COUNT(*) FILTER (
            WHERE verdict='PASS'
        )/NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('PASS','FAIL','UNKNOWN')
            ),0
        ),2
    ) AS verified_pass_share_pct
FROM dq_rule_results
GROUP BY run_id
ORDER BY run_id;
~~~

Expected: **R1 = 63/82 ≈ 76.83%**, **R2 = 82/84 ≈ 97.62%**. Because R1 has two extra FK N/As, **the denominators differ from R2**. Trend comparisons must specify **rule version, applicability, and source composition**; if versions or scopes changed, run a fixed-policy replay/bridge before claiming improvement.

### 8.4. Clean Business Records Must Be Computed from Event-Level Results

~~~sql
WITH per_event AS (
    SELECT
        s.run_id,s.window_id,s.tenant_id,s.event_id,
        s.business_status,
        COUNT(r.rule_id) AS evaluated_rules,
        COUNT(*) FILTER (
            WHERE r.verdict='FAIL'
        ) AS failed_rules,
        COUNT(*) FILTER (
            WHERE r.verdict='UNKNOWN'
        ) AS unknown_rules
    FROM dq_source_orders s
    LEFT JOIN dq_rule_results r
      ON r.run_id=s.run_id
     AND r.window_id=s.window_id
     AND r.tenant_id=s.tenant_id
     AND r.event_id=s.event_id
    GROUP BY
        s.run_id,s.window_id,s.tenant_id,
        s.event_id,s.business_status
)
SELECT
    run_id,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
    ) AS settled_events,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND evaluated_rules=7
          AND failed_rules=0 AND unknown_rules=0
    ) AS clean_settled,
    COUNT(*) FILTER (
        WHERE business_status='SETTLED'
          AND failed_rules>0
    ) AS affected_settled
FROM per_event
GROUP BY run_id
ORDER BY run_id;
~~~

Expected: **R1 12 SETTLED / 0 clean / 12 affected**, **R2 12 SETTLED / 10 clean / 2 affected**. The `evaluated_rules=7` predicate demonstrates rule-row completeness in this fixture; production must verify **exact required rule IDs/versions/eligibility**, not just a count. Swapping one rule for another could still sum to 7.

### 8.5. Tracing Multiple Findings on a Single Record

~~~sql
SELECT
    run_id,window_id,tenant_id,event_id,
    COUNT(*) AS failing_rules,
    ARRAY_AGG(
        rule_id||':'||reason_code
        ORDER BY rule_id
    ) AS findings
FROM dq_findings
GROUP BY run_id,window_id,tenant_id,event_id
HAVING COUNT(*)>=2
ORDER BY run_id,window_id,tenant_id,event_id;
~~~

R1 contains multi-finding events including **E03 (3), E06 (2), E07 (2), E13 (2), E14 (2), E15 (2)**. A record may contribute multiple rule violations while counting as only one affected identity. R2 has zero events failing two or more rules simultaneously.

### 8.6. Amount Totals Provide Signal Only, Never Replacing Exact Record Equality

~~~sql
SELECT
    run_id,
    COUNT(*) AS logical_events,
    SUM(amount_vnd) AS source_amount_vnd,
    SUM(ledger_amount_vnd) AS ledger_amount_vnd,
    SUM(amount_vnd-ledger_amount_vnd)
        AS amount_delta_vnd
FROM dq_source_orders
GROUP BY run_id
ORDER BY run_id;
~~~

Expected:

| Run | Source amount_vnd | Ledger amount_vnd | Delta |
| --- | ---: | ---: | ---: |
| R1 | **11,550,000** | **13,600,000** | **-2,050,000** |
| R2 | **13,600,000** | **13,600,000** | **0** |

R1 discrepancies come from E03/E07/E14; however, **a zero total delta does not prove zero errors** because overstatements and understatements can cancel out. Accuracy conclusions must rest on **exact event/ledger evidence**, not `SUM` alone. If currency lacks a trusted normalized amount, report total UNKNOWN and never publish unauthorized currency conversions.

---

## 9. Source Coverage, Execution Coverage, and Two-Axis Quality Gate

### 9.1. Generating Expected Rule Assignments from the Approved Catalog

~~~sql
CREATE TEMP VIEW dq_expected_assignments AS
SELECT
    s.run_id,s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version
FROM dq_source_orders s
JOIN dq_runs r
  ON r.run_id=s.run_id
JOIN dq_rule_catalog c
  ON c.rule_version=r.rule_policy_version;

CREATE TEMP VIEW dq_rule_execution_gaps AS
WITH expected AS (
    SELECT * FROM dq_expected_assignments
),
actual AS (
    SELECT
        run_id,window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_rule_results
)
SELECT 'MISSING_VERDICT' AS issue,* FROM (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
) x
UNION ALL
SELECT 'UNEXPECTED_VERDICT',* FROM (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
) y;
~~~

~~~sql
SELECT issue,COUNT(*) AS issue_count
FROM dq_rule_execution_gaps
GROUP BY issue;

SELECT
    run_id,COUNT(*) AS expected_rule_assignments
FROM dq_expected_assignments
GROUP BY run_id
ORDER BY run_id;
~~~

Expected: **0 gaps** and **112 expected assignments per run**. `COUNT(verdicts)=112` is only necessary, not sufficient: swapping two rules preserves the count while corrupting rule identity. Compare exact key sets, versions, and applicability. If a rule is missing from the catalog itself while metadata still declares `DQ-v1`, both expected and actual sets could omit it; production needs a **signed/frozen rule-catalog version** independent of the executor.

### 9.2. Reconciling Raw Deliveries by Exact Key

~~~sql
CREATE TEMP VIEW dq_delivery_coverage AS
WITH expected AS (
    SELECT
        m.run_id,m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
actual AS (
    SELECT DISTINCT
        run_id,window_id,tenant_id,event_id
    FROM dq_raw_deliveries
),
expected_counts AS (
    SELECT
        e.run_id,
        COUNT(*) AS expected_source_ids,
        COUNT(*) FILTER (
            WHERE EXISTS (
                SELECT 1 FROM actual a
                WHERE a.run_id=e.run_id
                  AND a.window_id=e.window_id
                  AND a.tenant_id=e.tenant_id
                  AND a.event_id=e.event_id
            )
        ) AS received_expected_ids
    FROM expected e
    GROUP BY e.run_id
),
unexpected AS (
    SELECT
        a.run_id,COUNT(*) AS unexpected_ids
    FROM actual a
    LEFT JOIN expected e
      ON e.run_id=a.run_id
     AND e.window_id=a.window_id
     AND e.tenant_id=a.tenant_id
     AND e.event_id=a.event_id
    WHERE e.event_id IS NULL
    GROUP BY a.run_id
),
duplicate_keys AS (
    SELECT run_id,COUNT(*) AS duplicated_delivery_keys
    FROM (
        SELECT
            run_id,window_id,tenant_id,event_id
        FROM dq_raw_deliveries
        GROUP BY run_id,window_id,tenant_id,event_id
        HAVING COUNT(*)>1
    ) duplicates
    GROUP BY run_id
),
physical AS (
    SELECT run_id,COUNT(*) AS raw_deliveries
    FROM dq_raw_deliveries
    GROUP BY run_id
)
SELECT
    r.run_id,
    COALESCE(c.expected_source_ids,0)
        AS expected_source_ids,
    COALESCE(c.received_expected_ids,0)
        AS received_expected_ids,
    COALESCE(c.expected_source_ids,0)
      -COALESCE(c.received_expected_ids,0)
        AS missing_source_ids,
    COALESCE(u.unexpected_ids,0)
        AS unexpected_source_ids,
    COALESCE(d.duplicated_delivery_keys,0)
        AS duplicated_delivery_keys,
    COALESCE(p.raw_deliveries,0)
        AS raw_deliveries
FROM dq_runs r
LEFT JOIN expected_counts c ON c.run_id=r.run_id
LEFT JOIN unexpected u ON u.run_id=r.run_id
LEFT JOIN duplicate_keys d ON d.run_id=r.run_id
LEFT JOIN physical p ON p.run_id=r.run_id;
~~~

~~~sql
SELECT * FROM dq_delivery_coverage ORDER BY run_id;
~~~

| Run | Expected | Received expected | Missing | Unexpected | Duplicate delivery keys | Raw |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **R1** | **16** | **15** | **1** | **1** | **1** | **17** |
| **R2** | **16** | **16** | **0** | **0** | **0** | **16** |

**R1 cannot be RECONCILED even though the source rule ledger contains all 112 rows.** The S1 source table acts as authority for rule evaluation; the raw pipeline state (`15/16 + extra E99 + retry E05`) is a separate concern. Production also needs partition/offset gaps, checksums, and manifest finality; this view illustrates exact-key reconciliation for the fixture.

### 9.3. Separating Two Independent States: Execution State and Quality Decision

~~~sql
CREATE TEMP VIEW dq_run_quality_report AS
WITH outcomes AS (
    SELECT
        run_id,
        COUNT(*) AS verdict_rows,
        COUNT(*) FILTER (
            WHERE verdict='PASS'
        ) AS pass_count,
        COUNT(*) FILTER (
            WHERE verdict='FAIL'
        ) AS fail_count,
        COUNT(*) FILTER (
            WHERE verdict='UNKNOWN'
        ) AS unknown_count,
        COUNT(*) FILTER (
            WHERE verdict='NOT_APPLICABLE'
        ) AS na_count,
        COUNT(*) FILTER (
            WHERE verdict='FAIL' AND hard_block
        ) AS hard_findings,
        COUNT(*) FILTER (
            WHERE verdict='FAIL' AND NOT hard_block
        ) AS soft_findings
    FROM dq_rule_results
    GROUP BY run_id
),
expected AS (
    SELECT run_id,COUNT(*) AS expected_rules
    FROM dq_expected_assignments
    GROUP BY run_id
),
gaps AS (
    SELECT
        run_id,COUNT(*) AS rule_gap_count
    FROM dq_rule_execution_gaps
    GROUP BY run_id
),
finality AS (
    SELECT
        m.run_id,
        BOOL_AND(
            m.finalized_at<=r.assessment_as_of
        ) AS source_manifest_final
    FROM dq_source_manifest m
    JOIN dq_runs r ON r.run_id=m.run_id
    GROUP BY m.run_id
)
SELECT
    r.run_id,r.source_snapshot_id,
    d.expected_source_ids,
    d.received_expected_ids,
    d.missing_source_ids,d.unexpected_source_ids,
    d.duplicated_delivery_keys,
    COALESCE(e.expected_rules,0) AS expected_rules,
    COALESCE(o.verdict_rows,0) AS verdict_rows,
    COALESCE(g.rule_gap_count,0) AS rule_gap_count,
    COALESCE(o.pass_count,0) AS pass_count,
    COALESCE(o.fail_count,0) AS fail_count,
    COALESCE(o.unknown_count,0) AS unknown_count,
    COALESCE(o.na_count,0) AS na_count,
    COALESCE(o.hard_findings,0) AS hard_findings,
    COALESCE(o.soft_findings,0) AS soft_findings,
    CASE
        WHEN COALESCE(f.source_manifest_final,FALSE)=FALSE
          OR d.expected_source_ids=0
          OR d.missing_source_ids>0
          OR d.unexpected_source_ids>0
          OR d.duplicated_delivery_keys>0
          OR COALESCE(e.expected_rules,0)=0
          OR COALESCE(g.rule_gap_count,0)>0
          OR COALESCE(o.verdict_rows,0)
                <>COALESCE(e.expected_rules,0)
          OR a.master_final=FALSE
          OR a.ledger_final=FALSE
            THEN 'HOLD_RECONCILIATION'
        ELSE 'RECONCILED'
    END AS execution_state,
    CASE
        WHEN COALESCE(o.hard_findings,0)>0
            THEN 'BLOCK_PUBLISH'
        WHEN COALESCE(o.unknown_count,0)>0
          OR COALESCE(g.rule_gap_count,0)>0
            THEN 'HOLD_EVIDENCE'
        WHEN COALESCE(o.soft_findings,0)>0
            THEN 'HOLD_SOFT_REVIEW'
        ELSE 'PASS_FULL'
    END AS outcome_only_quality_gate
FROM dq_runs r
JOIN dq_delivery_coverage d ON d.run_id=r.run_id
JOIN dq_authority_state a ON a.run_id=r.run_id
LEFT JOIN expected e ON e.run_id=r.run_id
LEFT JOIN outcomes o ON o.run_id=r.run_id
LEFT JOIN gaps g ON g.run_id=r.run_id
LEFT JOIN finality f ON f.run_id=r.run_id;
~~~

~~~sql
SELECT
    run_id,execution_state,outcome_only_quality_gate,
    expected_source_ids,received_expected_ids,
    expected_rules,verdict_rows,
    hard_findings,soft_findings
FROM dq_run_quality_report
ORDER BY run_id;
~~~

| Run | Execution / delivery | Outcome-based quality gate | Interpretation |
| --- | --- | --- | --- |
| **R1** | **HOLD_RECONCILIATION** | **BLOCK_PUBLISH** | Raw missing E12 / extra E99 / retry E05, plus 11 hard findings on S1. |
| **R2** | **RECONCILED** | **HOLD_SOFT_REVIEW** | Coverage and hard rules pass; two SLA findings on E06/E11 require handling per consumer contract. |

**Never publish based solely on `outcome_only_quality_gate`.** Combine it with `execution_state`, quarantine/exclusion policy, owner approvals, consumer acceptance, and authority finality. An R2 with soft SLA findings **does not automatically force quarantine**; policy may permit `PASS_WITH_WARNINGS` upon approval while keeping breaches and evidence intact. This lesson uses `HOLD_SOFT_REVIEW` to prevent silent auto-release.

### 9.4. Hard Failures Must Not Be Masked by Averages

In R1, pass share is **63/82 ≈ 76.83%**, yet **11 hard findings** remain; averaging across observations cannot “compensate” for a hard defect. In R2, pass share reaches **82/84 ≈ 97.62%** with 0 hard findings and complete delivery coverage, yet **E06/E11 carry SLA breaches** that consumers must know about. The core goal is not choosing a single percentage threshold to override all rule severities.

**Important coverage note:** The view in Section 9.3 suffices for this fixture because the manifest, source key set, and rule assignments were checked separately. Production must embed **exact manifest parity, rule-catalog integrity, and artifact digests** into an immutable gate rather than checking row counts or boolean finality flags alone.

### 9.5. SQL Assertions: Checking Key Milestones in One Block

After executing Sections 5–9, run assertions against **persisted TEMP results** so failures raise clear errors instead of merely printing polished tables:

~~~sql
DO $$
DECLARE
    r1 RECORD;
    r2 RECORD;
    rule_gaps bigint;
    finding_r1 bigint;
    finding_r2 bigint;
BEGIN
    SELECT * INTO r1
    FROM dq_run_quality_report WHERE run_id='R1';

    SELECT * INTO r2
    FROM dq_run_quality_report WHERE run_id='R2';

    SELECT COUNT(*) INTO rule_gaps
    FROM dq_rule_execution_gaps;

    SELECT COUNT(*) INTO finding_r1
    FROM dq_findings WHERE run_id='R1';

    SELECT COUNT(*) INTO finding_r2
    FROM dq_findings WHERE run_id='R2';

    IF r1.run_id IS NULL OR r2.run_id IS NULL
        THEN RAISE EXCEPTION 'Expected runs are missing';
    END IF;

    IF rule_gaps<>0 THEN
        RAISE EXCEPTION 'Missing or unexpected rule IDs';
    END IF;

    IF r1.expected_source_ids<>16
       OR r1.received_expected_ids<>15
       OR r1.missing_source_ids<>1
       OR r1.unexpected_source_ids<>1
       OR r1.duplicated_delivery_keys<>1
       OR r1.expected_rules<>112
       OR r1.verdict_rows<>112
       OR r1.pass_count<>63
       OR r1.fail_count<>19
       OR r1.na_count<>30
       OR r1.hard_findings<>11
       OR r1.execution_state<>'HOLD_RECONCILIATION'
       OR r1.outcome_only_quality_gate<>'BLOCK_PUBLISH'
       OR finding_r1<>19 THEN
        RAISE EXCEPTION 'R1 golden assertions failed';
    END IF;

    IF r2.expected_source_ids<>16
       OR r2.received_expected_ids<>16
       OR r2.missing_source_ids<>0
       OR r2.unexpected_source_ids<>0
       OR r2.duplicated_delivery_keys<>0
       OR r2.expected_rules<>112
       OR r2.verdict_rows<>112
       OR r2.pass_count<>82
       OR r2.fail_count<>2
       OR r2.na_count<>28
       OR r2.hard_findings<>0
       OR r2.execution_state<>'RECONCILED'
       OR r2.outcome_only_quality_gate<>'HOLD_SOFT_REVIEW'
       OR finding_r2<>2 THEN
        RAISE EXCEPTION 'R2 golden assertions failed';
    END IF;

    RAISE NOTICE
        'Rule and delivery fixture passes the golden assertions';
END $$;
~~~

These assertions protect **fixture benchmarks**, not replacing exact ID-set parity or independent source/reference/rule-catalog integrity checks. Production must rely on source attestation, reproducible snapshots, rule assignment signatures, and audit controls rather than hardcoding target measurements as “correctness”. When sources or policies intentionally change, establish new owner-approved golden baselines instead of disabling assertions to force green builds.

---

## 10. Comparing Runs and Preserving Remediation History

### 10.1. Finding State Transitions by Exact Event–Rule Key

~~~sql
WITH before AS (
    SELECT
        window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_findings WHERE run_id='R1'
),
after AS (
    SELECT
        window_id,tenant_id,event_id,
        rule_id,rule_version
    FROM dq_findings WHERE run_id='R2'
),
transitions AS (
    SELECT
        COALESCE(b.window_id,a.window_id)
            AS window_id,
        COALESCE(b.tenant_id,a.tenant_id)
            AS tenant_id,
        COALESCE(b.event_id,a.event_id)
            AS event_id,
        COALESCE(b.rule_id,a.rule_id)
            AS rule_id,
        CASE
            WHEN b.rule_id IS NOT NULL
             AND a.rule_id IS NULL THEN 'RESOLVED'
            WHEN b.rule_id IS NULL
             AND a.rule_id IS NOT NULL THEN 'NEW'
            ELSE 'STILL_FAILING'
        END AS transition_state
    FROM before b
    FULL OUTER JOIN after a
      ON a.window_id=b.window_id
     AND a.tenant_id=b.tenant_id
     AND a.event_id=b.event_id
     AND a.rule_id=b.rule_id
     AND a.rule_version=b.rule_version
)
SELECT
    transition_state,
    COUNT(*) AS findings
FROM transitions
GROUP BY transition_state
ORDER BY transition_state;
~~~

Expected:

| Transition | Event–Rule Findings |
| --- | ---: |
| **RESOLVED** | **17** |
| **STILL_FAILING** | **2** |
| **NEW** | **0** |

**E06/RECEIVED_ON_TIME** and **E11/RECEIVED_ON_TIME** remain FAIL even after other fields are fixed. This captures **original historical** timeliness, not a newly introduced pipeline fault. If rule version changes, never label disappeared findings as “source fixed” when the rule itself was relaxed.

### 10.2. Listing Corrected Source Revisions

~~~sql
SELECT
    a.window_id,a.tenant_id,a.event_id,
    a.source_revision AS before_revision,
    b.source_revision AS after_revision,
    a.source_record_ref AS before_ref,
    b.source_record_ref AS after_ref
FROM dq_source_orders a
JOIN dq_source_orders b
  ON b.window_id=a.window_id
 AND b.tenant_id=a.tenant_id
 AND b.event_id=a.event_id
WHERE a.run_id='R1'
  AND b.run_id='R2'
  AND a.source_revision<>b.source_revision
ORDER BY a.event_id;
~~~

Expected: exact **9 IDs:** E02, E03, E06, E07, E09, E10, E13, E14, E15. **17 resolved findings do not equal 17 corrected source records.** E01/E05 are partner members in duplicate pairs: changing E03/E07's business keys causes E01/E05 to flip to PASS even though their own revisions did not increment.

### 10.3. Retaining Two Histories Instead of Keeping Only the “Clean Copy”

- **Historical rule verdicts:** store both R1 FAIL and R2 PASS/FAIL with `rule_version/source_revision/evidence_ref`.
- **Incident remediation:** track issue OPEN → CORRECTION_APPLIED → RECHECKED → VERIFIED → CLOSED upon consumer acknowledgements; never UPDATE R1 verdicts.
- **Historical SLA:** E06/E11 `received_at` is immutable; backfills do not rewrite late arrivals into on-time.
- **Consumer restatement:** if S1 had been published, specify which fields/rules S2 supersedes and which version the consumer ACKed.
- **Exceptions:** if an owner accepts a soft SLA breach, the exception requires scope, justification, and expiry without deleting the underlying source finding.

A run that **completed computation** may still detect bad data; a run that **received complete source coverage** may still carry SLA warnings. Maintain audit records and policy versions so any reviewer can reproduce the conclusion.

---

## 11. Java 17: Independent Rule and Source Verification Oracle

The goal of the Java program is not to query SQL summary tables and echo identical numbers. Java **independently builds the S1/S2 fixtures**, evaluates all seven rules directly from the rule contract, verifies source manifests/deliveries, and compares before/after finding sets. This provides an **implementation-level independent oracle**; if both SQL and Java misread the business contract in the same way they will still agree, so truth sources and rule policies must be approved by business owners.

Save the code below into a sandbox Java file **`IntegratedQualityRulesWorkshop.java`** when practicing. The author generates lesson Markdown only; this code is an exercise artifact for learners to compile and run, **not** proof that Java compiled in the documentation-authoring environment.

### 11.1. Complete Java 17 Program

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class IntegratedQualityRulesWorkshop {

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    enum Rule {
        CUSTOMER_REQUIRED("COMPLETENESS",true),
        AMOUNT_POSITIVE("VALIDITY",true),
        CURRENCY_ALLOWED("VALIDITY",true),
        LEDGER_MATCH("ACCURACY",true),
        CUSTOMER_FK("CONSISTENCY",true),
        BUSINESS_KEY_UNIQUE("UNIQUENESS",false),
        RECEIVED_ON_TIME("TIMELINESS",false);

        final String dimension;
        final boolean hard;

        Rule(String dimension,boolean hard) {
            this.dimension=dimension;
            this.hard=hard;
        }
    }

    record Event(
        String run,String window,String tenant,
        String id,int n,String status,
        int sourceRevision,String businessKey,
        String customerId,BigDecimal amount,
        BigDecimal ledger,String currency,
        Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {
        boolean settled() {
            return status.equals("SETTLED");
        }
    }

    record EventKey(
        String run,String window,String tenant,String id
    ) {}

    record BusinessKey(
        String run,String window,String tenant,String key
    ) {}

    record Delivery(
        String run,String deliveryId,
        String window,String tenant,String eventId
    ) {}

    record Result(
        String run,String window,String tenant,
        String eventId,Rule rule,Verdict verdict,
        String reason,int sourceRevision,String sourceRef
    ) {}

    record Outcome(Verdict verdict,String reason) {}

    static class Counter {
        long pass,fail,unknown,na,hard,soft;

        void add(Verdict verdict,boolean hardRule) {
            switch (verdict) {
                case PASS -> pass=Math.addExact(pass,1L);
                case FAIL -> {
                    fail=Math.addExact(fail,1L);
                    if (hardRule) {
                        hard=Math.addExact(hard,1L);
                    } else {
                        soft=Math.addExact(soft,1L);
                    }
                }
                case UNKNOWN ->
                    unknown=Math.addExact(unknown,1L);
                case NOT_APPLICABLE ->
                    na=Math.addExact(na,1L);
            }
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }

        long total() {
            return Math.addExact(eligible(),na);
        }

        void merge(Counter other) {
            pass=Math.addExact(pass,other.pass);
            fail=Math.addExact(fail,other.fail);
            unknown=Math.addExact(unknown,other.unknown);
            na=Math.addExact(na,other.na);
            hard=Math.addExact(hard,other.hard);
            soft=Math.addExact(soft,other.soft);
        }
    }

    record DeliveryCoverage(
        int physical,int expected,int receivedExpected,
        int missing,int unexpected,int duplicateKeys
    ) {}

    static void check(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static String id(int n) {
        return String.format(Locale.ROOT,"E%02d",n);
    }

    static BigDecimal amount(int vnd) {
        return BigDecimal.valueOf(vnd);
    }

    static Event source(String run,int n) {
        String window=n<=8 ? "W1" : "W2";
        String tenant=(n<=4 || n>=9 && n<=12)
            ? "A" : "B";
        String eventId=id(n);
        boolean corrected=run.equals("R2");
        String date=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        int receiveMinute=n==6 ? 18
            : n==11 ? 24
            : n==8 ? 30
            : n==14 ? 10 : 5;

        int revision=corrected
            && Set.of(2,3,6,7,9,10,13,14,15).contains(n)
                ? 2 : 1;

        String customerId=
            !corrected && (n==2 || n==10)
                ? null
            : !corrected && n==9 ? "A999"
            : !corrected && n==13 ? "B999"
            : tenant.equals("A") ? "A01" : "B01";

        BigDecimal amountVnd=
            !corrected && n==3 ? amount(-300000)
            : !corrected && n==7 ? amount(650000)
            : !corrected && n==14 ? amount(0)
            : amount(n*100000);

        String currency=
            !corrected && n==6 ? "XXX"
            : !corrected && n==15 ? "EUR"
            : "VND";

        String businessKey=
            corrected && Set.of(3,7,15).contains(n)
                ? "ORD-"+eventId
            : n==1 || n==3 ? "DUP-W1-A"
            : n==5 || n==7 ? "DUP-W1-B"
            : n==13 || n==15 ? "DUP-W2-B"
            : "ORD-"+eventId;

        String status=Set.of(4,8,12,16).contains(n)
            ? "CANCELLED" : "SETTLED";

        return new Event(
            run,window,tenant,eventId,n,status,
            revision,businessKey,customerId,
            amountVnd,amount(n*100000),currency,
            Instant.parse(date+"T02:00:00Z"),
            Instant.parse(
                date+"T02:"
                +String.format(
                    Locale.ROOT,"%02d",receiveMinute
                )+":00Z"
            ),
            "source:"+run+":"+eventId+":rev"+revision
        );
    }

    static List<Event> sourceSnapshots() {
        List<Event> source=new ArrayList<>();
        for (String run:List.of("R1","R2")) {
            for (int n=1;n<=16;n++) {
                source.add(source(run,n));
            }
        }
        return List.copyOf(source);
    }

    // Independent expected IDs, not computed by counting
    // the deliveries the evaluator happened to receive.
    static Map<String,Set<String>> manifest() {
        Map<String,Set<String>> m=new TreeMap<>();
        for (String run:List.of("R1","R2")) {
            m.put(run+"|W1|A",
                Set.of("E01","E02","E03","E04"));
            m.put(run+"|W1|B",
                Set.of("E05","E06","E07","E08"));
            m.put(run+"|W2|A",
                Set.of("E09","E10","E11","E12"));
            m.put(run+"|W2|B",
                Set.of("E13","E14","E15","E16"));
        }
        return Map.copyOf(m);
    }

    static String scope(String run,String window,
                        String tenant) {
        return run+"|"+window+"|"+tenant;
    }

    static String scope(Event e) {
        return scope(e.run(),e.window(),e.tenant());
    }

    static EventKey eventKey(Event e) {
        return new EventKey(
            e.run(),e.window(),e.tenant(),e.id()
        );
    }

    static Map<BusinessKey,Integer> uniquenessIndex(
        List<Event> source
    ) {
        Map<BusinessKey,Integer> counts=new HashMap<>();
        for (Event e:source) {
            if (!e.settled()) continue;
            BusinessKey key=new BusinessKey(
                e.run(),e.window(),e.tenant(),
                e.businessKey()
            );
            counts.merge(
                key,1,Math::addExact
            );
        }
        return counts;
    }

    static Outcome result(Verdict v,String reason) {
        return new Outcome(v,reason);
    }

    static Outcome evaluate(
        Event e,Rule rule,
        Map<BusinessKey,Integer> groupCounts,
        boolean masterFinal,boolean ledgerFinal
    ) {
        if (!e.settled()) {
            return result(
                Verdict.NOT_APPLICABLE,"OUT_OF_SCOPE"
            );
        }

        return switch (rule) {
            case CUSTOMER_REQUIRED -> {
                boolean missing=e.customerId()==null
                    || e.customerId().isBlank();
                yield missing
                    ? result(Verdict.FAIL,"CUSTOMER_MISSING")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case AMOUNT_POSITIVE -> {
                boolean bad=e.amount()==null
                    || e.amount().signum()<=0;
                yield bad
                    ? result(Verdict.FAIL,"AMOUNT_NOT_POSITIVE")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case CURRENCY_ALLOWED -> {
                boolean bad=e.currency()==null
                    || !Set.of("VND","USD")
                        .contains(e.currency());
                yield bad
                    ? result(Verdict.FAIL,"CURRENCY_NOT_ALLOWED")
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case LEDGER_MATCH -> {
                if (!ledgerFinal || e.ledger()==null) {
                    yield result(
                        Verdict.UNKNOWN,"LEDGER_NOT_FINAL"
                    );
                }
                boolean bad=e.amount()==null
                    || e.amount().compareTo(e.ledger())!=0;
                yield bad
                    ? result(
                        Verdict.FAIL,"AMOUNT_LEDGER_MISMATCH"
                    )
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case CUSTOMER_FK -> {
                if (e.customerId()==null
                    || e.customerId().isBlank()) {
                    yield result(
                        Verdict.NOT_APPLICABLE,
                        "NO_PARENT_KEY"
                    );
                }
                if (!masterFinal) {
                    yield result(
                        Verdict.UNKNOWN,"MASTER_NOT_FINAL"
                    );
                }
                boolean parentValid=
                    e.tenant().equals("A")
                        && e.customerId().equals("A01")
                    || e.tenant().equals("B")
                        && e.customerId().equals("B01");
                yield parentValid
                    ? result(Verdict.PASS,"CHECK_OK")
                    : result(Verdict.FAIL,"PARENT_NOT_FOUND");
            }

            case BUSINESS_KEY_UNIQUE -> {
                BusinessKey key=new BusinessKey(
                    e.run(),e.window(),
                    e.tenant(),e.businessKey()
                );
                boolean duplicated=
                    groupCounts.getOrDefault(key,0)>1;
                yield duplicated
                    ? result(
                        Verdict.FAIL,"DUPLICATE_BUSINESS_KEY"
                    )
                    : result(Verdict.PASS,"CHECK_OK");
            }

            case RECEIVED_ON_TIME -> {
                if (e.eventAt()==null
                    || e.receivedAt()==null) {
                    yield result(
                        Verdict.UNKNOWN,"TIME_EVIDENCE_MISSING"
                    );
                }
                boolean late=e.receivedAt().isAfter(
                    e.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                );
                yield late
                    ? result(Verdict.FAIL,"SLA_LATE_ARRIVAL")
                    : result(Verdict.PASS,"CHECK_OK");
            }
        };
    }

    static List<Result> evaluateAll(List<Event> source) {
        Map<BusinessKey,Integer> grouped=
            uniquenessIndex(source);
        List<Result> rows=new ArrayList<>();

        for (Event e:source) {
            for (Rule rule:Rule.values()) {
                Outcome outcome=evaluate(
                    e,rule,grouped,true,true
                );
                rows.add(new Result(
                    e.run(),e.window(),e.tenant(),e.id(),
                    rule,outcome.verdict(),outcome.reason(),
                    e.sourceRevision(),e.sourceRef()
                ));
            }
        }
        return List.copyOf(rows);
    }

    static void verifySourceManifest(
        List<Event> source,
        Map<String,Set<String>> expected
    ) {
        Map<String,Set<String>> unmatched=new HashMap<>();
        expected.forEach(
            (key,ids)->unmatched.put(
                key,new HashSet<>(ids)
            )
        );

        for (Event e:source) {
            Set<String> current=unmatched.get(scope(e));
            check(
                current!=null && current.remove(e.id()),
                "SOURCE_MISSING_UNEXPECTED_OR_DUPLICATE"
            );
        }
        for (Set<String> remaining:unmatched.values()) {
            check(remaining.isEmpty(),"SOURCE_MANIFEST_GAP");
        }
    }

    static List<Delivery> deliveries(
        List<Event> source
    ) {
        List<Delivery> deliveries=new ArrayList<>();
        for (Event e:source) {
            if (e.run().equals("R1")
                && e.id().equals("E12")) continue;

            deliveries.add(new Delivery(
                e.run(),"raw-"+e.id(),
                e.window(),e.tenant(),e.id()
            ));
        }

        deliveries.add(new Delivery(
            "R1","retry-E05","W1","B","E05"
        ));
        deliveries.add(new Delivery(
            "R1","raw-E99","W2","B","E99"
        ));

        return List.copyOf(deliveries);
    }

    static DeliveryCoverage deliveryCoverage(
        String run,List<Delivery> deliveries,
        Map<String,Set<String>> expected
    ) {
        Map<String,Integer> seen=new HashMap<>();
        int physical=0;
        Set<String> unexpected=new HashSet<>();

        for (Delivery d:deliveries) {
            if (!d.run().equals(run)) continue;
            physical++;

            String scope=scope(
                d.run(),d.window(),d.tenant()
            );
            String key=scope+"|"+d.eventId();
            seen.merge(key,1,Integer::sum);

            if (!expected.getOrDefault(
                    scope,Set.of()).contains(d.eventId())) {
                unexpected.add(key);
            }
        }

        int expectedIds=0;
        int receivedExpected=0;
        int missing=0;

        for (Map.Entry<String,Set<String>> entry:
                expected.entrySet()) {
            if (!entry.getKey().startsWith(run+"|"))
                continue;

            for (String eventId:entry.getValue()) {
                expectedIds++;
                String key=entry.getKey()+"|"+eventId;
                if (seen.containsKey(key)) {
                    receivedExpected++;
                } else {
                    missing++;
                }
            }
        }

        int duplicatedDeliveryKeys=(int)seen.values()
            .stream().filter(n->n>1).count();

        return new DeliveryCoverage(
            physical,expectedIds,receivedExpected,
            missing,unexpected.size(),duplicatedDeliveryKeys
        );
    }

    static Counter count(
        List<Result> rows,String run,Rule rule
    ) {
        Counter c=new Counter();
        for (Result r:rows) {
            if (!r.run().equals(run)) continue;
            if (rule!=null && r.rule()!=rule) continue;
            c.add(r.verdict(),r.rule().hard);
        }
        return c;
    }

    static Counter countScope(
        List<Result> rows,String run,
        String window,String tenant
    ) {
        Counter c=new Counter();
        for (Result r:rows) {
            if (r.run().equals(run)
                && r.window().equals(window)
                && r.tenant().equals(tenant)) {
                c.add(r.verdict(),r.rule().hard);
            }
        }
        return c;
    }

    static void checkScope(
        List<Result> results,
        String run,String window,String tenant,
        long pass,long fail,long na,long hard
    ) {
        Counter c=countScope(results,run,window,tenant);
        check(
            c.total()==28
                && c.pass==pass
                && c.fail==fail
                && c.na==na
                && c.unknown==0
                && c.hard==hard,
            "SCOPE_GOLDEN_"+run+"_"+window+"_"+tenant
        );
    }

    static void checkRule(
        List<Result> results,String run,
        Rule rule,long pass,long fail,long na
    ) {
        Counter c=count(results,run,rule);
        check(
            c.total()==16 && c.pass==pass
                && c.fail==fail && c.na==na
                && c.unknown==0,
            "RULE_GOLDEN_"+run+"_"+rule
        );
    }

    static String businessFindingKey(Result r) {
        return r.window()+"|"+r.tenant()
            +"|"+r.eventId()+"|"+r.rule().name();
    }

    static Set<String> findingSet(
        List<Result> rows,String run
    ) {
        Set<String> result=new TreeSet<>();
        for (Result r:rows) {
            if (r.run().equals(run)
                && r.verdict()==Verdict.FAIL) {
                check(
                    result.add(businessFindingKey(r)),
                    "DUPLICATE_FINDING"
                );
            }
        }
        return result;
    }

    static long amountSum(
        List<Event> events,String run,
        boolean ledger
    ) {
        long value=0;
        for (Event e:events) {
            if (!e.run().equals(run)) continue;
            value=Math.addExact(
                value,
                (ledger ? e.ledger() : e.amount())
                    .longValueExact()
            );
        }
        return value;
    }

    static String rate(long pass,long eligible) {
        if (eligible==0) return "NO_ELIGIBLE";
        return BigDecimal.valueOf(pass)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(eligible),
                2,RoundingMode.HALF_UP
            ).toPlainString()+"%";
    }

    static void verifyGoldenRules(
        List<Result> rows
    ) {
        checkRule(
            rows,"R1",Rule.CUSTOMER_REQUIRED,10,2,4
        );
        checkRule(
            rows,"R1",Rule.AMOUNT_POSITIVE,10,2,4
        );
        checkRule(
            rows,"R1",Rule.CURRENCY_ALLOWED,10,2,4
        );
        checkRule(
            rows,"R1",Rule.LEDGER_MATCH,9,3,4
        );
        checkRule(
            rows,"R1",Rule.CUSTOMER_FK,8,2,6
        );
        checkRule(
            rows,"R1",Rule.BUSINESS_KEY_UNIQUE,6,6,4
        );
        checkRule(
            rows,"R1",Rule.RECEIVED_ON_TIME,10,2,4
        );

        checkRule(
            rows,"R2",Rule.CUSTOMER_REQUIRED,12,0,4
        );
        checkRule(
            rows,"R2",Rule.AMOUNT_POSITIVE,12,0,4
        );
        checkRule(
            rows,"R2",Rule.CURRENCY_ALLOWED,12,0,4
        );
        checkRule(
            rows,"R2",Rule.LEDGER_MATCH,12,0,4
        );
        checkRule(
            rows,"R2",Rule.CUSTOMER_FK,12,0,4
        );
        checkRule(
            rows,"R2",Rule.BUSINESS_KEY_UNIQUE,12,0,4
        );
        checkRule(
            rows,"R2",Rule.RECEIVED_ON_TIME,10,2,4
        );

        checkScope(rows,"R1","W1","A",15,5,8,3);
        checkScope(rows,"R1","W1","B",16,5,7,2);
        checkScope(rows,"R1","W2","A",17,3,8,2);
        checkScope(rows,"R1","W2","B",15,6,7,4);

        checkScope(rows,"R2","W1","A",21,0,7,0);
        checkScope(rows,"R2","W1","B",20,1,7,0);
        checkScope(rows,"R2","W2","A",20,1,7,0);
        checkScope(rows,"R2","W2","B",21,0,7,0);
    }

    public static void main(String[] args) {
        List<Event> source=sourceSnapshots();
        Map<String,Set<String>> expected=manifest();

        check(source.size()==32,"TWO_SOURCE_SNAPSHOTS");
        verifySourceManifest(source,expected);

        List<Delivery> raw=deliveries(source);
        DeliveryCoverage r1Delivery=
            deliveryCoverage("R1",raw,expected);
        DeliveryCoverage r2Delivery=
            deliveryCoverage("R2",raw,expected);

        check(
            r1Delivery.physical()==17
                && r1Delivery.expected()==16
                && r1Delivery.receivedExpected()==15
                && r1Delivery.missing()==1
                && r1Delivery.unexpected()==1
                && r1Delivery.duplicateKeys()==1,
            "R1_INCOMPLETE_DELIVERY"
        );
        check(
            r2Delivery.physical()==16
                && r2Delivery.expected()==16
                && r2Delivery.receivedExpected()==16
                && r2Delivery.missing()==0
                && r2Delivery.unexpected()==0
                && r2Delivery.duplicateKeys()==0,
            "R2_RECONCILED_DELIVERY"
        );

        List<Result> evaluated=evaluateAll(source);
        check(evaluated.size()==224,"EXPECTED_VERDICTS");
        Set<String> resultKeys=new HashSet<>();
        for (Result r:evaluated) {
            String key=r.run()+"|"+businessFindingKey(r);
            check(
                resultKeys.add(key),
                "DUPLICATE_RUN_EVENT_RULE_RESULT"
            );
        }

        Counter r1=count(evaluated,"R1",null);
        Counter r2=count(evaluated,"R2",null);

        check(
            r1.total()==112 && r1.pass==63
            && r1.fail==19 && r1.na==30
            && r1.unknown==0 && r1.eligible()==82
            && r1.hard==11 && r1.soft==8,
            "R1_GLOBAL_RULES"
        );
        check(
            r2.total()==112 && r2.pass==82
            && r2.fail==2 && r2.na==28
            && r2.unknown==0 && r2.eligible()==84
            && r2.hard==0 && r2.soft==2,
            "R2_GLOBAL_RULES"
        );

        verifyGoldenRules(evaluated);

        Set<String> f1=findingSet(evaluated,"R1");
        Set<String> f2=findingSet(evaluated,"R2");

        Set<String> resolved=new TreeSet<>(f1);
        resolved.removeAll(f2);

        Set<String> persistent=new TreeSet<>(f1);
        persistent.retainAll(f2);

        Set<String> newFindings=new TreeSet<>(f2);
        newFindings.removeAll(f1);

        check(
            f1.size()==19 && f2.size()==2
            && resolved.size()==17
            && persistent.size()==2
            && newFindings.isEmpty(),
            "FINDING_TRANSITIONS"
        );
        check(
            persistent.equals(Set.of(
                "W1|B|E06|RECEIVED_ON_TIME",
                "W2|A|E11|RECEIVED_ON_TIME"
            )),
            "LATE_HISTORY_RETAINED"
        );

        Set<String> corrected=new TreeSet<>();
        for (int n=1;n<=16;n++) {
            Event before=source("R1",n);
            Event after=source("R2",n);
            if (after.sourceRevision()!=before.sourceRevision()) {
                corrected.add(id(n));
            }
        }
        check(
            corrected.equals(Set.of(
                "E02","E03","E06","E07","E09",
                "E10","E13","E14","E15"
            )),
            "SOURCE_REVISIONS"
        );

        check(
            amountSum(source,"R1",false)==11550000L
            && amountSum(source,"R2",false)==13600000L
            && amountSum(source,"R1",true)==13600000L
            && amountSum(source,"R2",true)==13600000L,
            "SOURCE_LEDGER_AMOUNTS"
        );

        // Fault-injection semantics independent of final fixture.
        Event e01=source("R1",1);
        Map<BusinessKey,Integer> groups=
            uniquenessIndex(source);

        check(
            evaluate(
                e01,Rule.LEDGER_MATCH,groups,true,false
            ).verdict()==Verdict.UNKNOWN,
            "UNFINALIZED_LEDGER_IS_UNKNOWN"
        );
        check(
            evaluate(
                e01,Rule.CUSTOMER_FK,groups,false,true
            ).verdict()==Verdict.UNKNOWN,
            "UNFINALIZED_MASTER_IS_UNKNOWN"
        );

        Event e02=source("R1",2);
        check(
            evaluate(
                e02,Rule.CUSTOMER_FK,groups,true,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "FK_WITHOUT_CUSTOMER_IS_NA"
        );

        Event e08=source("R1",8);
        check(
            evaluate(
                e08,Rule.RECEIVED_ON_TIME,
                groups,true,true
            ).verdict()==Verdict.NOT_APPLICABLE,
            "CANCELLED_TIMELINESS_IS_NA"
        );

        Event e14=source("R1",14);
        check(
            evaluate(
                e14,Rule.RECEIVED_ON_TIME,
                groups,true,true
            ).verdict()==Verdict.PASS,
            "SLA_BOUNDARY_INCLUSIVE"
        );

        System.out.printf(
            Locale.ROOT,
            "R1 RAW=%d RECEIVED_EXPECTED=%d/%d "
            +"MISSING=%d EXTRA=%d RETRY_KEYS=%d%n",
            r1Delivery.physical(),
            r1Delivery.receivedExpected(),
            r1Delivery.expected(),
            r1Delivery.missing(),
            r1Delivery.unexpected(),
            r1Delivery.duplicateKeys()
        );
        System.out.printf(
            Locale.ROOT,
            "R2 RAW=%d RECEIVED_EXPECTED=%d/%d "
            +"MISSING=%d EXTRA=%d RETRY_KEYS=%d%n",
            r2Delivery.physical(),
            r2Delivery.receivedExpected(),
            r2Delivery.expected(),
            r2Delivery.missing(),
            r2Delivery.unexpected(),
            r2Delivery.duplicateKeys()
        );
        System.out.printf(
            Locale.ROOT,
            "R1 VERDICTS=%d PASS=%d FAIL=%d N_A=%d "
            +"ELIGIBLE=%d HARD=%d RATE=%s%n",
            r1.total(),r1.pass,r1.fail,r1.na,
            r1.eligible(),r1.hard,
            rate(r1.pass,r1.eligible())
        );
        System.out.printf(
            Locale.ROOT,
            "R2 VERDICTS=%d PASS=%d FAIL=%d N_A=%d "
            +"ELIGIBLE=%d HARD=%d RATE=%s%n",
            r2.total(),r2.pass,r2.fail,r2.na,
            r2.eligible(),r2.hard,
            rate(r2.pass,r2.eligible())
        );
        System.out.printf(
            Locale.ROOT,
            "FINDINGS RESOLVED=%d STILL_FAILING=%d "
            +"NEW=%d CORRECTED_SOURCE_IDS=%d%n",
            resolved.size(),persistent.size(),
            newFindings.size(),corrected.size()
        );
        System.out.println(
            "ALL_INTEGRATED_DQ_ASSERTIONS_PASS"
        );
    }
}
~~~

### 11.2. Expected Output and How to Read It

~~~text
R1 RAW=17 RECEIVED_EXPECTED=15/16 MISSING=1 EXTRA=1 RETRY_KEYS=1
R2 RAW=16 RECEIVED_EXPECTED=16/16 MISSING=0 EXTRA=0 RETRY_KEYS=0
R1 VERDICTS=112 PASS=63 FAIL=19 N_A=30 ELIGIBLE=82 HARD=11 RATE=76.83%
R2 VERDICTS=112 PASS=82 FAIL=2 N_A=28 ELIGIBLE=84 HARD=0 RATE=97.62%
FINDINGS RESOLVED=17 STILL_FAILING=2 NEW=0 CORRECTED_SOURCE_IDS=9
ALL_INTEGRATED_DQ_ASSERTIONS_PASS
~~~

In a Java 17 sandbox environment, verify with:

~~~text
javac -encoding UTF-8 IntegratedQualityRulesWorkshop.java
java IntegratedQualityRulesWorkshop
~~~

Java uses **in-code generated source data** with no PostgreSQL connection; passing assertions verifies fixture logic, **not** benchmark performance, source signatures, authority completeness on live data, or release clearance. Records stay in a `List` for lesson readability; at scale, use **streaming batches, bounded keyed state, immutable source checkpoints, and a durable findings store**, never loading the entire source onto the heap.

### 11.3. Java/SQL Semantics Comparison and Limitations

| Aspect | Java 17 | PostgreSQL | Requirement |
| --- | --- | --- | --- |
| Currency amount | `BigDecimal.compareTo` | `numeric IS DISTINCT FROM` | Same normalized currency and authority. |
| Whitespace/NULL | `String.isBlank()` | `BTRIM(x)='' OR x IS NULL` | Golden tests for Unicode normalization. |
| Timezone | `Instant` UTC | `timestamptz` | Compare identical event/received instants. |
| SLA boundary | `isAfter(deadline)` | `received_at > event_time+10m` | Exactly 10 minutes = PASS. |
| Business key | `BusinessKey` record | `PARTITION BY run/window/tenant/key` | Same namespace and source revisions. |
| Master FK | Simulated tenant A01/B01 | Effective-dated master table | Finalized source/reference authority. |
| Missing master | `UNKNOWN` | `master_final=false ⇒ UNKNOWN` | Never fabricate PASS/FAIL. |
| Out-of-scope event | N/A | N/A | Excluded from eligible denominator. |
| Missing result row | Check expected counts/keys | `dq_rule_execution_gaps` | Never treat 0 FAIL as 100% PASS. |
| Error history | R1/R2 sets | Full outer join findings | Preserve old source/run revisions. |

**Note:** The Java demo verifies parent existence using a synthetic whitelist instead of joining an effective-dated master, so it does not exercise temporal FK semantics under multiple or overlapping validity windows. Production implementations require a versioned reference service/table and boundary tests; treat the two implementations as equivalent only over the **declared fixture**.

### 11.4. Preventing Memory Optimizations from Corrupting Results

- Counters keyed by `(run, window, tenant, rule)` require O(G) memory, whereas `GROUPING_BY(...toList())` retains every record in O(N).
- `BUSINESS_KEY_UNIQUE` must observe **every member in a group**; never mark the first member PASS before obtaining the global group count.
- Use `long` and `Math.addExact` for counts, and `BigDecimal` for monetary amounts; never average pre-rounded percentages.
- Across multiple workers, prefer **thread-confined counters + merge** and partition by source identity; never share an unlocked mutable `HashMap`.
- Retries require idempotency; adding partial counters from the same source partition twice causes double counting.
- Fault injections for missing sources, missing rules, stale references, or late corrections must force HOLD/re-evaluation rather than artificially inflating metrics by dropping records.
- Under high identity cardinality, use external keyed state/dedup/indexes, partitioning/spill, and checkpoints; never maintain an unbounded `event_id → entire payload` map.
- Top-K samples are for investigation only; full findings must go to access-controlled durable storage with proper retention.

---

## 12. Investigating Findings and Bounded Error Samples

### 12.1. Tracing from Reports Back to a Business Event

An auditable DQ outcome requires the lineage path:

`run_id → source snapshot → window/tenant/event → rule/version → verdict/reason → source_revision/ref → authority → owner/action`.

For example, R1/E03 has **three findings**: `AMOUNT_POSITIVE/AMOUNT_NOT_POSITIVE`, `LEDGER_MATCH/AMOUNT_LEDGER_MISMATCH`, and `BUSINESS_KEY_UNIQUE/DUPLICATE_BUSINESS_KEY`. R2/E03 PASSes all three, yet **R1's historical FAIL rows must never be updated or deleted**. E01 also flips uniqueness FAIL→PASS because E03 changed its business key, even though E01's revision stayed unchanged.

### 12.2. Investigation Samples Are Strictly a Subset of Full Findings

~~~sql
WITH affected AS (
    SELECT
        run_id,window_id,tenant_id,event_id,
        COUNT(*) AS finding_count,
        COUNT(*) FILTER (
            WHERE hard_block
        ) AS hard_finding_count,
        ARRAY_AGG(
            rule_id||':'||reason_code
            ORDER BY rule_id
        ) AS reason_refs
    FROM dq_findings
    GROUP BY run_id,window_id,tenant_id,event_id
),
ranked AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY run_id,window_id,tenant_id
            ORDER BY
                hard_finding_count DESC,
                finding_count DESC,
                event_id
        ) AS sample_rank
    FROM affected a
)
SELECT
    run_id,window_id,tenant_id,
    sample_rank,event_id,
    finding_count,hard_finding_count,reason_refs
FROM ranked
WHERE sample_rank<=2
ORDER BY run_id,window_id,tenant_id,sample_rank;
~~~

| Run/scope | Sample #1 | Sample #2 | Linked findings |
| --- | --- | --- | ---: |
| R1 W1/A | E03 (3, hard 2) | E02 (1, hard 1) | **4** |
| R1 W1/B | E06 (2, hard 1) | E07 (2, hard 1) | **4** |
| R1 W2/A | E09 (1, hard 1) | E10 (1, hard 1) | **2** |
| R1 W2/B | E14 (2, hard 2) | E13 (2, hard 1) | **4** |
| R2 W1/B | E06 (late) | — | **1** |
| R2 W2/A | E11 (late) | — | **1** |
| **Total** | **10 sampled events** | | **16 linked findings** |

There are **8 R1 samples linking 14/19 findings**, and **2 R2 samples linking all 2/2 findings**. Unsampled findings must still remain in the full ledger. Top-risk samples carry **selection bias** and must never be used to estimate population defect rates or ignore rare hard failures.

### 12.3. Differentiated Actions by Outcome Type

| Category | Evidence | Handling Action |
| --- | --- | --- |
| Verified hard FAIL | Rule verdict + finalized source truth | Quarantine affected records or block scope per policy. |
| Soft FAIL | Timeliness/uniqueness in fixture | Retain warning, review, consumer approval; do not auto-delete. |
| UNKNOWN | Ledger/master/time source unfinalized | HOLD_EVIDENCE, wait for source truth; do not fabricate PASS. |
| NOT_APPLICABLE | CANCELLED or missing FK key | Keep N/A; ensure other applicable rules still run. |
| NOT_EVALUATED | Expected event×rule missing verdict row | HOLD_RULE_EXECUTION, replay/rebuild. |
| Missing raw ID | Manifest ID absent from deliveries | Idempotent backfill, re-reconcile. |
| Unexpected raw ID | E99 outside manifest | Isolate, audit, do not inflate expected count. |
| Retry physical duplicate | E05 received twice | Dedup current projection; preserve raw arrival evidence. |
| Corrected source | E03 source revision 2 | Evaluate in new run; never update R1 verdict. |

In R1, even though 112 rule outcomes were computed over the frozen source snapshot, target ingestion still **lacks E12**. R1 cannot be published to consumers from incomplete raw deliveries. In R2, coverage is complete while E06/E11 remain soft-late; release requires a policy exception/approval if warnings are to be tolerated.

### 12.4. Audit, Security, and Ownership Boundaries

Every verdict/finding should record `evaluation_id, source_snapshot_id, manifest_ref, rule_id, rule_version, reference_version, source_revision, source_record_ref, assessment_as_of, actor, decision`. Source references can expose sensitive data if raw emails or customer IDs are embedded directly; use opaque identifiers, tenant-scoped access control, encryption, and defined retention.

Enforce separation of duties: **source owners** certify manifests/corrections; **rule owners** approve predicates and HARD/SOFT levels; **stewards** triage findings/quarantine; **on-call** executes planned replays; **consumer owners** approve partial releases and ACK updates; **security/privacy** governs tenant isolation, PII, and deletion. Job operators must not inherently hold permission to downgrade rule severity or purge historical findings.

---

## 13. Operational Architecture Derived from the Practice

### 13.1. Quality-Gated Evaluation Flow

~~~mermaid
flowchart TD
    A["Frozen source snapshot + independent manifest"] --> B["Exact identity, source revision, delivery checks"]
    C["Approved rule catalog + authority snapshots"] --> D["Applicability and rule evaluation"]
    B --> D
    D --> E["Full event-rule verdicts and findings"]
    E --> F["Counters with explicit denominators"]
    E --> G["Bounded triage sample"]
    B --> H["Exact missing, unexpected, duplicate deliveries"]
    F --> I{"Source and rule execution complete?"}
    H --> I
    I -->|No| J["HOLD_RECONCILIATION"]
    I -->|Yes| K{"Any verified hard findings?"}
    K -->|Yes| L["BLOCK_PUBLISH / quarantine"]
    K -->|No| M{"Unknown or soft findings?"}
    M -->|Yes| N["HOLD_EVIDENCE / SOFT_REVIEW"]
    M -->|No| O["PASS_FULL subject to release contract"]
    G --> P["RCA + correction plan + audit"]
    P --> A
~~~

### 13.2. Production Tables and Contracts to Maintain

| Entity | Grain | Protection Priorities |
| --- | --- | --- |
| `rule_catalog` | rule_id, rule_version | Immutable semantics, effective interval, approved owner. |
| `source_manifest` | snapshot, partition | Source-finalized expected IDs, offsets, checksum. |
| `evaluation_run` | run_id | Source/policy/reference/evaluator versions and assessment time. |
| `rule_result` | run, tenant, window, event, rule, version | Single verdict/unit, status+reason+evidence, append-only. |
| `finding` | run, tenant, window, event, rule, version | Full FAIL occurrences, never samples only. |
| `group_metric` | run, group_key | Raw pass/fail/unknown/N/A, source coverage, distinct affected. |
| `incident` | issue_id, revision | Correction/verification run, owner/approval/consumer ACK. |
| `outbox` | correction_id, consumer | Versioned notification, retry/idempotency. |

**A PRIMARY KEY only prevents duplicate keys; it does not stop UPDATE/DELETE.** Audit integrity requires separation of duties, append-only enforcement, protected storage, and retention policies. Raw payloads may be sensitive; never emit raw payloads or personal identifiers into metric labels.

### 13.3. Cross-Checking SQL/Java Semantics on Boundary Cases

| Topic | Golden Case |
| --- | --- |
| NULL/blank | Java `String.isBlank` vs SQL `BTRIM`; agree on Unicode whitespace contract. |
| Decimal | `BigDecimal.compareTo` vs PostgreSQL `numeric`; identical currency unit. |
| Temporal FK | Parent matches tenant, effective at event time; finalized master. |
| Event time | `Instant` and `timestamptz`, never JVM/session default local timezone. |
| Deadline | E14 arriving at exactly +10 min ⇒ PASS; E06/E11 >10 min ⇒ FAIL. |
| Applicability | CANCELLED/E08 arriving +30 min ⇒ timeliness N/A in fixture. |
| Missing customer | R1 E02/E10 Required FAIL while FK is N/A. |
| Accuracy authority | Unfinalized ledger ⇒ UNKNOWN, never PASS. |
| Uniqueness | Both members of duplicate group must FAIL, including the first arrival. |
| Retry | Two raw deliveries of E05 do not create a second source event. |
| Correction | R1 ledger FAIL remains intact even after R2 corrects it. |
| Gate | R1 incomplete+hard; R2 reconciled+soft warnings. |

Compare **every individual event×rule verdict/reason**, not just the total count of 19 FAILs. Two implementations can share identical totals while misclassifying different IDs; the business owner must validate the oracle.

### 13.4. Memory Management and Consistency at Scale

Given `N` events, `G` reporting group keys, and `K` distinct business keys requiring uniqueness checks:

- `groupingBy(key, toList())` retains O(N) event references; when only totals are needed, use `Map<GroupKey, Counter>` in O(G).
- `BUSINESS_KEY_UNIQUE` still needs **exact keyed state** O(K) or external sorting/DB indexing/state stores; O(G) group counts cannot prove non-duplication.
- A bounded `PriorityQueue(K)` can hold a top-K triage sample, while **all findings** stream out to a durable sink.
- Use `long`/`Math.addExact` for counts and `BigDecimal` for amounts along with raw numerators/denominators; never average rounded rates.
- Partition workloads into **disjoint source identity partitions** and merge counters; avoid double counting on retries or dual writes across workers.
- On source UPDATE/DELETE or late corrections, retract prior verdict contributions, re-evaluate impacted duplicate/FK groups, and emit a new report revision.
- Enforce group-cardinality limits, bounded batches, backpressure/spill, and checkpoint fencing; exceeding bounds must HOLD rather than silently drop data.
- Never evict window state before source manifests, correction/replay contracts, and consumer states permit.
- `ConcurrentHashMap`, `LongAdder`, or `System.gc()` alone solve neither source coverage, uniqueness correctness, nor memory state explosion.

### 13.5. Handling Changes in Rule v2

If the business promotes `BUSINESS_KEY_UNIQUE` to HARD, shifts SLA from 10→15 minutes, allows EUR, or subjects CANCELLED records to new rules, **rates and gates shift** even when source data is untouched. Author **`DQ-v2`**, retain DQ-v1 findings untouched, and run a fixed-policy replay/bridge when tracking trends. Never claim findings disappeared due to “cleaner data” when a rule change or altered owner approval caused it.

---

## 14. Investigation Runbook When Rules or Pipelines Misreport

### 14.1. Incident A — R1 Shows 16 Distinct Deliveries, Yet Consumer Lacks E12

**Symptom:** `COUNT(DISTINCT event_id)=16` in the raw table; dashboard reports no shortage, while consumers observe E12 is missing.

1. Pin `run_id=R1`, snapshot S1, and the finalized source manifest; do not query arbitrary live state.
2. Compare **exact composite IDs** from manifest against deliveries; finds missing E12 and unexpected E99.
3. Inspect E05 physical duplicates: 17 raw rows include one retry.
4. Distinguish E12 being CANCELLED from **not needing to receive E12**; N/A rule quality does not waive delivery coverage.
5. HOLD delivery state; block publishing R1.
6. Trigger an idempotent replay from source E12 with exact revision/offset; disallow E99 from compensating counts.
7. Strip E99 from current projections while keeping raw audit evidence for contamination RCA.
8. Deduplicate E05 physical retries while retaining raw arrival evidence.
9. Verify exact 16 expected IDs, 16 delivery keys, and source revision/content prior to cutover.
10. Emit a restatement if consumers previously saw S1, and track ACK.

### 14.2. Incident B — Rule PASS Rate Spikes After Customer Master Outage

**Symptom:** FK checker times out, `PARENT_NOT_FOUND` drops, and dashboards report improving quality.

1. Verify master snapshot/ref `CUSTOMER-v1` and finality as of evaluation time.
2. If the reference is unfinalized, SETTLED orders carrying customer IDs must yield **UNKNOWN**, never PASS.
3. SETTLED orders missing customer IDs remain **CUSTOMER_REQUIRED FAIL** and FK N/A.
4. Transition execution state to `HOLD_EVIDENCE` whenever required outcomes lack authority.
5. Re-check denominators: UNKNOWN stays eligible, whereas N/A does not.
6. Never lower FK `hard_block` severity to silence alerts.
7. Once authority finalizes, create a new evaluation run/revision.
8. Inspect exact event–rule transitions, not just aggregate PASS counts.
9. Log an incident assigning ownership to the reference pipeline team.
10. Lift release holds only after full source/manifest + rule coverage verification.

### 14.3. Incident C — Uniqueness Under-Counts After Parallelization

**Symptom:** Multi-worker Java run catches only three duplicate errors instead of six.

1. Inspect the business-key namespace `(run, window, tenant, key)`.
2. If worker A reads E01 while worker B reads E03, each worker may mistakenly believe its key is unique.
3. Enforce **global exact group counts** or hash-partition all members sharing the same business key together.
4. Both members of each duplicate pair must FAIL, not merely the second arrival.
5. Never infer uniqueness health from standalone `COUNT(DISTINCT business_key)`.
6. Confirm physical retries of E05 are not treated as a second distinct source event.
7. Re-evaluate groups E01/E03, E05/E07, and E13/E15.
8. Verify all 112 event×rule outcomes and 19 R1 findings.
9. Check keyed-state memory budgets; spill to an external index if needed.
10. Reopen the publish gate only after full parity and audit checks pass.

### 14.4. Incident D — R2 Retains Two FAILs Despite Source Corrections

**Symptom:** Product owner asks why R2 fails to hit 100% rule PASS.

1. Confirm S2 corrected nine source records while keeping rule v1 unchanged.
2. Inspect remaining full findings: E06 and E11 under `RECEIVED_ON_TIME`.
3. E06 delayed 18 minutes and E11 delayed 24 minutes against a 10-minute SLA ⇒ both FAIL.
4. Preserve original event and received timestamps; do not backdate.
5. Confirm pipeline deliveries are `RECONCILED` (16/16, zero E99/retries).
6. Hard findings = 0; quality gate stands at `HOLD_SOFT_REVIEW`.
7. Ask the consumer owner whether `PASS_WITH_WARNINGS` is permissible per contract.
8. If approved, release the signed version alongside SLA warnings and full history.
9. Track downstream ACKs and business reporting deadlines.
10. Feed timeliness violations into source-pipeline RCA without purging R1/R2 findings.

### 14.5. Incident E — Rule Version Bump Causes “17 Findings to Vanish”

**Symptom:** Operator switches rule policy from DQ-v1 to DQ-v2 and announces “17 defects fixed”.

1. Compare rule semantic hashes, effective intervals, applicability, and severities.
2. If source IDs are unchanged while predicates shifted, **do not** report it as a source correction.
3. Run v1 over S1/S2 to measure isolated source-correction impact.
4. Run v2 over identical frozen snapshots to isolate policy-change impact.
5. Produce a version bridge matrix; never blend denominators or gates across versions.
6. Keep v1 findings immutable; do not overwrite them.
7. Obtain owner sign-off confirming the changed business contract and consumer impact.
8. Never downgrade P0 severity under operational pressure.
9. Canary/replay before promoting rule v2 to production.
10. Update catalog, audit trail, training, and SLO metrics.

### 14.6. Incident F — Zero Findings Reported Despite Missing Verdicts

**Symptom:** Job crashes right after ingestion, findings table is empty, and the dashboard shows `PASS_FULL`.

1. Derive expected assignments from manifest and catalog, never from output tables.
2. If `dq_rule_results` is empty, **112 expected rows are NOT_EVALUATED** for that run.
3. `COUNT(FAIL)=0` means zero observed FAILs, not proof that all rules passed.
4. Switch state to `HOLD_RULE_EXECUTION`.
5. Inspect offsets, retries, chunk checkpoints, and persistent output sinks.
6. Ensure verdict ledger and finding materialization share a transaction/outbox boundary.
7. Execute an idempotent re-run or rebuild from the immutable snapshot.
8. Verify source IDs/revisions and exact event×rule key sets.
9. Confirm aggregate numerators/denominators derive strictly from full persisted results.
10. Finalize reporting only after full output readback and audit checks complete.

---

## 15. Golden Tests, Property Tests, and Mutation Tests

### 15.1. Golden Test Checklist

| Test | Meaning | Expected |
| --- | --- | --- |
| G01 | S1 logical source count. | **16**. |
| G02 | S2 logical source count. | **16**, identical business IDs. |
| G03 | W1/W2, A/B source population. | **4 records per scope/run**. |
| G04 | SETTLED/CANCELLED per run. | **12/4**. |
| G05 | Required seven rules. | **7 IDs, six dimensions**. |
| G06 | Verdicts per run. | **112**. |
| G07 | R1 verdict conservation. | **63 PASS+19 FAIL+30 N/A=112**. |
| G08 | R2 verdict conservation. | **82 PASS+2 FAIL+28 N/A=112**. |
| G09 | R1 eligible. | **82**. |
| G10 | R2 eligible. | **84**. |
| G11 | R1 hard/soft. | **11 hard/8 soft**. |
| G12 | R2 hard/soft. | **0 hard/2 soft**. |
| G13 | R1 distinct affected settled. | **12**. |
| G14 | R2 distinct affected settled. | **2**. |
| G15 | R2 clean settled. | **10**. |
| G16 | R1 expected source deliveries. | **16**. |
| G17 | R1 physical raw. | **17**. |
| G18 | R1 expected received. | **15/16**. |
| G19 | R1 exact missing. | **E12**. |
| G20 | R1 unexpected. | **E99**. |
| G21 | R1 physical duplicate. | **E05 retry**. |
| G22 | R2 raw coverage. | **16/16**, no extra/retry. |
| G23 | R1 source sum. | **11.55M normalized VND**. |
| G24 | R2 source sum. | **13.6M normalized VND**. |
| G25 | Independent ledger per run. | **13.6M VND**. |
| G26 | R1 amount/ledger delta. | **-2.05M VND**. |
| G27 | Corrected source revisions. | **9 IDs**. |
| G28 | Required customer missing. | **R1 E02/E10**, R2 none. |
| G29 | R1 missing customer FK. | **2 N/A** outside CANCELLED. |
| G30 | R1 invalid amount. | **E03/E14**. |
| G31 | R1 invalid currency. | **E06/E15**. |
| G32 | R1 ledger mismatch. | **E03/E07/E14**. |
| G33 | R1 FK orphan. | **E09/E13**. |
| G34 | R1 duplicate business key groups. | **3 groups / 6 failing records**. |
| G35 | R1 late SETTLED. | **E06/E11**. |
| G36 | R2 late SETTLED. | **E06/E11** (not deleted). |
| G37 | E08 CANCELLED +30 min. | `RECEIVED_ON_TIME=N/A`. |
| G38 | E14 +10 min. | `RECEIVED_ON_TIME=PASS`. |
| G39 | R1 W1/A scope. | PASS 15/FAIL 5/N/A 8/HARD 3. |
| G40 | R1 W1/B scope. | PASS 16/FAIL 5/N/A 7/HARD 2. |
| G41 | R1 W2/A scope. | PASS 17/FAIL 3/N/A 8/HARD 2. |
| G42 | R1 W2/B scope. | PASS 15/FAIL 6/N/A 7/HARD 4. |
| G43 | R2 W1/A scope. | PASS 21/FAIL 0/N/A 7. |
| G44 | R2 W1/B scope. | PASS 20/FAIL 1/N/A 7. |
| G45 | R2 W2/A scope. | PASS 20/FAIL 1/N/A 7. |
| G46 | R2 W2/B scope. | PASS 21/FAIL 0/N/A 7. |
| G47 | R1→R2 transitions. | **17 resolved/2 remaining/0 new**. |
| G48 | R2 source revisions. | E02/E03/E06/E07/E09/E10/E13/E14/E15. |
| G49 | R1 sample rows. | **8 events**, linked 14 of full 19 findings. |
| G50 | R2 sample rows. | **2 events**, linked 2 of full 2 findings. |
| G51 | R1 pipeline state. | **HOLD_RECONCILIATION**. |
| G52 | R1 quality state. | **BLOCK_PUBLISH**. |
| G53 | R2 pipeline state. | **RECONCILED**. |
| G54 | R2 quality state. | **HOLD_SOFT_REVIEW**. |
| G55 | Missing ledger authority. | Eligible `LEDGER_MATCH=UNKNOWN`. |
| G56 | Missing master authority. | Eligible `CUSTOMER_FK=UNKNOWN`. |
| G57 | Missing rule row. | Detected by `dq_rule_execution_gaps`. |
| G58 | Wrong source manifest ID. | Exact set diff catches even when counts match. |
| G59 | Retry repeated after crash. | Zero duplicate business effects. |
| G60 | Consumer held R1 output. | Versioned correction/retraction and ACK required. |

G01–G54 are directly verified by the fixture, SQL, Java, and expected tables. G55–G60 are **test/fault-injection scenarios** requiring execution in an appropriate integration harness; never claim production timeouts, DB crashes, or consumer deliveries have already been tested unless executed there.

### 15.2. Invariants Verified by Property Tests

- For every run, **expected source keys = authoritative snapshot source keys**; raw delivery set equality is checked separately.
- Every expected source event must hold **exactly one verdict per required rule ID/version**; checking a total of 7 rows is insufficient.
- `PASS + FAIL + UNKNOWN + N/A = expected verdict units` when execution is complete.
- `PASS + FAIL + UNKNOWN = eligible`; N/A must never be counted as PASS.
- `affected_event_count ≤ distinct eligible events` and **does not** equal fail findings under multi-rule failures.
- Every finding must trace back to a **FAIL** verdict under the matching run/key/rule/version.
- `hard_findings + soft_findings = fail_findings` when catalog severities are fully verified.
- Editing a business key must re-evaluate **every member of the affected duplicate group**.
- Unresolved UNKNOWN evidence or missing expected verdicts cannot yield `PASS_FULL`.
- Multiple source revisions across snapshots do not multiply logical business IDs within a single run.
- When merging counters, source partitions must be **disjoint** over logical event identity.
- Historical timeliness breaches never convert to PASS when backfilled late.
- Source updates/retractions must track net old/new verdict deltas rather than simply adding new PASS counts.

### 15.3. Mutations That Must Be Caught

1. Omitting `IS NULL` check on currency ⇒ misses NULL values.
2. Evaluating FK when customer ID is missing ⇒ emits false `PARENT_NOT_FOUND` instead of N/A.
3. Treating missing ledger truth as amount MATCH ⇒ hides UNKNOWN.
4. Joining latest customer master instead of event-time snapshot ⇒ breaks temporal FK semantics.
5. Omitting tenant from FK join ⇒ risks cross-tenant false PASS.
6. Dropping run/window/tenant from business-key namespace ⇒ produces false duplicates.
7. Failing only the second member of a duplicate group ⇒ counts 3 instead of 6.
8. Measuring source completeness via `COUNT(DISTINCT raw IDs)` ⇒ lets E99 mask missing E12.
9. Treating physical retry E05 as a second source event ⇒ inflates source count.
10. Reporting finding count as affected event count ⇒ prints 19 instead of 12 in R1.
11. Using `COUNT(*)` after a fanning-out master join ⇒ multiplies verdicts.
12. Replacing `received_at > deadline` with `>=` ⇒ falsely fails boundary E14.
13. Evaluating CANCELLED E08 as SETTLED ⇒ breaks N/A scope.
14. Turning R1 FK N/A into PASS ⇒ corrupts denominators and inflates dashboards.
15. Persisting only top-2 samples while discarding full findings ⇒ loses 5 R1 findings.
16. Mutating R1 E03 verdict to PASS when R2 fixes it ⇒ destroys audit history.
17. Relaxing SLA 10→15 while keeping `DQ-v1` ⇒ breaks historical trend reproducibility.
18. Downgrading uniqueness severity without owner approval ⇒ bypasses gate.
19. Seeing 112 R1 rule verdicts and declaring raw deliveries complete ⇒ conflates axes.
20. Failing to fence source revisions during replay ⇒ allows S1 to overwrite S2.
21. Computing `AVG(scope PASS%)` as overall rate across unequal denominators ⇒ skews weighted rate.
22. Treating R2's 0 amount delta as proof that timeliness errors are gone.
23. Putting arbitrary event/customer IDs into public monitoring labels ⇒ PII/cardinality hazard.
24. Evicting window state before the late-correction cutoff ⇒ breaks re-evaluation.
25. Mutating shared Maps inside `parallelStream` without synchronization ⇒ drops counts.
26. Skipping exact manifest ID diff when a partition isn't finalized.
27. Using `ON CONFLICT DO NOTHING` on identical key with different payload ⇒ masks conflicts.
28. Failing to trigger consumer correction ACKs after defective data was published.

---

## 16. Role-Based Practice Exercises for Data Quality Engineers

Execute exercises on the lesson's `TEMP` tables only; never alter production. When testing mutations to records, use a **scratch CTE/copy or new run**, then restore S1/S2 before checking against golden numbers. Never write a query that reads expected IDs from the target table and calls it source-manifest validation.

### 16.1. Requirements Analysis and Rule Design

1. **Business grain:** State the composite keys identifying a logical event and an event×rule verdict; explain why standalone `event_id` is rarely globally unique in production.
2. **Rule contract:** Write the complete owner, scope, applicability, authority, predicate, reason, and severity for `CUSTOMER_REQUIRED`.
3. **Six dimensions:** Map all seven rule IDs in this lesson onto the six quality dimensions.
4. **Duplicate vs retry:** Why does E05/E07 sharing a business key differ fundamentally from two physical deliveries of E05?
5. **Accuracy:** Does a positive amount prove ledger agreement? Cite a counterexample event.
6. **Consistency:** Why must customer-master lookups filter by both tenant and event-time validity?
7. **Validity:** `currency='EUR'` fails in S1 under this fixture, but is EUR inherently invalid in every system?
8. **Timeliness:** Why must an event arriving at exactly +10 minutes PASS?
9. **Hard vs soft:** Why must production severities never be lowered merely to reduce `BLOCK` alerts?
10. **Null semantics:** Contrast a missing customer ID, an unfinalized master, and a CANCELLED source order.
11. **UNKNOWN:** When ledger authority is not finalized, what verdicts remain valid?
12. **NOT_EVALUATED:** If a rule silently emits zero verdict rows, how can you detect that it should have executed?

### 16.2. Profiling and Source Verification

13. **Source partition:** Count events grouped by `(run_id, window_id, tenant_id)`.
14. **Status scope:** How many SETTLED and CANCELLED events exist per run?
15. **Currency distribution:** List distinct currency values in R1 and R2.
16. **Amount bounds:** Find R1 records where `amount_vnd <= 0`.
17. **Ledger comparison:** List R1 amount mismatches alongside per-record deltas.
18. **Customer missing:** Count R1 SETTLED orders with NULL/blank customer IDs.
19. **FK authority:** List R1 orphan parent IDs and explain master version/effective time semantics.
20. **Duplicate groups:** Query business-key groups containing more than one SETTLED member.
21. **SLA late:** Identify SETTLED records received past 10 minutes, distinguishing delay from SLA breach.
22. **CANCELLED boundary:** Why doesn't E08 arriving at +30 minutes produce a timeliness FAIL?
23. **Source manifest:** Diff `dq_source_orders` against the manifest; what output is expected?
24. **Manifest duplicates:** Write a query checking for duplicate expected IDs inside the manifest array.
25. **Raw missing:** Locate the exact expected ID missing from R1 raw deliveries.
26. **Raw unexpected:** Identify the delivery ID outside R1's source manifest.
27. **Delivery duplicate:** Find physical retry keys and separate them from business-key duplicates.
28. **Count equality trap:** R1 has 16 distinct delivered IDs; why is expected coverage only 15/16?

### 16.3. Rule Evaluation in SQL and Java

29. **Applicability:** Why do four CANCELLED events create 28 N/As in each run?
30. **FK N/A:** Why does R1 carry two extra N/As compared to R2?
31. **R1 totals:** Verify 112 verdicts split into 63 PASS, 19 FAIL, 30 N/A.
32. **R2 totals:** Verify 112 verdicts split into 82 PASS, 2 FAIL, 28 N/A.
33. **Eligible:** Derive R1 and R2 denominators from persisted outcomes.
34. **Rate:** Compute verified PASS share for R1 and R2, stating comparison caveats.
35. **Distinct affected:** Why do R1's 19 findings impact only 12 logical events?
36. **Clean records:** How many SETTLED records in R2 have zero FAIL/UNKNOWN outcomes?
37. **Rule-level:** How many FAILs and duplicate groups does `BUSINESS_KEY_UNIQUE` record in R1?
38. **Scope-level:** Report PASS/FAIL/N/A/hard counts for R1 W1/A and W2/B.
39. **Multi-rule:** List every rule finding triggered by R1 E03.
40. **Time boundary:** Verify E14 at +10 minutes PASSes in both SQL and Java.
41. **Reference failure:** Describe how an unfinalized master shifts an FK verdict from PASS to UNKNOWN.
42. **Accuracy failure:** If ledger truth is NULL, may the engine return PASS or FAIL?
43. **Coverage:** Use expected event×rule sets to catch a dropped verdict row.
44. **Java parity:** Which totals and rule/scope breakdowns does `IntegratedQualityRulesWorkshop` assert?
45. **Memory:** Does replacing `groupingBy(toList())` with counters solve exact uniqueness across 100M events?
46. **Parallel:** If E01 and E03 land on separate workers, what prevents uniqueness from falsely reporting PASS?

### 16.4. Remediation, Operations, and Critical Review

47. **Corrections:** List the nine source IDs receiving updated revisions in R2.
48. **Finding transitions:** How many RESOLVED/STILL_FAILING/NEW transitions occur from R1 to R2?
49. **SLA history:** Why do E06/E11 continue failing timeliness in R2?
50. **Run state:** Contrast R1's `HOLD_RECONCILIATION` with R1's `BLOCK_PUBLISH`.
51. **R2 gate:** Why is R2 `RECONCILED` while still held at `HOLD_SOFT_REVIEW`?
52. **Partial approval:** Should engineers unilaterally mark R2 `PASS_WITH_WARNINGS`? Who holds decision authority?
53. **Investigation sample:** Within R1 W1/A, which events enter the top-2 sample?
54. **Sample bias:** Why can't the 8 sampled R1 events estimate the population failure rate?
55. **Incident handling:** How do remediation steps differ for missing E12, unexpected E99, and retried E05?
56. **Retry:** Given identical action IDs with differing payloads, is `ON CONFLICT DO NOTHING` safe?
57. **Policy change:** If the SLA loosens from 10→15 minutes, how should R1/R2 trends be compared fairly?
58. **Security:** Why must `source_record_ref`/PII never be attached to public metric tags?
59. **Monitoring:** Design a minimal dashboard covering coverage, rules, findings, quarantine, soft SLAs, and consumer ACKs.
60. **Capstone:** Architect a DQ framework for a hybrid streaming+batch orders platform at 50M events/day incorporating exact source manifests, authoritative ledger/master snapshots, versioned rule catalogs, SQL/Java parity, idempotent retries, bounded state, late corrections, quality gates, rollback, and incident runbooks.

---

## 17. Answer Key and Verification Results

### 17.1. Event and Dimension Defect Matrix

**S1/R1** spans six dimensions, seven rules, and **19 FAIL observations**:

| Rule | R1 FAIL Event IDs | FAIL Count |
| --- | --- | ---: |
| CUSTOMER_REQUIRED | E02, E10 | **2** |
| AMOUNT_POSITIVE | E03, E14 | **2** |
| CURRENCY_ALLOWED | E06, E15 | **2** |
| LEDGER_MATCH | E03, E07, E14 | **3** |
| CUSTOMER_FK | E09, E13 | **2** |
| BUSINESS_KEY_UNIQUE | E01, E03, E05, E07, E13, E15 | **6** |
| RECEIVED_ON_TIME | E06, E11 | **2** |
| **Total** | | **19** |

R1 produces **11 hard** findings (first five rules), **8 soft** findings (6 uniqueness + 2 timeliness), **12 distinct affected SETTLED**, and **0 clean SETTLED**. R2 retains only **E06/E11 timeliness FAIL** ⇒ 2 soft, 0 hard, **10/12 clean SETTLED**. Always separate clean-record share from rule-observation PASS share.

### 17.2. Sources and Deliveries

| Metric | R1 | R2 |
| --- | ---: | ---: |
| Source snapshot logical IDs | 16 | 16 |
| Expected manifest IDs | 16 | 16 |
| Physical deliveries | **17** | **16** |
| Distinct delivered IDs | **16** | **16** |
| Received exact expected IDs | **15** | **16** |
| Missing expected | **E12** | None |
| Unexpected | **E99** | None |
| Duplicate physical deliveries | **E05** | None |
| Source normalized amount | **11,550,000 VND** | **13,600,000 VND** |
| Independent ledger total | **13,600,000 VND** | **13,600,000 VND** |

R1's source/manifest exact ID set has all 16 records in the authoritative snapshot, yet raw deliveries are incomplete; **rule coverage over S1 does not certify target ingestion coverage**. R2 receives the exact source set while keeping original SLA findings intact.

### 17.3. Golden Outcomes by Rule and Scope

**By rule**, R1 PASS/FAIL/N/A:

~~~text
CUSTOMER_REQUIRED       10 / 2 / 4
AMOUNT_POSITIVE         10 / 2 / 4
CURRENCY_ALLOWED        10 / 2 / 4
LEDGER_MATCH             9 / 3 / 4
CUSTOMER_FK              8 / 2 / 6
BUSINESS_KEY_UNIQUE      6 / 6 / 4
RECEIVED_ON_TIME        10 / 2 / 4
TOTAL                   63 /19 /30
~~~

R2 yields **12/0/4** across the first six rules and **10/2/4** for RECEIVED_ON_TIME; total **82 PASS / 2 FAIL / 28 N/A**.

**By scope:**

| Scope | R1 PASS/FAIL/N/A/HARD | R2 PASS/FAIL/N/A/HARD |
| --- | --- | --- |
| W1/A | **15/5/8/3** | **21/0/7/0** |
| W1/B | **16/5/7/2** | **20/1/7/0** |
| W2/A | **17/3/8/2** | **20/1/7/0** |
| W2/B | **15/6/7/4** | **21/0/7/0** |

Each scope evaluates 4 events × 7 = 28 outcomes. R1 eligible = 82, PASS share **63/82 = 76.83%**. R2 eligible = 84, PASS share **82/84 = 97.62%**. Two FK N/As from missing customer IDs shifted to PASS after correction, expanding the denominator. Never compare percentages directly while ignoring applicability.

### 17.4. Corrections, Clean Records, and Remaining Root Causes

- **Nine corrected source IDs:** E02, E03, E06, E07, E09, E10, E13, E14, E15.
- **17 RESOLVED finding keys**, **2 STILL_FAILING** (E06/E11 timeliness), **0 NEW**.
- **Clean SETTLED R2:** E01, E02, E03, E05, E07, E09, E10, E13, E14, E15.
- **Source amount corrected:** R1 diverges from ledger by **-2,050,000 VND**, R2 delta 0; never rely on `SUM` alone to prove accuracy or overall quality.
- **Timeliness:** E06 delays 18 minutes, exceeding SLA by **8 minutes**; E11 delays 24 minutes, exceeding by **14 minutes**. E14 arrives at exactly 10 minutes (**PASS**); E08 CANCELLED arrives at +30 minutes yet remains **N/A under fixture policy**.
- **R1 release:** `HOLD_RECONCILIATION` independently paired with `BLOCK_PUBLISH` due to 11 hard findings.
- **R2 release:** `RECONCILED` yet `HOLD_SOFT_REVIEW`; eligible for `PASS_WITH_WARNINGS` only if business/consumer owners sign off by version while keeping historical findings intact.

### 17.5. Architectural Answers Without a Single Fixed Number

- **Missing truth:** UNKNOWN/HOLD; never auto-mark verified PASS or FAIL.
- **Unexecuted rule:** NOT_EVALUATED/HOLD_RULE_EXECUTION; never mistake 0 findings for PASS.
- **Independent manifest:** certify exact IDs, finality, source snapshots, and offsets; never derive expected counts from the target.
- **Uniqueness:** global key state, external index/sort/partitioning; per-tenant counters alone fail.
- **Consumer correction:** versioned release/retraction, exclusion manifest on partial releases, ACK, and audit.
- **Policy v2:** bridge over frozen source snapshots to separate rule-change effects from source-correction effects.
- **Security:** opaque refs and scoped ACLs; never embed PII in logs or metric labels.
- **Memory:** high-cardinality source identities and business keys require externalized/spilling state; replacing `groupingBy(toList())` solves only half the problem.
- **Production readiness:** full source/rule/result parity, verified authorities, incident ownership, idempotent recovery, and consumer signoff.

---

## 18. Capstone: Taking a Ruleset from Concept to Operations

### 18.1. Solution Handoff Memo Template

Draft a concise handoff memo from the fixture structured as follows:

~~~text
DATA_QUALITY / RULESET_HANDOFF
BUSINESS_SCOPE=orders/SETTLED, W1/W2, tenants A/B
SOURCE_GRANULARITY=run/window/tenant/event_id
RULE_POLICY=DQ-v1
RULE_COUNT=7
DIMENSIONS=6
REFERENCE_SNAPSHOT=CUSTOMER-v1
RUN_R1_SNAPSHOT=S1
RUN_R2_SNAPSHOT=S2
R1_SOURCE_EXPECTED=16
R1_DELIVERY_EXPECTED_RECEIVED=15
R1_MISSING=E12
R1_UNEXPECTED=E99
R1_RETRY=E05
R1_RULE_OUTCOMES=112
R1_PASS_FAIL_UNKNOWN_NA=63/19/0/30
R1_HARD_SOFT=11/8
R1_EXECUTION=HOLD_RECONCILIATION
R1_QUALITY=BLOCK_PUBLISH
R2_DELIVERY_EXPECTED_RECEIVED=16
R2_RULE_OUTCOMES=112
R2_PASS_FAIL_UNKNOWN_NA=82/2/0/28
R2_HARD_SOFT=0/2
SOURCE_CORRECTION_IDS=9
FINDING_TRANSITIONS=17_RESOLVED,2_STILL_FAILING,0_NEW
R2_EXECUTION=RECONCILED
R2_QUALITY=HOLD_SOFT_REVIEW
HISTORICAL_SLA_BREACHES=E06,E11
PUBLISH_APPROVAL=PENDING_CONSUMER_OWNER
CONSUMER_ACK=PENDING
~~~

This is a **reporting template**, not a release certification or performance benchmark. Production requires manifest/offset attestation, run checksums, audit actors, policy approvals, and downstream consumer readbacks.

### 18.2. Submission Evaluation Rubric

| Criterion | Suggested Weight | Expected Evidence |
| --- | ---: | --- |
| Six-dimension rules and applicability | **20%** | Crisp business contracts, hard/soft, N/A/UNKNOWN. |
| Source coverage and profiling | **15%** | Independent manifest, exact IDs, duplicate/extra/late. |
| SQL correctness and findings | **20%** | Per-rule, per-scope, event identity, full ledger. |
| Java 17 oracle | **15%** | Assertions, exact keys, source corrections, reason parity. |
| Quality gate and remediation | **15%** | Two-axis decisions, quarantine/approval, SLA history. |
| Monitoring, audit, performance, security | **15%** | SLOs, memory/state budgets, PII protection, consumer ACK. |
| **Total** | **100%** | Never allow a high total score to waive a failed hard gate. |

A submission is **technically complete** when accompanied by full golden counters and end-to-end source–rule–consumer verification evidence; **do not** infer production readiness or formal academic QA sign-off from fixture runs alone.

## Key Takeaways

**A complete DATA_QUALITY ruleset must cover all six dimensions, yet it is never merely seven `if` checks.** Establish **grain, scope, source of truth, rule version, applicability, severity, reason, and denominator** before calculating metrics; verify manifests and expected event IDs **independently** of raw deliveries; persist complete **event–rule verdicts and findings** before computing aggregates. When data is corrected, **create a new snapshot/run**, diff exact finding keys, and preserve original SLAs and audit history. Whenever source data, references, or rule results are missing, **HOLD** rather than fabricating PASS. Finally, **completing pipeline reconciliation does not automatically qualify data for release**; publication demands hard quality gates, policy approval, protected evidence, and consumer acknowledgement.

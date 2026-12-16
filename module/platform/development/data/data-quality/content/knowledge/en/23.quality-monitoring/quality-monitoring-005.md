# Distinguishing Passing Data Quality from Unexecuted Checks

## Learning Objectives

In the **Quality Monitoring** chapter of the **DATA_QUALITY** module, an empty cell in a dashboard's “error count” column does not necessarily mean data is healthy. A rule might never have been scheduled, a job may have failed to run, a checker may have run and crashed, a reference source may be incomplete, or the data may genuinely have been checked and passed. If all of these states render as **0**, the reported pass rate can climb artificially at the exact moment quality control is degrading.

DATA_QUALITY governs **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through data profiling, rules/metrics, anomaly detection, handling failing records, and pipeline monitoring in **SQL/Java**. This lesson focuses on a prerequisite before any evaluation: **there must be proof that a check ran successfully against the right data, the right rule version, and the right time window before calling data PASS**.

After this lesson, learners will be able to:

1. Distinguish **checked and passing data** from **unexecuted checks**, execution errors, pending sources, inapplicable checks, or expired evidence.
2. Define an inventory of **mandatory checks that must execute**, independently of existing result tables.
3. Design the lifecycle **SCHEDULED → RUNNING → PASS/FAIL/UNKNOWN/ERROR**, alongside evidenced NOT_RUN and NOT_APPLICABLE.
4. Build metrics for **execution coverage, decisive outcome coverage, strict quality pass, verified-only pass, check freshness, and unknown/backlog**, with explicit numerators and denominators.
5. Reproduce the fixture **6 data scopes × 3 checks = 18 expected slots**: **13 PASS, 1 FAIL, 1 NOT_RUN, 1 ERROR, 1 UNKNOWN, 1 NOT_APPLICABLE**.
6. Use PostgreSQL to construct **rule inventories, execution evidence, normalized outcomes, and release gates**, catch missing attempts, and prove an old PASS cannot substitute for the current run.
7. Use Java 17 to declare **an independent oracle, slot evaluation, assertions, ratios, and release decisions**.
8. Separate **data-quality regression** alerts from **monitoring/observability outage** alerts; build runbooks, retry rules, owners, and response deadlines.
9. Avoid releasing unchecked data merely because error count equals 0, result tables are empty, or dashboards look green.

> **Core Principle:** **No evidence of a passing check ≠ evidence of passing data.** When a mandatory check did not run, the right verdict is **NOT_RUN**, not PASS.

## 1. Data Status and Check Execution Status Are Two Separate Axes

### 1.1. Four Questions That Must Be Answered Separately

For each dataset and rule, ask in order:

1. **Is the check mandatory/applicable?** Based on the rule inventory and scope contract.
2. **Did the check execute on the current snapshot and rule version?** Based on execution evidence.
3. **Did execution succeed technically with sufficient reference data?** Separate ERROR and UNKNOWN.
4. **If a valid evaluation outcome exists, does the data pass or fail?** Only now conclude PASS or FAIL.

A system may run smoothly at the infrastructure level yet lack **a single test attempt** for the latest data. Conversely, multiple attempts returning **FAIL** indicate monitoring is healthy and catching genuine defects.

### 1.2. Standard Status Vocabulary

| Status | Meaning | Minimum Evidence | Can Data Be Considered Passing? |
|---|---|---|---|
| **PASS** | Rule ran and data meets threshold | Successful attempt, metric/denominator, source snapshot, rule version | **Yes, only for the checked rule and scope** |
| **FAIL** | Rule ran and data violates threshold | Metric, threshold, affected IDs or diagnostics | **No** |
| **NOT_RUN** | Required check has **no execution evidence** for a sealed run | Expected slot exists in inventory; current attempt absent | **No** |
| **RUNNING / PENDING** | Check is scheduled or running; not yet decided | Scheduler state, start time, deadline, owner | **Not yet** |
| **ERROR** | Attempt ran yet checker/job failed without trustworthy verdict | Job failure, exception, execution ID | **No** |
| **UNKNOWN** | Checker ran, yet dependencies/source finality are insufficient to conclude PASS/FAIL | Missing reference/watermark, as-of, next retry | **No** |
| **NOT_APPLICABLE** | Rule does not apply to scope under an approved contract | Applicability rule, source attributes, contract version | **Acceptable not to run this rule; do not count as PASS** |
| **STALE_EVIDENCE** | Prior PASS/FAIL exists yet mismatches run, snapshot, version, or validity window | Old run/snapshot, rule version, `evaluated_at` | **No** |
| **SKIPPED_DEPENDENCY** | Did not run due to upstream dependency, though rule remains mandatory | Dependency status, reason, ETA, owner | **No** |

**Never share one generic `SKIPPED` label** across `NOT_APPLICABLE` and `SKIPPED_DEPENDENCY`. The former can be valid; the latter is missing governance requiring action.

### 1.3. State Model and Transitions

~~~mermaid
flowchart TD
    A["Expected check slot from inventory"] --> B{"Applies to scope?"}
    B -->|No, per contract| NA["NOT_APPLICABLE"]
    B -->|Yes| C["SCHEDULED"]
    C --> D{"Attempt exists for current run?"}
    D -->|No, run not finalized| P["PENDING / SCHEDULED"]
    D -->|No, run finalized| NR["NOT_RUN"]
    D -->|Yes| E["RUNNING / EXECUTED"]
    E --> F{"Checker error?"}
    F -->|Yes| ER["ERROR"]
    F -->|No| G{"Source and evidence sufficient?"}
    G -->|No| U["UNKNOWN"]
    G -->|Yes| H{"Metric meets threshold?"}
    H -->|Yes| PS["PASS"]
    H -->|No| FL["FAIL"]
~~~

This diagram describes the logical decision flow; a **PASS record from yesterday's run** must never be attached to today's slot. When evidence carries the wrong source or version, route to **`STALE_EVIDENCE`** or **`INVALID_EVIDENCE`**, never reflexively calling it PASS.

### 1.4. Missing Check Records Differ from Zero Violations

Two distinct situations:

~~~text
CASE A — Evidenced PASS:
check_id=ORDER_UNIQUENESS
scope=A
run_id=MON-20261120
checked_rows=4
violations=0
outcome=PASS
source_snapshot=SRC-A-v1
rule_version=v1

CASE B — NOT_RUN:
check_id=COUPON_VALIDITY
scope=B
run_id=MON-20261120
expected=true
execution_record=ABSENT

Wrong dashboard:
CASE A violations=0
CASE B violations=0  <-- auto-filled 0 when no measurement exists

Correct dashboard:
CASE A result=PASS, violations=0
CASE B result=NOT_RUN, violations=N/A
~~~

**0 violations** is meaningful only when a valid record set was actually checked. An unexecuted check **has no trustworthy metric numerator/denominator**, so never replace NULL/unknown with 0 to calculate pass rates.

### 1.5. Complete Raw Records May Still Be Unchecked

Suppose the raw table holds four orders and every `coupon_code` is `SAVE10`; you **still cannot conclude `COUPON_VALIDITY` PASSed** without a valid attempt against a finalized coupon registry.

Data profiling may show **4/4 non-empty `coupon_code` strings**, yet that only proves **presence/type**; it cannot substitute for verifying **whether each coupon code existed and was active at event time**.

Therefore separate:
- **Data observation:** source rows arrived.
- **Check execution:** checking algorithm executed.
- **Check validity:** source, rule version, and timing are trustworthy.
- **Quality verdict:** PASS/FAIL per metric and threshold.

## 2. Rule Inventory Is the Denominator of Check Monitoring

### 2.1. Why Reading Only the Result Table Turns Dashboards False-Green

A query like:

~~~sql
-- WRONG if used to measure executed check coverage:
SELECT
    count(*) FILTER (WHERE status = 'PASS') AS passed,
    count(*) AS total_results
FROM dq_check_attempts;
~~~

reading only existing attempts **cannot see which checks are missing**. If the scheduler skips an entire job, the table holds **0 rows**, denominator hits 0, or dashboards default to “zero failures”—neither proves data is good.

**Generate expected slots from `rule inventory × scope/window`**, then **LEFT JOIN** current execution records to surface gaps.

### 2.2. Expected Slot Key

In this lesson, every expected check carries identity:

~~~text
expected_slot_key =
  (evaluation_run_id, scope_id, rule_id, rule_version)

Example slot:
  (MON-20261120, B, COUPON_VALIDITY, v1)
~~~

Required fields beyond identity:

- **dataset/product, owner, severity, release_required**.
- **Scope:** tenant, partition, date, or event-time window.
- **Source snapshot/version:** ensures the right dataset version is evaluated.
- **Applicability condition:** e.g., coupon-enabled or not.
- **Schedule / cutoff / SLA / deadline:** separates PENDING from NOT_RUN.
- **Dependency maturity:** reference FINAL or PROVISIONAL.
- **Expected denominator/grain:** e.g., 4 order IDs/scope.
- **Outcome policy:** PASS/FAIL/UNKNOWN/ERROR and release rules.

**`run_id` is not `event_id` or `row_id`.** It identifies one quality evaluation pass; identical business data may be re-evaluated under a new `rule_version` without rewriting historical records.

### 2.3. Conditional Rules

A rule like **`COUPON_VALIDITY`** only needs to run for scopes using coupons. If the source contract confirms scope F has **coupons disabled**, the expected slot stays in inventory with verdict **`NOT_APPLICABLE`** and reason **`COUPON_DISABLED_BY_CONTRACT`**.

Never let jobs mark `NOT_APPLICABLE` simply because **no coupon data was observed**. If coupons were supposed to exist yet the source dropped `coupon_code`, marking `NOT_APPLICABLE` **hides a completeness defect**.

### 2.4. Execution Denominators Differ from Data-Quality Denominators

| Question | Numerator | Denominator |
|---|---|---|
| How many checks must run? | Expected applicable slots | All expected slots post-applicability |
| How many checks had an attempt? | Applicable slots with current-run attempt | Expected applicable slots |
| How many checks reached PASS/FAIL? | Applicable slots with valid PASS or FAIL | Expected applicable slots |
| How many checks proved PASS? | PASS slots matching snapshot/version | Expected applicable slots |
| Among decided checks, how many PASSed? | PASS slots | PASS + FAIL slots |
| How many data records satisfy rules? | Rule-compliant records | Eligible checked records with maturity |

Different denominators require **distinct metric names**; never swap them or present `PASS/(PASS+FAIL)` as the percentage of all checks passing while NOT_RUN/ERROR/UNKNOWN remain.

## 3. Monitoring Contracts and Evidence Sources

### 3.1. Three Rules Across Six Scopes

The fixture uses **6 scopes A–F**. Each scope has **4 orders**, giving **24 raw order rows**. Three rules:

| `rule_id` | Grain | Condition & Pass Criterion |
|---|---|---|
| **`FIELD_COMPLETENESS`** | Order/scope | `customer_id` present; **`numerator/denominator = 4/4`** to PASS |
| **`ORDER_UNIQUENESS`** | `order_id` within scope | 4 distinct IDs across 4 source rows, zero duplicates |
| **`COUPON_VALIDITY`** | `coupon_code`/order | Applies only when **`coupon_enabled=true`** and reference FINAL; accepted codes must be **4/4** |

Products permitting non-zero defect tolerances declare thresholds explicitly in contracts. This lesson requires **100% across all three rules** for clarity.

**`FIELD_COMPLETENESS`** tests completeness. **`ORDER_UNIQUENESS`** tests uniqueness. **`COUPON_VALIDITY`** tests validity and consistency against reference codes. Accuracy, timeliness, and other dimensions require their own rules/slots—never claim “DATA_QUALITY passed all six dimensions” solely because these three fixture rules PASSed.

### 3.2. Scope Configuration

| Scope | Expected Orders | `coupon_enabled` | Coupon Reference FINAL? | Characteristic |
|---|---:|---|---|---|
| **A** | 4 | true | true | All checks ran and PASSed |
| **B** | 4 | true | true | `COUPON_VALIDITY` has **no current attempt** |
| **C** | 4 | true | true | One order lacks `customer_id` |
| **D** | 4 | true | true | Coupon checker attempted yet **crashed** |
| **E** | 4 | true | **false** | Coupon checker ran, reference insufficient |
| **F** | 4 | **false** | N/A | Coupon rule not applicable per contract |

Order data is finalized across every scope in the fixture. Only **E's coupon reference is not FINAL**, not all of scope E “lacking data”.

### 3.3. Execution Evidence Must Bind to the Right Source Version

Every valid attempt carries at least:

~~~text
evaluation_run_id
scope_id / dataset_id / rule_id / rule_version
source_snapshot_id / reference_snapshot_id
attempt_id / scheduler_job_id
started_at / finished_at / evaluated_at
attempt_status / error_code / unknown_reason
metric_numerator / metric_denominator / threshold
source_final / reference_final / cutoff
affected_id_pointer / evidence_checksum
owner / trace_id
~~~

A prior PASS from **`SRC-B-old`** cannot stand in for **`SRC-B-v1`** even when scope and `rule_id` match. A PASS on the right data under an outdated **`rule_version`** also fails to prove compliance with the new standard.

### 3.4. Variants of “Not Run”

- **`SCHEDULED_NOT_DUE`:** scheduled, not yet due.
- **`RUNNING`:** attempt executing; cannot conclude data status yet.
- **`NOT_RUN_AFTER_DEADLINE`:** run finalized with no attempt.
- **`SKIPPED_DEPENDENCY`:** scheduler intentionally skipped due to upstream; remains unverified.
- **`ERROR`:** checker actually started yet failed to finish.
- **`STALE_EVIDENCE`:** only wrong snapshot/version/run evidence exists.
- **`NOT_APPLICABLE`:** approved contract condition proves rule does not apply.

The label **`NOT_RUN`** in the fixture applies because **run `MON-20261120` is finalized** with no attempt. While a run is still open, **`PENDING`/`RUNNING`** with a deadline is more accurate. Do not penalize an unscheduled future check as a missing check.

## 4. Fixture of 18 Expected Check Slots: Predefined Oracle

### 4.1. Slot-Level Outcome Matrix

Each cell represents **one expected check at its scope**. This table is the **test oracle**, locked before writing SQL/Java.

| Scope | `FIELD_COMPLETENESS` | `ORDER_UNIQUENESS` | `COUPON_VALIDITY` | Scope Release |
|---|---|---|---|---|
| **A** | PASS (4/4) | PASS (4/4) | PASS (4/4) | **`PASS_RELEASE`** |
| **B** | PASS (4/4) | PASS (4/4) | **`NOT_RUN`** | **`BLOCKED_NOT_RUN`** |
| **C** | **`FAIL (3/4)`** | PASS (4/4) | PASS (4/4) | **`BLOCKED_QUALITY_FAIL`** |
| **D** | PASS (4/4) | PASS (4/4) | **`ERROR`** | **`BLOCKED_CHECK_ERROR`** |
| **E** | PASS (4/4) | PASS (4/4) | **`UNKNOWN`** | **`BLOCKED_UNKNOWN_REFERENCE`** |
| **F** | PASS (4/4) | PASS (4/4) | **`NOT_APPLICABLE`** | **`PASS_RELEASE`** |

**A is fully checked and passes all three rules.** F has two applicable rules, both PASS; skipping `COUPON_VALIDITY` obeys the **applicability contract**, not an omitted check.

**B must not be called PASS**, even though raw `coupon_code` looks valid; the current run lacks an attempt. D and E have attempts without proven quality: D's checker crashed, E's reference was unfinalized. C has a genuine **data quality FAIL**, not a checking-system defect.

### 4.2. Count Every Slot Before Computing Ratios

~~~text
Expected scopes                    = 6
Rules per scope                    = 3
Expected slots                     = 6 × 3 = 18
NOT_APPLICABLE                     = 1 (F coupon)
Applicable slots                   = 17

PASS                               = 13
FAIL                               = 1 (C completeness)
NOT_RUN                            = 1 (B coupon)
ERROR                              = 1 (D coupon)
UNKNOWN                            = 1 (E coupon)
NOT_APPLICABLE                     = 1 (F coupon)

Attempt evidence in current run    = 16
Decisive PASS/FAIL outcomes        = 14
Check status sum                   = 13+1+1+1+1+1 = 18
Expected data rows                 = 6 × 4 = 24
Orders with non-null customer_id   = 23
~~~

**`NOT_APPLICABLE` must still be inventoried** in expected slots, then removed from the **applicable** denominator once non-applicability is verified. Never count `NOT_APPLICABLE` as PASS.

### 4.3. Commonly Misinterpreted Ratios

\[
\text{Execution coverage}
=\frac{16}{17}
=\mathbf{94.12\%}
\]

\[
\text{Decisive outcome coverage}
=\frac{13+1}{17}
=\frac{14}{17}
=\mathbf{82.35\%}
\]

\[
\text{Strict quality pass coverage}
=\frac{13}{17}
=\mathbf{76.47\%}
\]

\[
\text{Verified-only pass rate}
=\frac{13}{13+1}
=\mathbf{92.86\%}
\]

\[
\text{Applied data-field completeness (raw profiling)}
=\frac{23}{24}
=\mathbf{95.83\%}
\]

**92.86% does not mean 92.86% of mandatory checks proved passing.** It only states 13 of the 14 checks that **reached a decisive PASS/FAIL verdict** passed. Three remaining applicable checks have not proved quality; true strict coverage is **76.47%**.

Execution coverage **94.12%** also does not mean 94.12% were scored for quality. D attempted and errored; E attempted without sufficient reference. Hence **16 attempted** yields **only 14 decisive**.

PASS over all 18 slots is **13/18 = 72.22%**; you may report it for inventory tracking while explicitly stating **`NOT_APPLICABLE` sits inside the denominator**, unlike strict pass over **17 applicable slots**.

### 4.4. Never Confuse Good Data with a Missing Checker

In scope B:

~~~text
raw orders           4
customer_id complete 4/4
unique order IDs     4/4
coupon_code present  4/4

current run          MON-20261120
required check       COUPON_VALIDITY
current attempt      none
prior-day attempt    PASS (run MON-20261119, old snapshot)

current verdict      NOT_RUN
release              BLOCKED_NOT_RUN
~~~

Even if an ad-hoc query inspects `SAVE10` strings in raw, it **creates no proof that the current run's mandatory job ran**. Replacing a job with an equivalent check requires an approved contract and a persisted attempt bound to the right snapshot.

In scope D, the checker **was invoked** and crashed—that is **`ERROR`**, not `NOT_RUN`. In scope E, the checker read data yet lacked finalized coupon registry truth—that is **`UNKNOWN`**, not an invalid-coupon FAIL.

### 4.5. Scope-Level and Data-Product-Level Gates

A scope is **eligible for release** when:

1. All **required applicable checks** hold valid **PASS** evidence.
2. Any **inapplicable** rules carry valid conditions and reasons.
3. No **FAIL, NOT_RUN, ERROR, UNKNOWN, or STALE_EVIDENCE** occurs on required rules.
4. Results match the right **`run_id`, source snapshot, rule version, and time window**.
5. Source manifests, schemas, and authoritative sources are sufficiently trustworthy.

For the fixture:

~~~text
A => PASS_RELEASE
B => BLOCKED_NOT_RUN
C => BLOCKED_QUALITY_FAIL
D => BLOCKED_CHECK_ERROR
E => BLOCKED_UNKNOWN_REFERENCE
F => PASS_RELEASE

Scopes eligible for release: 2/6
Scopes blocked:              4/6
Overall product verdict:     BLOCKED_MIXED_CAUSES
~~~

**`PASS_RELEASE` for A or F does not prove uninventoried dimensions also passed.** If product contracts mandate accuracy/timeliness rules, add them to inventory and score them before release.

## 5. Separating Monitor Health from Data Quality Health

### 5.1. Two Independent Signals

A dashboard should expose **two evaluation layers**:

| Monitoring / Check Health | Quality Result | Interpretation |
|---|---|---|
| HEALTHY | PASS | Trustworthy check and passing data |
| HEALTHY | FAIL | Healthy check caught real data violations |
| MISSING | NOT_RUN | Current check execution not observed |
| UNHEALTHY | ERROR | Checker failed; data unverified |
| WAITING_DEPENDENCY | UNKNOWN | Checker ran yet references insufficient |
| INELIGIBLE_BY_POLICY | NOT_APPLICABLE | Check not required for scope |
| STALE | STALE_EVIDENCE | Old/wrong-version result cannot certify present data |

Bad data with a healthy monitor is a fundamentally different incident from a **non-functioning monitor**. Route alerts to the right owner.

### 5.2. Why “All Green” Fails So Easily

A naive dashboard often computes:

~~~text
FAIL_count = COALESCE(SUM(check_failures), 0)
health = IF(FAIL_count = 0, 'GREEN', 'RED')
~~~

With zero execution rows, `SUM` returns SQL NULL and `COALESCE` turns it into 0—yielding **false GREEN** with zero test evidence.

A sound dashboard displays at least:

~~~text
Expected checks
Applicable checks
Attempts / executed checks
Decisive outcomes (PASS+FAIL)
PASS / FAIL / NOT_RUN / ERROR / UNKNOWN / N/A
Rule_version and source snapshot
Last successful check age
Data quality gate
Monitoring health gate
Publication decision
~~~

**Never substitute 0 for NULL metrics merely to draw a chart.** You may print 0 for a **verified count over executed checks**, paired with status indicating whether the count actually executed.

### 5.3. Last Successful PASS Does Not Certify Today

Suppose the monitor reports:

~~~text
rule_id           COUPON_VALIDITY
scope             B
last_status       PASS
last_run          MON-20261119
last_snapshot     SRC-B-old
current_run       MON-20261120
required_snapshot SRC-B-v1
current_attempt   none
~~~

A “`last_status=PASS`” tile can stay green for days even after the scheduler died. Dashboards must surface **age of last success**, **expected current run**, **current execution gap**, and current **`NOT_RUN`**.

Retaining historical results for comparison is valuable, yet **reading history to fill a missing current attempt is a monitoring defect**.

### 5.4. Valid Exceptions Must Not Open Loopholes

Scope F skips coupon validity because **`coupon_enabled=false` per scope contract**. Persisted `NOT_APPLICABLE` records should store:

~~~text
rule_id=COUPON_VALIDITY
scope=F
applicability=FALSE
reason=COUPON_DISABLED_BY_CONTRACT
scope_contract_version=v1
approved_owner=data_product_owner
evaluation_run_id=MON-20261120
~~~

If producers change and begin emitting coupons in scope F without updating contracts, detect **schema/business scope drift** instead of leaving `NOT_APPLICABLE` active and ignoring new coupons silently.

## 6. PostgreSQL: From Source Data to Check Inventory

Sections 6–8 use **PostgreSQL** with `TEMP` tables and views; run sequentially inside a single session. Never touch production or publish fixture data. Values and counts are static fixtures, independent of the system clock.

### 6.1. Setting Up Six Scopes and Three Rules

~~~sql
CREATE TEMP TABLE dq_monitor_scopes (
    scope_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    expected_rows integer NOT NULL CHECK (expected_rows > 0),
    source_final boolean NOT NULL,
    coupon_enabled boolean NOT NULL,
    coupon_reference_final boolean NOT NULL
);

INSERT INTO dq_monitor_scopes VALUES
('A','SRC-A-v1',4,true,true,true),
('B','SRC-B-v1',4,true,true,true),
('C','SRC-C-v1',4,true,true,true),
('D','SRC-D-v1',4,true,true,true),
('E','SRC-E-v1',4,true,true,false),
('F','SRC-F-v1',4,true,false,false);

CREATE TEMP TABLE dq_monitor_rules (
    rule_id text PRIMARY KEY,
    rule_version text NOT NULL,
    severity text NOT NULL,
    release_required boolean NOT NULL
);

INSERT INTO dq_monitor_rules VALUES
('FIELD_COMPLETENESS','v1','HIGH',true),
('ORDER_UNIQUENESS','v1','HIGH',true),
('COUPON_VALIDITY','v1','HIGH',true);
~~~

**F has `coupon_reference_final=false`**, yet `coupon_enabled=false`, so `COUPON_VALIDITY` is excluded from applicable slots by the **scope contract**, not by reference readiness. **E has `coupon_enabled=true`** with unfinalized reference, making it a **mandatory check** yielding UNKNOWN.

### 6.2. Generating 24 Raw Orders for Data Profiling

~~~sql
CREATE TEMP TABLE dq_monitor_orders (
    delivery_no integer PRIMARY KEY,
    scope_id text NOT NULL,
    order_id text NOT NULL,
    customer_id text,
    coupon_code text
);

INSERT INTO dq_monitor_orders VALUES
( 1,'A','A01','C01','SAVE10'),
( 2,'A','A02','C02','SAVE10'),
( 3,'A','A03','C03','SAVE10'),
( 4,'A','A04','C04','SAVE10'),
( 5,'B','B01','C01','SAVE10'),
( 6,'B','B02','C02','SAVE10'),
( 7,'B','B03','C03','SAVE10'),
( 8,'B','B04','C04','SAVE10'),
( 9,'C','C01','C01','SAVE10'),
(10,'C','C02','C02','SAVE10'),
(11,'C','C03',NULL ,'SAVE10'),
(12,'C','C04','C04','SAVE10'),
(13,'D','D01','C01','SAVE10'),
(14,'D','D02','C02','SAVE10'),
(15,'D','D03','C03','SAVE10'),
(16,'D','D04','C04','SAVE10'),
(17,'E','E01','C01','SAVE10'),
(18,'E','E02','C02','SAVE10'),
(19,'E','E03','C03','SAVE10'),
(20,'E','E04','C04','SAVE10'),
(21,'F','F01','C01',NULL),
(22,'F','F02','C02',NULL),
(23,'F','F03','C03',NULL),
(24,'F','F04','C04',NULL);
~~~

Do not enforce `UNIQUE(scope_id, order_id)` on raw storage: real pipelines must capture duplicate deliveries for diagnostics; uniqueness is tested by rules and may be constrained on published tables.

### 6.3. Independent Profiling Cannot Replace Execution Evidence

~~~sql
SELECT
    scope_id,
    count(*) AS raw_rows,
    count(*) FILTER (
        WHERE customer_id IS NOT NULL
          AND btrim(customer_id) <> ''
    ) AS customer_present,
    count(DISTINCT order_id) AS distinct_orders,
    count(*) FILTER (
        WHERE coupon_code IS NOT NULL
    ) AS coupon_present
FROM dq_monitor_orders
GROUP BY scope_id
ORDER BY scope_id;
~~~

Expected:

~~~text
scope  raw_rows  customer_present  distinct_orders  coupon_present
A          4           4                4                4
B          4           4                4                4
C          4           3                4                4
D          4           4                4                4
E          4           4                4                4
F          4           4                4                0
TOTAL     24          23               24               20
~~~

Total `customer_present` is **23/24**. This **data profiling** helps prove C contains a record missing `customer_id`. However, **`coupon_present=4` in B** does not prove the **coupon validity check ran**. In E, `coupon_present=4` likewise cannot verify codes against an unfinalized reference.

Never let this profiling SELECT automatically write a **PASS for `COUPON_VALIDITY`** without contract-compliant validation and execution attempts.

### 6.4. Creating Evaluation Runs and Cutoffs

~~~sql
CREATE TEMP TABLE dq_monitor_runs (
    run_id text PRIMARY KEY,
    run_started_at timestamptz NOT NULL,
    run_cutoff_at timestamptz NOT NULL,
    finalized boolean NOT NULL
);

INSERT INTO dq_monitor_runs VALUES
('MON-20261119',
 '2026-11-19 12:00:00+00',
 '2026-11-19 12:05:00+00',
 true),
('MON-20261120',
 '2026-11-20 12:00:00+00',
 '2026-11-20 12:05:00+00',
 true);
~~~

The current run is **`MON-20261120`** and is finalized. Thus missing attempts become **`NOT_RUN`**, not `SCHEDULED`. While a run remains unfinalized, track `PENDING` against deadlines before raising post-cutoff missing alerts.

### 6.5. Persisting Attempt Evidence per Check

~~~sql
CREATE TEMP TABLE dq_monitor_attempts (
    run_id text NOT NULL,
    scope_id text NOT NULL,
    rule_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    rule_version text NOT NULL,
    attempt_status text NOT NULL CHECK (
        attempt_status IN ('PASS','FAIL','ERROR','UNKNOWN')
    ),
    numerator integer,
    denominator integer,
    reason_code text,
    finished_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, scope_id, rule_id)
);
~~~

**The fixture stores one representative terminal attempt per expected slot having an outcome** to keep SQL concise. Production handles retries and multiple attempts: add `attempt_id` plus an explicit selection policy for **accepted final outcomes** per run/scope/rule/version rather than blindly taking `MAX(status)` or latest row.

Current run attempts:

~~~sql
INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261120','A','FIELD_COMPLETENESS',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','A','ORDER_UNIQUENESS',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','A','COUPON_VALIDITY',
 'SRC-A-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),

('MON-20261120','B','FIELD_COMPLETENESS',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','B','ORDER_UNIQUENESS',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
-- B COUPON_VALIDITY: no INSERT => NOT_RUN.

('MON-20261120','C','FIELD_COMPLETENESS',
 'SRC-C-v1','v1','FAIL',3,4,'CUSTOMER_ID_MISSING',
 '2026-11-20 12:03:00+00'),
('MON-20261120','C','ORDER_UNIQUENESS',
 'SRC-C-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','C','COUPON_VALIDITY',
 'SRC-C-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),

('MON-20261120','D','FIELD_COMPLETENESS',
 'SRC-D-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','D','ORDER_UNIQUENESS',
 'SRC-D-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','D','COUPON_VALIDITY',
 'SRC-D-v1','v1','ERROR',NULL,NULL,'VALIDATOR_CRASH',
 '2026-11-20 12:03:00+00'),

('MON-20261120','E','FIELD_COMPLETENESS',
 'SRC-E-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','E','ORDER_UNIQUENESS',
 'SRC-E-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','E','COUPON_VALIDITY',
 'SRC-E-v1','v1','UNKNOWN',NULL,NULL,'REFERENCE_NOT_FINAL',
 '2026-11-20 12:03:00+00'),

('MON-20261120','F','FIELD_COMPLETENESS',
 'SRC-F-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00'),
('MON-20261120','F','ORDER_UNIQUENESS',
 'SRC-F-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:03:00+00');
~~~

**Note on SQL commas:** the comment for B sits inside the VALUES list; the comma right after B `ORDER_UNIQUENESS` properly separates it from the first C tuple. PostgreSQL ignores comments while parsing.

**Do not insert an F coupon attempt** because the scope contract says it does not apply; N/A output is **derived from inventory + applicability** with an explicit reason.

### 6.6. Adding a Prior PASS to Prove It Cannot Be Reused

~~~sql
INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261119','B','COUPON_VALIDITY',
 'SRC-B-old','v1','PASS',4,4,NULL,
 '2026-11-19 12:03:00+00');
~~~

**B has a PASS in history**, yet **zero attempt in `MON-20261120`**. A query reading only **last known status** paints a false-green dashboard. Current tests must surface **`NOT_RUN`**.

Attempt counts:

~~~sql
SELECT run_id, count(*) AS recorded_attempts
FROM dq_monitor_attempts
GROUP BY run_id
ORDER BY run_id;
~~~

Expected:

~~~text
MON-20261119  1
MON-20261120 16
~~~

**Never use total table count = 17 to claim all 17 current applicable slots ran.** Yesterday's attempt never raises today's execution coverage.

## 7. PostgreSQL: Generating Slots from Inventory and Assessing True Statuses

### 7.1. Building Expected Slots via CROSS JOIN

~~~sql
CREATE TEMP VIEW dq_monitor_expected_slots AS
SELECT
    s.scope_id,
    s.source_snapshot_id,
    s.expected_rows,
    s.source_final,
    s.coupon_enabled,
    s.coupon_reference_final,
    r.rule_id,
    r.rule_version,
    r.severity,
    r.release_required,
    CASE
        WHEN r.rule_id = 'COUPON_VALIDITY'
            THEN s.coupon_enabled
        ELSE true
    END AS applicable
FROM dq_monitor_scopes AS s
CROSS JOIN dq_monitor_rules AS r;
~~~

~~~sql
SELECT
    count(*) AS expected_slots,
    count(*) FILTER (WHERE applicable) AS applicable_slots,
    count(*) FILTER (WHERE NOT applicable) AS not_applicable_slots
FROM dq_monitor_expected_slots;
~~~

Expect **18 expected / 17 applicable / 1 N/A**. Inventory must never come from the attempts table, or B coupon would disappear even from the denominator.

### 7.2. LEFT JOIN Attempts for the **Current Run Only**

~~~sql
CREATE TEMP VIEW dq_monitor_current_evidence AS
SELECT
    e.scope_id,
    e.source_snapshot_id,
    e.expected_rows,
    e.source_final,
    e.coupon_enabled,
    e.coupon_reference_final,
    e.rule_id,
    e.rule_version,
    e.release_required,
    e.applicable,
    run.run_id,
    run.finalized,
    run.run_started_at,
    run.run_cutoff_at,
    a.attempt_status,
    a.numerator,
    a.denominator,
    a.reason_code,
    a.finished_at,
    a.source_snapshot_id AS attempted_source_snapshot,
    a.rule_version AS attempted_rule_version
FROM dq_monitor_expected_slots AS e
CROSS JOIN dq_monitor_runs AS run
LEFT JOIN dq_monitor_attempts AS a
  ON a.run_id = run.run_id
 AND a.scope_id = e.scope_id
 AND a.rule_id = e.rule_id
WHERE run.run_id = 'MON-20261120';
~~~

**The `run_id` filter for attempts goes inside `ON`**, not `WHERE`. Writing:

~~~sql
-- WRONG: WHERE a.run_id='MON-20261120' after LEFT JOIN
-- eliminates expected slots lacking attempts,
-- making B COUPON_VALIDITY vanish.
~~~

In the fixture, this view retains all **18 rows**; B coupon holds **`attempt_status` SQL NULL** because no current attempt exists. Never coerce this NULL into a data FAIL or “0 violations”.

### 7.3. Evaluating Evidence with Consistency Checks

~~~sql
CREATE TEMP VIEW dq_monitor_slot_results AS
SELECT
    e.*,
    CASE
        WHEN applicable IS NOT TRUE
            THEN 'NOT_APPLICABLE'
        WHEN attempt_status IS NULL
         AND finalized IS NOT TRUE
            THEN 'PENDING'
        WHEN attempt_status IS NULL
            THEN 'NOT_RUN'
        WHEN attempted_source_snapshot
             IS DISTINCT FROM source_snapshot_id
          OR attempted_rule_version
             IS DISTINCT FROM rule_version
            THEN 'STALE_EVIDENCE'
        WHEN finished_at < run_started_at
          OR finished_at > run_cutoff_at
            THEN 'STALE_EVIDENCE'
        WHEN attempt_status = 'ERROR'
            THEN 'ERROR'
        WHEN attempt_status = 'UNKNOWN'
            THEN 'UNKNOWN'
        WHEN source_final IS NOT TRUE
            THEN 'UNKNOWN'
        WHEN rule_id = 'COUPON_VALIDITY'
         AND coupon_reference_final IS NOT TRUE
            THEN 'UNKNOWN'
        WHEN numerator IS NULL
          OR denominator IS NULL
          OR denominator <> expected_rows
          OR numerator < 0
          OR numerator > denominator
            THEN 'INVALID_EVIDENCE'
        WHEN attempt_status = 'PASS'
         AND numerator <> denominator
            THEN 'INVALID_EVIDENCE'
        WHEN attempt_status = 'FAIL'
         AND numerator = denominator
            THEN 'INVALID_EVIDENCE'
        ELSE attempt_status
    END AS effective_status,
    CASE
        WHEN applicable IS NOT TRUE
            THEN 'COUPON_DISABLED_BY_CONTRACT'
        WHEN attempt_status IS NULL
         AND finalized IS TRUE
            THEN 'NO_CURRENT_RUN_ATTEMPT'
        WHEN attempt_status IS NULL
            THEN 'AWAITING_SCHEDULE'
        ELSE reason_code
    END AS effective_reason
FROM dq_monitor_current_evidence AS e;
~~~

**Key safeguards:**
- N/A only when `applicable=false` is backed by the scope contract.
- `NOT_RUN` only when the run is FINAL and **no attempt exists**.
- PASS/FAIL accepted only when **source snapshot, rule version, and execution window** match.
- `ERROR` and `UNKNOWN` remain separate states.
- Claiming PASS with 3/4 becomes **`INVALID_EVIDENCE`**, never trusted blindly.
- Production systems having a `RUNNING` status track attempt lifecycles separately; this example uses terminal attempt statuses only.

### 7.4. Viewing All 18 Slot Outcomes

~~~sql
SELECT
    scope_id,
    rule_id,
    applicable,
    attempt_status,
    numerator,
    denominator,
    effective_status,
    effective_reason
FROM dq_monitor_slot_results
ORDER BY
    scope_id,
    rule_id;
~~~

Expected:

~~~text
A FIELD_COMPLETENESS PASS 4/4
A ORDER_UNIQUENESS   PASS 4/4
A COUPON_VALIDITY    PASS 4/4

B FIELD_COMPLETENESS PASS 4/4
B ORDER_UNIQUENESS   PASS 4/4
B COUPON_VALIDITY    NOT_RUN

C FIELD_COMPLETENESS FAIL 3/4
C ORDER_UNIQUENESS   PASS 4/4
C COUPON_VALIDITY    PASS 4/4

D FIELD_COMPLETENESS PASS 4/4
D ORDER_UNIQUENESS   PASS 4/4
D COUPON_VALIDITY    ERROR

E FIELD_COMPLETENESS PASS 4/4
E ORDER_UNIQUENESS   PASS 4/4
E COUPON_VALIDITY    UNKNOWN

F FIELD_COMPLETENESS PASS 4/4
F ORDER_UNIQUENESS   PASS 4/4
F COUPON_VALIDITY    NOT_APPLICABLE
~~~

**This is the fixture's expected oracle, not a blanket claim about live systems.** Production requires result metadata written by trusted execution systems with ownership and freshness tracking.

### 7.5. Computing All Statuses and Execution Coverage

~~~sql
SELECT
    count(*) AS expected_slots,
    count(*) FILTER (
        WHERE applicable
    ) AS applicable_slots,
    count(*) FILTER (
        WHERE applicable AND attempt_status IS NOT NULL
    ) AS attempted_applicable_slots,
    count(*) FILTER (
        WHERE effective_status IN ('PASS','FAIL')
    ) AS decisive_slots,
    count(*) FILTER (
        WHERE effective_status = 'PASS'
    ) AS pass_slots,
    count(*) FILTER (
        WHERE effective_status = 'FAIL'
    ) AS fail_slots,
    count(*) FILTER (
        WHERE effective_status = 'NOT_RUN'
    ) AS not_run_slots,
    count(*) FILTER (
        WHERE effective_status = 'ERROR'
    ) AS error_slots,
    count(*) FILTER (
        WHERE effective_status = 'UNKNOWN'
    ) AS unknown_slots,
    count(*) FILTER (
        WHERE effective_status = 'NOT_APPLICABLE'
    ) AS not_applicable_slots,
    round(
        100.0 * count(*) FILTER (
            WHERE applicable AND attempt_status IS NOT NULL
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS execution_coverage_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status IN ('PASS','FAIL')
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS decisive_coverage_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status = 'PASS'
        ) / nullif(count(*) FILTER (WHERE applicable),0), 2
    ) AS strict_pass_pct,
    round(
        100.0 * count(*) FILTER (
            WHERE effective_status = 'PASS'
        ) / nullif(count(*) FILTER (
            WHERE effective_status IN ('PASS','FAIL')
        ),0), 2
    ) AS verified_only_pass_pct
FROM dq_monitor_slot_results;
~~~

Expected:

~~~text
expected_slots              = 18
applicable_slots            = 17
attempted_applicable_slots  = 16
decisive_slots              = 14
pass_slots                  = 13
fail_slots                  = 1
not_run_slots               = 1
error_slots                 = 1
unknown_slots               = 1
not_applicable_slots        = 1

execution_coverage_pct      = 94.12
decisive_coverage_pct       = 82.35
strict_pass_pct             = 76.47
verified_only_pass_pct      = 92.86
~~~

**Never `COALESCE` metric numerators** before verifying execution. Counting `NOT_RUN` rows over inventory legitimately yields an integer (possibly 0); however, an unexecuted check's **metric numerator** must never default to 0.

### 7.6. Rule-Level Breakdown Prevents Masking Single-Dimension Gaps

~~~sql
SELECT
    rule_id,
    count(*) AS expected_slots,
    count(*) FILTER (
        WHERE applicable
    ) AS applicable_slots,
    count(*) FILTER (
        WHERE effective_status = 'PASS'
    ) AS passed,
    count(*) FILTER (
        WHERE effective_status = 'FAIL'
    ) AS failed,
    count(*) FILTER (
        WHERE effective_status = 'NOT_RUN'
    ) AS not_run,
    count(*) FILTER (
        WHERE effective_status = 'ERROR'
    ) AS errors,
    count(*) FILTER (
        WHERE effective_status = 'UNKNOWN'
    ) AS unknowns,
    count(*) FILTER (
        WHERE effective_status = 'NOT_APPLICABLE'
    ) AS not_applicable
FROM dq_monitor_slot_results
GROUP BY rule_id
ORDER BY rule_id;
~~~

Expected:

~~~text
FIELD_COMPLETENESS:
  expected=6 applicable=6 passed=5 failed=1

ORDER_UNIQUENESS:
  expected=6 applicable=6 passed=6 failed=0

COUPON_VALIDITY:
  expected=6 applicable=5 passed=2
  not_run=1 error=1 unknown=1 not_applicable=1
~~~

Total PASS = **5+6+2=13**. Pooling all six scopes makes overall rates look decent while **`COUPON_VALIDITY`** only verified PASS in **2/5 applicable scopes**. Monitoring must **slice by rule, source/tenant, version, and owner**.

### 7.7. Scope Release Gate: Never Treat N/A as PASS

~~~sql
CREATE TEMP VIEW dq_monitor_scope_gate AS
WITH status_counts AS (
    SELECT
        scope_id,
        count(*) FILTER (
            WHERE applicable AND release_required
        ) AS required_applicable,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'PASS'
        ) AS required_pass,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'FAIL'
        ) AS required_fail,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'NOT_RUN'
        ) AS required_not_run,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'ERROR'
        ) AS required_error,
        count(*) FILTER (
            WHERE release_required
              AND effective_status = 'UNKNOWN'
        ) AS required_unknown,
        count(*) FILTER (
            WHERE release_required
              AND effective_status IN (
                  'INVALID_EVIDENCE','STALE_EVIDENCE','PENDING'
              )
        ) AS required_invalid_or_pending
    FROM dq_monitor_slot_results
    GROUP BY scope_id
)
SELECT
    *,
    CASE
        WHEN required_applicable = 0
            THEN 'BLOCKED_NO_APPLICABLE_CHECKS'
        WHEN required_error > 0
          OR required_invalid_or_pending > 0
            THEN 'BLOCKED_CHECK_ERROR'
        WHEN required_fail > 0
            THEN 'BLOCKED_QUALITY_FAIL'
        WHEN required_not_run > 0
            THEN 'BLOCKED_NOT_RUN'
        WHEN required_unknown > 0
            THEN 'BLOCKED_UNKNOWN_REFERENCE'
        WHEN required_pass = required_applicable
            THEN 'PASS_RELEASE'
        ELSE 'BLOCKED_UNCLASSIFIED'
    END AS release_verdict
FROM status_counts;
~~~

~~~sql
SELECT
    scope_id,
    required_applicable,
    required_pass,
    required_fail,
    required_not_run,
    required_error,
    required_unknown,
    release_verdict
FROM dq_monitor_scope_gate
ORDER BY scope_id;
~~~

Expected:

~~~text
A required=3 pass=3 => PASS_RELEASE
B required=3 pass=2 not_run=1 => BLOCKED_NOT_RUN
C required=3 pass=2 fail=1 => BLOCKED_QUALITY_FAIL
D required=3 pass=2 error=1 => BLOCKED_CHECK_ERROR
E required=3 pass=2 unknown=1 => BLOCKED_UNKNOWN_REFERENCE
F required=2 pass=2 => PASS_RELEASE
~~~

**F passes not because “three checks PASSed”**, but because **both applicable checks** passed while the third is contract-backed `NOT_APPLICABLE`. When multiple blockers coexist, `release_verdict` gives the priority gate; production should retain the full list of blockers without masking secondary causes.

### 7.8. Product-Wide Gate for the Combined Batch

~~~sql
SELECT
    count(*) AS scopes,
    count(*) FILTER (
        WHERE release_verdict = 'PASS_RELEASE'
    ) AS releasable_scopes,
    count(*) FILTER (
        WHERE release_verdict <> 'PASS_RELEASE'
    ) AS blocked_scopes,
    CASE
        WHEN count(*) FILTER (
            WHERE release_verdict <> 'PASS_RELEASE'
        ) = 0
            THEN 'PASS_RELEASE'
        ELSE 'BLOCKED_MIXED_CAUSES'
    END AS product_verdict
FROM dq_monitor_scope_gate;
~~~

Expect **`scopes=6, releasable=2, blocked=4, product_verdict=BLOCKED_MIXED_CAUSES`**.

This enforces **full-coverage product gating**: two passing scopes never justify shipping a dataset marked “audited system-wide”. If consumers permit partial releases, require an explicit contract detailing **2/6 coverage, excluded scopes, provisional labeling, and revision/backfill mechanics**.

### 7.9. Proving Prior PASS Cannot Satisfy Current Run

~~~sql
SELECT
    scope_id,
    rule_id,
    run_id,
    source_snapshot_id,
    attempt_status,
    finished_at
FROM dq_monitor_attempts
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY'
ORDER BY finished_at DESC;
~~~

History holds exactly **one PASS in `MON-20261119`**.

~~~sql
SELECT
    scope_id,
    rule_id,
    effective_status,
    effective_reason
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';
~~~

Expected **`NOT_RUN / NO_CURRENT_RUN_ATTEMPT`**. A scheduler can fail today while yesterday's data was fine; those two observations do not contradict each other.

### 7.10. Independent Golden Oracle for 18 Expected Outcomes

~~~sql
CREATE TEMP TABLE dq_monitor_expected_oracle (
    scope_id text NOT NULL,
    rule_id text NOT NULL,
    expected_status text NOT NULL,
    PRIMARY KEY (scope_id, rule_id)
);

INSERT INTO dq_monitor_expected_oracle VALUES
('A','FIELD_COMPLETENESS','PASS'),
('A','ORDER_UNIQUENESS','PASS'),
('A','COUPON_VALIDITY','PASS'),
('B','FIELD_COMPLETENESS','PASS'),
('B','ORDER_UNIQUENESS','PASS'),
('B','COUPON_VALIDITY','NOT_RUN'),
('C','FIELD_COMPLETENESS','FAIL'),
('C','ORDER_UNIQUENESS','PASS'),
('C','COUPON_VALIDITY','PASS'),
('D','FIELD_COMPLETENESS','PASS'),
('D','ORDER_UNIQUENESS','PASS'),
('D','COUPON_VALIDITY','ERROR'),
('E','FIELD_COMPLETENESS','PASS'),
('E','ORDER_UNIQUENESS','PASS'),
('E','COUPON_VALIDITY','UNKNOWN'),
('F','FIELD_COMPLETENESS','PASS'),
('F','ORDER_UNIQUENESS','PASS'),
('F','COUPON_VALIDITY','NOT_APPLICABLE');
~~~

**This oracle is literal from Section 4's table**, never populated via SELECT from the actual view. Setting expected=actual lets tests pass even when the checker contains logic bugs.

~~~sql
CREATE TEMP VIEW dq_monitor_oracle_mismatches AS
SELECT
    coalesce(o.scope_id, a.scope_id) AS scope_id,
    coalesce(o.rule_id, a.rule_id) AS rule_id,
    o.expected_status,
    a.effective_status AS actual_status
FROM dq_monitor_expected_oracle AS o
FULL JOIN dq_monitor_slot_results AS a
  ON a.scope_id = o.scope_id
 AND a.rule_id = o.rule_id
WHERE o.expected_status
          IS DISTINCT FROM a.effective_status;
~~~

~~~sql
SELECT *
FROM dq_monitor_oracle_mismatches
ORDER BY scope_id, rule_id;
~~~

Expect **0 rows**. `FULL JOIN` catches both missing actual rows and unexpected rows; checking only an aggregate `13 PASS` count fails when one FALSE PASS cancels one FALSE FAIL.

### 7.11. Aggregate Assertion for SQL Regression

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_monitor_expected_slots) = 18
         AND (SELECT count(*)
              FROM dq_monitor_slot_results) = 18
         AND (SELECT count(*)
              FROM dq_monitor_oracle_mismatches) = 0
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'PASS') = 13
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'NOT_RUN') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'ERROR') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'UNKNOWN') = 1
         AND (SELECT count(*)
              FROM dq_monitor_slot_results
              WHERE effective_status = 'NOT_APPLICABLE') = 1
         AND (SELECT count(*)
              FROM dq_monitor_scope_gate
              WHERE release_verdict = 'PASS_RELEASE') = 2
        THEN 'PASS_FIXTURE_ASSERTIONS'
        ELSE 'FAIL_FIXTURE_ASSERTIONS'
    END AS test_result;
~~~

Expect **`PASS_FIXTURE_ASSERTIONS`**.

**Separate the two layers:** scope C's data FAILS quality, yet **the SQL test suite PASSes** because it predicts that exact failure. If SQL ever returns PASS for C or unexecuted B, the assertion must report **`FAIL_FIXTURE_ASSERTIONS`**.

### 7.12. Mutation Test: Adding a Missing Attempt Makes the Oracle Flag a Difference

~~~sql
BEGIN;

INSERT INTO dq_monitor_attempts
(run_id, scope_id, rule_id, source_snapshot_id,
 rule_version, attempt_status, numerator, denominator,
 reason_code, finished_at)
VALUES
('MON-20261120','B','COUPON_VALIDITY',
 'SRC-B-v1','v1','PASS',4,4,NULL,
 '2026-11-20 12:04:00+00');

SELECT scope_id, rule_id, effective_status
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

SELECT *
FROM dq_monitor_oracle_mismatches
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Inside this transaction, B coupon temporarily flips to PASS (instead of NOT_RUN). **An oracle mismatch must appear** because we mutated evidence while keeping the expected oracle fixed. After `ROLLBACK`, B reverts to `NOT_RUN` and mismatches return to 0.

### 7.13. Mutation Test: PASS on Stale Source Snapshot

~~~sql
BEGIN;

UPDATE dq_monitor_attempts
SET source_snapshot_id = 'SRC-A-old'
WHERE run_id = 'MON-20261120'
  AND scope_id = 'A'
  AND rule_id = 'COUPON_VALIDITY';

SELECT
    effective_status,
    attempted_source_snapshot,
    source_snapshot_id
FROM dq_monitor_slot_results
WHERE scope_id = 'A'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Inside the transaction, `effective_status` must become **`STALE_EVIDENCE`** rather than PASS. No check actually ran wrong here; **the PASS evidence no longer matches the source**, blocking release of current data.

### 7.14. Mutation Test: Evidence Claims PASS Despite Unmet Numerator

~~~sql
BEGIN;

UPDATE dq_monitor_attempts
SET numerator = 3
WHERE run_id = 'MON-20261120'
  AND scope_id = 'A'
  AND rule_id = 'FIELD_COMPLETENESS';

SELECT effective_status, numerator, denominator
FROM dq_monitor_slot_results
WHERE scope_id = 'A'
  AND rule_id = 'FIELD_COMPLETENESS';

ROLLBACK;
~~~

Expected **`INVALID_EVIDENCE / 3 / 4`**, never PASS. A checker mapping bug can emit a contradictory status, so **never blindly trust the string `"PASS"`** when numbers contradict it.

### 7.15. Mutation Test: Run Not Yet Finalized

~~~sql
BEGIN;

UPDATE dq_monitor_runs
SET finalized = false
WHERE run_id = 'MON-20261120';

SELECT effective_status
FROM dq_monitor_slot_results
WHERE scope_id = 'B'
  AND rule_id = 'COUPON_VALIDITY';

ROLLBACK;
~~~

Expected **`PENDING`**, not `NOT_RUN`, because while a run remains open B coupon may not have reached its schedule cutoff yet. Monitoring needs **deadlines and scheduler states** to avoid premature missing alerts.

### 7.16. Limitations of the SQL Example

- This section **does not run a real coupon validator**; it seeds **predefined attempt evidence fixtures**, focusing on **execution-monitoring semantics** rather than re-testing coupon business logic.
- Production must guarantee **attempts are signed/verified at source with transactions, authorization, uniqueness, and provenance**; forging a PASS row must be impossible.
- Sample tables hold only one final attempt per run/scope/rule. Production handles retries, partial attempts, overlapping runs, and late-arriving results.
- With multi-partition sources, expected inventory must cover **all expected partitions/files**, never inferring expected scopes from arrived results.
- A checker running on wrong-grain inputs can still emit `numerator=denominator`. Verify **eligible population, manifests, and source freshness**—not merely equality of two counts.
- Fixture PASS/FAIL assumes 100% thresholds; rules with non-100% tolerances need **versioned comparators** instead of rigid `numerator=denominator`.

## 8. Java 17: Inspecting Check Evidence and Independent Assertions

Java 17 provides **records, enums, collections, `BigDecimal`, and `Instant`** to illustrate these semantics cleanly without external libraries. The code below is a **fixture inspector**, not a production scheduler or DQ engine. In production, execution evidence must come from durable, auditable stores verifying signatures and write permissions.

### 8.1. Independent Source, Rule Inventory, and Oracle

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class QualityMonitoringEvidenceInspector {
    enum Status {
        PASS,
        FAIL,
        NOT_RUN,
        ERROR,
        UNKNOWN,
        NOT_APPLICABLE,
        STALE_EVIDENCE,
        INVALID_EVIDENCE,
        PENDING
    }

    record Scope(
        String id,
        String sourceSnapshot,
        int expectedRows,
        boolean sourceFinal,
        boolean couponEnabled,
        boolean couponReferenceFinal
    ) {}

    record Rule(
        String id,
        String version,
        boolean releaseRequired
    ) {}

    record Run(
        String id,
        Instant startedAt,
        Instant cutoffAt,
        boolean finalized
    ) {}

    record Attempt(
        String runId,
        String scopeId,
        String ruleId,
        String sourceSnapshot,
        String ruleVersion,
        Status claimedStatus,
        Integer numerator,
        Integer denominator,
        String reasonCode,
        Instant finishedAt
    ) {}

    record Key(
        String runId,
        String scopeId,
        String ruleId
    ) {}

    record Order(
        String scopeId,
        String orderId,
        String customerId,
        String couponCode
    ) {}

    record SlotResult(
        String scopeId,
        String ruleId,
        boolean applicable,
        boolean attempted,
        Status status
    ) {}

    static final String CURRENT_RUN = "MON-20261120";
    static final Instant START =
        Instant.parse("2026-11-20T12:00:00Z");
    static final Instant CUTOFF =
        Instant.parse("2026-11-20T12:05:00Z");
    static final Instant DONE =
        Instant.parse("2026-11-20T12:03:00Z");

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    // Shortcut to construct current-run attempts; parameters are
    // declared independently of the assess() algorithm.
    static Attempt a(
            String scope,
            String rule,
            Status claimed,
            Integer numerator,
            Integer denominator,
            String reason) {
        return new Attempt(
            CURRENT_RUN, scope, rule,
            "SRC-" + scope + "-v1",
            "v1", claimed, numerator, denominator,
            reason, DONE);
    }

    static boolean applicable(Scope scope, Rule rule) {
        return !"COUPON_VALIDITY".equals(rule.id())
            || scope.couponEnabled();
    }

    static Status assess(
            Scope scope,
            Rule rule,
            Run run,
            Attempt attempt) {
        if (!applicable(scope, rule)) {
            return Status.NOT_APPLICABLE;
        }
        if (attempt == null) {
            return run.finalized()
                ? Status.NOT_RUN : Status.PENDING;
        }

        if (!run.id().equals(attempt.runId())
                || !scope.sourceSnapshot().equals(
                    attempt.sourceSnapshot())
                || !rule.version().equals(
                    attempt.ruleVersion())
                || attempt.finishedAt().isBefore(run.startedAt())
                || attempt.finishedAt().isAfter(run.cutoffAt())) {
            return Status.STALE_EVIDENCE;
        }
        if (attempt.claimedStatus() == Status.ERROR) {
            return Status.ERROR;
        }
        if (attempt.claimedStatus() == Status.UNKNOWN) {
            return Status.UNKNOWN;
        }
        if (!scope.sourceFinal()
                || ("COUPON_VALIDITY".equals(rule.id())
                    && !scope.couponReferenceFinal())) {
            return Status.UNKNOWN;
        }
        if (attempt.claimedStatus() != Status.PASS
                && attempt.claimedStatus() != Status.FAIL) {
            return Status.INVALID_EVIDENCE;
        }

        Integer numerator = attempt.numerator();
        Integer denominator = attempt.denominator();
        if (numerator == null || denominator == null
                || denominator != scope.expectedRows()
                || numerator < 0
                || numerator > denominator) {
            return Status.INVALID_EVIDENCE;
        }
        boolean allMatched = numerator.equals(denominator);
        if (attempt.claimedStatus() == Status.PASS
                && !allMatched) {
            return Status.INVALID_EVIDENCE;
        }
        if (attempt.claimedStatus() == Status.FAIL
                && allMatched) {
            return Status.INVALID_EVIDENCE;
        }
        return attempt.claimedStatus();
    }

    static void putAttempt(
            Map<Key, Attempt> attempts,
            Attempt attempt) {
        Key key = new Key(
            attempt.runId(), attempt.scopeId(), attempt.ruleId());
        check(
            attempts.putIfAbsent(key, attempt) == null,
            "Duplicate final evidence for " + key);
    }

    static String release(Map<String, Status> statuses) {
        int applicable = 0;
        int passed = 0;
        boolean hasError = false;
        boolean hasFail = false;
        boolean hasNotRun = false;
        boolean hasUnknown = false;

        for (Status status : statuses.values()) {
            if (status == Status.NOT_APPLICABLE) {
                continue;
            }
            applicable++;
            if (status == Status.PASS) {
                passed++;
            } else if (status == Status.FAIL) {
                hasFail = true;
            } else if (status == Status.NOT_RUN) {
                hasNotRun = true;
            } else if (status == Status.UNKNOWN) {
                hasUnknown = true;
            } else {
                // ERROR, PENDING, STALE, INVALID evidence.
                hasError = true;
            }
        }

        if (applicable == 0) {
            return "BLOCKED_NO_APPLICABLE_CHECKS";
        }
        if (hasError) {
            return "BLOCKED_CHECK_ERROR";
        }
        if (hasFail) {
            return "BLOCKED_QUALITY_FAIL";
        }
        if (hasNotRun) {
            return "BLOCKED_NOT_RUN";
        }
        if (hasUnknown) {
            return "BLOCKED_UNKNOWN_REFERENCE";
        }
        return passed == applicable
            ? "PASS_RELEASE" : "BLOCKED_UNCLASSIFIED";
    }

    static BigDecimal percent(int count, int denominator) {
        check(denominator > 0, "No eligible denominator");
        return BigDecimal.valueOf(count)
            .multiply(new BigDecimal("100"))
            .divide(BigDecimal.valueOf(denominator),
                    2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        List<Scope> scopes = List.of(
            new Scope("A","SRC-A-v1",4,true,true,true),
            new Scope("B","SRC-B-v1",4,true,true,true),
            new Scope("C","SRC-C-v1",4,true,true,true),
            new Scope("D","SRC-D-v1",4,true,true,true),
            new Scope("E","SRC-E-v1",4,true,true,false),
            new Scope("F","SRC-F-v1",4,true,false,false)
        );

        List<Rule> rules = List.of(
            new Rule("FIELD_COMPLETENESS","v1",true),
            new Rule("ORDER_UNIQUENESS","v1",true),
            new Rule("COUPON_VALIDITY","v1",true)
        );

        Run run = new Run(
            CURRENT_RUN, START, CUTOFF, true);

        // Source records used for profiling reconciliation.
        List<Order> orders = new ArrayList<>();
        for (Scope s : scopes) {
            for (int n = 1; n <= 4; n++) {
                String suffix = String.format(
                    Locale.ROOT, "%02d", n);
                String customer =
                    ("C".equals(s.id()) && n == 3)
                    ? null : "C" + suffix;
                orders.add(new Order(
                    s.id(), s.id() + suffix,
                    customer,
                    s.couponEnabled() ? "SAVE10" : null));
            }
        }

        check(orders.size() == 24, "Raw order count");
        long customerPresent = orders.stream()
            .filter(o -> o.customerId() != null)
            .count();
        check(customerPresent == 23,
            "Field completeness raw profiling");
        Set<String> orderKeys = new HashSet<>();
        for (Order o : orders) {
            check(orderKeys.add(
                o.scopeId() + "|" + o.orderId()),
                "Duplicate raw business order key");
        }

        Map<Key, Attempt> attempts = new HashMap<>();
        putAttempt(attempts, a("A","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("A","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("A","COUPON_VALIDITY",
            Status.PASS,4,4,null));

        putAttempt(attempts, a("B","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("B","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        // B COUPON_VALIDITY has no current-run attempt.

        putAttempt(attempts, a("C","FIELD_COMPLETENESS",
            Status.FAIL,3,4,"CUSTOMER_ID_MISSING"));
        putAttempt(attempts, a("C","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("C","COUPON_VALIDITY",
            Status.PASS,4,4,null));

        putAttempt(attempts, a("D","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("D","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("D","COUPON_VALIDITY",
            Status.ERROR,null,null,"VALIDATOR_CRASH"));

        putAttempt(attempts, a("E","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("E","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("E","COUPON_VALIDITY",
            Status.UNKNOWN,null,null,"REFERENCE_NOT_FINAL"));

        putAttempt(attempts, a("F","FIELD_COMPLETENESS",
            Status.PASS,4,4,null));
        putAttempt(attempts, a("F","ORDER_UNIQUENESS",
            Status.PASS,4,4,null));

        // Historical PASS: same scope and rule yet different run,
        // cannot replace today's execution.
        putAttempt(attempts, new Attempt(
            "MON-20261119","B","COUPON_VALIDITY",
            "SRC-B-old","v1",Status.PASS,4,4,null,
            Instant.parse("2026-11-19T12:03:00Z")));

        // Literal expected oracle, NEVER calling assess().
        Map<String, Status> expected = Map.ofEntries(
            Map.entry("A|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("A|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("A|COUPON_VALIDITY",Status.PASS),
            Map.entry("B|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("B|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("B|COUPON_VALIDITY",Status.NOT_RUN),
            Map.entry("C|FIELD_COMPLETENESS",Status.FAIL),
            Map.entry("C|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("C|COUPON_VALIDITY",Status.PASS),
            Map.entry("D|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("D|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("D|COUPON_VALIDITY",Status.ERROR),
            Map.entry("E|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("E|ORDER_UNIQUENESS",Status.PASS),
            Map.entry("E|COUPON_VALIDITY",Status.UNKNOWN),
            Map.entry("F|FIELD_COMPLETENESS",Status.PASS),
            Map.entry("F|ORDER_UNIQUENESS",Status.PASS),
            Map.entry(
                "F|COUPON_VALIDITY",Status.NOT_APPLICABLE)
        );

        Map<Status,Integer> counts =
            new EnumMap<>(Status.class);
        for (Status status : Status.values()) {
            counts.put(status, 0);
        }

        Map<String, Map<String,Status>> scopeResults =
            new LinkedHashMap<>();
        int attempted = 0;
        int applicableSlots = 0;
        int oracleMismatches = 0;

        for (Scope scope : scopes) {
            Map<String, Status> ruleStatuses =
                new LinkedHashMap<>();

            for (Rule rule : rules) {
                Key key = new Key(
                    run.id(), scope.id(), rule.id());
                Attempt evidence = attempts.get(key);

                boolean ruleApplies = applicable(scope, rule);
                if (ruleApplies) {
                    applicableSlots++;
                    if (evidence != null) {
                        attempted++;
                    }
                }
                Status actual =
                    assess(scope, rule, run, evidence);
                String slotKey =
                    scope.id() + "|" + rule.id();

                if (actual != expected.get(slotKey)) {
                    oracleMismatches++;
                }
                ruleStatuses.put(rule.id(), actual);
                counts.merge(actual, 1, Integer::sum);

                System.out.printf(
                    "%s %-19s %s%n",
                    scope.id(), rule.id(), actual);
            }
            scopeResults.put(scope.id(), ruleStatuses);
        }

        // Scope gates must match a second independent oracle.
        Map<String,String> expectedRelease = Map.of(
            "A","PASS_RELEASE",
            "B","BLOCKED_NOT_RUN",
            "C","BLOCKED_QUALITY_FAIL",
            "D","BLOCKED_CHECK_ERROR",
            "E","BLOCKED_UNKNOWN_REFERENCE",
            "F","PASS_RELEASE"
        );

        int releasableScopes = 0;
        for (Scope scope : scopes) {
            String actualRelease =
                release(scopeResults.get(scope.id()));
            check(actualRelease.equals(
                expectedRelease.get(scope.id())),
                "Incorrect scope gate for " + scope.id());
            if ("PASS_RELEASE".equals(actualRelease)) {
                releasableScopes++;
            }
            System.out.println(
                "SCOPE_GATE " + scope.id()
                + " = " + actualRelease);
        }

        check(expected.size() == 18, "Oracle slot count");
        check(scopeResults.size() == 6, "Scope count");
        check(scopes.size() * rules.size() == 18,
            "Expected check slots");
        check(attempts.size() == 17,
            "Current 16 + historical 1 attempts");
        check(applicableSlots == 17, "Applicable slots");
        check(attempted == 16, "Attempted slots");
        check(oracleMismatches == 0, "Oracle mismatches");

        check(counts.get(Status.PASS) == 13, "PASS");
        check(counts.get(Status.FAIL) == 1, "FAIL");
        check(counts.get(Status.NOT_RUN) == 1, "NOT_RUN");
        check(counts.get(Status.ERROR) == 1, "ERROR");
        check(counts.get(Status.UNKNOWN) == 1, "UNKNOWN");
        check(counts.get(Status.NOT_APPLICABLE) == 1,
            "NOT_APPLICABLE");

        int decisive =
            counts.get(Status.PASS) + counts.get(Status.FAIL);
        check(decisive == 14, "Decisive outcomes");
        check(releasableScopes == 2, "Releasable scopes");

        check(percent(16,17).compareTo(
            new BigDecimal("94.12")) == 0,
            "Execution coverage");
        check(percent(14,17).compareTo(
            new BigDecimal("82.35")) == 0,
            "Decisive coverage");
        check(percent(13,17).compareTo(
            new BigDecimal("76.47")) == 0,
            "Strict PASS coverage");
        check(percent(13,14).compareTo(
            new BigDecimal("92.86")) == 0,
            "Verified-only PASS rate");

        check(
            scopeResults.get("B").get("COUPON_VALIDITY")
                == Status.NOT_RUN,
            "Historical PASS must not satisfy current run");

        // Mutation-style assertions without altering the base fixture.
        Scope scopeA = scopes.get(0);
        Rule coupon = rules.get(2);
        Attempt aCoupon = attempts.get(
            new Key(CURRENT_RUN,"A","COUPON_VALIDITY"));
        Attempt stale = new Attempt(
            aCoupon.runId(), aCoupon.scopeId(),
            aCoupon.ruleId(), "SRC-A-old",
            aCoupon.ruleVersion(), Status.PASS,
            4,4,null,DONE);
        check(assess(scopeA,coupon,run,stale)
                == Status.STALE_EVIDENCE,
            "Stale PASS must be rejected");

        Rule complete = rules.get(0);
        Attempt falsePass = new Attempt(
            CURRENT_RUN,"A","FIELD_COMPLETENESS",
            "SRC-A-v1","v1",Status.PASS,
            3,4,null,DONE);
        check(assess(scopeA,complete,run,falsePass)
                == Status.INVALID_EVIDENCE,
            "Contradictory PASS metrics");

        Run unfinished = new Run(
            CURRENT_RUN,START,CUTOFF,false);
        Scope scopeB = scopes.get(1);
        check(
            assess(scopeB,coupon,unfinished,null)
                == Status.PENDING,
            "Not-yet-final run must not be NOT_RUN");

        System.out.println("EXPECTED_SLOTS=18");
        System.out.println("APPLICABLE_SLOTS=17");
        System.out.println("ATTEMPTED=16 DECISIVE=14");
        System.out.println("PASS=13 FAIL=1 NOT_RUN=1");
        System.out.println(
            "ERROR=1 UNKNOWN=1 NOT_APPLICABLE=1");
        System.out.println(
            "EXECUTION_COVERAGE="
            + percent(16,17) + "%");
        System.out.println(
            "STRICT_PASS_COVERAGE="
            + percent(13,17) + "%");
        System.out.println(
            "VERIFIED_ONLY_PASS="
            + percent(13,14) + "%");
        System.out.println("ORACLE_MISMATCHES=0");
        System.out.println("RELEASABLE_SCOPES=2/6");
        System.out.println(
            "PRODUCT_GATE=BLOCKED_MIXED_CAUSES");
    }
}
~~~

### 8.2. Expected Output

The first block prints **18 slot outcomes** matching Section 4's matrix. Scope gate lines:

~~~text
SCOPE_GATE A = PASS_RELEASE
SCOPE_GATE B = BLOCKED_NOT_RUN
SCOPE_GATE C = BLOCKED_QUALITY_FAIL
SCOPE_GATE D = BLOCKED_CHECK_ERROR
SCOPE_GATE E = BLOCKED_UNKNOWN_REFERENCE
SCOPE_GATE F = PASS_RELEASE
~~~

Summary:

~~~text
EXPECTED_SLOTS=18
APPLICABLE_SLOTS=17
ATTEMPTED=16 DECISIVE=14
PASS=13 FAIL=1 NOT_RUN=1
ERROR=1 UNKNOWN=1 NOT_APPLICABLE=1
EXECUTION_COVERAGE=94.12%
STRICT_PASS_COVERAGE=76.47%
VERIFIED_ONLY_PASS=92.86%
ORACLE_MISMATCHES=0
RELEASABLE_SCOPES=2/6
PRODUCT_GATE=BLOCKED_MIXED_CAUSES
~~~

Scope B's **old PASS evidence** is stored yet excluded from the `CURRENT_RUN` key lookup, so B coupon stays **`NOT_RUN`**. Java never uses prior-day executions to backfill today's unexecuted slots.

### 8.3. Separating Data PASS from Java Test Suite PASS

In the fixture, scope C expects **FAIL** and D expects **ERROR**. When the inspector classifies accurately and all assertions succeed, **the Java test suite PASSes**, even though **the data product is blocked from release**.

To test mutations, assert that replacing A coupon's `source_snapshot` with an older one **no longer yields PASS**—the code asserts `STALE_EVIDENCE`. Similarly, a PASS claiming 3/4 asserts `INVALID_EVIDENCE`.

### 8.4. Limitations of the Java Illustration

- Attempt data consists of **literal fixtures**, not proof of running a live coupon validator.
- The code iterates 18 slots from a known catalog and scope list; live systems read inventories from **authoritative schedulers and source manifests**.
- Only one terminal attempt exists per run/scope/rule; production must handle **retries, race conditions, duplicate attempts, and late results**.
- Persistence, authentication, and publication APIs are omitted.
- A status Map alone does not enforce exactly-once processing of business events; processing idempotency is a separate problem.
- Rules assume 100% thresholds. Schema/rule changes require versioned comparators and updated oracles.
- Controls require **data reference maturity**, not merely job-emitted status; if a checker returns PASS while references are not FINAL, the pipeline must reject that evidence.
- **Percentages calculate only when eligible denominators > 0**; `percent` actively rejects zero denominators.

## 9. Defining Metric Contracts for Check Monitoring

### 9.1. Metrics That Must Not Be Merged

| Metric | Numerator / Denominator | Fixture | Meaning |
|---|---|---|---|
| **`EXPECTED_CHECK_SLOTS`** | Expected `rule × scope` count | 18 | Inventory completeness |
| **`APPLICABLE_CHECK_SLOTS`** | Expected slots minus approved N/A | 17 | Denominator for checks required to run |
| **`EXECUTION_COVERAGE`** | Attempted slots / applicable | 16/17 = 94.12% | Did checkers attempt to run? |
| **`DECISIVE_OUTCOME_COVERAGE`** | `(PASS + FAIL)` / applicable | 14/17 = 82.35% | How many rules reached a quality verdict? |
| **`STRICT_PASS_COVERAGE`** | PASS / applicable | 13/17 = 76.47% | How many rules proved passing data? |
| **`VERIFIED_ONLY_PASS_RATE`** | PASS / `(PASS + FAIL)` | 13/14 = 92.86% | Pass share among decided checks |
| **`NOT_RUN_RATE`** | `NOT_RUN` / applicable | 1/17 ≈ 5.88% | Overdue missing attempts |
| **`ERROR_RATE`** | `ERROR` / applicable | 1/17 ≈ 5.88% | Checker crashes |
| **`UNKNOWN_RATE`** | `UNKNOWN` / applicable | 1/17 ≈ 5.88% | Missing evidence / unfinalized references |
| **`DATA_FAIL_RATE`** | `FAIL` / applicable | 1/17 ≈ 5.88% | Genuine quality violations |
| **`NOT_APPLICABLE_RATE`** | N/A / expected slots | 1/18 ≈ 5.56% | Justified inapplicable rules |
| **`SCOPE_RELEASE_RATE`** | Passing scopes / expected scopes | 2/6 ≈ 33.33% | Releasable scopes |

**A falling `NOT_RUN_RATE` is not automatically good news** if `NOT_RUN` simply shifted into `ERROR` or `UNKNOWN`. Watch the full status distribution alongside **execution/decisive coverage**.

### 9.2. Dedicated Freshness Signals for PASS Results

Track additionally:

- **`LAST_PASS_AT`**: most recent accepted real PASS.
- **`LAST_VALID_EXECUTION_AT`**: most recent valid outcome.
- **`EXPECTED_RUN_CUTOFF`** and **`CHECK_DELAY_SECONDS`**.
- **`RESULT_AGE_SECONDS`**: measured relative to observation time, never mixed with data event-time lag.
- **`SNAPSHOT_MATCH`** and **`RULE_VERSION_MATCH`** per slot.
- **`DEADLINE_MISS_COUNT`**: slots lacking terminal outcomes past SLA.
- **`ALERT_ACK_AGE`**: time elapsed without owner acknowledgment.

**Yesterday's PASS** holds historical value yet **cannot certify today's data**, absent an explicit **reuse/freshness window contract** where source/snapshot remained unchanged.

### 9.3. Single-Screen Dashboard Example

~~~text
DATA PRODUCT: Paid orders / Coupon campaigns
EVALUATION RUN: MON-20261120  (FINAL)
RULESET: v1

Scope   Complete  Unique  Coupon      Release
A       PASS      PASS    PASS        PASS
B       PASS      PASS    NOT_RUN     BLOCKED
C       FAIL      PASS    PASS        BLOCKED
D       PASS      PASS    ERROR       BLOCKED
E       PASS      PASS    UNKNOWN     BLOCKED
F       PASS      PASS    N/A         PASS

Total expected slots       18
Applicable slots           17
Attempted                  16
Decisive                    14
PASS                        13
FAIL                         1
NOT_RUN                      1
ERROR                        1
UNKNOWN                      1
NOT_APPLICABLE               1

Execution coverage       94.12%
Decisive coverage        82.35%
Strict PASS coverage     76.47%
Product release          BLOCKED_MIXED_CAUSES
~~~

**Never paint scope B green because `FAIL_count=0`.** Where UI uses color, separate PASS visually from **no check data**, and always render text labels rather than relying solely on color.

## 10. Alerting and Incident Response Matched to Root Cause

### 10.1. Missing Checks Are Control Failures, Not Automatically Data Defects

Checks run on a schedule—e.g., **run cutoff 12:05 UTC**—and need their own SLAs. Past cutoff, if expected slot B coupon has no current attempt, fire:

~~~text
alert_id          CHECK_EXECUTION_MISSING
run_id            MON-20261120
scope             B
rule_id           COUPON_VALIDITY
rule_version      v1
source_snapshot   SRC-B-v1
expected          true
applicable        true
current_attempt   ABSENT
prior_pass        2026-11-19 (not usable)
deadline          2026-11-20T12:05:00Z
verdict           NOT_RUN
owner             scheduler / data-platform
release           BLOCKED_NOT_RUN
~~~

**Do not set `quality_failed=true`** for B merely because the checker never ran. Emit `quality_unverified=true` and `monitoring_execution_missing=true`. When reruns succeed, write a **lineage-linked evaluation revision** rather than erasing the historical record that B went unchecked at the earlier cutoff.

### 10.2. Four Separate Runbooks for Four Root Causes

| Scope & Alert | Owning Team | Initial Step | Recovery Criterion |
|---|---|---|---|
| **B: `NOT_RUN`** | Scheduler/platform owner | Check DAG, schedule, quotas, permissions, missing partitions | Re-run rule v1 on `SRC-B-v1`, record valid attempt, recompute gate |
| **C: `FAIL`** | Producer/data owner | Trace order C03 missing `customer_id`, check schema/lineage | Verified source correction; re-run on updated source |
| **D: `ERROR`** | DQ checker/platform owner | Inspect `VALIDATOR_CRASH`, dependencies, deployments | Checker completes cleanly with valid metric/denominator |
| **E: `UNKNOWN`** | Coupon registry owner | Check watermark, snapshot/cutoff, reference maturity | Reference FINAL; re-evaluate rule on finalized snapshot |
| **F: `NOT_APPLICABLE`** | Contract/data-product owner | Confirm `coupon_enabled=false` | Retain N/A if contract holds; alert on scope drift |

Avoid any blanket “auto-fix all” job filling PASS into B/D/E. While quality remains unproven, **hold product release** if contracts require full coverage.

### 10.3. Alert Handling Flow

~~~mermaid
flowchart TD
    A["Monitor receives expected slot"] --> B{"Applicability verified?"}
    B -->|Inapplicable| NA["Record N/A + reason + version"]
    B -->|Applicable| C{"Past deadline?"}
    C -->|No| P["PENDING / RUNNING + ETA"]
    C -->|Yes| D{"Current evidence exists?"}
    D -->|No| NR["Alert NOT_RUN to scheduler owner"]
    D -->|Yes| E{"Evidence valid and matches snapshot?"}
    E -->|No| S["Alert STALE / INVALID_EVIDENCE"]
    E -->|Yes| F{"Attempt outcome?"}
    F -->|ERROR| ER["Alert CHECKER_ERROR to platform"]
    F -->|UNKNOWN| U["Alert DEPENDENCY_PENDING to source owner"]
    F -->|FAIL| FL["Alert DQ_FAIL to data owner"]
    F -->|PASS| PS["Record PASS + metric + lineage"]
    NR --> G["Update release gate"]
    S --> G
    ER --> G
    U --> G
    FL --> G
    PS --> G
    NA --> G
~~~

One outage can trigger many alerts. **Group by `run/scope/source/root cause`** rather than firing thousands of pages when one slow registry causes thousands of `UNKNOWN`s.

### 10.4. Suggested Escalation Tiers by Business Impact

| Situation | Illustrative Level | Rationale |
|---|---|---|
| Required critical check `NOT_RUN` past deadline | HIGH | Zero proof data meets standards |
| Checker `ERROR` across multiple scopes | HIGH/CRITICAL | Widespread loss of control visibility |
| End-of-period financial data `FAIL` | CRITICAL/BLOCK | Verified business data violation |
| `UNKNOWN` within allowed lateness | MEDIUM/PENDING | Source incomplete, tracking SLA |
| `UNKNOWN` past reference SLA | HIGH | Unable to reach timely verdict |
| `STALE_EVIDENCE` / wrong `rule_version` | HIGH | Old PASS may create false-green dashboard |
| Unexpected spike in `NOT_APPLICABLE` post-deploy | HIGH | Rules may be disabled or scope drifted |
| Strict PASS rises while coverage drops | HIGH | Harder checks may be getting dropped |
| PASS with numerator 3 and denominator 4 | HIGH | Self-contradicting evidence |

Severities require contract and impact approval. **Never trigger alerts solely on `FAIL_count > 0`.** When all checkers halt, `FAIL_count` stays 0 while monitoring-outage alerts must fire immediately.

### 10.5. When the Scheduler Drops a Check

1. Reconcile **expected inventory** against the scheduler, not execution logs alone.
2. Check scheduler heartbeats, DAG states, queue lags, workers, permissions, and quotas.
3. Confirm source snapshot **`SRC-B-v1`** is sealed and aligned to cutoff.
4. Once run is FINAL, preserve **`NOT_RUN`** and incident record; retries create a new attempt/evaluation revision.
5. Bind retries to the same **logical check slot** or `supersedes` link without duplicating expected slots.
6. If retry returns PASS, record **`evaluated_at`, `rule_version`, snapshot, and owner**.
7. If the snapshot changed between attempts, never apply the new source's PASS retroactively to the old run.
8. Notify consumers whenever holding data threatens downstream SLAs.

**An HTTP-level retry success never proves the rule processed the right data.** Inspect metrics and lineage.

### 10.6. When the Checker Crashes

Scope D failed with **`VALIDATOR_CRASH`**. Persist:

~~~text
attempt_id / run_id / scope_id / rule_id
started_at / error_at
stack_trace_reference / error_code
source_snapshot_id / rule_version
failure_stage=VALIDATION_ENGINE
retry_count / next_retry_at
owner / incident_id
result=ERROR
~~~

Never record numerator=0, denominator=4 and present it as FAIL when the checker **failed to finish**. Never infer PASS from `FAIL_count=0`.

If a checker processed half the rows and crashed, never treat a partial count as 4/4. Accepting partial metrics requires explicit **`partial=true`, eligible population, observed population, and policy**; by default gates hold `ERROR` until completely evaluated.

### 10.7. When the Reference Is Not FINAL

Scope E has coupon data yet an unfinalized registry. Procedure:

- Persist **`UNKNOWN / REFERENCE_NOT_FINAL`**, not `FAIL_COUPON_NOT_FOUND`.
- Record reference watermark, expected source partitions, and deadline.
- Wait for source sealing or a trustworthy snapshot.
- Re-evaluate under the **new reference version**, linking the prior run.
- Once FINAL, emit PASS or FAIL per real data.
- Past SLA, escalate rather than quietly flipping `UNKNOWN` to PASS.

**`UNKNOWN` signifies insufficient evidence**, neither healthy data nor proven bad data.

## 11. Protecting History and Monitoring System Integrity

### 11.1. Never Rewrite History When Monitoring Recovers

At cutoff 12:05, scope B was `NOT_RUN`. At 12:10, a rerun PASSed. Keep both facts:

~~~text
evaluation_run_id=MON-20261120
as_of=12:05 UTC
scope=B
rule=COUPON_VALIDITY
status=NOT_RUN
publication=BLOCKED

revision_run_id=MON-20261120-R2
as_of=12:10 UTC
scope=B
rule=COUPON_VALIDITY
status=PASS
supersedes=MON-20261120
source_snapshot=SRC-B-v1
rule_version=v1
~~~

Both are true **as of their respective timestamps**. Overwriting `NOT_RUN` with PASS without a revision destroys the explanation for why publication was held at 12:05.

### 11.2. Late Check Events Differ from Late Business Data

Two latency classes:

1. **Data timeliness:** `event_at` to `source_received_at` or `processing_at`.
2. **Check execution timeliness:** `expected_check_due_at` to `check_finished_at` and `evidence_ingested_at`.

An order arriving on time whose check runs 30 minutes late is a monitoring issue; a check running on time over missing data is a DQ issue. Monitor both. Post-cutoff attempts constitute **`LATE_EVIDENCE`**, governed by revision policies rather than silent status flips.

### 11.3. Heartbeats Cannot Substitute for Check Results

A minute-by-minute heartbeat only proves a worker process is alive, **not that rules completed**. A DAG reporting SUCCESS may have processed **only partitions present in input**, completely skipping expected partitions that delivered zero data.

Verify independently:

- **Scheduler liveness:** did jobs trigger on schedule?
- **Execution completeness:** were all expected `scope × rule` slots covered?
- **Evidence integrity:** do run/snapshot/version and denominators align?
- **Quality outcome:** did the eligible population PASS or FAIL?
- **Publication gate:** may downstream consume the output?

A system can boast 100% scheduler uptime while **checking only 60% of expected data** due to a broken inventory.

### 11.4. Audit Fields Needed to Reproduce a Run

~~~text
evaluation_run_id / revision_run_id / supersedes_run_id
rule_id / rule_version / metric_id / metric_version
dataset_id / source_system / tenant_id / scope_id
expected_scope_manifest_id / check_inventory_version
expected_rows / expected_check_slots / applicable_slots
source_snapshot_id / source_watermark / source_final
reference_snapshot_id / reference_watermark / reference_final
check_due_at / started_at / cutoff_at / finished_at
attempt_id / retry_number / attempt_status / error_code
numerator / denominator / threshold / eligible_population
effective_status / reason_code / applicability_reason
scheduler_trace_id / job_log_pointer / evidence_checksum
owner / incident_id / alert_state / next_retry_at
scope_release_gate / product_gate / published_at
~~~

Never leak PII into alerts. Prefer **pointers, IDs, ACLs, and retention policies** over verbose raw record logging.

### 11.5. What If the Manifest Omits a Scope?

If the expected scope manifest lists only **A, C, D, E, F** and omits B, CROSS JOIN generates only 15 slots. B `NOT_RUN` vanishes from the denominator; dashboards appear to “improve” while **control coverage drops**.

Hence verify the **expected scope/partition/file inventory** from an independent source before generating rule slots. Never derive expected scopes via `DISTINCT` on arrived records or attempts.

### 11.6. What If `expected_rows=0`?

When a FINAL manifest confirms a scope truly has zero data:

- **`NOT_APPLICABLE`** if the rule contract waives checks on an empty eligible population.
- **`PASS`** only if an **empty-data rule executed** and verified that “zero data” complies with the rule.
- **`UNKNOWN`** while source is not FINAL.
- **`FAIL_MISSING_SOURCE`** if the manifest expected data yet zero arrived.

Never infer **`0 rows → 0 failures → all PASS`**. Zero-denominator metrics require **`N/A` / `EMPTY_EXPECTED` / `UNKNOWN`** per contract—never forced 100%.

### 11.7. When All Six Dashboard Dimensions Look Green

If a product mandates completeness, validity, accuracy, consistency, uniqueness, and timeliness, maintain a **rule inventory covering every dimension** at matching version/time/scope with zero missing slots.

The three fixture rules illustrate completeness, uniqueness, and coupon validity alone. They never justify claiming accuracy and timeliness **were verified and passed**.

**Never compute an overall quality score solely across executed checks** when inventory slots are missing: schedulers skipping hard checks will artificially inflate pass rates among the subset checked.

## 12. Regression Testing and Fault Injection for Check Monitoring

### 12.1. Mandatory Scenario Matrix

| Test Case | Input / Evidence Mutation | Expected |
|---|---|---|
| T01 | A has all 3 attempts, all metrics 4/4 | A **`PASS_RELEASE`** |
| T02 | B coupon lacks current attempt | B **`NOT_RUN`**, BLOCKED |
| T03 | B coupon has PASS from yesterday's run | B **still `NOT_RUN`** |
| T04 | C completeness 3/4 | C **`FAIL`**, routed to data owner |
| T05 | D coupon checker crashes | D **`ERROR`**, never auto-FAILs data |
| T06 | E coupon reference not FINAL | E **`UNKNOWN`**, never PASS |
| T07 | F `coupon_enabled=false` per contract | F coupon **`NOT_APPLICABLE`** |
| T08 | A coupon PASS yet old `source_snapshot` | **`STALE_EVIDENCE`**, blocked |
| T09 | A completeness PASS yet numerator 3/4 | **`INVALID_EVIDENCE`** |
| T10 | B coupon missing attempt, run not FINAL | **`PENDING`**, not yet `NOT_RUN` |
| T11 | Add valid B coupon attempt post-cutoff in revision | Current revision PASS; preserve history `NOT_RUN` |
| T12 | Delete all current attempts | 17 required slots unverified; **never GREEN** |
| T13 | F `coupon_enabled` flips true with no attempt | F coupon becomes **`NOT_RUN`** |
| T14 | E coupon reference becomes FINAL, checker reruns PASS | E may PASS in new run/revision |
| T15 | Scope manifest omits B | **`FAIL_INVENTORY_COVERAGE`**; never look healthier |
| T16 | Checker runs yet denominator=3 vs. expected=4 | **`INVALID_EVIDENCE`** |
| T17 | Checker emits FAIL with `numerator=denominator=4` | **`INVALID_EVIDENCE`**, investigate |
| T18 | Checker emits PASS with old `rule_version` | **`STALE_EVIDENCE`** |
| T19 | Job not yet due per schedule | **`SCHEDULED`/`PENDING`**, not `NOT_RUN` |
| T20 | Individual rules PASS yet mandatory accuracy rule missing from inventory | Insufficient product gate/coverage; never claim all dimensions pass |

These tests guard both **data health** and **monitoring health**. Test not only metric math, but also **when the system is permitted to emit a verdict**.

### 12.2. Testing Total Loss of the Result Table

A vital fault-injection test:

~~~text
Expected check slots = 18
Applicable slots = 17
Current attempts = 0
FAIL from executed checks = 0
PASS from executed checks = 0
N/A by contract = 1

Correct:
  NOT_RUN = 17 (post-cutoff)
  EXECUTION_COVERAGE = 0%
  PRODUCT_GATE = BLOCKED

Incorrect:
  FAIL_COUNT = 0
  DASHBOARD = GREEN
~~~

While the run remains open, missing slots stay `PENDING`—**still never PASS**.

### 12.3. Metamorphic Tests: What Must Never Flip the Verdict?

- **Reordering records** without changing inventory or logical keys → outcomes unchanged.
- **Inserting an old PASS from a prior run** → B's current `NOT_RUN` unchanged.
- **Changing an attempt's `trace_id`** with identical source/version/metric → verdict unchanged.
- **Adding data to another scope** without touching an isolated scope → isolated scope's verdict unchanged.
- **Changing dashboard colors/labels** → data quality verdict and release gate unchanged.

Changes that **must alter the verdict**:
- B receives an accepted contract-compliant current attempt → `NOT_RUN` updates to new outcome.
- A receives a PASS referencing an old source version → `STALE_EVIDENCE`.
- C's source fixes null customer and checker reruns 4/4 → may PASS in subsequent revision.
- F flips to `coupon_enabled` → no longer N/A; requires coupon check.

### 12.4. Oracles Must Be Independent of System Under Test

If a test reads `expected_status` from **`dq_monitor_slot_results`** itself, mapping bugs yield `expected=actual` trivially. Maintain a literal/approved oracle table, compare by `(scope_id, rule_id)` via `FULL JOIN`, and assert total slots equal **18**.

The SQL/Java test suite **PASSes** when it produces **1 FAIL, 1 NOT_RUN, 1 ERROR, 1 UNKNOWN**, because that matches the fixture oracle. Never “clean up fixture data” simply to make CI charts look greener.

### 12.5. Testing Lifecycle Milestones Against SLAs

Tests should inspect not only job completion, but every milestone:

~~~text
11:59 UTC: before start -> SCHEDULED
12:02 UTC: attempt running -> RUNNING
12:05 UTC: finalized, B attempt missing -> NOT_RUN
12:10 UTC: B validly retried -> PASS in revision R2
~~~

For `ERROR`/`UNKNOWN`, monitor **`next_retry_at`** and **reference finalization cutoff**, escalating on SLA breach. Never leave monitoring stuck in `PENDING` indefinitely to suppress alerts.

## 13. Practice Exercises

### Exercise 1 — “Good Data” vs. “Zero Errors”

A dashboard displays `FAIL_count=0` with zero results recorded for today. Can we conclude the data is healthy? What minimum evidence is required?

### Exercise 2 — Distinguishing PASS from NOT_RUN

A scope holds four orders with all `customer_id` fields non-null. `FIELD_COMPLETENESS` was required today, yet the scheduler triggered no attempt. Should the check status be PASS or NOT_RUN? Can inspecting raw data substitute for a contract-compliant attempt?

### Exercise 3 — Counting Inventory and Denominators

There are 6 scopes and 3 rules, with one rule in scope F inapplicable per contract. Compute expected slots, applicable slots, and N/A count.

### Exercise 4 — Counting All Statuses

The fixture has 13 PASS, 1 FAIL, 1 NOT_RUN, 1 ERROR, 1 UNKNOWN, 1 NOT_APPLICABLE. What are total slots, applicable slots, and decisive outcomes?

### Exercise 5 — Execution Coverage vs. Decisive Coverage

Given `applicable=17`, `current attempts=16`, and `decisive PASS+FAIL=14`, compute both ratios. Why do they differ?

### Exercise 6 — Strict Pass vs. Verified-Only Pass

With `PASS=13` and `FAIL=1` out of `applicable=17`, compute strict pass coverage and verified-only pass rate. Is the statement “92.86% of required checks passed” accurate?

### Exercise 7 — Historical PASS on Scope B

B coupon PASSed in `MON-20261119` on `SRC-B-old`, yet lacks an attempt in `MON-20261120` on `SRC-B-v1`. What is the current verdict, and what must the dashboard display?

### Exercise 8 — Checker Crash on Scope D

D coupon has an attempt with `error_code=VALIDATOR_CRASH` and NULL numerator/denominator. Classify as `FAIL_COUPON_INVALID`, `NOT_RUN`, or `ERROR`? Who owns initial triage?

### Exercise 9 — Reference Not FINAL on Scope E

E coupon checker ran, yet the coupon registry is unfinalized. Can every `SAVE10` coupon code be marked PASS? When can `UNKNOWN` transition to a decisive verdict?

### Exercise 10 — Is NOT_APPLICABLE Equal to PASS?

F has `coupon_enabled=false` per contract and zero coupons in raw. Should F coupon be added to `pass_count`? Can F release if its two applicable rules PASS?

### Exercise 11 — Scope-Level Gating

List expected release verdicts for scopes A, B, C, D, E, F per the example table. How many scopes can release?

### Exercise 12 — Product-Level Gating

A product enforces full coverage across all six scopes, yet only A and F pass. Can it publish FINAL with 2/6 scopes? For partial release, what must the contract state?

### Exercise 13 — SQL LEFT JOIN Turned Into INNER JOIN

Why does putting `a.run_id='MON-20261120'` in **`WHERE`** after `LEFT JOIN` hide `NOT_RUN`? Where does that predicate belong?

### Exercise 14 — Empty Results and COALESCE

A query runs `COALESCE(SUM(violations),0)` and treats 0 as GREEN. When does it fail? Suggest a query/metric fix.

### Exercise 15 — Self-Contradicting PASS

An attempt claims `status=PASS` while `numerator=3`, `denominator=4`, and the rule demands 100%. Why reject PASS? What is the normalized status?

### Exercise 16 — Mismatched Source Snapshot

A coupon PASSes 4/4 on `source_snapshot_id=SRC-A-old`, whereas scope expects `SRC-A-v1`. What is the current verdict, and what is required for acceptance?

### Exercise 17 — Run Before Cutoff

B coupon has no attempt at 12:02 when run `MON-20261120` closes at 12:05. Should it emit `NOT_RUN`? Which statuses fit better?

### Exercise 18 — Data Timeliness vs. Check Execution Timeliness

An order arrives on schedule, yet the check job runs 30 minutes late. Which data-quality dimension vs. monitoring concern does this represent? Why measure both lags separately?

### Exercise 19 — Monitoring Health vs. Data Health

Scope C has `FIELD_COMPLETENESS` FAIL at 3/4 while the checker ran normally. How should monitoring health and quality result appear? Why is this not a checker bug?

### Exercise 20 — Invalid Numerator/Denominator

A checker emits PASS with `denominator=3` when the manifest lists 4 eligible orders. What must be verified before threshold checks, and how do we prevent fake PASSes caused by filtering out a bad row?

### Exercise 21 — Post-Seal Source Reference

E's coupon registry finalizes and confirms `SAVE10` valid. Which steps promote `UNKNOWN` to publishable PASS? Can `UNKNOWN` history be erased?

### Exercise 22 — Changing Applicable Scope

A month later, scope F enables `coupon_enabled=true` where F coupon was previously `NOT_APPLICABLE`. If the scheduler has not added the coupon rule yet, what should the verdict become? Why is leaving N/A dangerous?

### Exercise 23 — Lost Scope Inventory

A source sends only scopes A, C, D, E, F; scope B neither arrives in raw nor appears in attempts. If expected scopes derive from raw, what monitoring bug occurs? Which source must be referenced?

### Exercise 24 — Independent Golden Oracle

Why must expected statuses never derive from `dq_monitor_slot_results` itself? Name at least three independent assertions proving monitoring truly catches gaps.

### Exercise 25 — Post-Cutoff Retries

B is `NOT_RUN` at 12:05 and passes on retry at 12:10. How should history be stored? May you overwrite with PASS and claim B passed at 12:05?

### Exercise 26 — Checker Runs Yet Data Fails

If a batch has 17/17 check attempts, 15 PASS, 2 FAIL, and zero ERROR/UNKNOWN/NOT_RUN, what is execution coverage? Is the product eligible for release? Why?

### Exercise 27 — Optimizing Alerting

A delayed coupon registry causes 2,000 scopes to hit `UNKNOWN` at once. How should alerts be grouped to avoid 2,000 tickets, while keeping blast radius visible?

### Exercise 28 — Designing a Metric Contract

Design metric **`CHECK_EXECUTION_COVERAGE`**: grain, expected/applicable denominator, identifying current-run attempts, handling N/A, PENDING, ERROR, STALE, inventory source, cutoff, owner, revision, and dashboard layout.

### Exercise 29 — Empty Population

A partition has zero rows. Should all checks default to PASS because `FAIL_count=0`? Distinguish manifest expecting zero data, manifest expecting data, and unfinalized source.

### Exercise 30 — Covering Six Quality Dimensions

Three fixture rules PASS on scope A. Can you declare completeness, validity, accuracy, consistency, uniqueness, and timeliness **all verified**? What makes an “overall quality score” meaningful?

### Answers and Guidance

1. **No.** `FAIL_count=0` can stem from **zero attempts**. You need expected inventory, current execution coverage, source/version/time metadata, rule results, and release gates.
2. **`NOT_RUN`** if the run is FINAL with no attempt. Raw profiling provides separate context yet never replaces a **contract-compliant checker** or audit PASS.
3. **18 expected**, **17 applicable**, **1 `NOT_APPLICABLE`**.
4. **18 slots**; 17 applicable and **14 decisive** (13 PASS + 1 FAIL).
5. Execution = **16/17 ≈ 94.12%**; decisive = **14/17 ≈ 82.35%**. `ERROR` and `UNKNOWN` had attempts without trustworthy PASS/FAIL verdicts.
6. Strict = **13/17 ≈ 76.47%**; verified-only = **13/14 ≈ 92.86%**. Claiming “92.86% of required checks passed” uses the **wrong denominator**.
7. Current verdict **`NOT_RUN`**. Dashboards must display current run/snapshot, expected slot, deadline, age of last PASS, coverage, and blocker; yesterday's PASS is historical only.
8. **`ERROR`** because the checker started yet crashed. Initial owner is DQ platform/checker, coordinating with dependency owners as needed; do not blame coupon data.
9. **No.** E is **`UNKNOWN / REFERENCE_NOT_FINAL`**. Re-evaluate only after reference is FINAL with a valid attempt; result may be PASS or FAIL.
10. **Never count N/A toward PASS.** F reaches **`PASS_RELEASE`** when **both required applicable checks** PASS and applicability is approved.
11. A `PASS_RELEASE`; B `BLOCKED_NOT_RUN`; C `BLOCKED_QUALITY_FAIL`; D `BLOCKED_CHECK_ERROR`; E `BLOCKED_UNKNOWN_REFERENCE`; F `PASS_RELEASE`. **2/6 scopes** eligible.
12. **Never publish FINAL product-wide** while four scopes are blocked. Partial release contracts must specify coverage, excluded scopes, `PROVISIONAL` labels, expiry/revisions, and consumer impact.
13. Filtering `attempts` in `WHERE` after `LEFT JOIN` drops rows with SQL NULL `a.run_id`, erasing B. Move **`a.run_id` into `ON`** while keeping inventory on the `LEFT` side.
14. Whenever **checks never ran or evidence is NULL**, `SUM` can be NULL and turn into 0. Query **expected slots `LEFT JOIN` current attempts**, classifying `NOT_RUN`/`ERROR`/`UNKNOWN` before counting FAILs.
15. Metric 3/4 breaches the 100% threshold while status claims PASS. Normalized status is **`INVALID_EVIDENCE`**, never PASS.
16. **`STALE_EVIDENCE`**; rerun/reconcile on **`SRC-A-v1`** with the right `rule_version`, cutoff, and valid metrics.
17. **No.** While unfinalized, use **`SCHEDULED`/`PENDING`** or `RUNNING` with a deadline. `NOT_RUN` applies post-cutoff/finalization without an attempt.
18. Data timeliness may PASS while **check execution timeliness** FAILs/breaches SLA. Track `event_at→received_at` and `due_at→finished_at` separately.
19. Monitor **HEALTHY**, quality **FAIL**. The checker worked and caught a missing `customer_id`; primary owner is the source/data owner.
20. Verify **eligible population / manifest `expected_rows=4`, source snapshot, filters, and denominator**. With denominator 3 instead of 4, classify **`INVALID_EVIDENCE`**, not PASS.
21. Record the FINAL reference snapshot, rerun coupon validator on matching source/rule, log numerator/denominator, create an evaluation revision, and recompute gates; **never delete `UNKNOWN` history**.
22. F coupon turns **required applicable**; past cutoff without an attempt it becomes **`NOT_RUN`**. Leaving N/A would hide bad coupons.
23. Generating inventory from raw **drops B**, falsely raising coverage. Use an **independent expected scope/partition manifest** and monitor inventory completeness itself.
24. Sharing faulty logic yields false matches. Use a literal oracle; assert **18 slots**, **13/1/1/1/1/1 statuses**, **B `NOT_RUN` despite prior PASS**, **A/F `PASS_RELEASE`**, and **B/C/D/E blocked**.
25. Keep **12:05 `NOT_RUN` and 12:10 PASS revision** linked via `supersedes`; never edit history to claim PASS at 12:05.
26. Execution = **17/17 = 100%**, yet **2 FAILs mean data fails quality**. Product must BLOCK under a full-coverage contract.
27. Group by **root cause = registry lag, reference snapshot, run/rule/source**, retaining affected scope counts/IDs, duration, severity, SLAs, and owner. One incident with an impact list instead of 2,000 scattered tickets.
28. Grain = `(run_id,scope_id,rule_id,rule_version)`; denominator = expected applicable inventory after approved applicability; numerator = current-run attempts. Exclude N/A and prior PASS; `PENDING` not counted, `ERROR` attempted yet non-decisive, `STALE` tracked separately; store cutoff/owner/revision.
29. Never auto-PASS. **Manifest expecting 0** yields N/A or PASS of an **executed empty-data rule**. Expected > 0 with observed 0 → completeness FAIL; unfinalized source → UNKNOWN.
30. **No.** Three rules do not cover accuracy, consistency, or timeliness under full contracts. You need a **rule catalog across all six dimensions**, verified execution coverage, and versioned weighted scoring without dropping missing rules from denominators.

## 14. Operational Checklist Before Using Check Results for Release

- [ ] Maintain an **independent scope manifest** defining expected datasets/partitions/windows.
- [ ] Maintain a **complete rule inventory**, never inferred solely from executed checks.
- [ ] Assign **`run_id`, `scope_id`, `rule_id`, and `rule_version`** to every slot.
- [ ] Record **source snapshot/version, reference maturity, and evaluation as-of**.
- [ ] Define **applicability** conditions backed by approved sources.
- [ ] Never add **`NOT_APPLICABLE`** into PASS or shrink expected inventory without documented rationale.
- [ ] Distinguish **`SCHEDULED`/`RUNNING`/`PENDING`** from post-cutoff **`NOT_RUN`**.
- [ ] When current attempt is absent, return **`NOT_RUN`**, never auto-filling 0 violations as PASS.
- [ ] Separate **`NOT_RUN`, `ERROR`, `UNKNOWN`, `FAIL`, `STALE_EVIDENCE`**.
- [ ] Enforce validators checking **run/snapshot/`rule_version`/time window** of attempt evidence.
- [ ] When a checker claims PASS despite bad numerator/denominator, return **`INVALID_EVIDENCE`**.
- [ ] Never substitute prior PASS for current results absent an **explicit reuse contract**.
- [ ] Persist **numerator, denominator, eligible population, threshold, and reason**.
- [ ] Report **execution coverage, decisive coverage, and strict pass coverage** independently.
- [ ] Report verified-only pass with its distinct denominator rather than total required check rate.
- [ ] Separate **monitoring health** and **data quality health** on dashboards.
- [ ] Maintain **owners/SLAs/incident routing** for `NOT_RUN`, `ERROR`, `UNKNOWN`, and `FAIL`.
- [ ] Alert when **`NOT_APPLICABLE` spikes unexpectedly or scope manifests shrink**.
- [ ] Run **retries/backfills** against pinned source snapshots with `supersedes` history rather than silent overwrites.
- [ ] Enforce **batch/scope publication gates** blocking FAIL/UNKNOWN/NOT_RUN from FINAL products.
- [ ] Separate **quarantine/diagnostics** for data defects from execution logs for checker errors.
- [ ] Maintain **literal golden oracles, SQL/Java assertions, and mutation/fault tests**.
- [ ] Test **total loss of attempts** to ensure dashboards never turn false-green.
- [ ] Verify the **complete expected 6×3 slots**, not just the 16 current attempt rows.
- [ ] Separate **data timeliness vs. check execution timeliness**.
- [ ] Track **result freshness, `due_at`, `last_valid_execution_at`**, and deadlines.
- [ ] Audit **`rule_version`, `inventory_version`, `applicability_reason`, `source_snapshot`**.
- [ ] Never declare all six quality dimensions PASS without inventory covering **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

**Conclusion:** Data is **verified healthy** only when **applicable checks executed successfully with valid evidence on the right source, version, and timestamp**. An **unexecuted** check is not PASS, nor can an **`ERROR`** checker or **`UNKNOWN`** source certify healthy data. By generating independent expected inventories, `LEFT JOIN`ing current execution evidence, validating freshness/versions/metrics, separating operational states from business verdicts, and enforcing auditable release gates, **DATA_QUALITY** teams prevent “false-green” dashboards when monitoring has silently lost control of data.

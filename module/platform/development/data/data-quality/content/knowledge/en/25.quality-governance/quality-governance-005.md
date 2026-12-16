# Managing Time-Bounded Quality Exceptions and Accountable Owners

## Learning Objectives

After this lesson, learners can:

1. Distinguish **quality defect finding**, **incident**, **exception request**, **conditional risk-acceptance decision**, **temporary mitigation**, and **data publication decision**.
2. Design exceptions with **narrow scope**, **business rationale**, **effective time**, **expiration time**, **accountable owner**, **independent approver**, **risk caps**, and **compensating control evidence**.
3. Delineate **dataset owner, rule owner/data steward, source/pipeline custodian, business risk approver, on-call, and auditor** via RACI and separation of duties.
4. Apply **half-open intervals `[valid_from, expires_at)`**, distinguishing failing-event time, approval time, evaluation time, revocation, expiration, and publication time.
5. Understand why **exceptions never alter numerators/denominators of the six quality dimensions**, never turn a `FAIL` rule into `PASS`, and must not bypass hard gates on critical data.
6. Build a **propose → impact review → approve → monitor → pre-expiry alert → revoke/close/renew via new decision** workflow with immutable evidence and audit.
7. Write **PostgreSQL** managing exception contracts, owner history, rule criticality, 15 findings, and 13 synthetic exception policies; accurately classifying expired, not-yet-effective, revoked, cap-exceeded, missing-evidence, and unapproved cases.
8. Write **Java 17** using `BigDecimal` over the same 15 findings/13 exceptions to reproduce decisions, separating quality measurement from exception eligibility.
9. Build **owner worklists**, pre-expiry alerts, golden test suites, negative tests, audit runbooks, and handling procedures when sources/monitors lack evidence.
10. Apply **DATA_QUALITY** service principles: evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness** via data profiling, rules/metrics, anomalies, defective-record handling, pipeline monitoring, and SQL/Java.

## 1. What Is a Quality Exception and What Is It Not?

In the **Quality Governance** chapter, a **governed quality exception** is an **authorized decision permitting a specific data usage scope to temporarily tolerate a known discrepancy within approved limits, time bounds, and controls**. It is not "turning off a rule to turn dashboards green".

Example: an orders system misses 8/1,000 expected keys in the `NORTH` partition, yet a non-financial operational report may still use the dataset **with a shortfall banner, scope restricted to `NORTH`, capped at max 10 records/1%, an accountable remediation owner, and an expiration deadline**. With sufficient evidence and business approval, restricted usage may be authorized. However:

- The completeness metric for this population **remains `992/1,000 = 99.2%`**, never falsified as 100%.
- Rule `completeness_missing` **still `FAIL`s** for those 8 keys.
- The `ACCEPTED_WITH_EXCEPTION` disposition applies strictly to the **approved consumption purpose**.
- If 11 keys are missing instead of 8, the exception **is no longer eligible** because it breaches the cap of 10.
- If the exception expires, is revoked, its owner becomes invalid, or evidence is not `FINAL`, **usage under the old exception must stop**.
- For critical monetary reconciliation data, an amount mismatch may be an **unwaivable hard gate** excluded from standard exception workflows.

### 1.1. Commonly Confused Concepts

| Concept | Nature | Changes Data Check Outcome? |
|---|---|---|
| **Finding / DQ violation** | Evidence that a rule `FAIL`ed on a record/window/snapshot | No; it is a measurement result |
| **Incident** | Remediation work item with assignee, severity, and SLA | No |
| **Exception request** | Application requesting temporary risk acceptance; holds no authority on its own | No |
| **Approved exception** | Authorized time-/scope-/control-bounded decision | No |
| **Suppression** | Suppressing duplicate notifications or adjusting paging, with audit | No; does not make defects disappear |
| **Quarantine** | Isolating defective records | No; must still count against raw/eligible sources |
| **Compensating control** | Measure limiting impact while root cause remains unfixed | No |
| **Permanent policy change** | Modifying rule standards/definitions with version and approval | May alter future-period evaluation; **not an exception** |
| **Publication approval** | Decision on which data revision consumers may read | Separate from quality measurement |
| **Correction / restatement** | Evidence of source repair and new revision release | May improve metrics upon re-evaluation |

Missing an approver never means an exception is "provisionally approved"; `SUBMITTED` status must remain distinct. An `APPROVED` exception prior to `valid_from` is likewise **not yet in effect**.

### 1.2. Why Must Exceptions Always Be Time-Bounded?

An open-ended waiver causes three dangerous outcomes: turning temporary workarounds into silent standards, removing incentives to fix upstream sources, and leaving consumers unaware that old risks persist. Policy should mandate:

- **Explicit start and end timestamps**, mandatory expiration; never use `NULL expires_at` for temporary exceptions.
- **Review cadence** and accountable owner.
- **Remediation due date**; optionally earlier than expiration.
- **Impact caps** on both count and fraction, aligned to the exact population.
- **Reapproval** if scope, impact, duration, owner, or rule changes.
- **Escalation upon overdue remediation or cap breach**, never auto-renewal.
- **Reproducible evidence trail**: when the decision was granted and on what basis.

## 2. Six Quality Dimensions: Exceptions Must Never Erase Measurements

Every exception must bind to a **rule ID and quality dimension**; never create blanket labels like "this dataset is exempt from all errors".

| Dimension | Illustrative Finding | Exception Terms May Specify | Must Still Measure |
|---|---|---|---|
| **Completeness** | Missing expected order IDs in `NORTH` | Max 10 missing expected keys, ≤1% manifest, permitted operational window | Matched/expected, manifest version, missing IDs |
| **Validity** | Attribute outside enum or bad JSON type | Single specified source/version/field, controlled mapping | Invalid/eligible physical rows, source payload |
| **Accuracy** | Amount diverges from ledger | **Usually forbidden for financial hard gates**; requires separate risk acceptance if legally/governance-permitted | Matched/reference-assessed, reference coverage |
| **Consistency** | Status/amount or FK mismatch | Known partition and record type scope, compensating reconciliation | Consistent/eligible, affected keys |
| **Uniqueness** | Duplicate business key from retry | Bounded duplicate count, verified idempotent downstream | Distinct/physical at exact identity grain |
| **Timeliness** | Data arrives after deadline during transition | Max `X` records/`Y%`, upper lag bound, consumer warning | On-time/eligible, event/ingest clock, backlog |

One finding may violate multiple rules. Therefore **never** sum `invalid + late + duplicate` to assert total distinct bad records without stable IDs and proper scope unions. Nor should incident count serve as affected record count.

### 2.1. Metrics and Exception Eligibility Are Two Separate Layers

For a population of 1,000 expected keys where 992 are observed:

\[
completeness_{\mathrm{raw}}=\frac{992}{1000}=0.992.
\]

The exception caps missing items at max 10 and max 1%:

\[
affected=8\le 10,\qquad
\frac{8}{1000}=0.008\le0.01.
\]

If all other gates pass, the verdict is **a `FAIL` finding temporarily accepted within exception scope**—**never** changing `completeness_raw` from 99.2% to 100%.

Always display **actual quality status**, **exception disposition**, and **publication decision** in three distinct columns. A dataset with a valid exception can still be `BLOCKED` by another critical rule.

### 2.2. Data Defects vs. Insufficient Evidence

- A rule `FAIL` measured with `FINAL` evidence is a **confirmed violation**.
- A rule `UNKNOWN` due to missing manifest/reference is **insufficient evidence**, not 0 errors.
- `ERROR_EVALUATING` is a **measurement failure**, routed to the measurement system and owner.
- `NOT_APPLICABLE` is valid only with a versioned eligibility rule and rationale.
- An `APPROVED` exception must **never** turn `UNKNOWN`/`ERROR` into `ACCEPTED`.

For example, accuracy 39/40 = 97.5% alongside reference coverage 40/50 = 80% must show both rates. Never report "97.5% accurate with exception so treat as 100%" or assume the 10 unreconciled records are valid.

## 3. Accountability Model: Who May Propose, Who May Approve?

### 3.1. Roles in the Exception Lifecycle

| Role | Primary Responsibility | Must Never Decide Alone |
|---|---|---|
| **Dataset/business owner** | Accountable for usage risk, scope, and remediation | Self-approve an exception they proposed without independent oversight |
| **Data steward/rule owner** | Verifies rule meaning, denominators, authoritative sources, and CDEs | Turn a rule `FAIL` into `PASS` outside policy |
| **Source system owner** | Fixes payloads, manifests, and business keys | Approve accepting downstream risk |
| **Technical custodian/on-call** | Maintains pipelines, monitors, replays, quarantine, and evidence | Disable critical guardrails to turn reports green |
| **Business risk approver** | Approves or rejects scope, duration, and residual risk | Approve outside CDE/regulatory authority |
| **Compliance/security/audit** | Reviews SoD, access controls, audits, statutory limits | Replace source operators |
| **Consumer owner** | Acknowledges data limitations and commits to approved usage | Use an exception to publish reports outside approved purpose |

**Requester, accountable owner, and approver** should be stored separately. When the same team or individual holds multiple roles, require a **formal SoD override** via a higher-level approver rather than defaulting to valid.

### 3.2. Example RACI for Missing Order IDs Exception

| Activity | Orders Owner | Source Owner | Steward | Risk Approver | On-Call |
|---|---|---|---|---|---|
| Register finding and scope | A | R | C | I | R |
| Reconcile manifest and risk | A | R | R | C | C |
| Propose time-bounded exception | A/R | C | C | I | I |
| Approve residual risk | R | C | C | **A** | I |
| Apply compensating control | A | R | R | I | R |
| Monitor caps and expiry | A | R | R | I | R |
| Repair source and reconcile | A | R | R | I | R |
| Decide publication/restatement | R | C | C | **A** | I |
| Revoke/close, audit evidence | A | C | R | C | R |

`A` = Accountable, `R` = Responsible, `C` = Consulted, `I` = Informed. RACI is illustrative; production must enforce **exactly one `A` per activity** and prevent exception creators from holding unchecked approval authority.

### 3.3. Ownership History Must Never Be Overwritten

If `customer_profiles` transfers from `team_customer_data` to `team_crm_platform` on Dec 09, an exception approved under the old owner **does not automatically carry the new owner's acceptance**. You must:
1. Verify the owner as-of decision time and the current owner.
2. Record a handover event with acknowledgment.
3. Determine whether scope/controls/residual risk require **recertification**.
4. Never rewrite historical owners in decision audits.
5. If not recertified per policy, fail closed with `OWNER_INVALID/REAPPROVAL_REQUIRED`.

## 4. Exception Contract: Essential Fields

### 4.1. Minimum Exception Record

~~~yaml
exception_id: EX-ORD-001
dataset_id: orders_core
rule_id: completeness_missing
dimension: completeness
affected_scope:
  region: NORTH
  business_purpose: internal_order_operations_dashboard
  eligible_population: expected_order_keys_manifest
request:
  requested_by: team_orders
  submitted_at_utc: "2026-12-07T09:00:00Z"
  reason: source_partition_handover
risk:
  critical_hard_gate: false
  max_affected_keys: 10
  max_affected_fraction: "0.01"
  compensating_control: daily_independent_manifest_reconciliation
  control_attested: true
responsibility:
  accountable_owner: team_orders
  deputy_team: team_data_ops
  data_steward: team_orders_stewards
  risk_approver: team_sales_governance
decision:
  state: APPROVED
  approved_at_utc: "2026-12-07T11:00:00Z"
  valid_from_utc: "2026-12-08T00:00:00Z"
  expires_at_utc: "2026-12-12T00:00:00Z"
  revoked_at_utc: null
  remediation_due_at_utc: "2026-12-11T12:00:00Z"
  review_every_hours: 24
publication_scope: internal_operations_only
evidence:
  rule_version: dq-orders-v7
  policy_version: exception-policy-v1
  manifest_snapshot_id: manifest-orders-20261210
  approval_case_id: RISK-ORD-1207
~~~

This is an **illustrative record**, not a live corporate exception. Thresholds such as 1%, 4-day duration, and 24-hour review cadence are **synthetic exercise policies**, not industry standards.

### 4.2. Scope Keys Must Be Narrow

Identify exceptions by:
- Stable `dataset_id`, not display names.
- `rule_id` and rule/policy versions.
- Appropriate `region/source/partition/business_event_type`.
- `business_purpose` and authorized consumer/data product.
- `valid_from`, `expires_at`.
- `max_affected_rows/keys` and `max_affected_fraction` over the defined population.
- Owner/approver and evidence pointers.
- Unwaivable rules: critical gates, PII/legal constraints.

**Never** create blanket exceptions like "skip all `orders` rules for 30 days". Broad scopes destroy monitoring visibility and residual risk assessment.

### 4.3. Limits Must Not Be Stored as Free Text

If the cap is "max 5 records and 0.5%", persist:
- `max_affected_count = 5`.
- `max_affected_fraction = 0.005`.
- `affected_count` and `eligible_count` at exact grain.
- **Both conditions must hold (`AND`)**, never `OR`.
- Exact boundaries: `affected_count <= 5` **passes**, `affected_count = 6` **breaches**; fraction equal to `0.005` **passes**, strictly greater breaches.

If sample counts shift or conditions are not `FINAL`, never compare caps against rounded percentages.

## 5. Effective Bounds, Evaluation Time, and Retroactive Limits

### 5.1. Half-Open Time Intervals

An `APPROVED` exception is active only when:

\[
valid\_from\le t < expires\_at,
\]

where `t` is the contracted decision timestamp. For example, an exception with `expires_at = 2026-12-10T12:00:00Z` may still be effective at **11:59:59**, yet **at exactly 12:00:00 it is expired**. There is no "silent grace period" past expiration.

Also verify:
- Approved by an authorized party before usage time.
- Not `REJECTED`/`REVOKED`/`CLOSED` as of decision time.
- Scope and risk controls remain valid.
- No unwaivable hard-gate rule applies.
- Owner remains valid, with handover if changed.
- `FINAL` evidence exists for the target window.

### 5.2. Three Clocks That Matter for Exceptions

| Clock | Meaning | Forbidden |
|---|---|---|
| **Finding time / window** | When violating data occurred and rule evaluated | Applying exceptions to defects predating `valid_from` |
| **Decision/publication as-of** | When consumer prepares to read data | Using expired exceptions to authorize new usage |
| **Approval/event log time** | When approved, revoked, handed over, or closed | Backdating approvals to legitimize prior unapproved usage |

Conservative rule for our fixture: **both finding window and decision as-of must fall within the effective interval**. Special workflows for historical restatements (retroactive authorized conditional decisions) require separate policy and audit—never "stretch timestamps" in a dashboard SQL query.

### 5.3. Expiration, Revocation, and Closure Are Three Distinct Cases

- **`EXPIRED`:** past `expires_at`; expires automatically by clock without clicking a button.
- **`REVOKED`:** approver/authority terminates early, typically due to rising risk or broken controls.
- **`CLOSED`:** root cause fixed, re-verified, and record closed—exemption no longer needed.
- **`REJECTED`:** proposal denied from the start.
- **`NOT_YET_EFFECTIVE`:** approved, yet `valid_from` is in the future.

Audit event logs may record statuses, yet **effectiveness at `t`** must be **computed from timestamps, decisions, and controls** rather than trusting a cached `status = ACTIVE` string from yesterday.

### 5.4. Renewal Is Not Editing Dates on the Old Row

Renewal requires a **new decision and new ID/version**, documenting:
1. Current defect counts and evidence.
2. Remediation attempts made and why closure failed.
3. Updated residual risk and consumer impact.
4. Valid compensating controls.
5. Current owner and approver at the new timestamp.
6. Updated scope/expiry/caps.
7. Policy ceiling on maximum duration and escalation approval if exceeded.
8. Link to prior exception via `supersedes_exception_id`.

**Never** overwrite `expires_at` on the old record without retaining the prior version, or past decisions become irreproducible.

## 6. Exception Lifecycle: Request, Approval, Monitoring, and Closure

~~~mermaid
flowchart TD
    A["Confirmed rule FAIL finding"] --> B["Impact & hard-gate assessment"]
    B --> C{"Rule eligible for exception review?"}
    C -->|No| X["BLOCKED: fix source and escalate"]
    C -->|Yes| D["Submit request: scope, owner, TTL, caps, controls"]
    D --> E["Steward/source verify evidence"]
    E --> F{"Independent approver authorized?"}
    F -->|No| R["REJECTED / request revision"]
    F -->|Yes| G["APPROVED decision + immutable audit"]
    G --> H["Becomes effective when valid_from arrives"]
    H --> I["Monitor per finding/snapshot"]
    I --> J{"Expired, revoked, cap exceeded, lost evidence/owner?"}
    J -->|Yes| K["Exception no longer applies; notify/block"]
    J -->|No| L["ACCEPTED_WITH_EXCEPTION for approved scope"]
    K --> M["Correction / re-evaluation / separate reapproval"]
    L --> M
    M --> N["Closure/approval and retain history"]
~~~

### 6.1. Two States Must Be Maintained in Parallel

**Workflow state**: `DRAFT`, `SUBMITTED`, `APPROVED`, `REJECTED`; `REVOKE`/`CLOSE` events carry timestamps/actors. **Runtime eligibility**: not yet effective, active, expired, revoked, cap exceeded, unverified control, invalid owner, or scope mismatch.

Never let frontends infer `APPROVED ⇒ always active`. The decision engine must verify time/scope/evidence/caps **on every evaluation or publication request**, not only at approval time.

### 6.2. Audit Trail Cannot Be Just an `updated_at` Column

Every state transition should capture:
- `exception_id`, prior/new state, actor, approver authority.
- UTC event time and server-recorded time; request correlation ID.
- Rationale, policy/rule/source/manifest/reference versions.
- Before/after scope, caps, owner, TTL, controls.
- Access-controlled evidence checksum/pointer.
- Notifications, escalation/ACKs, downstream publication decisions.
- Superseded/renewed exception ID.
- Signatures/approvals/SoD evidence for high-risk cases.

A current-state table speeds queries, yet only **append-only audit events** answer: "At 10:00 yesterday, under which decision did the system allow data usage?". Persist both **effective time** and **recorded/known time** when corrections occur.

## 7. Risk Policy: What Cannot Be Waived via Standard Workflows?

### 7.1. Hard Gates and Authority Limits

Examples:
- Amount mismatch against authoritative ledger on a financial CDE: **`BLOCKED`**, ineligible for standard exception workflows.
- Missing reference or `FINAL` manifest evidence for financial data: **`HOLD_EVIDENCE`/`BLOCKED`**.
- Breaching statutory, contractual, or personal data boundaries: handled strictly via legal/compliance processes where permitted; dashboard engineers cannot self-approve.
- Unverified dataset owner or overlapping owners: **no valid accountable owner**, so exceptions must not apply.
- Broken compensating control: must **halt exception usage** until control recovers; old approvals do not suffice.

An exception engine must never include an "ignore hard gate" checkbox toggled by the requester. If an organization permits extraordinary executive risk acceptance, enforce explicit policy, authorized approvers, evidence, legality, and audited transactions—separate from routine exceptions.

### 7.2. Evidence-Based Residual Risk Assessment

Evaluate at minimum:
- **Severity/criticality** of data and consumption purpose.
- **Likelihood** of defect and downstream propagation risk.
- **Affected records, monetary exposure, data products/users, time range** (where verifiable).
- **Detectability and time to correction**, rollback viability.
- **Compensating controls**: independent manual reconciliation, consumer banners, partial hold/quarantine.
- **Hard limits** and duration, dependencies on people/sources.
- **Published risk appetite**, never inferred from an aggregate score.

A likelihood × impact matrix helps prioritize, yet **an average risk score must never offset an absolute hard gate**. Track "known residual risk accepted" separately from "data correctness still unresolved".

## 8. Standard Data Model for Exception Operations

| Logical Table | Grain | Role |
|---|---|---|
| `dataset_catalog` | `dataset_id` | Domain, CDE, business purpose |
| `dq_rule_catalog` | `dataset_id × rule_id` | Dimension, hard gate, owner |
| `owner_history` | `dataset_id × [valid_from,valid_to)` | Point-in-time accountable owner |
| `quality_finding` | `finding_id`, linked to snapshot/rule/scope | Raw defect counts and evidence |
| `exception_request` | `exception_id` / version | Scope, cap, TTL, reason, owner, approver |
| `exception_event_log` | `exception_id × audit_event_id` | Decisions, revocations, reapprovals, handovers |
| `exception_disposition` | `finding_id × decision_asof × revision` | Whether exception applies or not |
| `incident` | `incident_id` | Remediation, ACK, SLA, and escalation |
| `publication_decision` | `consumer/product × period × revision` | `APPROVED`/`PROVISIONAL`/`BLOCKED` and authority |

**Never** use `exception_id` as a defective-record ID: one exception can cover a set of findings across hours (within cap and time bounds), while one finding may have multiple `FAIL` reasons. Nor should you count `APPROVED` exceptions as good-quality records.

### 8.1. Defining a Finding in the Example

~~~yaml
finding_id: F01
dataset_id: orders_core
rule_id: completeness_missing
dimension: completeness
region: NORTH
window_start_utc: "2026-12-10T11:00:00Z"
window_end_exclusive_utc: "2026-12-10T12:00:00Z"
evaluated_at_utc: "2026-12-10T12:00:00Z"
affected_count: 8
eligible_count: 1000
evidence_state: FINAL
quality_rule_result: FAIL
exception_evaluation_asof_utc: "2026-12-10T12:00:00Z"
~~~

`F01` has `8/1000 = 0.8%` affected, **not 0.8% completeness**. If the population is expected keys, completeness here is `992/1000 = 99.2%`. Every finding must specify whether the denominator represents keys or physical rows without switching grain during presentation.

## 9. Synthetic Scenario Suite and Golden Dispositions

### 9.1. Scope

Data is **synthetic** and does not represent real exceptions of any company.

- **4 datasets**: `orders_core`, `customer_profiles`, `payments_settlement`, and `inventory_stream`.
- **15 findings** for the same window **`[11:00,12:00)` UTC on 2026-12-10**.
- **13 exception records** testing distinct conditions.
- Decision evaluation timestamp: **2026-12-10 12:00:00 UTC**.
- Contract allows maximum exception duration of **14 days** in the illustrative SQL; production must use organization-approved policies.
- Rule `accuracy_amount_mismatch` on payments is an **unwaivable critical hard gate** in standard workflows.
- `customer_profiles` transferred accountable ownership from `team_customer_data` to `team_crm_platform` at **2026-12-09 00:00 UTC**.
- Every finding has `affected_count > 0`, rule status **`FAIL`**, and `FINAL` evidence except `F11` which is `PENDING`.

### 9.2. Scenario Table and Expected Outcomes

| Finding | Dataset / Rule / Region | Affected | Exception | Golden Disposition at 12:00 |
|---|---|---:|---|---|
| **F01** | `orders` / `completeness_missing` / `NORTH` | 8/1000 | EX001 | **`ACCEPTED_WITH_EXCEPTION`** |
| F02 | `orders` / `completeness_missing` / `SOUTH` | 7/1000 | Out of EX001 scope | **`NO_EXCEPTION_SCOPE`** |
| F03 | `customer` / `timeliness_late` / `SOUTH` | 12/1000 | EX002 expired at 10:00 | **`EXPIRED`** |
| F04 | `payments` / `accuracy_amount_mismatch` / `ALL` | 1/500 | EX003 only `SUBMITTED` | **`HARD_GATE_UNWAIVABLE`** |
| F05 | `inventory` / `validity_unknown_sku` / `SOUTH` | 4/1000 | EX004 revoked at 11:00 | **`REVOKED`** |
| F06 | `orders` / `uniqueness_duplicate` / `SOUTH` | 6/1000 | EX005 cap 5 / 0.5% | **`IMPACT_CAP_EXCEEDED`** |
| F07 | `customer` / `consistency_cross_field` / `NORTH` | 2/1000 | EX006 starts Dec 11 | **`NOT_YET_EFFECTIVE`** |
| **F08** | `inventory` / `timeliness_late` / `NORTH` | 7/1000 | EX007 cap 10 / 0.8% | **`ACCEPTED_WITH_EXCEPTION`** |
| F09 | `customer` / `completeness_missing` / `NORTH` | 4/1000 | No exception | **`NO_EXCEPTION_SCOPE`** |
| F10 | `orders` / `validity_bad_enum` / `NORTH` | 1/1000 | EX008 control unverified | **`CONTROL_NOT_VERIFIED`** |
| F11 | `inventory` / `validity_bad_qty` / `SOUTH` | 2/1000 | EX009, evidence `PENDING` | **`EVIDENCE_NOT_FINAL`** |
| F12 | `customer` / `uniqueness_duplicate` / `SOUTH` | 2/1000 | EX010 still lists old owner | **`OWNER_INVALID`** |
| F13 | `orders` / `validity_missing_zip` / `EAST` | 1/1000 | EX011 expires **at 12:00** | **`EXPIRED`** |
| **F14** | `inventory` / `validity_missing_attr` / `EAST` | **5/1000** | EX012 cap **5 / 0.5%** | **`ACCEPTED_WITH_EXCEPTION`** |
| F15 | `inventory` / `consistency_missing_fk` / `EAST` | 2/1000 | EX013 only `SUBMITTED` | **`DECISION_NOT_APPROVED`** |

**Golden summary:** 15 findings → **3 accepted within exception scope and bounds**, **12 ineligible**. Zero findings flipped from `FAIL` to `PASS`. "Accepted" refers strictly to **restricted usage permission**, not data correctness.

### 9.3. Five Boundary Conditions to Remember

1. **Exact `expires_at`** → expired, due to half-open intervals.
2. **Exact `max_count` and `max_fraction`** → still eligible if no hard gate applies.
3. **As-of prior to `valid_from`** → not yet effective, even when `APPROVED`.
4. **Non-`FINAL` evidence** → exception cannot apply even below cap.
5. **Owner changes during exception window** → must recertify; never silently honor approvals tied to an expired owner.

## 10. PostgreSQL: Building Catalog, Owner History, and Findings Source

### 10.1. Scope, Version, and Execution

Statements use **PostgreSQL 14+** with `TEMP TABLE` and `TEMP VIEW`: run **sequentially within a single SQL session**. Data is synthetic and touches no production tables. Pin a fixed clock for reproducible golden tests:

~~~sql
CREATE TEMP VIEW dq_exc_clock AS
SELECT
  TIMESTAMPTZ '2026-12-10 12:00:00+00'
    AS decision_asof;
~~~

Persist both `finding_window_start/end` and `decision_asof`. Using a live system clock without snapshots/versions makes results vary depending on when you read the report. In production, as-of is a controlled parameter bound to transactions/cutoffs and audits.

### 10.2. Dataset and Rule Catalog

~~~sql
CREATE TEMP TABLE dq_exc_dataset (
    dataset_id TEXT PRIMARY KEY,
    business_domain TEXT NOT NULL,
    criticality TEXT NOT NULL
      CHECK (criticality IN (
          'STANDARD','SENSITIVE','FINANCIAL_CDE'
      ))
);

INSERT INTO dq_exc_dataset VALUES
 ('orders_core','order_operations','STANDARD'),
 ('customer_profiles','customer_domain','SENSITIVE'),
 ('payments_settlement','finance','FINANCIAL_CDE'),
 ('inventory_stream','inventory','STANDARD');

CREATE TEMP TABLE dq_exc_rule (
    dataset_id TEXT NOT NULL
      REFERENCES dq_exc_dataset(dataset_id),
    rule_id TEXT NOT NULL,
    dimension TEXT NOT NULL CHECK (
      dimension IN (
        'completeness','validity','accuracy',
        'consistency','uniqueness','timeliness'
      )
    ),
    rule_version TEXT NOT NULL,
    critical_hard_gate BOOLEAN NOT NULL,
    PRIMARY KEY (dataset_id,rule_id)
);

INSERT INTO dq_exc_rule VALUES
 ('orders_core', 'completeness_missing', 'completeness', 'dq-orders-v7', FALSE),
 ('customer_profiles', 'timeliness_late', 'timeliness', 'dq-customers-v3', FALSE),
 ('payments_settlement', 'accuracy_amount_mismatch', 'accuracy', 'dq-payments-v4', TRUE),
 ('inventory_stream', 'validity_unknown_sku', 'validity', 'dq-inventory-v2', FALSE),
 ('orders_core', 'uniqueness_duplicate', 'uniqueness', 'dq-orders-v7', FALSE),
 ('customer_profiles', 'consistency_cross_field', 'consistency', 'dq-customers-v3', FALSE),
 ('inventory_stream', 'timeliness_late', 'timeliness', 'dq-inventory-v2', FALSE),
 ('customer_profiles', 'completeness_missing', 'completeness', 'dq-customers-v3', FALSE),
 ('orders_core', 'validity_bad_enum', 'validity', 'dq-orders-v7', FALSE),
 ('inventory_stream', 'validity_bad_qty', 'validity', 'dq-inventory-v2', FALSE),
 ('customer_profiles', 'uniqueness_duplicate', 'uniqueness', 'dq-customers-v3', FALSE),
 ('orders_core', 'validity_missing_zip', 'validity', 'dq-orders-v7', FALSE),
 ('inventory_stream', 'validity_missing_attr', 'validity', 'dq-inventory-v2', FALSE),
 ('inventory_stream', 'consistency_missing_fk', 'consistency', 'dq-inventory-v2', FALSE);
~~~

`critical_hard_gate` models rules **ineligible for standard exceptions**. This policy must be enforced via service/DB permissions so requesters cannot flip the flag to `FALSE`.

### 10.3. Effective-Dated Owner History

~~~sql
CREATE TEMP TABLE dq_exc_owner_history (
    dataset_id TEXT NOT NULL
      REFERENCES dq_exc_dataset(dataset_id),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    primary_owner TEXT NOT NULL,
    deputy_team TEXT NOT NULL,
    PRIMARY KEY (dataset_id,valid_from),
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dq_exc_owner_history VALUES
 ('orders_core','2026-01-01 00:00:00+00',NULL,
  'team_orders','team_data_ops'),
 ('customer_profiles','2026-01-01 00:00:00+00',
  '2026-12-09 00:00:00+00',
  'team_customer_data','team_data_ops'),
 ('customer_profiles','2026-12-09 00:00:00+00',NULL,
  'team_crm_platform','team_data_ops'),
 ('payments_settlement','2026-01-01 00:00:00+00',NULL,
  'team_finance_ops','team_payments_sre'),
 ('inventory_stream','2026-01-01 00:00:00+00',NULL,
  'team_inventory_ops','team_data_ops');
~~~

These are **half-open** intervals: from Dec 09 onward, `customer_profiles` belongs to `team_crm_platform`, not the prior team. A PK on `valid_from` alone does not prevent all overlapping owner intervals; verify `owner_matches=1` and use exclusion constraints/service transactions in production.

### 10.4. Findings Table Without Overwriting Rule Results

~~~sql
CREATE TEMP TABLE dq_exc_finding (
    finding_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    region TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    finding_window_start TIMESTAMPTZ NOT NULL,
    finding_window_end TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    affected_count INTEGER NOT NULL,
    eligible_count INTEGER NOT NULL,
    evidence_state TEXT NOT NULL
      CHECK (evidence_state IN (
        'FINAL','PENDING','ERROR_EVALUATING'
      )),
    source_snapshot_id TEXT NOT NULL,
    manifest_snapshot_id TEXT NOT NULL,
    FOREIGN KEY(dataset_id,rule_id)
      REFERENCES dq_exc_rule(dataset_id,rule_id),
    CHECK (finding_window_end>finding_window_start),
    CHECK (evaluated_at>=finding_window_end),
    CHECK (
      eligible_count>0 AND affected_count>0
      AND affected_count<=eligible_count
    )
);

INSERT INTO dq_exc_finding VALUES
 ('F01', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 8, 1000, 'FINAL', 'source-F01', 'manifest-F01'),
 ('F02', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 7, 1000, 'FINAL', 'source-F02', 'manifest-F02'),
 ('F03', 'customer_profiles', 'timeliness_late', 'dq-customers-v3', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 12, 1000, 'FINAL', 'source-F03', 'manifest-F03'),
 ('F04', 'payments_settlement', 'accuracy_amount_mismatch', 'dq-payments-v4', 'ALL', 'financial_settlement', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 500, 'FINAL', 'source-F04', 'manifest-F04'),
 ('F05', 'inventory_stream', 'validity_unknown_sku', 'dq-inventory-v2', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 4, 1000, 'FINAL', 'source-F05', 'manifest-F05'),
 ('F06', 'orders_core', 'uniqueness_duplicate', 'dq-orders-v7', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 6, 1000, 'FINAL', 'source-F06', 'manifest-F06'),
 ('F07', 'customer_profiles', 'consistency_cross_field', 'dq-customers-v3', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F07', 'manifest-F07'),
 ('F08', 'inventory_stream', 'timeliness_late', 'dq-inventory-v2', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 7, 1000, 'FINAL', 'source-F08', 'manifest-F08'),
 ('F09', 'customer_profiles', 'completeness_missing', 'dq-customers-v3', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 4, 1000, 'FINAL', 'source-F09', 'manifest-F09'),
 ('F10', 'orders_core', 'validity_bad_enum', 'dq-orders-v7', 'NORTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 1000, 'FINAL', 'source-F10', 'manifest-F10'),
 ('F11', 'inventory_stream', 'validity_bad_qty', 'dq-inventory-v2', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'PENDING', 'source-F11', 'manifest-F11'),
 ('F12', 'customer_profiles', 'uniqueness_duplicate', 'dq-customers-v3', 'SOUTH', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F12', 'manifest-F12'),
 ('F13', 'orders_core', 'validity_missing_zip', 'dq-orders-v7', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 1, 1000, 'FINAL', 'source-F13', 'manifest-F13'),
 ('F14', 'inventory_stream', 'validity_missing_attr', 'dq-inventory-v2', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 5, 1000, 'FINAL', 'source-F14', 'manifest-F14'),
 ('F15', 'inventory_stream', 'consistency_missing_fk', 'dq-inventory-v2', 'EAST', 'internal_operations', '2026-12-10 11:00:00+00', '2026-12-10 12:00:00+00', '2026-12-10 12:00:00+00', 2, 1000, 'FINAL', 'source-F15', 'manifest-F15');
~~~

Every row in the fixture has at least one affected record, so **raw rule results remain `FAIL`**. `F11` has `PENDING` evidence, so it cannot be temporarily accepted even if an exception policy has enough cap. `source_snapshot_id` and `manifest_snapshot_id` in this demo are synthetic pointers; production requires real versions, checksums, ownership, and reference provenance.

### 10.5. Source Verification Before Deciding

~~~sql
SELECT
    COUNT(*) AS finding_rows,
    COUNT(DISTINCT dataset_id) AS datasets,
    SUM(affected_count) AS affected_rule_observations,
    COUNT(*) FILTER (
      WHERE evidence_state<>'FINAL'
    ) AS nonfinal_findings,
    MIN(finding_window_start) AS first_window_start,
    MAX(finding_window_end) AS last_window_end
FROM dq_exc_finding;
~~~

Expected:

~~~text
finding_rows=15
datasets=4
nonfinal_findings=1
first_window_start=2026-12-10 11:00 UTC
last_window_end=2026-12-10 12:00 UTC
~~~

Total `affected_rule_observations` **does not default to distinct affected business keys**, because each finding describes a separate rule/scope; one record may appear across multiple rules. Computing the union requires stable source IDs at the exact population grain.

## 11. PostgreSQL: Controlled Exception Contracts

### 11.1. Maximum Duration Policy and SoD

In the demo, require `expires_at > valid_from` and **no more than 14 days**. Each record has distinct `accountable_owner`, `risk_approver`, and `requested_by`, plus an approval timestamp. When `APPROVED`, `approved_at` must not be `NULL`; when `SUBMITTED`, `approved_at` must be `NULL`.

~~~sql
CREATE TEMP TABLE dq_exc_policy (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    region TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    workflow_state TEXT NOT NULL
      CHECK (workflow_state IN (
        'SUBMITTED','APPROVED','REJECTED'
      )),
    accountable_owner TEXT NOT NULL,
    risk_approver TEXT NOT NULL,
    submitted_at TIMESTAMPTZ NOT NULL,
    approved_at TIMESTAMPTZ,
    valid_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    closed_at TIMESTAMPTZ,
    max_affected_count INTEGER NOT NULL
      CHECK (max_affected_count>=0),
    max_affected_fraction NUMERIC(10,6) NOT NULL
      CHECK (max_affected_fraction BETWEEN 0 AND 1),
    compensating_control_verified BOOLEAN NOT NULL,
    remediation_due_at TIMESTAMPTZ NOT NULL,
    review_every_hours INTEGER NOT NULL
      CHECK (review_every_hours BETWEEN 1 AND 168),
    risk_case_id TEXT NOT NULL,
    FOREIGN KEY(dataset_id,rule_id)
      REFERENCES dq_exc_rule(dataset_id,rule_id),
    CHECK (expires_at>valid_from),
    CHECK (remediation_due_at>=valid_from AND remediation_due_at<=expires_at),
    CHECK (
      expires_at<=valid_from+INTERVAL '14 days'
    ),
    CHECK (submitted_at<expires_at),
    CHECK (
      (workflow_state='APPROVED' AND approved_at IS NOT NULL)
      OR
      (workflow_state<>'APPROVED' AND approved_at IS NULL)
    ),
    CHECK (
      approved_at IS NULL
      OR approved_at>=submitted_at
    ),
    CHECK (
      approved_at IS NULL
      OR approved_at<=valid_from
    ),
    CHECK (
      revoked_at IS NULL
      OR (
        revoked_at>=valid_from
        AND revoked_at<expires_at
      )
    ),
    CHECK (
      closed_at IS NULL OR closed_at>=valid_from
    ),
    CHECK (accountable_owner<>risk_approver)
);

INSERT INTO dq_exc_policy VALUES
 ('EX001', 'orders_core', 'completeness_missing', 'dq-orders-v7', 'NORTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 10, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX001'),
 ('EX002', 'customer_profiles', 'timeliness_late', 'dq-customers-v3', 'SOUTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_crm_platform', 'team_crm_governance', '2026-12-06 09:00:00+00', '2026-12-06 11:00:00+00', '2026-12-07 00:00:00+00', '2026-12-10 10:00:00+00', NULL, NULL, 20, 0.02, TRUE, '2026-12-09 12:00:00+00', 24, 'RISK-EX002'),
 ('EX003', 'payments_settlement', 'accuracy_amount_mismatch', 'dq-payments-v4', 'ALL', 'financial_settlement', 'team_finance_ops', 'SUBMITTED', 'team_finance_ops', 'team_finance_governance', '2026-12-09 09:00:00+00', NULL, '2026-12-10 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 2, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX003'),
 ('EX004', 'inventory_stream', 'validity_unknown_sku', 'dq-inventory-v2', 'SOUTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', '2026-12-10 11:00:00+00', NULL, 5, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX004'),
 ('EX005', 'orders_core', 'uniqueness_duplicate', 'dq-orders-v7', 'SOUTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-11 00:00:00+00', NULL, NULL, 5, 0.005, TRUE, '2026-12-10 12:00:00+00', 24, 'RISK-EX005'),
 ('EX006', 'customer_profiles', 'consistency_cross_field', 'dq-customers-v3', 'NORTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_crm_platform', 'team_crm_governance', '2026-12-09 09:00:00+00', '2026-12-09 11:00:00+00', '2026-12-11 00:00:00+00', '2026-12-18 00:00:00+00', NULL, NULL, 4, 0.01, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX006'),
 ('EX007', 'inventory_stream', 'timeliness_late', 'dq-inventory-v2', 'NORTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 10, 0.008, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX007'),
 ('EX008', 'orders_core', 'validity_bad_enum', 'dq-orders-v7', 'NORTH', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.002, FALSE, '2026-12-11 12:00:00+00', 24, 'RISK-EX008'),
 ('EX009', 'inventory_stream', 'validity_bad_qty', 'dq-inventory-v2', 'SOUTH', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX009'),
 ('EX010', 'customer_profiles', 'uniqueness_duplicate', 'dq-customers-v3', 'SOUTH', 'internal_operations', 'team_crm_platform', 'APPROVED', 'team_customer_data', 'team_crm_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX010'),
 ('EX011', 'orders_core', 'validity_missing_zip', 'dq-orders-v7', 'EAST', 'internal_operations', 'team_orders', 'APPROVED', 'team_orders', 'team_sales_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-10 12:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-10 06:00:00+00', 24, 'RISK-EX011'),
 ('EX012', 'inventory_stream', 'validity_missing_attr', 'dq-inventory-v2', 'EAST', 'internal_operations', 'team_inventory_ops', 'APPROVED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-07 09:00:00+00', '2026-12-07 11:00:00+00', '2026-12-08 00:00:00+00', '2026-12-13 00:00:00+00', NULL, NULL, 5, 0.005, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX012'),
 ('EX013', 'inventory_stream', 'consistency_missing_fk', 'dq-inventory-v2', 'EAST', 'internal_operations', 'team_inventory_ops', 'SUBMITTED', 'team_inventory_ops', 'team_inventory_governance', '2026-12-09 09:00:00+00', NULL, '2026-12-10 00:00:00+00', '2026-12-12 00:00:00+00', NULL, NULL, 3, 0.003, TRUE, '2026-12-11 12:00:00+00', 24, 'RISK-EX013');
~~~

**Important:** the SQL example performs a basic check that the two team strings differ for SoD; production must verify **real actors, roles/authorities, org reporting lines**, dual approvals when required, and forbid one individual from self-authorizing via two team labels. Constraints also do not block overlapping policies or approvals on critical rules: service-level authorization + transactional enforcement plus view-level checks below are required.

### 11.2. Do Not Create Overlapping Exceptions for the Same Scope

Suppose two policies match the same dataset/rule/region at the same time. Never arbitrarily take `MIN(exception_id)` as the active exception: one may have a cap of 5 and the other 50, silently altering residual risk.

Production requires:
- Exclusion/overlap policy by time/scope/rule version.
- Transactional approval and unique active-exception checks.
- Precedence rules if hierarchy is permitted; never default to wildcard scopes.
- Audit logging when a request is rejected due to scope overlap.

In this demo, every finding has **0 or 1 scope-matching exception**. Negative tests later illustrate `>1`.

**Important pedagogical limitation of the SQL:** `candidate_count` counts all exceptions sharing dataset/rule/version/region/purpose, **without separating versions whose effective intervals are completely disjoint**. In production, renewal workflows creating new IDs must use **temporal candidate resolution** and policy-defined precedence, picking the version effective in the evaluated history while detecting genuine overlaps via interval intersection on `[valid_from, expires_at)`. Never treat two valid, non-overlapping successor exceptions as a conflict merely because they share scope. Keep the `EXPIRED` label distinct when someone tries to use an expired record; never replace it silently with `NO_EXCEPTION_SCOPE`.

### 11.3. Checking Catalog and Basic SoD

~~~sql
SELECT
    exception_id,dataset_id,rule_id,region,
    workflow_state,accountable_owner,risk_approver,
    valid_from,expires_at,revoked_at,
    max_affected_count,max_affected_fraction
FROM dq_exc_policy
ORDER BY exception_id;
~~~

Expected exactly **13 records `EX001`–`EX013`**. Do not assume all 13 are `ACTIVE`: some are `SUBMITTED`, expired, not yet effective, revoked, or have invalid owners/controls.

## 12. PostgreSQL: Eligibility Classifier at Decision Time

### 12.1. Control Ordering and Fail-Closed Principle

A simple JOIN matching dataset/rule names **is insufficient**. Check layers in order:

1. Does the rule have an **unwaivable critical hard gate**?
2. Does the finding have **`FINAL` evidence** and the matching rule implementation version?
3. Is there **exactly one** exception matching dataset/rule/version/region/**business purpose**?
4. Is the decision actually **`APPROVED`**, approved before usage time?
5. Is there exactly one valid owner at decision time, and is the exception's owner still the accountable one?
6. Do both **finding window start and decision as-of** fall within the effective interval?
7. Was it **`REVOKED`** or **`CLOSED`** prior to usage time?
8. Is the compensating control verified active?
9. Do both `affected_count <= max_affected_count` **and** `affected/eligible <= max_affected_fraction` hold?
10. Only after passing all checks does `ACCEPTED_WITH_EXCEPTION` apply.

A production service adds policy/approval authorization, source watermarks, immutable event logs, and race-condition guards; here SQL clearly illustrates the logic across 15 findings.

### 12.2. Joining Exact Exception Scope Without Arbitrary Tie-Breaking

~~~sql
CREATE TEMP VIEW dq_exc_evaluation_base AS
SELECT
    f.finding_id,
    f.dataset_id,
    f.rule_id,
    f.rule_version,
    f.region,
    f.business_purpose,
    f.finding_window_start,
    f.finding_window_end,
    f.evaluated_at,
    f.affected_count,
    f.eligible_count,
    f.evidence_state,
    f.source_snapshot_id,
    f.manifest_snapshot_id,
    r.dimension,
    r.rule_version AS catalog_rule_version,
    r.critical_hard_gate,
    clock.decision_asof,
    matches.candidate_count,
    p.exception_id AS matched_exception_id,
    p.workflow_state AS exception_workflow_state,
    p.accountable_owner AS exception_accountable_owner,
    p.risk_approver,
    p.approved_at AS exception_approved_at,
    p.valid_from AS exception_valid_from,
    p.expires_at AS exception_expires_at,
    p.revoked_at AS exception_revoked_at,
    p.closed_at AS exception_closed_at,
    p.max_affected_count,
    p.max_affected_fraction,
    p.compensating_control_verified,
    p.remediation_due_at,
    p.review_every_hours,
    p.risk_case_id,
    owner_match.owner_count,
    CASE WHEN owner_match.owner_count=1
         THEN owner_match.current_owner END
       AS current_primary_owner,
    f.affected_count::NUMERIC
      /NULLIF(f.eligible_count,0)
       AS observed_affected_fraction
FROM dq_exc_finding AS f
JOIN dq_exc_rule AS r
  ON r.dataset_id=f.dataset_id
 AND r.rule_id=f.rule_id
CROSS JOIN dq_exc_clock AS clock
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS candidate_count,
      MIN(q.exception_id) AS unique_candidate_id
    FROM dq_exc_policy AS q
    WHERE q.dataset_id=f.dataset_id
      AND q.rule_id=f.rule_id
      AND q.rule_version=f.rule_version
      AND q.region=f.region
      AND q.business_purpose=f.business_purpose
) AS matches ON TRUE
LEFT JOIN dq_exc_policy AS p
  ON matches.candidate_count=1
 AND p.exception_id=matches.unique_candidate_id
LEFT JOIN LATERAL (
    SELECT
      COUNT(*) AS owner_count,
      MIN(o.primary_owner) AS current_owner
    FROM dq_exc_owner_history AS o
    WHERE o.dataset_id=f.dataset_id
      AND clock.decision_asof>=o.valid_from
      AND (
          o.valid_to IS NULL
          OR clock.decision_asof<o.valid_to
      )
) AS owner_match ON TRUE;
~~~

Note `MIN(exception_id)` **must never pick a winner when multiple records match**; `p` joins only when `candidate_count=1`. When two exceptions overlap in scope, the view reports **`POLICY_OVERLAP`** rather than letting a looser cap win.

### 12.3. Classification with Explicit Priority Order

~~~sql
CREATE TEMP VIEW dq_exc_decisions AS
SELECT
    x.*,
    CASE
      WHEN x.critical_hard_gate
        THEN 'HARD_GATE_UNWAIVABLE'
      WHEN x.evidence_state<>'FINAL'
        THEN 'EVIDENCE_NOT_FINAL'
      WHEN x.rule_version
           <>x.catalog_rule_version
        THEN 'RULE_VERSION_MISMATCH'
      WHEN x.candidate_count>1
        THEN 'POLICY_OVERLAP'
      WHEN x.candidate_count=0
        THEN 'NO_EXCEPTION_SCOPE'
      WHEN x.exception_workflow_state<>'APPROVED'
        OR x.exception_approved_at IS NULL
        OR x.exception_approved_at>x.decision_asof
        THEN 'DECISION_NOT_APPROVED'
      WHEN x.owner_count<>1
        OR x.exception_accountable_owner
             IS DISTINCT FROM x.current_primary_owner
        THEN 'OWNER_INVALID'
      WHEN x.decision_asof<x.exception_valid_from
        OR x.finding_window_start<x.exception_valid_from
        THEN 'NOT_YET_EFFECTIVE'
      WHEN x.decision_asof>=x.exception_expires_at
        OR x.finding_window_start>=x.exception_expires_at
        THEN 'EXPIRED'
      WHEN x.exception_revoked_at IS NOT NULL
       AND x.exception_revoked_at<=x.decision_asof
        THEN 'REVOKED'
      WHEN x.exception_closed_at IS NOT NULL
       AND x.exception_closed_at<=x.decision_asof
        THEN 'CLOSED'
      WHEN NOT x.compensating_control_verified
        THEN 'CONTROL_NOT_VERIFIED'
      WHEN x.affected_count>x.max_affected_count
        OR x.observed_affected_fraction
             >x.max_affected_fraction
        THEN 'IMPACT_CAP_EXCEEDED'
      ELSE 'ACCEPTED_WITH_EXCEPTION'
    END AS exception_disposition
FROM dq_exc_evaluation_base AS x;
~~~

**Temporal rule:** both `finding_window_start` and `decision_asof` must lie inside the effective interval. Production may also enforce `finding_window_end <= expires_at` to prevent a window from straddling expiration; in this fixture all windows are `[11:00,12:00)`, and `EX011` expires at `12:00`, so `end <= expires_at` passes while **`decision_asof >= expires_at` triggers `EXPIRED`**.

**Reason ordering carries governance meaning.** `F04` has an unapproved `EX003`, yet the highest-priority reason is `HARD_GATE_UNWAIVABLE` because financial rules are ineligible for standard waivers.

### 12.4. Reconciling All Decisions

~~~sql
SELECT
    finding_id,
    dataset_id,
    rule_id,
    region,
    affected_count,
    eligible_count,
    ROUND(100*observed_affected_fraction,2)
      AS affected_pct_for_display,
    evidence_state,
    matched_exception_id,
    current_primary_owner,
    exception_accountable_owner,
    exception_disposition
FROM dq_exc_decisions
ORDER BY finding_id;
~~~

Expected:

~~~text
F01  EX001  ACCEPTED_WITH_EXCEPTION
F02  NULL   NO_EXCEPTION_SCOPE
F03  EX002  EXPIRED
F04  EX003  HARD_GATE_UNWAIVABLE
F05  EX004  REVOKED
F06  EX005  IMPACT_CAP_EXCEEDED
F07  EX006  NOT_YET_EFFECTIVE
F08  EX007  ACCEPTED_WITH_EXCEPTION
F09  NULL   NO_EXCEPTION_SCOPE
F10  EX008  CONTROL_NOT_VERIFIED
F11  EX009  EVIDENCE_NOT_FINAL
F12  EX010  OWNER_INVALID
F13  EX011  EXPIRED
F14  EX012  ACCEPTED_WITH_EXCEPTION
F15  EX013  DECISION_NOT_APPROVED
~~~

**Never** use `ROUND(affected_pct,2)` to evaluate caps. `F14` has `5/1000 = 0.005`, equal to both the 0.5% cap and the count cap of 5; it is accepted because comparison uses `<=`. `F06` has `6/1000 = 0.006`, breaching both count 5 and rate 0.5%, so it is rejected.

### 12.5. Summary Means "Eligibility", Not "DQ Passed"

~~~sql
SELECT
    COUNT(*) AS findings_evaluated,
    COUNT(*) FILTER (
      WHERE exception_disposition='ACCEPTED_WITH_EXCEPTION'
    ) AS temporarily_accepted,
    COUNT(*) FILTER (
      WHERE exception_disposition<>'ACCEPTED_WITH_EXCEPTION'
    ) AS not_covered_by_valid_exception,
    COUNT(*) FILTER (
      WHERE exception_disposition='EXPIRED'
    ) AS expired_findings,
    COUNT(*) FILTER (
      WHERE exception_disposition='NO_EXCEPTION_SCOPE'
    ) AS no_scope_findings
FROM dq_exc_decisions;
~~~

Expected:

~~~text
findings_evaluated=15
temporarily_accepted=3
not_covered_by_valid_exception=12
expired_findings=2
no_scope_findings=2
~~~

**All 15 findings remain persisted as rule `FAIL`**, regardless of 3 temporary acceptances. If computing an aggregate score, numerators/denominators must preserve raw metrics rather than subtracting three accepted findings without publishing a **separate acceptance metric** with its own definition.

### 12.6. Evidence, Caps, and Owners Must Explain Each Verdict

~~~sql
SELECT
    finding_id,
    matched_exception_id,
    exception_disposition,
    affected_count,max_affected_count,
    observed_affected_fraction,max_affected_fraction,
    evidence_state,
    compensating_control_verified,
    current_primary_owner,exception_accountable_owner,
    exception_valid_from,exception_expires_at,
    exception_revoked_at
FROM dq_exc_decisions
WHERE finding_id IN (
  'F01','F05','F06','F08','F10','F11',
  'F12','F13','F14'
)
ORDER BY finding_id;
~~~

The goal is showing **evidence behind the decision** on dashboards/incidents, not just a red/yellow indicator. For `F12`, the table shows current owner **`team_crm_platform`** while the old exception still lists **`team_customer_data`**, prompting handover/reapproval coordination.

## 13. PostgreSQL: Accountable Owners, Deadlines, and Worklists

### 13.1. Worklist by Current Owner and Exception Disposition

~~~sql
SELECT
    current_primary_owner,
    exception_disposition,
    COUNT(*) AS finding_count,
    SUM(affected_count) AS affected_rule_observations
FROM dq_exc_decisions
GROUP BY
    current_primary_owner,exception_disposition
ORDER BY
    current_primary_owner,exception_disposition;
~~~

`affected_rule_observations` is the **count of affected rule/scope observations**, not necessarily distinct keys since findings can overlap identities. Reporting total distinct affected keys requires a record-disposition table and `COUNT(DISTINCT stable_event_id)`.

### 13.2. Exceptions Expiring Within 48 Hours

This is a **review reminder** worklist, not a replacement for per-finding eligibility. An exception can be expiring **while simultaneously exceeding its cap**: alert on both.

~~~sql
SELECT
    p.exception_id,
    p.dataset_id,
    p.rule_id,
    p.region,
    p.accountable_owner,
    p.risk_approver,
    p.expires_at,
    p.expires_at-c.decision_asof AS time_remaining,
    p.remediation_due_at
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.workflow_state='APPROVED'
  AND p.approved_at<=c.decision_asof
  AND p.expires_at>c.decision_asof
  AND p.expires_at<=c.decision_asof
      +INTERVAL '48 hours'
  AND (
    p.revoked_at IS NULL
    OR p.revoked_at>c.decision_asof
  )
  AND (
    p.closed_at IS NULL
    OR p.closed_at>c.decision_asof
  )
ORDER BY p.expires_at,p.exception_id;
~~~

Expected **`EX005`** (expires Dec 11 00:00 UTC) and **`EX001`** (Dec 12 00:00 UTC). `EX005` currently has a finding exceeding its cap, so **`IMPACT_CAP_EXCEEDED`** must alert immediately; upcoming expiration is not the sole trigger.

### 13.3. Overdue or Due-Now Remediations

~~~sql
SELECT
    p.exception_id,
    p.accountable_owner,
    p.remediation_due_at,
    p.expires_at,
    CASE
      WHEN p.remediation_due_at<c.decision_asof
        THEN 'REMEDIATION_OVERDUE'
      WHEN p.remediation_due_at=c.decision_asof
        THEN 'REMEDIATION_DUE_NOW'
      ELSE 'REMEDIATION_NOT_YET_DUE'
    END AS remediation_state
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.workflow_state='APPROVED'
ORDER BY p.remediation_due_at,p.exception_id;
~~~

Source remediation due date and exception expiration **are two separate clocks**. A delayed remediation never extends exception validity. When owners miss commitments, open/escalate incidents or revoke the exception per policy.

### 13.4. Handover/Recertification After Owner Change

~~~sql
SELECT
    d.finding_id,
    d.dataset_id,
    d.matched_exception_id,
    d.exception_accountable_owner,
    d.current_primary_owner,
    d.exception_disposition
FROM dq_exc_decisions AS d
WHERE d.candidate_count=1
  AND (
      d.owner_count<>1
      OR d.exception_accountable_owner
           IS DISTINCT FROM d.current_primary_owner
  )
ORDER BY d.finding_id;
~~~

Expected **`F12`**, linked to `EX010` and the old owner. A good dashboard displays:
- Owner as-of when the exception was approved.
- Current dataset owner.
- Current assignee handling remediation/recertification.
- Handover acknowledgment and approver of the new decision.
- Date the old exception ended, and successor exception ID if approved.

**Never** `UPDATE` `EX010` to the new owner and erase the old owner's trace. Authorized reapproval or handover events must preserve historical decision records.

## 14. PostgreSQL: Boundary Testing, Revocation Behavior, and Anti-Overwrite Checks

### 14.1. At Exact Expiration, It Is No Longer Active

`EX011` expires **2026-12-10 12:00 UTC**, matching `decision_asof`. SQL:

~~~sql
SELECT
    p.exception_id,
    p.valid_from,
    p.expires_at,
    c.decision_asof,
    c.decision_asof>=p.valid_from
      AND c.decision_asof<p.expires_at
      AS effective_at_decision,
    p.expires_at-c.decision_asof AS remaining
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
WHERE p.exception_id='EX011';
~~~

Expected `effective_at_decision = FALSE` and `remaining = 00:00:00`. Using `decision_asof <= expires_at` is a bug: it wrongly honors the exception at the exact instant of expiry.

### 14.2. Exactly at Cap and Just One Record Over Cap

`F14` has affected 5/1,000; `EX012` limits are count 5, rate 0.5%.

~~~sql
SELECT
    f.finding_id,
    f.affected_count,
    p.max_affected_count,
    f.affected_count::NUMERIC/f.eligible_count
      AS affected_fraction,
    p.max_affected_fraction,
    (
      f.affected_count<=p.max_affected_count
      AND f.affected_count::NUMERIC/f.eligible_count
          <=p.max_affected_fraction
    ) AS at_cap_is_allowed,
    (
      f.affected_count+1<=p.max_affected_count
      AND (f.affected_count+1)::NUMERIC/f.eligible_count
          <=p.max_affected_fraction
    ) AS one_more_is_allowed
FROM dq_exc_finding AS f
JOIN dq_exc_policy AS p
  ON p.exception_id='EX012'
WHERE f.finding_id='F14';
~~~

Expected `at_cap_is_allowed = TRUE` and `one_more_is_allowed = FALSE`. Check both count **and** fraction at exact precision. With `eligible = 1000`, rising from 5 to 6 moves affected rate from 0.5% to 0.6%, breaching both caps simultaneously.

### 14.3. A `SUBMITTED` Exception Is Not `APPROVED`

~~~sql
SELECT
    exception_id,workflow_state,
    submitted_at,approved_at
FROM dq_exc_policy
WHERE exception_id IN ('EX003','EX013')
ORDER BY exception_id;
~~~

Both have `approved_at = NULL`. `EX003` also belongs to a critical reconciliation rule, so `F04` receives primary reason **`HARD_GATE_UNWAIVABLE`**; `EX013` belongs to an eligible rule awaiting approval, so `F15` receives **`DECISION_NOT_APPROVED`**.

### 14.4. Dual-Control Principle for Critical Rules

~~~sql
SELECT
    p.exception_id,
    p.dataset_id,p.rule_id,
    r.critical_hard_gate,
    p.workflow_state
FROM dq_exc_policy AS p
JOIN dq_exc_rule AS r
  ON r.dataset_id=p.dataset_id
 AND r.rule_id=p.rule_id
WHERE r.critical_hard_gate
  AND p.workflow_state='APPROVED';
~~~

Expected **0 rows** in the fixture. If any row appears, it is a governance breach **even before** checking finding eligibility. Production must forbid such approvals via system permissions rather than relying solely on post-hoc reporting queries.

### 14.5. Never Pick One Exception When Two Policies Match

Create test data **in a CTE** without writing extra policies to the golden table:

~~~sql
WITH candidates AS (
    SELECT
      exception_id,dataset_id,rule_id,
      rule_version,region,business_purpose
    FROM dq_exc_policy
    WHERE exception_id='EX001'
    UNION ALL
    SELECT
      'EX001-COLLISION'::TEXT,
      dataset_id,rule_id,rule_version,
      region,business_purpose
    FROM dq_exc_policy
    WHERE exception_id='EX001'
)
SELECT
    dataset_id,rule_id,region,business_purpose,
    COUNT(*) AS overlapping_candidate_rows
FROM candidates
GROUP BY
    dataset_id,rule_id,region,business_purpose;
~~~

Expected candidate count = **2**. When a decision engine detects two candidates matching scope/version, it must return **`POLICY_OVERLAP`** instead of picking `MIN/MAX(exception_id)` as authoritative. Production must also compare **effective intervals**, business purposes, and precedence if a valid scope hierarchy exists.

### 14.6. Difference Between Owner As-Of and Owner at Approval

~~~sql
SELECT
    p.exception_id,
    p.accountable_owner AS owner_on_exception,
    h.primary_owner AS owner_at_approval,
    c.decision_asof,
    current_o.primary_owner AS owner_at_decision
FROM dq_exc_policy AS p
CROSS JOIN dq_exc_clock AS c
LEFT JOIN dq_exc_owner_history AS h
  ON h.dataset_id=p.dataset_id
 AND p.approved_at>=h.valid_from
 AND (
     h.valid_to IS NULL
     OR p.approved_at<h.valid_to
 )
LEFT JOIN dq_exc_owner_history AS current_o
  ON current_o.dataset_id=p.dataset_id
 AND c.decision_asof>=current_o.valid_from
 AND (
     current_o.valid_to IS NULL
     OR c.decision_asof<current_o.valid_to
 )
WHERE p.exception_id='EX010';
~~~

Expected:
- `owner_on_exception = team_customer_data`.
- `owner_at_approval = team_customer_data`.
- `owner_at_decision = team_crm_platform`.

Perform **handover/recertification** instead of an unaudited `UPDATE` to `accountable_owner`. If a new record replaces the old exception, issue a new ID, link `supersedes`, and record who accepts residual risk post-handover.

### 14.7. Keep Policy and Finding Populations Immutable

An improper edit such as:

~~~sql
-- DO NOT DO THIS:
-- UPDATE dq_exc_finding
-- SET affected_count=0
-- WHERE finding_id='F01';
~~~

fabricates quality `PASS` and destroys evidence even though eight records were missing. Instead, record events showing:
- Which source correction/revision fixed the issue, and its version?
- Which record IDs were reconciled?
- What were the re-evaluated rule results (new snapshot)?
- Who approved publication?
- When was the old exception `CLOSED`/`REVOKED`?

## 15. Append-Only Audit, Alert Sources, and Race-Condition Prevention

### 15.1. Illustrative Event Log Example

~~~sql
CREATE TEMP TABLE dq_exc_audit_event (
    audit_event_id TEXT PRIMARY KEY,
    exception_id TEXT NOT NULL
      REFERENCES dq_exc_policy(exception_id),
    event_type TEXT NOT NULL,
    actor_team TEXT NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT NOT NULL,
    details JSONB NOT NULL,
    CHECK (recorded_at>=effective_at)
);

INSERT INTO dq_exc_audit_event VALUES
 ('EV001','EX001','SUBMITTED','team_orders',
  '2026-12-07 09:00:00+00',
  '2026-12-07 09:00:00+00',
  'req-orders-001',
  '{"risk_case_id":"RISK-EX001"}'::JSONB),
 ('EV002','EX001','APPROVED','team_sales_governance',
  '2026-12-07 11:00:00+00',
  '2026-12-07 11:00:00+00',
  'approval-orders-001',
  '{"max_count":10,"max_fraction":0.01}'::JSONB),
 ('EV003','EX004','REVOKED','team_inventory_governance',
  '2026-12-10 11:00:00+00',
  '2026-12-10 11:00:00+00',
  'revocation-inventory-004',
  '{"reason":"new_risk_evidence"}'::JSONB),
 ('EV004','EX010','HANDOVER_REVIEW_REQUIRED',
  'team_crm_governance',
  '2026-12-09 00:00:00+00',
  '2026-12-09 00:00:00+00',
  'owner-handover-010',
  '{"from":"team_customer_data",
    "to":"team_crm_platform"}'::JSONB);
~~~

This is only a **partial audit event illustration**. Production must record **all** submit/approve/reject/revoke/close/renew/handover/notify/override events in append-only storage with authorized actors, correlation/idempotency keys, versions, and proper retention. Policy snapshot tables are projections, not replacements for the event ledger.

### 15.2. Why Cron Workers Must Never Auto-Renew Exceptions

A job noticing `expires_at <= NOW()` could:
- Silently add seven days and legitimize a broken source.
- Apply an old approval to new scopes or higher defect counts.
- Overwrite evidence of what held at prior publication times.
- Race against someone who `REVOKED` due to newly discovered risk.
- Ignore changes in owners, controls, or sources.

**Cron jobs may only notify/escalate**; renewal requires **re-evaluation, a new decision, and authority audit**. Clocks can automatically compute `EXPIRED`, never mint new `APPROVED` decisions.

### 15.3. Consistency When Approvers and Consumption Jobs Run Concurrently

Suppose at 11:00 an approver `REVOKES` `EX004`, while a publication worker caches `APPROVED` from 10:30. If the worker fails to check the latest version/decision before publishing at 12:00, it may **fail open**.

Production should implement:
1. Version/ETag/sequence numbers on policy projections and event logs.
2. Server-side `decision_asof` timestamps persisted with every publication request.
3. Transactional reads / compare-and-swap / appropriate isolation to block TOCTOU races.
4. Cache invalidation + conservative TTLs and push notifications for critical revocations.
5. Idempotent outbox/inbox notifications so revoke events are never dropped.
6. Reconciliation jobs detecting publications that occurred after revocation/expiration.
7. Audit records containing: `finding_snapshot_id, exception_id/version, policy_version, decision_asof, decision_reason, actor, approval_case_id`.
8. Alerts when the exception registry is unreachable: **never apply exceptions from stale cached approvals** past the max staleness contract.

**Never** rely solely on a frontend `is_active` boolean check. Runtime decisions at usage time require consistent, verifiable evidence.

### 15.4. Scope Protection via Access Control

- Overview UIs show aggregates/counts and owner teams, never exposing raw PII by default.
- CDEs and sensitive data require role-based access, masking, and auditing.
- Requesters may only propose for authorized datasets; approver authority must be verified server-side.
- Request `business_purpose` must bind to authorized consumers/use cases, not arbitrary strings.
- `critical_hard_gate`, `rule_version`, and timestamps must never be editable client-side.
- Authorization tests must cover cross-dataset access, self-approval, missing deputies, revoked approvers, and expired reviewer grants.
- The learning SQL **does not implement real RBAC**; that is a mandatory production addition.

## 16. Java 17: Exception Decisions by Time, Owner, and Caps

### 16.1. Goal

A Java service can ingest profiling/rule evaluation results, reconcile them against policies, and return dispositions. It must agree with SQL on **scope, half-open duration, SoD/active owner, denominators, precedence, controls, hard gates, and evidence**.

The code below uses the **exact 14 rules, 15 findings, and 13 policies from the PostgreSQL `INSERT`s**; it uses standard Java 17 and `BigDecimal` to avoid rounding before cap comparisons. This is a learning example without authorization, event sourcing, or production connections.

### 16.2. Standalone Program

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class QualityExceptionGovernance {
    static final MathContext MC = MathContext.DECIMAL128;
    static final Instant AS_OF =
        Instant.parse("2026-12-10T12:00:00Z");

    record Rule(
        String dataset,String id,String dimension,
        String version,boolean hardGate
    ) {}

    record Finding(
        String id,String dataset,String rule,String version,
        String region,String purpose,
        Instant windowStart,Instant windowEnd,
        Instant evaluatedAt,int affected,int eligible,
        String evidence,String sourceSnapshot,
        String manifestSnapshot
    ) {}

    record Policy(
        String id,String dataset,String rule,String version,
        String region,String purpose,String requester,
        String workflow,String accountableOwner,
        String riskApprover,
        Instant submittedAt,Instant approvedAt,
        Instant validFrom,Instant expiresAt,
        Instant revokedAt,Instant closedAt,
        int maxCount,BigDecimal maxFraction,
        boolean controlVerified,Instant remediationDueAt,
        int reviewHours,String riskCase
    ) {}

    record Owner(
        String dataset,Instant from,Instant until,
        String primary,String deputy
    ) {
        boolean active(String dataset,Instant at) {
            return this.dataset.equals(dataset)
                && !at.isBefore(from)
                && (until==null || at.isBefore(until));
        }
    }

    record Decision(
        String findingId,String exceptionId,
        String currentOwner,int candidateCount,
        String reason
    ) {}

    static Instant utc(String sqlTime) {
        return sqlTime==null?null:
            Instant.parse(
                sqlTime.replace(' ','T').replace("+00","Z"));
    }

    static void check(boolean ok,String message) {
        if (!ok) throw new IllegalStateException(message);
    }

    static BigDecimal rate(int affected,int eligible) {
        if (eligible==0) return null;
        return BigDecimal.valueOf(affected)
            .divide(BigDecimal.valueOf(eligible),MC);
    }

    static List<Rule> rules() {
        return List.of(
            new Rule("orders_core","completeness_missing","completeness","dq-orders-v7",false),
            new Rule("customer_profiles","timeliness_late","timeliness","dq-customers-v3",false),
            new Rule("payments_settlement","accuracy_amount_mismatch","accuracy","dq-payments-v4",true),
            new Rule("inventory_stream","validity_unknown_sku","validity","dq-inventory-v2",false),
            new Rule("orders_core","uniqueness_duplicate","uniqueness","dq-orders-v7",false),
            new Rule("customer_profiles","consistency_cross_field","consistency","dq-customers-v3",false),
            new Rule("inventory_stream","timeliness_late","timeliness","dq-inventory-v2",false),
            new Rule("customer_profiles","completeness_missing","completeness","dq-customers-v3",false),
            new Rule("orders_core","validity_bad_enum","validity","dq-orders-v7",false),
            new Rule("inventory_stream","validity_bad_qty","validity","dq-inventory-v2",false),
            new Rule("customer_profiles","uniqueness_duplicate","uniqueness","dq-customers-v3",false),
            new Rule("orders_core","validity_missing_zip","validity","dq-orders-v7",false),
            new Rule("inventory_stream","validity_missing_attr","validity","dq-inventory-v2",false),
            new Rule("inventory_stream","consistency_missing_fk","consistency","dq-inventory-v2",false)
        );
    }

    static List<Finding> findings() {
        return List.of(
            new Finding("F01","orders_core","completeness_missing","dq-orders-v7","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),8,1000,"FINAL","source-F01","manifest-F01"),
            new Finding("F02","orders_core","completeness_missing","dq-orders-v7","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),7,1000,"FINAL","source-F02","manifest-F02"),
            new Finding("F03","customer_profiles","timeliness_late","dq-customers-v3","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),12,1000,"FINAL","source-F03","manifest-F03"),
            new Finding("F04","payments_settlement","accuracy_amount_mismatch","dq-payments-v4","ALL","financial_settlement",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,500,"FINAL","source-F04","manifest-F04"),
            new Finding("F05","inventory_stream","validity_unknown_sku","dq-inventory-v2","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),4,1000,"FINAL","source-F05","manifest-F05"),
            new Finding("F06","orders_core","uniqueness_duplicate","dq-orders-v7","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),6,1000,"FINAL","source-F06","manifest-F06"),
            new Finding("F07","customer_profiles","consistency_cross_field","dq-customers-v3","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F07","manifest-F07"),
            new Finding("F08","inventory_stream","timeliness_late","dq-inventory-v2","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),7,1000,"FINAL","source-F08","manifest-F08"),
            new Finding("F09","customer_profiles","completeness_missing","dq-customers-v3","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),4,1000,"FINAL","source-F09","manifest-F09"),
            new Finding("F10","orders_core","validity_bad_enum","dq-orders-v7","NORTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,1000,"FINAL","source-F10","manifest-F10"),
            new Finding("F11","inventory_stream","validity_bad_qty","dq-inventory-v2","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"PENDING","source-F11","manifest-F11"),
            new Finding("F12","customer_profiles","uniqueness_duplicate","dq-customers-v3","SOUTH","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F12","manifest-F12"),
            new Finding("F13","orders_core","validity_missing_zip","dq-orders-v7","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),1,1000,"FINAL","source-F13","manifest-F13"),
            new Finding("F14","inventory_stream","validity_missing_attr","dq-inventory-v2","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),5,1000,"FINAL","source-F14","manifest-F14"),
            new Finding("F15","inventory_stream","consistency_missing_fk","dq-inventory-v2","EAST","internal_operations",utc("2026-12-10 11:00:00+00"),utc("2026-12-10 12:00:00+00"),utc("2026-12-10 12:00:00+00"),2,1000,"FINAL","source-F15","manifest-F15")
        );
    }

    static List<Policy> policies() {
        return List.of(
            new Policy("EX001","orders_core","completeness_missing","dq-orders-v7","NORTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,10,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX001"),
            new Policy("EX002","customer_profiles","timeliness_late","dq-customers-v3","SOUTH","internal_operations","team_crm_platform","APPROVED","team_crm_platform","team_crm_governance",utc("2026-12-06 09:00:00+00"),utc("2026-12-06 11:00:00+00"),utc("2026-12-07 00:00:00+00"),utc("2026-12-10 10:00:00+00"),null,null,20,new BigDecimal("0.02"),true,utc("2026-12-09 12:00:00+00"),24,"RISK-EX002"),
            new Policy("EX003","payments_settlement","accuracy_amount_mismatch","dq-payments-v4","ALL","financial_settlement","team_finance_ops","SUBMITTED","team_finance_ops","team_finance_governance",utc("2026-12-09 09:00:00+00"),null,utc("2026-12-10 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,2,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX003"),
            new Policy("EX004","inventory_stream","validity_unknown_sku","dq-inventory-v2","SOUTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),utc("2026-12-10 11:00:00+00"),null,5,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX004"),
            new Policy("EX005","orders_core","uniqueness_duplicate","dq-orders-v7","SOUTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-11 00:00:00+00"),null,null,5,new BigDecimal("0.005"),true,utc("2026-12-10 12:00:00+00"),24,"RISK-EX005"),
            new Policy("EX006","customer_profiles","consistency_cross_field","dq-customers-v3","NORTH","internal_operations","team_crm_platform","APPROVED","team_crm_platform","team_crm_governance",utc("2026-12-09 09:00:00+00"),utc("2026-12-09 11:00:00+00"),utc("2026-12-11 00:00:00+00"),utc("2026-12-18 00:00:00+00"),null,null,4,new BigDecimal("0.01"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX006"),
            new Policy("EX007","inventory_stream","timeliness_late","dq-inventory-v2","NORTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,10,new BigDecimal("0.008"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX007"),
            new Policy("EX008","orders_core","validity_bad_enum","dq-orders-v7","NORTH","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.002"),false,utc("2026-12-11 12:00:00+00"),24,"RISK-EX008"),
            new Policy("EX009","inventory_stream","validity_bad_qty","dq-inventory-v2","SOUTH","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX009"),
            new Policy("EX010","customer_profiles","uniqueness_duplicate","dq-customers-v3","SOUTH","internal_operations","team_crm_platform","APPROVED","team_customer_data","team_crm_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX010"),
            new Policy("EX011","orders_core","validity_missing_zip","dq-orders-v7","EAST","internal_operations","team_orders","APPROVED","team_orders","team_sales_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-10 12:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-10 06:00:00+00"),24,"RISK-EX011"),
            new Policy("EX012","inventory_stream","validity_missing_attr","dq-inventory-v2","EAST","internal_operations","team_inventory_ops","APPROVED","team_inventory_ops","team_inventory_governance",utc("2026-12-07 09:00:00+00"),utc("2026-12-07 11:00:00+00"),utc("2026-12-08 00:00:00+00"),utc("2026-12-13 00:00:00+00"),null,null,5,new BigDecimal("0.005"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX012"),
            new Policy("EX013","inventory_stream","consistency_missing_fk","dq-inventory-v2","EAST","internal_operations","team_inventory_ops","SUBMITTED","team_inventory_ops","team_inventory_governance",utc("2026-12-09 09:00:00+00"),null,utc("2026-12-10 00:00:00+00"),utc("2026-12-12 00:00:00+00"),null,null,3,new BigDecimal("0.003"),true,utc("2026-12-11 12:00:00+00"),24,"RISK-EX013")
        );
    }

    static List<Owner> owners() {
        return List.of(
            new Owner("orders_core",
                utc("2026-01-01 00:00:00+00"),null,
                "team_orders","team_data_ops"),
            new Owner("customer_profiles",
                utc("2026-01-01 00:00:00+00"),
                utc("2026-12-09 00:00:00+00"),
                "team_customer_data","team_data_ops"),
            new Owner("customer_profiles",
                utc("2026-12-09 00:00:00+00"),null,
                "team_crm_platform","team_data_ops"),
            new Owner("payments_settlement",
                utc("2026-01-01 00:00:00+00"),null,
                "team_finance_ops","team_payments_sre"),
            new Owner("inventory_stream",
                utc("2026-01-01 00:00:00+00"),null,
                "team_inventory_ops","team_data_ops")
        );
    }

    static Map<String,Rule> catalog(List<Rule> rules) {
        Map<String,Rule> index=new HashMap<>();
        for (Rule r:rules) {
            Rule previous=index.put(
                r.dataset()+"|"+r.id(),r);
            check(previous==null,
                "Duplicate catalog key: "+r.id());
        }
        return index;
    }

    static void validateFinding(Finding f) {
        check(f.eligible()>0 && f.affected()>0
            && f.affected()<=f.eligible(),
            "Invalid numerator/denominator "+f.id());
        check(f.windowEnd().isAfter(f.windowStart())
            && !f.evaluatedAt().isBefore(f.windowEnd()),
            "Invalid window/evaluation time "+f.id());
    }

    static void validatePolicy(Policy p) {
        check(p.expiresAt().isAfter(p.validFrom())
            && !p.expiresAt().isAfter(
                p.validFrom().plus(Duration.ofDays(14))),
            "Invalid exception TTL "+p.id());
        check(p.maxCount()>=0
            && p.maxFraction().compareTo(BigDecimal.ZERO)>=0
            && p.maxFraction().compareTo(BigDecimal.ONE)<=0,
            "Invalid impact cap "+p.id());
        check(!p.accountableOwner().equals(p.riskApprover()),
            "Invalid SoD "+p.id());
        check(p.reviewHours()>=1 && p.reviewHours()<=168,
            "Invalid review cadence "+p.id());
        check(!p.remediationDueAt().isBefore(p.validFrom())
            && !p.remediationDueAt().isAfter(p.expiresAt()),
            "Invalid remediation due "+p.id());
        check(p.submittedAt().isBefore(p.expiresAt()),
            "Submission after expiration "+p.id());
        if (p.workflow().equals("APPROVED")) {
            check(p.approvedAt()!=null
                && !p.approvedAt().isBefore(p.submittedAt())
                && !p.approvedAt().isAfter(p.validFrom()),
                "Invalid approval time "+p.id());
        } else {
            check(p.approvedAt()==null,
                "Non-approved case has approval "+p.id());
        }
        if (p.revokedAt()!=null) {
            check(!p.revokedAt().isBefore(p.validFrom())
                && p.revokedAt().isBefore(p.expiresAt()),
                "Invalid revoke interval "+p.id());
        }
    }

    static Decision decide(
        Finding f,Map<String,Rule> catalog,
        List<Policy> policies,List<Owner> owners,
        Instant asOf
    ) {
        validateFinding(f);
        check(!asOf.isBefore(f.evaluatedAt()),
            "Deciding before evidence evaluated "+f.id());
        Rule rule=catalog.get(f.dataset()+"|"+f.rule());
        check(rule!=null,"Missing rule catalog "+f.id());

        List<Policy> candidates=policies.stream()
            .filter(p -> p.dataset().equals(f.dataset())
                && p.rule().equals(f.rule())
                && p.version().equals(f.version())
                && p.region().equals(f.region())
                && p.purpose().equals(f.purpose()))
            .toList();
        Policy p=candidates.size()==1?candidates.get(0):null;
        List<Owner> matchedOwners=owners.stream()
            .filter(o -> o.active(f.dataset(),asOf))
            .toList();
        String currentOwner=matchedOwners.size()==1
            ?matchedOwners.get(0).primary():null;

        String reason;
        if (rule.hardGate()) {
            reason="HARD_GATE_UNWAIVABLE";
        } else if (!f.evidence().equals("FINAL")) {
            reason="EVIDENCE_NOT_FINAL";
        } else if (!f.version().equals(rule.version())) {
            reason="RULE_VERSION_MISMATCH";
        } else if (candidates.size()>1) {
            reason="POLICY_OVERLAP";
        } else if (candidates.isEmpty()) {
            reason="NO_EXCEPTION_SCOPE";
        } else if (!p.workflow().equals("APPROVED")
                || p.approvedAt()==null
                || p.approvedAt().isAfter(asOf)) {
            reason="DECISION_NOT_APPROVED";
        } else if (matchedOwners.size()!=1
                || !p.accountableOwner().equals(currentOwner)) {
            reason="OWNER_INVALID";
        } else if (asOf.isBefore(p.validFrom())
                || f.windowStart().isBefore(p.validFrom())) {
            reason="NOT_YET_EFFECTIVE";
        } else if (!asOf.isBefore(p.expiresAt())
                || !f.windowStart().isBefore(p.expiresAt())) {
            reason="EXPIRED";
        } else if (p.revokedAt()!=null
                && !p.revokedAt().isAfter(asOf)) {
            reason="REVOKED";
        } else if (p.closedAt()!=null
                && !p.closedAt().isAfter(asOf)) {
            reason="CLOSED";
        } else if (!p.controlVerified()) {
            reason="CONTROL_NOT_VERIFIED";
        } else if (f.affected()>p.maxCount()
                || rate(f.affected(),f.eligible())
                    .compareTo(p.maxFraction())>0) {
            reason="IMPACT_CAP_EXCEEDED";
        } else {
            reason="ACCEPTED_WITH_EXCEPTION";
        }
        return new Decision(
            f.id(),p==null?null:p.id(),
            currentOwner,candidates.size(),reason);
    }

    static Map<String,String> expected() {
        return Map.ofEntries(
            Map.entry("F01","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F02","NO_EXCEPTION_SCOPE"),
            Map.entry("F03","EXPIRED"),
            Map.entry("F04","HARD_GATE_UNWAIVABLE"),
            Map.entry("F05","REVOKED"),
            Map.entry("F06","IMPACT_CAP_EXCEEDED"),
            Map.entry("F07","NOT_YET_EFFECTIVE"),
            Map.entry("F08","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F09","NO_EXCEPTION_SCOPE"),
            Map.entry("F10","CONTROL_NOT_VERIFIED"),
            Map.entry("F11","EVIDENCE_NOT_FINAL"),
            Map.entry("F12","OWNER_INVALID"),
            Map.entry("F13","EXPIRED"),
            Map.entry("F14","ACCEPTED_WITH_EXCEPTION"),
            Map.entry("F15","DECISION_NOT_APPROVED")
        );
    }

    static void golden(
        List<Rule> rules,List<Finding> findings,
        List<Policy> policies,List<Owner> owners,
        Map<String,Decision> actual
    ) {
        check(rules.size()==14 && findings.size()==15
            && policies.size()==13 && actual.size()==15,
            "Fixture count mismatch");
        long accepted=0;
        Set<String> findingIds=new HashSet<>();
        Set<String> policyIds=new HashSet<>();
        for (Finding f:findings) {
            check(findingIds.add(f.id()),
                "Duplicate finding ID");
            Decision d=actual.get(f.id());
            check(d!=null && d.reason().equals(
                expected().get(f.id())),
                "Golden decision mismatch "+f.id());
            if (d.reason().equals(
                "ACCEPTED_WITH_EXCEPTION")) accepted++;
        }
        for (Policy p:policies) {
            validatePolicy(p);
            check(policyIds.add(p.id()),
                "Duplicate policy ID");
        }
        check(accepted==3 && actual.size()-accepted==12,
            "Expected 3 eligible and 12 ineligible");

        Finding f14=findings.stream().filter(
            f -> f.id().equals("F14"))
            .findFirst().orElseThrow();
        Policy ex12=policies.stream().filter(
            p -> p.id().equals("EX012"))
            .findFirst().orElseThrow();
        check(f14.affected()==ex12.maxCount()
            && rate(f14.affected(),f14.eligible())
                .compareTo(ex12.maxFraction())==0,
            "Boundary at max count and rate must be inclusive");

        Policy ex11=policies.stream().filter(
            p -> p.id().equals("EX011"))
            .findFirst().orElseThrow();
        check(ex11.expiresAt().equals(AS_OF)
            && AS_OF.minusNanos(1).isBefore(
                ex11.expiresAt())
            && !AS_OF.isBefore(ex11.expiresAt()),
            "Exclusive expiration boundary");

        // Two candidates for one scope must be rejected.
        List<Policy> duplicated=new ArrayList<>(policies);
        duplicated.add(policies.stream().filter(
            p -> p.id().equals("EX001"))
            .findFirst().orElseThrow());
        Finding f01=findings.stream().filter(
            f -> f.id().equals("F01"))
            .findFirst().orElseThrow();
        check(decide(f01,catalog(rules),duplicated,owners,AS_OF)
            .reason().equals("POLICY_OVERLAP"),
            "Policy overlap must fail closed");

        // No accountable owner at decision time must not pass.
        List<Owner> missingOwner=owners.stream()
            .filter(o -> !o.dataset().equals("orders_core"))
            .toList();
        check(decide(f01,catalog(rules),policies,missingOwner,AS_OF)
            .reason().equals("OWNER_INVALID"),
            "Missing owner must fail closed");

        Finding capPlusOne=new Finding(
            f14.id(),f14.dataset(),f14.rule(),
            f14.version(),f14.region(),f14.purpose(),
            f14.windowStart(),f14.windowEnd(),
            f14.evaluatedAt(),f14.affected()+1,
            f14.eligible(),f14.evidence(),
            f14.sourceSnapshot(),f14.manifestSnapshot());
        check(decide(capPlusOne,catalog(rules),policies,owners,AS_OF)
            .reason().equals("IMPACT_CAP_EXCEEDED"),
            "Count/rate limit breach must reject");

        // Reminders are not automatic renewals.
        Instant deadline=AS_OF.plus(Duration.ofHours(48));
        Set<String> expiring=new HashSet<>();
        for (Policy p:policies) {
            if (p.workflow().equals("APPROVED")
                && p.approvedAt()!=null
                && !p.approvedAt().isAfter(AS_OF)
                && p.expiresAt().isAfter(AS_OF)
                && !p.expiresAt().isAfter(deadline)
                && (p.revokedAt()==null
                    || p.revokedAt().isAfter(AS_OF))
                && (p.closedAt()==null
                    || p.closedAt().isAfter(AS_OF))) {
                expiring.add(p.id());
            }
        }
        check(expiring.equals(Set.of("EX001","EX005")),
            "48-hour warning fixture mismatch");
        check(actual.get("F04").reason()
            .equals("HARD_GATE_UNWAIVABLE"),
            "Financial hard gate cannot be waived");
    }

    public static void main(String[] args) {
        List<Rule> rules=rules();
        List<Finding> findings=findings();
        List<Policy> policies=policies();
        List<Owner> owners=owners();
        Map<String,Rule> catalog=catalog(rules);
        Map<String,Decision> actual=new HashMap<>();
        for (Finding f:findings) {
            Decision d=decide(f,catalog,policies,owners,AS_OF);
            check(actual.put(f.id(),d)==null,
                "Duplicate finding decision");
        }
        golden(rules,findings,policies,owners,actual);

        int eligible=0;
        for (Finding f:findings) {
            Decision d=actual.get(f.id());
            System.out.printf(
                "%s %s policy=%s owner=%s%n",
                f.id(),d.reason(),d.exceptionId(),d.currentOwner());
            if (d.reason().equals("ACCEPTED_WITH_EXCEPTION"))
                eligible++;
        }
        System.out.printf(
            "findings=%d accepted=%d not_accepted=%d%n",
            findings.size(),eligible,
            findings.size()-eligible);
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Expected Output

~~~text
F01 ACCEPTED_WITH_EXCEPTION policy=EX001
F02 NO_EXCEPTION_SCOPE policy=null
F03 EXPIRED policy=EX002
F04 HARD_GATE_UNWAIVABLE policy=EX003
F05 REVOKED policy=EX004
F06 IMPACT_CAP_EXCEEDED policy=EX005
F07 NOT_YET_EFFECTIVE policy=EX006
F08 ACCEPTED_WITH_EXCEPTION policy=EX007
F09 NO_EXCEPTION_SCOPE policy=null
F10 CONTROL_NOT_VERIFIED policy=EX008
F11 EVIDENCE_NOT_FINAL policy=EX009
F12 OWNER_INVALID policy=EX010
F13 EXPIRED policy=EX011
F14 ACCEPTED_WITH_EXCEPTION policy=EX012
F15 DECISION_NOT_APPROVED policy=EX013
findings=15 accepted=3 not_accepted=12
Golden tests PASS
~~~

The program also prints the current owner on each line; the illustration above omits that column for brevity. Both states must stay separate: **the finding remains a data `FAIL`**, while **accepted** grants only a temporary usage scope.

### 16.4. Limitations to Remember

- Java consumes synthetic counters/policies; **it does not run profiling or connect to PostgreSQL/Kafka/HTTP**.
- The demo does not verify signatures/roles, individual-level SoD, approver revocation, data access rights, or regulatory constraints.
- Boolean `controlVerified` must be replaced by an attestation carrying owner/version/validity and monitoring metrics.
- No DB transactions, event-driven revocations, concurrency handling, idempotent publication/outbox, or policy caches exist.
- Does not handle automatic historical reapproval/restatement, and performs no auto-renewal.
- Java code in this document is for learners to run; lesson authoring **did not execute the compiler or STEP 6 content QA**.

## 17. Runbook: Handling an Exception from Detection to Closure

### 17.1. Step 1 — Record and Verify the Original Finding

When a rule `FAIL`s, before opening an exception verify:

1. Whether `dataset_id`, `rule_id`, `rule_version`, and `source_snapshot_id` are accurate.
2. Whether the evaluated population is **expected keys, physical deliveries, eligible business records**, or something else.
3. Whether numerator/denominator are non-negative, sample counts match, and no duplicates were introduced by JOIN/replay.
4. Whether manifests/references are complete and `FINAL` by cutoff.
5. Which of the **six dimensions** failed, and whether CDE/business criticality applies.
6. Downstream impact: consumers, record counts, monetary amounts, partitions, and published windows.
7. Suspected root cause and whether upstream repair has an owner/deadline.
8. Whether hard-gate rules or legal obligations **bar standard exceptions**.

If the monitor returns `UNKNOWN`/`ERROR`, prioritize **restoring evidence** rather than requesting an exception to turn a sensor outage into `PASS`.

### 17.2. Step 2 — Propose Narrow Scope and Compensating Controls

A valid request must state:
- **Why can't the source be fixed immediately?** Dependencies, source fix schedule, interim workaround.
- **Scope:** dataset/rule/version/region/business purpose; no wildcards outside policy.
- **Duration:** `valid_from`, `expires_at`, `remediation_due_at`, review frequency.
- **Caps:** affected record/key count and fraction over declared population.
- **Owners:** accountable owner, deputy, steward, source owner, current assignee.
- **Approver:** independent authorized party under SoD.
- **Compensating controls:** e.g., independent manifest reconciliation, holding financial outputs, downstream banners, periodic manual sampling.
- **Evidence:** source counts, manifest/reference versions, risk case, runbook, test records.
- **Exit criteria:** metrics and hard gates required to close the exception.

Reject requests saying merely "approve because urgent". Emergency exceptions may use an expedited governance workflow, yet still require **authority, very short duration, scope, evidence, and retrospective review**—never using urgency to bypass laws or hard gates.

### 17.3. Step 3 — Approval, Not Just Clicking a Button

The risk approver checks:
- Whether the rule is eligible for exception; whether critical hard gates require a separate mechanism.
- Whether owner/producer/steward confirmed source status.
- Whether business purpose and consumers fall within decision authority.
- Whether figures are `FINAL` and controls actually run.
- Whether TTL/caps match risk level.
- Whether policy overlaps or prior exceptions exist; whether a troubling pattern of repeated renewals exists.
- Whether remediation plan, `due_at`, and deadline escalation are clear.
- Whether the approver is independent of requester/owner under SoD policy.

Upon approval, emit an **immutable decision/audit event** carrying policy version and scope hash. If `REJECTED`, preserve the rejection rationale. Never permit `APPROVED` records lacking `approved_at`.

### 17.4. Step 4 — Continuous Monitoring During the Effective Window

An `APPROVED` status never means evaluations can stop. In each window:
1. Re-evaluate all DQ rules and record raw numerators/denominators.
2. Verify current owner/handovers and control attestations.
3. Compute eligibility at **`decision_asof`**.
4. If a hard rule fails, evidence is missing, scope mismatches, expired/revoked, or cap exceeded: **halt acceptance immediately**.
5. Emit notifications with severity, owner, incident ID, `due_at`, reason, and evidence link.
6. Continue tracking trends, error counts, and time remaining. Never hide errors from dashboards.
7. If a compensating control fails, pause exception usage until re-verified.

A **new measurement** never raises an old exception's cap. When `affected_count` breaches the cap, obtain new action/approval rather than adjusting the numerator to fit.

### 17.5. Step 5 — Pre-Expiry Alerts and Escalations

Illustrative policy recommendations:
- **T−48 hours:** owner and deputy receive reminders to review remediation and report evidence.
- **T−24 hours:** if exit criteria are unmet, notify approver and consumers; plan hold/correction.
- **T−0:** runtime stops applying the exception; disposition flips to `EXPIRED` by clock.
- **Past `remediation_due_at`:** create/escalate issue per SLA even if the exception has not yet expired.
- **When `REVOKED`:** halt application immediately at effective revoke time, emit an event to publication pipelines, and inspect consumers that read during transition.
- **Cap exceeded:** block the exception immediately for the affected finding/window; investigate root cause and impacted scope.

Note on `EX005`: **upcoming expiration** and **cap exceeded** coexist. Never let a "12 hours left" reminder mask the more severe `IMPACT_CAP_EXCEEDED` condition.

### 17.6. Step 6 — Remediation, Verification, and Closure

Close an exception only when:
1. Source correction/backfill/replay has source ID, revision, and owner.
2. Rules/metrics are re-evaluated with `FINAL` evidence, preserving original snapshots.
3. Manifest/reference reconciliation passes per contract.
4. Consumers that read defective revisions are notified and restated if needed.
5. Compensating controls are retired or replaced by durable controls.
6. Critical gates and publication policies pass approval.
7. Owner, steward, and approver confirm exit criteria; record actor/time/evidence.
8. Audit records `CLOSED`, links the correction snapshot, and preserves prior findings and policies.

Never equate `close incident` with `rule PASS`; and never treat `rule PASS` on a new snapshot as automatically authorizing **all** past data for publication.

## 18. Deep Dive into Challenging Scenarios from the Dataset

### 18.1. F01 — `ACCEPTED` Does Not Turn Completeness Into 100%

- `orders_core` `NORTH` is missing **8/1,000 expected keys**.
- `EX001` is approved, matching region, rule, owner `team_orders`, and within effective bounds.
- Control is verified; caps of 10 and 1% are satisfied.
- Outcome: **`ACCEPTED_WITH_EXCEPTION`** for internal operations.
- Source metric: completeness = **`992/1,000 = 99.2%`**, and the rule remains `FAIL`.
- Publication/consumer configs must flag the active exception, snapshot/risk case, and scope; never silently use it for settlement.

### 18.2. F02 — `SOUTH` Scope Cannot Borrow a `NORTH` Exception

- Finding `orders_core` `completeness_missing` in `SOUTH`, affected 7/1,000.
- `EX001` applies only to `NORTH`.
- Despite counts below `EX001`'s cap, `F02` is **`NO_EXCEPTION_SCOPE`**.
- Never add a wildcard region just to "reduce alerts" without a new risk assessment and approval.

### 18.3. F03 — An `APPROVED` Exception That Expired

- `EX002` was approved beforehand, yet ended at **10:00 on Dec 10**.
- Finding `F03` is for window 11:00–12:00 and decision as-of 12:00.
- Outcome: **`EXPIRED`**, never auto-renewed.
- Owner must remediate or submit a new request; approver must reassess current residual risk.

### 18.4. F04 — Financial Incident Cannot Be Waived via Standard Workflow

- Payments has **one amount mismatch out of 500 eligible records**.
- Rule catalog marks it a critical hard gate.
- `EX003` is only `SUBMITTED`; even if `APPROVED` by someone lacking special authority, it **still cannot use standard exceptions to bypass the gate**.
- Outcome: **`HARD_GATE_UNWAIVABLE`**.
- Action: reconcile against ledger/source-of-truth, quarantine/hold publication, locate affected keys, and escalate to specialized authority if an appropriate executive process exists.

### 18.5. F05 — Early Revocation Takes Effect Immediately

- `EX004` had expiry Dec 13 yet was `REVOKED` at 11:00 on Dec 10.
- Finding/window and decision as-of fall after revocation.
- Outcome: **`REVOKED`** even though expiry has not arrived.
- Publication workers must observe the revocation event rather than trusting a stale `APPROVED` cache.

### 18.6. F06 — Cap Breach Can Occur Before Expiry

- `orders` `uniqueness_duplicate` `SOUTH` affected **6/1,000 = 0.6%**.
- `EX005` caps at 5 and 0.5%, still within time bounds yet **insufficient limits**.
- Outcome: **`IMPACT_CAP_EXCEEDED`**.
- Never raise the cap via direct database update. Open remediation and re-evaluate with owner/approver.

### 18.7. F07 — Approved Yet Not Yet Effective

- `EX006` has `valid_from` at 00:00 on **Dec 11**.
- Decision timestamp is 12:00 on **Dec 10**.
- Outcome: **`NOT_YET_EFFECTIVE`**, never applied retroactively.

### 18.8. F08 — Valid Exception for Late Data

- `Inventory` `NORTH` has 7/1,000 late, cap 10 / 0.8%.
- `EX007` is `APPROVED` with valid owner/controls/evidence and within expiry.
- Outcome: **`ACCEPTED_WITH_EXCEPTION`**, yet actual timeliness remains degraded and consumers must see warnings/trends.

### 18.9. F09 — No Policy Record for the Rule

- `Customer` `completeness_missing` `NORTH` lacks a policy.
- Outcome: **`NO_EXCEPTION_SCOPE`**.
- Never assume "because `customer_profiles` has another exception, all dataset errors are exempted".

### 18.10. F10 — Unverified Controls

- `EX008` is `APPROVED`, matches scope, and count 1/1,000 is below cap.
- `compensating_control_verified = FALSE`.
- Outcome: **`CONTROL_NOT_VERIFIED`**.
- Valid control evidence within required bounds is needed before applying—never toggle the boolean manually.

### 18.11. F11 — `PENDING` Evidence

- `Inventory` `validity_bad_qty` `SOUTH` affected 2/1,000.
- `EX009` matches rule/region, caps, and time bounds.
- Finding `evidence_state = PENDING`, lacking `FINAL` manifest/evaluation.
- Outcome: **`EVIDENCE_NOT_FINAL`**, never turning `PENDING` into "no errors".

### 18.12. F12 — Owner Change Requires Recertifying Exceptions

- `EX010` was approved while `customer_profiles` was owned by `team_customer_data`.
- From Dec 09, dataset owner is **`team_crm_platform`**.
- On Dec 10, `EX010` still names the old owner → **`OWNER_INVALID`**.
- Action: record handover, business/steward review, create new approval/exception version if still needed; preserve owner history.

### 18.13. F13 — Exact Expiration Boundary

- `EX011` expires at **12:00:00** and `decision_asof` is **12:00:00**.
- Because `[valid_from,expires_at)` is half-open, `asof < expires_at` is `FALSE`.
- Outcome: **`EXPIRED`**, with zero default millisecond/second grace.

### 18.14. F14 — Hitting Both Caps Exactly Remains Valid

- `EX012` caps count at 5 and affected rate at 0.5%.
- `F14` has **5/1,000 = 0.5%**; both equal the limits.
- Outcome: **`ACCEPTED_WITH_EXCEPTION`** because comparison uses `<=`.
- If it rises to 6/1,000, outcome becomes **`IMPACT_CAP_EXCEEDED`**—never round 0.6 down to 0.5%.

### 18.15. F15 — Lacking Approval

- `EX013` workflow is `SUBMITTED`, lacking `approved_at`.
- `F15`'s rule is eligible for exceptions, yet the request **has not been approved**.
- Outcome: **`DECISION_NOT_APPROVED`**.
- Never treat `valid_from` entered on the submission form as proof of approval.

## 19. Metrics and SLOs for Exception Governance

### 19.1. Do Not Count Only `APPROVED` Exceptions

| Metric | Grain and Formula | Why Needed |
|---|---|---|
| `exception_application_rate` | Findings with `ACCEPTED_WITH_EXCEPTION` / eligible evaluated findings | Temporary tolerance scope, **not data pass rate** |
| `findings_without_valid_exception` | Findings lacking usage permission / total findings | Actionable backlog and publication risk |
| `unwaivable_violation_count` | Confirmed critical hard-gate findings | Immediate remediation priority |
| `exceptions_expiring_48h` | Approved unrevoked/unclosed policies expiring within 48h | Review reminders and action |
| `expired_still_used_count` | Publication decisions relying on expired policies | Control breach indicator |
| `revocation_propagation_lag` | Consumer block timestamp − revocation effective timestamp | Guards against stale cached approvals |
| `owner_recognition_rate` | Exceptions with exactly one current accountable owner / monitored exceptions | Prevents orphaned exceptions |
| `SoD_violation_count` | Approvals by non-independent requester/owner per policy | Authorization integrity |
| `compensating_control_pass_rate` | Valid control attestations / required controls | Mitigation effectiveness |
| `affected_cap_breach_count` | Findings exceeding count/fraction cap | Triggers immediate exception halt |
| `renewal_count_per_root_cause` | Successor records per root cause in window | Detects chronic workarounds |
| `median_exception_duration` | Duration of effective approved exceptions | TTL hygiene |
| `remediation_overdue_count` | Open remediations with `due_at < as-of` | Remediation accountability |
| `time_to_correct_source` | Verified correction time − first confirmed finding | Operational responsiveness |
| `reopened_after_close_rate` | Defects recurring post-closure / sufficiently observed closed cases | Closure quality |
| `exception_registry_availability` | Consistent/successful reads / required reads | Ensures fail-closed runtime |
| `DQ_measurement_coverage` | Final comparable evaluations / expected evaluations | Detects blind spots |
| `consumer_notice_compliance` | Consumers notified on time / consumers requiring notice | Limits downstream impact |

A sound governance SLO **never rewards creating more exceptions**. For instance, "higher exception approval rate is better" incentivizes waiving controls to hit KPIs. Track **debt reduction, root-cause fixes, short TTLs, and hard-gate protection**.

### 19.2. Illustrative Operational Targets

These figures are illustrative and must align with risk appetite and criticality:

- **100% of `APPROVED` exceptions** have an owner, an independent risk approver, and a bounded expiration.
- **0 standard exceptions** applied to unwaivable rules on financial CDEs.
- **0 publication decisions** using expired, revoked, or cap-exceeded exceptions.
- **100% of expiring exceptions** receive a 48-hour warning with an assigned recipient.
- **100% of exceptions experiencing owner change** are recertified or terminated before further usage.
- **100% of critical compensating controls** hold valid evidence/attestations.
- **100% of renewals** receive a new ID/decision without overwriting old TTLs.
- **P95 latency from cap breach to alert** stays within business-approved bounds.
- **100% of closed exceptions** have verified corrections and source references.

Never treat missing denominators as 0% or 100% in operational metrics. Every SLO needs an owner, measurement timestamp, population, and `unknown` handling.

### 19.3. Executive Reporting Must Not Hide Risk

Dashboards should have four sections:
1. **Raw DQ health:** quality dimensions and evidence coverage, never "excluding" waived findings.
2. **Exception lifecycle:** submitted/approved/expiring/expired/revoked/closed, days remaining, caps, risk cases.
3. **Action/ownership:** current owner, deputy, approver, blocked findings, overdue remediations, and handovers.
4. **Consumer publication:** which revisions use exceptions, business purposes, durations, affected scopes, approvals, and restatements.

Every "temporarily accepted" card must carry a tooltip: **conditional temporary tolerance of a known defect**, not **valid/accurate data**.

## 20. Management UI and Exception Decision API

### 20.1. List View and Detail Page

Essential columns:
- Exception ID/version, dataset, rule, dimension, CDE flag, source/region, and business purpose.
- Current owner, owner at approval, deputy, requester, approver authority.
- Workflow state and runtime eligibility **displayed separately**.
- `valid_from`, `expires_at`, time remaining, `revoked_at`, `remediation_due_at`.
- Max count/fraction vs. raw observed numerator/denominator.
- `FINAL`/`UNKNOWN` evidence, control attestation, policy/build versions.
- Linked incidents, correction status, last review, consumer notices.
- Authorized actions: **approve, reject, revoke, request review, close, propose renewal**—never manually re-enable an expired record.

Owner filters need two modes: **historical owner at approval** and **current accountable owner/assignee**. Never turn current-owner filters into a tool that erases historical accountability.

### 20.2. Illustrative API Payload for an Excepted Finding

~~~json
{
  "finding_id": "F01",
  "dataset_id": "orders_core",
  "rule_id": "completeness_missing",
  "rule_version": "dq-orders-v7",
  "region": "NORTH",
  "business_purpose": "internal_operations",
  "window_start_utc": "2026-12-10T11:00:00Z",
  "decision_asof_utc": "2026-12-10T12:00:00Z",
  "quality_rule_result": "FAIL",
  "affected_count": 8,
  "eligible_count": 1000,
  "exception": {
    "id": "EX001",
    "workflow": "APPROVED",
    "disposition": "ACCEPTED_WITH_EXCEPTION",
    "accountable_owner": "team_orders",
    "risk_approver": "team_sales_governance",
    "expires_at_utc": "2026-12-12T00:00:00Z",
    "max_affected_count": 10,
    "max_affected_fraction": 0.01,
    "compensating_control_verified": true
  },
  "publication_state": "REQUIRES_CONSUMER_SCOPE_CHECK"
}
~~~

Never return `is_quality_pass=true` in this payload. If a consumer requests a purpose other than `internal_operations`, the engine must **re-evaluate scope and publication policy** rather than unconditionally reusing `F01`'s decision.

### 20.3. Distinguishing Source of Truth from Caches

Authoritative sources for decisions:
- Audited policy/approval ledger.
- `FINAL` finding data from evaluators.
- Effective-dated owner/approver registry.
- Control attestations and remediation state.
- Publication/consumer access policies.

Caches or search indexes are **versioned copies only**. Sensitive/financial decisions must never fail open when the registry is unreachable or revocations have not propagated. Record `policy_etag, decided_at, evidence_snapshot_id` for traceability.

## 21. Common Mistakes in Exception Governance

| Anti-Pattern | Risk | Sound Design |
|---|---|---|
| Disabling DQ rule after `APPROVED` | Stops detecting new defects | Keep rule running; persist raw findings |
| Setting numerator to 0 on exception | Fabricated quality score | Separate exception disposition |
| Reusing `NORTH` exception for `SOUTH` | Scope creep | Match dataset/rule/version/region/purpose |
| Applying dataset-wide policy to all rules | Wrong semantics and impact | Bind exact `rule_id` |
| Treating `APPROVED` as forever `ACTIVE` | Applied past expiry/revocation | Compute effectiveness from timestamps |
| Setting `expires_at=NULL` for temporary exceptions | No termination bound | Mandatory finite expiration |
| Using `<= expires_at` | Still applies at exact expiry instant | `[valid_from,expires_at)` |
| Auto-renewing via cron | Perpetual risk acceptance | New request/new approval/new ID |
| `UPDATE`ing expiry on old decision | Audit irreproducible | Bitemporal versions and `supersedes` |
| Backdating approvals arbitrarily | Legitimizes prior bad usage | Approval effective controls and event ledger |
| Treating `submitted_at` as approval | Unapproved usage | State, approver, `approved_at` |
| Requester self-approving under another role | Breaks SoD | Authorized independent reviewer |
| Checking only that approver team differs from owner | Two team labels may be one person | Server-side actor and authority checks |
| Quietly waiving critical hard gates | Strips critical controls | Unwaivable gates / separate escalation |
| Using quality score to offset financial mismatch | Financial misstatements | Never offset hard gates |
| Treating reference timeout as passing finding | Missing evidence | Separate `UNKNOWN`/`ERROR` |
| Compensating control as a mere checkbox | Unknown if control runs | Time-bounded evidence/attestation |
| Omitting count/rate caps | Unbounded exception growth | Both max count **AND** max fraction |
| Using `OR` across the two caps | Breaching one cap still passes | Require both |
| Comparing `ROUND`ed percentages | Boundary errors | Exact `BigDecimal`/`NUMERIC` |
| Seeing count 5/max 5 and allowing 6 | Off-by-one error | Boundary tests inclusive/exclusive |
| Omitting denominators | Impact irreproducible | Numerator, denominator, grain |
| Summing affected counts across rules | Double counting | Union distinct stable keys |
| Omitting source manifest/reference versions | Evidence irreproducible | Immutable snapshot IDs |
| Omitting business purpose | Exception reused by wrong consumer | Purpose-specific acceptance |
| Overwriting old owner with current owner | Erases historical accountability | Effective-dated owners + handovers |
| Keeping old owner post-reorg without review | Current team disowns risk | Recertification or halt |
| Picking `MIN(policy_id)` on overlap | Masks policy conflicts | `POLICY_OVERLAP` fail closed |
| Treating non-overlapping renewals as overlap | Blocks valid renewals | Temporal candidate resolution |
| Approved policy lacking remediation due | Nobody accountable for fixing | Accountable owner + due + escalation |
| Equating remediation due with expiry | Extending repair extends waiver | Two separate clocks |
| Alerting only after expiration | No lead time to act | `T−48h`/`T−24h` reminders |
| Viewing only `APPROVED` policies | Misses expired, revoked, submitted debt | Full lifecycle dashboard |
| Counting `APPROVED` as fixed errors | Illusion of quality | Separate raw DQ vs. exception vs. correction |
| Caching exceptions indefinitely | Revocations fail to take effect | Policy version, invalidation, TOCTOU |
| Failing open on registry errors | Uses stale approvals | Conservative staleness / fail-closed |
| Storing only `updated_at` | Unknown who approved/revoked | Append-only audit events |
| Closing tickets when dashboards turn green | Source may remain unreconciled | Re-evaluation, audit, approval |
| Failing to notify consumers of bad revisions | Downstream stays corrupted | Consumer notices and restatements |
| Granting dashboard viewers raw PII | Privacy breach | Aggregates, RBAC/ABAC, audits |
| Optimizing "more approvals = better" | Encourages waiver debt | Track DQ improvement and remediation |
| Treating unapproved requests as policy | Governance bypassed | Only decision authority grants permission |
| Losing actor/change history on handover | Unauditable accountability | Bitemporal audit / signed events |

These pitfalls show that exceptions are a **risk governance mechanism in an environment where data still has errors**, not a way to alter measurements to hit prettier KPIs.

## 22. Worked Practice Exercises

### Exercise A — Does an Exception Turn Data into `PASS`?

Orders `NORTH` is missing 8/1,000 expected keys, yet `EX001` is approved.

**Solution:** **No.** True completeness is `992/1,000 = 99.2%` and the rule remains `FAIL`. Only **`ACCEPTED_WITH_EXCEPTION`** applies for `internal_operations` under approved caps/time/controls.

### Exercise B — Both Limits Must Hold Simultaneously

`EX001` allows max 10 affected and max 1%. `F01` has 8/1,000.

**Solution:** `8 <= 10` and `8/1000 = 0.8% <= 1%`, so **both caps are satisfied**. Final eligibility still requires approval, owner, evidence, duration, and business purpose.

### Exercise C — Can `NORTH` Exception Cover `SOUTH`?

`EX001` applies to `orders_core/completeness_missing/NORTH`; `F02` shares the rule in `SOUTH` with 7/1,000.

**Solution:** **`NO_EXCEPTION_SCOPE`**. Region is part of scope; never borrow `NORTH`'s cap even when defect counts are low.

### Exercise D — Exact Expiration Instant

`EX011` has `expires_at = 12:00:00`, and `decision_asof` is also `12:00:00`. Is it still active?

**Solution:** **No.** Half-open `[valid_from,expires_at)` excludes the exact endpoint; `F13` is **`EXPIRED`**.

### Exercise E — One Nanosecond Before Expiry

Does `EX011` at `11:59:59.999999999 UTC` still satisfy the time condition?

**Solution:** **Yes** for the time interval, provided it is approved, unrevoked, the finding is valid, and all other gates pass. Time validity alone does not authorize a finding lacking `FINAL` evidence.

### Exercise F — Count Cap Exactly Equal to Affected

`F14` affected 5 vs. cap 5; fraction 0.5% vs. cap 0.5%.

**Solution:** Both checks use `<=`, so both pass; `F14` is **`ACCEPTED_WITH_EXCEPTION`** if all other gates pass (which they do in the fixture).

### Exercise G — One Record Over Cap

`F14` increases to 6/1,000 under `EX012` max 5 and 0.5%.

**Solution:** `6 > 5` and `0.6% > 0.5%`; **`IMPACT_CAP_EXCEEDED`**. Never round 0.6% down to 0.5% to accept.

### Exercise H — Approved Yet Not Yet Effective

`EX006` is `APPROVED` with `valid_from` Dec 11, while as-of is Dec 10.

**Solution:** **`NOT_YET_EFFECTIVE`**, never applied retroactively. Approval state and runtime eligibility are distinct concepts.

### Exercise I — Expired While Remediation Remains Incomplete

`EX002` expired at 10:00, `F03` is evaluated at 12:00; source is still unfixed.

**Solution:** **`EXPIRED`**. Incomplete remediation never extends TTL; hold usage or evaluate a new request under proper authority.

### Exercise J — Early Revocation

`EX004` was scheduled until Dec 13, yet revoked at 11:00 on Dec 10.

**Solution:** At as-of 12:00, **`REVOKED`**. Publication workers must stop honoring it immediately despite future expiry; stale `APPROVED` caches are invalid.

### Exercise K — Cap Exceeded While Unexpired

`EX005` expires Dec 11, yet `F06` has 6/1,000 vs. cap 5 / 0.5%.

**Solution:** **`IMPACT_CAP_EXCEEDED`**; "time remaining" never permits exceeding limits.

### Exercise L — Insufficient Evidence

`F11` `validity_bad_qty` `SOUTH` has `evidence_state = PENDING`, despite `EX009` being approved with sufficient cap.

**Solution:** **`EVIDENCE_NOT_FINAL`**. Exceptions must never evaluate before windows/manifests produce final evidence.

### Exercise M — Inactive Control

`EX008` is unexpired, matches scope, and has 1/1,000, yet `compensating_control_verified = FALSE`.

**Solution:** **`CONTROL_NOT_VERIFIED`**; verify the real control and re-evaluate rather than clicking a checkbox manually.

### Exercise N — Old Owner After Handover

`EX010` still names `team_customer_data`, while `customer_profiles` is now owned by `team_crm_platform`.

**Solution:** **`OWNER_INVALID`**. Perform handover/recertification per policy; never rewrite historical owner names on old decisions.

### Exercise O — Same Dataset Has Exception for a Different Rule

`customer_profiles` has `EX006` for `consistency_cross_field`. Can it cover `completeness_missing` `F09`?

**Solution:** **No.** `rule_id` does not match, so `F09` is **`NO_EXCEPTION_SCOPE`**.

### Exercise P — `SUBMITTED` Record Only

`EX013` was submitted with `valid_from` and `expires_at`, yet `approved_at = NULL`.

**Solution:** **`DECISION_NOT_APPROVED`**. Proposed dates on a submission form are not proof of authorization.

### Exercise Q — Critical Hard Gate

`F04` `payments_settlement` has one accuracy mismatch out of 500; `EX003` is only `SUBMITTED`. What is the primary reason?

**Solution:** **`HARD_GATE_UNWAIVABLE`**. This critical financial rule is ineligible for standard exceptions; being unapproved is an additional blocker that does not alter primary reason precedence.

### Exercise R — Counting Dispositions Accurately

The fixture has 15 findings, with `F01`, `F08`, and `F14` granted exceptions.

**Solution:** **3 `ACCEPTED_WITH_EXCEPTION`, 12 ineligible**. These are neither "3 clean records" nor "12 incidents"; a single finding can span multiple records.

### Exercise S — Application Rate

Given 15 total findings and 3 accepted, what is the exception application rate?

**Solution:** `3/15 = 20%` of **fixture findings**. This is not validity, completeness, or DQ pass rate; never use it as a "higher is better" KPI.

### Exercise T — Two Concurrent Active Owners

Registry lists two active primary owners for `customer_profiles` at as-of. Can we pick `MIN(owner_team)` to process the request?

**Solution:** **No.** Detect `owner_count = 2` and return **`OWNER_INVALID`**, awaiting governance resolution of overlapping intervals.

### Exercise U — Two Policies Matching the Same Scope

Create `EX001-DUP` sharing dataset/rule/version/region/purpose and overlapping time with `EX001`.

**Solution:** **`POLICY_OVERLAP`**. Never pick the looser cap or smaller `exception_id`; resolve policy conflicts via an approved mechanism.

### Exercise V — Two Sequential Non-Overlapping Exceptions

Exception A `[01/12,08/12)`, Exception B `[08/12,15/12)` share scope. Is that a real overlap?

**Solution:** **No**; half-open intervals touch at Dec 08 without **intersecting**. Production needs temporal candidate resolution; the demo's time-agnostic scope count cannot distinguish this case.

### Exercise W — How Should Renewal Work?

`EX001` is nearing expiry while the source remains unfixed. Can a job run `UPDATE expires_at + 7 days`?

**Solution:** **No.** Submit a new request and risk assessment, authenticate approvers, re-review TTL/caps/controls/owner, and persist a new ID/version with `supersedes_exception_id` and audit.

### Exercise X — 48-Hour Reminder

At Dec 10 12:00, `EX005` expires Dec 11 00:00 and `EX001` expires Dec 12 00:00; both are `APPROVED` and unrevoked.

**Solution:** **Both** need 48-hour review reminders, ordered `EX005` then `EX001`. `EX005` must still be blocked on `F06` for exceeding cap—do not mistake "expiring soon" for its only status.

### Exercise Y — SoD with Two Different Team Labels

One individual has permissions in both `team_orders` and `team_sales_governance`, submits a request, and signs under the second team label. Does SQL `accountable_owner <> risk_approver` prevent this?

**Solution:** **No.** Service-level checks must verify actor identity, delegated authority, reporting lines, and dual approval/policies; distinct team strings are only a minimal baseline.

### Exercise Z — Changing Business Purpose

`F01` is temporarily accepted for `internal_operations`. A consumer wants to reuse the same snapshot for settlement reporting.

**Solution:** **Unauthorized reuse.** Different business purposes carry different risk classifications and hard gates; require separate evaluation and authorized policy.

### Exercise AA — Exception Registry Unreachable

The publication worker cannot read the revocation ledger; stale cache shows `EX004` still `APPROVED`.

**Solution:** **Never fail open** on critical policies past max staleness. Return missing-policy-evidence/hold, retry, route to custodian, and record decision reason and audit.

### Exercise AB — Defective Data Corrected

After a source fix, the new snapshot has 0 missing orders. Can `F01` and `EX001` be deleted?

**Solution:** **No.** Retain as-was-known state, source revisions, approved exceptions, and decision history; create a new re-evaluation, reconcile manifest/consumers, and close the exception with evidence.

### Exercise AC — Two Violations on One Record

One physical record is both late and invalid; two rule findings each add `affected = 1`.

**Solution:** Total affected-rule observations = 2, yet **distinct impacted physical records = 1**. Union stable record IDs when measuring distinct affected counts; never sum unconditionally.

### Exercise AD — When Can a Record Be Closed?

The owner reports a rollback, yet `FINAL` reference evidence is missing and the business approver has not signed off re-release.

**Solution:** **Not ready** for closure or release. Verify corrections per rule, references/manifests, downstream reconciliation, approvals, and audit exit criteria; an old exception approval never substitutes for new verification.

## 23. Golden Test Matrix and Acceptance Criteria

### 23.1. Golden Vector Matrix G01–G50

| ID | Check Condition | Expected Result |
|---|---|---|
| G01 | Dataset catalog | **4 datasets** |
| G02 | Rule catalog | **14 rules** |
| G03 | Finding fixtures | **15 findings** |
| G04 | Exception policy fixtures | **13 policies** |
| G05 | Raw DQ result on findings | **15 rule `FAIL`s**, never flipped to `PASS` |
| G06 | Temporarily accepted findings | **3** |
| G07 | Findings lacking valid exception | **12** |
| G08 | `F01` orders `NORTH` completeness | **`ACCEPTED_WITH_EXCEPTION`** |
| G09 | `F02` orders `SOUTH` outside `EX001` | **`NO_EXCEPTION_SCOPE`** |
| G10 | `F03` expired at 10:00 | **`EXPIRED`** |
| G11 | `F04` financial accuracy hard gate | **`HARD_GATE_UNWAIVABLE`** |
| G12 | `F05` revoked at 11:00 | **`REVOKED`** |
| G13 | `F06` 6/1,000 vs. cap 5 / 0.5% | **`IMPACT_CAP_EXCEEDED`** |
| G14 | `F07` future `valid_from` Dec 11 | **`NOT_YET_EFFECTIVE`** |
| G15 | `F08` inventory `NORTH` timeliness | **`ACCEPTED_WITH_EXCEPTION`** |
| G16 | `F09` no policy for rule | **`NO_EXCEPTION_SCOPE`** |
| G17 | `F10` `control_verified` `FALSE` | **`CONTROL_NOT_VERIFIED`** |
| G18 | `F11` `evidence_state` `PENDING` | **`EVIDENCE_NOT_FINAL`** |
| G19 | `F12` old owner | **`OWNER_INVALID`** |
| G20 | `F13` `expires_at = decision_asof` | **`EXPIRED`** |
| G21 | `F14` exact count/rate cap match | **`ACCEPTED_WITH_EXCEPTION`** |
| G22 | `F15` workflow `SUBMITTED` | **`DECISION_NOT_APPROVED`** |
| G23 | `F01` affected fraction | **`8/1000 = 0.008`** |
| G24 | `F14` affected fraction | **`5/1000 = 0.005`**, exact threshold |
| G25 | `F14` affected raised from 5 to 6 | **`IMPACT_CAP_EXCEEDED`** |
| G26 | `EX011` at exact expiry | No longer active |
| G27 | `EX004` future expiry yet revoked | No longer active |
| G28 | `EX006` `APPROVED` yet future start | Not yet applied |
| G29 | Customer owner from Dec 09 | **`team_crm_platform`** |
| G30 | `SUBMITTED` policies | **`EX003` and `EX013`** |
| G31 | `APPROVED` policy on hard-gate rule | **0** |
| G32 | Scope must match business purpose | Cannot reuse other-purpose exceptions |
| G33 | Max count and max fraction | Both must pass, **`AND`** |
| G34 | Nonfinal evidence findings | **1: `F11`** |
| G35 | `NO_EXCEPTION_SCOPE` findings | **2: `F02`, `F09`** |
| G36 | `EXPIRED` findings | **2: `F03`, `F13`** |
| G37 | Unrevoked `APPROVED` expiring within 48h | **`EX005` and `EX001`** |
| G38 | `EX005` `remediation_due_at` at as-of | **`REMEDIATION_DUE_NOW`** |
| G39 | `EX002` and `EX011` remediation overdue per sample clock | **`REMEDIATION_OVERDUE`** |
| G40 | `EX010` approval owner vs. current owner | **`team_customer_data → team_crm_platform`** |
| G41 | Add duplicate candidate of `EX001` | **`POLICY_OVERLAP`** |
| G42 | Remove `orders` owner history | **`OWNER_INVALID`** |
| G43 | Adjacent `[start,end)` intervals | Do not overlap when merely touching |
| G44 | `approved_at` on approved cases | Non-null, not after `valid_from` |
| G45 | Minimal SoD | Owner team differs from risk approver team |
| G46 | SQL/Java fixture alignment | **14 rules, 15 findings, 13 policies aligned** |
| G47 | Raw customer profile access | Separate summary vs. raw permissions |
| G48 | Renewal | New ID/approval/`supersedes`, no overwrites |
| G49 | Exception eligibility vs. raw metric | Two distinct measures/decisions |
| G50 | Registry/evidence unavailable | Never fail open to apply exceptions |

**Important:** `G01`–`G50` are **acceptance criteria / golden vectors for learners to verify during implementation**, not a claim that a production system already ran 50 tests or that STEP 6 academic QA is complete.

### 23.2. SQL Comparing Every Finding Against Expected Disposition

~~~sql
WITH expected (
    finding_id,expected_reason
) AS (
 VALUES
 ('F01','ACCEPTED_WITH_EXCEPTION'),
 ('F02','NO_EXCEPTION_SCOPE'),
 ('F03','EXPIRED'),
 ('F04','HARD_GATE_UNWAIVABLE'),
 ('F05','REVOKED'),
 ('F06','IMPACT_CAP_EXCEEDED'),
 ('F07','NOT_YET_EFFECTIVE'),
 ('F08','ACCEPTED_WITH_EXCEPTION'),
 ('F09','NO_EXCEPTION_SCOPE'),
 ('F10','CONTROL_NOT_VERIFIED'),
 ('F11','EVIDENCE_NOT_FINAL'),
 ('F12','OWNER_INVALID'),
 ('F13','EXPIRED'),
 ('F14','ACCEPTED_WITH_EXCEPTION'),
 ('F15','DECISION_NOT_APPROVED')
)
SELECT
    e.finding_id,
    e.expected_reason,
    d.exception_disposition AS actual_reason
FROM expected AS e
LEFT JOIN dq_exc_decisions AS d
  ON d.finding_id=e.finding_id
WHERE d.finding_id IS NULL
   OR e.expected_reason
      IS DISTINCT FROM d.exception_disposition
ORDER BY e.finding_id;
~~~

Expected **0 rows**. This query detects **mismatches**, rather than listing all 15 verdicts. If any mismatch appears, inspect rule criticality, scope/owner/version, finalized evidence, caps, expiry/revocation, and source fixtures—never alter golden labels to match buggy output.

### 23.3. Golden Summary Query

~~~sql
WITH counts AS (
    SELECT
      COUNT(*) AS total,
      COUNT(*) FILTER (
        WHERE exception_disposition=
          'ACCEPTED_WITH_EXCEPTION'
      ) AS accepted,
      COUNT(*) FILTER (
        WHERE exception_disposition<>
          'ACCEPTED_WITH_EXCEPTION'
      ) AS not_accepted
    FROM dq_exc_decisions
)
SELECT
    *,
    total=15 AND accepted=3 AND not_accepted=12
      AS golden_pass
FROM counts;
~~~

Expected `golden_pass = TRUE`. **Matching totals do not guarantee individual findings are right**—swapping two reasons could still leave 3/12. Run both the per-ID query in Section 23.2 and negative tests for owners, expiry, caps, and evidence.

### 23.4. Advanced Test Cases Needed for Real Deployments

| Scenario | Criterion |
|---|---|
| Two `APPROVED` policy intervals overlap on same scope | Block overlap; never pick arbitrarily |
| Two renewal versions touch without intersecting | Pick exact temporal candidate; no false overlap |
| Gap in owner effective interval | Fail closed; route to governance |
| Overlapping owner effective intervals | Fail closed; flag owner ambiguity |
| Approver is requester under two team aliases | Reject SoD if same principal |
| Backdated approval | Never legitimize past usage outside special workflow |
| Revocation concurrent with publication | Versioned transactional decision |
| Policy registry timeout | Reject/hold per staleness contract |
| Expired control attestation | `CONTROL_NOT_VERIFIED` |
| `UNKNOWN`/`ERROR` rule evaluation | Never treat evidence as `FINAL` |
| Zero denominator | `UNKNOWN`/`ERROR`, never arbitrary 0% or 100% |
| Exact count/fraction cap match | Inclusive pass if all other gates pass |
| One record over count cap | Reject |
| Rate exceeds cap while count is below | Reject |
| Count exceeds cap while rate is below | Reject |
| Changed business purpose | `NO_EXCEPTION_SCOPE` |
| Rule binary changed under same label | Detect checksum/version conflict |
| Repeated consecutive policy renewals | Escalate risk debt |
| Closing while remediation unverified | Reject closure |
| Consumer read revision before revoke | Trace exact evidence and conditions at that time |
| Consumer read revision after revoke | Detect control violation |
| Sensitive raw access | RBAC/ABAC, masking, and audit |
| Correction/backfill of defective data | New snapshot/restatement; retain history |
| Financial critical mismatch | Hard gate regardless of waiver request |
| Notification replay | Idempotent outbox and deduplication |

## 24. Exception Governance Implementation Checklist

- [ ] Every finding has dataset/rule/version/scope and source snapshot.
- [ ] All six DQ dimensions have grain-accurate numerators/denominators and evidence coverage.
- [ ] Raw quality result and exception disposition occupy separate columns.
- [ ] Publication/consumer approval is a separate decision layer.
- [ ] Rule catalog identifies critical hard gates per published policy.
- [ ] No standard waiver path exists for unwaivable rules.
- [ ] Requests specify business purpose, rationale, and impacted consumers.
- [ ] Scope locks dataset, rule, version, region/source/partition, and time window.
- [ ] Exceptions specify both max affected count and max fraction, both enforced.
- [ ] Numerator/denominator/ratios are compared using unrounded `NUMERIC`/`BigDecimal`.
- [ ] Zero-denominator ratios return `UNKNOWN`/`ERROR`, never auto-100%.
- [ ] Requester, dataset owner, approver, steward, deputy, and source owner follow RACI.
- [ ] SoD verifies principals/roles/authorities, not just team strings.
- [ ] Owner history is effective-dated with zero overlaps/gaps in scope.
- [ ] Upon owner change, exceptions undergo handover/recertification per policy.
- [ ] `APPROVED` has signed actor and `approved_at`; `SUBMITTED` holds no authority.
- [ ] No retroactive exception approvals without specialized workflows/approvals.
- [ ] Mandatory `valid_from` and `expires_at` over half-open intervals.
- [ ] Exact `expires_at` transitions to `EXPIRED`, with no silent renewal.
- [ ] `revoked_at` and `closed_at` tracked independently of expiry.
- [ ] Compensating controls have clear evidence, owners, and effectiveness.
- [ ] Remediation due date and expiration tracked as two separate SLAs.
- [ ] Pre-expiry warnings `T−48h`/`T−24h` have assigned recipients and ACKs.
- [ ] Cap breaches halt exception usage even before expiry.
- [ ] `PENDING`/`ERROR` evidence cannot receive exceptions.
- [ ] Hard gates and SoD enforced server-side/transactionally, never trusting frontend.
- [ ] SQL and application languages share identical reason priority ordering.
- [ ] Candidate resolution supports non-overlapping temporal renewals while catching real overlaps.
- [ ] Renewals create new IDs/versions/approvals without mutating historical rows.
- [ ] Append-only audit captures all submit/approve/revoke/close/handover events.
- [ ] Publication decisions persist `decision_asof`, policy version, and evidence snapshot.
- [ ] Policy caches use versioning/invalidation and fail-closed staleness limits.
- [ ] Transaction/TOCTOU controls guard concurrent revocations and publications.
- [ ] Consumer notifications, idempotent corrections, and restatements are implemented.
- [ ] Dashboards display raw DQ health, coverage, exception state, and owner worklists.
- [ ] PII/sensitive fields accessible solely via RBAC/ABAC/masking/audit.
- [ ] Gold: 15 findings, 13 policies, 3 accepted / 12 ineligible.
- [ ] Gold: 50 test IDs covering expiry boundaries, owner changes, pending/control/cap cases.
- [ ] Exception approval count is never turned into a "higher is better" KPI.
- [ ] Decisions are reproducible from time, owner, rule, source, and approval history.
- [ ] Demo limitations (auth, bitemporal renewals, execution tests) are explicitly documented.

## 25. Summary

1. **A quality exception is a temporary, scope- and purpose-bounded authorization to accept risk**, not fixing a `FAIL` rule outcome or beautifying quality metrics.
2. **Time bounds are strict:** `[valid_from,expires_at)` and `revoked`/`closed` events must be verified at data usage time. Expiration is immediate at the boundary with zero silent grace.
3. **Clear accountability:** requester, accountable owner, deputy, steward, source custodian, and risk approver must maintain separated roles/authorities; owner changes require history and recertification.
4. **Limits work only when continuously enforced:** scope (dataset/rule/version/region/purpose), count cap, fraction cap, finality, control evidence, and critical hard gates.
5. **Approval does not automatically grant publication permission:** a dataset still `FAIL`ing quality rules may be used only for a specified purpose and must never be reused for other sensitive workloads.
6. **Renewals require new decisions**, append-only audits, and assigned suppression/expiry/remediation workflows—never overwrite old TTLs or rely on cached approvals post-revocation.
7. The **15 findings × 13 policies** sample dataset produces **3 `ACCEPTED_WITH_EXCEPTION` and 12 ineligible**, demonstrating expiration, revocation, missing approvals, invalid owners/controls/evidence, and financial hard gates.
8. The ultimate goal of **DATA_QUALITY** remains **fixing root causes and safeguarding evidence-backed data usage** across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**—not accumulating exceptions to mask defects.

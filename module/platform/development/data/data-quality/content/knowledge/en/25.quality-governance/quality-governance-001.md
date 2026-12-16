# Assigning Data Owners, Stewards, and Consumers

An orders dataset reports `98%` source completeness. The pipeline has evaluated all received records, yet **30 records are quarantined**, including **12 records violating the amount rule**. Operations says the source has not sent enough data, the data team says "the job is green", Finance needs to close the numbers, while the operations dashboard wants to keep displaying valid records. **Who has the authority to decide, who must fix, who must verify, and who accepts the risk?**

This is a **data quality governance** problem that cannot be solved with a single `COUNT(*)` query or an aggregate metric. If multiple people hold the title "owner" without defined **scope, responsibilities, approval authority, deadlines, and escalation paths**, defects can be bounced around until usage deadlines expire. Conversely, a technical administrator with permission to modify tables does not automatically have the authority to **change business definitions** or **authorize using bad data**.

The lesson **"Assigning Data Owners, Stewards, and Consumers"** belongs to the **Quality Governance** chapter of the **DATA_QUALITY** module. Within the module scope, quality must be evaluated across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, alongside profiling, rules/metrics, anomaly detection, error quarantine, pipeline monitoring, and **SQL/Java** controls—not format checks alone. This lesson focuses on the **authorization and accountability mechanisms** so those techniques actually drive action and sound usage decisions.

> **Principle:** The **Data Owner** is accountable for the semantics, policies, and quality posture of a data product within the assigned scope; the **Data Steward** maintains definitions, standards, quality records, and coordinates remediation; the **Data Custodian** operates, protects, and recovers infrastructure/data per policy; the **Data Producer** is accountable for upstream source outputs; the **Data Consumer/Consumer Owner** defines purpose, acceptance thresholds, and usage risk. Roles may be held by one person or multiple teams depending on the organization, but **decision authority must be clearly delineated and auditable**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data owner**, **business steward**, **technical custodian/operator**, **data producer**, and **data consumer**.
2. Design **ownership scope** by data product, source, field, rule set, cohort/tenant, and intended purpose; avoiding "owners" who exist only in a directory.
3. Build a **RACI** matrix with **exactly one Accountable party per decision/scope**; separating execution (Responsible) from approval authority.
4. Identify who is authorized to approve **metric definitions, quality thresholds, rule changes, source defects, reference fixes, temporary exceptions, and publication/restatement**.
5. Establish quality contracts with **metric definition, numerator/denominator, source manifest, hard gates, version, evidence, SLA, and consumer purpose**.
6. Handle an incident with simultaneous **20 unarrived events**, **30 quarantined events**, and diverging requirements between Finance and Ops.
7. Distinguish a technical **`TEST_PASS`** verdict from a data readiness verdict (**`READY`/`BLOCK`/`READY_WITH_LIMITATIONS`**).
8. Use **PostgreSQL 15+** to model effective-dated assignments, RACI, consumer contracts, issues, exceptions, and audits.
9. Use **Java 17+** to simulate decisions enforcing owner checks, evidence, and per-consumer usage permissions.
10. Design **handover, escalation, privacy, audit, change management**, and worked scenario exercises.

## 2. Why Does Data Quality Need Accountable People?

Quality is not an intrinsic property of a column or file. A `merchant_id` may be syntactically valid yet **absent from the reference at event time**; a source receiving 980/1,000 records may suffice for an exploratory dashboard yet **be insufficient for settlement**. A table with the right total row count can still **miss one key and duplicate or include an extra key**.

Without clear assignments, the following questions go unanswered:

- Who defines what constitutes a **valid order**?
- Who proves the source was supposed to send **1,000**, not **980**?
- Who verifies **raw→accepted→fact→publication reconciliation**?
- Who handles the 30 events in quarantine, and who handles the 20 events not yet received from the source?
- Who is authorized to **modify rules**, who is authorized to **fix references**, and who deploys changes?
- Who may **grant an exception**, for which consumer, and for how long?
- Who confirms a dataset is sufficient for **Finance Settlement**, yet only a preview for **Ops**?
- Who is responsible for notifying consumers when a **new revision supersedes an old one**?
- Who ensures **access controls and retention** when opening logs or raw events for investigation?

**Quality governance** connects **technical evidence** to **business decision authority**. It does not replace SQL checks, profiling, or monitors; it determines **alert recipients, impact scope, permitted actions, incident closure criteria, and long-term accountability**.

## 3. Role Terminology: Do Not Translate "Owner" Into Universal Authority

| Role | Core Responsibility | Not Automatically Authorized To |
|---|---|---|
| **Data Owner** | Accountable for the data product, definitions, quality policies, remediation priority, and scope boundaries | Override legal, security, or mandatory requirements of another consumer |
| **Data Steward** | Maintains data dictionary, business rules, metric contracts, profiling evidence, issue triage, and remediation tracking | Unilaterally approve financial risk or grant sensitive data access |
| **Data Custodian / Platform Operator** | Operates storage, ingestion, lineage, backups, idempotency, policy-based access control, and service recovery | Alter the meaning of `valid_order` or unilaterally waive business errors |
| **Data Producer / Source Owner** | Accountable for upstream source outputs, source manifests, IDs, schema contracts, and retries/corrections | Force consumers to accept bad data or remove quality gates |
| **Data Consumer** | Uses data for approved purposes, complies with labels/expiry, reports defects, and reconciles outputs | Change source/raw definitions or reuse data outside approved purposes |
| **Consumer Owner** | Decides readiness conditions **for their own use case**, assesses impact, and accepts limitations within allowed scope | Bypass hard gates for privacy, legal compliance, integrity, or another consumer's authority |
| **Reference Data Owner/Steward** | Manages reference sources, SCD effectiveness, mappings, releases/versions, and corrections | Retroactively edit raw events without audit |
| **Security/Privacy Owner** | Sensitivity classification, access policies, breach handling, security control approvals | Replace domain accountability for defining business metrics |
| **Incident Commander/Service Owner** | Coordinates multi-team incidents, manages timelines and remediation status | Turn an unverified incident closure into `READY` data |

**One person may hold multiple roles**—for example, a business domain manager acting as both Data Owner and Consumer Owner. However, systems must record **which role is exercised for each decision**, preventing "self-approving one's own exception" when policy requires two independent parties.

### 3.1. An Owner Does Not Have to Write SQL

The Data Owner must have **sufficient authority to set expectations and enforce accountability**, without necessarily operating the database directly. When a `merchant_id` check fails, the Data Steward can quantify affected cohorts/impact, the Reference Owner repairs the reference source, the Custodian executes reprocessing, and the Consumer Owner decides which projection is usable.

### 3.2. "Manager" May Refer to Two Different Functions

In Vietnamese, *"người quản lý dữ liệu"* is sometimes used for **Data Steward** (governing definitions and policies) and sometimes for **Data Custodian** (holding and operating data). Role assignment documents must therefore specify **role codes, permission descriptions, deliverables, and handoffs** rather than using a generic "manager" title.

## 4. Separating Business Ownership from Operational Authority

Four dimensions of authority must be separated:

1. **Definition authority:** business grain, required fields, rules, and per-use-case thresholds.
2. **Execution authority:** modifying pipelines, deploying schemas, operating quarantine/retries, managing infrastructure.
3. **Usage decision authority:** `READY`/`BLOCK`/`READY_WITH_LIMITATIONS` per consumer, expiry, and impact.
4. **Risk and access governance authority:** security/privacy/legal, sensitive data classification, retention.

An organization may structure authority as follows:

```text
Business Data Owner ── approves definition/policy/priority
        │
        ├── Data Steward ── defines/monitors evidence,
        │                   triages issues, tracks remediation
        │
        ├── Source Producer ── fixes upstream completeness/accuracy
        │
        ├── Reference Owner ── repairs governed mappings/SCD
        │
        └── Data Custodian ── runs storage, quality checks,
                             replay, deployment, audit
                  │
                  ▼
            Curated Data Product
                  │
         ┌────────┴─────────┐
         ▼                  ▼
    Finance Consumer     Ops Consumer
    Owner                Owner
    settlement hard      preview with limitations
    gates                only if authorized
```

**Quality reports may be produced by the Custodian**, yet **that does not make the Custodian the Data Owner**. Likewise, the Data Owner cannot unilaterally authorize using an erroneous projection for Finance if the Consumer Owner and control policies forbid it.

## 5. Choosing the Right Ownership Grain

A single row `dataset_name=orders` with `owner=team-data` is usually insufficient. Specify:

| Scope Dimension | Question |
|---|---|
| **Data product** | `orders_curated` or raw `order_events`? |
| **Source** | `ORDER_API`, payment gateway, CRM CDC? |
| **Tenant/domain** | `T1` or all tenants? Who holds cross-tenant authority? |
| **Entity/grain** | One event, one order, one line item, or one settlement? |
| **Business field** | Is `amount_minor` owned by Finance or Orders domain? |
| **Metric/rule** | Does `order_completeness_rate` have a different metric owner than the data product owner? |
| **Reference dataset** | Who owns merchant mappings, currency rates, and effective periods? |
| **Consumer purpose** | Settlement, operations, exploratory analytics, or ML models? |
| **Environment** | Production vs. sandbox and legal jurisdictions? |
| **Time/version** | From when is the owner effective, and who covers absences? |

**Do not assign a vague "98% completeness" issue**; assign by **dataset, partition/source, window, rule, severity, and consumer**. An issue may have **one accountable Data Owner at the data-product level**, one **responsible Source Owner** for missing records, and a **Consumer Owner** deciding business impact.

### 5.1. Many-to-One Relationships Do Not Mean Ownerless

A data product may have **multiple Data Stewards** by region/column and **multiple Consumers**, yet at any given point in time and decision scope you must know **who holds final accountability**. When two owners co-sign the same metric under conflicting policies, resolve it through **ownership governance** rather than letting the pipeline pick the first row from an assignment table.

### 5.2. Handovers Require Effective Time Intervals

An outgoing owner is effective until `2026-12-01T00:00Z`, and the incoming owner starts at that exact instant. Use half-open intervals `[valid_from,valid_to)`:

- Two owners both `ACTIVE` over an overlapping interval → **`CONFLICTING_ACCOUNTABILITY`**.
- An interval with no assigned owner → **`OWNER_GAP`**.
- New owner not yet approved/provisioned → **`PENDING_HANDOVER`**; cannot be marked complete.

Handovers require a list of open incidents, alert subscriptions, quality rules, active waivers, source/reference contacts, consumer contracts, access/approvals, and runbooks. **Editing a single "owner name" cell** is insufficient.

## 6. RACI: Who Executes, Who Is Accountable?

RACI stands for:

- **R – Responsible:** person/team directly performing the work; multiple `R`s are allowed.
- **A – Accountable:** party with final decision authority and accountability; **one `A` per action within scope**.
- **C – Consulted:** parties whose input must be sought, usually before deciding.
- **I – Informed:** parties notified of the outcome.

"**Exactly one `A`**" is a helpful governance design rule for **each action/scope**. It is not a universal law; if an approval process requires **dual sign-off**, separate the **`A` for the decision** from **mandatory co-approvers**. Do not cram dual-approval mechanics into a single RACI cell.

### 6.1. Illustrative RACI Matrix

| Action / Decision | Data Owner | Data Steward | Source Producer | Custodian | Consumer Owner | Reference Owner |
|---|---|---|---|---|---|---|
| Approve data product definition | **A** | **R** | C | C | C | I |
| Define DQ metric/rule | **A** | **R** | C | C | C | C |
| Fix completeness at source | C | C | **A/R** | R if connector bug | I | — |
| Coordinate quality incident | **A** | **R** | R per root cause | R per root cause | C | R per root cause |
| Fix SCD mapping/reference | C | C | I | R on deploy | C | **A/R** |
| Fix transactions, retries, sinks | C | C | C | **A/R** | I | — |
| Approve Finance consumer `READY` | C | R provides evidence | C | R verifies publication | **A** (Finance) | C |
| Approve limited Ops preview | Mandatory co-approver | **R** prepares evidence | C | R enforces filter/expiry | **A** (Ops) | C |
| Approve business restatement | **A** for data correction | **R** builds impact/diff | C | R executes | Per-consumer ACK/approval | C |
| Review sensitive access rights | C | R metadata/classification | C | R enforcement | C | C |

**Depending on the organization**, Finance may be `A` for the final financial sign-off while the Data Owner is `A` for dataset changes. Record **two distinct actions** so two `A`s never conflict in one action. For privacy/access, **Security/Privacy Owner** can be a dedicated `A` in the detailed matrix; that column must not be omitted from actual workflows.

### 6.2. Example: Two Decisions on the Same Incident

- **Action 1 – `APPROVE_SOURCE_REPAIR_PLAN`:** `A` = Source Owner; `R` = Source Engineering; `C` = Data Steward and Data Owner.
- **Action 2 – `APPROVE_FINANCE_SETTLEMENT`:** `A` = Finance Consumer Owner; `R` = Finance data operations; `C` = Data Owner/Steward and Custodian.

Both actions have different `A`s without conflict. Authority to approve a source repair does not grant authority to force Finance to use incomplete figures.

## 7. Decision Authority Must Pair with Evidence Responsibility

An actionable assignment must answer:

```text
WHAT:       action / data product / metric / rule
SCOPE:      source, tenant, partition, window, consumer
WHO:        A, R, C, I and backup
AUTHORITY:  approval type, granted permissions, non-waivable gates
WHEN:       effective_from/to, response deadline, escalation
INPUT:      required evidence and source-of-truth
OUTPUT:     decision record, reason, version and owner
AUDIT:      who approved, when, what changed, expiry
```

For instance, a `Data Steward` should not simply get a task saying "investigate quality". The task should specify: **check source manifest `T1/W0`, raw unique counts, and quarantine reasons; identify affected partitions; report to Data Owner before 11:00**.

### 7.1. Accountable Parties Need Commensurate Authority

If a Data Owner is held accountable for source completeness yet **lacks authority to require the Source Owner to fix upstream data**, there must be an organizationally recognized escalation path. If a Custodian is told to block publication yet the platform lacks a policy gate, that is a **control gap to be remediated**, not merely a behavioral failure.

## 8. Running Fixture: `orders_curated` Serving Two Consumers

Fixed scenario data:

```text
data_product            = orders_curated
tenant                  = T1
source                  = ORDER_API
source_snapshot         = source-W0-v1
window_utc              = [2026-12-10T10:00:00Z,
                           2026-12-10T10:10:00Z)
as_of                   = 2026-12-10T10:20:00Z
source_manifest         = CLOSED, VERIFIED
expected_unique         = 1000
observed_raw_unique     = 980
accepted_unique         = 950
quarantined_unique      = 30
pending_unique          = 0
source_missing_count    = 20
fact_rows               = 950
fact_key/value_diff     = 0
security_incident_count = 0
```

The **30 quarantined events** have **one primary reason per event** in the fixture:

| Reason | Unique Events | Direct Owner to Fix/Investigate |
|---|---:|---|
| `INVALID_AMOUNT` | **12** | Source Producer + Orders/Finance domain |
| `MISSING_MERCHANT` | **10** | Source Producer |
| `UNKNOWN_MERCHANT_REF` | **8** | Reference Data Owner/Steward |
| **Total** | **30** | Data Steward consolidates and tracks |

In addition, **20 unique events have not arrived from the source** per the expected manifest of 1,000; these are **not** among the 30 quarantined records. If the manifest provides only a count, **never fabricate event IDs** for the 20 missing records.

### 8.1. Ratios Must State Explicit Denominators

\[
\text{source coverage}
=\frac{980}{1000}=98\%.
\]

\[
\text{observed quarantine rate}
=\frac{30}{980}\approx3.0612\%.
\]

\[
\text{decision coverage}
=\frac{950+30}{980}=100\%.
\]

\[
\text{usable coverage vs source expectation}
=\frac{950}{1000}=95\%.
\]

**`decision coverage=100%` does not mean the source is complete.** Unarrived records must not be "evaluated as `PASS`". An error rate over 980 observed records does not predict whether the 20 missing records contain errors.

### 8.2. Expected Decisions for the Two Consumers

**Finance Settlement** has a data usage contract requiring:

- Verified source manifest, **100% expected unique**.
- Zero unresolved blocking amount/reference errors.
- Accepted→fact key/value parity and accurate amounts/currencies.
- On-time publication cutoff, access controls, and revision.
- Source gaps may not be waived via a preview waiver.

For this fixture: **Finance = `BLOCK` / `NOT_READY`**.

**Ops Dashboard** may receive the **950 accepted events** in a **limited preview** if:

- Only accepted facts with verified parity and authorization are shown.
- **20 missing source** and **30 quarantined excluded** are explicitly disclosed.
- Not used for settlement; preview is never labeled full coverage.
- **Approved by both Data Owner and Ops Consumer Owner**, with owner, reason, and expiry.
- Zero hard security/privacy failures; no override exposing restricted data.
- If expired or missing dual approval, **`BLOCK`**.

With a **valid approval in the fixture**: **Ops = `READY_WITH_LIMITATIONS`**, not full `READY`.

## 9. Responsibility Map Across the Data Lifecycle

| Stage | Evidence | Responsible | Accountable for Corresponding Decision |
|---|---|---|---|
| Source event creation | Source event ID, hash, manifest, source contract | Source Producer | Source Owner |
| Ingestion | Attempts, offsets, schema, operational quarantine | Custodian | Platform/Service Owner |
| Standardization | Field normalization, units, mappings | Steward + Custodian | Data Owner for semantics; Custodian for implementation |
| Validation | Rule version, decision, reason, affected keys | Steward, rule implementer | Data Owner for policy |
| Reference lookup | SCD effective matches, missing/overlaps | Reference Steward/Owner | Reference Data Owner |
| Raw→fact materialization | Unique key/value parity, transaction/outbox | Custodian | Platform/Service Owner for implementation integrity |
| Publish | Publication version, consumers, ACL, checksum | Custodian | Consumer Owner for usage; Data Owner for corrections |
| Monitoring | Freshness, completeness, drift, alert routing | Steward + Custodian | Data Owner for quality |
| Issue/exception | Incident record, waiver, SLA, owner | Steward | Data Owner or decision owner |
| Consumer usage | Scope, labels, expiry, outcome/error reports | Consumer team | Consumer Owner |

**Two accountable parties at two different layers do not necessarily mean "two `A`s" for one action.** Define actions distinctly: **"deploying transaction code"** differs from **"accepting business conditions for settlement"**.

### 9.1. Do Not Dump Every Defect on the Data Steward

The Steward receives and triages issues, but if 20 events were never sent by the producer, the Steward cannot fabricate those events. If an SCD reference is wrong, the data product Steward can quantify impact, while the Reference Owner must fix it within the **reference source-of-truth workflow**.

## 10. Responsibility Registry Must Be Versioned and Effective-Dated

A minimal assignment table:

| Field | Meaning |
|---|---|
| `dataset_id` | Data product with governance scope |
| `role_code` | `DATA_OWNER`, `DATA_STEWARD`, `DATA_CUSTODIAN`, `SOURCE_PRODUCER`… |
| `principal_id` | Stable person/group identifier; never use display name as key |
| `scope_key` | Dataset/tenant/source/field/consumer for finer-grained role assignments |
| `valid_from/valid_to` | Half-open effective interval |
| `assignment_status` | `PROPOSED`, `ACTIVE`, `REVOKED` |
| `approval_ref` | Who approved the assignment per policy |
| `delegated_from` | Delegator and scope, if applicable |
| `backup_principal` | Substitute during absence, with activation conditions |
| `effective_policy_version` | Workflow/permissions governing that period |
| `evidence_ref` | Verified source of assignment |
| `review_due_at` | Scheduled responsibility review date |

Do not check only "is there an owner right now?". For RCA reports, you must know **who was owner when the incident occurred**, rather than retroactively attributing old decisions to a new owner.

### 10.1. Preventing Overlapping Owners and Owner Gaps

Required checks:

```text
for each governed dataset + scope + point in time:
  active accountable DATA_OWNER count = 1
  no overlapping approved DATA_OWNER intervals
  owner principal is active/authorized
  delegated approvals limited by scope/expiry
  RACI A exists for every mandatory action
  on-call backup and escalation are reachable
```

When an owner changes, do not simply update a row in place. Use **append-only assignment history** or close the old interval and open a new one with approval and migration of open issues. Reject `COALESCE(owner,'platform')` because it silently transfers business accountability to an engineering team without agreement.

## 11. Assigning Responsibility by Defect Type

Note on cross-reference? No: this lesson's governance fixture is specifically **`orders_curated/T1/source-W0-v1`**.

| Signal | Who Detects | Who Fixes | Who Verifies Fix | Who Is Impacted |
|---|---|---|---|---|
| Manifest expected = 1,000, observed = 980 | Monitor, Steward | Source Producer | Source Owner + Steward reconcile manifest | Finance, Ops |
| 12 `INVALID_AMOUNT` | Rule engine, Steward | Source Producer + business SME | Data Owner/Finance amount semantics; Custodian replays | Finance and amount analytics |
| 10 `MISSING_MERCHANT` | Validity/completeness rule | Source Producer | Steward reconciles source correction | Finance/Ops depending on field |
| 8 `UNKNOWN_MERCHANT_REF` | Referential integrity rule | Reference Owner | Reference Steward + domain owner verify effectiveness | Consumers using merchant breakdown |
| Accepted→fact key mismatch | Reconciliation job | Custodian | Platform owner + Steward verify diff = 0 | All affected consumers |
| Publication past cutoff | Timeliness monitor | Pipeline/platform or Source depending on first divergence | Service and consumer owners | Finance |
| Data leak/cross-tenant | Security monitor | Security incident response + Custodian | Security/Privacy Owner | All authorized consumers |

**Route by proven root cause**, not by dashboard symptoms. While root cause is unknown, the Steward serves as **triage owner** to prevent "nobody owns it", without replacing the root-cause owner once identified.

### 11.1. Avoiding Duplicate Tickets for One Root Cause

Three teams might open tickets for slow P1, missing manifest, and downstream freshness. Use a shared `incident_id` with sub-tasks for producer, custodian, reference owner, and consumer. Maintain links across **source issue, DQ rule violations, downstream impact, approvals, and remediation runs**.

## 12. Quality Rules Also Have Owners

A rule register should contain more than a SQL expression. Minimum fields:

```yaml
rule_id: ORDERS_AMOUNT_POSITIVE
rule_version: v4
data_product: orders_curated
business_definition: positive amount for submitted sale
grain: tenant+source+event_id
scope: accepted sale events
sql_predicate: amount_minor > 0
severity: CRITICAL_FOR_SETTLEMENT
rule_owner_role: DATA_OWNER
rule_steward_role: DATA_STEWARD
technical_implementer_role: DATA_CUSTODIAN
consumer_policies:
  FINANCE_SETTLEMENT: BLOCK_IF_ANY_VIOLATION
  OPS_DASHBOARD: EXCLUDE_INVALID_FROM_PREVIEW
evaluation_population: deduplicated_raw_unique
unknown_handling: QUARANTINE_AND_ESCALATE
effective_from: 2026-12-01T00:00:00Z
approval_ref: dq-rule-approval-v4
required_evidence:
  - source_snapshot
  - manifest
  - decision_reason
  - accepted_fact_key_diff
```

This is a **hypothetical content template**. Do not assume every sale across other business domains has `amount > 0`; refunds, adjustments, or zero-price promotions may follow different rules. The Data Owner/Finance must confirm business semantics before enforcement.

### 12.1. Who May Change Thresholds?

Changing `error_rate<=1%` to `<=5%` raises the `PASS` rate without proving the source improved. Require:

1. A change request stating **metric definition, cohort, numerator/denominator, and use case**.
2. Historical analysis, counterfactuals, and false positives/false negatives.
3. Data Owner approval of the quality policy.
4. Consumer Owner confirmation of impact if SLA/decisions change.
5. Security/Legal approval if sensitive data or compliance is affected.
6. Custodian/Engineer implementation and testing.
7. Recording **rule/policy version, effective time, approval, and rollback plan**.
8. Post-change monitoring without overwriting metric history.

### 12.2. Rule Owner and Incident Owner May Differ

The person approving freshness thresholds is not necessarily the person fixing a stalled connector. The Rule Owner decides **what counts as a defect**, while the Service Owner investigates **why the threshold is currently breached**.

## 13. Producer-to-Data-Product Contract

A **data contract** should specify:

- Identity/grain: `tenant,source_system,event_id` as unique business event, and what constitutes a correction.
- Schema and semantic version: money units, timezone, required fields, enums.
- Delivery cadence and cutoff: daily/batch/stream, expected partitions, watermark/grace.
- Manifest: expected unique count, checksum/key inventory, close/verified state.
- Retry semantics: same event ID/hash duplicate is a no-op; different hash is a conflict.
- Reference dependencies: merchant mapping version, valid-time lookup.
- Quality responsibilities: rule owner, source remediation owner, technical operation owner.
- Error interface: quarantine with reason, raw ref, retention, replay path.
- Incident SLA: alert ACK, first response, repair deadline, escalation.
- Change notification: producer schema release, reference version, data availability.
- Lineage/privacy: source of truth, classification, authorized downstream use.

**The producer is obligated to supply evidence**, not just drop a file. `COUNT(raw)=980` does not prove 1,000 events were delivered if the manifest is unverified. When a source does not publish a manifest, coverage is `UNKNOWN_SOURCE_COMPLETENESS` or a labeled baseline estimate—never set `expected = observed`.

## 14. Consumer Contract: "Good Quality" Depends on Purpose

Two consumers using the **same snapshot** can have **different readiness verdicts**.

| Condition | Finance Settlement | Ops Dashboard |
|---|---|---|
| Source manifest verified | Mandatory | Mandatory to know gap size; if missing, `BLOCK`/`UNKNOWN` |
| Source unique coverage | 100% | May preview when incomplete; must disclose |
| Invalid amount | 0 unresolved | Must not display invalid records |
| Unknown merchant reference | Rejected in settlement | Exclude/label, limited review |
| Accepted→fact key/value parity | Mandatory | Mandatory for accepted projection |
| Timeliness | Settlement deadline | Provisional display SLA, with expiry |
| Security/access | Non-waivable | Non-waivable |
| Publication revision | Approved current revision | Labeled preview version |
| Exception approval | Preview waiver cannot replace settlement hard gates | Data Owner + Ops Consumer Owner |
| Fixture result | **`BLOCK`** | **`READY_WITH_LIMITATIONS` if dual-approved** |

**Do not interpret this as "Ops allows bad amounts"**: Ops may use only the **950 accepted events with valid values and verified fact parity**. Invalid records remain quarantined; the 20 missing source events must still be publicly noted. When a preview is approved, labels must state **as-of, source coverage, excluded record classes, owner, expiry, and intended use**.

### 14.1. Three Distinct Statuses Exist

```text
TEST_EXECUTION:
  PASS / FAIL / SKIPPED / INFRA_ERROR

QUALITY_EVIDENCE:
  MEASURED_FINAL / PROVISIONAL / UNKNOWN
  / NOT_COMPARABLE / MISSING_MEASUREMENT

CONSUMER_READINESS:
  READY / READY_WITH_LIMITATIONS / BLOCK
  / NOT_READY / UNKNOWN
```

For example, technical tests execute cleanly (`TEST_EXECUTION` = `PASS`) and accurately detect 30 quarantined and 20 missing events; that is **test `PASS`**, not **Finance `READY`**. The Data Steward may certify that metric reports are accurate while **not** being authorized to make Finance's usage decision.

## 15. Quality Exceptions Must Be Governed, Not a Checkbox

A valid waiver/exception requires:

```text
exception_id
dataset / tenant / source_snapshot / time window
consumer_id and approved purpose
reason codes, affected fields/records and risk assessment
scope of usable projection (e.g. accepted-only)
specific controls NOT waived
Data Owner approval (who, when, approval_ref)
Consumer Owner approval (who, when, approval_ref)
Security approval if required by policy
start_at, expires_at, auto-revocation conditions
monitoring/evidence links and issue IDs
notification and display disclaimer
rollback/stop-use obligation
review cadence, status and audit history
```

### 15.1. Controls That Cannot Be Bypassed via Data-Quality Waivers

Never use a DQ waiver to bypass:

- Unauthorized access / cross-tenant / PII exposure.
- Legal requirements or mandatory retention rules.
- Financial integrity where Finance contracts forbid waivers.
- Unresolved source identity/payload conflicts if event duplication is possible.
- Accepted→fact key or amount mismatches within the projection being served.
- Decisions from an unauthorized party or an expired approval.

**Waiving a threshold** does not **delete the incident**. Quarantine records and the 20 missing source events remain open issues with owners and remediation deadlines; a waiver only bounds **temporary usage scope**.

### 15.2. Handling Waiver Expiration

Suppose a preview is approved until `11:00 UTC`:

- At `10:20`, with valid dual approval → `READY_WITH_LIMITATIONS` is allowed.
- At **`11:00:00`** under `[approved_at,expires_at)`, the waiver **expires**.
- If data is still incomplete, readiness reverts to **`BLOCK`** for new previews; caches/consumers must enforce expiry.
- Extending requires a **new approval/version**, never mutating the old `expires_at` without audit.

## 16. Lifecycle of a Quality Issue

```text
DETECTED
  │
  ├─► TRIAGED (scope/severity/owner/consumer impact)
  │       │
  │       ├─► ASSIGNED (responsible + accountable)
  │       │       │
  │       │       ├─► IN_REMEDIATION
  │       │       │       │
  │       │       │       ├─► VALIDATING_FIX
  │       │       │       │       ├─► RESOLVED_VERIFIED
  │       │       │       │       └─► REOPENED
  │       │       │       └─► ESCALATED
  │       │       └─► ESCALATED
  │       └─► UNKNOWN_OWNER → BLOCK_RELEASE / ESCALATE
  └─► FALSE_POSITIVE_CONFIRMED (with evidence/approval)
```

**A waiver is not a "fixed" state.** An issue can remain `IN_REMEDIATION` while Ops gets a limited preview. Closing an issue requires **fix evidence**, source/replay reconciliation, consumer notification, and regression checks—not merely "the alert disappeared".

### 16.1. Required Fields for Each Issue

| Field | Purpose |
|---|---|
| `issue_id/source_snapshot/rule_version` | Reproduce the exact incident |
| `business_impact` | Affected consumers, loss severity, deadline |
| `affected_unique_count` | Affected population with denominator |
| `key_evidence_ref` | Restricted link to keys without leaking PII |
| `root_cause_owner` | Party tasked with fixing the root cause |
| `triage_steward` | Coordinates and tracks progress |
| `accountable_owner` | Accountable owner / closure approver |
| `severity/status/created_at` | Operational tracking |
| `SLA/next_update_at` | Prevents dropped accountability |
| `remediation_run_id` | Versioned recovery/replay identifier |
| `validation_proof` | Raw→decision→fact parity |
| `consumer_ack` | Confirmation of impact/recovery |
| `waiver_id` | If a time-boxed preview is active |

### 16.2. Root Cause May Be Unknown When the Issue Is Created

Initially only **missing 20** is observed. The Steward takes **coordination** ownership and creates a source task without prematurely blaming producer, broker, connector, or manifest. After profiling by source partition and offset, the root-cause owner is assigned to the appropriate team. While root cause is unknown, keep a **default triage owner** and never mark the incident resolved.

## 17. Escalation, Response SLAs, and Backup Accountability

An illustrative model:

| Level | Condition | Required Responders |
|---|---|---|
| P0 | Data leak, erroneous published settlement, cross-tenant | Security/Incident Commander + Data/Consumer Owners respond immediately |
| P1 | Finance cutoff blocked by missing source or critical amount | Source/Domain Owner takes issue, Custodian blocks publication, Steward coordinates |
| P2 | Temporary preview missing data with owner/expiry | Steward creates issue, Ops Owner reviews limitations |
| P3 | Metric drift not impacting hard gates | Steward analyzes baseline/source contract |

**This is an illustrative hierarchy**, not a universal SLA. Timelines such as "15-minute ACK" or "4-hour remediation" must be agreed per organization/consumer. When SLAs breach, escalation must reach **someone with actual decision authority**, not just re-email someone who is unavailable.

### 17.1. A Backup Should Not Be "Anyone on the Team"

A backup principal must be explicitly named with matching scoped permissions, and **delegation** must record:

```text
delegation_id, primary_principal, backup_principal
scope, allowed_decisions, valid_from/to
approved_by, activation_reason, audit_ref
```

Never grant a backup authority to approve privacy waivers if the primary lacks that authority. When a Data Owner goes on leave, the delegate taking over must not erase the history of who approved earlier waivers.

## 18. Decision Record: Separating Proposal, Authorization, and Enforcement

A standard usage decision record has three layers:

1. **Proposal:** Steward proposes the action with evidence, risks, and alternatives.
2. **Authorization:** Authorized approvers, potentially requiring independent Data Owner and Consumer Owner; records scope, expiry, and evidence.
3. **Enforcement:** Custodian deploys filters/ACLs/expiry/publication revision; records proof and ACK.

Example `EX-W0-OPS-01`:

```text
proposal_by: u-steward
dataset: orders_curated
snapshot: source-W0-v1
consumer: OPS_DASHBOARD
purpose: operational preview only
projection: accepted-only (950 unique fact keys)
limitations:
  - 20 expected source events not yet received
  - 30 quarantined events excluded
  - not suitable for Finance Settlement
approval_data_owner: u-owner at 10:18Z
approval_consumer_owner: u-ops at 10:19Z
expiry: 2026-12-10T11:00:00Z
security_incidents: 0
requirement: fact keys and amounts match accepted
result_at_10_20Z: READY_WITH_LIMITATIONS
```

Do not insert an empty `exception` row and backfill approvals later because non-atomic steps could expose unapproved data; the publication gate must verify **all conditions simultaneously** at usage time.

## 19. PostgreSQL 15+: Minimal Governance Model

The examples below use `dqgov_*` tables in an **isolated test database/schema**. Do not run seeds on production or overwrite real tables. Production requires migrations, RBAC, row-level access, append-only audits, organizational directory integration, immutable snapshots, transaction isolation, and legal/retention policies.

### 19.1. Data Product and Effective-Dated Assignments

```sql
CREATE TABLE dqgov_dataset (
    dataset_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_grain TEXT NOT NULL,
    classification TEXT NOT NULL,
    governance_policy_version TEXT NOT NULL
);

CREATE TABLE dqgov_assignment (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    role_code TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    assignment_status TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY (
      dataset_id,role_code,principal_id,valid_from
    ),
    CHECK (
      role_code IN (
        'DATA_OWNER','DATA_STEWARD',
        'DATA_CUSTODIAN','SOURCE_PRODUCER',
        'REFERENCE_OWNER','SECURITY_OWNER'
      )
    ),
    CHECK (
      assignment_status IN (
        'PROPOSED','ACTIVE','REVOKED'
      )
    ),
    CHECK (
      valid_to IS NULL OR valid_to>valid_from
    )
);
```

A `SOURCE_PRODUCER` assignee may be a source-system team; `principal_id` should point to a **stable directory identity** with an escalation path, not a display name.

### 19.2. Preventing Overlapping Data Owners

In PostgreSQL environments permitting the `btree_gist` extension:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE dqgov_assignment
ADD CONSTRAINT dqgov_one_active_owner_time_range
EXCLUDE USING gist (
  dataset_id WITH =,
  tstzrange(
    valid_from,
    COALESCE(valid_to, 'infinity'::TIMESTAMPTZ),
    '[)'
  ) WITH &&
)
WHERE (
  role_code='DATA_OWNER'
  AND assignment_status='ACTIVE'
);
```

This constraint prevents **two `ACTIVE` owners for the same dataset from having overlapping intervals**. It **does not guarantee an owner always exists**; add a separate query/gate to detect **0 owners**. Nor does it cover finer field/tenant scopes, delegations, revoked history, approval roles, or full transaction-level handovers in more complex models.

**Do not install extensions on production** without change approval/privileges; this is a test schema example. Without `btree_gist`, enforce non-overlapping windows via transactions/triggers/normalized owner intervals and verify concurrency accordingly.

### 19.3. RACI Action Registry

```sql
CREATE TABLE dqgov_raci (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    action_code TEXT NOT NULL,
    role_code TEXT NOT NULL,
    raci_type CHAR(1) NOT NULL,
    policy_version TEXT NOT NULL,
    PRIMARY KEY (
      dataset_id,action_code,role_code
    ),
    CHECK (raci_type IN ('R','A','C','I'))
);

CREATE UNIQUE INDEX dqgov_one_A_per_action
ON dqgov_raci(dataset_id,action_code)
WHERE raci_type='A';
```

The index guarantees **at most one `A` per action**, not **at least one `A`**. Check against a mandatory actions list. Even when a role is `A`, if **no `ACTIVE` principal is assigned**, it remains an **`ACCOUNTABILITY_GAP`**.

### 19.4. Consumer Contracts

```sql
CREATE TABLE dqgov_consumer_contract (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    consumer_id TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    allowed_purpose TEXT NOT NULL,
    allow_limited_preview BOOLEAN NOT NULL,
    require_full_source BOOLEAN NOT NULL,
    require_zero_quarantine BOOLEAN NOT NULL,
    contract_version TEXT NOT NULL,
    active BOOLEAN NOT NULL,
    PRIMARY KEY (dataset_id,consumer_id)
);
```

**Security policy is not a consumer-bypassable checkbox**; every consumer must pass common security/privacy hard gates first, even when a contract has `allow_limited_preview=TRUE`.

## 20. PostgreSQL: Evidence, Issues, Exceptions, and Fact Keys

### 20.1. Snapshot Evidence with Explicit Denominators

```sql
CREATE TABLE dqgov_snapshot_evidence (
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    expected_unique BIGINT NOT NULL,
    observed_raw_unique BIGINT NOT NULL,
    accepted_unique BIGINT NOT NULL,
    quarantined_unique BIGINT NOT NULL,
    pending_unique BIGINT NOT NULL,
    critical_quarantine_unique BIGINT NOT NULL,
    security_incident_count BIGINT NOT NULL,
    source_manifest_ref TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    PRIMARY KEY (dataset_id,source_snapshot_id),
    CHECK (window_end>window_start),
    CHECK (expected_unique>=0),
    CHECK (observed_raw_unique>=0),
    CHECK (accepted_unique>=0),
    CHECK (quarantined_unique>=0),
    CHECK (pending_unique>=0),
    CHECK (critical_quarantine_unique>=0),
    CHECK (security_incident_count>=0),
    CHECK (
      accepted_unique+quarantined_unique+
      pending_unique=observed_raw_unique
    ),
    CHECK (
      critical_quarantine_unique<=quarantined_unique
    )
);
```

**Never derive `expected_unique` from observed raw count**; it must come from a closed/verified manifest. Aggregate evidence does not replace **event-key-level reconciliation**; the event/fact tables below illustrate that.

### 20.2. Raw Unique/Decisions and Accepted Facts

```sql
CREATE TABLE dqgov_event (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    PRIMARY KEY (source_snapshot_id,event_id),
    CHECK (
      disposition IN (
        'ACCEPTED','QUARANTINED','PENDING'
      )
    ),
    CHECK (
      (disposition='QUARANTINED'
       AND primary_reason IS NOT NULL)
      OR
      (disposition<>'QUARANTINED'
       AND primary_reason IS NULL)
    )
);

CREATE TABLE dqgov_fact (
    source_snapshot_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (source_snapshot_id,event_id),
    FOREIGN KEY (source_snapshot_id,event_id)
      REFERENCES dqgov_event(
        source_snapshot_id,event_id
      ),
    CHECK (publication_revision>0)
);
```

**Limitation:** the FK does not prevent a `QUARANTINED` event from having a fact row. Verify accepted→fact keys and values before publication; production should enforce this via a state-machine transaction or appropriate trigger. Here `dqgov_event` is already deduplicated by event ID; production must verify raw hash conflicts/correction versions from a separate source delivery log.

### 20.3. Issue Registry

```sql
CREATE TABLE dqgov_issue (
    issue_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    affected_count BIGINT NOT NULL,
    affected_population TEXT NOT NULL,
    severity TEXT NOT NULL,
    responsible_role TEXT NOT NULL,
    triage_principal TEXT NOT NULL,
    issue_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (affected_count>=0),
    CHECK (
      severity IN ('CRITICAL','HIGH','MEDIUM','LOW')
    ),
    CHECK (
      issue_status IN (
        'DETECTED','TRIAGED','ASSIGNED',
        'IN_REMEDIATION','VALIDATING_FIX',
        'RESOLVED_VERIFIED','ESCALATED'
      )
    )
);
```

Issue `MISSING_SOURCE_COUNT` has `affected_population='expected_not_observed'`, avoiding mixing the 20 missing events with the 30 quarantined events. **The same event may trigger multiple reasons** in practice; summing issue counts does not necessarily equal unique affected events.

### 20.4. Time-Bounded Consumer Exceptions

```sql
CREATE TABLE dqgov_exception (
    exception_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
      REFERENCES dqgov_dataset(dataset_id),
    source_snapshot_id TEXT NOT NULL,
    consumer_id TEXT NOT NULL,
    decision_type TEXT NOT NULL,
    allowed_projection TEXT NOT NULL,
    limitations TEXT NOT NULL,
    data_owner_principal TEXT NOT NULL,
    consumer_owner_principal TEXT NOT NULL,
    data_owner_approved_at TIMESTAMPTZ NOT NULL,
    consumer_owner_approved_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    exception_status TEXT NOT NULL,
    CHECK (
      decision_type='READY_WITH_LIMITATIONS'
    ),
    CHECK (
      exception_status IN (
        'ACTIVE','REVOKED','EXPIRED'
      )
    ),
    CHECK (
      expires_at>data_owner_approved_at
      AND expires_at>consumer_owner_approved_at
    ),
    FOREIGN KEY (dataset_id,consumer_id)
      REFERENCES dqgov_consumer_contract(
        dataset_id,consumer_id
      )
);
```

Production needs append-only versions and revoke events: updating `exception_status` must never erase approval audits. This demo table does not enforce `approval_ref` cryptographic signatures, projection allowlist policies, or complex security/legal checks; the application gate must enforce them.

## 21. PostgreSQL: Seeding the Governance Fixture and Two Consumers

### 21.1. Dataset and Assignments

```sql
INSERT INTO dqgov_dataset VALUES (
  'orders_curated','T1','ORDER_API',
  'tenant+source+event_id','INTERNAL','gov-v1'
);

INSERT INTO dqgov_assignment (
  dataset_id,role_code,principal_id,
  valid_from,valid_to,assignment_status,approval_ref
)
VALUES
('orders_curated','DATA_OWNER','u-owner',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-01'),
('orders_curated','DATA_STEWARD','u-steward',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-02'),
('orders_curated','DATA_CUSTODIAN','u-platform',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-03'),
('orders_curated','SOURCE_PRODUCER','u-producer',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-04'),
('orders_curated','REFERENCE_OWNER','u-reference',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-05'),
('orders_curated','SECURITY_OWNER','u-security',
 '2026-01-01T00:00:00Z',NULL,'ACTIVE','assign-06');
```

### 21.2. Finance and Ops Contracts

```sql
INSERT INTO dqgov_consumer_contract (
  dataset_id,consumer_id,consumer_owner_principal,
  allowed_purpose,allow_limited_preview,
  require_full_source,require_zero_quarantine,
  contract_version,active
)
VALUES
('orders_curated','FINANCE_SETTLEMENT','u-finance',
 'Approved financial settlement',FALSE,TRUE,TRUE,
 'finance-contract-v1',TRUE),
('orders_curated','OPS_DASHBOARD','u-ops',
 'Provisional operations dashboard',TRUE,FALSE,FALSE,
 'ops-contract-v1',TRUE);
```

### 21.3. Snapshot Evidence

```sql
INSERT INTO dqgov_snapshot_evidence (
  dataset_id,source_snapshot_id,
  window_start,window_end,evaluated_at,
  manifest_closed,manifest_verified,
  expected_unique,observed_raw_unique,
  accepted_unique,quarantined_unique,pending_unique,
  critical_quarantine_unique,security_incident_count,
  source_manifest_ref,rule_version,reference_version
)
VALUES (
  'orders_curated','source-W0-v1',
  '2026-12-10T10:00:00Z',
  '2026-12-10T10:10:00Z',
  '2026-12-10T10:15:00Z',
  TRUE,TRUE,
  1000,980,950,30,0,12,0,
  'restricted://manifest/source-W0-v1',
  'order-rules-v4','merchant-ref-v2'
);
```

`expected=1000` and `raw=980` come from **two separate evidence sources** in the fixture. If the manifest is not verified, coverage cannot be called `PASS` even if counts appear plausible.

### 21.4. Generating 980 Raw Unique Events with 30 Quarantined Events

```sql
INSERT INTO dqgov_event (
  source_snapshot_id,event_id,partition_id,
  amount_minor,currency_code,disposition,primary_reason
)
SELECT
  'source-W0-v1',
  'E' || LPAD(i::TEXT,4,'0'),
  CASE WHEN i<=500 THEN 'P0' ELSE 'P1' END,
  CASE WHEN i BETWEEN 951 AND 962
       THEN -100
       ELSE 10000+i END,
  'VND',
  CASE WHEN i<=950
       THEN 'ACCEPTED'
       ELSE 'QUARANTINED' END,
  CASE
    WHEN i BETWEEN 951 AND 962
      THEN 'INVALID_AMOUNT'
    WHEN i BETWEEN 963 AND 972
      THEN 'MISSING_MERCHANT'
    WHEN i BETWEEN 973 AND 980
      THEN 'UNKNOWN_MERCHANT_REF'
    ELSE NULL
  END
FROM GENERATE_SERIES(1,980) AS i;
```

**Negative amounts in raw data are an intentional invalid test scenario**, not a suggestion to allow negative accepted amounts. There are exactly `12+10+8 = 30` unique quarantined events. `P0` has 500 events, `P1` has 480; the manifest expecting 1,000 does not supply specific expected event IDs for the 20 missing events.

### 21.5. Fact Fixture Containing Only Accepted Events

```sql
INSERT INTO dqgov_fact (
  source_snapshot_id,event_id,amount_minor,
  currency_code,publication_revision
)
SELECT
  source_snapshot_id,event_id,amount_minor,
  currency_code,1
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1'
  AND disposition='ACCEPTED';
```

This is a **seed illustrating the governance gate/query**, not proof that an actual pipeline integration ran. In production verification, **actual facts must be written by the pipeline** while expected keys/values are independently verified.

### 21.6. Four Issues with Root-Responsible Roles

```sql
INSERT INTO dqgov_issue VALUES
('ISS-SRC-20','orders_curated','source-W0-v1',
 'MISSING_SOURCE_COUNT',20,'expected_not_observed',
 'HIGH','SOURCE_PRODUCER','u-steward','ASSIGNED',
 'restricted://incident/ISS-SRC-20',
 '2026-12-10T10:16:00Z'),
('ISS-AMT-12','orders_curated','source-W0-v1',
 'INVALID_AMOUNT',12,'raw_unique_quarantined',
 'CRITICAL','SOURCE_PRODUCER','u-steward',
 'IN_REMEDIATION','restricted://incident/ISS-AMT-12',
 '2026-12-10T10:16:00Z'),
('ISS-MER-10','orders_curated','source-W0-v1',
 'MISSING_MERCHANT',10,'raw_unique_quarantined',
 'HIGH','SOURCE_PRODUCER','u-steward','ASSIGNED',
 'restricted://incident/ISS-MER-10',
 '2026-12-10T10:16:00Z'),
('ISS-REF-08','orders_curated','source-W0-v1',
 'UNKNOWN_MERCHANT_REF',8,'raw_unique_quarantined',
 'HIGH','REFERENCE_OWNER','u-steward','ASSIGNED',
 'restricted://incident/ISS-REF-08',
 '2026-12-10T10:16:00Z');
```

The count of 20 on the source issue is a **manifest count gap**, not 20 raw event IDs. Root owner may be updated after investigation since producer, connector, or manifest could each be at fault. Never mark "root cause confirmed" merely because the ticket was routed to `SOURCE_PRODUCER`.

### 21.7. Dual-Approved Ops Preview Exception

```sql
INSERT INTO dqgov_exception VALUES (
  'EX-W0-OPS-01',
  'orders_curated','source-W0-v1','OPS_DASHBOARD',
  'READY_WITH_LIMITATIONS',
  'ACCEPTED_ONLY',
  '950 accepted facts; 30 quarantined excluded; '
  || '20 source expected not observed; '
  || 'not for Finance settlement',
  'u-owner','u-ops',
  '2026-12-10T10:18:00Z',
  '2026-12-10T10:19:00Z',
  '2026-12-10T11:00:00Z',
  'dual-approval-OPS-W0',
  'ACTIVE'
);
```

A waiver row existing in the database **is not enough to prove validity**: verify approver identities, authority at decision time, accepted-only scope, consumer, version, expiry, hard security gates, and fact parity proof.

## 22. SQL: Verifying Exactly One Active Data Owner

### 22.1. Checking at a Fixed Evaluation Time

```sql
WITH params AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
),
current_owners AS (
  SELECT a.*
  FROM dqgov_assignment a
  CROSS JOIN params p
  WHERE a.dataset_id='orders_curated'
    AND a.role_code='DATA_OWNER'
    AND a.assignment_status='ACTIVE'
    AND a.valid_from<=p.as_of
    AND (
      a.valid_to IS NULL
      OR p.as_of<a.valid_to
    )
)
SELECT
  COUNT(*) AS active_owner_count,
  CASE
    WHEN COUNT(*)=1 THEN 'PASS_ONE_OWNER'
    WHEN COUNT(*)=0 THEN 'BLOCK_OWNER_GAP'
    ELSE 'BLOCK_OWNER_CONFLICT'
  END AS ownership_gate
FROM current_owners;
```

Fixture: `active_owner_count=1`, `PASS_ONE_OWNER`.

If there are **0 owners**, do not use `COALESCE(owner,'u-platform')`; a technically privileged Custodian does not automatically become Data Owner. If there are **2**, do not pick `MIN(principal_id)` to "resolve" an authority conflict.

### 22.2. Checking Assigned Roles for an Issue

```sql
WITH p AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
)
SELECT
  i.issue_id,i.reason_code,i.responsible_role,
  COUNT(a.principal_id) AS assigned_responsibles,
  CASE
    WHEN COUNT(a.principal_id)=0
      THEN 'BLOCK_UNSTAFFED_RESPONSIBILITY'
    ELSE 'PASS_ROLE_ASSIGNED'
  END AS routing_gate
FROM dqgov_issue i
CROSS JOIN p
LEFT JOIN dqgov_assignment a
  ON a.dataset_id=i.dataset_id
 AND a.role_code=i.responsible_role
 AND a.assignment_status='ACTIVE'
 AND a.valid_from<=p.as_of
 AND (a.valid_to IS NULL OR p.as_of<a.valid_to)
WHERE i.dataset_id='orders_curated'
  AND i.source_snapshot_id='source-W0-v1'
GROUP BY i.issue_id,i.reason_code,i.responsible_role
ORDER BY i.issue_id;
```

Fixture: all four issues have an assigned role. **This result does not prove the assignee acknowledged the incident**, has capacity, or is on call; query `assigned_principal`/`on_call`/`ack_deadline` and escalations separately.

### 22.3. Checking RACI for Missing `A`

Suppose mandatory actions are populated into `dqgov_raci`:

```sql
INSERT INTO dqgov_raci (
  dataset_id,action_code,role_code,raci_type,policy_version
)
VALUES
('orders_curated','APPROVE_DATA_DEFINITION',
 'DATA_OWNER','A','gov-v1'),
('orders_curated','APPROVE_DATA_DEFINITION',
 'DATA_STEWARD','R','gov-v1'),
('orders_curated','TRIAGE_DATA_INCIDENT',
 'DATA_OWNER','A','gov-v1'),
('orders_curated','TRIAGE_DATA_INCIDENT',
 'DATA_STEWARD','R','gov-v1'),
('orders_curated','REPAIR_SOURCE',
 'SOURCE_PRODUCER','A','gov-v1'),
('orders_curated','REPAIR_SOURCE',
 'DATA_STEWARD','C','gov-v1'),
('orders_curated','REPAIR_REFERENCE',
 'REFERENCE_OWNER','A','gov-v1'),
('orders_curated','REPAIR_REFERENCE',
 'DATA_CUSTODIAN','R','gov-v1'),
('orders_curated','REPAIR_PIPELINE',
 'DATA_CUSTODIAN','A','gov-v1'),
('orders_curated','REPAIR_PIPELINE',
 'DATA_STEWARD','C','gov-v1');
```

Query coverage against an **independent mandatory actions list**:

```sql
WITH required_actions(action_code) AS (
  VALUES
    ('APPROVE_DATA_DEFINITION'),
    ('TRIAGE_DATA_INCIDENT'),
    ('REPAIR_SOURCE'),
    ('REPAIR_REFERENCE'),
    ('REPAIR_PIPELINE')
),
a_count AS (
  SELECT
    q.action_code,
    COUNT(r.role_code) FILTER (
      WHERE r.raci_type='A'
    ) AS accountables
  FROM required_actions q
  LEFT JOIN dqgov_raci r
    ON r.dataset_id='orders_curated'
   AND r.action_code=q.action_code
  GROUP BY q.action_code
)
SELECT
  action_code,accountables,
  CASE
    WHEN accountables=1 THEN 'PASS_RACI_A'
    WHEN accountables=0 THEN 'BLOCK_MISSING_A'
    ELSE 'BLOCK_MULTIPLE_A'
  END AS gate
FROM a_count
ORDER BY action_code;
```

Expected **5 `PASS_RACI_A`**. The query only counts `A` roles; you must still verify an `ACTIVE`/authorized principal at as-of and actual approvals in decisions. Consumer readiness actions may live in a **separate consumer contract + approval register**, not necessarily inside this dataset RACI table.

## 23. SQL: Reconciling Data to Prevent Approvals on Bad Numbers

### 23.1. Reconciling Raw Unique, Accepted, and Quarantined

```sql
SELECT
  COUNT(*) AS raw_unique,
  COUNT(*) FILTER (
    WHERE disposition='ACCEPTED'
  ) AS accepted_unique,
  COUNT(*) FILTER (
    WHERE disposition='QUARANTINED'
  ) AS quarantined_unique,
  COUNT(*) FILTER (
    WHERE disposition='PENDING'
  ) AS pending_unique
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1';
```

Result: `980 raw, 950 accepted, 30 quarantined, 0 pending`. Compare against `dqgov_snapshot_evidence` and the manifest; do not rely solely on total row counts if identity errors are possible.

### 23.2. Verifying Primary Reasons

```sql
SELECT
  primary_reason,
  COUNT(*) AS distinct_quarantined_events
FROM dqgov_event
WHERE source_snapshot_id='source-W0-v1'
  AND disposition='QUARANTINED'
GROUP BY primary_reason
ORDER BY primary_reason;
```

Result: `INVALID_AMOUNT=12`, `MISSING_MERCHANT=10`, `UNKNOWN_MERCHANT_REF=8`. If an event fails multiple rules, `primary_reason` is only one classification; store multi-reason violations separately and use `COUNT(DISTINCT event_id)` when computing affected rates.

### 23.3. Key/Value Parity from Accepted to Facts

```sql
WITH accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
),
diff AS (
  SELECT
    COALESCE(a.event_id,f.event_id) AS event_id,
    CASE
      WHEN a.event_id IS NULL
        THEN 'FACT_WITHOUT_ACCEPTED'
      WHEN f.event_id IS NULL
        THEN 'ACCEPTED_NOT_PUBLISHED'
      WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
        OR a.currency_code IS DISTINCT FROM f.currency_code
        THEN 'VALUE_MISMATCH'
      ELSE 'MATCH'
    END AS result
  FROM accepted a
  FULL OUTER JOIN facts f
    ON f.event_id=a.event_id
)
SELECT result,COUNT(*) AS event_count
FROM diff
GROUP BY result
ORDER BY result;
```

Fixture: **`MATCH=950`** with zero mismatches. **This only proves accepted→fact correctness in the fixture.** It does not turn 950 valid facts into 1,000 complete source records. Do not just compare `COUNT(fact)=COUNT(accepted)` because missing `E0500` and an extra `E0999` could preserve the same row count.

### 23.4. Comparing Snapshot Evidence with Actual Counts

```sql
WITH event_stats AS (
  SELECT
    source_snapshot_id,
    COUNT(*) AS raw_n,
    COUNT(*) FILTER (
      WHERE disposition='ACCEPTED'
    ) AS accepted_n,
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    ) AS quarantine_n,
    COUNT(*) FILTER (
      WHERE disposition='PENDING'
    ) AS pending_n
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
  GROUP BY source_snapshot_id
)
SELECT
  e.source_snapshot_id,
  e.expected_unique,
  s.raw_n,
  s.accepted_n,s.quarantine_n,s.pending_n,
  e.expected_unique-s.raw_n AS source_gap,
  CASE
    WHEN NOT e.manifest_verified OR NOT e.manifest_closed
      THEN 'UNKNOWN_MANIFEST'
    WHEN s.raw_n<>e.observed_raw_unique
      OR s.accepted_n<>e.accepted_unique
      OR s.quarantine_n<>e.quarantined_unique
      OR s.pending_n<>e.pending_unique
      THEN 'BLOCK_EVIDENCE_MISMATCH'
    WHEN s.raw_n<e.expected_unique
      THEN 'BLOCK_SOURCE_GAP'
    WHEN s.raw_n>e.expected_unique
      THEN 'BLOCK_EXTRA_SOURCE'
    ELSE 'PASS_SOURCE_COUNTS'
  END AS evidence_gate
FROM dqgov_snapshot_evidence e
JOIN event_stats s
  ON s.source_snapshot_id=e.source_snapshot_id
WHERE e.dataset_id='orders_curated'
  AND e.source_snapshot_id='source-W0-v1';
```

Expected `source_gap=20` and `BLOCK_SOURCE_GAP`. If the manifest is missing or unverified, report `UNKNOWN` first rather than taking observed as expected.

## 24. SQL: Computing Readiness Separately per Consumer

This is a **policy gate illustration**, not a real data access authorization engine. It checks active Data Owner, manifest, source/decision counts, key/value parity, security incidents, and unexpired exceptions. Production must add checks for approved evidence refs, consumer ACLs, cutoffs, publication revisions, source hashes, and detailed quality hard gates.

### 24.1. Measuring Fact Mismatch Count

```sql
WITH accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
)
SELECT
  COUNT(*) FILTER (
    WHERE a.event_id IS NULL
       OR f.event_id IS NULL
       OR a.amount_minor IS DISTINCT FROM f.amount_minor
       OR a.currency_code IS DISTINCT FROM f.currency_code
  ) AS fact_key_or_value_diff
FROM accepted a FULL OUTER JOIN facts f
  ON a.event_id=f.event_id;
```

Expected `0`.

### 24.2. Consumer Policy Decision at 10:20 UTC

```sql
WITH p AS (
  SELECT TIMESTAMPTZ
    '2026-12-10T10:20:00Z' AS as_of
),
owner_check AS (
  SELECT
    COUNT(*) AS active_owners,
    MAX(principal_id) AS owner_principal
  FROM dqgov_assignment a
  CROSS JOIN p
  WHERE a.dataset_id='orders_curated'
    AND a.role_code='DATA_OWNER'
    AND a.assignment_status='ACTIVE'
    AND a.valid_from<=p.as_of
    AND (a.valid_to IS NULL OR p.as_of<a.valid_to)
),
accepted AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_event
  WHERE source_snapshot_id='source-W0-v1'
    AND disposition='ACCEPTED'
),
facts AS (
  SELECT event_id,amount_minor,currency_code
  FROM dqgov_fact
  WHERE source_snapshot_id='source-W0-v1'
),
fact_gate AS (
  SELECT
    COUNT(*) FILTER (
      WHERE a.event_id IS NULL
         OR f.event_id IS NULL
         OR a.amount_minor IS DISTINCT FROM f.amount_minor
         OR a.currency_code IS DISTINCT FROM f.currency_code
    ) AS diff_n
  FROM accepted a
  FULL OUTER JOIN facts f ON f.event_id=a.event_id
),
evidence AS (
  SELECT *
  FROM dqgov_snapshot_evidence
  WHERE dataset_id='orders_curated'
    AND source_snapshot_id='source-W0-v1'
)
SELECT
  c.consumer_id,
  e.expected_unique,e.observed_raw_unique,
  e.accepted_unique,e.quarantined_unique,
  f.diff_n AS accepted_fact_diff,
  CASE
    WHEN o.active_owners<>1
      THEN 'BLOCK_OWNER_ACCOUNTABILITY'
    WHEN e.manifest_closed IS DISTINCT FROM TRUE
      OR e.manifest_verified IS DISTINCT FROM TRUE
      THEN 'UNKNOWN_MANIFEST'
    WHEN e.pending_unique<>0
      OR e.accepted_unique+e.quarantined_unique
         <>e.observed_raw_unique
      THEN 'UNKNOWN_DECISION_COVERAGE'
    WHEN f.diff_n<>0
      THEN 'BLOCK_FACT_PARITY'
    WHEN e.security_incident_count>0
      THEN 'BLOCK_SECURITY'
    WHEN e.expected_unique=e.observed_raw_unique
      AND e.quarantined_unique=0
      AND e.critical_quarantine_unique=0
      THEN 'READY'
    WHEN c.allow_limited_preview
      AND NOT c.require_full_source
      AND NOT c.require_zero_quarantine
      AND EXISTS (
        SELECT 1
        FROM dqgov_exception x
        CROSS JOIN p
        WHERE x.dataset_id=c.dataset_id
          AND x.consumer_id=c.consumer_id
          AND x.source_snapshot_id=e.source_snapshot_id
          AND x.exception_status='ACTIVE'
          AND x.decision_type='READY_WITH_LIMITATIONS'
          AND x.allowed_projection='ACCEPTED_ONLY'
          AND x.data_owner_principal=o.owner_principal
          AND x.consumer_owner_principal=
                c.consumer_owner_principal
          AND x.data_owner_approved_at<=p.as_of
          AND x.consumer_owner_approved_at<=p.as_of
          AND p.as_of<x.expires_at
      )
      THEN 'READY_WITH_LIMITATIONS'
    ELSE 'BLOCK'
  END AS readiness
FROM dqgov_consumer_contract c
JOIN evidence e ON e.dataset_id=c.dataset_id
CROSS JOIN owner_check o
CROSS JOIN fact_gate f
WHERE c.active
ORDER BY c.consumer_id;
```

Expected:

```text
FINANCE_SETTLEMENT  expected=1000  raw=980  accepted=950
                    quarantine=30   fact_diff=0
                    readiness=BLOCK

OPS_DASHBOARD       expected=1000  raw=980  accepted=950
                    quarantine=30   fact_diff=0
                    readiness=READY_WITH_LIMITATIONS
```

**Important:** This is a policy demonstrator. The `READY` branch in SQL is a simplified generic condition and omits deadlines, per-consumer owner approvals, zero currency/referential issues, or source inventory status. It **is only meaningful once evidence/roles/contracts are verified**. Production requires an **approved policy engine**, versioned decisions, consumer ACLs, and per-use-case hard gates rather than copying this query into production.

### 24.3. Testing Expiration or Revocation

At `as_of='2026-12-10T11:00:00Z'`, an exception with `expires_at=11:00` is no longer active under `as_of<expires_at`. If the source remains 980/1,000 and quarantine is unresolved, **Ops reverts to `BLOCK`**. If `exception_status='REVOKED'` earlier, it also `BLOCK`s, even if time remains.

### 24.4. Do Not Forget Cached Preview Expiration

Server-side SQL may report `BLOCK` while a dashboard caching the preview keeps showing data. Enforcement therefore requires **token/data revision TTLs, cache invalidation, consumer status banners, event notifications**, and audits confirming timely revocation.

## 25. Java 17+: A Checker for Ownership and Usage Conditions

The pure Java 17 example below models **pre-verified evidence**. This is a **unit/reference model**, not a production permission engine. Use it to define expected decisions and write unit tests before building the real DB/CAS/approval workflow.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class QualityGovernanceDecision {
    enum Role {
        DATA_OWNER, DATA_STEWARD, DATA_CUSTODIAN,
        SOURCE_PRODUCER, REFERENCE_OWNER, SECURITY_OWNER
    }

    record Assignment(
        String dataset, Role role, String principal,
        Instant validFrom, Instant validTo, boolean active
    ) {
        boolean validAt(Instant t) {
            return active && !t.isBefore(validFrom)
                && (validTo==null || t.isBefore(validTo));
        }
    }

    record Evidence(
        String dataset, String snapshot,
        long expectedUnique, long observedUnique,
        long accepted, long quarantined, long pending,
        long criticalQuarantine, long securityIncidents,
        boolean manifestClosed, boolean manifestVerified,
        long factMissingKeys, long factExtraKeys,
        long factValueMismatches
    ) {}

    record Consumer(
        String id, String owner, boolean limitedPreviewAllowed,
        boolean requireFullSource, boolean requireZeroQuarantine
    ) {}

    record ExceptionGrant(
        String dataset, String snapshot, String consumerId,
        String dataOwnerApprover, String consumerApprover,
        Instant dataOwnerApprovedAt,
        Instant consumerApprovedAt,
        Instant expiresAt, boolean active,
        String projection
    ) {}

    record Verdict(String readiness, List<String> reasons) {}

    static boolean authorizedGrant(
        ExceptionGrant g, Evidence e, Consumer c,
        String dataOwner, Instant asOf
    ) {
        return g!=null && g.active()
            && g.dataset().equals(e.dataset())
            && g.snapshot().equals(e.snapshot())
            && g.consumerId().equals(c.id())
            && g.dataOwnerApprover().equals(dataOwner)
            && g.consumerApprover().equals(c.owner())
            && !g.dataOwnerApprovedAt().isAfter(asOf)
            && !g.consumerApprovedAt().isAfter(asOf)
            && asOf.isBefore(g.expiresAt())
            && g.expiresAt().isAfter(g.dataOwnerApprovedAt())
            && g.expiresAt().isAfter(g.consumerApprovedAt())
            && "ACCEPTED_ONLY".equals(g.projection());
    }

    static Verdict decide(
        Evidence e, Consumer consumer,
        List<Assignment> assignments,
        ExceptionGrant grant, Instant asOf
    ) {
        List<String> reasons=new ArrayList<>();
        List<Assignment> owners=assignments.stream()
            .filter(a -> a.dataset().equals(e.dataset())
                && a.role()==Role.DATA_OWNER
                && a.validAt(asOf))
            .toList();

        if (owners.size()!=1) {
            return new Verdict(
                "BLOCK",
                List.of(owners.isEmpty()
                    ? "NO_ACCOUNTABLE_DATA_OWNER"
                    : "CONFLICTING_DATA_OWNERS")
            );
        }
        String owner=owners.get(0).principal();

        if (!e.manifestClosed() || !e.manifestVerified()) {
            return new Verdict(
                "UNKNOWN",List.of("MANIFEST_NOT_VERIFIED")
            );
        }
        if (e.expectedUnique()<0
                || e.observedUnique()<0
                || e.accepted()<0
                || e.quarantined()<0
                || e.pending()<0
                || e.criticalQuarantine()<0
                || e.securityIncidents()<0
                || e.factMissingKeys()<0
                || e.factExtraKeys()<0
                || e.factValueMismatches()<0) {
            return new Verdict(
                "UNKNOWN",List.of("INVALID_EVIDENCE_COUNTS")
            );
        }
        if (e.accepted()+e.quarantined()+e.pending()
                !=e.observedUnique()
                || e.pending()>0) {
            return new Verdict(
                "UNKNOWN",
                List.of("INCOMPLETE_DECISION_COVERAGE")
            );
        }

        if (e.factMissingKeys()>0
                || e.factExtraKeys()>0
                || e.factValueMismatches()>0) {
            return new Verdict(
                "BLOCK",List.of("FACT_PARITY_FAILURE")
            );
        }
        if (e.securityIncidents()>0) {
            return new Verdict(
                "BLOCK",List.of("UNWAIVABLE_SECURITY_FAILURE")
            );
        }

        boolean missingSource=
            e.observedUnique()!=e.expectedUnique();
        boolean hasQuarantine=e.quarantined()>0;

        if (missingSource)
            reasons.add("SOURCE_COVERAGE_INCOMPLETE");
        if (hasQuarantine)
            reasons.add("QUARANTINED_EVENTS_PRESENT");
        if (e.criticalQuarantine()>0)
            reasons.add("CRITICAL_INVALID_EVENTS_EXCLUDED");

        // Fully correct source + accepted-only facts:
        if (!missingSource && !hasQuarantine
                && e.criticalQuarantine()==0)
            return new Verdict("READY",List.of(
                "SOURCE_AND_FACT_PARITY_PASS")
            );

        // Finance hard gates cannot be bypassed by preview.
        if (consumer.requireFullSource()
                || consumer.requireZeroQuarantine()
                || !consumer.limitedPreviewAllowed()) {
            reasons.add("CONSUMER_HARD_GATE");
            return new Verdict("BLOCK",List.copyOf(reasons));
        }

        if (!authorizedGrant(
                grant,e,consumer,owner,asOf)) {
            reasons.add("MISSING_OR_EXPIRED_DUAL_APPROVAL");
            return new Verdict("BLOCK",List.copyOf(reasons));
        }

        reasons.add("APPROVED_ACCEPTED_ONLY_PREVIEW");
        return new Verdict(
            "READY_WITH_LIMITATIONS",List.copyOf(reasons)
        );
    }

    static void require(boolean predicate, String description) {
        if (!predicate) throw new AssertionError(description);
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:20:00Z"
        );
        List<Assignment> roles=List.of(
            new Assignment(
                "orders_curated",Role.DATA_OWNER,"u-owner",
                Instant.parse("2026-01-01T00:00:00Z"),
                null,true
            ),
            new Assignment(
                "orders_curated",Role.DATA_STEWARD,"u-steward",
                Instant.parse("2026-01-01T00:00:00Z"),
                null,true
            )
        );
        Evidence e=new Evidence(
            "orders_curated","source-W0-v1",
            1000,980,950,30,0,12,0,true,true,
            0,0,0
        );
        Consumer finance=new Consumer(
            "FINANCE_SETTLEMENT","u-finance",
            false,true,true
        );
        Consumer ops=new Consumer(
            "OPS_DASHBOARD","u-ops",
            true,false,false
        );
        ExceptionGrant preview=new ExceptionGrant(
            "orders_curated","source-W0-v1",
            "OPS_DASHBOARD","u-owner","u-ops",
            Instant.parse("2026-12-10T10:18:00Z"),
            Instant.parse("2026-12-10T10:19:00Z"),
            Instant.parse("2026-12-10T11:00:00Z"),
            true,"ACCEPTED_ONLY"
        );

        Verdict f=decide(e,finance,roles,preview,asOf);
        Verdict o=decide(e,ops,roles,preview,asOf);
        require("BLOCK".equals(f.readiness()),
            "Finance must block incomplete source");
        require("READY_WITH_LIMITATIONS".equals(
            o.readiness()),
            "Ops preview requires valid dual approval");

        Verdict expired=decide(
            e,ops,roles,preview,
            Instant.parse("2026-12-10T11:00:00Z")
        );
        require("BLOCK".equals(expired.readiness()),
            "Waiver must expire exactly at expiresAt");

        Evidence badFact=new Evidence(
            e.dataset(),e.snapshot(),
            1000,980,950,30,0,12,0,true,true,
            1,0,0
        );
        require("BLOCK".equals(
            decide(badFact,ops,roles,preview,asOf)
                .readiness()),
            "Preview may not waive accepted fact mismatch");

        List<Assignment> twoOwners=new ArrayList<>(roles);
        twoOwners.add(new Assignment(
            "orders_curated",Role.DATA_OWNER,"u-owner-2",
            Instant.parse("2026-01-01T00:00:00Z"),
            null,true
        ));
        require("BLOCK".equals(
            decide(e,ops,twoOwners,preview,asOf)
                .readiness()),
            "Conflicting accountable owners must block");

        Evidence securityIssue=new Evidence(
            e.dataset(),e.snapshot(),
            1000,980,950,30,0,12,1,true,true,
            0,0,0
        );
        require("BLOCK".equals(
            decide(securityIssue,ops,roles,preview,asOf)
                .readiness()),
            "Security failure cannot be waived");

        System.out.println("Finance: "+f);
        System.out.println("Ops: "+o);
        System.out.println(
          "PASS: ownership, hard gates, "
          + "dual approval, expiry and parity"
        );
    }
}
```

### 25.1. Illustrative Java Code and Limitations to Remember

- The example **does not query a real directory** to prove signers are still employed or hold role authority; production must verify identities and approval signatures.
- The code assumes a single dataset-level scope; if owners vary by tenant/field/window, **resolve role assignments at the exact scope**.
- `List<Assignment>` lacks transactions/concurrency; a role change occurring between check and publish needs an **atomic authorization snapshot/recheck**.
- `Evidence` assumes pre-verified aggregates; production must perform **manifest validation and raw→decision→fact key-level checks**, rather than trusting counts generated by the same pipeline.
- `ExceptionGrant` lacks an audit log, revocation history, or signature; production cannot trust a bare `active` boolean.
- Amount accuracy, currency/FX, reference versions, timeliness, and complex security policies require additional checks.
- `criticalQuarantine=12` in the fixture represents events **already excluded from the accepted preview**; allowing preview neither closes the issue nor **bypasses the Finance hard gate**.
- Use `Instant` rather than local timezones for approvals and expiry to avoid ambiguity; business calendars may require a dedicated `ZoneId`.
- In production, each use case has its own rule/threshold version and hard gates; `decide` is only a **pedagogical reference**.
- Separate `test status` from `consumer readiness`: the unit test `PASS`es specifically because it correctly concludes Finance is `BLOCK`.

## 26. Enforcing Access Control in Practice

Governance is more than a roles table. Systems must **enforce**:

- RBAC/ABAC by dataset, tenant, classification, purpose, and owner approval.
- Least privilege for raw/quarantine/PII; Stewards can view statistics and restricted evidence refs without seeing every raw payload.
- Dedicated service accounts for ingestion, validation, publication, and monitoring.
- Dual control where policy requires it, separating proposal/execution/approval (*separation of duties*).
- Immutable audit logs for rule, owner, waiver, publication revision, and restatement changes.
- Never log passwords, tokens, or raw PII into incident tickets or alert bodies.
- Backups/restores and retention per policy, including data used in RCA investigations.
- Capability to revoke waivers and consumer access at the deadline.
- Alerts when principals leave the organization, roles expire, or approvals are revoked.

**Technical table-access permissions do not confer business decision authority.** Users with database admin privileges must still comply with policy; bypass paths and emergency procedures must be controlled and audited.

### 26.1. Separation of Duties: Why Dual Approval?

If a Data Owner both requests "let Ops use incomplete data" and approves it alone, there is no independent risk review on the consumption side. Dual approval enforces:

- Data Owner confirms **quality measurements and limitations are accurate**.
- Consumer Owner confirms **intended purpose and use-case-specific risk acceptance**.
- Security/Privacy Owner approves separately if controls or classification require it.

If both roles are held by **the same individual**, policy may require an **independent alternate approver**. Never treat two role sign-offs from the same principal as valid separation of duties.

## 27. Governing Schema, Rule, and Reference Changes

A small change can shift responsibilities:

- Producer adds `amount_minor`: Source Owner ensures schema/units, Data Steward updates the dictionary, Data Owner approves semantics, Custodian implements parser and tests.
- Reference Owner changes a merchant SCD interval: must check overlaps/coverage and data product impact; prevent a 1-to-many join from silently multiplying amounts.
- Data Owner changes a validity threshold: requires consumer impact assessment, rule version, acceptance tests, and approval.
- Custodian changes ingestion retry policy: must verify unique event identity, idempotency, and downstream effects, never counting delivery attempts as business counts.
- Consumer shifts purpose from Ops preview to Finance reporting: must sign a **new consumer contract**, never reuse an old waiver.

### 27.1. Complete Change Request Template

```text
change_id
dataset/field/rule/reference ids
old and proposed semantics
impacted producers/consumers/tenants
reason and risk severity
version/effective_from
source snapshot for regression
metrics/baseline before/after
approval matrix (Data Owner, Consumer Owner, Security)
technical implementer and test evidence
rollback and restore plan
consumer notification/ack
post-release monitoring
```

Never edit metric history to hide definition changes. When numerator/denominator or population changes, bump the **metric version** and explicitly mark which time ranges remain comparable.

## 28. Incident on Already-Published Data: Who Is Accountable for Fixing It?

Suppose Finance already received an erroneous revision `r1`. Reporting the issue is not enough; the workflow typically requires:

1. **Data Steward** quantifies impact: keys, sums by currency, impacted windows, and consumers.
2. **Data Owner** approves the data remediation plan and priority.
3. **Source/Reference Owner** repairs the authoritative source or versioned reference mapping.
4. **Custodian** executes revalidation/replay/reprocessing with a run ID and transaction safety.
5. **Steward + independent reconciliation** verify corrected accepted→fact keys/amounts.
6. **Consumer Owner** confirms revision fitness for purpose; Finance applies its own gates.
7. **Custodian/publisher** emits `r2 supersedes r1` under the revision protocol with no duplicate effects.
8. **Consumer** ACKs, invalidates caches/retracts if needed; `r1` is preserved for audit.
9. **Incident owner** closes the issue once root cause/regression/impact records are complete.

Never add a **replacement snapshot `r2`** onto `r1` as if it were a new period. Never overwrite a published settlement in place just to "keep the table clean".

### 28.1. Data Owner Cannot Substitute for Consumer Owner Obligations

The Data Owner can state "the dataset has been repaired under rule v5", yet Finance must verify its **ledger reconciliation, cutoffs, and settlement conditions**. Conversely, Finance cannot order direct edits to master references without Reference Owner approval.

## 29. Accountability Scorecard and Governance KPIs

A governance dashboard should show more than data pass rates.

| Metric | Formula or State | Reviewing Owner |
|---|---|---|
| **Ownership coverage** | Data products with exactly 1 active owner / mandatory products | Governance lead |
| **RACI completeness** | Mandatory actions with exactly 1 `A` / total actions | Data Owner, Steward |
| **Assignment staleness** | Owners past `review_due` or inactive principal | Governance office |
| **Issue ACK within SLA** | Issues ACKed on time / eligible issues | Responsible team |
| **Time to resolution** | Measured separately per severity/cohort | Incident Owner |
| **Open critical issues** | Count of distinct root issues, not multiplied alerts | Data Owner |
| **Quarantine backlog age** | Age by rule/severity/partition | Steward, Producer |
| **Missing source coverage** | Verified expected − observed unique | Producer |
| **Accepted→fact parity** | Missing/extra/value mismatches | Custodian |
| **Waiver active/expired** | Count by consumer/expiry/approval | Data & Consumer Owners |
| **Unowned issues** | Issues lacking an assigned responsible party | Steward, governance lead |
| **Repeat incidents** | Root-cause class recurring post-fix | Owners |
| **Restatement consumer ACK** | Consumers receiving revision / affected | Consumer Owner/Custodian |
| **Policy change audit completeness** | Changes with version/approval/evidence | Governance office |
| **Monitor health** | Expected quality observations actually measured | Custodian |

**Never report "issue resolved rate = 100%" when zero issues were logged because the monitor stopped running.** Track **expected measurements**, source continuity, and incident capture. Avoid rewarding teams solely on ticket closure rates, which incentivizes marking `RESOLVED` without proof.

### 29.1. Distinguishing Throughput from Real Effectiveness

- Closing many alerts quickly **does not prove root causes were fixed** if defects recur.
- A high average quality score **does not offset** a hard privacy or settlement failure.
- Having an "owner" name in a table **does not prove they receive alerts or hold execution authority**.
- Having few waivers does not prove good governance if teams disable rules to avoid requesting waivers.

## 30. Quality Governance Review Meetings: What Decisions Should Be Made?

A useful review needs concrete inputs and outputs, not just reading a dashboard:

**Inputs** include source/consumer readiness, critical issues, cohort trends, root-cause backlogs, policy changes, exceptions, owner/handover status, and audits. **Outputs** must be decisions containing:

```text
decision_id, dataset, metric/issue/scope
agreed action and accountable owner
responsible implementers
approval/consultation evidence
target date and verification rule
consumer impact/notification
fallback or rollback
next review
```

For example, do not conclude vaguely "improve source quality". A concrete decision is: **"Source Producer recovers the 20-event manifest gap for `T1/W0` before cutoff; Steward verifies source snapshot v2; Reference Owner fixes the 8 unknown mappings in a ref release; Data Owner approves Finance only after accepted→fact and 100% source coverage `PASS`."**

## 31. Test Suite for Governance Mechanisms

| Test | Simulated Condition | Expected |
|---|---|---|
| G01 | Exactly one `ACTIVE` Data Owner | `PASS_ONE_OWNER` |
| G02 | No effective owner | `BLOCK_OWNER_GAP` |
| G03 | Two owners overlapping in same scope | `BLOCK_OWNER_CONFLICT` |
| G04 | Old owner ends exactly when new owner starts | No overlap/gap under `[)` interval |
| G05 | Issue has role but no active principal | `BLOCK_UNSTAFFED_RESPONSIBILITY` |
| G06 | Missing action `A` | `BLOCK_MISSING_A` |
| G07 | Two `A` roles on same action | Constraint/gate blocks |
| G08 | RACI `A` has role but principal is revoked | `BLOCK_UNAUTHORIZED_OWNER` |
| G09 | Raw 980, verified expected 1,000 | `BLOCK_SOURCE_COVERAGE` |
| G10 | Decisions 950+30 = 980 | `PASS_DECISION_COVERAGE` yet not `READY` |
| G11 | Quarantine count 30, error reasons 12+10+8 | Reason parity `PASS` |
| G12 | Quarantine 30 out of 980 | 3.0612% observed, do not use 1,000 |
| G13 | Raw 980, 20 missing source | Do not invent missing event keys |
| G14 | Finance requires full 1,000 | `BLOCK` |
| G15 | Ops has dual approval for accepted-only | `READY_WITH_LIMITATIONS` |
| G16 | Ops missing Data Owner approval | `BLOCK` |
| G17 | Ops missing Consumer Owner approval | `BLOCK` |
| G18 | Waiver expired `as_of=expires_at` | `BLOCK` |
| G19 | Waiver revoked prior to expiry | `BLOCK` |
| G20 | Waiver belongs to different tenant/snapshot | `BLOCK_SCOPE_MISMATCH` |
| G21 | Security cross-tenant incident | `BLOCK` despite waiver |
| G22 | Fact missing one accepted, extra one quarantined | `FULL OUTER` key diff `FAIL` |
| G23 | Fact amount wrong while `COUNT` matches | `VALUE_MISMATCH`/`BLOCK` |
| G24 | Critical quarantine remains, Finance labeled "preview" | Cannot promote to settlement |
| G25 | Consumer contract expired/inactive | Do not grant `READY` |
| G26 | Source manifest unverified | `UNKNOWN_MANIFEST` |
| G27 | Monitor job failed to run | `MISSING_MEASUREMENT`, not `PASS` |
| G28 | Primary + backup are the same approver for dual control | Enforce separation of duties |
| G29 | Data Owner changes mid-incident | Preserve historic signer & active authority |
| G30 | Rule threshold changed without version | `BLOCK_POLICY_CHANGE` |
| G31 | Reference release causes SCD overlap | `BLOCK_REF_AMBIGUOUS` |
| G32 | Custodian fixes facts without consumer ACK | Incident remains open |
| G33 | Waiver valid but projection includes invalid records | `BLOCK_PROJECTION_GUARD` |
| G34 | Restatement `r2` supersedes `r1` | Consumer reads only `r2` |
| G35 | Issue closed while source gap remains | `REOPEN`/`FAIL_VERIFICATION` |
| G36 | Consumer cache serves preview past expiry | Revoke/invalidate/incident |
| G37 | Owner name matches but directory principal inactive | `BLOCK_UNAUTHORIZED_APPROVER` |
| G38 | One incident spawns multiple per-reason issues | Do not double-count impacted unique |
| G39 | Data Steward gets alert but Source Owner does not ACK | Escalate responsible team |
| G40 | New data adds source partition without owner | `UNKNOWN_SCOPE_OWNER` |

Tests **G01–G08** focus on ownership/RACI, **G09–G24** on evidence and consumer readiness, and **G25–G40** on lifecycle, privacy, audit, and remediation. Test results are meaningful only when **policy/source snapshot/identity directory** are pinned at `as-of`.

## 32. Immediate Runbook for Scenario `T1/W0`

1. **Open issue/incident** for `orders_curated/T1/source-W0-v1`, recording as-of, manifest, code/rule/ref versions, and consumers.
2. **Confirm active Data Owner/Steward/Custodian/Source/Reference Owners**; if there is an ownership gap, escalate immediately.
3. **Check source:** manifest `CLOSED`/`VERIFIED` 1,000, raw unique 980; 20 missing by count—do not fabricate key IDs.
4. **Check decisions:** 950 accepted, 30 quarantined, 0 pending; classify 12+10+8 reasons.
5. **Check accepted→fact:** 950 fact rows, key/value diff = 0; do not compare counts alone.
6. **Route sub-tasks:** Source Producer investigates 20 missing and 22 source field issues; Reference Owner investigates 8 unknown mappings; Custodian checks pipeline if producer claims events were sent.
7. **Block Finance** per settlement contract; log reasons: source gap, unresolved invalid/reference issues, and cutoff.
8. **If Ops needs a preview**, Steward prepares a risk note and accepted-only projection; verify zero security/privacy breaches.
9. **Obtain dual approvals** from Data Owner + Ops Consumer Owner, specifying snapshot/consumer, expiry, label, and non-settlement restriction.
10. **Custodian enforces** accepted-only projection, permissions, TTL/revision, and publishes limitations; store audit.
11. **Track source/reference fixes:** run/version, immutable raw, idempotent replay/revalidation; never edit historical decisions in place.
12. **Re-run reconciliation** source manifest→raw→decision→fact, per-key/per-currency, timing, and consumer readiness.
13. **If erroneous data was already published**, create an impact plan, approve restatement, send `r2 supersedes r1`, and verify consumer ACKs/caches.
14. **Transition readiness** per consumer based on new evidence; never copy Ops status to Finance.
15. **Close issue** only when proof/owner approvals/consumer impact are verified; upon waiver expiry, revoke preview if full data is not yet ready.
16. **Long-term improvements:** source contract manifest, mandatory ownership gate, per-reason alerts, RACI review, and regression tests.

### 32.1. Concise Auditable Incident Report

```text
Issue bundle: ISS-W0-20261210
Dataset: orders_curated, tenant=T1
Snapshot: source-W0-v1, manifest verified
Owner: u-owner (DATA_OWNER)
Steward: u-steward
Source owner: u-producer
Custodian: u-platform
Reference owner: u-reference

Expected source unique: 1000
Observed source unique: 980
Accepted: 950; quarantined: 30
Primary reasons:
  INVALID_AMOUNT=12
  MISSING_MERCHANT=10
  UNKNOWN_MERCHANT_REF=8
Accepted-to-fact key/value diff: 0
Security incidents observed: 0

Finance readiness: BLOCK
Ops preview: READY_WITH_LIMITATIONS only with
  Data Owner + Consumer Owner approvals
  accepted-only projection, visible limitations,
  expiry 2026-12-10T11:00:00Z
Follow-ups:
  producer repairs source gap / source fields
  reference owner corrects merchant mapping
  custodian verifies replay, fact and publication
  steward tracks RCA, proofs and consumers
```

**Never include raw PII/secrets in the report.** Detailed key references must reside in a restricted-access store.

## 33. Practice Exercises with Answers

### 33.1. Exercise A — Computing Populations

Manifest expected 1,000 unique events, raw 980, accepted 950, quarantined 30, pending 0.

**Task:** Compute receipt coverage, observed error rate, decision coverage, and usable coverage relative to expected.

**Answer A:** `receipt = 980/1000 = 98%`; `observed error = 30/980 ≈ 3.0612%`; `decision coverage = (950+30)/980 = 100%`; `usable coverage = 950/1000 = 95%`. Do not treat the 20 unarrived events as evaluated.

### 33.2. Exercise B — Right Role Fixes the Defect

There are 20 unarrived source events, 8 unknown merchant references, and 10 source events missing `merchant_id`.

**Task:** Assign appropriate Responsible and Accountable roles.

**Answer B:** Source Producer directly investigates `missing source` and `missing merchant field`, with Source Owner `A` for source repair. Reference Owner/Steward fix lookup mappings for the eight unknown references, with Reference Owner `A` for reference release. Data Steward coordinates evidence/issues; Data Owner `A` for data product policy/readiness. If a connector dropped data, Custodian/Platform Service Owner takes remediation at their layer.

### 33.3. Exercise C — Exactly One `A`

A matrix for action `APPROVE_DATA_DEFINITION` lists Data Owner `A` and Data Steward `A`; Source Producer `C`.

**Task:** Is this valid?

**Answer C:** No under the RACI convention used in this lesson: there are **two `A`s** for one action. Assign **Data Owner `A`, Steward `R`, Producer `C`**. If the Steward must co-sign, use a separate approval workflow rather than assigning duplicate `A`s.

### 33.4. Exercise D — Can the Steward Authorize Finance Usage?

The Steward ran SQL and verified 98% source coverage, while the Finance hard gate requires 100%.

**Task:** Can the Steward approve Finance usage?

**Answer D:** **No.** The Steward can verify measurements and propose remediation, but the **Finance Consumer Owner** holds usage decision authority per contract; at 98% it must `BLOCK`, unless an **authorized formal policy/contract change** exists—never use an Ops waiver as an exception for Finance.

### 33.5. Exercise E — Conditional Ops Preview

Ops needs a dashboard using only the 950 accepted events, with dual approval and 11:00 expiry. The 30 quarantined are excluded and 20 missing are disclosed; zero security incidents and fact parity = 0.

**Answer E:** **`READY_WITH_LIMITATIONS`** at as-of 10:20 if permissions/approvals are valid, projection is strictly accepted-only, and zero hard privacy violations exist. Do not call it full `READY`; source/quarantine issues remain open and it must not be used for settlement.

### 33.6. Exercise F — Waiver Expiring Right on the Boundary

Expiry is `2026-12-10T11:00:00Z`. The monitor evaluates at `10:59:59.999Z` and `11:00:00.000Z`.

**Answer F:** Before expiry it can be valid if all other checks `PASS`; at **`11:00:00.000Z`** it expires under `[start,expiry)`, so Ops preview must **`BLOCK`** if the source is still unrepaired. Never extend silently.

### 33.7. Exercise G — Missing Owner

The Data Owner registry has a row ending Dec 01, the new owner is not yet `ACTIVE`, and an issue occurs on Dec 10.

**Answer G:** **`BLOCK_OWNER_GAP`**; escalate to the governance lead/authorized delegation unit, create an approved handover, and never auto-assign the Custodian as owner. Preserve the old owner's history and issue state.

### 33.8. Exercise H — Overlapping Owners

Owner A: `[01/01,15/12)`; Owner B: `[10/12,+∞)`, both `ACTIVE` in scope.

**Answer H:** From Dec 10 to just before Dec 15 there are **two owners** → **`CONFLICTING_ACCOUNTABILITY`**; resolve intervals/approvals before granting decision authority. An exclusion constraint on dataset and time range can prevent overlaps.

### 33.9. Exercise I — Matching `COUNT`, Wrong Facts

Accepted has 950 unique keys; fact also has 950 rows, yet misses `E0500` and includes a quarantined key `E0970`.

**Answer I:** `COUNT` will not catch it. A `FULL OUTER JOIN` on event ID reveals `ACCEPTED_NOT_PUBLISHED(E0500)` and `FACT_WITHOUT_ACCEPTED(E0970)`, yielding **`BLOCK_FACT_PARITY`** for both Finance and Ops, even with an accepted-only waiver.

### 33.10. Exercise J — Quarantine with Multiple Reasons

There are 20 distinct defective events, each violating 2 rules. The Steward counts 40 violations and reports "40 defective records".

**Answer J:** Wrong denominator/grain. **Event-affected count = 20**, **violation occurrences = 40**; report both as separate metrics and use `COUNT(DISTINCT event_id)` for defective record rates. Do not sum overlapping reason counts arbitrarily.

### 33.11. Exercise K — Changing a Rule to Turn Metrics Green

The Data Steward proposes raising the error rate threshold from 1% to 5% because `30/980 ≈ 3.06%`.

**Answer K:** Do not change unilaterally. Require Data Owner approval for risk/metric changes, Consumer Owner SLA impact assessment, and Security review if applicable; pin metric/rule versions and backtest. Finance still enforces **zero critical amount errors** and 100% source coverage, so 5% overall still would not make the data `READY`.

### 33.12. Exercise L — Who Owns the Reference?

`merchant_id` is populated, yet lacks an effective mapping at `event_at`. A DBA offers to insert a row directly into production reference data.

**Answer L:** Reference Owner/Steward determine the authoritative mapping and version/valid-time; Data Steward assesses data product impact; Custodian deploys per approval/tests—never invent mappings or edit production references directly. Verify `0`/`1`/`n` effective matches and retain historical snapshots.

### 33.13. Exercise M — One Person Holding Two Signatures

`u-owner` is simultaneously listed as Ops Consumer Owner; policy requires two independent approvals. The UI has two signature boxes filled by the same principal.

**Answer M:** Does not satisfy separation of duties. Obtain an approved delegate or independent approver per policy; never treat two role flags on the same principal as two people. Record scope, timestamp, and approver identities.

### 33.14. Exercise N — Consumer Uses Data Outside Approved Purpose

Ops receives an accepted-only preview, then copies the table into a settlement pipeline.

**Answer N:** Violation of **purpose limitation**. The Ops Consumer Owner is accountable for enforcing proper usage; the Custodian must enforce ACLs/purpose labels and audits, while Finance keeps `BLOCK` for settlement. A waiver does not follow data into another use case.

### 33.15. Exercise O — Incident Fixed at Source Yet Unpublished

Source Producer fixes the 20 missing events, Reference Owner fixes mappings, Custodian has 1,000 raw events, yet Finance still reads the old revision.

**Answer O:** Do not close the incident merely because the source is fixed. Revalidate under rule/reference versions, reconcile accepted→fact/key/currency, publish an approved restatement/new revision if needed, obtain consumer ACKs/cache invalidation, and verify Finance readiness proof. Each step has distinct owners/approvals.

### 33.16. Exercise P — Point-in-Time Accountability

Owner A is effective `[2026-01-01T00:00Z,2026-12-10T10:00Z)`, Owner B starts at `10:00Z`; the incident is detected at 09:55 while the correction is approved at 10:20.

**Answer P:** Incident detection at 09:55 falls under Owner A's tenure; approval at 10:20 must be performed by Owner B or an active delegate at 10:20. Audit logs retain both rather than attributing every historical decision to the current owner. B must receive incident handover.

### 33.17. Exercise Q — Silent Monitor

A dataset has complete RACI/owners and a green quality dashboard, yet the collector expected to run every 5 minutes produced no observations for 30 minutes.

**Answer Q:** Quality cannot be concluded `PASS` due to **`MISSING_MEASUREMENT`**. Custodian/Monitoring Service Owner must restore the collector, Steward flags the unevaluated scope, and Data Owner must not approve releases lacking evidence; implement a monitor-of-monitors.

### 33.18. Exercise R — Writing a Proper Exception Decision

Describe the minimum fields required to allow an Ops preview while Finance remains `BLOCK`.

**Answer R:** `exception_id,dataset,tenant,snapshot,window,consumer_id=OPS_DASHBOARD,purpose=preview,allowed_projection=accepted-only,exclusions=30 quarantined+20 expected missing,remaining_risks,source_manifest_ref,accepted_fact_parity_ref,security_gate,status,Data_Owner_approval,Ops_Owner_approval,approval_times,expires_at,policy_version,owner,revocation_conditions,consumer_label,notification_and_audit`. Must explicitly state **`NOT_FOR_FINANCE_SETTLEMENT`**. Any expiry or revocation immediately returns the preview to `BLOCK`.

## 34. Mistakes to Avoid

| Mistake | Consequence | Correct Practice |
|---|---|---|
| "The data team owns everything" | Nobody holds business authority | Specific roles and scopes |
| Treating Data Steward as fixer of every source | Issues misrouted | Steward coordinates; producer/reference fixes |
| Letting Custodian change business rules via DB access | Unapproved policy drift | Separate execution from definition |
| Multiple `A`s on one action without separation | Decision conflict | One `A`/action; separate dual approvals |
| Missing `A` on a critical action | No accountability | RACI completeness gate |
| Named owner with inactive principal | Invalid approvals | Directory authority and validity checks |
| Not pinning effective dates | Current owner blamed for past | Versioned assignment history |
| No backup/escalation | Owner leave stalls incidents | Scoped delegation and on-call |
| Accountability without authority | Unenforceable SLAs | Clear authority/escalation |
| All consumers share one readiness status | Finance uses incomplete data | Consumer-specific contracts |
| Technical `TEST_PASS` = `DATA_READY` | Bypasses hard gates | Separate state layers |
| Using raw 980 as expected 980 | Completeness falsely `PASS`es | Verified source manifest |
| Folding 20 missing into quarantine count | Wrong denominator and root cause | Separate populations |
| Counting violations as affected events | Wrong error rate | `COUNT(DISTINCT event_key)` |
| Matching fact `COUNT` = parity `PASS` | Missing/extra keys cancel out | `FULL OUTER` key/value diff |
| Waivers without expiry | Exceptions persist forever | Short expiry/review/revocation |
| Waivers without consumer/purpose | Reused by Finance | Scope/label/ACL |
| Data Owner waiving security/privacy | Exceeds authority | Non-waivable hard gates |
| Two signatures by same principal treated as independent | Breaks separation of duties | Independent approvers when required |
| Dropping quarantined records to shrink error rate | Hides source problems | Immutable raw + reason metrics |
| "Fix complete" without consumer ACK | Stale erroneous data still used | Revision/restate/cache invalidation |
| Changing threshold to turn dashboard green | Source did not improve | Change control/backtest |
| Ignoring monitoring coverage | No alerts because collector died | Monitor the monitor |
| Handover without open issues/waivers | Dropped accountability | Explicit transfer checklist |
| Merging fixing and approving without audit | Self-approval risk | Proposal/approval/enforcement |
| Logging raw PII for "easy debugging" | Data exposure | Restricted evidence refs |
| Using a waiver to close an incident | Loses root cause | Independent issue lifecycle |

## 35. Key Takeaways

**Assigning data owners, stewards, and consumers** is not filling a name into an `owner` column. It means designing **scope, responsibilities, decision authority, evidence, SLAs, backups, and approval history** across the entire data lifecycle.

- **Data Owner** is accountable for definitions, policies, and quality posture within the assigned scope.
- **Data Steward** maintains standards, metric/rule registries, defect analysis, and evidence-backed remediation coordination.
- **Data Custodian/Platform Owner** operates and preserves technical integrity, access controls, and policy-compliant transactions/replays/publications.
- **Source Producer/Reference Owner** repairs data in the respective authoritative systems.
- **Consumer Owner** determines readiness **for their own purpose**, never borrowing waivers meant for another purpose.
- **Security/Privacy** establishes hard controls that cannot be waived by data quality exceptions.

In the fixture (**1,000 expected → 980 raw → 950 accepted + 30 quarantined, 20 source missing, and 12 critical invalid amounts**), **Finance must `BLOCK`**, while **Ops only receives `READY_WITH_LIMITATIONS`** for the **950 accepted facts** when dual approval, independent hard gates, limitation disclosures, and expiry are all in place. Always verify **exactly one Accountable party per action/scope, verified source data and manifest, accepted→fact keys/values, issue states, active authorizations, and consumer contracts**. Quality becomes an operational capability only when **every signal has an assigned handler, every risk has an authorized decision maker, and every decision is auditable**.

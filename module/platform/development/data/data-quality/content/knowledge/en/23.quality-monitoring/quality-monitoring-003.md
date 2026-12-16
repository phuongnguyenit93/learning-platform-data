# Designing Monitoring Dashboards by Dataset and Owner

## Learning Objectives

After completing this lesson, learners will be able to:

1. Design a data quality monitoring dashboard organized by **dataset, measurement timestamp, data source, rule, quality dimension, and accountable party**, rather than rolling everything into one vague “overall quality” number.
2. Distinguish **dataset owner, data steward, technical custodian, pipeline on-call, business approver, and supporting collaborators**, establishing primary/backup accountability and handover rules.
3. Identify **grain, population, numerator, denominator, evaluation cutoff, rule version, and evidence sources** for metrics covering completeness, validity, accuracy, consistency, uniqueness, and timeliness.
4. Design **SLOs, critical hard gates, HEALTHY/AT_RISK/BLOCKED states, UNKNOWN/ERROR states, owner triage, and escalation** calibrated to business impact.
5. Structure the overview, dataset table, owner filters, trends, partition views, rule drill-down, failing record lists, and incident ledger without breaking traceability links.
6. Understand why you **must never treat 0 evaluated records as 100% quality**, add incompatible denominators together, take an unweighted AVG across datasets, or derive manifests/sources-of-truth from the very data being checked.
7. Practice **PostgreSQL** on a synthetic dataset of **3 datasets × 2 days = 6 snapshots**, including **owner change history**, KPIs across all six dimensions, and three latest-day dashboard statuses.
8. Implement an equivalent simulation in **Java 17** using exact arithmetic and classification rules verified by golden vectors.
9. Write queries for incident routing, owner workload tracking, backlogs, aging, acknowledgment, effective-dated ownership, and deduplicated notifications.
10. Prepare acceptance criteria, worked exercises, and operational checklists for governing quality via SQL/Java within the **DATA_QUALITY** service.

## 1. Why Must a Quality Dashboard Be Tied to Datasets and Owners?

A chart page saying only “Data quality = 97.8%” cannot answer:

- Which dataset lost records?
- Which measurement window, source, partition, and cutoff point are impacted?
- Which denominator produced 97.8%, and is there sufficient evidence?
- Was a **critical data element (CDE)** violated, or was it just a minor dip in a low-priority metric?
- Who is **primarily accountable** for investigating and fixing the source? Who covers when they are away?
- Has the issue been acknowledged, is it past SLA, or has a correction arrived requiring restatement?
- Is the report safe to publish, or must it be halted despite looking good overall?

For example, `payments_settlement` might show 98% validity while containing **1 reconciled amount mismatch** and only **80% source-truth evidence**. If this is financial settlement data, a 98% score cannot offset a critical defect. The dashboard should display **BLOCKED**, the impacted count, rule, and owning team—not present 98% as a safe conclusion.

Meanwhile, `customer_profiles` might pass thresholds for completeness, validity, consistency, and uniqueness yet have timeliness slightly below SLO; if no hard gate is broken, **AT_RISK** routed to the latency operations team is appropriate.

**Good design answers three questions at once:** *Which data? What risk? Who owns it until evidence closes the incident?*

### 1.1. Mapping to the Six DATA_QUALITY Dimensions

| Dimension | Question the Dashboard Must Answer | Drill-Down Record Example |
|---|---|---|
| **Completeness** | Did the full expected population arrive? | IDs in manifest absent from source |
| **Validity** | Do fields/records follow schema, domain, and rules? | `$.amount_vnd` is a string instead of a number |
| **Accuracy** | Do values match an independent truth source? | Amount 990 differs from ledger 900 |
| **Consistency** | Do fields, relationships, calculations, and sources conflict? | `CANCELLED` yet positive settled amount |
| **Uniqueness** | Does a valid identity appear more than once? | Same source event/business key twice |
| **Timeliness** | Did data arrive and become ready before deadline? | Event received post-cutoff or pipeline lag |

Do not assume all six dimensions share one grain or denominator. Each metric needs its own contract; one snapshot may hold many rule instances while still yielding **one decision at the dataset × snapshot grain**.

## 2. Dashboard Users and Operational Questions

| Role | Goal | Needs to See | Action Authority |
|---|---|---|---|
| **Business/data product owner** | Decide risk posture for data usage | Dataset, CDE, hard gates, incidents, impact | Approve/hold publication, prioritize remediation |
| **Data steward** | Ensure definitions and evidence validity | Rule version, glossary, truth source, denominators | Verify rules, coordinate remediation |
| **Pipeline custodian / on-call** | Restore operations | Job runs, offsets, evaluator errors, lag, retries | Diagnose and fix pipeline |
| **Source system owner** | Fix upstream root cause | Source IDs, reason/path, producer version | Issue controlled source corrections |
| **Analytics consumer** | Know which numbers are usable | Approved/provisional/blocked, version, freshness | Avoid consuming unapproved outputs |
| **Governance/audit** | Reproduce every decision | Historical metadata, owner-at-time, evidence, approvals | Compliance and traceability checks |

One person can hold multiple roles, yet **final accountability** must never degenerate into “everyone is responsible”.

### 2.1. Difference Between Dataset Owner and Dashboard Builder

- **Dataset owner** is accountable for fitness for purpose and coordinating risk remediation; this does not mean manually editing raw rows.
- **Source owner** fixes payloads/contracts in the originating system.
- **Technical custodian** fixes infrastructure, schedulers, parsers, connectors, checkpoints, and permissions.
- **Data steward** evaluates data semantics, rule versions, sources of truth, and exception policies.
- **Business approver** decides publication or time-bounded waivers for sensitive data.
- **Dashboard developer** builds measurement/display tools and has no authority to accept a business discrepancy.

The dashboard should display **primary owner + deputy + data steward + owner effective date**, linked to an incident channel. Never leave a single individual's email hardcoded as the sole ownership source.

## 3. Defining Grain Before Designing Data Tables

### 3.1. Grains Cannot Substitute for One Another

| Logical Table | Grain / Natural Key | Meaning |
|---|---|---|
| `dataset_catalog` | `dataset_id` | Identity, domain, CDE, criticality |
| `owner_history` | `dataset_id × effective interval` | Time-effective ownership |
| `quality_policy` | `dataset_id × rule_version/effective time` | SLOs, hard gates, and applicability |
| `quality_snapshot` | `dataset_id × snapshot_date × snapshot_id` | Measurement for one fixed period/cutoff |
| `rule_result` | `snapshot_id × rule_id × scope_key` | PASS/FAIL/UNKNOWN/ERROR per rule |
| `exception_record` | `snapshot_id × record_id × reason_id` | Affected records |
| `incident` | `incident_id`, linked to snapshot/rule | Incident lifecycle and responder |
| `publication_version` | `data_product × period × revision` | Outputs consumers are authorized to use |

**Never** use `COUNT(*)` on `rule_result` and call it the number of bad records: one record can break multiple rules. **Never** use `COUNT(incident)` as the count of wrong transactions: one incident may impact thousands of records or represent an outage where nothing could be measured.

### 3.2. Snapshot Keys and Reproducibility

A snapshot should store:

~~~yaml
dataset_id: payments_settlement
snapshot_id: payments_2026-12-09_daily_v1
snapshot_date_utc: "2026-12-09"
evaluation_cutoff_utc: "2026-12-09T23:59:00Z"
source_snapshot_id: source-pay-20261209-v1
manifest_snapshot_id: manifest-pay-20261209-v1
reference_snapshot_id: ledger-20261209-v1
rule_version: dq-pay-v1
ownership_version: ownership-effective-20261209
evaluation_state: OK
publication_state: BLOCKED
~~~

The values above are an **illustrative contract**, not metadata from a real system. When data arrives late or is corrected, create a **new versioned snapshot/revision**, preserving both “as-was-known” and “restated”; never alter historical snapshot counts without an audit trail.

### 3.3. Keys Must Have Explicit Relationships

A dashboard may select date 2026-12-09, while production data spans dozens of partitions and thousands of rule scopes. The aggregation pipeline must preserve:

~~~mermaid
flowchart TD
    A["Raw + source manifest + reference"] --> B["Profiling and rule evaluation"]
    B --> C["Rule results + record exceptions"]
    C --> D["Snapshot aggregation by dataset/cutoff"]
    E["Policy version + SLO/hard gates"] --> F["Health decision"]
    G["Owner history + RACI"] --> F
    D --> F
    F --> H["Dataset dashboard / owner worklist"]
    H --> I["Incident triage / acknowledgment"]
    I --> J["Source correction / re-evaluation"]
    J --> K["Versioned approval / restatement"]
    K --> H
~~~

Viewers must be able to **drill down from status color to rule/record/source evidence**, while ensuring the central dashboard never directly exposes PII or sensitive raw payloads.

## 4. Accountability Model, RACI, and Owner History

### 4.1. One Dataset Has One Primary Owner at Any Point in Time

Illustrative contract:

| Dataset | Nature | Owner on 12/08 | Owner from 12/09 | Deputy | Steward |
|---|---|---|---|---|---|
| `orders_core` | Operational order data | `team_orders` | `team_orders` | `team_data_ops` | `team_dq_stewards` |
| `payments_settlement` | Cash reconciliation, CDE | `team_finance_ops` | `team_finance_ops` | `team_payments_sre` | `team_finance_stewards` |
| `customer_profiles` | Consolidated customer profiles | `team_customer_data` | **`team_crm_platform`** | `team_data_ops` | `team_privacy_stewards` |

Changing the owner of `customer_profiles` on 12/09 **does not alter the owner of the 12/08 snapshot**. The dashboard must distinguish:

- **Owner as-of snapshot:** the team effective when the snapshot was evaluated.
- **Current responder:** the team currently assigned an open incident; may be handed over after organizational changes.
- **Original owner:** preserved in audit logs and incident origin accountability.

Never silently assign past incidents to a new team; transferring responsibility requires an **acknowledgment/handover event**.

### 4.2. Sample RACI for a Settlement Reconciliation Discrepancy

| Activity | Finance owner | Source owner | SRE/on-call | Data steward | Business approver |
|---|---|---|---|---|---|
| Receive alert, log incident | A | C | R | C | I |
| Investigate payload/ledger | A | R | C | R | I |
| Fix producer defect | A | R | C | C | I |
| Recover reference/query outage | A | C | R | C | I |
| Verify rules and reconcile | A | C | C | R | I |
| Approve publication/restatement | R | C | I | C | **A** |
| Update runbook and golden tests | A | R | R | R | I |

R = Responsible (executes); A = Accountable (decides/owns final outcome); C = Consulted; I = Informed. The example table has **one A per activity**; production must align with its own governance structure.

### 4.3. Managing Effective-Dated Ownership

Each owner row carries a half-open interval **[valid_from, valid_to)**. Never allow:

- **Gap:** a snapshot has no primary owner on its date.
- **Overlap:** one snapshot matches two distinct primary owners.
- **Orphan:** an evaluated dataset lacks a catalog/owner entry.
- **Revoked individual owner without deputy:** incidents cannot route.
- **Team transfer without incident handover:** incidents become “orphaned” even though the new owner table is valid.

Enforcing **exactly one owner per snapshot** should be a dashboard hard gate. “Current team” routing is handled separately at runtime; historical ownership must never be overwritten.

## 5. Metric Contracts Across Six Quality Dimensions

We define each snapshot at **dataset × UTC date**, populated by source-evidence/validators. Some counts measure **physical records** while others measure **business keys**, so each must be declared explicitly.

### 5.1. Counter Definitions

| Field | Grain | Meaning |
|---|---|---|
| `expected_keys` | Expected unique keys from manifest | Independent count of **source-expected keys** |
| `matched_expected_keys` | Unique expected keys | Observed keys confirmed in the manifest |
| `physical_rows` | Physical deliveries | Actually received rows, including replays/duplicates |
| `distinct_business_keys` | Unique observed keys | Distinct keys among physical rows |
| `valid_rows` | Physical rows | Rows passing applicable schema/domain checks |
| `consistent_rows` | Physical rows | Rows passing defined consistency checks |
| `timely_rows` | Physical rows | Rows meeting event-time/commit deadlines |
| `reference_assessed_keys` | Unique expected keys | Keys with independent accuracy evidence |
| `reference_pass_keys` | Unique assessed keys | Keys matching the reference truth source |

In the sample data below, every observed key belongs to the expected set; if production has **unexpected keys**, measure them separately rather than treating `distinct_business_keys=matched_expected_keys` as universally true.

### 5.2. Ratios and Denominators

With \(E>0\) expected keys, \(P>0\) physical rows, and \(R\) keys reconciled against the truth source:

\[
\mathrm{completeness}=\frac{\mathrm{matchedExpectedKeys}}{E}.
\]

\[
\mathrm{validity}=\frac{\mathrm{validRows}}{P}.
\]

\[
\mathrm{accuracy}=
\begin{cases}
\mathrm{referencePassKeys}/R,&R>0,\\
\mathrm{UNKNOWN},&R=0.
\end{cases}
\]

\[
\mathrm{referenceCoverage}=\frac{R}{E}.
\]

\[
\mathrm{consistency}=\frac{\mathrm{consistentRows}}{P},\quad
\mathrm{uniqueness}=\frac{\mathrm{distinctBusinessKeys}}{P},\quad
\mathrm{timeliness}=\frac{\mathrm{timelyRows}}{P}.
\]

**Crucial distinction:** `accuracy=39/40=97.5%` hides the fact that only **40/50=80%** of expected keys had evidence. The dashboard must show **accuracy and coverage side by side**; never attribute 100% accuracy to unevaluated items.

### 5.3. Prerequisites Before Publishing Any Ratio

- If `expected_keys=0`, completeness/coverage must report **N/A or UNKNOWN**, never default to 100%.
- If `physical_rows=0`, validity/consistency/uniqueness/timeliness **have no denominator**; mark BLOCKED/UNKNOWN per policy.
- If `reference_assessed_keys=0`, accuracy is **UNKNOWN**; coverage is 0 if `expected>0`.
- Every numerator must sit within domain and be a **subset of its denominator**: `0≤matched≤expected`, `0≤valid,consistent,timely,distinct≤physical`, `0≤pass≤assessed≤expected`.
- Metrics counting **keys** must never be summed directly with metrics counting **physical rows**.
- One record can be both invalid and late; failure counts do not necessarily sum to distinct failing records.
- Every result binds rule version, cutoff, manifest/reference versions, source, owner, and evaluator status.

### 5.4. Denominator Pitfall Example

If a source expects 100 keys, observes 99, and receives 101 physical rows due to 2 duplicates/extra deliveries, dividing `physical/expected=101%` **does not measure completeness**. Completeness requires set/key-aware matching, while duplicates are measured via uniqueness separately.

In the main example, on one day `orders_core` receives **101 physical rows** corresponding to **100 distinct manifest-matched keys**; completeness is **100/100=100%**, and uniqueness is **100/101≈99.01%**, not 101% completeness.

## 6. SLOs, Hard Gates, and Dashboard Statuses

### 6.1. SLOs Differ from Hard Gates

- **SLO:** standard target on a metric; breaches create alerts and backlog.
- **Critical hard gate:** mandatory condition required before data may be used/published for sensitive purposes; breaches must produce BLOCKED.
- **Signal health:** whether rules actually ran with complete evidence.
- **Incident state:** acknowledged/fixing/awaiting approval/closed; does not directly equal quality status.
- **Publication state:** APPROVED/PROVISIONAL/BLOCKED is a downstream gating decision, never inferred blindly from an aggregate score.

For instance, payments might show 97.5% accuracy (below 99.5% SLO) alongside **1 amount mismatch** and **1 business key duplicate**. When settlement policy requires **0 mismatches and 0 duplicates**, the status is not merely AT_RISK—it is **BLOCKED**.

### 6.2. Status Precedence Rules

1. **BLOCKED:** evaluator ERROR/insufficient evidence, owner history does not resolve to exactly one team, missing denominator, missed reference coverage hard gate, missing expected keys below hard gate, or critical business rule violation.
2. **AT_RISK:** sufficient evidence exists and no hard gate is broken, yet at least one of the six ratios falls below the dataset's SLO.
3. **HEALTHY:** sufficient evidence exists, all hard gates PASS, and all six dimensions meet SLO.

**Never default upward:** when accuracy cannot be measured or references time out, do not mark HEALTHY just because `AVG` skips NULL. Applications may expose dedicated states like `UNKNOWN_EVIDENCE`/`ERROR_EVALUATING`, while **publication fails closed** for critical datasets.

### 6.3. SLO Policy for the Three Example Datasets

The thresholds below are **teaching assumptions**, not industry standards:

| Dataset | C | V | A | K | U | T | Min ref coverage | Hard min C | CDE gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `orders_core` | 99% | 99% | 99% | 99% | 99% | 98% | **95%** | **95%** | No zero-defect settlement |
| `payments_settlement` | 99% | 99% | 99.5% | 99% | **100%** | 95% | **95%** | **99%** | **0 duplicates and 0 reference mismatches** |
| `customer_profiles` | 99% | 98% | 99% | 98% | 99% | **95%** | **80%** | **95%** | No zero-defect settlement |

C = completeness, V = validity, A = accuracy, K = consistency, U = uniqueness, T = timeliness. **Min ref coverage** and **Hard min C** are distinct hard gates, not SLO substitutes.

### 6.4. Avoiding Composite Averages That Mask Defects

Suppose five dimensions hit 100%, while accuracy completely lacks reference data. Averaging the five non-null dimensions yields 100%. That is **false confidence**.

Display:
- Six dimensions individually without hiding UNKNOWN.
- Reference/manifest evidence coverage.
- Critical violations / source incidents.
- Dataset-level policy status.
- Owner team and action deadlines.

If a composite score is desired for trending, weights, coverage, and hard gates must be **versioned**; the score never overrides a publication-blocking status.

## 7. Practice Dataset: Three Datasets Across Two Days

### 7.1. Scope of Synthetic Data

We use **exactly one snapshot per dataset per day**, totaling **3 datasets × 2 days = 6 snapshots** across UTC dates **2026-12-08** and **2026-12-09**.

All source manifests, ledgers, and counts are **synthetic**. The objective is computing metrics, hard-gate checks, effective owners, and statuses yourself—**never drawing conclusions about any production system**.

### 7.2. Sealed Counters

| Date | Dataset | Expected E | Matched M | Physical P | Distinct D | Valid V | Consistent K | Timely T | Assessed R | Ref pass A |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 12/08 | orders_core | 100 | 99 | 100 | 99 | 98 | 98 | 95 | 95 | 94 |
| 12/08 | payments_settlement | 50 | 50 | 50 | 50 | 50 | 50 | 49 | 50 | 50 |
| 12/08 | customer_profiles | 200 | 198 | 198 | 198 | 195 | 194 | 190 | 40 | 39 |
| 12/09 | orders_core | 100 | 100 | **101** | 100 | 100 | 100 | 99 | 100 | 99 |
| 12/09 | payments_settlement | 50 | **49** | 50 | **49** | 49 | 48 | 45 | **40** | **39** |
| 12/09 | customer_profiles | 200 | 200 | **201** | 200 | 198 | 199 | **190** | **170** | **169** |

Definitions:
- `P−D` captures excess deliveries from repeated business keys in this demo; **do not** automatically assume all repeated keys are duplicates in multi-lifecycle-event sources.
- `R−A` is the number of keys having reference data that **failed reconciliation** within the assessed population.
- `E−M` is the number of expected keys **not yet observed**, which must not be assumed non-existent in business reality.
- `P−T` is the number of physical rows **failing the timeliness rule** at cutoff; these rows are not necessarily invalid.
- The dataset is frozen at a fixed `evaluation_cutoff`/snapshot version rather than mutating rows continuously without versioning.

### 7.3. Hand-Computed Ratios for 12/09

| Dimension | orders_core | payments_settlement | customer_profiles |
|---|---:|---:|---:|
| Completeness | 100/100 = **100%** | 49/50 = **98%** | 200/200 = **100%** |
| Validity | 100/101 ≈ **99.01%** | 49/50 = **98%** | 198/201 ≈ **98.51%** |
| Accuracy | 99/100 = **99%** | 39/40 = **97.50%** | 169/170 ≈ **99.41%** |
| Consistency | 100/101 ≈ **99.01%** | 48/50 = **96%** | 199/201 ≈ **99.00%** |
| Uniqueness | 100/101 ≈ **99.01%** | 49/50 = **98%** | 200/201 ≈ **99.50%** |
| Timeliness | 99/101 ≈ **98.02%** | 45/50 = **90%** | 190/201 ≈ **94.53%** |
| Reference coverage | 100/100 = **100%** | 40/50 = **80%** | 170/200 = **85%** |

### 7.4. Golden Statuses for 12/09

| Dataset | Owner at Snapshot | Status | Reason |
|---|---|---|---|
| `orders_core` | team_orders | **HEALTHY** | Sufficient evidence; all six dimensions and hard gates pass |
| `payments_settlement` | team_finance_ops | **BLOCKED** | Coverage 80% < 95%, completeness 98% < hard 99%, **1 mismatch**, **1 duplicate** |
| `customer_profiles` | team_crm_platform | **AT_RISK** | Coverage 85% ≥ 80%; only timeliness 94.53% is below 95% SLO |

Latest summary cards: **1 HEALTHY, 1 AT_RISK, 1 BLOCKED**. All three datasets have **an unambiguous primary owner**. Prior-day data supports trend analysis and must never be summed with today's numbers as “today's metrics”.

### 7.5. History and Owner Transfer

On 12/08:
- `orders_core` **AT_RISK** (validity, accuracy, consistency, and timeliness below SLO).
- `payments_settlement` **HEALTHY** (all thresholds and hard gates satisfied).
- `customer_profiles` **BLOCKED** (reference coverage 40/200=20%, below hard min 80%).

On 12/09:
- Orders **improved** to HEALTHY.
- Payments dropped from HEALTHY to BLOCKED, requiring priority financial incident response.
- Customer moved from BLOCKED to AT_RISK after improved reference coverage, though timeliness needs remediation; meanwhile **the owner team changed effective 12/09**.

**Note:** viewers must know *why status changed*. Never render up/down arrows without reason codes, cutoffs, rule versions, and owner changes.

## 8. Screen Design: Overview, List, Detail, and Owner Worklists

### 8.1. Information Hierarchy for Users

~~~text
DATA QUALITY MONITORING / UTC date 2026-12-09
Filters: domain | dataset | owner | severity | status | period
        source | rule version | snapshot cut-off | criticality

Summary:
  datasets with evidence: 3 / 3
  HEALTHY 1 | AT_RISK 1 | BLOCKED 1
  financial CDE blocked: 1
  unresolved incidents: 4 (synthetic example below)

Table:
  Dataset             Owner            Status     C   V   A   K   U   T  Ref cov
  orders_core         team_orders      HEALTHY   100  99  99  99  99  98    100
  payments_settlement team_finance_ops BLOCKED    98  98  98  96  98  90     80
  customer_profiles   team_crm_platform AT_RISK  100  99  99  99 100  95     85

Drill-down:
  snapshot -> dimension -> rule -> affected keys -> evidence/owner
  incident backlog -> acknowledgment -> corrective action -> audit
~~~

Numbers in this UI mockup are **rounded to 0–100% integers for compact layout illustration**; gate evaluation must use **unrounded ratios** (for instance, `190/201≈94.53%` is below 95%, even if a 0-decimal column prints 95). Production UIs should render **at least two decimal places** with tooltips/denominators.

### 8.2. Mandatory Columns in the Dataset Table

| Column Group | Minimum Contents | Avoid |
|---|---|---|
| Identity | Dataset, domain, criticality, source | Using display name as unique key |
| Temporal | Snapshot date, evaluation cutoff, freshness | Mixing business date and processing time |
| Responsibility | Primary owner, deputy, steward, current assignee | One hardcoded personal email |
| Quality | Six dimensions with numerators/denominators; coverage | Colored cells with no denominators |
| Decision | HEALTHY/AT_RISK/BLOCKED and primary reason | Using average score instead of gates |
| Action | Incident count, oldest OPEN age, due_at, ACK state | “Red” status with no action path |
| Evidence | Manifest, reference, run/rule versions | Concluding accuracy without source |
| Trend | Comparing equivalent snapshots and policy versions | Comparing periods with differing definitions |

### 8.3. Drill-Down by Owner

When filtering on `team_finance_ops`, users should see:

1. Datasets owned by this team **at the selected point in time**.
2. Datasets currently BLOCKED/AT_RISK and their exact reasons.
3. Incidents currently **assigned** to the team, including incidents inherited via valid handover.
4. Deadlines, ACK state, escalation, impact estimates, and runbook links.
5. Impacted records/columns/rules under proper authorization.
6. Correction/reconciliation evidence and decision history.

**Owner-as-of** and **current assignee** are not the same column. Both filter modes must be labeled clearly so reorganizations never erase historical accountability.

### 8.4. Accessible and Risk-Aware Status Rendering

Never convey status purely via red/amber/green color: include **text labels, icons or patterns, explanations, and update timestamps**. Sort priority by *criticality → BLOCKED → incident age → impact*, not alphabetically by dataset name.

Screens must distinguish **data-quality state** from **monitoring-evaluator health**. When the evaluation job fails, show `ERROR_EVALUATING / NO_FRESH_MEASUREMENT`; never show yesterday's green badge without displaying its age.

## 9. Owner-Based Alert Routing and Incident Lifecycle

### 9.1. Alert Routing

- **P1 BLOCKED**: financial/CDE hard gate; notify primary owner and on-call, escalate when past SLA.
- **P2 AT_RISK**: SLO breach without breaking hard gates; route to owner/deputy queue while avoiding pager noise.
- **P3 WATCH**: mild negative trend or acceptable evidence delay; log ticket/triage instead of paging until threshold is crossed.
- **MONITORING_ERROR**: evaluator/query/manifest failed to run; notify monitoring ops and dataset owner without marking data valid.

Real policies must separate **data severity** from **operational severity** and prevent suppression rules from hiding critical alerts.

### 9.2. Incident Lifecycle

~~~text
DETECTED
  -> ROUTED
  -> ACKNOWLEDGED
  -> INVESTIGATING
  -> MITIGATING / WAITING_SOURCE
  -> VALIDATED_CORRECTION
  -> AWAITING_APPROVAL
  -> RESOLVED / RESTATED
  -> CLOSED
~~~

Every state transition needs `actor, timestamp, reason, evidence, policy_version`. Never allow users to set `RESOLVED` simply by closing a ticket while rules still FAIL or references remain unready.

### 9.3. Preventing Duplicate Alerts

An incident fingerprint can combine:

~~~text
dataset_id
+ rule_id
+ affected_scope (partition/market)
+ policy_version
+ source_incident_signature
~~~

Whether window/time is included depends on incident policy: each new snapshot may represent a **recurrence of the same root cause**, not necessarily a brand-new P1 incident every day. Keep **evaluation events** separate from **incident lifecycle**.

One record breaking three rules should not trigger three simultaneous pages; group by root cause while preserving individual failure reasons for auditability.

## 10. PostgreSQL: Catalog, Policy, Ownership, and Snapshot Data

### 10.1. Setup and Scope

The examples below use PostgreSQL syntax (`TEMP TABLE`, `LATERAL`, `FILTER`, `NUMERIC`). Run them **sequentially within a single SQL session** since temporary tables and views live inside that session. All data is synthetic: never modify any production system or external tables.

Key rules:
- Time-effective ownership is stored separately, **never hardcoded in snapshot metrics**.
- SLOs are stored as **fractions between 0 and 1**, not strings like `"99%"`.
- Metrics store **raw numerators and denominators**, not only rounded ratios.
- Every snapshot carries ID, dataset, date, cutoff, manifest, reference, and rule version.
- Every counter enforces domain checks to keep impossible numbers off the dashboard.

### 10.2. Dataset Catalog

~~~sql
CREATE TEMP TABLE dq_dataset_catalog (
    dataset_id TEXT PRIMARY KEY,
    business_domain TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (
        criticality IN ('STANDARD','CDE_FINANCIAL','CDE_PRIVACY')
    )
);

INSERT INTO dq_dataset_catalog VALUES
 ('orders_core','order_operations','STANDARD'),
 ('payments_settlement','financial_settlement','CDE_FINANCIAL'),
 ('customer_profiles','customer_domain','CDE_PRIVACY');
~~~

`CDE_PRIVACY` indicates sensitivity and access-control requirements, **not** an automatic zero-defect settlement gate on every rule. Quality policies and data access policies must stay separate.

### 10.3. Date-Effective Owner History

~~~sql
CREATE TEMP TABLE dq_owner_history (
    dataset_id TEXT NOT NULL
        REFERENCES dq_dataset_catalog(dataset_id),
    valid_from DATE NOT NULL,
    valid_to DATE,
    primary_owner TEXT NOT NULL,
    deputy_owner TEXT NOT NULL,
    steward_team TEXT NOT NULL,
    PRIMARY KEY (dataset_id,valid_from),
    CHECK (valid_to IS NULL OR valid_to>valid_from)
);

INSERT INTO dq_owner_history VALUES
 ('orders_core','2026-01-01',NULL,
  'team_orders','team_data_ops','team_dq_stewards'),
 ('payments_settlement','2026-01-01',NULL,
  'team_finance_ops','team_payments_sre',
  'team_finance_stewards'),
 ('customer_profiles','2026-01-01','2026-12-09',
  'team_customer_data','team_data_ops',
  'team_privacy_stewards'),
 ('customer_profiles','2026-12-09',NULL,
  'team_crm_platform','team_data_ops',
  'team_privacy_stewards');
~~~

`valid_to` is **exclusive**. Hence `customer_profiles` on 12/08 selects `team_customer_data`, and on 12/09 selects `team_crm_platform`—never both.

A primary key on `(dataset_id,valid_from)` **does not automatically prevent all overlapping ranges**; queries below check owner match counts per snapshot. Production needs `daterange` exclusion constraints, approved owner-change transactions, and coverage checks across **all active dates**, not just sample days.

### 10.4. SLO and Hard-Gate Policy

~~~sql
CREATE TEMP TABLE dq_monitor_policy (
    dataset_id TEXT PRIMARY KEY
        REFERENCES dq_dataset_catalog(dataset_id),
    min_completeness NUMERIC NOT NULL,
    min_validity NUMERIC NOT NULL,
    min_accuracy NUMERIC NOT NULL,
    min_consistency NUMERIC NOT NULL,
    min_uniqueness NUMERIC NOT NULL,
    min_timeliness NUMERIC NOT NULL,
    min_reference_coverage NUMERIC NOT NULL,
    hard_min_completeness NUMERIC NOT NULL,
    financial_zero_defect BOOLEAN NOT NULL,
    CHECK (
      min_completeness BETWEEN 0 AND 1
      AND min_validity BETWEEN 0 AND 1
      AND min_accuracy BETWEEN 0 AND 1
      AND min_consistency BETWEEN 0 AND 1
      AND min_uniqueness BETWEEN 0 AND 1
      AND min_timeliness BETWEEN 0 AND 1
      AND min_reference_coverage BETWEEN 0 AND 1
      AND hard_min_completeness BETWEEN 0 AND 1
    )
);

INSERT INTO dq_monitor_policy VALUES
 ('orders_core',
  0.99,0.99,0.99,0.99,0.99,0.98,
  0.95,0.95,FALSE),
 ('payments_settlement',
  0.99,0.99,0.995,0.99,1.00,0.95,
  0.95,0.99,TRUE),
 ('customer_profiles',
  0.99,0.98,0.99,0.98,0.99,0.95,
  0.80,0.95,FALSE);
~~~

In this demo, policy is assumed unchanged over the two days. **Real systems need policy versions and effective intervals**, because comparing ratios across periods under shifting definitions creates illusory trends.

### 10.5. Metric Snapshot Source Table

~~~sql
CREATE TEMP TABLE dq_monitor_snapshot (
    snapshot_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL
        REFERENCES dq_dataset_catalog(dataset_id),
    snapshot_date DATE NOT NULL,
    evaluation_cutoff TIMESTAMPTZ NOT NULL,
    source_manifest_id TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
      CHECK (evaluation_state IN (
        'OK','PENDING','ERROR_EVALUATING'
      )),
    expected_keys INTEGER NOT NULL,
    matched_expected_keys INTEGER NOT NULL,
    physical_rows INTEGER NOT NULL,
    distinct_business_keys INTEGER NOT NULL,
    valid_rows INTEGER NOT NULL,
    consistent_rows INTEGER NOT NULL,
    timely_rows INTEGER NOT NULL,
    reference_assessed_keys INTEGER NOT NULL,
    reference_pass_keys INTEGER NOT NULL,
    UNIQUE(dataset_id,snapshot_date),
    CHECK (
      expected_keys>0
      AND physical_rows>=0
      AND matched_expected_keys BETWEEN 0 AND expected_keys
      AND distinct_business_keys BETWEEN 0 AND physical_rows
      AND valid_rows BETWEEN 0 AND physical_rows
      AND consistent_rows BETWEEN 0 AND physical_rows
      AND timely_rows BETWEEN 0 AND physical_rows
      AND reference_assessed_keys BETWEEN 0 AND expected_keys
      AND reference_pass_keys BETWEEN 0 AND reference_assessed_keys
    )
);

INSERT INTO dq_monitor_snapshot VALUES
 ('orders_20261208','orders_core','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-orders-08',
  'ref-orders-08','dq-orders-v1','OK',
  100,99,100,99,98,98,95,95,94),
 ('payments_20261208','payments_settlement','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-pay-08',
  'ref-pay-08','dq-pay-v1','OK',
  50,50,50,50,50,50,49,50,50),
 ('customers_20261208','customer_profiles','2026-12-08',
  '2026-12-08 23:59:00+00','manifest-customer-08',
  'ref-customer-08','dq-customer-v1','OK',
  200,198,198,198,195,194,190,40,39),
 ('orders_20261209','orders_core','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-orders-09',
  'ref-orders-09','dq-orders-v1','OK',
  100,100,101,100,100,100,99,100,99),
 ('payments_20261209','payments_settlement','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-pay-09',
  'ref-pay-09','dq-pay-v1','OK',
  50,49,50,49,49,48,45,40,39),
 ('customers_20261209','customer_profiles','2026-12-09',
  '2026-12-09 23:59:00+00','manifest-customer-09',
  'ref-customer-09','dq-customer-v1','OK',
  200,200,201,200,198,199,190,170,169);
~~~

**Limitation of the demo schema:** the `UNIQUE(dataset_id,snapshot_date)` constraint assumes one canonical snapshot per day. Production should support `snapshot_revision` or `supersedes_snapshot_id` rather than overwriting when late data is reconciled/backfilled; latest views must define a clear rule for picking the active revision.

### 10.6. Sanity Check of Raw Counts per Day

~~~sql
SELECT
    snapshot_date,
    COUNT(*) AS datasets_measured,
    SUM(expected_keys) AS expected_key_counts_across_datasets,
    SUM(physical_rows) AS physical_rows_across_datasets
FROM dq_monitor_snapshot
GROUP BY snapshot_date
ORDER BY snapshot_date;
~~~

Expect **3 datasets per day**. The summed expected/physical totals here serve only to inspect **volume**; never call them the shared denominator of a company-wide accuracy or uniqueness rate when populations, weights, and definitions differ across datasets.

## 11. PostgreSQL: Computing Six Ratios and Joining Effective-Dated Owners

### 11.1. A View with Numerators, Denominators, and Policies

~~~sql
CREATE TEMP VIEW dq_monitor_scored AS
SELECT
    s.*,
    c.business_domain,
    c.criticality,
    p.min_completeness,
    p.min_validity,
    p.min_accuracy,
    p.min_consistency,
    p.min_uniqueness,
    p.min_timeliness,
    p.min_reference_coverage,
    p.hard_min_completeness,
    p.financial_zero_defect,
    owner_state.owner_matches,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.primary_owner
    END AS owner_team,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.deputy_owner
    END AS deputy_team,
    CASE
      WHEN owner_state.owner_matches=1
        THEN owner_state.steward_team
    END AS steward_team,

    s.matched_expected_keys::NUMERIC
      / NULLIF(s.expected_keys,0)
      AS completeness_ratio,
    s.valid_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS validity_ratio,
    s.reference_pass_keys::NUMERIC
      / NULLIF(s.reference_assessed_keys,0)
      AS accuracy_ratio,
    s.consistent_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS consistency_ratio,
    s.distinct_business_keys::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS uniqueness_ratio,
    s.timely_rows::NUMERIC
      / NULLIF(s.physical_rows,0)
      AS timeliness_ratio,
    s.reference_assessed_keys::NUMERIC
      / NULLIF(s.expected_keys,0)
      AS reference_coverage_ratio
FROM dq_monitor_snapshot AS s
JOIN dq_dataset_catalog AS c
  ON c.dataset_id=s.dataset_id
JOIN dq_monitor_policy AS p
  ON p.dataset_id=s.dataset_id
LEFT JOIN LATERAL (
    SELECT
        COUNT(*) AS owner_matches,
        MIN(h.primary_owner) AS primary_owner,
        MIN(h.deputy_owner) AS deputy_owner,
        MIN(h.steward_team) AS steward_team
    FROM dq_owner_history AS h
    WHERE h.dataset_id=s.dataset_id
      AND s.snapshot_date>=h.valid_from
      AND (
        h.valid_to IS NULL
        OR s.snapshot_date<h.valid_to
      )
) AS owner_state ON TRUE;
~~~

Because `COUNT(*)` in the owner subquery has no GROUP BY, it returns **one row even when no owner matches**, with `owner_matches=0`. Never “just pick `MIN(owner_team)`” if more than one owner matches; the view displays an owner only when **exactly one** matches.

### 11.2. Viewing Unrounded Ratios and Display Percentages

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    owner_matches,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*validity_ratio,2)
      AS validity_pct,
    ROUND(100*accuracy_ratio,2)
      AS accuracy_pct,
    ROUND(100*consistency_ratio,2)
      AS consistency_pct,
    ROUND(100*uniqueness_ratio,2)
      AS uniqueness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS reference_coverage_pct
FROM dq_monitor_scored
ORDER BY snapshot_date,dataset_id;
~~~

**Round only for display.** Threshold comparisons below must use the full-precision `NUMERIC` `*_ratio` columns, because `94.53%` rounded to an integer percentage displays 95% even though it is **actually below the 95% SLO**.

### 11.3. Verifying Unique Ownership per Snapshot

~~~sql
SELECT
    snapshot_id,
    dataset_id,
    snapshot_date,
    owner_matches
FROM dq_monitor_scored
WHERE owner_matches<>1
ORDER BY snapshot_date,dataset_id;
~~~

Demo output: **0 rows**. If there are 0 or 2 owners, the dashboard must report **BLOCKED** or a dedicated governance-error status and open a ticket for metadata governance.

### 11.4. Viewing Effective-Dated Owner History

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    deputy_team,
    steward_team
FROM dq_monitor_scored
WHERE dataset_id='customer_profiles'
ORDER BY snapshot_date;
~~~

Expected:

~~~text
2026-12-08 customer_profiles team_customer_data
2026-12-09 customer_profiles team_crm_platform
~~~

If you join every snapshot to a catalog table storing only “current owner”, the 12/08 result has its **history rewritten**, breaking pre-/post-handover accountability analysis.

## 12. PostgreSQL: Computing HEALTHY, AT_RISK, and BLOCKED States

### 12.1. Listing Every Breached SLO and Hard Gate

These flags evaluate the **unrounded** ratios and columns from `dq_monitor_scored`:

~~~sql
CREATE TEMP VIEW dq_monitor_decisions AS
SELECT
    s.*,
    ARRAY_REMOVE(ARRAY[
      CASE WHEN s.completeness_ratio
           <s.min_completeness
        THEN 'COMPLETENESS' END,
      CASE WHEN s.validity_ratio
           <s.min_validity
        THEN 'VALIDITY' END,
      CASE WHEN s.accuracy_ratio
           <s.min_accuracy
        THEN 'ACCURACY' END,
      CASE WHEN s.consistency_ratio
           <s.min_consistency
        THEN 'CONSISTENCY' END,
      CASE WHEN s.uniqueness_ratio
           <s.min_uniqueness
        THEN 'UNIQUENESS' END,
      CASE WHEN s.timeliness_ratio
           <s.min_timeliness
        THEN 'TIMELINESS' END
    ]::TEXT[], NULL::TEXT) AS violated_slos,

    ARRAY_REMOVE(ARRAY[
      CASE WHEN s.evaluation_state<>'OK'
        THEN 'EVALUATOR_NOT_OK' END,
      CASE WHEN s.owner_matches<>1
        THEN 'OWNER_ASSIGNMENT_INVALID' END,
      CASE WHEN s.expected_keys=0
             OR s.physical_rows=0
             OR s.reference_assessed_keys=0
        THEN 'MISSING_DENOMINATOR_OR_EVIDENCE' END,
      CASE WHEN s.reference_coverage_ratio
           <s.min_reference_coverage
        THEN 'REFERENCE_COVERAGE' END,
      CASE WHEN s.completeness_ratio
           <s.hard_min_completeness
        THEN 'HARD_COMPLETENESS' END,
      CASE WHEN s.financial_zero_defect
             AND s.physical_rows>s.distinct_business_keys
        THEN 'FINANCIAL_DUPLICATE_KEY' END,
      CASE WHEN s.financial_zero_defect
             AND s.reference_assessed_keys
                 >s.reference_pass_keys
        THEN 'FINANCIAL_REFERENCE_MISMATCH' END
    ]::TEXT[], NULL::TEXT) AS violated_hard_gates,

    CASE
      WHEN s.evaluation_state<>'OK'
        THEN 'BLOCKED'
      WHEN s.owner_matches<>1
        THEN 'BLOCKED'
      WHEN s.expected_keys=0
        OR s.physical_rows=0
        OR s.reference_assessed_keys=0
        THEN 'BLOCKED'
      WHEN s.financial_zero_defect
       AND (
        s.physical_rows>s.distinct_business_keys
        OR s.reference_assessed_keys>s.reference_pass_keys
       )
        THEN 'BLOCKED'
      WHEN s.reference_coverage_ratio
         <s.min_reference_coverage
        THEN 'BLOCKED'
      WHEN s.completeness_ratio
         <s.hard_min_completeness
        THEN 'BLOCKED'
      WHEN s.completeness_ratio<s.min_completeness
        OR s.validity_ratio<s.min_validity
        OR s.accuracy_ratio<s.min_accuracy
        OR s.consistency_ratio<s.min_consistency
        OR s.uniqueness_ratio<s.min_uniqueness
        OR s.timeliness_ratio<s.min_timeliness
        THEN 'AT_RISK'
      ELSE 'HEALTHY'
    END AS quality_status,

    CASE
      WHEN s.evaluation_state<>'OK'
        THEN 'EVALUATOR_NOT_OK'
      WHEN s.owner_matches<>1
        THEN 'OWNER_ASSIGNMENT_INVALID'
      WHEN s.expected_keys=0
        OR s.physical_rows=0
        OR s.reference_assessed_keys=0
        THEN 'MISSING_DENOMINATOR_OR_EVIDENCE'
      WHEN s.financial_zero_defect
       AND (
        s.physical_rows>s.distinct_business_keys
        OR s.reference_assessed_keys>s.reference_pass_keys
       )
        THEN 'FINANCIAL_ZERO_DEFECT_GATE'
      WHEN s.reference_coverage_ratio
         <s.min_reference_coverage
        THEN 'REFERENCE_COVERAGE_BELOW_GATE'
      WHEN s.completeness_ratio
         <s.hard_min_completeness
        THEN 'COMPLETENESS_BELOW_HARD_GATE'
      WHEN s.completeness_ratio<s.min_completeness
        OR s.validity_ratio<s.min_validity
        OR s.accuracy_ratio<s.min_accuracy
        OR s.consistency_ratio<s.min_consistency
        OR s.uniqueness_ratio<s.min_uniqueness
        OR s.timeliness_ratio<s.min_timeliness
        THEN 'SLO_BREACH'
      ELSE 'ALL_APPLICABLE_GATES_PASS'
    END AS primary_reason
FROM dq_monitor_scored AS s;
~~~

**Keep both arrays** `violated_slos` and `violated_hard_gates` so every breach stays visible, not just `primary_reason`. The primary reason follows policy priority rather than arbitrary alphabetical `MIN(reason_code)`.

### 12.2. Reconciling Outcomes Across All Six Snapshots

~~~sql
SELECT
    snapshot_date,
    dataset_id,
    owner_team,
    quality_status,
    primary_reason,
    violated_slos,
    violated_hard_gates
FROM dq_monitor_decisions
ORDER BY snapshot_date,dataset_id;
~~~

Expected:

| Date | Dataset | Status | Primary reason |
|---|---|---|---|
| 12/08 | customer_profiles | **BLOCKED** | REFERENCE_COVERAGE_BELOW_GATE |
| 12/08 | orders_core | **AT_RISK** | SLO_BREACH |
| 12/08 | payments_settlement | **HEALTHY** | ALL_APPLICABLE_GATES_PASS |
| 12/09 | customer_profiles | **AT_RISK** | SLO_BREACH |
| 12/09 | orders_core | **HEALTHY** | ALL_APPLICABLE_GATES_PASS |
| 12/09 | payments_settlement | **BLOCKED** | FINANCIAL_ZERO_DEFECT_GATE |

Showing multiple reasons is essential: payments on 12/09 triggers **4 hard-gate flags** at the aggregate view: **REFERENCE_COVERAGE, HARD_COMPLETENESS, FINANCIAL_DUPLICATE_KEY, and FINANCIAL_REFERENCE_MISMATCH**. These are **4 breach categories**, not necessarily 4 distinct failing records.

### 12.3. Fetching the Latest Snapshot per Dataset

~~~sql
CREATE TEMP VIEW dq_latest_dashboard AS
WITH ranked AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (
            PARTITION BY dataset_id
            ORDER BY
                snapshot_date DESC,
                evaluation_cutoff DESC,
                snapshot_id DESC
        ) AS version_rank
    FROM dq_monitor_decisions AS d
)
SELECT *
FROM ranked
WHERE version_rank=1;
~~~

### 12.4. Latest Dataset Detail Dashboard

~~~sql
SELECT
    dataset_id,
    snapshot_date,
    owner_team,
    deputy_team,
    criticality,
    quality_status,
    primary_reason,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*validity_ratio,2)
      AS validity_pct,
    ROUND(100*accuracy_ratio,2)
      AS accuracy_pct,
    ROUND(100*consistency_ratio,2)
      AS consistency_pct,
    ROUND(100*uniqueness_ratio,2)
      AS uniqueness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS coverage_pct,
    violated_hard_gates,
    violated_slos
FROM dq_latest_dashboard
ORDER BY
    CASE quality_status
      WHEN 'BLOCKED' THEN 1
      WHEN 'AT_RISK' THEN 2
      ELSE 3
    END,
    dataset_id;
~~~

Expect exactly **three rows**: payments BLOCKED, customer AT_RISK, orders HEALTHY. `coverage_pct=80.00` for payments must sit clearly next to `accuracy_pct=97.50`.

### 12.5. Three Overview Cards

~~~sql
SELECT
    COUNT(*) AS total_datasets,
    COUNT(*) FILTER (
      WHERE quality_status='HEALTHY'
    ) AS healthy_count,
    COUNT(*) FILTER (
      WHERE quality_status='AT_RISK'
    ) AS at_risk_count,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
    ) AS blocked_count,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
        AND criticality='CDE_FINANCIAL'
    ) AS financial_cde_blocked
FROM dq_latest_dashboard;
~~~

Expected:

~~~text
total_datasets=3
healthy_count=1
at_risk_count=1
blocked_count=1
financial_cde_blocked=1
~~~

**Never** display yesterday's snapshot as today's without marking it stale. Production requires `latest_cutoff_age` and a freshness contract; when no timely snapshot arrives, the monitoring board must expose a separate **MONITORING_STALE** state.

## 13. PostgreSQL: Incident Ledger, Routing, and Owner Worklists

### 13.1. Separating Quality Evaluation from Incident Lifecycle

One dataset can have **multiple rule failures** driven by a single root-cause incident; or an incident can stay open after a newer snapshot passes rules while awaiting business approval. Therefore:

- `dq_monitor_decisions` describes quality by snapshot and policy.
- `dq_monitor_incident` describes responder, deadline, ACK, and remediation.
- Incidents reference snapshots/rules and source evidence, yet **incident status never alters dataset quality status**.
- Owner as-of and current assignee may diverge after handover; both must be kept.

### 13.2. Creating the Synthetic Incident Table

~~~sql
CREATE TEMP TABLE dq_monitor_incident (
    incident_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL
        REFERENCES dq_monitor_snapshot(snapshot_id),
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL
        CHECK (severity IN ('P1','P2','P3')),
    affected_records INTEGER NOT NULL
        CHECK (affected_records>=0),
    incident_status TEXT NOT NULL
        CHECK (incident_status IN (
          'OPEN','ACKNOWLEDGED','INVESTIGATING',
          'RESOLVED','CLOSED'
        )),
    original_owner TEXT NOT NULL,
    current_assignee TEXT NOT NULL,
    detected_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    resolved_at TIMESTAMPTZ,
    CHECK (due_at>=detected_at),
    CHECK (
      acknowledged_at IS NULL
      OR acknowledged_at>=detected_at
    ),
    CHECK (
      resolved_at IS NULL
      OR resolved_at>=detected_at
    )
);

INSERT INTO dq_monitor_incident VALUES
 ('PAY-001','payments_20261209',
  'accuracy_reference_mismatch','P1',1,
  'OPEN','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 02:00:00+00',
  NULL,NULL),

 ('PAY-002','payments_20261209',
  'reference_coverage','P1',10,
  'ACKNOWLEDGED','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 06:00:00+00',
  '2026-12-10 00:10:00+00',NULL),

 ('PAY-003','payments_20261209',
  'duplicate_business_key','P1',1,
  'OPEN','team_finance_ops','team_finance_ops',
  '2026-12-10 00:00:00+00',
  '2026-12-10 08:00:00+00',
  NULL,NULL),

 ('CRM-001','customers_20261209',
  'timeliness_slo_breach','P2',11,
  'ACKNOWLEDGED','team_crm_platform','team_crm_platform',
  '2026-12-10 00:00:00+00',
  '2026-12-10 12:00:00+00',
  '2026-12-10 01:00:00+00',NULL),

 ('CRM-000','customers_20261208',
  'reference_coverage','P1',160,
  'RESOLVED','team_customer_data','team_customer_data',
  '2026-12-09 00:00:00+00',
  '2026-12-09 08:00:00+00',
  '2026-12-09 01:00:00+00',
  '2026-12-09 06:00:00+00');
~~~

`affected_records` is a **per-rule impact count**, whose key sets are not necessarily disjoint. PAY-002 has 10 expected keys lacking reference verification (`50−40`); PAY-001 has one assessed mismatch; PAY-003 has one duplicate delivery. **Never sum `10+1+1` to claim 12 distinct bad keys.**

CRM-001 has `201−190=11` late deliveries. CRM-000 is the 12/08 coverage incident marked RESOLVED; it remains in the audit trail under the old owner rather than being deleted when ownership shifted to `team_crm_platform`.

### 13.3. Open Incidents at a Fixed Reference Cutoff

For reproducible queries, fix `as_of=2026-12-10 04:00 UTC` rather than depending on the learner's system clock:

~~~sql
SELECT
    i.incident_id,
    s.dataset_id,
    s.snapshot_date,
    i.rule_id,
    i.severity,
    i.affected_records,
    i.incident_status,
    i.original_owner,
    i.current_assignee,
    i.acknowledged_at,
    i.due_at,
    (
      i.due_at <
       TIMESTAMPTZ '2026-12-10 04:00:00+00'
    ) AS overdue_at_cutoff,
    (
      TIMESTAMPTZ '2026-12-10 04:00:00+00'
        - i.detected_at
    ) AS incident_age
FROM dq_monitor_incident AS i
JOIN dq_monitor_snapshot AS s
  ON s.snapshot_id=i.snapshot_id
WHERE i.incident_status NOT IN ('RESOLVED','CLOSED')
ORDER BY i.severity,i.due_at,i.incident_id;
~~~

Expect **4 unclosed incidents**: PAY-001, PAY-002, PAY-003, CRM-001. Of these, **PAY-001 is overdue** at 04:00 UTC; the rest are not yet past `due_at` in this example.

**Overdue by `due_at`** is distinct from overdue ACK; maintain separate deadlines for acknowledgment and resolution.

### 13.4. Worklist by Current Assignee

~~~sql
SELECT
    current_assignee,
    COUNT(*) AS unresolved_incidents,
    COUNT(*) FILTER (
      WHERE severity='P1'
    ) AS p1_incidents,
    COUNT(*) FILTER (
      WHERE incident_status='OPEN'
    ) AS unacknowledged_open_incidents,
    COUNT(*) FILTER (
      WHERE due_at
        < TIMESTAMPTZ '2026-12-10 04:00:00+00'
    ) AS overdue_incidents
FROM dq_monitor_incident
WHERE incident_status NOT IN ('RESOLVED','CLOSED')
GROUP BY current_assignee
ORDER BY p1_incidents DESC,current_assignee;
~~~

Expected:

| Assignee | Unresolved | P1 | OPEN (un-ACKed) | Overdue |
|---|---:|---:|---:|---:|
| `team_finance_ops` | 3 | 3 | 2 | 1 |
| `team_crm_platform` | 1 | 0 | 0 | 0 |

Filter by **`current_assignee`** for active remediation queues; filter by **`owner_team` as-of snapshot** for accountability at measurement time. The two teams need not match after a handover.

### 13.5. Attaching Incident Counts to the Latest Dataset Table

~~~sql
SELECT
    d.dataset_id,
    d.owner_team,
    d.quality_status,
    COUNT(i.incident_id) FILTER (
      WHERE i.incident_status NOT IN (
        'RESOLVED','CLOSED'
      )
    ) AS unresolved_for_latest_snapshot
FROM dq_latest_dashboard AS d
LEFT JOIN dq_monitor_incident AS i
  ON i.snapshot_id=d.snapshot_id
GROUP BY
    d.dataset_id,d.owner_team,d.quality_status
ORDER BY d.dataset_id;
~~~

Expected: **orders=0, payments=3, customers=1**. An incident from a prior snapshot may still be open; this query **intentionally counts incidents belonging only to the latest snapshot**. If the goal is multi-period backlog, join incidents by dataset via snapshots without restricting to latest `snapshot_id`.

### 13.6. Unacknowledged Alerts

~~~sql
SELECT
    incident_id,
    current_assignee,
    severity,
    detected_at
FROM dq_monitor_incident
WHERE incident_status='OPEN'
  AND acknowledged_at IS NULL
ORDER BY severity,detected_at;
~~~

In the sample this returns PAY-001 and PAY-003. To alert on “unacknowledged > 15 minutes”, evaluate `ack_due_at` or a dedicated SLO rather than checking `acknowledged_at IS NULL` alone.

## 14. PostgreSQL: Trends by Dataset and Owner

### 14.1. Comparing Status Across Two Days

~~~sql
SELECT
    dataset_id,
    snapshot_date,
    owner_team,
    quality_status,
    LAG(quality_status) OVER (
      PARTITION BY dataset_id
      ORDER BY snapshot_date
    ) AS previous_status,
    ROUND(100*completeness_ratio,2)
      AS completeness_pct,
    ROUND(100*timeliness_ratio,2)
      AS timeliness_pct,
    ROUND(100*reference_coverage_ratio,2)
      AS evidence_coverage_pct
FROM dq_monitor_decisions
ORDER BY dataset_id,snapshot_date;
~~~

- **orders_core:** AT_RISK → HEALTHY.
- **payments_settlement:** HEALTHY → BLOCKED, driven by hard gates and multiple SLOs.
- **customer_profiles:** BLOCKED → AT_RISK; **owner also changed** on 12/09.

Viewers must separate **health transitions** from **ownership handovers**. Never infer that a newly assigned owner caused data improvement merely because both fell on the same day.

### 14.2. Accountability Summary by Current Latest-Snapshot Owner

~~~sql
SELECT
    owner_team,
    COUNT(*) AS owned_datasets,
    COUNT(*) FILTER (
      WHERE quality_status='HEALTHY'
    ) AS healthy,
    COUNT(*) FILTER (
      WHERE quality_status='AT_RISK'
    ) AS at_risk,
    COUNT(*) FILTER (
      WHERE quality_status='BLOCKED'
    ) AS blocked
FROM dq_latest_dashboard
GROUP BY owner_team
ORDER BY blocked DESC,at_risk DESC,owner_team;
~~~

This is a **distribution of dataset counts**, not bad record counts, and carries no criticality weighting. An owner of ten small datasets may face less risk than an owner of one settlement dataset.

### 14.3. Drilling Down Into Breached Dimensions

~~~sql
SELECT
    d.dataset_id,
    d.quality_status,
    u.dimension
FROM dq_latest_dashboard AS d
CROSS JOIN LATERAL UNNEST(
    d.violated_slos
) AS u(dimension)
ORDER BY d.dataset_id,u.dimension;
~~~

On 12/09:
- Orders has zero SLO breaches.
- Payments breaches all **six** SLOs in the example.
- Customer breaches only **TIMELINESS**.

One dataset can breach multiple dimensions, yet payments' `6 SLO breaches` are **not** six independent incidents or six failing records. To count datasets, use `COUNT(DISTINCT dataset_id)`.

### 14.4. Comparing Evidence Coverage Changes in Percentage Points

~~~sql
WITH evidence AS (
    SELECT
        dataset_id,
        snapshot_date,
        reference_coverage_ratio,
        LAG(reference_coverage_ratio) OVER (
            PARTITION BY dataset_id
            ORDER BY snapshot_date
        ) AS previous_coverage
    FROM dq_monitor_decisions
)
SELECT
    dataset_id,
    snapshot_date,
    ROUND(100*reference_coverage_ratio,2)
        AS coverage_pct,
    ROUND(100*previous_coverage,2)
        AS previous_coverage_pct,
    ROUND(
      100*(reference_coverage_ratio-previous_coverage),2
    ) AS change_percentage_points
FROM evidence
ORDER BY dataset_id,snapshot_date;
~~~

From 12/08 to 12/09:
- Orders: 95%→100%, **+5 percentage points**.
- Payments: 100%→80%, **−20 percentage points**.
- Customers: 20%→85%, **+65 percentage points**.

Do not call `+65 percentage points` a “65% relative increase”. Percentage points and relative change from baseline are distinct units.

### 14.5. Pooled Aggregate Metrics Mask Local Risk

~~~sql
SELECT
    SUM(reference_pass_keys)::NUMERIC
      / NULLIF(SUM(reference_assessed_keys),0)
      AS pooled_accuracy_on_assessed_keys
FROM dq_latest_dashboard;
~~~

This calculation is meaningful **only when accuracy definitions and populations are compatible**. It must never override payments' hard gate; a single financial mismatch can be diluted by large volumes from other datasets.

Another aggregate `AVG(accuracy_ratio)` assigns equal weight to every dataset regardless of volume. Explain units, weights, purpose, and false-confidence risks—never assume a single “company-wide quality score” is universally valid.

## 15. Evidence Sources, Freshness, and Dashboard Boundaries

### 15.1. Completeness Requires an Independent Expected Universe

If a job observes 49 payment keys, it **cannot know 1 key is missing** without an independent manifest confirming expected=50. Flow:

1. Receive a manifest with owner, version, cutoff, partition coverage, and finality.
2. Compare expected keys against observed distinct keys at the right grain, logging missing, unexpected, and duplicate items separately.
3. Evaluate validity/consistency/timeliness over the declared raw/eligible population without quietly filtering bad rows out of the denominator.
4. When the manifest is unavailable, emit `UNKNOWN_EVIDENCE` or `ERROR_EVALUATING`; never report `observed/observed=100%`.

### 15.2. Accuracy Always Requires Coverage

Payments on 12/09 has **50 expected**, **40 reference-assessed**, **39 matched**, one mismatch. Assessed accuracy=**97.50%**, evidence coverage=**80%**, and 10 expected keys lack accuracy proof. Never claim those 10 keys are right or wrong; distinguish missing references, pending cutoffs, and service timeouts.

100% accuracy at 1% coverage is nowhere near sufficient to approve financial reports. **Reference rate and coverage must appear side by side** in the UI.

### 15.3. Stale Snapshots: Never Turn “Yesterday's Green” into Current State

Every widget should know:

~~~text
last_successful_evaluation_cutoff
last_evaluation_attempt
monitoring_job_state
source_manifest_ready
reference_snapshot_ready
owner_registry_ready
snapshot_revision
freshness_slo
~~~

When no timely measurement exists:

- Display **AS OF 2026-12-09 23:59 UTC** or the actual cutoff.
- Distinguish `last_known_quality_state` from `current_monitoring_state`.
- Surface `MONITORING_STALE`/`ERROR_EVALUATING` and route to the technical custodian/on-call.
- Publication authority under CDE policy must fail closed when critical evidence is absent.
- Do not blame the source data merely because the monitoring system itself errored.

The 12/09 date here is an **example timestamp**, not the state of a live system on the day the learner reads this lesson.

### 15.4. Versioning Policies, Ownership, and Publication Rights

If customer timeliness threshold tightens from 95% to 99%, the exact same `190/201` ratio shifts status with **zero change in source evidence**. If ownership transfers effective 12/09, prior incidents retain their original owner and require formal handover.

Recommended metadata:

~~~yaml
dataset_id: customer_profiles
rule_version: dq-customer-v1
policy_version: monitor-customer-v1
ownership_effective_from: "2026-12-09"
snapshot_date_utc: "2026-12-09"
evaluation_cutoff_utc: "2026-12-09T23:59:00Z"
source_manifest_version: manifest-customer-09
reference_version: ref-customer-09
data_grain: unique expected customer key / physical row
display_precision: 2_decimal_places
hard_gate_priority:
  - evaluator_and_owner
  - financial_zero_defect
  - reference_coverage
  - completeness
~~~

Production requires `change_actor, approval, effective_date, policy_diff, rollback_plan`. This lesson holds policy constant across both days for illustration.

### 15.5. Access Control During Drill-Down

- Default dashboards display aggregates without exposing PII or personal identifiers.
- Raw exceptions and evidence pointers must enforce RBAC/ABAC, access auditing, masking, and retention.
- Being an operational owner team **does not automatically grant read access to all raw customer profiles**.
- Never use `order_id` or `customer_id` as high-cardinality metric labels.
- For small cohorts, mitigate individual inference risks from drill-down aggregates.
- The owner may differ from the data access administrator; document action and approval permissions explicitly.

## 16. Java 17: Computing the Dataset and Effective-Owner Dashboard

### 16.1. Why Add a Java Example?

SQL excels at aggregation and drill-down; Java frequently runs in pipeline services consuming evaluation results, classifying incidents, and serving dashboard APIs. Both sides must agree on:

- Identical **snapshot grain** and sealed counters.
- Identical SLO thresholds, hard gates, and precedence order.
- Identical owner history with half-open effective intervals.
- **Exact numeric semantics**, avoiding `double` for threshold comparisons.
- Identical golden outcomes and separation between quality status and publication approval.

The Java 17 class below uses the **exact six counter rows extracted from the SQL INSERTs in Section 10**, accessing no external systems. It relies solely on the Java standard library with zero extra dependencies.

### 16.2. Complete Java 17 Class

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;

public final class DatasetOwnerQualityDashboard {
    private static final MathContext MC =
        MathContext.DECIMAL128;
    private static final BigDecimal HUNDRED =
        new BigDecimal("100");

    record Policy(
        String datasetId,
        BigDecimal minCompleteness,
        BigDecimal minValidity,
        BigDecimal minAccuracy,
        BigDecimal minConsistency,
        BigDecimal minUniqueness,
        BigDecimal minTimeliness,
        BigDecimal minReferenceCoverage,
        BigDecimal hardMinCompleteness,
        boolean financialZeroDefect
    ) {}

    record OwnerRange(
        String datasetId,
        LocalDate from,
        LocalDate toExclusive,
        String primaryOwner,
        String deputyOwner,
        String stewardTeam
    ) {
        boolean active(String dataset, LocalDate day) {
            return datasetId.equals(dataset)
                && !day.isBefore(from)
                && (toExclusive == null
                    || day.isBefore(toExclusive));
        }
    }

    record Snapshot(
        String snapshotId,
        String datasetId,
        LocalDate day,
        int expected,
        int matched,
        int physical,
        int distinct,
        int valid,
        int consistent,
        int timely,
        int assessed,
        int referencePass,
        String evaluatorState
    ) {}

    record Decision(
        Snapshot snapshot,
        String owner,
        int ownerMatches,
        Map<String,BigDecimal> ratios,
        List<String> sloBreaches,
        List<String> hardGateFailures,
        String status,
        String primaryReason
    ) {}

    static BigDecimal dec(String input) {
        return new BigDecimal(input);
    }

    static Policy policy(
        String id,
        String c, String v, String a,
        String k, String u, String t,
        String coverage, String hardC, boolean financial
    ) {
        return new Policy(
            id,dec(c),dec(v),dec(a),
            dec(k),dec(u),dec(t),
            dec(coverage),dec(hardC),financial
        );
    }

    static Map<String,Policy> policies() {
        Policy orders = policy(
            "orders_core",
            "0.99","0.99","0.99",
            "0.99","0.99","0.98",
            "0.95","0.95",false);
        Policy payments = policy(
            "payments_settlement",
            "0.99","0.99","0.995",
            "0.99","1.00","0.95",
            "0.95","0.99",true);
        Policy customers = policy(
            "customer_profiles",
            "0.99","0.98","0.99",
            "0.98","0.99","0.95",
            "0.80","0.95",false);
        return Map.of(
            orders.datasetId(),orders,
            payments.datasetId(),payments,
            customers.datasetId(),customers
        );
    }

    static LocalDate day(String input) {
        return LocalDate.parse(input);
    }

    static OwnerRange owner(
        String id, String from, String until,
        String primary, String deputy, String steward
    ) {
        return new OwnerRange(
            id, day(from),
            until==null?null:day(until),
            primary,deputy,steward
        );
    }

    static List<OwnerRange> ownershipHistory() {
        return List.of(
            owner("orders_core","2026-01-01",null,
                  "team_orders","team_data_ops",
                  "team_dq_stewards"),
            owner("payments_settlement","2026-01-01",null,
                  "team_finance_ops","team_payments_sre",
                  "team_finance_stewards"),
            owner("customer_profiles",
                  "2026-01-01","2026-12-09",
                  "team_customer_data","team_data_ops",
                  "team_privacy_stewards"),
            owner("customer_profiles","2026-12-09",null,
                  "team_crm_platform","team_data_ops",
                  "team_privacy_stewards")
        );
    }

    static Snapshot s(
        String id, String dataset, String date,
        int expected, int matched, int physical,
        int distinct, int valid, int consistent,
        int timely, int assessed, int referencePass,
        String evaluator
    ) {
        return new Snapshot(
            id,dataset,day(date),
            expected,matched,physical,distinct,
            valid,consistent,timely,
            assessed,referencePass,evaluator
        );
    }

    static List<Snapshot> snapshots() {
        return List.of(
            s("orders_20261208","orders_core","2026-12-08",
              100,99,100,99,98,98,95,95,94,"OK"),
            s("payments_20261208","payments_settlement","2026-12-08",
              50,50,50,50,50,50,49,50,50,"OK"),
            s("customers_20261208","customer_profiles","2026-12-08",
              200,198,198,198,195,194,190,40,39,"OK"),
            s("orders_20261209","orders_core","2026-12-09",
              100,100,101,100,100,100,99,100,99,"OK"),
            s("payments_20261209","payments_settlement","2026-12-09",
              50,49,50,49,49,48,45,40,39,"OK"),
            s("customers_20261209","customer_profiles","2026-12-09",
              200,200,201,200,198,199,190,170,169,"OK")
        );
    }

    static BigDecimal ratio(int numerator,int denominator) {
        if (denominator==0) return null;
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator),MC);
    }

    static String pct(BigDecimal ratio) {
        if (ratio==null) return "UNKNOWN";
        return ratio.multiply(HUNDRED)
            .setScale(2,RoundingMode.HALF_UP)
            .toPlainString()+"%";
    }

    static boolean below(
        BigDecimal ratio, BigDecimal threshold
    ) {
        return ratio != null
            && ratio.compareTo(threshold)<0;
    }

    static void verifyCounters(Snapshot s) {
        if (s.expected()<=0
            || s.physical()<0
            || s.matched()<0
            || s.matched()>s.expected()
            || s.distinct()<0
            || s.distinct()>s.physical()
            || s.valid()<0
            || s.valid()>s.physical()
            || s.consistent()<0
            || s.consistent()>s.physical()
            || s.timely()<0
            || s.timely()>s.physical()
            || s.assessed()<0
            || s.assessed()>s.expected()
            || s.referencePass()<0
            || s.referencePass()>s.assessed()) {
            throw new IllegalStateException(
                "Invalid metric numerator/denominator: "
                +s.snapshotId());
        }
    }

    static Decision evaluate(
        Snapshot s, Policy p, List<OwnerRange> history
    ) {
        verifyCounters(s);

        List<OwnerRange> activeOwners=history.stream()
            .filter(o -> o.active(s.datasetId(),s.day()))
            .toList();
        int ownerMatches=activeOwners.size();
        String owner=ownerMatches==1
            ? activeOwners.get(0).primaryOwner():null;

        BigDecimal c=ratio(s.matched(),s.expected());
        BigDecimal v=ratio(s.valid(),s.physical());
        BigDecimal a=ratio(s.referencePass(),s.assessed());
        BigDecimal k=ratio(s.consistent(),s.physical());
        BigDecimal u=ratio(s.distinct(),s.physical());
        BigDecimal t=ratio(s.timely(),s.physical());
        BigDecimal coverage=ratio(
            s.assessed(),s.expected());

        Map<String,BigDecimal> rates=
            new LinkedHashMap<>();
        rates.put("COMPLETENESS",c);
        rates.put("VALIDITY",v);
        rates.put("ACCURACY",a);
        rates.put("CONSISTENCY",k);
        rates.put("UNIQUENESS",u);
        rates.put("TIMELINESS",t);
        rates.put("REFERENCE_COVERAGE",coverage);

        List<String> slo=new ArrayList<>();
        if (below(c,p.minCompleteness()))
            slo.add("COMPLETENESS");
        if (below(v,p.minValidity()))
            slo.add("VALIDITY");
        if (below(a,p.minAccuracy()))
            slo.add("ACCURACY");
        if (below(k,p.minConsistency()))
            slo.add("CONSISTENCY");
        if (below(u,p.minUniqueness()))
            slo.add("UNIQUENESS");
        if (below(t,p.minTimeliness()))
            slo.add("TIMELINESS");

        boolean noEvidence =
            s.expected()==0
            || s.physical()==0
            || s.assessed()==0;
        boolean financialFail =
            p.financialZeroDefect()
            && (s.physical()>s.distinct()
                || s.assessed()>s.referencePass());

        List<String> gates=new ArrayList<>();
        if (!"OK".equals(s.evaluatorState()))
            gates.add("EVALUATOR_NOT_OK");
        if (ownerMatches!=1)
            gates.add("OWNER_ASSIGNMENT_INVALID");
        if (noEvidence)
            gates.add("MISSING_DENOMINATOR_OR_EVIDENCE");
        if (below(coverage,p.minReferenceCoverage()))
            gates.add("REFERENCE_COVERAGE");
        if (below(c,p.hardMinCompleteness()))
            gates.add("HARD_COMPLETENESS");
        if (p.financialZeroDefect()
            && s.physical()>s.distinct()) {
            gates.add("FINANCIAL_DUPLICATE_KEY");
        }
        if (p.financialZeroDefect()
            && s.assessed()>s.referencePass()) {
            gates.add("FINANCIAL_REFERENCE_MISMATCH");
        }

        String status;
        String reason;
        if (!"OK".equals(s.evaluatorState())) {
            status="BLOCKED";
            reason="EVALUATOR_NOT_OK";
        } else if (ownerMatches!=1) {
            status="BLOCKED";
            reason="OWNER_ASSIGNMENT_INVALID";
        } else if (noEvidence) {
            status="BLOCKED";
            reason="MISSING_DENOMINATOR_OR_EVIDENCE";
        } else if (financialFail) {
            status="BLOCKED";
            reason="FINANCIAL_ZERO_DEFECT_GATE";
        } else if (below(
            coverage,p.minReferenceCoverage())) {
            status="BLOCKED";
            reason="REFERENCE_COVERAGE_BELOW_GATE";
        } else if (below(c,p.hardMinCompleteness())) {
            status="BLOCKED";
            reason="COMPLETENESS_BELOW_HARD_GATE";
        } else if (!slo.isEmpty()) {
            status="AT_RISK";
            reason="SLO_BREACH";
        } else {
            status="HEALTHY";
            reason="ALL_APPLICABLE_GATES_PASS";
        }

        return new Decision(
            s,owner,ownerMatches,
            Collections.unmodifiableMap(
                new LinkedHashMap<>(rates)),
            List.copyOf(slo),
            List.copyOf(gates),
            status,reason);
    }

    static void checkGolden(
        List<Decision> decisions,
        Map<String,Decision> latest
    ) {
        Map<String,String> expected=Map.of(
            "orders_20261208","AT_RISK",
            "payments_20261208","HEALTHY",
            "customers_20261208","BLOCKED",
            "orders_20261209","HEALTHY",
            "payments_20261209","BLOCKED",
            "customers_20261209","AT_RISK"
        );

        if (decisions.size()!=6 || latest.size()!=3) {
            throw new IllegalStateException(
                "Snapshot count mismatch");
        }
        for (Decision d : decisions) {
            String status=expected.get(
                d.snapshot().snapshotId());
            if (status==null || !status.equals(d.status())) {
                throw new IllegalStateException(
                    "Golden status mismatch: "
                    +d.snapshot().snapshotId()
                    +" => "+d.status());
            }
            if (d.ownerMatches()!=1) {
                throw new IllegalStateException(
                    "Owner assignment not unique");
            }
        }

        Decision orders=latest.get("orders_core");
        Decision payments=latest.get("payments_settlement");
        Decision customer=latest.get("customer_profiles");

        if (!"HEALTHY".equals(orders.status())
            || !"team_orders".equals(orders.owner())
            || !"BLOCKED".equals(payments.status())
            || !"team_finance_ops".equals(payments.owner())
            || !"AT_RISK".equals(customer.status())
            || !"team_crm_platform".equals(customer.owner())) {
            throw new IllegalStateException(
                "Latest dashboard gold mismatch");
        }

        if (payments.hardGateFailures().size()!=4
            || customer.sloBreaches().size()!=1
            || !customer.sloBreaches()
                .contains("TIMELINESS")
            || orders.sloBreaches().size()!=0) {
            throw new IllegalStateException(
                "Rule breach vector mismatch");
        }

        if (payments.ratios().get("ACCURACY")
                .compareTo(dec("0.975"))!=0
            || payments.ratios()
                .get("REFERENCE_COVERAGE")
                .compareTo(dec("0.8"))!=0
            || customer.ratios()
                .get("TIMELINESS")
                .compareTo(dec("0.95"))>=0) {
            throw new IllegalStateException(
                "Expected ratios/rounding mismatch");
        }
    }

    public static void main(String[] args) {
        Map<String,Policy> policies=policies();
        List<OwnerRange> owners=ownershipHistory();
        List<Decision> results=new ArrayList<>();
        Map<String,Decision> latest=new TreeMap<>();

        for (Snapshot s : snapshots()) {
            Policy p=policies.get(s.datasetId());
            if (p==null) {
                throw new IllegalStateException(
                    "Missing policy: "+s.datasetId());
            }
            Decision d=evaluate(s,p,owners);
            results.add(d);

            Decision previous=latest.get(s.datasetId());
            if (previous==null
                || s.day().isAfter(
                    previous.snapshot().day())) {
                latest.put(s.datasetId(),d);
            }

            System.out.printf(
                Locale.ROOT,
                "%s %s owner=%s status=%s reason=%s"
                +" coverage=%s timely=%s%n",
                s.day(),s.datasetId(),d.owner(),
                d.status(),d.primaryReason(),
                pct(d.ratios().get("REFERENCE_COVERAGE")),
                pct(d.ratios().get("TIMELINESS"))
            );
        }

        checkGolden(results,latest);

        int healthy=0;
        int risk=0;
        int blocked=0;
        for (Decision d : latest.values()) {
            switch (d.status()) {
                case "HEALTHY" -> healthy++;
                case "AT_RISK" -> risk++;
                case "BLOCKED" -> blocked++;
                default -> throw new IllegalStateException(
                    "Unknown quality status");
            }
        }
        if (healthy!=1 || risk!=1 || blocked!=1) {
            throw new IllegalStateException(
                "Summary counts changed");
        }

        // Negative governance test: overlapping owner interval.
        List<OwnerRange> invalidHistory=
            new ArrayList<>(owners);
        invalidHistory.add(
            owner("customer_profiles",
                  "2026-12-09",null,
                  "team_wrong","team_data_ops",
                  "team_privacy_stewards")
        );
        Snapshot currentCustomer=
            latest.get("customer_profiles").snapshot();
        Decision ownerCollision=evaluate(
            currentCustomer,
            policies.get("customer_profiles"),
            invalidHistory
        );
        if (!"BLOCKED".equals(ownerCollision.status())
            || !"OWNER_ASSIGNMENT_INVALID".equals(
                ownerCollision.primaryReason())) {
            throw new IllegalStateException(
                "Overlapping ownership not blocked");
        }

        System.out.printf(
            Locale.ROOT,
            "LATEST datasets=%d HEALTHY=%d AT_RISK=%d"
            +" BLOCKED=%d%n",
            latest.size(),healthy,risk,blocked
        );
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Java Output Must Match SQL

~~~text
2026-12-08 orders_core owner=team_orders
  status=AT_RISK reason=SLO_BREACH
2026-12-08 payments_settlement owner=team_finance_ops
  status=HEALTHY reason=ALL_APPLICABLE_GATES_PASS
2026-12-08 customer_profiles owner=team_customer_data
  status=BLOCKED reason=REFERENCE_COVERAGE_BELOW_GATE

2026-12-09 orders_core owner=team_orders
  status=HEALTHY reason=ALL_APPLICABLE_GATES_PASS
2026-12-09 payments_settlement owner=team_finance_ops
  status=BLOCKED reason=FINANCIAL_ZERO_DEFECT_GATE
2026-12-09 customer_profiles owner=team_crm_platform
  status=AT_RISK reason=SLO_BREACH

LATEST datasets=3 HEALTHY=1 AT_RISK=1 BLOCKED=1
Golden tests PASS
~~~

The program also prints coverage and timeliness for every snapshot; the lines above simply highlight **status and owner**.

### 16.4. What This Program Must Not Implicitly Claim

- It only demonstrates classification from **already evaluated counters**; it does not run data profiling or compare against source manifests/references.
- It does not implement HTTP, Kafka, schedulers, checkpoints, a durable incident ledger, or user RBAC.
- It uses `BigDecimal / MathContext.DECIMAL128` for threshold checks, never comparing screen-rounded ratios.
- It does not support intra-day snapshot revisions; production needs versioned event records and canonical revision selection rules.
- Owner collision is a hard gate: never pick an arbitrary owner and route silently.
- Accuracy is NULL when no reference-assessed records exist; policies must fail closed on critical datasets.
- Golden assertions guard **status, hard-gate vector, effective owner, coverage, and rounding level**, without proving every possible code path was tested.
- Publication authority for financial/business data remains a separate approval layer beyond emitting `HEALTHY`.

## 17. Testing Correctness of the Monitoring Dashboard Itself

### 17.1. A Monitoring Dashboard Is a Data Product Needing DQ Tests

A dashboard showing the wrong owner or “HEALTHY” despite missing evidence causes damage similar to corrupt source numbers. Test:

- **Identity integrity:** every dataset has a catalog entry, policy, and unique effective-dated owner.
- **Temporal integrity:** cutoffs, latest snapshot selection rules, and owner history not overwritten by current owner.
- **Metric arithmetic:** accurate numerators/denominators; no division by zero or row multiplication from JOINs.
- **Gate semantics:** hard gates override SLOs; aggregate scores never hide CDE defects.
- **Incident routing:** clear assignees, ACKs, escalations, and handovers.
- **Presentation:** rounding never flips decisions; UNKNOWN/stale states render explicitly.
- **Security/accessibility:** unauthorized roles cannot view raw rows; colored indicators always include text labels.

### 17.2. Golden Assertions Across All Six Snapshots

~~~sql
WITH expected (
    snapshot_id,expected_status,expected_owner
) AS (
  VALUES
   ('orders_20261208','AT_RISK','team_orders'),
   ('payments_20261208','HEALTHY','team_finance_ops'),
   ('customers_20261208','BLOCKED','team_customer_data'),
   ('orders_20261209','HEALTHY','team_orders'),
   ('payments_20261209','BLOCKED','team_finance_ops'),
   ('customers_20261209','AT_RISK','team_crm_platform')
)
SELECT
    e.snapshot_id,
    e.expected_status,
    a.quality_status AS actual_status,
    e.expected_owner,
    a.owner_team AS actual_owner
FROM expected AS e
LEFT JOIN dq_monitor_decisions AS a
  ON a.snapshot_id=e.snapshot_id
WHERE a.snapshot_id IS NULL
   OR e.expected_status
      IS DISTINCT FROM a.quality_status
   OR e.expected_owner
      IS DISTINCT FROM a.owner_team
ORDER BY e.snapshot_id;
~~~

Expect **0 rows**. Any mismatch requires investigating counts, owner intervals, policy versions, and code—never rewrite expected values to match buggy output.

### 17.3. Detecting Overlapping Owner Intervals

~~~sql
SELECT
    a.dataset_id,
    a.valid_from AS first_start,
    a.valid_to AS first_end,
    b.valid_from AS second_start,
    b.valid_to AS second_end
FROM dq_owner_history AS a
JOIN dq_owner_history AS b
  ON a.dataset_id=b.dataset_id
 AND a.valid_from<b.valid_from
 AND (
     a.valid_to IS NULL
     OR a.valid_to>b.valid_from
 )
ORDER BY a.dataset_id,a.valid_from,b.valid_from;
~~~

Demo output: **0 rows**. This condition only catches **overlaps** ordered by interval start; it does **not** catch gaps. Verify every snapshot has `owner_matches=1`, and in production enforce constraints/registry coverage across all active periods.

### 17.4. Negative Test for Owner Collision

Inside a rolled-back test transaction or fixture copy, insert a second active owner starting `2026-12-09` for `customer_profiles` alongside the existing owner. Golden expected:

~~~text
Input: 2 active owner rows for customer_profiles on 2026-12-09
owner_matches=2
quality_status=BLOCKED
primary_reason=OWNER_ASSIGNMENT_INVALID
routing=METADATA_GOVERNANCE_TRIAGE
~~~

Never pick `MIN(owner_team)` or last-write-wins just to show an owner name; that is a **governance hard-gate failure**.

### 17.5. Rounding Must Never Flip Conclusions

~~~sql
SELECT
    dataset_id,
    timeliness_ratio,
    min_timeliness,
    ROUND(100*timeliness_ratio,0)
      AS rounded_for_bad_ui,
    timeliness_ratio<min_timeliness
      AS actually_below_slo
FROM dq_latest_dashboard
WHERE dataset_id='customer_profiles';
~~~

Customer result on 12/09: `190/201≈94.53%`, rounded to integer percentage yields **95**, yet `actually_below_slo=TRUE`. Compare thresholds using exact ratios, never formatted display strings.

### 17.6. Negative Tests for Evaluators and Denominators

| Test | Expected |
|---|---|
| `expected_keys=0` | Reject input or BLOCKED/UNKNOWN; never 100% completeness |
| `physical_rows=0`, expected>0 | Raw-row dimensions lack denominators; hard gate |
| `reference_assessed_keys=0` | Accuracy UNKNOWN, coverage 0; never HEALTHY |
| `reference_pass_keys>assessed_keys` | Reject invalid metric input |
| `matched_expected_keys>expected_keys` | Reject invalid metric input |
| `distinct_business_keys>physical_rows` | Reject invalid uniqueness input |
| `evaluation_state=ERROR_EVALUATING` | BLOCKED/ERROR; never reuse old accuracy to PASS |
| 0 or 2 active owner teams | BLOCKED; never guess |
| Latest snapshot overdue | MONITORING_STALE; record age and last-known status |
| Financial with 1 duplicate | BLOCKED under zero-defect gate |
| Financial with 1 reference mismatch | BLOCKED even if accuracy looks high |
| Policy v2 on same snapshot | Separate versions; do not plot trend under one definition |
| Rerun same source/rule/reference | Identical metrics/decisions; idempotent |
| Approved correction | New snapshot revision; preserve as-was-known |

These are **additional acceptance tests**, not added into the six golden snapshots of the core example.

## 18. UI Layout, APIs, and Alerting Mechanisms

### 18.1. Four-Zone Screen Layout

1. **Header/context:** domain, UTC date, as-of cutoff, last successful run, manifest/reference/owner readiness, versions.
2. **Summary:** dataset counts by status, blocked CDEs, open/overdue incidents.
3. **Dataset table:** owner, criticality, six dimensions, coverage, hard-gate reasons, trends, drill-down links.
4. **Owner worklist:** current assignee, P1/P2, ACK, due_at, grain-accurate affected counts, fix/approval status.

Owner filters must state explicitly whether they mean `owner_at_snapshot`, `current_assignee`, or `data_steward`. Never use current owner to rewrite past accountability.

### 18.2. API Response for a Dataset Card

~~~json
{
  "dataset_id": "payments_settlement",
  "snapshot_id": "payments_20261209",
  "snapshot_date_utc": "2026-12-09",
  "owner_as_of_snapshot": "team_finance_ops",
  "deputy_team": "team_payments_sre",
  "quality_status": "BLOCKED",
  "primary_reason": "FINANCIAL_ZERO_DEFECT_GATE",
  "completeness": {
    "numerator": 49, "denominator": 50
  },
  "accuracy": {
    "numerator": 39, "denominator": 40,
    "coverage_numerator": 40,
    "coverage_denominator": 50
  },
  "uniqueness": {
    "numerator": 49, "denominator": 50
  },
  "violated_hard_gates": [
    "REFERENCE_COVERAGE",
    "HARD_COMPLETENESS",
    "FINANCIAL_DUPLICATE_KEY",
    "FINANCIAL_REFERENCE_MISMATCH"
  ],
  "publication_state": "BLOCKED"
}
~~~

The schema can extend to the other four dimensions, cutoffs, rule/manifest/reference versions, and incident links. Even when the API includes precomputed rates, keep **numerators/denominators** so consumers see coverage and sample size. Never let client formatting define threshold precision differently from the engine.

### 18.3. Routed Notification Payload Example

~~~text
severity=P1
dataset=payments_settlement
snapshot=payments_20261209
owner_at_snapshot=team_finance_ops
current_assignee=team_finance_ops
status=BLOCKED
top_reason=FINANCIAL_ZERO_DEFECT_GATE
hard_gate_types=4
reference_coverage=40/50
accuracy=39/40
duplicate_deliveries=1
incident_ids=PAY-001,PAY-002,PAY-003
due_at_utc=per incident
runbook_link=approved owned reference
~~~

Construct alert fingerprints from dataset, rule, scope, policy version, and source incident signature. Version deduplication/escalation rules; never suppress a new financial mismatch merely because the dataset already has another open incident.

### 18.4. Annotated Multi-Period Charts

Charts should include:
- Daily cutoffs and markers for missing snapshots.
- Policy/rule version changes so definitions are not mixed.
- Owner handover markers.
- Evidence coverage series right next to accuracy.
- Source/partition coverage and sample counts.
- UNKNOWN/ERROR rendered as **gaps without trustworthy data**, never interpolated across as if data were complete.
- Both **as-measured** and **restated** views under matching policies when comparisons are needed.

Never present an upward “score” chart while omitting that stewards just relaxed thresholds or altered denominator rules.

## 19. Runbook: Investigating and Closing Incidents by Owner

### 19.1. Minimum Triage Sequence

1. **Identify the affected card:** dataset ID, snapshot ID, UTC date/cutoff, rule version, evaluation state, and data criticality.
2. **Verify measurability:** did evaluation complete, are manifests and references ready, and does metadata resolve to exactly one owner?
3. **Confirm ownership:** primary owner as-of, deputy, current assignee, data steward, and handover history.
4. **Read all hard-gate flags first:** never start with average scores or pretty percentages.
5. **Inspect each dimension ratio with numerator/denominator:** keys, physical rows, reference-assessed counts.
6. **Verify source evidence:** expected universe/manifest version, reference snapshot, source event IDs, parser/rule errors.
7. **Isolate root cause:** producer defect, pipeline lag, duplicate, reference outage, metadata policy, missing records, or rule regression.
8. **Assess impact:** CDEs, settlement, downstream consumers, published or upcoming reporting periods.
9. **Route remediation:** source owner fixes payload, SRE fixes pipeline, steward validates semantics, business owner decides publication.
10. **Create/merge incident:** exact fingerprint and scope without duplicate pages across rules sharing one root cause.
11. **Record ACK and plan:** assignee, SLA/due, deputy/escalation, and remediation evidence.
12. **Quarantine failing records durably when needed:** never delete raw records or lose source offsets after monitor failures.
13. **Ingest controlled correction/new version:** never overwrite originals to “turn the dashboard green”.
14. **Re-evaluate:** under the same or approved policy version after verifying source/reference readiness.
15. **Reconcile before/after:** affected keys, dimension ratios, hard gates, publication deltas, and historical snapshots.
16. **Obtain approval:** business/CDE approver decides publish, hold, or restatement with actor/time/evidence.
17. **Close incident with proof:** owner confirmation, passing rules/approved exception, downstream notified.
18. **Add golden test:** prevent recurrence from root cause; update runbook and monitor SLIs.

### 19.2. Incident A — payments_settlement BLOCKED

On 12/09:
- Expected keys **50**, matched **49** → completeness **98%** (< hard 99%).
- Physical rows 50, distinct keys 49 → **one duplicate delivery**.
- Reference assessed 40, pass 39 → **one mismatch**, accuracy **97.5%**, coverage **80%** (< hard 95%).
- Validity **98%**, consistency **96%**, timeliness **90%**, all below payments SLOs.

**Primary accountable owner:** `team_finance_ops`; deputy `team_payments_sre`; steward `team_finance_stewards`.

Correct actions:

1. Keep settlement publication **BLOCKED**, specifying affected period and consumers.
2. Inspect manifest to confirm the missing key and check source offsets/corrections for potential data loss.
3. Compare against the independent ledger/financial reference snapshot across all 40 assessed keys; confirm genuine evidenced mismatch.
4. Check whether the duplicate is an identical retry or two valid lifecycle events; never blindly dedup via `DISTINCT`.
5. Determine why 10 keys lack reference coverage: missing, pending cutoff, and service outage are three distinct causes.
6. Reconcile timeliness, source lag, and pipeline latency; never relax deadlines just to lower failure counts.
7. Track the 3 sample incidents with ACK/due dates and assignees.
8. Re-evaluate after source correction and verified manifest/reference while preserving old versions.
9. Request business approval for any restatement; never flip P1 to RESOLVED merely because next day's dashboard turned green.

### 19.3. Incident B — customer_profiles AT_RISK After Owner Transfer

On 12/09: `timely=190/201≈94.53%`, below the 95% SLO; however, coverage=85% exceeds hard min 80% and other dimensions meet thresholds.

**Effective owner on 12/09:** `team_crm_platform`. The 12/08 incident of `team_customer_data` is RESOLVED while its history remains intact.

Actions:
- Verify whether the 11 physical rows were genuinely late or misclassified due to clock/timezone/pipeline lag math.
- Break down by source partition, event type, batch run, upstream dependencies, and out-of-order/late policies.
- Review SLOs and consumer deadlines without moving cutoffs arbitrarily to inflate timeliness.
- Route CRM-001 to `team_crm_platform` with ACK and SLA, keeping P2 prioritized below financial P1.
- Track subsequent-day trend using the **same rule/policy version**.
- If any 12/08 incident remained open, execute an acknowledged handover to the new team while preserving original owner.

### 19.4. Incident C — Monitoring ERROR, Source Not Necessarily Wrong

Reference lookup timeouts or an unreachable owner registry occur.

- Without reference data, accuracy must show `UNKNOWN/ERROR_EVALUATING`, never default to 0% or 100%.
- Display **MONITORING_ERROR**, last successful cutoff, and affected datasets.
- Technical custodian/on-call recovers infrastructure; owners receive usage-risk notifications.
- When CDEs require evidence, publication **fails closed**.
- After recovery, run backfill evaluation with pinned source/reference/versions.
- Never blame producers with `REFERENCE_NOT_FOUND` when the lookup **failed to execute**.

### 19.5. Incident D — Owner History Gap or Overlap

A misconfigured transfer leaves a snapshot with zero owners or two simultaneous active owners.

- Inspect `dq_owner_history` and verify `[valid_from,valid_to)` intervals.
- Never apply MIN/last-owner to mask metadata conflicts.
- Emit `OWNER_ASSIGNMENT_INVALID` and route to metadata governance.
- Confirm original owner, effective date, deputy, and ticket assignee.
- Approve metadata fixes with an audit trail and re-evaluate owner resolution.
- Never overwrite as-of ownership across old snapshots with the new team name.

### 19.6. Incident E — Stale Latest Snapshot

Suppose the dashboard is opened past the 12/10 evaluation deadline, yet latest remains 12/09. A 12/09 HEALTHY status for orders **does not certify 12/10 as HEALTHY**.

- Display last-known status separately from monitoring freshness status.
- Check job runs, offsets, manifests, and reference readiness.
- Maintain separate alerts for unavailable sources vs. non-running evaluators.
- Never reuse 12/09 counts as 12/10 metrics.
- Recover and persist the new versioned snapshot with cutoff audit; warn consumers against stale numbers.

## 20. SLIs/SLOs for the Monitoring Process and Accountable Operations

### 20.1. Quality Metrics and Monitoring Metrics Are Distinct

| Metric | Grain / Definition | Purpose |
|---|---|---|
| `measured_dataset_coverage` | Datasets with valid snapshots / expected monitored datasets | Dashboard completeness |
| `owner_assignment_coverage` | Snapshots with exactly one owner / eligible snapshots | Prevent orphan incidents |
| `owner_handover_sla_rate` | Handovers acknowledged on time / required handovers | Cross-org accountability |
| `monitoring_success_rate` | Evaluations OK / attempts in window | Evaluator reliability |
| `monitoring_freshness_p95` | P95 (evaluation completed − data cutoff) | Measurement latency |
| `manifest_readiness_rate` | Final manifests available / expected manifests | Evidence completeness |
| `reference_readiness_rate` | Accessible + final reference snapshots / expected | Accuracy evidence |
| `hard_gate_detection_delay` | Alert created − first measurable violation | Detection speed |
| `incident_ack_p95` | ACK time − detected time | Responsiveness |
| `incident_resolution_p95` | Resolved time − detected time | Remediation speed |
| `overdue_open_incident_count` | Unclosed incidents with `due_at < as_of` | SLA-breaching backlog |
| `critical_unowned_incidents` | P1 incidents lacking valid assignee | Ownership failure |
| `duplicate_page_rate` | Deduplicated alert pages / total policy alert pages | Alert noise |
| `false_positive_alert_rate` | Alerts verified non-defective / reviewed alerts | Rule precision |
| `false_negative_findings` | Critical defects escaping to publication | Coverage control |
| `data_correction_restated_rate` | Restated periods / published periods | Reporting stability |
| `DQ_rule_validity_rate` | Eligible PASS rule checks / evaluated eligible checks | Rule-level DQ |
| `source_expected_coverage` | Expected source keys with disposition / manifest expected | Source completeness |

When samples are empty or evaluators ERROR, never report 0% or 100%; display N/A/UNKNOWN/ERROR with sample count. Metrics must carry rule/policy versions, source, cutoff, severity, and owner.

### 20.2. Example Operational Targets

Depending on risk appetite, an organization might set:

- **100% of CDE datasets** have verified owner, deputy, steward, and business approver.
- **0 P1 incidents lacking a valid assignee** past the ACK deadline.
- **100% of financial hard-gate violations** block publication prior to settlement/consumer use.
- **100% of snapshot failures** record monitor run ID and evidence location.
- **100% of critical UNKNOWN/ERROR** retain missing-evidence posture rather than failing open.
- **P95 P1 ACK under 15 minutes** and **P95 recovery** per owner-approved SLAs.
- **99% of monitoring jobs** finish within measurement deadline.
- **100% of owner changes** include effective intervals, handover, and audit history.
- **100% of critical corrections** include source IDs, rule/reference versions, and as-was-known/restatement audit trails.

Numbers are **illustrative SLOs**; calibrate them by agreement and never game KPIs by weakening controls or suppressing tickets.

### 20.3. Do Not Conflate Severity with Volume

One financial reconciliation mismatch on 1 payment outweighs 11 slightly late customer rows on an internal dashboard. Therefore worklists should prioritize:
1. Criticality/CDE and hard-gate impact.
2. Blocked publication and impacted consumers.
3. Severity P1/P2/P3.
4. Overdue/ACK age and SLA.
5. Evidenced affected volume/monetary amount.
6. Detection timestamp and owner/deputy.

Weights and tie-breakers must be **governance-approved**, never hardcoded to a dashboard author's whim.

## 21. Common Mistakes in Dataset- and Owner-Based Dashboards

| Anti-pattern | Consequence | Correct Practice |
|---|---|---|
| Drawing only an `overall quality score` | Masks BLOCKED CDE datasets | Six dimensions + coverage + hard gates per dataset |
| Treating “zero logged errors” as HEALTHY | Halted evaluator stays green | Separate monitoring health and data health |
| Setting UNKNOWN accuracy to 100% | Missing evidence becomes PASS | NULL/UNKNOWN, evidence coverage, hard gate |
| Treating 0 physical rows as 100% validity | Masks zero denominator | N/A/UNKNOWN/blocked per policy |
| Computing completeness as physical/expected | Duplicates yield completeness > 100% | Matched distinct expected keys / expected |
| Averaging six dimensions skipping NULL | False confidence across unmeasured dimensions | Show every dimension and hard gates |
| Averaging dataset rates without weights | Mixes incomparable populations | Define weights, grain, and business scope |
| Reporting reference match without coverage | 39/40 hides 10 unchecked keys | Show 39/40 **and** 40/50 |
| Comparing SLOs using rounded ratios | 94.53% rounds to 95%, flipping decisions | Compare exact NUMERIC values |
| Counting issue rows as bad records | Multi-rule records get double-counted | `COUNT(DISTINCT)` at proper grain |
| Treating incident count as affected records | One incident spans many keys | Track scope and affected counts separately |
| Summing affected counts across incidents | Overlapping key sets double-counted | Set-based reconciliation |
| Using current owner for all history | Rewrites historical accountability | Effective-dated owner join |
| Picking MIN owner on two active owners | Hides metadata conflicts | `OWNER_ASSIGNMENT_INVALID` hard gate |
| Missing deputy when owner is away | Incidents stall | Primary + deputy + escalation |
| Changing owner without handing over incidents | Tickets stay stuck on old team | Handover event + current assignee |
| Joining owners by display name | Renames break joins | Stable `dataset_id` |
| Routing alerts only to dashboard builders | Nobody fixes source/ledger | RACI across source, steward, SRE, business |
| Treating SLO breaches and hard gates alike | Critical financial mismatch becomes AT_RISK | BLOCKED precedence |
| Letting incident status set quality status | RESOLVED ticket fakes HEALTHY source | Independent rule/evidence re-evaluation |
| Setting CLOSED on ACK | Skips correction/approval | Distinct incident lifecycle states |
| Firing a new P1 page every snapshot | Alert storm for persistent root cause | Scoped fingerprinting and dedup |
| Suppressing the whole dataset after one P1 | Misses unrelated severe defects | Rule/partition/source-aware policy |
| Omitting cutoff/timezone | Compares mismatched periods | UTC cutoffs and window contracts |
| Omitting manifest/reference versions | Numbers unreproducible | Immutable evidence IDs |
| Stale green board lacking stale indicators | Consumers trust old numbers as fresh | Last-known vs. monitoring health |
| Treating reference 503 as key absent | Infra error blamed on producer | Separate `ERROR_EVALUATING` |
| Taking truth source from raw itself | Circular accuracy checks | Independent owner-verified evidence |
| Filtering bad rows out of denominators | Artificially inflated quality | Transparent raw/eligible/accepted sets |
| Changing rules without versioning | Trends look like source improved | Policy effective time + diff |
| Exposing raw PII on public dashboards | Sensitive data leak | Aggregates/masking/RBAC/audit |
| Using dynamic IDs as time-series labels | Cardinality explosion | Group metrics by source/rule/owner |
| Tracking daily counts without revisions | Backfills silently rewrite history | As-was-known and restated versions |
| Prioritizing KPIs by incident COUNT | Downplays major single-record CDE bugs | Criticality, due time, amount, consumer impact |
| Showing CDE status without action path | Orphan alerts with no handler | Owner worklist, ACK, due time, runbook |
| Not testing ownership interval overlaps | Wrong owner assigned | Interval checks + `owner_matches=1` |
| SQL JOIN duplicating dataset rows | Inflated counts | Key/grouping/cardinality assertions |
| Ignoring DQ tests on monitoring itself | Broken dashboard raises no alerts | Golden tests and monitoring SLIs |

## 22. Practice Exercises with Solutions

### Exercise A — Choosing the Right Grain

A dataset has 100 records, each failing up to three rules. Can you use `COUNT` on rule failures as the number of failing records?

**Solution:** **No**; one record can emit multiple rule-result rows. Use `COUNT(DISTINCT source_record_id)` within a snapshot scope, or a dedicated record-dispositions table. Rule-result grain differs from record grain.

### Exercise B — Completeness of Orders on 12/09

Orders has expected 100, matched 100, physical 101, distinct 100. What is completeness?

**Solution:** **100/100=100%** because all 100 expected keys arrived. `101/100=101%` is wrong because it substitutes physical deliveries for matched expected keys.

### Exercise C — Uniqueness of Orders on 12/09

Physical 101, distinct business keys 100.

**Solution:** **100/101≈99.01%**, meeting the 99% SLO. There is one extra physical delivery under the identity contract; “meeting SLO” does not mean zero duplicates.

### Exercise D — Timeliness of Orders on 12/09

Timely 99 out of physical 101, SLO 98%.

**Solution:** `99/101≈98.0198%`, **passing** the 98% threshold on exact numbers. Rounded to two decimals, display 98.02%.

### Exercise E — Accuracy and Coverage of Payments

Reference assessed 40, passed 39, expected 50.

**Solution:** Assessed accuracy **39/40=97.5%**, coverage **40/50=80%**. One mismatch has evidence; 10 expected keys remain unassessed and must not be called PASS.

### Exercise F — Why Must Payments Be BLOCKED?

On 12/09 payments has C 98%, U 98%, one ref mismatch, coverage 80%; hard min C 99%, coverage 95%, zero financial duplicates/mismatches.

**Solution:** It breaks **four hard-gate types**: `HARD_COMPLETENESS`, `REFERENCE_COVERAGE`, `FINANCIAL_DUPLICATE_KEY`, `FINANCIAL_REFERENCE_MISMATCH`. Even a single violation forces BLOCKED, so no average can downgrade it to AT_RISK.

### Exercise G — Is High Accuracy Enough?

A dataset matches reference 1/1, while expected=100.

**Solution:** Assessed accuracy 100%, **coverage 1%**. With a hard coverage gate ≥80/95%, mark BLOCKED or HOLD_EVIDENCE; proof is insufficient for whole-source accuracy.

### Exercise H — Timeliness of Customer on 12/09

Customer timely 190, physical 201, SLO 95%.

**Solution:** `190/201≈94.527%`, below the 95% SLO even if integer rounding displays 95. This is **AT_RISK** because all hard gates pass.

### Exercise I — Owners on 12/08 and 12/09

Customer owner history: `team_customer_data` before 12/09; `team_crm_platform` starting 12/09.

**Solution:** Snapshot 12/08 belongs to **`team_customer_data`**; snapshot 12/09 belongs to **`team_crm_platform`**. Half-open `[valid_from,valid_to)` guarantees 12/09 maps exclusively to the new owner.

### Exercise J — Owners 0 or 2

One snapshot matches zero primary owners; another matches two intervals.

**Solution:** Both yield **`OWNER_ASSIGNMENT_INVALID`** and must never become HEALTHY. Route to metadata governance, repair ownership with audit, and never pick arbitrarily between the two.

### Exercise K — Statuses on 12/08

Classify the three 12/08 datasets from the numbers.

**Solution:** Orders **AT_RISK** (multiple SLOs below target), payments **HEALTHY**, customers **BLOCKED** because coverage 40/200=20% is below hard min 80%.

### Exercise L — Statuses on 12/09

Classify the latest three datasets.

**Solution:** Orders **HEALTHY**, payments **BLOCKED**, customers **AT_RISK**. Overview summary has **1 in each state**.

### Exercise M — Comparing Periods Across an Owner Change

Customer moved from BLOCKED to AT_RISK on the day ownership changed. Can you claim the new team “fixed everything”?

**Solution:** **No.** Evidence coverage improved, yet timeliness remains below SLO; we only know snapshot health transitioned. Check correction audits, source evidence, and handover records before attributing root cause.

### Exercise N — Percentage Points

Orders coverage went 95%→100%, payments 100%→80%, customers 20%→85%.

**Solution:** Changes are **+5**, **−20**, and **+65 percentage points** respectively. Never call +65 percentage points a “65% relative increase”.

### Exercise O — Counting Open Incidents

PAY-001/002/003 and CRM-001 are OPEN/ACK; CRM-000 is RESOLVED.

**Solution:** **4 unclosed incidents**, not 5: 3 under finance, 1 under CRM.

### Exercise P — Finance Team Workload

Finance holds PAY-001 OPEN, PAY-002 ACKNOWLEDGED, PAY-003 OPEN, all P1; as_of 04:00 UTC, PAY-001 due 02:00.

**Solution:** **3 unresolved, 3 P1, 2 unacknowledged, 1 overdue**. This measures operational workload, not distinct failing keys.

### Exercise Q — Is “1+10+1=12 Failing Keys” Correct?

PAY-001 mismatch 1, PAY-002 unverified 10, PAY-003 duplicate 1.

**Solution:** **No**, unless proven disjoint; affected key sets may overlap. Use record-level sets/source identities to count distinct impacted keys.

### Exercise R — Old Incident After Handover

CRM-000 from 12/08 is RESOLVED under `team_customer_data`, and the new 12/09 owner is `team_crm_platform`. Should `original_owner` be reassigned?

**Solution:** **No.** Preserve historical `original_owner`; only update `current_assignee` via formal handover/ACK when work remains open. CRM-000 is RESOLVED, so it appears solely in audit records.

### Exercise S — Risk of Pooled Averages

On 12/09 pooled accuracy on assessed keys has numerator `99+39+169` and denominator `100+40+170`. Compute it.

**Solution:** `307/310≈99.03%`. That high figure **does not** override payments' hard gates with 97.5% accuracy and a financial mismatch. Pooling is valid only when populations and goals permit.

### Exercise T — Dataset Status vs. Incident Status

An incident flips to RESOLVED, yet re-evaluation still raises `FINANCIAL_REFERENCE_MISMATCH`. Does the dataset dashboard turn HEALTHY?

**Solution:** **No.** Decisions depend on rules and evidence inside the snapshot, never ticket closure. Investigate the fix and reopen/escalate if needed.

### Exercise U — Is Missing Reference a Source Defect?

Reference API times out; some rows lack evidence.

**Solution:** **`ERROR_EVALUATING/REFERENCE_UNAVAILABLE`**, not `REFERENCE_NOT_FOUND`. Report `NOT_FOUND` only when a query succeeds against a finalized snapshot and the key is genuinely absent.

### Exercise V — Stale Snapshot

On 12/10 no timely snapshot arrives; orders' last known 12/09 snapshot was HEALTHY.

**Solution:** Show **last known HEALTHY as-of 12/09** alongside **MONITORING_STALE** for current availability; never declare 12/10 HEALTHY. Hold publication for CDEs requiring current-period proof.

### Exercise W — Zero Denominator

Expected 50, yet physical 0 and reference assessed 0.

**Solution:** Completeness can report `matched/expected=0%` if the manifest is final and matched=0, whereas validity/consistency/uniqueness/timeliness lack denominators and accuracy is UNKNOWN. Under the sample hard gates, report **BLOCKED** rather than blindly printing 0 or 100 across all six dimensions.

### Exercise X — Owner Worklist vs. Snapshot Ownership

An incident created prior to an ownership transfer is handed off to the new team. Which view displays it?

**Solution:** The snapshot accountability view displays the **original owner**; the worklist displays the **new `current_assignee`**. Both link to the same incident and record the handover event.

### Exercise Y — Downplaying a Financial Duplicate Because Only One Row?

Payments has 49 distinct / 50 physical (uniqueness 98%); a team argues “98% is good enough” even though policy mandates 100% and zero duplicates.

**Solution:** Must remain **BLOCKED** under the critical zero-defect gate. Never lower thresholds or change denominators to go green unless the owner/business approver formally approves a policy change with impact analysis.

### Exercise Z — Customer Data Access Control

A finance dashboard viewer asks to inspect raw customer IDs in `customer_profiles` merely because they have summary access. Allow by default?

**Solution:** **No.** Summary access and raw access have separate permissions requiring RBAC/ABAC, masking, auditing, and valid processing purpose. Owning one dataset grants no automatic right to read raw records of another.

## 23. Golden Test Matrix and Acceptance Checklist

### 23.1. Test Matrix for the Dataset Dashboard

| Test | Condition | Expected |
|---|---|---|
| G01 | Three datasets in catalog | No dataset dropped |
| G02 | 12/08 and 12/09, one snapshot/dataset/day | **6 snapshots** |
| G03 | Orders on 12/08 | **AT_RISK**, owner `team_orders` |
| G04 | Payments on 12/08 | **HEALTHY**, owner `team_finance_ops` |
| G05 | Customer on 12/08 | **BLOCKED**, owner `team_customer_data` |
| G06 | Orders on 12/09 | **HEALTHY**, owner `team_orders` |
| G07 | Payments on 12/09 | **BLOCKED**, owner `team_finance_ops` |
| G08 | Customer on 12/09 | **AT_RISK**, owner `team_crm_platform` |
| G09 | Latest one row per dataset | 3 rows |
| G10 | Latest summary counts | 1 HEALTHY, 1 AT_RISK, 1 BLOCKED |
| G11 | Financial CDE blocked | 1 dataset |
| G12 | Owner change effective 12/09 | Old owner 12/08, new owner 12/09 |
| G13 | Owner matches per snapshot | Exactly 1 |
| G14 | Two overlapping owner intervals | Flag governance failure |
| G15 | Missing owner interval | Flag governance failure |
| G16 | SLO thresholds read from policy table | Never hardcoded in SQL/Java views |
| G17 | Orders 12/09 matched 100 / expected 100 | Completeness **100%** |
| G18 | Orders 12/09 distinct 100 / physical 101 | Uniqueness ≈ **99.01%** |
| G19 | Orders 12/09 timely 99 / physical 101 | Timeliness ≈ **98.02%** |
| G20 | Payments 12/09 matched 49 / expected 50 | Completeness **98%** |
| G21 | Payments 12/09 ref 39/40 | Accuracy **97.50%** |
| G22 | Payments 12/09 assessed 40 / expected 50 | Coverage **80%** |
| G23 | Payments 12/09 physical 50 / distinct 49 | One duplicate delivery |
| G24 | Payments 12/09 assessed 40 / pass 39 | One reference mismatch |
| G25 | Payments 12/09 hard gate vector | **4 flags** |
| G26 | Payments 12/09 SLO vector | **6 violated dimensions** |
| G27 | Customer 12/09 ref coverage 170/200 | **85%**, meets hard min 80% |
| G28 | Customer 12/09 timely 190/201 | ≈**94.53%**, below 95% SLO |
| G29 | Customer 12/09 T rounded to 0 decimals | May display 95%, **still AT_RISK** |
| G30 | Accuracy denominator 0 | UNKNOWN, never 100% |
| G31 | Physical denominator 0 | Do not compute validity/uniqueness as 100% |
| G32 | `matched_expected > expected` | Reject invalid counters |
| G33 | `reference_pass > reference_assessed` | Reject invalid counters |
| G34 | No current measurement past SLO | Explicit MONITORING_STALE |
| G35 | Reference API timeout | ERROR_EVALUATING, not REF_NOT_FOUND |
| G36 | Policy version change | Never join trend without markers |
| G37 | Raw incident rows = 5 | 4 unresolved, 1 RESOLVED |
| G38 | Unresolved finance incidents | 3 P1, 2 OPEN, 1 overdue at cutoff |
| G39 | Unresolved CRM incidents | 1 ACKNOWLEDGED |
| G40 | Latest incident count by dataset | Orders 0, payments 3, customers 1 |
| G41 | Overlapping incident affected counts | Never sum as distinct errors |
| G42 | Handover from old owner | Original owner preserved; assignee audited |
| G43 | Alert deduplication | Same fingerprint avoids infinite repeated pages |
| G44 | Late source correction | Versioned re-evaluation/restatement |
| G45 | CDE with 1 mismatch | BLOCKED regardless of average score |
| G46 | Metadata owner conflict | BLOCKED ahead of SLO scores |
| G47 | Missing reference for steward | HOLD/UNKNOWN, never fail-open |
| G48 | Summary-only user asks for raw PII | Deny/mask/audit |
| G49 | Duplicate rule result rows | Never multiply dataset counts on dashboard |
| G50 | Rerun same snapshot/policy/owner | Reproducible decisions |

This is a **set of acceptance criteria / golden vectors**, not a claim that PostgreSQL, Java, UI dashboards, or simulated failures ran in production infrastructure. When implementing, log actual vs. expected and fail the build on any critical test failure.

### 23.2. Concise SQL Query to Recheck Summary

~~~sql
WITH actual AS (
    SELECT
        COUNT(*) AS total,
        COUNT(*) FILTER (
            WHERE quality_status='HEALTHY'
        ) AS healthy,
        COUNT(*) FILTER (
            WHERE quality_status='AT_RISK'
        ) AS at_risk,
        COUNT(*) FILTER (
            WHERE quality_status='BLOCKED'
        ) AS blocked
    FROM dq_latest_dashboard
)
SELECT *,
       (
         total=3 AND healthy=1
         AND at_risk=1 AND blocked=1
       ) AS golden_pass
FROM actual;
~~~

Expect `golden_pass=TRUE`. Even so, a passing summary where individual datasets show wrong owners is unacceptable; also run **tests G03–G08 for exact status and owner**.

### 23.3. Pre-Release Checklist for Dashboard Users

- [ ] Dataset catalog contains stable IDs, domains, criticality, and sources.
- [ ] Grains are explicit across snapshots, records, rule results, incidents, and publication versions.
- [ ] Evaluation cutoff/timezone, source manifest/ref IDs, and rule versions are persisted durably.
- [ ] Source/manifest/reference snapshots align to the same period without look-ahead leakage.
- [ ] All six dimensions carry scope-matched numerators/denominators.
- [ ] Completeness checks independent expected keys, not physical/physical.
- [ ] Accuracy and reference coverage render side by side.
- [ ] Missing, null, UNKNOWN, ERROR, and NOT_APPLICABLE have explicit policies.
- [ ] Never force ratios to 100% when denominators are 0 or references are absent.
- [ ] Every counter enforces domain constraints and checks.
- [ ] Dataset SLOs carry effective policy versions without silent edits.
- [ ] Critical hard gates block ahead of aggregate scores.
- [ ] Financial zero-defect rules stay separate from average thresholds.
- [ ] UI rounds for display while decisions compare exact NUMERICs.
- [ ] Every snapshot resolves to exactly one effective primary owner and deputy from the registry.
- [ ] No owner overlaps or gaps across evaluated periods.
- [ ] Owner change history preserves original owners and handover events.
- [ ] Current assignee may differ from owner-as-of and is labeled clearly.
- [ ] Data stewards, source owners, SREs, and business approvers have clear RACI and permissions.
- [ ] Dashboard status exposes primary reason plus all hard-gate and SLO violations.
- [ ] Period-over-period comparisons share consistent rule/policy versions.
- [ ] Dashboard never carries yesterday's counts into today when monitoring is stale.
- [ ] Exposes last-successful cutoff and monitoring-evaluator status.
- [ ] Incident ledger tracks severity, ACK, due time, current assignee, evidence, and closure.
- [ ] Controlled alert fingerprinting/deduplication, escalation, and suppression policies exist.
- [ ] One multi-rule issue does not inflate record/incident counts.
- [ ] One multi-record incident does not inflate incident counts.
- [ ] Only business-approved outputs reach publication state APPROVED.
- [ ] Corrections keep immutable raw data, rule/owner/evidence versions, and restatements.
- [ ] APIs return numerators/denominators, cutoffs, and explanations—not just colors.
- [ ] All color statuses include text labels and accessibility support.
- [ ] Raw/PII drill-downs enforce RBAC/ABAC, masking, retention, and audits.
- [ ] Tests cover owner history, gate precedence, nullable ratios, rounding, staleness, and incident routing.
- [ ] Reconciled against all **6 golden snapshots** and **1/1/1 latest statuses**.
- [ ] SLIs/SLOs exist for the monitoring system itself and incident handling quality.
- [ ] Monitoring covers all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, timeliness**.

## 24. Summary and Key Principles

1. **Dashboard design must start from dataset grain, evaluation cutoff, and effective owner**, not color palettes or a single quality score.
2. **Every ratio requires numerator, denominator, population, and evidence version.** Key completeness cannot rely on physical row counts; accuracy over assessed keys must accompany expected-key coverage.
3. **HEALTHY/AT_RISK/BLOCKED are policy decisions**, never averages across six dimensions. Critical financial mismatches, ownership conflicts, or failed evidence gates must block publication per contract.
4. **Snapshot owner-as-of and current incident assignee are distinct concepts.** Store owner effective intervals, deputies, RACI, and handovers rather than rewriting historical accountability.
5. **Interfaces must guide from status to action:** dataset → rule → affected records/source evidence → incident → owner → correction → approval/restatement.
6. **Dashboards need monitoring too:** evaluator health, snapshot freshness, reference/manifest readiness, golden tests, and rounding precision.
7. The **3 datasets × 2 days** example yields latest statuses **orders_core HEALTHY**, **payments_settlement BLOCKED**, **customer_profiles AT_RISK**, with **4 unclosed incidents** in the ledger. All figures are synthetic and reproducible via SQL/Java.
8. A trustworthy **DATA_QUALITY** system preserves explainability, traceability, and accountability across all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—while gating data usage on risk and evidence.

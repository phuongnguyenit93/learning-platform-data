# Issue Backlog Tracking and Impact-Based Prioritization

> **Chapter:** Quality Governance  
> **Module:** DATA_QUALITY  
> **Objective:** Establish a data quality backlog with accountable owners, evidence, impact scope, and deadlines; distinguish defective data, unassessable data, and valid exceptions; prioritize transparently by impact, urgency, reach, recurrence, and mandatory blocking conditions; implement tracking/reconciliation models in PostgreSQL and Java 17; govern aging issues, cross-team dependencies, reopenings, and verified remediation across both sources and consumers.

## 1. Why is a data quality backlog more than just a list of errors?

Suppose a sales system detects on the same morning:

- **Payment report total discrepancy** against verified source documents.
- A **missing orders partition**, even though the job processing other partitions reported success.
- Unsealed customer reference data, causing referential checks to return **insufficient data**.
- A transaction event was **replayed**, and a non-idempotent consumer double-counted revenue.
- Several status codes in a low-usage dataset fall outside the allowed domain.
- A mandatory rule **timed out**, leaving no result to assert whether the data is PASS or FAIL.
- An old formatting defect is already blocked at staging, but has not been fixed at the source.

If work is ordered by **error row count**, the status-code issue may rank first because it affects many rows, while an incorrect payment total or a pipeline losing check capability is actively affecting business decisions. If ordered by **ticket creation date**, an aging issue whose impact has dropped can crowd out a new incident requiring immediate containment. If only `COUNT(FAIL)` is used, a timed-out check suite can accidentally appear as "zero errors."

A data quality backlog is **a set of obligations to remediate, investigate, mitigate risk, and verify**, tied to a data scope and a quality commitment. Every item should answer:

1. **What is failing or cannot yet be determined?** State the issue kind and DQ dimension.
2. **Who, where, for how long, and how severely is affected?** Use expected source scope, data products, consumer checkpoints, and evidenced business impact.
3. **What is known with certainty?** Separate confirmed FAIL from U, N/A, missing rule results, and insufficient truth.
4. **Who owns the next action?** Producer, reference owner, data steward, pipeline, consumer, or business owner.
5. **When must each action happen?** Deadlines for containment, confirmation, source fix, revalidation, and downstream recovery may differ.
6. **What conditions allow closure?** Not merely marking a ticket "Done"; versioned evidence and verification of remaining impact are required.

### 1.1. Desired governance outcomes

A well-structured backlog helps on-call responders and data owners distinguish:

| Situation | Appropriate decision |
| --- | --- |
| Payment amounts proven wrong and consumed downstream | Urgent containment/routing, preserve evidence, investigate, and fix. |
| Batch missing a partition before source is sealed | Investigate readiness first; conclude truly missing only after verified cutoff. |
| Reference incomplete, rule returns U | Prioritize reference recovery and recheck; do not assign fake row FAILs. |
| DQ evaluator produces no decision | Handle as a **measurement** issue, protect the publish gate, and continue investigating data. |
| Low-impact code error already quarantined with no upcoming commitment breach | Schedule within capacity and a reasonable deadline; continue tracking in the backlog. |
| Defect mitigated downstream but still present at the source | Status **MITIGATED**; do not mark as verified resolved. |

All examples in this lesson use **synthetic** `DATA_QUALITY` data. The illustrative scoring and priority scale is a **policy designed by the governance team**, not a universal formula or regulatory requirement.

### 1.2. Closed-loop tracking framework

```mermaid
flowchart TD
    A["Expected source manifests + rule catalog"] --> B["Observed source / DQ results"]
    B --> C["Normalize and deduplicate issues"]
    C --> D["Evidence + impact assessment"]
    D --> E{"Hard gate / urgent risk?"}
    E -->|Yes| F["Immediate containment + escalation"]
    E -->|No| G["Policy score + triage"]
    F --> H["Owner + remediation actions"]
    G --> H
    H --> I["Source fix / reference readiness / evaluator fix"]
    I --> J["Revalidation with pinned snapshots"]
    J --> K{"Verified scope and consumers recovered?"}
    K -->|No / not enough proof| D
    K -->|Yes| L["Verified resolution / approved closure"]
    L --> M["Monitor recurrence + metric revisions"]
    M -->|Recurrence| C
```

Key point: the backlog tracks the **expected set of issues to be managed**, and must never be built solely from observed FAIL rule results. A source that stops sending data or an evaluator that fails to run can vanish completely from result tables without an independent inventory.

## 2. Defining the right governance unit to avoid miscounting

### 2.1. Observation, rule result, issue, incident, and work item

| Entity | Grain | Example |
| --- | --- | --- |
| **Observation / signal** | One instance where a detector observes a symptom. | Alert `orders partition p03 missing` at 09:10. |
| **DQ rule instance** | One rule/scope/version with P/F/U/N/A or missing result. | `CUSTOMER_EXISTS v3` on E03. |
| **Issue / backlog item** | Obligation to resolve a problem with owner, scope, risk, and closure condition. | "Fix missing partition SALES_A/W09" or "Fix mandatory evaluator timeout." |
| **Incident** | An episode with impact requiring severity-based response. | Incident where no valid payment report is ready before deadline. |
| **Remediation action** | Work with verifiable outcome, dependencies, and owner. | "Fix source," "enable idempotent consumer," "rebuild mart." |
| **Root cause** | Evidenced mechanism explaining defects, potentially spanning multiple issues. | Broken mapping or non-idempotent transaction/outbox. |
| **Consumer exposure** | Consumer receiving a defective data version within an affected scope. | Finance mart already applied bad generation G12. |

**One issue is not one defective record.** Hundreds of thousands of bad records caused by a single mapper may be one source-fix issue linked to many affected rule instances. Conversely, one financial incident may require multiple independent issues: fixing the producer, restoring the evaluator, fixing the consumer, and hardening the gate.

### 2.2. Identity key and grouping policy

A preliminary correlation key can be:

```text
environment + tenant_scope + source_system +
failure_family + affected_window_group +
suspected_root_cause_fingerprint
```

Do not group solely by identical `rule_id`: two sources across two tenants may have distinct root causes. Do not open a new issue on every worker retry of the same check if cause and scope have not changed. Issues may be **merged/split** after new RCA arrives, provided link history across old/new issue IDs, evidence, and metric revisions is preserved.

### 2.3. Difference between duplicate delivery and business defect

An at-least-once broker may deliver E03 twice. Raw storage has two `delivery_id`s for one logical event. If the consumer is idempotent, there is no duplicate business effect; an "increased duplicate delivery count" is an operational signal and **does not necessarily require opening a data-defect issue**. If the mart applies both into two transactions, open a uniqueness/consistency/accuracy issue under the same source revision.

The right grain is typically `(tenant_id,source_system,event_id)` for current logical events; versioned/CDC data may also require `source_revision,effective_time`. Never run `COUNT(DISTINCT event_id)` across tenants and misreport duplicate data.

### 2.4. Pending and unassessed issues must not disappear

An issue in `WAITING_EVIDENCE` remains in the backlog until proof, an owner, and a next-review time are established. A rule producing no result must be detected via **expected rule inventory LEFT JOIN actual results**. Missing sources require expected source windows/manifests from an independent scheduler or producer. This prevents a "0 FAIL" dashboard when both sources and checks have stopped running.

## 3. Classifying issues using quality dimensions and states

### 3.1. Six core dimensions of DATA_QUALITY

| Dimension | Issue example | Meaningful measurement |
| --- | --- | --- |
| **Completeness** | Missing expected source partition; missing billing customer. | Expected keys/field applicability, verified missing count. |
| **Validity** | Status code outside valid code set. | Invalid count on pinned scope/rule version. |
| **Accuracy** | Amount differs from independent source document. | Discrepancy and confirmed truth-review coverage. |
| **Consistency** | Finance mart uses stale correction version. | Cross-system mismatch on same grain/as-of. |
| **Uniqueness** | Replay produces two effects for one logical event. | Duplicate business effect, not just raw delivery count. |
| **Timeliness** | Batch/CDC/consumer arrives past deadline. | Lag against expected window, event time, business SLA. |

One issue can impact multiple dimensions. For example, a missing partition causes completeness FAIL, timeliness breach, and a report with missing monetary totals. Do not sum per-dimension violations into "issue count" or "bad record count" when the same source logical keys appear across multiple checks.

### 3.2. P/F/U/N/A are outcomes; MISSING/STALE are measurement issues

| Status | Meaning | Impact on backlog |
| --- | --- | --- |
| `PASS` | Rule ran on the right scope with sufficient trusted evidence and passed. | No separate defect issue needed. |
| `FAIL` | Rule applies and violation is verified. | Create/link issue by root/scope; quantify impact. |
| `INSUFFICIENT_DATA` (U) | Missing reference/truth/manifest to conclude. | Create investigation/readiness item if affecting SLA; set deadline and recheck. |
| Verified `NOT_APPLICABLE` (N/A) | Rule does not apply to subtype, with proof. | Exclude from applicable denominator; still monitor NA spikes. |
| `MISSING_RESULT` | A decision was expected, but worker produced or stored none. | Measurement issue; do not assign fake PASS/FAIL to data. |
| `STALE_RESULT` | Result belongs to the wrong payload/rule/reference version. | Evidence/provenance issue; re-evaluate on the right snapshot. |

**Measurability** and **actual data quality** are two separate axes. When a mandatory rule fails to run, the system can open a high-priority issue to restore control and hold the publish gate, even though it is **not yet known** whether the underlying records are defective.

### 3.3. Evidence certainty differs from issue workflow state

An issue can be `IN_PROGRESS` for reference recovery while customer data evidence remains `PARTIAL`. Separate:

```text
issue_workflow_state = IN_PROGRESS
issue_kind = REFERENCE_READINESS
evidence_state = PARTIAL
quality_outcome = INSUFFICIENT_DATA
impact_scope_confidence = ESTIMATED
```

Never change `evidence_state` to `VERIFIED` simply because someone clicks "accept ticket" or marks the issue `CLOSED`. Evidence requires source snapshots, rule/reference versions, truth/manifest proofs, and approval authority.

### 3.4. Valid business exceptions must be scoped and time-bounded

For instance, a source sending no orders on a holiday with a verified zero-volume manifest **may** be expected behavior, not a missing source. A status code `CANCELLED` that is valid under the business taxonomy should not be flagged FAIL merely because a rule list is outdated. A waiver/exception requires:

- Specific rule/contract and population.
- Business owner approval, justification, and evidence.
- Effective start/end timestamps and review deadline.
- Scope limits: which tenant/source/window/subtype.
- Verification that the exemption does not mask new mandatory errors.

Never use N/A or waivers as a shortcut to shrink the backlog without addressing the root cause.

## 4. Quantifying impact before assigning priority

### 4.1. Four layers of impact

1. **Confirmed business impact:** truth-reconciled amount discrepancy, erroneous published report, consumer that already applied a bad version, or breached SLA deadline.
2. **Confirmed data quality defect:** source/rule has a verified FAIL under the right contract, possibly not yet reaching users.
3. **Potential exposure:** lineage shows a path to consumers or a source/window is at risk, without proof yet that affected rows were consumed.
4. **Unknown/unassessable:** source did not arrive, reference is not ready, rule result is absent, evidence expired, or coverage is insufficient.

The fourth layer **does not mean zero impact**. A sound backlog tracks unknown scope and active verification tasks. When impact is unclear but a financial deadline is imminent, *triage/containment* priority can be very high even before declaring a confirmed DQ FAIL.

### 4.2. Metrics must preserve denominators

```text
source_arrival = 920 / 1000 expected logical events
parsed_from_arrived = 910 / 920
rule_decided = 850 / 900 applicable expected checks
confirmed_bad = 12 on 850 decided checks
unassessable = 50 applicable checks not decided
```

Never report "only 12 errors out of 850 so everything is fine" while ignoring **80 unarrived sources**, **10 parse failures**, **50 undecided checks**, impacted cohorts, and deadlines. Every ratio requires `source/tenant/window/grain, numerator, denominator, evidence_version, cutoff`.

### 4.3. Counting affected records without double-counting

One logical order E03 appears in raw, curated, finance mart, and dashboard. If one issue affects E03 across four products, do not add `1+1+1+1=4` and report "4 defective orders." You can report:

- **1 affected logical order**.
- **4 potentially/confirmed affected data-product instances** depending on consumer proof.
- **N consumers exposed** by applied generation/keys.
- **Affected financial amount** under one consistent currency/rounding policy.

When multiple sources share `order_id`, composite identity is required to avoid merging distinct tenants or valid business events.

### 4.4. Impact is not just volume

| Measure | When useful | Limitation |
| --- | --- | --- |
| Affected logical records | Assess volume of data needing repair. | One critical payment record can outweigh millions of logs. |
| Value discrepancy | Financial error with truth and unit. | Never add VND and USD; positive/negative offsets can cancel out. |
| Required consumers exposed | Downstream scope that actually applied bad data. | Reachable lineage does not prove consumption. |
| SLA breach duration | Overdue time past business deadline. | Backfill completion does not erase a historical breach. |
| Data product criticality | Billing, reconciliation, and risk management are critical. | Must be defined by the business owner, not guessed from table names. |
| Evidence completeness | Whether verification basis is sufficient. | Missing proof increases need for investigation; it does not prove FAIL. |
| Remediation complexity | Interdependent source, reference, consumer, and replay steps. | "Hard to fix" must never be used to downgrade risk. |

### 4.5. Business impact and confidence are distinct attributes

Suppose an unsealed-reference issue potentially affects 5,000 orders. That is an **estimated at-risk population**, not "5,000 confirmed defective orders." Store:

```text
confirmed_affected_count = null / not yet measured
potential_at_risk_count = 5000
impact_confidence = PARTIAL
reference_readiness = NOT_SEALED
next_recheck_after = ...
```

Once the reference seals and rules rerun, P/F/U outcomes may shift. A new backlog snapshot must store a revision; do not retroactively alter historical "confirmed" counts without an audit trail.

### 4.6. Mitigated scope still requires follow-through

An invalid-code defect has been quarantined so `published_bad_count=0`, while the producer continues sending invalid values to the source. The backlog item can move to `MITIGATED`, reducing current exposure, but the **source defect still exists**, quarantine may cause missing business data, and reprocessing debt accumulates. Closure still requires a root fix or an approved waiver documenting residual risk.

## 5. Severity, urgency, priority, and SLA are not the same thing

### 5.1. Operational definitions

- **Severity:** current/verified magnitude of impact on business, users, compliance, or integrity. Does not change merely because remediation has been delayed.
- **Urgency:** time remaining before deadline, propagation speed, publish window, or when business needs the result.
- **Priority:** **current** resource allocation order based on severity/impact, urgency, exposure, evidence, hard gates, and dependencies.
- **SLA/SLO:** commitment/target defined over specific scope, start/end events, and policy version.
- **OLA:** responsibilities across dependent teams such as producer, reference, DQ evaluator, and consumer.

A low-severity issue that is long overdue needs escalation, not automatic promotion to the highest severity if business impact is unchanged. Conversely, a high-impact issue may require **P0 containment** even if newly detected and not yet overdue.

### 5.2. Mandatory blocking rules (hard gates)

A policy may mandate **P0** for a verified payment discrepancy affecting published data without containment, or a proven violation of a mandatory security/privacy condition. **Never use a composite score to downgrade hard-gate cases.**

For a **mandatory check outage producing no decision** close to deadline, route as **P1_MEASUREMENT**: immediately restore measurement and block publication per policy, while **not calling it a confirmed data FAIL**. For PARTIAL evidence with high impact and urgency, route as **P1_TRIAGE**: investigate and contain risk before finalizing data severity.

### 5.3. Milestone deadlines

| Milestone | Start / end | Typical owner |
| --- | --- | --- |
| Time to acknowledge | Detected -> human ACK. | On-call. |
| Time to confirm impact | Detected -> evidence-confirmed issue. | Steward/source/truth owner. |
| Time to contain | Confirmed -> mitigation; or detected -> precautionary hold per policy. | Platform/on-call. |
| Time to source fix | Confirmed -> corrected source revision. | Producer/transform owner. |
| Time to verified resolution | Confirmed -> revalidation with proof across affected scope. | DQ owner. |
| Time to consumer recovery | Onset/confirmed -> required consumers applied correctly. | Downstream owners. |
| Time to prevention | RCA approved -> regression guard deployed. | Root-cause code owner. |

Do not overload a vague `due_at` date when it only means a **triage** deadline while a dashboard interprets it as a **source fix** deadline. This lesson uses `response_due_at` as the **next-action** deadline and explains how to expand into per-action deadlines.

## 6. Designing an impact scoring scale and prioritization policy

### 6.1. Scoring is a queuing tool, not a statistical probability

An example policy uses four variables from 0 to 4:

| Variable | Weight | Meaning of 0 | Meaning of 4 |
| --- | ---: | --- | --- |
| `I — business_impact_band` | 5 | No significant impact found in verified scope. | Critical product with material financial/business consequences. |
| `R — reach_band` | 3 | Very narrow or no consumer exposure. | Multiple data products/required consumers or broad scope. |
| `U — urgency_band` | 2 | No near-term deadline per policy. | Near/past deadline or rapidly propagating. |
| `Q — recurrence_band` | 1 | Not seen recurring in evidence. | Frequent repeating mechanism or previous fix failed to hold. |

\[
\mathrm{score}=5I+3R+2U+Q
\]

With `I,R,U,Q ∈ {0,1,2,3,4}`, scores range from **0 to 44**. This linear combination only creates a **priority ordering heuristic**. It does not represent monetary loss, incident probability, or justification to sum arbitrary evaluation sources. Every band needs a business-owner-approved, versioned rubric.

### 6.2. Example impact rubric (I)

| Band | Illustrative description |
| ---: | --- |
| 0 | No actual impact detected in verified scope; investigation may still be needed if evidence is missing. |
| 1 | Experimental or low-criticality dataset; defect contained and no near business deadline. |
| 2 | Internal function with workaround and limited impact. |
| 3 | Important data product; report trust or decision-making significantly degraded. |
| 4 | Payment/reconciliation integrity or essential product severely impacted. |

Never infer `I=4` solely from a column name like `amount`; rely on a **business-criticality catalog, confirmed impact, consumer usage, and risk-acceptance policy**. An under-evidenced finding may use a *conservative estimated impact for triage decisions*, provided `evidence_state=PARTIAL` is recorded.

### 6.3. Reach and evidence may not share the same confidence

`R` captures exposure/propagation scope on an approved rubric. When verified consumers have applied a bad generation, record `reach_basis=VERIFIED`; when lineage only indicates a possible path, record `reach_basis=ESTIMATED`. An `R=3` based on estimation **must not be displayed as 3 confirmed affected consumers**. Scoring can guide precautionary action while the dashboard keeps confirmed/potential/unknown counts separate.

### 6.4. Prioritization rules with override order

Evaluate in this order:

1. **P0 — Verified hard gate:** verified critical condition requiring immediate impact containment, backed by matching source/consumer proof.
2. **P1_MEASUREMENT:** mandatory check down / missing result near deadline or affecting publish; prioritize restoring evaluation capability rather than calling data FAIL.
3. **P1_TRIAGE:** PARTIAL evidence with impact ≥ 3 and urgency ≥ 3; prioritize verification and conditional containment.
4. **P1:** score ≥ 36.
5. **P2:** score from 24 to 35.
6. **P3:** score below 24.

These rules are an **example policy**. In real deployments, thresholds must be tested against historical incidents and business truth—never treated as an "industry standard." A `P1_TRIAGE` issue can be downgraded or reclassified once evidence confirms no impact, without erasing alerts or holds that occurred.

### 6.5. Seven illustrative issues with verifiable scores

| ID / issue | I | R | U | Q | Score | Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ISS-101 — Verified payment total discrepancy, uncontained | 4 | 4 | 4 | 2 | 42 | **P0** — verified hard gate. |
| ISS-102 — Missing orders partition past verified cutoff | 4 | 3 | 4 | 1 | 38 | **P1**. |
| ISS-103 — Customer reference unsealed, estimated scope | 3 | 2 | 3 | 2 | 29 | **P1_TRIAGE** — PARTIAL evidence. |
| ISS-104 — Mart applied duplicate logical effect after replay | 3 | 2 | 2 | 3 | 28 | **P2**. |
| ISS-105 — Invalid status codes in low-criticality cohort | 1 | 1 | 1 | 1 | 11 | **P3**. |
| ISS-106 — Mandatory rule timed out, no trusted decisions | 3 | 3 | 4 | 2 | 34 | **P1_MEASUREMENT**. |
| ISS-107 — Legacy format defect quarantined, source unfixed | 1 | 1 | 0 | 3 | 11 | **P3**, but requires aging review. |

Arithmetic check:

```text
ISS-101: 5*4 + 3*4 + 2*4 + 2 = 42
ISS-102: 5*4 + 3*3 + 2*4 + 1 = 38
ISS-103: 5*3 + 3*2 + 2*3 + 2 = 29
ISS-104: 5*3 + 3*2 + 2*2 + 3 = 28
ISS-105: 5*1 + 3*1 + 2*1 + 1 = 11
ISS-106: 5*3 + 3*3 + 2*4 + 2 = 34
ISS-107: 5*1 + 3*1 + 2*0 + 3 = 11
```

**ISS-103:** score 29 uses **estimated** reach, so work focuses on investigation/mitigation rather than claiming customers are actually defective. **ISS-106:** `P1_MEASUREMENT` prioritizes restoring control; do not assume the mandatory rule will FAIL once rerun. **ISS-107:** high age is not hidden by a low impact score; a dedicated aging alert is needed.

### 6.6. Impact score alone does not assign execution staff

A P0 issue needs someone to block publication immediately, whereas the source fix may depend on the producer. A `P1_MEASUREMENT` needs the evaluator/on-call team, while a `P1_TRIAGE` needs the reference owner to supply a snapshot. The backlog must separate:

```text
priority = risk-based order
next_action = concrete executable step
next_action_owner = responsible team/person
response_due_at = deadline for that next step
blocked_by = dependency or missing proof
closure_condition = verified source + affected consumers
```

Never downgrade a dangerous issue because fixing it is hard; keep P0/P1 and split mitigation, remediation, and long-term prevention into work items with distinct owners.

### 6.7. Scoring must resist gaming

An issue could be scored `I=1` if the ticket creator does not know finance consumers already use the dataset. Do not allow one person to pick scores without evidence or review; cross-check against the business-criticality catalog, impacted product manifest, and historical overrides. Every band or threshold change must record `reason, approver, old/new value, scoring_policy_version, effective_at`.

## 7. Issue lifecycle and work ownership

### 7.1. Proposed workflow states

| State | Meaning | Allowed transitions |
| --- | --- | --- |
| `NEW` | Signals/observations grouped into a preliminary issue. | TRIAGED, WAITING_EVIDENCE, FALSE_ALARM_DISMISSED. |
| `TRIAGED` | Preliminary scope, owner/priority, and next step assigned. | IN_PROGRESS, WAITING_EVIDENCE. |
| `WAITING_EVIDENCE` | Missing manifest/reference/truth/consumer receipt. | TRIAGED, IN_PROGRESS when proof arrives. |
| `IN_PROGRESS` | Containment, source fix, or evaluator recovery underway. | MITIGATED, VERIFYING, WAITING_EVIDENCE. |
| `MITIGATED` | Exposure reduced; source or history may still be defective. | IN_PROGRESS, VERIFYING. |
| `VERIFYING` | Candidate fix exists; full expected scope under verification. | VERIFIED_RESOLVED or back to IN_PROGRESS. |
| `VERIFIED_RESOLVED` | DQ/measurement and required consumer recovery verified per closure policy. | CLOSED or REOPENED. |
| `RISK_ACCEPTED` | Business owner accepts time-bounded residual risk with controls. | Re-review, reopen, or close per governance. |
| `CLOSED` | Record approved; RCA/metrics stored historically. | REOPENED on recurrence. |
| `REOPENED` | Defect recurred or fix failed to hold. | TRIAGED/IN_PROGRESS with new episode. |

`FALSE_ALARM_DISMISSED` applies to alerts/issues verified to be false positives, with evidence and reviewer sign-off. Never report a false alarm as a "DQ issue resolved in 0 minutes." If the source remains defective under a waiver, use **RISK_ACCEPTED** and retain the original FAIL outcome—never flip it to PASS.

### 7.2. Blocking flags should not be forced into sequential states

An `IN_PROGRESS` issue may be **blocked** waiting on an unready reference while the producer can still repair another part independently. Store `blocker_reason, blocker_owner, next_check_at, blocked_since` separately. Never let transitions to `WAITING_EVIDENCE` on every retry reset `first_detected_at` or SLA clocks.

### 7.3. Append-only state history

```text
ISS-102 09:00 NEW
ISS-102 09:08 TRIAGED (source manifest verified)
ISS-102 09:15 IN_PROGRESS (producer replay)
ISS-102 09:30 MITIGATED (publish blocked)
ISS-102 10:20 VERIFYING (partition arrived)
ISS-102 10:28 VERIFIED_RESOLVED (key set/rechecks/consumers)
ISS-102 11:05 CLOSED (RCA and approval)
```

This is an **alternative illustrative timeline** showing lifecycle progression—not the `12:00` backlog fixture used in the SQL sections (where ISS-102 is still `TRIAGED`). Real updates must append a new transition with actor/evidence/version; never overwrite prior states and erase wait/fix durations.

### 7.4. One issue with multiple dependent actions

```mermaid
flowchart LR
    I["ISS-101 payment mismatch"] --> A["Contain: hold affected publication"]
    I --> B["Producer correction"]
    I --> C["DQ rule and gate hardening"]
    B --> D["Reprocess affected windows"]
    C --> D
    D --> E["Source / mart reconciliation"]
    E --> F["Consumer applied-version proof"]
    F --> G["Verified resolve + RCA"]
```

Once containment completes, the issue may still be `MITIGATED`, not resolved. Do not spawn fake micro-issues to make the primary issue look lighter; track task/action IDs beneath the issue with explicit dependencies and owners.

### 7.5. Accountable owner and per-action owners

| Role | Rights and responsibilities |
| --- | --- |
| Issue accountable owner | Ensures execution, deadlines, evidence, follow-up, and closure; does not necessarily write the fix personally. |
| Data producer owner | Source semantic contract, source repair, and manifests. |
| DQ steward/rule owner | Business applicability, quality rules, thresholds, waivers, and decision evidence. |
| Platform/evaluator owner | Pipelines, worker timeouts, source/retry monitoring, and re-evaluation. |
| Reference owner | Snapshots, CDC completeness, valid time, and U rechecks. |
| Consumer owner | Applied versions, materialized aggregates, replay, and reconciliation. |
| Business risk approver | Hard-gate overrides, risk acceptance, and policy exceptions within delegated authority. |

A backlog item lacking an owner or assigned to a departed owner must be **escalated**, never dropped from reports under "waiting for assignment."

### 7.6. Managing reopenings and merges/splits

After verified resolution, the same root cause may reappear in another source window. Per policy, the issue may become `REOPENED` or spawn a linked `recurrence_of` issue. Store `first_detected_at, last_reopened_at, reopening_reason, evidence_ref`, ensuring recurrence metrics cannot be cosmetically hidden by changing IDs.

When two issues merge, preserve old IDs as audited aliases; when one splits into two root causes, partition the impacted scope so neither issue counts nor affected records are double-counted.

## 8. Managing backlog age, deadlines, and work-in-progress

### 8.1. Issue age is not active engineering time

At cutoff `2026-12-10 12:00:00+07`:

\[
\mathrm{issue\_age}=t_{\mathrm{cutoff}}-t_{\mathrm{first\_detected}}
\]

**ISS-101** created at 08:50 -> 3 hours 10 minutes; **ISS-107** created on 2026-11-01 09:00 -> 39 days 3 hours. Age exposes quality debt, but does not measure actual engineering effort spent. Track `work_started_at, active_work_duration, blocked_duration, time_waiting_reference` separately when analyzing throughput or dependencies.

### 8.2. Response deadline differs from verified resolution deadline

In the fixture, `response_due_at` is the deadline for the **proactive next action** per policy. For example, ISS-101 requires triage/containment by 10:30. That does not mean all source and consumer repairs finish by 10:30. Production systems should store per-`action_type` deadlines:

```text
ack_due_at
confirmation_due_at
containment_due_at
source_fix_due_at
verification_due_at
consumer_recovery_due_at
waiver_review_due_at
```

If only one generic due date exists, dashboards may report "data fix SLA breached" when only an ACK deadline elapsed. Record `deadline_policy_version` alongside start/end events for each SLI.

### 8.3. Aging buckets and escalation

An illustrative policy:

| Unresolved age | Tracking approach |
| --- | --- |
| Under 24 hours | New; follow standard SLA/priority. |
| 1–7 days | Require owner progress and target date update. |
| 7–30 days | Review in backlog planning; identify blockers/root cause. |
| Over 30 days | Escalate to governance review / waiver expiry or scope split. |

Do not auto-promote every item over 30 days old to P0. An aging P3 needs **transparent review and decision**, whereas a new P0 demands immediate action. Likewise, never reset age when reassigning owners, adjusting priority, or moving from `WAITING` to `IN_PROGRESS`.

### 8.4. "No new issues" alert differs from zero backlog

If ingestion, evaluators, or issue collectors stall, the issue table will stop receiving new tickets. Never display "0 new issues" as healthy when expected source windows or metrics pipelines are stale. Track `last_successful_detection_at, expected_check_inventory_count, metric_ingest_lag` and independent heartbeats.

### 8.5. WIP and capacity limits

A team with 30 issues simultaneously `IN_PROGRESS` and none reaching `VERIFYING` is likely thrashing. Monitor:

- `ready_count`, `in_progress_count`, `blocked_count`, `verifying_count` per owner.
- `lead_time` from detected to verified resolution; `cycle_time` from work start to verified.
- `age_of_oldest_open_issue`, overdue counts, and unowned counts.
- Weekly verified-resolved throughput **paired with reopen/false-closure rate**.
- Metric trustworthiness: unknown impact, missing measurements, and evidence availability.

Teams may set WIP limits, but **must never delay P0/hard gates** simply because queues are full; maintain dedicated escalation and on-call paths.

### 8.6. Limitations of burn-down charts

Backlog counts drop when issues close, merge, accept risk, or **detectors stop running**. A downward line alone does not prove quality improved. Display concurrently: **newly detected, newly verified, reopened, merged, waived, outstanding confirmed impact, source defects, and measurement coverage**. When issue-grouping policy changes, version it and restate historical trends before comparing.

## 9. PostgreSQL: schema for issue governance, impact, and priority decisions

The SQL below uses **PostgreSQL** and synthetic data. It is a training schema, not a production-audited migration. Never run illustrative inserts against a live business database. Separate current issues, impact scope, observations, actions, stage events, and priority snapshots instead of overloading a single `status` column as the whole truth.

### 9.1. Issue registry and versioned scoring bands

```sql
CREATE SCHEMA IF NOT EXISTS dq_governance;

CREATE TABLE dq_governance.issues (
    issue_id text PRIMARY KEY,
    issue_kind text NOT NULL CHECK (
        issue_kind IN (
            'CONFIRMED_DATA_DEFECT',
            'REFERENCE_READINESS',
            'MEASUREMENT_GAP'
        )
    ),
    primary_dimension text NOT NULL CHECK (
        primary_dimension IN (
            'COMPLETENESS','VALIDITY','ACCURACY',
            'CONSISTENCY','UNIQUENESS','TIMELINESS',
            'MEASUREMENT'
        )
    ),
    tenant_scope text NOT NULL,
    source_system text NOT NULL,
    data_product text NOT NULL,
    severity text NOT NULL CHECK (
        severity IN ('S1','S2','S3','S4')
    ),
    work_state text NOT NULL CHECK (
        work_state IN (
            'NEW','TRIAGED','WAITING_EVIDENCE',
            'IN_PROGRESS','MITIGATED','VERIFYING',
            'VERIFIED_RESOLVED','RISK_ACCEPTED',
            'CLOSED','REOPENED'
        )
    ),
    evidence_state text NOT NULL CHECK (
        evidence_state IN (
            'VERIFIED','PARTIAL','UNVERIFIED'
        )
    ),
    reach_basis text NOT NULL CHECK (
        reach_basis IN ('VERIFIED','ESTIMATED')
    ),
    impact_band smallint NOT NULL
        CHECK (impact_band BETWEEN 0 AND 4),
    reach_band smallint NOT NULL
        CHECK (reach_band BETWEEN 0 AND 4),
    urgency_band smallint NOT NULL
        CHECK (urgency_band BETWEEN 0 AND 4),
    recurrence_band smallint NOT NULL
        CHECK (recurrence_band BETWEEN 0 AND 4),
    verified_hard_gate boolean NOT NULL DEFAULT false,
    critical_measurement_gap boolean NOT NULL DEFAULT false,
    accountable_team text,
    first_detected_at timestamptz NOT NULL,
    response_due_at timestamptz NOT NULL,
    scoring_policy_version text NOT NULL,
    grouping_policy_version text NOT NULL,
    source_snapshot_ref text,
    last_reviewed_at timestamptz,
    created_at timestamptz NOT NULL,
    CHECK (
        NOT verified_hard_gate
        OR evidence_state = 'VERIFIED'
    ),
    CHECK (
        NOT critical_measurement_gap
        OR issue_kind = 'MEASUREMENT_GAP'
    )
);
```

`verified_hard_gate=true` requires **verified evidence and policy approval** beyond SQL constraints. This flag is not "mark true to jump the queue." `issue_kind=MEASUREMENT_GAP` describes the state of the measurement system rather than asserting data is defective; `evidence_state=VERIFIED` here means it is confirmed that **the measurement system failed to produce a trusted result**.

### 9.2. Impact scope preserving numerators/denominators and uncertainty

```sql
CREATE TABLE dq_governance.issue_impact_scope (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    scope_id text NOT NULL,
    source_window text NOT NULL,
    data_product text NOT NULL,
    source_manifest_ref text,
    truth_snapshot_ref text,
    expected_logical_events bigint
        CHECK (expected_logical_events >= 0),
    independently_assessed_events bigint
        CHECK (independently_assessed_events >= 0),
    confirmed_bad_events bigint
        CHECK (confirmed_bad_events >= 0),
    confirmed_missing_source_events bigint
        CHECK (confirmed_missing_source_events >= 0),
    potentially_affected_events bigint
        CHECK (potentially_affected_events >= 0),
    unassessable_events bigint
        CHECK (unassessable_events >= 0),
    quarantined_events bigint
        CHECK (quarantined_events >= 0),
    confirmed_amount_discrepancy_vnd numeric(22,0),
    consumer_generation text,
    impact_evidence_ref text NOT NULL,
    impact_snapshot_version text NOT NULL,
    PRIMARY KEY (issue_id, scope_id)
);
```

`confirmed_missing_source_events` measures **source completeness**, distinct from `confirmed_bad_events` at the received-record validation layer. `potentially_affected_events` and `unassessable_events` can describe the **same cohort** and must not be added together as total errors. If an issue spans multiple products, the same logical event can appear in multiple scopes; never sum `confirmed_bad_events` across products as "unique bad records" without deduplication.

### 9.3. Observations/evidence: linking multiple signals to one issue

```sql
CREATE TABLE dq_governance.issue_observations (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    observation_id text NOT NULL,
    observation_type text NOT NULL,
    source_run_id text NOT NULL,
    rule_id text,
    rule_version text,
    result_outcome text,
    execution_state text NOT NULL,
    evidence_ref text NOT NULL,
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    PRIMARY KEY (issue_id, observation_id)
);
```

One issue can aggregate hundreds of alerts and rule instances. To avoid inflating issue counts, keep `observation_id` separate with correlation and deduplication. A `MISSING_RESULT` observation can have `result_outcome=NULL` and `execution_state='TIMEOUT'`; never mark FAIL merely because of a timeout.

### 9.4. Remediation actions with distinct owners and deadlines

```sql
CREATE TABLE dq_governance.issue_actions (
    action_id text PRIMARY KEY,
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    action_type text NOT NULL,
    owner_team text NOT NULL,
    action_state text NOT NULL CHECK (
        action_state IN (
            'TODO','IN_PROGRESS','BLOCKED',
            'VERIFYING','VERIFIED_DONE','CANCELLED'
        )
    ),
    depends_on_action_id text
        REFERENCES dq_governance.issue_actions(action_id),
    deadline_at timestamptz NOT NULL,
    evidence_ref text,
    completed_at timestamptz,
    CHECK (
        action_state <> 'VERIFIED_DONE'
        OR (completed_at IS NOT NULL AND evidence_ref IS NOT NULL)
    )
);
```

Action types such as `CONTAIN, RESTORE_REFERENCE, REPROCESS, REVALIDATE, CONSUMER_RECONCILE, PREVENT_RECURRENCE` carry separate deadlines. Table constraints do not enforce the full dependency DAG, approver roles, or proof integrity; production requires a state machine and transactional guards.

### 9.5. Append-only state history

```sql
CREATE TABLE dq_governance.issue_state_events (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    event_seq bigint NOT NULL CHECK (event_seq >= 1),
    transition_id text NOT NULL UNIQUE,
    from_state text,
    to_state text NOT NULL,
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    actor_team text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text,
    PRIMARY KEY (issue_id, event_seq)
);
```

`issues.work_state` is the current projection. The event ledger must retain old and new states intact, never overwritten or deleted upon reopening or owner changes. For out-of-order arrivals, rely on `event_seq` from an authoritative writer and a correction protocol rather than blindly using `MAX(recorded_at)` as causality.

### 9.6. Policy- and as-of-versioned priority snapshots

```sql
CREATE TABLE dq_governance.priority_snapshots (
    issue_id text NOT NULL
        REFERENCES dq_governance.issues(issue_id),
    as_of_cutoff timestamptz NOT NULL,
    scoring_policy_version text NOT NULL,
    priority_revision bigint NOT NULL
        CHECK (priority_revision >= 1),
    score integer NOT NULL CHECK (score BETWEEN 0 AND 44),
    priority_code text NOT NULL CHECK (
        priority_code IN (
            'P0','P1','P1_TRIAGE',
            'P1_MEASUREMENT','P2','P3'
        )
    ),
    evidence_state text NOT NULL,
    reach_basis text NOT NULL,
    priority_reason text NOT NULL,
    evaluated_at timestamptz NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (
        issue_id, as_of_cutoff,
        scoring_policy_version, priority_revision
    )
);
```

Never overwrite revision 1 with revision 2 when impact shifts after source corrections or consumer ACKs. A backlog time-series can expose the latest state, but audits must answer: **why was ISS-103 elevated to `P1_TRIAGE` on that date, what evidence supported it, and who approved it?**

### 9.7. Constraints alone are not enough: controls outside tables

- Prevent setting `verified_hard_gate` from unverified UI self-reports; require approval and evidence checks.
- Prevent non-owners or non-risk-stewards from changing `impact_band` or accepting waivers.
- Prevent closing issues with unresolved mandatory U/M, source gaps, or stale required consumers violating closure policy.
- Prevent backdating `response_due_at` to hide overdue status; log deadline edits with reason and version.
- Prevent retries from duplicating observations, transitions, or actions.
- Prevent generating scores from incomplete expected scopes and displaying them as verified.
- Verify source manifest signatures/checkpoints, reference truth readiness, provenance, ACLs, and retention.

## 10. PostgreSQL: seven-issue fixture and impact scope

### 10.1. Loading seven issues

All timestamps use offset `+07`; figures are synthetic. `response_due_at` is the deadline for the **next action**, not necessarily verified resolution.

```sql
INSERT INTO dq_governance.issues (
    issue_id,issue_kind,primary_dimension,
    tenant_scope,source_system,data_product,
    severity,work_state,evidence_state,reach_basis,
    impact_band,reach_band,urgency_band,recurrence_band,
    verified_hard_gate,critical_measurement_gap,
    accountable_team,first_detected_at,response_due_at,
    scoring_policy_version,grouping_policy_version,
    source_snapshot_ref,last_reviewed_at,created_at
) VALUES
('ISS-101','CONFIRMED_DATA_DEFECT','ACCURACY',
 'T1','SALES_A','finance_mart',
 'S1','IN_PROGRESS','VERIFIED','VERIFIED',
 4,4,4,2,true,false,'finance-data',
 '2026-12-10 08:50+07','2026-12-10 10:30+07',
 'priority-v1','group-v1','billing-S12',
 '2026-12-10 11:30+07','2026-12-10 08:50+07'),

('ISS-102','CONFIRMED_DATA_DEFECT','COMPLETENESS',
 'T1','SALES_A','orders_curated',
 'S2','TRIAGED','VERIFIED','VERIFIED',
 4,3,4,1,false,false,'sales-ingestion',
 '2026-12-10 09:00+07','2026-12-10 10:15+07',
 'priority-v1','group-v1','manifest-W09',
 '2026-12-10 11:00+07','2026-12-10 09:00+07'),

('ISS-103','REFERENCE_READINESS','CONSISTENCY',
 'T1','CUSTOMER_REGISTRY','customer_enrichment',
 'S2','WAITING_EVIDENCE','PARTIAL','ESTIMATED',
 3,2,3,2,false,false,'customer-registry',
 '2026-12-10 09:10+07','2026-12-10 11:00+07',
 'priority-v1','group-v1','reference-R7',
 '2026-12-10 11:40+07','2026-12-10 09:10+07'),

('ISS-104','CONFIRMED_DATA_DEFECT','UNIQUENESS',
 'T1','SALES_A','revenue_mart',
 'S2','IN_PROGRESS','VERIFIED','VERIFIED',
 3,2,2,3,false,false,'revenue-platform',
 '2026-12-10 09:20+07','2026-12-10 14:00+07',
 'priority-v1','group-v1','replay-R1',
 '2026-12-10 11:45+07','2026-12-10 09:20+07'),

('ISS-105','CONFIRMED_DATA_DEFECT','VALIDITY',
 'T1','CRM_A','marketing_lookup',
 'S3','TRIAGED','VERIFIED','VERIFIED',
 1,1,1,1,false,false,'crm-steward',
 '2026-12-10 10:00+07','2026-12-12 12:00+07',
 'priority-v1','group-v1','crm-C1',
 '2026-12-10 11:20+07','2026-12-10 10:00+07'),

('ISS-106','MEASUREMENT_GAP','MEASUREMENT',
 'T1','SALES_A','orders_curated',
 'S2','IN_PROGRESS','VERIFIED','ESTIMATED',
 3,3,4,2,false,true,'dq-platform',
 '2026-12-10 09:30+07','2026-12-10 10:00+07',
 'priority-v1','group-v1','rule-run-R8',
 '2026-12-10 11:50+07','2026-12-10 09:30+07'),

('ISS-107','CONFIRMED_DATA_DEFECT','VALIDITY',
 'T1','LEGACY_A','legacy_orders_staging',
 'S3','MITIGATED','VERIFIED','VERIFIED',
 1,1,0,3,false,false,'legacy-ingestion',
 '2026-11-01 09:00+07','2026-12-31 17:00+07',
 'priority-v1','group-v1','legacy-L4',
 '2026-12-01 10:00+07','2026-11-01 09:00+07');
```

**ISS-106 VERIFIED** means monitoring proved the mandatory rule failed to return a trusted result; there is **no** PASS/FAIL conclusion on records. **ISS-103 PARTIAL** with `reach_basis=ESTIMATED` means triage scores must not be reported as confirmed bad data. **ISS-107 MITIGATED** remains open for source repair and aging review.

### 10.2. Loading impact scope without mixing grains

```sql
INSERT INTO dq_governance.issue_impact_scope (
    issue_id,scope_id,source_window,data_product,
    source_manifest_ref,truth_snapshot_ref,
    expected_logical_events,independently_assessed_events,
    confirmed_bad_events,confirmed_missing_source_events,
    potentially_affected_events,unassessable_events,
    quarantined_events,confirmed_amount_discrepancy_vnd,
    consumer_generation,impact_evidence_ref,
    impact_snapshot_version
) VALUES
('ISS-101','finance-W09','W09','finance_mart',
 'manifest-S12','billing-B9',
 1000,1000,200,0,0,0,0,2500000,
 'M12','restricted-impact-101','impact-v1'),

('ISS-102','orders-W09','W09','orders_curated',
 'manifest-W09',NULL,
 1000,920,NULL,80,80,80,0,NULL,
 'G11','restricted-impact-102','impact-v1'),

('ISS-103','registry-W09','W09','customer_enrichment',
 'registry-R7',NULL,
 5000,0,NULL,NULL,5000,5000,0,NULL,
 NULL,'restricted-impact-103','impact-v1'),

('ISS-104','revenue-W09','W09','revenue_mart',
 'manifest-S12','billing-B9',
 500,500,1,0,0,0,0,100000,
 'M12','restricted-impact-104','impact-v1'),

('ISS-105','crm-W09','W09','marketing_lookup',
 'manifest-C1','crm-codes-C2',
 200,200,12,0,0,0,12,NULL,
 'C2','restricted-impact-105','impact-v1'),

('ISS-106','dq-W09','W09','orders_curated',
 'manifest-W09',NULL,
 3000,0,NULL,NULL,3000,3000,0,NULL,
 NULL,'restricted-impact-106','impact-v1'),

('ISS-107','legacy-W44','W44','legacy_orders_staging',
 'manifest-L4','legacy-codebook-L3',
 600,600,20,0,0,0,20,NULL,
 'L4','restricted-impact-107','impact-v1');
```

ISS-102 has 80 missing expected source logical events; **80 does not automatically mean 80 record validity FAILs**. In ISS-104, `confirmed_bad_events=1` represents *one logical event with an erroneous consumer effect*, not 1 raw delivery or rule instance. ISS-103/106 have `confirmed_bad_events=NULL`, meaning **data badness is not yet established**, not zero. Both `potentially_affected_events` and `unassessable_events` can equal 5,000 or 3,000; they are **different views of the same population**.

### 10.3. Observations and unconfirmed causes

```sql
INSERT INTO dq_governance.issue_observations (
    issue_id,observation_id,observation_type,
    source_run_id,rule_id,rule_version,result_outcome,
    execution_state,evidence_ref,occurred_at,recorded_at
) VALUES
('ISS-101','OBS-101','TRUTH_RECONCILIATION',
 'R09','AMOUNT_MATCHES_BILLING','v3','FAIL',
 'SUCCEEDED','restricted-proof-101',
 '2026-12-10 08:50+07','2026-12-10 08:51+07'),
('ISS-102','OBS-102','SOURCE_MANIFEST_GAP',
 'R09','SOURCE_WINDOW_COMPLETE','v2','FAIL',
 'SUCCEEDED','restricted-proof-102',
 '2026-12-10 09:00+07','2026-12-10 09:01+07'),
('ISS-103','OBS-103','REFERENCE_NOT_READY',
 'R09','CUSTOMER_EXISTS','v4','INSUFFICIENT_DATA',
 'SUCCEEDED','restricted-proof-103',
 '2026-12-10 09:10+07','2026-12-10 09:11+07'),
('ISS-104','OBS-104','DUPLICATE_CONSUMER_EFFECT',
 'R09','BUSINESS_EFFECT_UNIQUE','v2','FAIL',
 'SUCCEEDED','restricted-proof-104',
 '2026-12-10 09:20+07','2026-12-10 09:21+07'),
('ISS-105','OBS-105','CODE_DOMAIN_VIOLATION',
 'R09','STATUS_CODE_VALID','v5','FAIL',
 'SUCCEEDED','restricted-proof-105',
 '2026-12-10 10:00+07','2026-12-10 10:01+07'),
('ISS-106','OBS-106','RULE_EXECUTION_TIMEOUT',
 'R09','MANDATORY_ORDER_RULE','v6',NULL,
 'TIMEOUT','restricted-timeout-106',
 '2026-12-10 09:30+07','2026-12-10 09:31+07'),
('ISS-107','OBS-107','SOURCE_FORMAT_DEFECT',
 'R44','LEGACY_FORMAT_VALID','v3','FAIL',
 'SUCCEEDED','restricted-proof-107',
 '2026-11-01 09:00+07','2026-11-01 09:01+07');
```

`OBS-106` has `execution_state=TIMEOUT` and `result_outcome=NULL` because **MISSING_RESULT is not a rule-returned quality outcome**. ISS-103 completed with U and requires rechecking once reference data is ready. The fixture stores one observation per issue; production stores multiple observations per window/version without duplicating issues.

### 10.4. Sample state ledger and actions

```sql
INSERT INTO dq_governance.issue_state_events (
    issue_id,event_seq,transition_id,from_state,to_state,
    occurred_at,recorded_at,actor_team,reason_code,evidence_ref
)
SELECT
    issue_id,1,'INITIAL-'||issue_id,
    NULL,work_state,
    created_at,created_at,
    COALESCE(accountable_team,'unassigned'),
    'FIXTURE_INITIAL_STATE',
    'restricted-state-'||issue_id
FROM dq_governance.issues;

INSERT INTO dq_governance.issue_actions (
    action_id,issue_id,action_type,owner_team,action_state,
    depends_on_action_id,deadline_at,evidence_ref,completed_at
) VALUES
('ACT-101A','ISS-101','CONTAIN_PUBLICATION','finance-data',
 'IN_PROGRESS',NULL,'2026-12-10 10:30+07',NULL,NULL),
('ACT-102A','ISS-102','REPLAY_SOURCE_PARTITION','sales-ingestion',
 'TODO',NULL,'2026-12-10 10:15+07',NULL,NULL),
('ACT-103A','ISS-103','SEAL_REFERENCE_SNAPSHOT','customer-registry',
 'BLOCKED',NULL,'2026-12-10 11:00+07',NULL,NULL),
('ACT-104A','ISS-104','ADD_CONSUMER_IDEMPOTENCY','revenue-platform',
 'IN_PROGRESS',NULL,'2026-12-10 14:00+07',NULL,NULL),
('ACT-105A','ISS-105','CORRECT_CODE_LIST','crm-steward',
 'TODO',NULL,'2026-12-12 12:00+07',NULL,NULL),
('ACT-106A','ISS-106','RESTORE_RULE_EVALUATION','dq-platform',
 'IN_PROGRESS',NULL,'2026-12-10 10:00+07',NULL,NULL),
('ACT-107A','ISS-107','CORRECT_LEGACY_SOURCE','legacy-ingestion',
 'TODO',NULL,'2026-12-31 17:00+07',NULL,NULL);
```

Here `issues.work_state` reflects the current state at the fixture cutoff; the state ledger holds initial events solely to illustrate structure. Production must append **all** transitions and historical owner changes from detection onward and derive the authoritative projection—one initial row is insufficient for computing lead or cycle times.

## 11. PostgreSQL: transparent prioritization and work ordering

### 11.1. Query with hard gates and investigation labels

```sql
WITH scored AS (
    SELECT
        i.*,
        (
            5 * impact_band
          + 3 * reach_band
          + 2 * urgency_band
          + recurrence_band
        )::integer AS impact_score
    FROM dq_governance.issues AS i
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
),
prioritized AS (
    SELECT
        s.*,
        CASE
          WHEN verified_hard_gate
            THEN 'P0'
          WHEN critical_measurement_gap
            THEN 'P1_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3
           AND urgency_band >= 3
            THEN 'P1_TRIAGE'
          WHEN impact_score >= 36
            THEN 'P1'
          WHEN impact_score >= 24
            THEN 'P2'
          ELSE 'P3'
        END AS priority_code,
        CASE
          WHEN verified_hard_gate
            THEN 'VERIFIED_HARD_GATE'
          WHEN critical_measurement_gap
            THEN 'RESTORE_MANDATORY_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3
           AND urgency_band >= 3
            THEN 'URGENT_EVIDENCE_TRIAGE'
          WHEN reach_basis = 'ESTIMATED'
            THEN 'SCORED_WITH_ESTIMATED_REACH'
          ELSE 'RISK_BAND_SCORE'
        END AS priority_reason
    FROM scored AS s
)
SELECT
    issue_id, issue_kind, work_state,
    accountable_team, evidence_state, reach_basis,
    impact_band, reach_band, urgency_band,
    recurrence_band, impact_score,
    priority_code, priority_reason,
    response_due_at,
    CASE
      WHEN priority_code = 'P0' THEN 0
      WHEN priority_code IN (
          'P1','P1_TRIAGE','P1_MEASUREMENT'
      ) THEN 1
      WHEN priority_code = 'P2' THEN 2
      ELSE 3
    END AS priority_order
FROM prioritized
ORDER BY
    priority_order,
    response_due_at,
    impact_score DESC,
    issue_id;
```

Expected results by priority class:

| Issue | Score | Priority | Reason |
| --- | ---: | --- | --- |
| ISS-101 | 42 | P0 | Confirmed hard gate, independent of high or low score. |
| ISS-102 | 38 | P1 | High impact/urgency and verified source completeness issue. |
| ISS-103 | 29 | P1_TRIAGE | No proof of bad data yet, but large potential scope and tight deadline. |
| ISS-104 | 28 | P2 | Verified duplicate consumer effect, smaller impact within fixture. |
| ISS-105 | 11 | P3 | Small cohort, handled per plan and deadline. |
| ISS-106 | 34 | P1_MEASUREMENT | Mandatory evaluator timeout; data has no verdict yet. |
| ISS-107 | 11 | P3 | Mitigated, but needs aging review and owner follow-up. |

Within the P1 tier, the query orders by `response_due_at`: ISS-106 (10:00), ISS-102 (10:15), ISS-103 (11:00). This is merely a **suggested ordering within the same tier**, not a mandate for sequential handling when multiple teams can act in parallel.

### 11.2. Distinguishing **priority** from **work-order**

`P0/P1/P2/P3` are risk governance signals; execution queues also require:

- **Blockers:** can work start now? Who supplies the manifest, reference, or approval?
- **Next action:** contain, triage, fix source, or revalidate?
- **Dependencies:** finish reference repair before running consumer reconciliation.
- **Capacity/skill:** only the owning team can resolve its component.
- **Age/SLA:** overdue or unreviewed aging items must escalate.
- **Business window:** proximity to closing/payment cutoffs can shift urgency.

Never distort risk priority simply because staff are busy; if a P0 is blocked, escalate to the owner or incident commander—never downgrade it to P3 "because it isn't fixed yet."

### 11.3. Computing age and overdue duration at a reproducible cutoff

```sql
WITH ref AS (
    SELECT
      '2026-12-10 12:00:00+07'::timestamptz
        AS report_cutoff
)
SELECT
    i.issue_id, i.work_state,
    i.first_detected_at,
    i.response_due_at,
    ROUND(
        EXTRACT(
            EPOCH FROM (
                r.report_cutoff - i.first_detected_at
            )
        ) / 60, 2
    ) AS age_minutes,
    i.response_due_at < r.report_cutoff
        AS response_action_overdue,
    CASE
      WHEN i.response_due_at < r.report_cutoff
        THEN ROUND(EXTRACT(
            EPOCH FROM (
                r.report_cutoff - i.response_due_at
            )
        ) / 60, 2)
      ELSE 0
    END AS overdue_minutes
FROM dq_governance.issues AS i
CROSS JOIN ref AS r
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
)
ORDER BY i.response_due_at;
```

At cutoff 12:00, ISS-101 is **90 minutes** overdue, ISS-102 **105 minutes**, ISS-103 **60 minutes**, and ISS-106 **120 minutes**. ISS-104/105/107 are not response-overdue; ISS-107 is old enough to require aging review. **An overdue response action is not automatically a verified-resolution SLA breach.**

### 11.4. Aging buckets: days measured by duration, not subtracting calendar dates

```sql
WITH ages AS (
    SELECT
        issue_id, accountable_team, work_state,
        '2026-12-10 12:00+07'::timestamptz
          - first_detected_at AS issue_age
    FROM dq_governance.issues
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
)
SELECT
    issue_id, accountable_team, work_state,
    CASE
      WHEN issue_age < INTERVAL '1 day'
        THEN 'UNDER_1_DAY'
      WHEN issue_age < INTERVAL '7 days'
        THEN 'FROM_1_TO_7_DAYS'
      WHEN issue_age < INTERVAL '30 days'
        THEN 'FROM_7_TO_30_DAYS'
      ELSE 'OVER_30_DAYS'
    END AS age_bucket
FROM ages
ORDER BY issue_id;
```

ISS-107 lands in `OVER_30_DAYS`; the other six fall in `UNDER_1_DAY`. If **business days** are needed instead of elapsed hours, use a versioned working/holiday calendar—never divide `EXTRACT(EPOCH)` and label it business days.

### 11.5. Audited priority snapshot table

To persist priorities, repeat the `scored/prioritized` logic under the same policy and append an `INSERT`. Full example:

```sql
WITH scored AS (
    SELECT
        i.*,
        5*impact_band + 3*reach_band
        + 2*urgency_band + recurrence_band
            AS impact_score
    FROM dq_governance.issues AS i
    WHERE work_state NOT IN (
        'CLOSED','VERIFIED_RESOLVED'
    )
),
classified AS (
    SELECT
        s.*,
        CASE
          WHEN verified_hard_gate THEN 'P0'
          WHEN critical_measurement_gap
            THEN 'P1_MEASUREMENT'
          WHEN evidence_state <> 'VERIFIED'
           AND impact_band >= 3 AND urgency_band >= 3
            THEN 'P1_TRIAGE'
          WHEN impact_score >= 36 THEN 'P1'
          WHEN impact_score >= 24 THEN 'P2'
          ELSE 'P3'
        END AS priority_code
    FROM scored AS s
)
INSERT INTO dq_governance.priority_snapshots (
    issue_id,as_of_cutoff,scoring_policy_version,
    priority_revision,score,priority_code,
    evidence_state,reach_basis,priority_reason,
    evaluated_at,evidence_ref
)
SELECT
    issue_id,
    '2026-12-10 12:00+07'::timestamptz,
    scoring_policy_version,
    1,impact_score,priority_code,
    evidence_state,reach_basis,
    CASE
      WHEN verified_hard_gate
        THEN 'VERIFIED_HARD_GATE'
      WHEN critical_measurement_gap
        THEN 'RESTORE_MANDATORY_MEASUREMENT'
      WHEN evidence_state <> 'VERIFIED'
       AND impact_band >= 3 AND urgency_band >= 3
        THEN 'URGENT_EVIDENCE_TRIAGE'
      WHEN reach_basis='ESTIMATED'
        THEN 'SCORED_WITH_ESTIMATED_REACH'
      ELSE 'RISK_BAND_SCORE'
    END,
    '2026-12-10 12:00+07'::timestamptz,
    'restricted-priority-' || issue_id || '-v1'
FROM classified;
```

If bands, evidence, or owner change at 13:00, write **priority_revision=2** with the contractually defined `as_of_cutoff`; do not overwrite revision 1. `evidence_ref` in the fixture is an illustrative locator, not verified proof. Production requires auditable priority approvals and traceable input snapshots.

### 11.6. Checking snapshot duplicates and policy semantics

```sql
SELECT
    scoring_policy_version,as_of_cutoff,
    COUNT(*) AS issue_snapshots,
    COUNT(DISTINCT issue_id) AS distinct_issues,
    COUNT(*) FILTER (
        WHERE reach_basis='ESTIMATED'
    ) AS estimates_used
FROM dq_governance.priority_snapshots
GROUP BY scoring_policy_version,as_of_cutoff;
```

The fixture has 7 revision-1 snapshots and two estimates (`ISS-103`, `ISS-106`). **Two estimates are not two confirmed DQ failures**; they record that reach scores rely on estimates for action planning. If revision 2 exists at the same cutoff, queries must select the **latest authoritative revision per issue/cutoff** before counting; do not count two snapshots as two issues.

## 12. PostgreSQL: backlog health, deadlines, owners, and impact proof

### 12.1. Overall scorecard by cutoff

```sql
WITH prioritized AS (
    SELECT DISTINCT ON (
        p.issue_id
    )
        p.issue_id,p.priority_code,p.score
    FROM dq_governance.priority_snapshots AS p
    WHERE p.as_of_cutoff =
      '2026-12-10 12:00+07'::timestamptz
      AND p.scoring_policy_version='priority-v1'
    ORDER BY p.issue_id,p.priority_revision DESC
)
SELECT
    COUNT(*) AS open_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P0'
    ) AS p0_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code IN (
            'P1','P1_TRIAGE','P1_MEASUREMENT'
        )
    ) AS p1_class_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P2'
    ) AS p2_issues,
    COUNT(*) FILTER (
        WHERE p.priority_code='P3'
    ) AS p3_issues,
    COUNT(*) FILTER (
        WHERE i.response_due_at <
          '2026-12-10 12:00+07'::timestamptz
    ) AS response_overdue_count,
    COUNT(*) FILTER (
        WHERE i.work_state='WAITING_EVIDENCE'
    ) AS waiting_evidence_count,
    COUNT(*) FILTER (
        WHERE i.evidence_state <> 'VERIFIED'
    ) AS partial_or_unverified_count,
    COUNT(*) FILTER (
        WHERE i.issue_kind='MEASUREMENT_GAP'
    ) AS measurement_gap_count,
    COUNT(*) FILTER (
        WHERE i.first_detected_at <
          '2026-11-10 12:00+07'::timestamptz
    ) AS older_than_30_days
FROM dq_governance.issues AS i
JOIN prioritized AS p USING (issue_id)
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
);
```

Expected output:

```text
open_issues             = 7
p0_issues               = 1
p1_class_issues         = 3
p2_issues               = 1
p3_issues               = 2
response_overdue_count  = 4
waiting_evidence_count  = 1
partial_or_unverified   = 1
measurement_gap_count   = 1
older_than_30_days      = 1
```

Never call `issue_count=7` "7 defective data events." Within those 7, ISS-103 is reference U, ISS-106 is a measurement gap, and ISS-102 has missing source records rather than 80 arrived records failing validity checks.

### 12.2. Routing owners and overdue actions

```sql
SELECT
    a.issue_id, i.accountable_team,
    a.action_id, a.action_type,
    a.owner_team AS action_owner,
    a.action_state, a.deadline_at,
    CASE
      WHEN a.deadline_at <
           '2026-12-10 12:00+07'::timestamptz
       AND a.action_state NOT IN (
           'VERIFIED_DONE','CANCELLED'
       )
        THEN 'ACTION_OVERDUE'
      WHEN a.action_state='BLOCKED'
        THEN 'BLOCKED_NEEDS_ESCALATION'
      ELSE 'NOT_OVERDUE'
    END AS action_alert
FROM dq_governance.issue_actions AS a
JOIN dq_governance.issues AS i
  ON i.issue_id=a.issue_id
ORDER BY a.deadline_at,a.issue_id;
```

ISS-103 is `BLOCKED` and already past its deadline, so the query labels `ACTION_OVERDUE` first. That **does not mean the blocker vanished**; dashboards must surface both `action_state=BLOCKED` and the overdue deadline. Production can emit both **blocked and overdue** signals under one correlation key to avoid duplicate pages.

### 12.3. Detecting issues lacking an owner or next action

```sql
SELECT
    i.issue_id, i.work_state,
    i.accountable_team,
    COUNT(a.action_id) AS active_action_count,
    CASE
      WHEN i.accountable_team IS NULL
        OR BTRIM(i.accountable_team)=''
        THEN 'MISSING_ACCOUNTABLE_OWNER'
      WHEN COUNT(a.action_id)=0
        THEN 'NO_ACTIVE_ACTION'
      ELSE 'OWNER_AND_ACTION_PRESENT'
    END AS governance_health
FROM dq_governance.issues AS i
LEFT JOIN dq_governance.issue_actions AS a
  ON a.issue_id=i.issue_id
 AND a.action_state NOT IN (
    'VERIFIED_DONE','CANCELLED'
 )
WHERE i.work_state NOT IN (
    'CLOSED','VERIFIED_RESOLVED'
)
GROUP BY i.issue_id,i.work_state,i.accountable_team
ORDER BY i.issue_id;
```

The fixture returns `OWNER_AND_ACTION_PRESENT` for all seven. If a data steward logs a P0 without an owner or active action, escalate immediately—never assume "another team is probably handling it."

### 12.4. Defect rates must preserve scope and sufficient truth

```sql
SELECT
    s.issue_id,s.data_product,s.source_window,
    s.expected_logical_events,
    s.independently_assessed_events,
    s.confirmed_bad_events,
    s.confirmed_missing_source_events,
    s.potentially_affected_events,
    s.unassessable_events,
    CASE
      WHEN s.confirmed_bad_events IS NOT NULL
       AND s.independently_assessed_events > 0
        THEN ROUND(
            s.confirmed_bad_events::numeric
            / s.independently_assessed_events,
            4
        )
    END AS confirmed_bad_share_among_assessed,
    CASE
      WHEN s.expected_logical_events > 0
        THEN ROUND(
            s.independently_assessed_events::numeric
            / s.expected_logical_events,
            4
        )
    END AS assessed_coverage
FROM dq_governance.issue_impact_scope AS s
ORDER BY s.issue_id;
```

For example, ISS-101 has `confirmed_bad_share=200/1000=20%` over the assessed scope; ISS-105 has `12/200=6%`. ISS-103 and ISS-106 return **NULL** for `confirmed_bad_share`; that is not 0% confirmed bad. For ISS-102, `920/1000=92%` is **illustrative assessed coverage**, while source completeness requires expected-versus-arrived counts (80 missing) from manifests/receipts rather than assuming assessed count always equals arrived count.

### 12.5. Do not double-count impact across products

One issue may have two impact rows:

```text
issue ISS-X, source logical event E03:
  finance_mart affected count = 1
  customer_analytics affected count = 1

distinct affected logical events = 1
affected data-product instances = 2
```

Computing total affected logical events requires **row-key level mapping** or deduplicated aggregation by source key before summing; the product-aggregate scope table above cannot produce exact unions when sets overlap. If only per-product aggregates exist, report an upper bound or overlap-unknown caveat instead of fabricating a unique total.

### 12.6. Detecting silent sources and non-executing rules

```sql
-- Pattern: producer/scheduler expected windows must exist
-- independent of observation rows.
WITH expected_source_windows AS (
    SELECT
        'T1'::text AS tenant_id,
        'SALES_A'::text AS source_system,
        'W09'::text AS window_id,
        1000::bigint AS expected_events
),
observed_counts AS (
    SELECT
        'T1'::text AS tenant_id,
        'SALES_A'::text AS source_system,
        'W09'::text AS window_id,
        920::bigint AS arrived_logical_events
)
SELECT
    e.tenant_id,e.source_system,e.window_id,
    e.expected_events,
    COALESCE(o.arrived_logical_events,0) AS arrived,
    e.expected_events
      - COALESCE(o.arrived_logical_events,0) AS missing
FROM expected_source_windows AS e
LEFT JOIN observed_counts AS o
  ON o.tenant_id=e.tenant_id
 AND o.source_system=e.source_system
 AND o.window_id=e.window_id;
```

The fixture pattern yields `1000 expected, 920 arrived, 80 missing`. **Only declare CONFIRMED missing** when the manifest/source keyspace is sealed and verified at cutoff; otherwise keep U/provisional rather than prematurely flagging source FAIL. Similarly, expected rule instances must `LEFT JOIN` actual decisions to catch `MISSING_RESULT`; result-only `COUNT(FAIL)=0` is meaningless when the evaluator is dead.

### 12.7. Prioritization risk when source evidence expires

An issue previously marked `VERIFIED` may rely on an artifact that has since expired. Governance should set `evidence_accessible=false` or `verification_confidence_degraded` and trigger re-verification or reopening per policy; neither drop the score to 0 nor continue claiming reproducible proof. Retention may differ between raw PII and audit summaries; protect privacy while recording verification limits.

## 13. Non-misleading backlog governance dashboards and metrics

### 13.1. A dashboard must show multiple axes

| Group | KPI | Must accompany |
| --- | --- | --- |
| **Backlog** | Open issues, P0/P1/P2/P3, by owner/work state. | Grouping policy version and issue-count confidence. |
| **Age and SLA** | Overdue response actions, oldest open issue, age buckets. | Deadline type, timezone, calendar version. |
| **Evidenced quality** | Confirmed FAIL, source completeness, wrong value/duplicate effects. | Logical grain, truth/manifest scope, and numerator/denominator. |
| **Unassessed scope** | U, MISSING_RESULT, stale evidence, unassessable population. | Missing-evidence type, owner, and next recheck. |
| **Throughput** | New, started, verified resolved, reopened, blocked, cycle/lead times. | Open/censored counts, WIP per team, and policy. |
| **Actual consequence** | Required consumers exposed, amount discrepancy, breach duration. | Currency, source generation, applied version, proven scope. |
| **Prevention effectiveness** | Recurrence, gate escape rate, verified root fix. | Source defect rate and quarantine/reprocess backlog. |
| **Monitor reliability** | Expected checks/window coverage, metric age, evidence verification backlog. | Independent heartbeat to avoid "0 issues because monitor died." |

### 13.2. Illustrative scorecard at 12:00

| Illustrative KPI | Value at cutoff |
| --- | ---: |
| Open issues | **7** |
| P0 / total P1 class | **1 / 3** |
| Overdue actions | **4** |
| Evidence still PARTIAL | **1** |
| Verified measurement gap | **1** |
| Issues over 30 days old | **1** |

These are **sample figures**, not a live dashboard. Detailed tables and reconciliation queries are in Section 12.1. `P0=1, P1 class=3` does **not** mean four issues are verified defective data: the P1 class includes both **partial reference evidence** and a **measurement gap**.

### 13.3. Root-cause Pareto without double-counting

Teams can categorize root causes: source mapping, upstream completeness, reference readiness, evaluator availability, join multiplicity, non-idempotent consumer. Use **distinct issues** or **affected logical events** aligned to grain and root-cause grouping policy—never mix alerts, rules, and records in one hybrid Pareto chart.

If one incident has two parallel root causes and a chart attributes the issue under both causes, explicitly document `multi-label allocation` and do not treat the stacked bar sum as unique issue count.

### 13.4. Burn-up/burn-down paired with source quality

End-of-period backlog count:

\[
B_{\mathrm{end}} = B_{\mathrm{start}}
 + B_{\mathrm{new}}
 + B_{\mathrm{reopened}}
 - B_{\mathrm{verified\_closed}}
 - B_{\mathrm{approved\_transfers}}
\]

This is an **accounting identity when flows are defined non-overlappingly**; merges, splits, and waivers require separate adjustment lines. Never hide `RISK_ACCEPTED` inside "verified closed" while the source remains defective. A shrinking backlog achieved by closing unverified items or silencing monitors is not a quality improvement.

### 13.5. Monitoring on-time rates meaningfully

For example, an SLA "verify and resolve within 24 hours after confirmation" requires a **matured cohort**: only issues whose observation window has elapsed are scored met/breached; open issues still within deadline are pending. Avoid inflated pass rates from averaging only closed issues. An issue past deadline and still unresolved must count as breached per deadline policy without waiting for closure.

### 13.6. Priority alerts and measurement degradation alerts

Useful alerts include:

- Verified P0 without human acknowledgement or containment.
- P1/P1_TRIAGE/P1_MEASUREMENT approaching or past `response_due`.
- Issue without an accountable owner or active action.
- Reference U lingering past snapshot-seal deadline.
- Mandatory rule coverage dropping or `MISSING/STALE` results rising.
- Oldest open issue exceeding governance aging threshold.
- Reopened issue count rising for the same root cause.
- Required consumers not yet applying corrected version after verified data fix.
- Metric ingestion or expected source-window pipeline going silent.

Every alert must have an owner, action/runbook, and correlation key; avoid paging multiple times for the same root cause simply because an issue touches three data dimensions.

### 13.7. Guarding against convenience sampling

A team that only logs issues for noisy alerts while ignoring unmonitored sources shows a small backlog alongside **low coverage**. Periodically reconcile:

```text
source/data-product inventory
  -> expected source windows
  -> expected DQ rule instances
  -> actual decisions/monitor coverage
  -> issues/actions created from confirmed defects/gaps
```

Measure **issue discovery coverage** across the source/rule inventory, not only ticket-closure throughput. Silent defects that fail to fire alerts must be uncovered through independent truth reviews, source reconciliation, or consumer feedback.

## 14. Java 17: consistent prioritization engine with hard gates and fixed report cutoff

This code uses **standard Java 17** with no file I/O or external service calls. It simulates policy `priority-v1` over the exact seven PostgreSQL issues. `Instant` eliminates timezone ambiguity, and `Duration` is evaluated against a pinned cutoff for reproducibility.

### 14.1. Complete program

```java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class DataQualityBacklogPrioritizer {

    enum Kind {
        CONFIRMED_DATA_DEFECT,
        REFERENCE_READINESS,
        MEASUREMENT_GAP
    }

    enum Evidence {
        VERIFIED, PARTIAL, UNVERIFIED
    }

    enum ReachBasis {
        VERIFIED, ESTIMATED
    }

    enum WorkState {
        NEW, TRIAGED, WAITING_EVIDENCE,
        IN_PROGRESS, MITIGATED, VERIFYING,
        VERIFIED_RESOLVED, RISK_ACCEPTED,
        CLOSED, REOPENED
    }

    enum Priority {
        P0(0),
        P1(1),
        P1_TRIAGE(1),
        P1_MEASUREMENT(1),
        P2(2),
        P3(3);

        private final int rank;
        Priority(int rank) { this.rank = rank; }
        int rank() { return rank; }
    }

    record Issue(
        String id,
        Kind kind,
        Evidence evidence,
        ReachBasis reachBasis,
        int impact,
        int reach,
        int urgency,
        int recurrence,
        boolean verifiedHardGate,
        boolean criticalMeasurementGap,
        String ownerTeam,
        WorkState state,
        Instant firstDetectedAt,
        Instant responseDueAt
    ) {}

    record Decision(
        String issueId,
        Priority priority,
        int score,
        boolean overdue,
        long overdueMinutes,
        boolean over30DaysOld,
        boolean usedEstimatedReach,
        String nextActionCategory,
        Instant responseDueAt
    ) {}

    private static Instant at(String isoWithOffset) {
        return OffsetDateTime.parse(
            isoWithOffset
        ).toInstant();
    }

    private static void validate(
        Issue i, Instant cutoff
    ) {
        if (i == null || i.id() == null
            || i.kind() == null || i.evidence() == null
            || i.reachBasis() == null || i.state() == null
            || i.ownerTeam() == null
            || i.firstDetectedAt() == null
            || i.responseDueAt() == null) {
            throw new IllegalArgumentException(
                "Incomplete issue evidence/ownership"
            );
        }

        int[] bands = {
            i.impact(),i.reach(),
            i.urgency(),i.recurrence()
        };
        for (int value : bands) {
            if (value < 0 || value > 4) {
                throw new IllegalArgumentException(
                    "Band must be within 0..4"
                );
            }
        }
        if (i.verifiedHardGate()
            && i.evidence() != Evidence.VERIFIED) {
            throw new IllegalArgumentException(
                "Unverified issue cannot claim hard gate"
            );
        }
        if (i.criticalMeasurementGap()
            && i.kind() != Kind.MEASUREMENT_GAP) {
            throw new IllegalArgumentException(
                "Measurement override requires measurement issue"
            );
        }
        if (i.firstDetectedAt().isAfter(cutoff)) {
            throw new IllegalArgumentException(
                "Future issue outside report cutoff"
            );
        }
    }

    public static Decision prioritize(
        Issue issue, Instant cutoff
    ) {
        validate(issue,cutoff);

        int score = 5*issue.impact()
                  + 3*issue.reach()
                  + 2*issue.urgency()
                  + issue.recurrence();
        Priority priority;
        String nextAction;

        if (issue.verifiedHardGate()) {
            priority = Priority.P0;
            nextAction = "CONTAIN_AND_ESCALATE";
        } else if (issue.criticalMeasurementGap()) {
            priority = Priority.P1_MEASUREMENT;
            nextAction = "RESTORE_MANDATORY_MEASUREMENT";
        } else if (issue.evidence() != Evidence.VERIFIED
                   && issue.impact() >= 3
                   && issue.urgency() >= 3) {
            priority = Priority.P1_TRIAGE;
            nextAction = "URGENT_EVIDENCE_TRIAGE";
        } else if (score >= 36) {
            priority = Priority.P1;
            nextAction = "HIGH_RISK_REMEDIATION";
        } else if (score >= 24) {
            priority = Priority.P2;
            nextAction = "PLANNED_REMEDIATION";
        } else {
            priority = Priority.P3;
            nextAction = "SCHEDULED_REVIEW_OR_REPAIR";
        }

        boolean overdue =
            issue.responseDueAt().isBefore(cutoff);
        long overdueMinutes = overdue
            ? Duration.between(
                issue.responseDueAt(),cutoff
              ).toMinutes()
            : 0L;

        boolean old = Duration.between(
            issue.firstDetectedAt(),cutoff
        ).compareTo(Duration.ofDays(30)) > 0;

        return new Decision(
            issue.id(), priority, score,
            overdue,overdueMinutes,old,
            issue.reachBasis() == ReachBasis.ESTIMATED,
            nextAction,issue.responseDueAt()
        );
    }

    public static List<Decision> prioritizeAll(
        List<Issue> issues, Instant cutoff
    ) {
        Set<String> keys = new HashSet<>();
        List<Decision> out = new ArrayList<>();
        for (Issue i : issues) {
            if (i == null || i.id() == null) {
                throw new IllegalArgumentException(
                    "Null or invalid issue"
                );
            }
            if (!keys.add(i.id())) {
                throw new IllegalArgumentException(
                    "Duplicate issue ID: " + i.id()
                );
            }
            if (i.state() == WorkState.CLOSED
                || i.state() == WorkState.VERIFIED_RESOLVED) {
                continue;
            }
            out.add(prioritize(i,cutoff));
        }
        out.sort(
            Comparator
              .comparingInt(
                  (Decision d) -> d.priority().rank()
              )
              .thenComparing(Decision::responseDueAt)
              .thenComparing(
                  Comparator.comparingInt(
                      Decision::score
                  ).reversed()
              )
              .thenComparing(Decision::issueId)
        );
        return List.copyOf(out);
    }

    public static void main(String[] args) {
        Instant cutoff = at(
            "2026-12-10T12:00:00+07:00"
        );
        List<Issue> issues = List.of(
            new Issue(
                "ISS-101",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                4,4,4,2,true,false,"finance-data",
                WorkState.IN_PROGRESS,
                at("2026-12-10T08:50:00+07:00"),
                at("2026-12-10T10:30:00+07:00")
            ),
            new Issue(
                "ISS-102",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                4,3,4,1,false,false,"sales-ingestion",
                WorkState.TRIAGED,
                at("2026-12-10T09:00:00+07:00"),
                at("2026-12-10T10:15:00+07:00")
            ),
            new Issue(
                "ISS-103",Kind.REFERENCE_READINESS,
                Evidence.PARTIAL,ReachBasis.ESTIMATED,
                3,2,3,2,false,false,"customer-registry",
                WorkState.WAITING_EVIDENCE,
                at("2026-12-10T09:10:00+07:00"),
                at("2026-12-10T11:00:00+07:00")
            ),
            new Issue(
                "ISS-104",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                3,2,2,3,false,false,"revenue-platform",
                WorkState.IN_PROGRESS,
                at("2026-12-10T09:20:00+07:00"),
                at("2026-12-10T14:00:00+07:00")
            ),
            new Issue(
                "ISS-105",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                1,1,1,1,false,false,"crm-steward",
                WorkState.TRIAGED,
                at("2026-12-10T10:00:00+07:00"),
                at("2026-12-12T12:00:00+07:00")
            ),
            new Issue(
                "ISS-106",Kind.MEASUREMENT_GAP,
                Evidence.VERIFIED,ReachBasis.ESTIMATED,
                3,3,4,2,false,true,"dq-platform",
                WorkState.IN_PROGRESS,
                at("2026-12-10T09:30:00+07:00"),
                at("2026-12-10T10:00:00+07:00")
            ),
            new Issue(
                "ISS-107",Kind.CONFIRMED_DATA_DEFECT,
                Evidence.VERIFIED,ReachBasis.VERIFIED,
                1,1,0,3,false,false,"legacy-ingestion",
                WorkState.MITIGATED,
                at("2026-11-01T09:00:00+07:00"),
                at("2026-12-31T17:00:00+07:00")
            )
        );

        List<Decision> decisions =
            prioritizeAll(issues,cutoff);
        if (decisions.size() != 7) {
            throw new AssertionError("Wrong backlog size");
        }

        int p0 = 0, p1 = 0, p2 = 0, p3 = 0;
        int overdue = 0, estimatedReach = 0, old = 0;
        for (Decision d : decisions) {
            switch (d.priority()) {
                case P0 -> p0++;
                case P1, P1_TRIAGE, P1_MEASUREMENT -> p1++;
                case P2 -> p2++;
                case P3 -> p3++;
            }
            if (d.overdue()) overdue++;
            if (d.usedEstimatedReach()) estimatedReach++;
            if (d.over30DaysOld()) old++;

            System.out.printf(
                "%s score=%d priority=%s overdue=%s "
                  + "overdueMinutes=%d old=%s estimate=%s%n",
                d.issueId(), d.score(), d.priority(),
                d.overdue(), d.overdueMinutes(),
                d.over30DaysOld(),d.usedEstimatedReach()
            );
        }
        if (p0 != 1 || p1 != 3 || p2 != 1 || p3 != 2
            || overdue != 4 || estimatedReach != 2
            || old != 1) {
            throw new AssertionError(
                "Mismatch with PostgreSQL fixture"
            );
        }
    }
}
```

### 14.2. Verifying expected Java 17 output

Components that must match SQL:

```text
ISS-101 score=42 P0              overdue=90 minutes
ISS-106 score=34 P1_MEASUREMENT  overdue=120 minutes
ISS-102 score=38 P1              overdue=105 minutes
ISS-103 score=29 P1_TRIAGE       overdue=60 minutes, estimated
ISS-104 score=28 P2              not overdue
ISS-105 score=11 P3              not overdue
ISS-107 score=11 P3              not overdue, age > 30 days

P0=1
P1 class=3
P2=1
P3=2
overdue=4
estimated-reach issues=2
over-30-day issues=1
```

**Note on row order:** under the current comparator, within the P1 class, deadlines sort ascending (`ISS-106`, then `ISS-102`, then `ISS-103`). `ISS-106`'s score of 34 is lower than 38, yet it carries the **measurement-gap override** and has an earlier deadline—this is not a sorting bug.

### 14.3. Controls present vs missing in the demo

| Present in demo | Missing vs production |
| --- | --- |
| Checks duplicate issue IDs and bands 0–4. | Score/threshold approvals and historical policy revisions. |
| Hard gate requires VERIFIED evidence. | Verifying real artifacts/hashes/approvals rather than trusting caller-supplied enums. |
| Measurement gap allowed only for measurement kind. | Expected rule inventory and publish-gate enforcement. |
| PARTIAL high impact/urgency -> P1_TRIAGE. | Confidence intervals/impact ranges and ground-truth review. |
| `Instant` and pinned cutoff. | Business calendars, per-action/event SLAs, clock skew handling. |
| Overdue and age > 30 days. | Reopen episodes, priority history, sustained closure checks. |
| Excludes CLOSED/VERIFIED_RESOLVED from open queue. | `RISK_ACCEPTED`/expiry, waiver governance, consumer reconciliation. |

Do not treat this program as a production orchestrator merely because assertions pass; a real platform needs a transactional issue/priority ledger, ACLs, independent evidence, and regression tests over real authorized data.

### 14.4. Counterexample tests for the priority engine

1. Issue with `impact=5` -> reject instead of computing an out-of-rubric score.
2. `verifiedHardGate=true` with `Evidence.PARTIAL` -> reject; do not auto-confirm P0.
3. `criticalMeasurementGap=true` on `CONFIRMED_DATA_DEFECT` -> reject invalid taxonomy.
4. `PARTIAL` issue with `impact=3, urgency=3` -> `P1_TRIAGE` despite raw score 29.
5. `VERIFIED` measurement gap with `criticalMeasurementGap=true` -> `P1_MEASUREMENT`, never labeled data FAIL.
6. Two records with the same issue ID -> reject to prevent backlog inflation.
7. `firstDetectedAt` after cutoff -> reject future items from a past snapshot.
8. Issue `CLOSED` before cutoff -> excluded from open queue (production also checks state-event timestamp against cutoff; the demo inspects current state).
9. P3 issue open for 40 days -> keeps P3 score, flags `over30DaysOld=true`, routes to governance review.
10. Score changes after correction -> write a **new priority snapshot revision** without overwriting history.

## 15. Governing owners, escalation, and risk acceptance

### 15.1. RACI is more than one owner column

An issue has **one accountable owner** coordinating overall resolution, while multiple responsible teams execute distinct steps:

| Activity | Accountable | Responsible | Consulted |
| --- | --- | --- | --- |
| Classify business impact/severity | Data product owner or business owner | Data steward | Consumers, security/risk if applicable. |
| Check source manifest/expected keys | Source owner | Ingestion/producer team | DQ platform. |
| Seal reference snapshot/as-of | Reference registry owner | Reference/CDC team | Rule owner, business steward. |
| Compute P/F/U/N/A/M rules and coverage | DQ rule/data owner | DQ evaluator platform | Producer, reference owner. |
| Contain spread of bad data | Product/incident owner per policy | Platform/on-call | Consumers and business risk approver. |
| Repair source truth/mapper/schema | Producer owner | Producer development team | DQ steward. |
| Reprocess and verify idempotent effects | Data product owner | Pipeline/consumer engineer | DQ platform. |
| Waiver/risk acceptance | Authorized business decision-maker | Governance/steward recording evidence | Security/compliance if in scope. |
| Verified closure | Accountable issue owner | Reviewer/evidence verifier | Affected consumer owners. |

RACI must align with actual permissions. Someone marked **Informed/Notify** does not gain authority to accept risk; a developer fixing code cannot self-approve a financial-defect waiver when policy requires business approval.

### 15.2. Event-driven multi-tier escalation

An operational policy might specify:

```text
P0 verified impact:
  alert on-call immediately
  require containment owner and business notification
  evidence / consumer scope tracked continuously

P1 measurement:
  restore expected evaluator coverage
  hold publication under mandatory-rule policy
  escalate when no reliable decision by cutoff

P1 triage:
  verify manifest/reference/truth rapidly
  maintain potential exposure and precautionary controls
  promote/demote classification with new evidence

P2:
  assign remediation owner and agreed action deadline
  monitor actual exposure, SLA and recurrence

P3 old:
  monthly/weekly governance review as policy specifies
  resolve root, approve expiry-limited exception or retire scope
```

Do not page on every P3 the same way as P0, and do not stay silent on `P1_MEASUREMENT` simply because "no data FAIL exists yet." Actions must have **verifiable end states**.

### 15.3. Criteria for recognizing blocked issues

A structured blocker:

```yaml
issue_id: "ISS-103"
blocker:
  reason_code: "REFERENCE_SNAPSHOT_NOT_SEALED"
  blocked_since: "2026-12-10T09:10:00+07:00"
  accountable_owner: "customer-registry"
  expected_artifact: "customer reference R7 sealed coverage proof"
  next_check_after: "2026-12-10T12:30:00+07:00"
  escalation_at: "2026-12-10T11:00:00+07:00"
  affected_rule_outcome: "INSUFFICIENT_DATA"
  impact_evidence_state: "PARTIAL"
  expected_result_after_unblock: "P/F on same pinned as-of scope"
```

Once the escalation deadline passes, **do not reset** `blocked_since` when on-call clicks "retry." A rule evaluated as U differs from a worker that never ran, so both the recheck trigger and remediation route differ.

### 15.4. Waivers are time-bounded decisions, not ticket deletion

Suppose a business owner accepts a legacy status-code mismatch until cutover:

```yaml
waiver_id: "WAIVER-107-A"
issue_id: "ISS-107"
scope:
  source_system: "LEGACY_A"
  data_product: "legacy_orders_staging"
  schema_version: "legacy-v4"
  allowed_exception: "known legacy status-code representation"
owner: "legacy-business-owner"
approved_by_role: "delegated-data-risk-approver"
approved_at: "2026-12-10T12:00:00+07:00"
effective_until: "2026-12-31T17:00:00+07:00"
control:
  quarantine_unexpected_new_codes: true
  no_customer_facing_publish: true
  daily_review_of_exception_counts: true
evidence_ref: "restricted-waiver-107"
review_required_at: "2026-12-24T09:00:00+07:00"
```

This is a **synthetic sample**, not a real approval. A waiver must specify **exact scope, conditions, expiry, owner, controls, and residual impact**. Upon expiry, re-review and escalate; never rewrite the original source FAIL into PASS merely because a waiver exists.

### 15.5. Re-prioritization rules when impact shifts

Events triggering a new priority revision:

- New truth/manifest confirms the issue impacted payments or reports.
- Consumer applied a bad generation or recovered after correction.
- Reference sealed and U transitions to P/F upon recheck.
- Worker moves from `MISSING_RESULT` to a reliable decision.
- Producer deployed a fix, but the defect recurs in a new cohort.
- Business deadline shifts under versioned policy/approval.
- Waiver expires or is revoked.
- Issue splits or merges after RCA reveals distinct root causes.

When a `P1_TRIAGE` issue drops to `P3` because **absence of risk is proven**, retain the history of the urgent triage and supporting evidence. Never "clean up" dashboards by altering cutoffs or correlation keys so older issues disappear from historical reporting.

### 15.6. Separating issue ownership from data-source ownership

Backlog management is a **cross-team workflow**, whereas authority to alter source truth belongs to the producer/business owner. A data steward must not directly patch raw source data just to make a rule PASS without proper authority. For financial/document data, corrections require an audited source revision and approval workflow followed by DQ revalidation.

## 16. Selecting work by dependencies, capacity, and risk

### 16.1. Priority is not a single-variable optimization algorithm

A high-score issue might have a root fix taking two weeks, while mitigation takes ten minutes. A P2 might hold a small hotfix that unblocks rechecking a P1 source. A good policy separates:

- **Risk-based priority** of the issue (level of attention required).
- **Executable next-action** (concrete step ready to start now).
- **Dependency graph** (waiting on whom or which artifact).
- **Work size/skill** (effort estimate and assigned specialty).
- **Risk reduction per step** (containment, detection hardening, root repair).

Never cite `effort` to downgrade a verified P0 to P3. Instead, **split actions** to cut exposure immediately while driving the longer-term root fix.

### 16.2. Illustrative dependency graph for ISS-101/102/106

```mermaid
flowchart TD
    P["ISS-101 confirmed finance discrepancy"] --> H["Hold affected publish scope"]
    S["ISS-102 missing source partition"] --> R["Producer replay missing source"]
    M["ISS-106 mandatory rule timeout"] --> E["Restore evaluator / decision coverage"]
    R --> V["Revalidate expected source and DQ checks"]
    E --> V
    H --> V
    V --> C["Rebuild finance mart from authoritative versions"]
    C --> A["Consumer applied version + control total proof"]
    A --> Z["Verify closure / retain historical SLA breach"]
```

**Three issues may belong to three owners**, yet converge at revalidation. Fixing the source without restoring the evaluator leaves `V` without proof; restoring the evaluator while the source is missing still leaves incomplete data. Coordinating dependencies avoids blind "rerun all" loops without pinned snapshots or reset backlogs.

### 16.3. An incomplete dependency is not every team's fault

Suppose the source delivered a correction at 10:20, but the reference has not sealed for that event time, leaving the DQ rule at U. Measure separately:

```text
source_correction_state = DONE_WITH_PROOF
reference_readiness_state = BLOCKED
mandatory_dq_recheck_state = WAITING_EVIDENCE
consumer_recovery_state = NOT_READY
```

Bouncing an issue's accountable owner daily because "Team A finished its part" obscures total lead time. Keep the **accountable issue owner** fixed while tracking action owners and blocked durations separately.

### 16.4. Choosing short-term actions with defensive leverage

For a P0 finance mismatch, options include:

| Action | Relative effort | Risk reduction | Still unresolved |
| --- | --- | --- | --- |
| Hold publishing defective generation | Small | Prevents additional consumers from reading new bad data. | Source truth and historical exposure. |
| Restore mandatory evaluator | Medium | Restores P/F/U/N/A verification and gating. | Correctness of source data. |
| Producer correction | Varies by complexity | Prevents new defects. | Backfill and stale consumers. |
| Downstream backfill and reconciliation | Medium–large | Repairs already-emitted outputs. | Regression prevention if root code remains unfixed. |
| Contract/failure-injection tests | Medium | Reduces post-rollout recurrence. | Does not repair existing bad records. |

Actual planning requires risk review, change control, and real effort estimates; this table illustrates qualitative trade-offs rather than supplying unverified time estimates.

### 16.5. Allocating capacity across work categories

Avoid spending **100%** of capacity purely on ticket throughput at the expense of prevention and profiling. Reserve portions of capacity for:

- P0/P1 issues and source/measurement availability disruptions causing active impact.
- Scheduled P2 remediation before deadlines.
- Long-term P3 debt with recurrence risk or expiring waivers.
- Contract/regression tests and detection improvements for missing sources and silent defects.

Exact capacity splits should follow real incident data and business objectives rather than prescribing a rigid rule like 70/20/10 as universal standard.

### 16.6. Warning signs when score order feels counterintuitive

If 100,000 events fail formatting but are quarantined (`impact=1`) while one payment discrepancy is verified (`impact=4`), policy must not rank formatting above payment integrity based solely on volume. Conversely, an `impact=4` issue already contained with zero remaining exposure still requires root repair, yet a rapidly spreading `impact=3` issue may demand immediate urgent action.

Backtest the rubric against historical incidents graded by business owners, inspect mis-ranked cases, and publish updated policy versions with approval. Do not tune weights merely to mimic legacy ticket priorities—they may encode the very biases you are trying to eliminate.

### 16.7. Fairness and hard-to-observe data

An under-monitored source produces fewer dashboard issues than a thoroughly checked one; allocating work solely by ticket count starves poorly observed pipelines. Governance must track **source-catalog and rule-catalog coverage**, source-owner fairness, and business criticality—not just issue count. Tenants or sources lacking privacy permissions for auditing must be flagged **limited evidence**, never interpreted as higher quality.

## 17. Daily, weekly, and incident backlog prioritization runbook

### 17.1. Opening triage with trustworthy data

1. Pick the report cutoff and time basis; confirm metrics pipelines and expected inventories are fresh.
2. Reconcile source manifests and expected rule instances to catch completely missing sources or checks.
3. Deduplicate observations under the grouping policy while preserving ticket/alert correlation.
4. Separate DQ FAIL, U, verified N/A, MISSING/STALE, true source missing, and false alarms.
5. Attach evidence state, source/tenant/window, business criticality, and consumer applied versions.
6. Quantify confirmed, potential, and unknown impact at the proper grain.
7. Verify owner, active action, `response_due_at`, and blocker states.

**Output:** an issue registry explaining why each item sits in the backlog rather than a raw alert dump.

### 17.2. Prioritization and dispatch

1. Evaluate verified hard gates before scoring; immediately dispatch P0 containment and escalation.
2. Check mandatory measurement outages and high-impact partial evidence; route `P1_MEASUREMENT` and `P1_TRIAGE` accurately.
3. Compute `5I+3R+2U+Q` under policy v1 with pinned evidence/versions.
4. Sort by class, deadline, and dependencies to pick next executable steps.
5. Assign accountable owners and action owners; escalate unowned items.
6. Update WIP, `blocked_since`, `next_check_at`, overdue counts, and aging reviews.
7. Persist priority snapshots, reasons, and approvers whenever critical bands or hard gates change.

**Output:** clear decisions on what happens next, who owns it, where evidence lives, and when rechecks run.

### 17.3. Verifying progress rather than merely moving ticket status

When a team reports "fixed":

- Inspect the new source revision, config, or commit—not just a ticket comment.
- Revalidate across the exact expected scope with pinned rule/reference versions.
- Check P/F/U/N/A/M, source completeness, and truth coverage.
- Verify idempotency and deduplication after replay/backfill.
- Reconcile outputs, consumer applied versions, and historical SLA breaches.
- If proof is incomplete, hold in `VERIFYING` or `WAITING_EVIDENCE` rather than marking verified resolved.

Close issues strictly per policy while preserving prior decisions and revisions. An approved waiver means **risk accepted with conditions**, not corrected data.

### 17.4. Weekly governance review

| Question | What evidence to inspect? |
| --- | --- |
| Are any P0/P1 issues missing a next-action owner? | Issue registry, action board, on-call ACK ledger. |
| Are any issues stuck on external dependencies unusually long? | Blocker states/ages, OLAs, reference/source readiness. |
| Are any P3 issues open over 30 days? | Aging buckets, recurrence, waiver expiry. |
| Did backlog drop from verified fixes or merges/waivers? | State event ledger, closure proof, grouping version. |
| Which sources have zero issues simply due to missing monitors? | Source catalog, expected rule inventory/heartbeats. |
| Which root causes keep recurring? | RCA links, regression tests, reopen events. |
| Which consumers still hold defective generations? | Applied-version checkpoints and materialization reconciliation. |
| Is the scoring policy still calibrated? | Historical business-impact reviews, mis-prioritized decisions. |

Backlog reviews should not merely flip ticket statuses; they must decide on **gathering missing evidence, reassigning owners, deploying containment, authorizing bounded risk acceptance, or auditing policy revisions**.

### 17.5. Closure criteria by issue kind

**CONFIRMED_DATA_DEFECT:**

1. Source/transform or contract defect fixed, backed by source revision and evidence.
2. Affected expected keyscope reprocessed or covered by an explicitly scoped risk acceptance.
3. Mandatory DQ checks and truth reconciliation pass or hold policy-compliant exceptions.
4. Required consumers applied corrected versions with zero duplicate effects.
5. Historical impacts and SLA breaches preserved.

**REFERENCE_READINESS:**

1. Registry/keyspace/as-of snapshot sealed and proven sufficient over scope.
2. Rule U re-evaluated to P, F, or verified N/A per contract.
3. Any FAIL discovered after readiness logged/linked as a separate data-defect issue.
4. Downstream reprocessing/consumers verified if unverified data was previously read.

**MEASUREMENT_GAP:**

1. Expected rule inventory and cutoff restored.
2. Worker results match pinned payload/rule/reference versions and evidence.
3. Missing/stale decisions accounted for with no blind mandatory checks violating policy.
4. DQ FAIL/U findings uncovered after monitor recovery routed to proper issues.
5. Monitoring heartbeats and alerts proven active post-fix.

### 17.6. Impact-based triage report template

```yaml
backlog_report:
  service: "DATA_QUALITY"
  as_of_cutoff: "2026-12-10T12:00:00+07:00"
  grouping_policy_version: "group-v1"
  scoring_policy_version: "priority-v1"
  open_issues: 7
  priority_summary:
    P0: 1
    P1_including_triage_and_measurement: 3
    P2: 1
    P3: 2
  response_overdue: 4
  partial_evidence: 1
  mandatory_measurement_gaps: 1
  over_30_day_issues: 1
  high_priority_actions:
    - issue_id: "ISS-101"
      priority: "P0"
      next_action: "CONTAIN_PUBLICATION"
      owner: "finance-data"
      evidence_ref: "restricted-impact-101"
    - issue_id: "ISS-106"
      priority: "P1_MEASUREMENT"
      next_action: "RESTORE_RULE_EVALUATION"
      owner: "dq-platform"
      evidence_ref: "restricted-timeout-106"
    - issue_id: "ISS-102"
      priority: "P1"
      next_action: "REPLAY_SOURCE_PARTITION"
      owner: "sales-ingestion"
      evidence_ref: "restricted-impact-102"
    - issue_id: "ISS-103"
      priority: "P1_TRIAGE"
      next_action: "SEAL_REFERENCE_SNAPSHOT"
      owner: "customer-registry"
      evidence_state: "PARTIAL"
      evidence_ref: "restricted-impact-103"
  audit:
    metric_revision: 1
    evidence_ref: "restricted-governance-report-v1"
```

These `restricted-*` locators and figures are a **synthetic training fixture**. Production reports require verifiable evidence, issue/incident statuses as-of cutoff, metric lineage, override approvers, and explicit retention/ACL controls.

## 18. Difficult edge cases and tests against misgovernance

### 18.1. Wide potential blast radius without concrete proof yet

ISS-103 has 5,000 **potentially** affected events while the reference remains unsealed. Putting 5,000 into `confirmed_bad_events` grossly misstates the backlog; setting impact to 0 under-prioritizes the risk. The right model:

```text
issue_kind = REFERENCE_READINESS
quality_outcome = INSUFFICIENT_DATA
confirmed_bad_events = not established
potentially_affected_events = 5000
unassessable_events = 5000
evidence_state = PARTIAL
priority = P1_TRIAGE (investigate / contain)
```

Once the reference seals, re-evaluate over the same event-time/keyspace and create a verified data-defect issue if warranted. A triage score **must never turn 5,000 potential events into 5,000 confirmed errors**.

### 18.2. Missing source records yield zero FAIL rows to count

If a source omits partition P03, `SELECT COUNT(*) FILTER (WHERE result='FAIL')` over rule results returns 0. If the issue registry only ingests rule FAILs, the backlog stays at 0. An **independent expected source window** table must check `expected - arrived` and sealed cutoff state. Past a verified deadline, absence is a completeness issue; before sealing, U/provisional readiness needs an owner and recheck—never lump both together as identical FAILs.

### 18.3. Rules PASS on received scope while unknown coverage grows

Suppose a pipeline checks only 600 of 1,000 expected logical events, yielding 594 PASS and 6 FAIL. Reporting **99% PASS rate** conceals 400 unassessed source/measurement records:

```text
decided PASS share on received scope = 594/600 = 99%
expected source/measurement coverage = 600/1000 = 60%
unassessable expected population = 400
```

This simplified example assumes one check per event; production needs exact grain and separates arrival, parse, and decision coverage. Unresolved **measurement/source gaps** can merit high priority even when confirmed FAILs are few.

### 18.4. Late source correction still leaves a historical SLA breach

ISS-102 missed 80 source events before cutoff, and the producer replayed them afterward. Current completeness rises to 100% after replay, yet the historical arrival SLA breach remains true. The issue can advance to `VERIFYING` once source data arrives and check rules/consumers before `VERIFIED_RESOLVED`—never delete it from historical trends or overwrite `first_detected_at` to the reprocessing time.

### 18.5. Quarantined defects mean published data is incomplete

ISS-107 quarantined all 20 invalid records (`published_bad_count=0`), yet the source remains broken and downstream may lack 20 expected records. The issue stays `MITIGATED` with P3/aging review. A product enforcing strict completeness may raise urgency when missing records breach SLA despite a 0% validity escape rate.

### 18.6. Two sources share symptoms but differ in root cause

Customer `UNKNOWN` rates spike across both `SALES_A` and `CRM_A`. One stems from an optional-field mapper bug, the other from an unsealed CDC reference. Merging both into one "UNKNOWN spike" issue risks misassigning ownership and shipping the wrong fix. Correlate initially by `tenant/source/window/root-cause hypothesis`, then split after RCA into a source defect and a reference-readiness issue while keeping incident/alert linkage.

### 18.7. Retries multiply alerts without inflating issue count

A worker fails 100 times on the same mandatory check and source window. Logging 100 observations/attempts is appropriate for reliability analysis, but do not spawn 100 issues when policy defines one measurement-outage issue per root/scope. Post-fix, `attempts_failed_total` stays 100 in telemetry while `open_issues` drops by one.

### 18.8. Amounts in different currencies cannot be summed directly

One accuracy issue misstates 1,000 VND while another misstates 10 USD. Never combine them into `1,010 wrong money` or rank raw unnormalized figures. Reconcile amounts by currency, FX source/version, effective time, and rounding rules; business owners can map standardized impacts into `impact_band`, preserving original currencies and conversion provenance.

### 18.9. Reachable consumers not yet proven exposed

Lineage shows 15 descendants of the finance mart. Only 2 consumers hold applied checkpoints on the bad generation, 4 have not run, and 9 lack checkpoints. Report `confirmed_generation_exposure=2` and `potential_or_unknown=13` per evidence; **never** report 15 confirmed consumers, and do not ignore the 13 in risk assessment. Schedule collection of consumer receipts/reconciliation for priority scopes.

### 18.10. Deadlines and priority scores drift with timezone/cutoff bugs

An issue due at 10:00 `+07` read as 10:00 UTC shifts 7 hours and miscomputes overdue flags. Store `timestamptz`/`Instant`, keep display timezones separate, version business calendars, and pin report cutoffs. Never compute business days from `EXTRACT(EPOCH)` when SLAs exclude weekends/holidays; use a working-interval calendar.

### 18.11. Closing tickets before consumers actually recover

The source ships a correction and rules PASS, yet the finance mart still holds the old generation. The issue may sit in `VERIFYING` or data-layer resolved under a separate contract, but **end-to-end recovery is incomplete**. Where closure policy mandates consumer applied-version proof, block transitions to `VERIFIED_RESOLVED`/`CLOSED` until reconciled.

### 18.12. Invalid waivers used to "sweep the backlog clean"

An owner tags hard-to-evaluate records `NOT_APPLICABLE` without subtype proof, or grants perpetual waivers to empty the queue. Completeness, validity, and risk visibility collapse. Audit `waiver_scope,approver,effective_until,review_trigger`, alert on expiring waivers, and preserve underlying FAIL/unknown outcomes and residual risk.

### 18.13. Priority scores without evidence labels mislead readers

ISS-103 scores 29 on estimated reach, while ISS-104 scores 28 on a confirmed duplicate effect. Close numeric scores do not imply 103 has greater proven impact than 104. Interpretable reporting requires:

```text
ISS-103 score=29, PARTIAL, ESTIMATED_REACH, P1_TRIAGE
ISS-104 score=28, VERIFIED, VERIFIED_REACH, P2
```

Policy prioritizes 103 for **verification** due to deadline and potential blast radius—not to assert larger confirmed bad data than 104.

### 18.14. Backlog shrinks because rules were disabled or issues renamed

A team drops open issues from 200 to 50 after disabling 30 rules or performing ungrounded merges. That signals **loss of observability** or grouping changes, not improved quality. Pair dashboards with expected rule/source coverage and **issue grouping policy version**. Across policy changes, restate historical series or split trendlines rather than comparing incompatible denominators.

### 18.15. Testing prioritization policy before rollout

Build an independent test suite of scenarios and expected decisions:

| Test | Input | Mandatory outcome |
| --- | --- | --- |
| Hard gate override | Verified payment integrity, low score from narrow reach. | P0 per policy; never downgraded by score. |
| Unverified hard gate | Evidence PARTIAL, critical checkbox checked. | Reject hard-gate claim without proof; route precautionary triage. |
| Missing measurement | Mandatory evaluator timeout near deadline. | `P1_MEASUREMENT`, quality outcome remains unknown. |
| High-impact uncertain | Reference PARTIAL, impact ≥ 3, urgency ≥ 3. | `P1_TRIAGE`, not confirmed data FAIL. |
| Low-impact old item | Mitigated P3, age > 30d. | P3 score + aging escalation/review. |
| Duplicate observation | Same event/run/rule retried 20 times. | Must not multiply issue count outside grouping policy. |
| Source completely absent | Expected partition with zero receipts. | Issue/readiness alert still generated. |
| No applicable denominator | Verified N/A-only scope. | Metric undefined/N/A; do not default to 100% quality. |
| Timestamp skew | Deadline recorded before creation due to timezone/clock bug. | Quarantine metric; do not use `ABS` duration. |
| Missing rule | Expected check exists, actual decision absent. | `MISSING_RESULT` and owner escalation, not PASS. |
| Consumer stale | Source corrected, consumer holds old version. | Not closed end-to-end. |
| Policy revision | Bands/thresholds updated at new cutoff. | New priority snapshot revision; old audit preserved. |

### 18.16. Common anti-patterns

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Backlog = `COUNT(FAIL)`. | Misses U/MISSING/absent sources. | Independent expected inventories and explicit issue kinds. |
| One bad record = one ticket. | Ticket storms, miscounted root issues. | Group by root/scope and evidence. |
| Using `COUNT(raw)` as expected denominator. | Completely missing sources vanish. | Verified producer/scheduler manifests. |
| Ranking solely by record count. | A critical payment error gets buried. | Business impact/hard gates + reach/urgency. |
| Reporting estimated exposure as confirmed. | Overstates proven blast radius. | Separate confidence and confirmed/potential/unknown counts. |
| Setting unknown items to score = 0. | Pushes blind risks to bottom of queue. | Investigation/containment flags and evidence owner. |
| Auto-P0 for all overdue tickets. | Alert fatigue, obscures severity. | Escalate overdue actions separately from impact severity. |
| Waivers erasing original FAILs. | Audits fail to reflect true data state. | Risk accepted + expiry + retained verdict. |
| Marking DONE when producer fixes source. | Consumers remain stale, missing backfills. | Full validation and consumer checkpoints. |
| Closed-only mean for resolution time. | Longest-open issues vanish from sample. | Report open/censored counts and age distributions. |
| Resetting age on owner change or reopen. | Hides backlog debt and SLA breaches. | Append-only lifecycle timestamps. |
| Ticket creator self-flagging hard gates. | Priority gamed without proof. | Policy approval and evidence verifier. |
| Summing affected counts across products. | Double-counts logical records. | Source-key grain, key unions, and overlap analysis. |
| Not monitoring metrics pipelines. | "0 issues" while detectors are dead. | External heartbeats and expected source/check inventories. |
| Fixing source without regression tests. | Defect recurs in other cohorts. | Fixture tests, canaries, root prevention. |
| Logging PII in metric labels. | Data leaks, high cardinality, cost. | Restricted evidence refs and bounded metric labels. |

## 19. Worked practice exercises with answers

### Exercise 1 — Scoring while still enforcing hard gates

An issue has `I=4,R=4,U=4,Q=2`, verified evidence, and falls under the verified payment hard gate.

**Answer:** `score = 5×4 + 3×4 + 2×4 + 2 = 42`. Priority is **P0 due to the hard gate**, not solely because score is 42. Even with a lower score, a verified policy hard gate remains P0. First actions must identify the containment owner, evidence, and affected consumer scope.

### Exercise 2 — Standard P1 from risk score

An issue for a missing source partition past cutoff has `I=4,R=3,U=4,Q=1` and no hard gate or special override.

**Answer:** `20 + 9 + 8 + 1 = 38` -> **P1** because ≥ 36. An independent expected source manifest/keyspace must be sealed before confirming missing source; if unsealed, route to readiness/U triage instead of hard FAIL.

### Exercise 3 — Score is 29, so why P1_TRIAGE?

ISS-103 has `I=3,R=2,U=3,Q=2`, `evidence_state=PARTIAL`, and estimated reach. Some users argue "score is below 36 so it must be P2."

**Answer:** raw score is `15 + 6 + 6 + 2 = 29`, yet policy overrides to **P1_TRIAGE** because impact ≥ 3, urgency ≥ 3, and evidence is not VERIFIED. This prioritizes reference verification and containment without declaring 5,000 bad records. Once reference seals, a PASS recheck adjusts/closes with evidence; a FAIL updates impact/priority in a new revision.

### Exercise 4 — Mandatory evaluator timeout and quality outcome

A mandatory rule has no result over 3,000 events due to worker timeout. `I=3,R=3,U=4,Q=2`, kind `MEASUREMENT_GAP`, critical gap flag true.

**Answer:** score `15 + 9 + 8 + 2 = 34`; priority **P1_MEASUREMENT**, not P2. Focus on restoring evaluator execution, comparing expected vs actual rule decisions, and protecting the gate. **Never claim 3,000 events FAILed** because no P/F verdict exists.

### Exercise 5 — Does an aging P3 auto-promote to P0?

ISS-107 has `I=1,R=1,U=0,Q=3`, detected `2026-11-01 09:00`, report cutoff `2026-12-10 12:00`.

**Answer:** `score = 5 + 3 + 0 + 3 = 11` -> P3; age **39 days 3 hours** -> `OVER_30_DAYS`, triggering governance aging review, owner check, waiver expiry, or root fix. It does not auto-become P0 while severity/impact are unchanged. If a critical consumer later depends on it or its waiver expires, re-evaluate `I/U` with evidence and log a new priority revision.

### Exercise 6 — Calculating overdue durations at a fixed cutoff

Cutoff `2026-12-10 12:00 +07`; response due timestamps:

```text
ISS-101 10:30
ISS-102 10:15
ISS-103 11:00
ISS-104 14:00
ISS-105 12/12 12:00
ISS-106 10:00
ISS-107 31/12 17:00
```

**Answer:** overdue durations are ISS-101 **90 minutes**, ISS-102 **105 minutes**, ISS-103 **60 minutes**, ISS-106 **120 minutes**; total **4 issues with overdue response actions**. The remaining three are not response-overdue. Do not interpret 4 as "4 data-resolution SLAs breached," since these are next-action deadlines.

### Exercise 7 — Work order across distinct P1 classes

P0 ISS-101 due 10:30; P1_MEASUREMENT ISS-106 due 10:00; P1 ISS-102 due 10:15; P1_TRIAGE ISS-103 due 11:00.

**Answer:** the query's class+deadline order is **ISS-101 -> ISS-106 -> ISS-102 -> ISS-103**; teams can still execute **in parallel**. Verified P0 outranks ISS-106 even though 106's deadline was earlier. An incident commander can simultaneously dispatch on-call to hold publish, evaluator team to restore rules, producer to replay the partition, and reference owner to seal snapshots.

### Exercise 8 — Counting issues accurately by kind

Seven issues yield P0=1, P1=1, P1_TRIAGE=1, P1_MEASUREMENT=1, P2=1, P3=2.

**Answer:** total backlog **7**, P1 class **3**, yet confirmed data-defect issues number only **5** (`ISS-101, 102, 104, 105, 107`). ISS-103 is reference readiness U and ISS-106 is a measurement gap. Never equate 7 to seven FAIL records or assume all three P1 items are confirmed DQ FAILs.

### Exercise 9 — Missing source leaves zero rows in the rule table

A source expects 1,000 logical events and receives only 920. Querying the rule-results table gives `FAIL_count=0` because rules only executed on received events.

**Answer:** expected manifest vs observed receipts reveals **80 missing source events** (`920/1000 = 92%` arrival coverage), constituting a completeness issue once the sealed cutoff/manifest is verified. Never label the 80 missing events as 80 validity FAILs. If the manifest is unverified, keep U/provisional and check source readiness.

### Exercise 10 — Distinguishing confirmed bad from unassessable

ISS-103 has expected=5,000, assessed=0, potentially affected=5,000, unassessable=5,000, confirmed bad=NULL.

**Answer:** never add 5,000 potential and 5,000 unassessable into 10,000; both represent the **same 5,000 cohort**. Never fill `confirmed_bad=0` to claim clean data. Retain PARTIAL confidence, `P1_TRIAGE`, reference owner, and recheck once the snapshot seals.

### Exercise 11 — Distinguishing outcome U from MISSING_RESULT

In ISS-103, the rule ran and returned `INSUFFICIENT_DATA` because the reference was unsealed. In ISS-106, the worker timed out with no trusted decision.

**Answer:** ISS-103 is a **reasoned quality measurement U**, owned by the reference team with a recheck trigger. ISS-106 is an **execution/collection MISSING_RESULT**, owned by the DQ platform, needing retry/commit reconciliation and expected rule-inventory verification. Both belong in the backlog, neither equals confirmed data FAIL, and underlying source data could be valid or defective.

### Exercise 12 — Why impacted counts cannot be summed across products

Order E03 is wrong in both `finance_mart` and `customer_analytics`, each recording `confirmed_bad_count=1`.

**Answer:** there is **1 distinct affected logical order** at source-key grain, **2 affected product instances**, and exposed consumer count depends on applied-version evidence. `SUM(1+1)=2` is valid for product instances but **wrong** if labeled "2 distinct defective orders." Key-level unions or overlap proofs are required.

### Exercise 13 — Can quarantined defects close immediately?

20 legacy format-invalid records go to quarantine (`published_bad=0`); the source remains unfixed.

**Answer:** status may move to `MITIGATED` since propagation stopped, but never mark verified source resolved. Account for the source defect, quarantined backlog, business completeness, and a reprocessing plan—or an approved time-bounded waiver recording residual risk. If downstream needs those 20 records for reports, quarantine itself creates a new completeness/timeliness issue.

### Exercise 14 — Misreading scores built on estimated reach

ISS-103 has `score=29` with `ESTIMATED` reach; ISS-104 has `score=28` with `VERIFIED` reach. A report concludes "ISS-103 caused more real damage than ISS-104."

**Answer:** unsupported conclusion. ISS-103's score is a **triage priority heuristic**, not verified financial loss. Always present `evidence_state, reach_basis, confirmed/potential/unknown populations` alongside scores and reassess once reference proof lands.

### Exercise 15 — Choosing a compliant waiver

A business owner wants to waive the status-code rule for a legacy source until month-end; an engineer proposes marking invalid records as PASS to shrink the backlog.

**Answer:** never flip the original outcome to PASS. If business accepts the risk, create a waiver binding `source/schema/version/rule/cohort, reason, approver, effective_until, review_date, compensating_control`, preserve the FAIL verdict, and track state as `RISK_ACCEPTED` with residual risk. Re-review and re-triage at expiry; never treat open-ended waivers as default N/A.

### Exercise 16 — Why closed-only mean resolution time misleads

Out of 10 confirmed issues in a month, 6 resolved quickly (20 minutes each) while 4 stayed open over 5 days. The dashboard reports `MTTR = 20 minutes`.

**Answer:** that is a **completed-only mean over 6 issues** and cannot claim all 10 resolve in 20 minutes. Report completed=6, open=4, age distributions, percent resolved within matured SLOs, right-censored cases, severity/source mix, and detector coverage. Never impute open durations as 0 to lower averages.

### Exercise 17 — Updating risk level after new proof arrives

On Dec 10, ISS-103 is `P1_TRIAGE` over an estimated 5,000 scope. On Dec 11, reference seals and rechecking detects 100 confirmed orphan records alongside 4,900 PASS.

**Answer:** record **priority/impact revision 2** linking the sealed reference snapshot/version and proof; you may separate reference readiness (measurement restored) from a confirmed referential-integrity defect tracking the 100 orphan records. Keep the Dec 10 `P1_TRIAGE` audit intact—never backdate Dec 10 to "100 known errors" or maintain 5,000 fake confirmed FAILs.

### Exercise 18 — Designing complete backlog governance for DATA_QUALITY

An organization runs batch/stream pipelines across multiple sources, versioned rule catalogs, partial references, corrections/CDC, financial datasets, data marts, producer SLAs, and cross-functional teams. Propose the issue model, scoring, metrics, and closure process.

**Answer in implementation order:**

1. **Define grain and inventories:** sources, expected windows/partitions, logical keys, rule instances, source/reference versions; separate raw deliveries from business events.
2. **Normalize observations:** P/F/U/verified N/A, MISSING/STALE, anomalies, source gaps, consumer reconciliations; preserve source evidence refs.
3. **Issue grouping/versioning:** correlate observations by root/scope, keep merge/split/reopen audits, avoid one-ticket-per-record or per-retry.
4. **Impact model:** confirmed/potential/unknown affected counts, business criticality, exposed consumers and financial amounts by currency/truth, source coverage with numerator/denominator.
5. **Scoring policy:** rubric-backed I/R/U/Q, versioned weighted score, verified P0 hard gates, `P1_MEASUREMENT` and `P1_TRIAGE` routes, audited priority overrides.
6. **Ownership:** accountable issue owner, action owners, `blocked_by`/next-check/dependencies, per-milestone OLAs/SLAs.
7. **Data model:** PostgreSQL issue registry, impact scopes, observations, actions, append-only state ledger, priority snapshot revisions, and evidence catalog with ACLs/retention.
8. **Automated computation:** SQL `LEFT JOIN` expected manifests, dashboard scoring/overdue/aging views; deterministic Java 17 decision engine with validation, pinned cutoff, and idempotency.
9. **Operational execution:** P0 containment, P1 evidence/measurement recovery, P2 scheduled repairs, P3 aging debt; never let effort downgrade verified risk.
10. **Remediation:** source correction, reference sealing, evaluator restoration, rule re-evaluation, idempotent replay/backfill, consumer version reconciliation.
11. **Governance reporting:** open/P0/P1/P2/P3 counts, due/overdue, unknown/U/M, age/WIP/reopens, truth and source coverage, business impact, historical SLA breaches.
12. **Closure/risk acceptance:** verified evidence, right source/result/version, required consumers updated, time-bounded approved waivers, RCA/prevention/reopen monitoring.
13. **Safety:** PII-free metric labels, restricted evidence ACLs/hashes/retention, source-owner approvals, independent reviewers for critical impacts.
14. **Regression suite:** missing source, missing rule, partial reference, duplicate replay, source correction, consumer stale, clock skew, grouping/version updates, and expired waivers.

**Practical takeaway:** an effective backlog is not the board with the fewest tickets; it is one where **every material risk is detected, appropriately prioritized, clearly owned, tracked with evidence, and closed only on verifiable proof**.

## 20. Verification checklist and final principles

### 20.1. Is the issue model sound?

- [ ] Distinguishes alert/observation, rule instance, issue, incident, remediation action, and consumer exposure.
- [ ] Enforces versioned issue grouping/correlation policy by tenant/source/window/root-cause hypothesis.
- [ ] Avoids spawning tickets per raw retry or per record for a single underlying cause.
- [ ] Audits merges, splits, and reopenings without erasing old IDs, evidence, or age.
- [ ] Maintains expected source windows/partitions and expected rule inventories independent of observed rows.
- [ ] Separates source completeness, field completeness, and measurement availability.
- [ ] Never collapses P/F/U/verified N/A and MISSING/STALE into one bucket.
- [ ] Records reason, source/version, scope, and recheck triggers for U/MISSING.
- [ ] Requires applicability proof, effective intervals, and approvals for business exceptions/waivers.

### 20.2. Are impact and confidence verifiable?

- [ ] Keeps confirmed/potential/unknown impact and impact confidence distinct.
- [ ] Counts at the proper business grain without double-counting logical events across products.
- [ ] Seals source manifests/keyspaces before confirming missing-source FAILs.
- [ ] Confirms reference/truth valid time and readiness before declaring accuracy/orphan FAILs.
- [ ] Anchors financial discrepancies to currency, truth snapshot, unit, and FX/rounding version.
- [ ] Bases consumer exposure on applied generations/key scopes, not reachable lineage alone.
- [ ] Reports numerator/denominator, sampled/assessed coverage, expected population, and as-of cutoff.
- [ ] Never defaults unassessable records or missing results to 0 confirmed errors.
- [ ] Protects required evidence refs with artifact integrity, ACLs, retention, and authorized reviewers.
- [ ] Preserves historical SLA breaches, defective generations, and correction revisions.

### 20.3. Is the priority/risk policy transparent?

- [ ] Defines 0–4 rubrics and approved policy versions for Impact/Reach/Urgency/Recurrence bands.
- [ ] Computes `5I+3R+2U+Q` accurately as a ranking heuristic, not a probability.
- [ ] Evaluates verified hard gates **before** scores with required approvals and evidence.
- [ ] Never downgrades mandatory measurement gaps because `COUNT(FAIL)=0`.
- [ ] Routes PARTIAL high impact/urgency items to investigation without declaring data FAIL.
- [ ] Labels ESTIMATED reach explicitly instead of presenting it as confirmed exposure.
- [ ] Distinguishes priority from severity; reports overdue/aging separately instead of auto-P0ing all old items.
- [ ] Logs reasons, approvers, evidence, and snapshot revisions/as-of for score/priority overrides.
- [ ] Backtests policies against business-verified historical cases and counterexamples.
- [ ] Tracks expected coverage for lightly monitored sources so "fewer issues" never masks blind spots.

### 20.4. Is the backlog owned and actionable?

- [ ] Ensures every open issue has an accountable owner and at least one active/next action.
- [ ] Gives actions dedicated responsible owners, states, deadlines, dependencies, and expected proofs.
- [ ] Separates `response_due_at` from source-fix and verified-resolution deadlines.
- [ ] Enforces P0/P1 escalation and governance aging reviews for old P3 issues.
- [ ] Preserves blocked time, blocker reason/owner, and `next_check_at` across retries.
- [ ] Tracks WIP counts and blocked queues to curb excessive context switching.
- [ ] Never drops open/censored issues silently from mean/SLO reports.
- [ ] Monitors hazard, reopen, and recurrence rates to spot brittle fixes.
- [ ] Binds risk acceptance with expiry dates, compensating controls, and review triggers.

### 20.5. Closure, monitoring, and safety

- [ ] Source corrections emit new versions without altering historical raw data or evidence.
- [ ] Mandatory DQ revalidation runs on pinned source, rule, and reference snapshots.
- [ ] Reprocessing verifies uniqueness/idempotency and set equality/source counts.
- [ ] Required consumers confirm applied corrected versions; outbox dispatch alone is not recovery proof.
- [ ] Remaining U/MISSING items carry explicit owners/policies; never silently converted to PASS or N/A.
- [ ] Incident/issue closures record reviewer, evidence, RCA, prevention actions, and observation windows.
- [ ] Metrics are versioned snapshots with numerator, denominator, definition, and cutoff.
- [ ] Independent alerts fire when source, monitor, or evidence pipelines go stale or expected checks vanish.
- [ ] Never expose customer IDs, raw payloads, tokenized evidence URLs, or trace IDs as metric labels.
- [ ] Matches evidence ACLs, retention, and access audits to data sensitivity.
- [ ] Maintains regression tests for missing sources, reference U, rule timeouts, duplicate replays, clock skew, waiver expiry, and stale consumers.
- [ ] Assigns owners and review cadences to scoring, workflow, and grouping policies with rollback readiness when bias appears.

### 20.6. Seven governance principles to remember

1. **A backlog item represents an obligation to resolve risk, not a single FAIL row.** Source gaps, measurement outages, and reference dependencies all require properly typed tracking.
2. **Prioritize by business impact and deadlines, not record counts alone.** Verified hard gates, active propagation risks, and source/measurement readiness demand appropriate action.
3. **Scores never replace evidence.** Pair them with confidence, expected population, verified/estimated exposure, grouping version, and auditability.
4. **Age differs from severity.** Aging, SLAs, and escalations prevent forgotten debt, while severity and priority govern current risk and action ordering.
5. **Governance spans teams and dependencies.** Every issue needs an accountable owner; producers, references, evaluators, and consumers carry distinct actions, OLAs, and proofs.
6. **Closing an issue is not painting a board green.** Only verified sources, rule outcomes, consumer recovery, or time-bounded risk acceptance yield meaningful closure—retaining historical failures and reopen evidence.
7. Within **DATA_QUALITY**, combine data profiling, the six dimensions (**completeness, validity, accuracy, consistency, uniqueness, timeliness**), SQL/PostgreSQL, Java 17, expected manifests, evidence ledgers, and pipeline monitoring to maintain a backlog where **responsible teams know what to tackle first, why, how to fix it, and how to prove it succeeded**.

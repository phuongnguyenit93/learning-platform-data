# Improvement Planning: Security Assurance Hands-on Project

## 1. Problem Statement and Practice Objectives

In a **Security Assurance** program, uncovering vulnerabilities, missing security controls, or insufficient evidence is the starting point, **not the final outcome**. A program delivers value only when those gaps become risk-prioritized actions with accountable owners, resources, deadlines, and **post-deployment effectiveness verification**.

**Improvement planning** is the practice of designing a roadmap to raise security-objective attainment grounded in current-state evidence. Plans can span fixing technical weaknesses, strengthening decision workflows, expanding assessment coverage, raising evidence quality, and building continuous assurance capabilities across development, release, and operations.

This hands-on lesson serves the **SECURITY_SECURITY_ASSURANCE** service: building an evidence-based approach to assess whether systems meet security objectives—from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous tracking.

Learners will construct a **90-day improvement plan** for a fictional organization. The goal is not a wish list saying "strengthen security", but building the complete chain:

**Current-state evidence → Gaps/risks → Priorities → Actions → Accountable owners → Milestones → Acceptance criteria → Post-improvement evidence → Residual risk assessment.**

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Establish scope and baseline assurance status using consistent units of measurement.
2. Distinguish **control FAIL** from **missing or insufficient evidence** (UNKNOWN).
3. Investigate root causes of gaps and select corresponding treatments.
4. Prioritize backlogs by impact, exploitability, urgency, dependencies, and capacity.
5. Build a multi-phase roadmap with verification milestones, owners, and stage gates.
6. Bind every item to security requirements, tests, evidence, and residual risk.
7. Design dashboards proving **substantive** improvement rather than inflated closed-ticket counts.
8. Set periodic review cadences and update plans when incidents, drift, or architectural changes occur.

### 1.2. Required Deliverables

| Output | Mandatory content | Sufficiency criteria |
| --- | --- | --- |
| `IM-SCOPE` | Scope, security objectives, assets, owners, assumptions | Clear which systems and controls count |
| `IM-BASELINE` | Control inventory, PASS/FAIL/UNKNOWN statuses, evidence, and timestamps | Transparent denominators and data sources |
| `IM-GAPS` | Gap register with causes, impacts, confidence | Distinguishes missing data from failing controls |
| `IM-PRIORITY` | Prioritization rules and decisions for critical gaps | Includes rationale, risk owners, and escalation criteria |
| `IM-ROADMAP` | Workstreams, backlog, milestones, dependencies, resources | Every item has owner, deadline, deliverable, and status |
| `IM-EVIDENCE` | Verification plan and acceptance evidence | Exact artifact/asset, timestamps, tests, and reviewers |
| `IM-METRICS` | Baseline KPIs, targets, and calculation rules | Never equates missing evidence with PASS |
| `IM-REVIEW` | Review cadence, exceptions, residual risk, feedback loop | Defines update triggers and decision-makers |

These codes are **fictional learning deliverable names**; you do not need to create additional files in the module's source repository.

## 2. Fictional Scenario: OrionShop's Assurance Program

**OrionShop** operates an e-commerce platform comprising four services: `account-api`, `order-api`, `payment-webhook`, and `audit-collector`. Services deploy through CI/CD into production. The system serves numerous users, stores order data, receives payment callbacks, uses cloud IAM, and forwards security events to a centralized log store.

Executive leadership asks for a roadmap and evidence within **90 days from program kickoff** raising control attainment over critical risks. Teams cannot freeze all releases for 90 days; changes must still follow change/release assurance processes. Some quick wins can ship fast, yet root-cause remediation and verification must never be replaced by "closing tickets to hit quotas".

### 2.1. Boundaries and Input Assumptions

**Scope:** user access paths into apps, production IAM permissions, webhook authentication, logging, secret management, release artifact assurance, data recovery, and security exceptions across those four services.

**Out of scope for round one:** auditing the payment provider's internal systems, physical data center audits, and replacing the entire cloud platform. These are dependencies and limits to document, not claims they hold zero risk.

**Learning assumptions:**

- Teams have permissions to read control state and deploy changes in authorized test environments.
- Every control obligation has an identified asset and accountable owner.
- All figures and results below are **fictional**; learners must adjust to real organizational policies if applying practically.
- Roadmap dates are measured relative from **D1 (kickoff)** to **D90**, not legal SLAs or default standards.
- Never place real credentials, real customer data, or secrets into exercises or sample evidence.

### 2.2. Business and Assurance Objectives

| ID | Objective | Why it matters |
| --- | --- | --- |
| `OBJ-01` | Customers cannot read/modify orders they do not own | Data confidentiality and integrity |
| `OBJ-02` | Only valid payment callbacks can alter transaction state | Prevents fraud and business discrepancies |
| `OBJ-03` | Production privileges are bounded, verified, and reviewed | Limits blast radius of identity abuse |
| `OBJ-04` | Critical audit logs are collected, protected, and traceable | Detection, investigation, and audits |
| `OBJ-05` | Release artifacts match verified versions and provenance | Reduces supply-chain and deployment drift risks |
| `OBJ-06` | Recoverability and residual-risk governance exist | Ensures resilience and accountability |

Every objective must map to control requirements and **sufficient evidence confirming actual state**.

## 3. Step 1 — Define the Unit of Assessment and Measure Baseline

You cannot build a credible improvement plan without knowing **what is being measured**. "The app passes 80% of controls" is meaningless without control counts, environments, and evaluation rules.

In this exercise, use **12 control obligations**: each obligation is a clearly defined control requirement applied to a production scope. One control deployed across multiple assets could spawn multiple obligations; data is simplified here for clarity.

### 3.1. Baseline Table at D1

| ID | Control obligation / scope | D1 status | Available evidence or gap |
| --- | --- | --- | --- |
| `C-01` | MFA for interactive production administrators | **PASS** | Current IAM inventory and enforcement tests |
| `C-02` | Object authorization in `order-api` | **FAIL** | Negative test confirms reading another owner's order |
| `C-03` | Source and payload authentication on `payment-webhook` | **UNKNOWN** | Lacks end-to-end tests covering all callback paths |
| `C-04` | Idempotency/replay control for payment events | **FAIL** | Integration test found duplicate processing |
| `C-05` | Log forwarding for critical application events | **PASS** | End-to-end synthetic event test in scope |
| `C-06` | Integrity and access protection of audit log store | **UNKNOWN** | Lacks anti-tamper/delete and retention evidence |
| `C-07` | Least privilege on workload IAM roles | **FAIL** | Policy review confirms overly broad write grants |
| `C-08` | Secret rotation for in-scope service accounts | **PASS** | Rotation event and secret version verification |
| `C-09` | Restore capability meeting recovery targets | **UNKNOWN** | Backup jobs exist without proper restore drills |
| `C-10` | Dependency scans on release candidates | **PASS** | Scan report bound to known candidate artifact |
| `C-11` | Artifact digest reconciliation at promotion/deploy | **UNKNOWN** | Missing check matching running image to approved artifact |
| `C-12` | Exception register with owners, expiry, and reviews | **UNKNOWN** | Several legacy exceptions lack verified scope/expiry |

Status definitions:

- **PASS:** appropriate evidence exists at assessment time and control meets acceptance criteria in scope.
- **FAIL:** reliable evidence confirms the control fails requirements.
- **UNKNOWN:** missing or insufficient reliable evidence; **never treated as PASS**.
- **NOT_APPLICABLE:** used only with scope rules and valid decisions; this exercise has **zero** N/A obligations.

### 3.2. Computing Baseline Rates

At D1: **4 PASS**, **3 FAIL**, and **5 UNKNOWN**, totaling **12 obligations**.

- **Evidence coverage** = (validly evaluated PASS + FAIL) / all obligations = `7/12 = 58.33%`.
- **Pass rate within evaluated set** = PASS / (PASS + FAIL) = `4/7 = 57.14%`.
- **Confirmed pass rate across full scope** = PASS / 12 = `4/12 = 33.33%`.
- **Unknown rate** = UNKNOWN / 12 = `5/12 = 41.67%`.

The first three ratios answer distinct questions. Reporting "57% controls pass" without disclosing **5 lacking data** conceals risk. All denominators must bind to the inventory and timestamp D1.

**Learner task:** write a baseline narrative stating clearly what can be asserted, what cannot be asserted, and where additional evidence is needed.

## 4. Step 2 — Identify Meaningful Gaps and Root Causes

A **gap** is the delta between the required assurance state and the evidence-backed current state. Depending on context, a gap may be a technical flaw, a missing control, a weak process, or simply missing **ability to prove compliance**.

### 4.1. Gap Taxonomy

| Type | Description | Example in OrionShop |
| --- | --- | --- |
| `CONTROL_GAP` | Control missing or misbehaving | C-02 broken authorization; C-07 overly broad IAM |
| `EFFECTIVENESS_GAP` | Control/design exists yet execution fails | C-04 duplicate event processing |
| `EVIDENCE_GAP` | Insufficient evidence to confirm status | C-03 lacks end-to-end verification |
| `COVERAGE_GAP` | Collection/checks omit assets, regions, or flows | C-06 logs collected for only one cluster |
| `PROCESS_GAP` | Missing owner, approval, review, or closure criteria | C-12 missing expiry/reviews |
| `TRACEABILITY_GAP` | Evidence not bound to exact release/asset | C-11 missing deployed artifact digest |
| `OPERATING_GAP` | Control worked at snapshot yet unmonitored over period | C-09 lacks restore drill; recovery capability unknown |

Investigation must **separate missing evidence from proven failures**. For C-03, lacking a webhook test does not justify concluding the webhook **isn't authenticating**. The first step is verifying implementation and safely testing; if a control is truly missing, open a matching finding.

### 4.2. Never Confuse Symptoms with Root Causes

Consider C-04 failing duplicate event handling. "Missing an if-statement" may be only a symptom. Check:

- What retry mechanism does the event provider use, and is there a stable message ID?
- Where does order service enforce unique constraints, state-transition guards, and idempotency keys?
- Could race conditions occur when two workers process the same event?
- Do integration tests cover duplicates, out-of-order delivery, and timeouts?
- Did the business state-machine owner define explicit invariants?

The root cause may be **missing non-functional idempotency requirements**, inconsistent transaction design, and absent regression tests—not just one missing code branch.

### 4.3. Root-Cause Analysis Template

| Field | Content |
| --- | --- |
| `gap_id` | Unique ID and scope |
| `observed_failure_or_unknown` | What was seen; what evidence exists or is missing |
| `expected_requirement` | Required target and policy version |
| `risk_scenario` | Assets, actor, path, consequences |
| `root_cause_hypothesis` | Candidate root causes |
| `evidence_to_verify_cause` | Tests, logs, reviews, or configs to collect |
| `contributing_factors` | Processes, permissions, changes, data, skills |
| `confidence` | Certainty of conclusion |
| `corrective_action` | Root fix or risk reduction |
| `preventive_action` | Process/test changes preventing recurrence |

**Learner task:** choose three gaps—C-02, C-04, C-11; document at least two root-cause hypotheses, verification steps, and one preventive action against recurrence for each.

## 5. Step 3 — Build Risk Register and Assess Impact

Not all gaps carry equal impact. Programs must target scenarios capable of severe harm first, rather than prioritizing easy fixes or noisy alerts.

### 5.1. Risk-Scenario Analysis

| Risk ID | Related gap | Scenario requiring governance | Prioritization signals |
| --- | --- | --- | --- |
| `RISK-01` | C-02 | Legitimate user reads another user's order due to missing server object authorization | Public path; customer data; confirmed FAIL |
| `RISK-02` | C-03/C-04 | Forged or duplicate callback corrupts transaction state | Third-party inbound flow; integrity risk |
| `RISK-03` | C-07 | Compromised workload writes to resources beyond its responsibility | Production privileges; blast-radius expansion |
| `RISK-04` | C-06 | Audit logs altered/deleted or dropped undetected | Impacts investigation and compliance; currently UNKNOWN |
| `RISK-05` | C-09 | Backups look successful yet cannot restore on time | Availability risk; missing drill results |
| `RISK-06` | C-11 | Running artifact differs from security-checked artifact | Release/supply-chain and drift risk |
| `RISK-07` | C-12 | Expired exceptions persist unknown to risk owners | Accumulated residual risk and unauthorized decisions |

### 5.2. Prioritization Principles

Weigh evidence-backed factors:

1. **Security and business impact:** confidentiality, integrity, availability, privacy, obligations, and critical data.
2. **Exposure and exploitability:** Internet-facing, privileged access, actual reachability, exploitation signals.
3. **Current status:** confirmed FAIL, critical UNKNOWN, or PASS needing monitoring.
4. **Time sensitivity:** active incidents, imminent releases, expiring exceptions, or degraded controls.
5. **Existing compensating controls:** is there evidence they work within exact scope; what are their failure modes?
6. **Dependencies and fix complexity:** can immediate temporary containment happen; does it require architectural or provider changes?
7. **Data confidence:** critical-asset UNKNOWNs require rapid verification, never assuming safe or guaranteed broken.

Use a qualitative matrix or risk scoring under **organizationally approved methodology**. Never multiply arbitrary High/Medium labels and treat results as real probabilities or financial losses.

### 5.3. Reference Priority Tiers for the Lesson

- **P0 – Immediate action/assessment:** severe active exposure, exposed data, or critical control confirmed FAIL; needs containment/escalation decisions and root-fix plan.
- **P1 – Short-cycle improvement:** critical UNKNOWN control, missing release/audit evidence, or high risk lacking proven compensating controls.
- **P2 – Sustainable improvement:** automation, workflow optimization, anti-recurrence, improving evidence quality.
- **P3 – Monitor/backlog:** lower-impact improvements within the planning horizon, with owners and review triggers.

These are **work queues**, not CVSS labels, mandatory SLAs, or risk-approval authority. An UNKNOWN showing active attack indicators may require P0 before control details are known.

## 6. Step 4 — Define Provable Improvement Targets

Good targets state **risk or assurance outcomes**, not mere activity counts.

| Vague target | Target with evaluation criteria |
| --- | --- |
| "Improve API security" | Prove all inventoried order endpoints enforce server-side object authorization; cross-user/cross-tenant negative tests pass on deployed artifacts |
| "Protect payment webhook" | Tests reject unauthenticated callbacks and mismatched references; idempotency/out-of-order tests pass on defined flows |
| "Improve IAM" | Workload permissions reconcile to resource scopes, over-broad grants removed, periodic reviews active |
| "Ensure backups" | Execute restore drills on controlled test data, measuring RTO/RPO against approved targets |
| "Better release assurance" | Every in-scope release candidate binds SBOM/scans and decisions to artifact digests, verified at deploy |
| "Complete evidence" | 12/12 obligations hold valid evaluated evidence or anomalous states are transparently reported at checkpoint |

### 6.1. 90-Day Case Study Targets

Illustrative targets:

- **T1 – Evidence:** achieve **12/12 obligations with valid evaluations** by D90, zero UNKNOWNs caused by missing collection workflows; results may honestly include PASS or FAIL.
- **T2 – Controls:** target **at least 10/12 verified PASS**; remaining FAILs must have owners, risk assessments, remediation plans/deadlines, or authorized policy decisions.
- **T3 – Critical risks:** C-02 and C-04 remediated or under verified containment with transparent risk decisions; never declare complete while root flaws stay unfixed.
- **T4 – Release traceability:** every artifact in the **pilot release cohort** undergoes digest checks from scan to deployment.
- **T5 – Governance:** every critical finding has an owner, retests, and linked residual risk; exceptions reviewed/time-boxed.
- **T6 – Continuity:** program runs review cadences, dashboards, and change/incident update triggers.

Sponsors/risk owners must **confirm these targets are realistic before execution**. Never pressure teams to alter assessments to hit numbers, and never flip FAIL to PASS via risk acceptance.

### 6.2. Leading and Lagging Indicators

- **Leading indicators:** evidence coverage, share of tasks with acceptance criteria, assigned owners, automation depth, policy reviews, and drill schedules.
- **Lagging indicators:** actual control pass rates, recurring findings, incidents from weak controls, verified remediation times, and lingering exposure.

Both are needed. Measuring scanner runs or merged PRs alone does not tell whether risk dropped.

## 7. Step 5 — Design an Executable Improvement Backlog

A backlog item must describe the **target outcome and proof**, not just "fix IAM" or "check webhook".

### 7.1. Reference Work-Item List

| Work ID | Desired outcome | Links | Priority tier | Primary owner |
| --- | --- | --- | --- | --- |
| `IM-01` | Fix object authorization and retest order endpoints | C-02 / RISK-01 | P0 | Order API lead |
| `IM-02` | Verify and strengthen webhook auth/integrity if needed | C-03 / RISK-02 | P0/P1 per verification | Payment integration lead |
| `IM-03` | Ensure idempotency, state transitions, and negative tests | C-04 / RISK-02 | P0 | Payment integration lead |
| `IM-04` | Scope IAM roles to specific resources, check effective rights | C-07 / RISK-03 | P0 | Cloud IAM owner |
| `IM-05` | Verify audit log integrity, access, and retention | C-06 / RISK-04 | P1 | Security platform |
| `IM-06` | Execute timed restore drill and verify recovered data | C-09 / RISK-05 | P1 | Database/SRE owner |
| `IM-07` | Bind scans and release approvals to actual deployed digests | C-11 / RISK-06 | P0/P1 | CI/CD platform |
| `IM-08` | Standardize exception register, authority, and expiry reviews | C-12 / RISK-07 | P1 | GRC/risk owner |
| `IM-09` | Automate evidence catalog, quality checks, and UNKNOWN reporting | C-01–C-12 | P1/P2 | Security Assurance |
| `IM-10` | Establish control health, drift alerts, and periodic reviews | C-05/C-06/C-08 and new controls | P2 | SRE/Security operations |

**P0/P1 on UNKNOWN items sets verification/decision priority**, without concluding the control failed. If IM-02 reveals verification already exists yet collectors failed to fetch it, the fix targets the evidence pipeline rather than altering the API.

### 7.2. Separating Containment, Remediation, and Prevention

For `IM-01` (authorization):

- **Containment:** restrict exposed access paths within needed scope, heighten detection, or temporarily block features under authorized decisions.
- **Remediation:** fix server-side authorization across all handlers and ownership/tenant edge cases.
- **Verification:** negative tests, code reviews, artifact/deployment evidence, and in-scope bypass checks.
- **Prevention:** add mandatory tests, review guidelines, and threat-model triggers when adding endpoints.
- **Residual risk:** evaluate uninventoried paths, caches, support interfaces, and unverified assumptions.

Containment may need to run before the full 90-day plan is approved. Yet **keep statuses accurate**: containment never equates to "root cause fixed".

## 8. Step 6 — Sequence Dependencies and Design the 90-Day Roadmap

Not everything runs in parallel. IM-09 needs stable inventory/control definitions to automate accurately; release digest checks need unified artifact identities; webhook fixes may depend on clarifying state-machine business rules.

### 8.1. Reference Roadmap

| Phase | Timeframe | Core activities | Exit milestone/criteria |
| --- | --- | --- | --- |
| **G0 – Kickoff and containment** | D1–D14 | Verify scope/evidence; assign owners; contain critical exposure; lock baseline; design tests | **M1:** baseline signed off, P0 risks have plans and deciders |
| **G1 – Fix critical controls** | D15–D35 | IM-01/02/03/04, verify payment callbacks, least privilege; CI/CD digest pilot | **M2:** tests, artifacts, and residual risks logged for critical items |
| **G2 – Close assurance coverage** | D36–D63 | IM-05/06/07/08/09; audit/restore/exceptions; collect missing evidence | **M3:** coverage rises with valid evidence, UNKNOWNs addressed with proof |
| **G3 – Operate, measure, handoff** | D64–D90 | IM-10, dashboards, drills/repeat checks, independent review, process improvements, next-cycle plan | **M4:** evidence pack, KPIs, and risk decisions accepted |

This is a **practice template roadmap**, not a guarantee every team fixes security flaws in 14 or 35 days. Urgent risks never wait for roadmap milestones—follow incident/emergency change policies immediately.

### 8.2. Sub-Milestones and Entry/Exit Decisions

**M1 – Baseline accepted:** asset/control lists locked; 12 obligations owned and statused; critical FAIL/UNKNOWNs triaged; evidence sources and completion criteria agreed.

**M2 – Priority risks treated or governed:** C-02/C-04/C-07 mitigated and/or root-fixed with appropriate verification; C-03 verified; decisions on remaining untreated risks documented.

**M3 – Evidence coverage established:** evidence pipelines for C-06/C-09/C-11/C-12 operate; no PASS claimed on failing tests; remaining gaps owned with deadlines.

**M4 – Program ready for routine operation:** evidence traceable by asset/time/control; dashboards compute accurately; change/release gates and review cadences owned; residual risks reported and decided.

### 8.3. Improvement Loop Diagram

```mermaid
flowchart TD
    A["Baseline: assets, requirements and evidence"] --> B["Gap and risk analysis"]
    B --> C["Prioritize, decide and assign owners"]
    C --> D["Roadmap / backlog / resources"]
    D --> E["Deploy controlled changes"]
    E --> F["Verification on exact scope/artifact"]
    F --> G{"Acceptance criteria met?"}
    G -->|"No"| H["Finding, root cause, continue fixing or risk decision"]
    H --> C
    G -->|"Yes"| I["Update risk register and evidence"]
    I --> J["Assess KPIs, maturity, audit review"]
    J --> K{"New changes, drift or threats?"}
    K -->|"Yes"| B
    K -->|"No"| L["Continue scheduled monitoring and reviews"]
    L --> J
```

Never skip the verification branch. A merged change, green pipeline, or `DONE` ticket does not guarantee security requirements pass.

## 9. Step 7 — Allocating Responsibilities, Decision Authority, and Resources

### 9.1. Reference RACI

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Activity | Security Assurance | Service/Tech owner | SRE/Platform | Risk owner | Sponsor |
| --- | --- | --- | --- | --- | --- |
| Lock scope and baseline | R | C | C | C | A |
| Assess and prioritize risks | R | C | C | A | I |
| Design/implement app remediation | C | A/R | C | I | I |
| Harden IAM/CI/CD/observability | C | C | A/R | I | I |
| Collect evidence and verify | A/R | R per control | R per source | C | I |
| Accept residual risk/exceptions | C | C | C | A/R per authority | I or A if policy mandates |
| Accept program outcomes | R | C | C | C | A |

Real organizations may distribute authority differently. Never use a sample RACI to bypass risk-acceptance policies; real approvers must come from the **organization's authority matrix**.

### 9.2. Capacity Planning and Prioritizing Under Resource Constraints

Suppose a team has two developers, one part-time SRE, and one shared security reviewer. You cannot assume all four dedicate 100% capacity to this program while handling incidents, features, and operations.

Practical approach:

1. Estimate **effort ranges** in person-days per item, separating prep, implementation, testing, review, and evidence.
2. Determine **committable capacity** per phase, accounting for reviews, change windows, and provider coordination.
3. Map dependencies and the **critical path**; avoid starting too many tasks that cannot finish.
4. Reserve buffers for incidents, newly discovered findings, and failed checks.
5. When capacity falls short, **reduce scope via explicit decisions** or adjust targets—never flip FAIL/UNKNOWN to PASS.

For example, if a sprint has 20 available person-days while planned tasks demand 28, the backlog **is unfeasible** regardless of due dates. The sponsor must add resources, split scope, or re-prioritize.

### 9.3. Dependency Management

| Item | Prerequisites | Criteria to advance to acceptance |
| --- | --- | --- |
| IM-01 | Endpoint inventory and ownership model | Code fix deployed, negative tests pass, residual review |
| IM-02/03 | Webhook contract and state-machine rules | Signature/source verification, replay/concurrency tests |
| IM-04 | Workload and actual resource-access inventory | Least-privilege policies with effectiveness tests |
| IM-05 | Log-source inventory and evidence read access | Proof of retention, integrity, source coverage |
| IM-06 | Authorized restore environment, RTO/RPO targets | Restore drill and measured results reviewed |
| IM-07 | Artifact identity and promotion policy | Scan/approval/deploy share exact digest |
| IM-08 | Exception inventory and risk-owner matrix | Scope, expiry, and compensating conditions reviewed |
| IM-09 | Stable ERM and metadata schema | Collectors and quality gates measure exact population |

## 10. Step 8 — Writing Backlog Items with Acceptance Criteria

For consistent assignment, every work item needs at minimum:

- ID, objective, linked service/control/risk/finding.
- Priority level, priority rationale, and action type (containment, remediation, verification, automation).
- Owner, reviewer, and risk-acceptance authority if needed.
- Scope, assumptions, dependencies, effort range, and milestone.
- Behavioral acceptance criteria **that can be verified**.
- Test/evidence sources, collectors, and environments.
- Rollback/contingency if changes carry operational risk.
- Expected residual risk, post-change monitoring, and completion criteria.

### 10.1. Example Work Item

This YAML is an **illustrative example, not a mandatory schema for work-tracking tools**:

```yaml
work_item_id: IM-03
title: Verify and enforce idempotent payment processing
linked_controls: [C-04]
linked_risks: [RISK-02]
category: REMEDIATION_AND_VERIFICATION
priority: P0
status: PLANNED
scope:
  service: payment-webhook
  environment: production
  payment_event_types: [payment_succeeded, payment_failed]
owner:
  implementation: payment-integration-team
  security_review: security-assurance
  risk_decision: payment-risk-owner
dependencies:
  - verified_payment_event_identity
  - documented_order_state_transitions
acceptance_criteria:
  - duplicate_event_has_no_duplicate_business_effect
  - invalid_state_transition_is_rejected
  - concurrent_callbacks_preserve_business_invariants
  - deployed_artifact_matches_verified_build
evidence_required:
  - test_report_duplicate_and_concurrent_cases
  - sanitized_state_transition_log
  - deployment_artifact_digest
  - reviewer_decision_record
risk_followup:
  residual_risk_review_required: true
  reopen_triggers:
    - provider_callback_contract_change
    - new_event_type
```

Never place secrets, real tokens, or real payment data in tasks. Replace sample `owner` and `priority` values with confirmed roles in real projects.

### 10.2. Definition of Done Differs from "Code Finished"

An item like IM-03 qualifies as done only when:

1. Changes match the approved scope.
2. Unit/integration tests cover required cases.
3. Negative and concurrency tests pass on the target build/version.
4. The tested artifact deploys under its matching digest.
5. Controls do not break valid payment flows and have safe rollback plans.
6. Evidence is archived, reviewed, and residual risk updated.
7. Remaining follow-ups or exceptions are transparently documented.

Zero risk is not required, yet closure must never claim more than the evidence supports.

## 11. Step 9 — Designing the Verification Plan and Evidence Matrix

**Post-improvement evidence** must be defined when creating the backlog, not on D90 asking "what screenshots do we need for audit?".

| Work ID | Security claim | Verification activity | Evidence and acceptance criteria |
| --- | --- | --- | --- |
| IM-01 | Only authorized principals read/modify orders | Cross-user/cross-tenant negative tests, endpoint inventory | Test report tied to artifact/scope; zero order data leaks |
| IM-02 | Unauthenticated callbacks never alter payment state | Valid/invalid callback tests on mock/test provider | Validation logs, test cases; state unchanged on invalid input |
| IM-03 | Duplicate/out-of-order callbacks cause no double effect | Replay/concurrency/transaction invariant tests | Test outcomes and referenced DB states |
| IM-04 | Workload IAM stays within required scope | Policy diffs, access analysis, deny tests | IAM snapshot with reviewer, resource scope, and time |
| IM-05 | Audit logs are protected and recoverable/queryable | Write/delete permission checks, retention, and sample events | Policy snapshot, audit trail, and telemetry coverage |
| IM-06 | Restores meet system recovery objectives | Controlled-environment restore drill | Timestamps, volume, integrity, measured RTO/RPO |
| IM-07 | Approved release matches running artifact | Compare SBOM/scan, registry, and deploy digests | Artifact identity chain and mismatch gate |
| IM-08 | Exceptions governed under proper authority | Check owners, scope, expiry, review events | Exception register, approvals, and review decisions |
| IM-09 | Evidence complete per catalog and policy | Check schemas, asset population, staleness | Coverage/quality report showing PASS/FAIL/UNKNOWN |
| IM-10 | Drift and control failures are detected | Synthetic events, collector-loss scenarios | Alerts, triage timestamps, owners, and follow-ups |

### 11.1. Three Evidence Types Never to Conflate

- **Implementation evidence:** features or configurations changed (e.g., updated IAM policy, commits, deployment runs).
- **Effectiveness evidence:** controls achieved objectives in tested scenarios (e.g., user A blocked from order B, duplicate callbacks cause no double impact).
- **Operating evidence:** controls kept working across the period (e.g., audit log forwarding, key rotation health, drift/alerts, exception reviews).

A screenshot of an updated IAM policy is implementation evidence—**it does not prove** effective IAM permissions across all resources or sustained compliance over the quarter.

### 11.2. Conclusion Rules

- `VERIFIED_PASS`: sufficient evidence and tests pass in scope.
- `VERIFIED_FAIL`: reliable evidence confirms the control fails requirements.
- `EVIDENCE_GAP`: insufficient basis to conclude; assign owner and due date.
- `ACCEPTED_DEVIATION`: deviation governed under authorized decision, scope, and expiry; **never converted to technical PASS**.
- `NOT_APPLICABLE`: only with substantiated exclusion rules.

When evidence expires due to a new release, scope shift, or telemetry loss, re-collect or re-evaluate. Never hold permanent PASS from stale tests.

## 12. Step 10 — Managing Residual Risk and Exceptions

An improvement plan often leaves issues **unable to be root-fixed within 90 days**. That does not fail the program, provided transparent decisions govern residual risk.

### 12.1. Post-Containment Risk Example

C-02 reveals an object authorization flaw. The team temporarily restricts an endpoint at the gateway to curb exposure. Post-action:

- The known gateway attack path may be blocked.
- The authorization bug in code still exists.
- Internal paths or similar endpoints may remain unverified.
- Gateway controls could be altered or disabled.
- Root remediation still needs an owner and plan.

Record risk state as **MITIGATION_APPLIED / REMEDIATION_OPEN**, never "FIXED" before root-cause proof. Operating while a deviation remains requires authorized risk-owner/approver review per policy.

### 12.2. Mandatory Risk Decision Fields

| Field | Meaning |
| --- | --- |
| `risk_id`, `finding_id`, `control_id` | Links risk scenario and control |
| `inherent/current/residual_risk` | Assessments using consistent methodology |
| `treatment_status` | Untreated, mitigated, remediated, verified |
| `compensating_controls` | Scope and effectiveness verification |
| `risk_owner`, `approver` | Accountable person and approval authority |
| `decision`, `reason` | Accept, require further fixes, avoid, or other choice |
| `scope`, `accepted_until` | Decision boundaries and expiry |
| `next_review_at`, `reopen_trigger` | Reassessment mechanisms |
| `evidence_refs` | Rationale/evidence backing the decision |
| `treatment_owner`, `due_at` | Root fix work and deadline |

Never use risk acceptance to **erase technical findings**, hide missing evidence, or bypass legal/contractual obligations. Exceptions must be reported as exceptions, even when permitting temporary continued operations.

## 13. Step 11 — Connecting the Plan to Change and Release Assurance

Improvement plans cannot push changes straight to production outside authorized processes. Every impactful item must pass through appropriate **change assurance**.

### 13.1. Pre-Deployment Checkpoints

1. Define scope, assets, risk of change, and risk of delay.
2. Obtain change-type-appropriate approvals and owners.
3. Review code/configs, security requirements, and key tests.
4. Bind artifacts to commits/builds and test results.
5. Prepare rollout, monitoring, stop criteria, and safe rollback plans.
6. Verify in the target environment and archive deployment evidence.
7. Monitor stability, security-control health, and post-change regressions.

During active incidents, emergency changes may streamline bureaucracy **per policy** while still preserving decisions, evidence, and post-change reviews. Never cite the "90-day improvement program" to skip change approvals.

### 13.2. Release Gates for Critical Items

If IM-01 is fixed on a branch while production runs an old artifact, there is no real remediation proof yet. Require:

- Exact build ID and commit/artifact digest.
- Security regression tests run on the intended artifact.
- Release decision bound to version/digest.
- Post-rollout deployed-digest and test/health verification.
- Traceability from release to threats/findings/risks and closure decisions.

Rebuilding an artifact post-scan requires re-generating or reconciling evidence; never reuse another artifact's gate pass just because the version string matches.

## 14. Step 12 — Designing Dashboards Measuring Real Outcomes

### 14.1. Minimum KPIs

| KPI | Formula/definition | Source |
| --- | --- | --- |
| `evidence_coverage` | Obligations with valid assessments / total in-scope obligations | Evidence catalog + inventory |
| `confirmed_pass_rate` | Verified PASS count / total in-scope obligations | Assessment results |
| `assessed_pass_rate` | PASS / (PASS + FAIL), **shown alongside coverage** | Assessment results |
| `unknown_count` | Obligations lacking suitable evidence | Evidence gap register |
| `high_risk_open` | Open High/Critical risks lacking appropriate treatment/decisions | Risk register |
| `verified_remediation_rate` | Work items with PASS verification / items due for verification | Backlog + test refs |
| `mean_time_to_verify` | Elapsed time from deploy to evidence-backed verification | Change/deploy/verification events |
| `exception_expiry` | Expired exceptions or those nearing review | Exception register |
| `release_binding_coverage` | Cohort artifacts with matching scan/approval/deploy digests / total cohort artifacts | CI/CD + registry + deployment |
| `control_health_coverage` | Operating controls with valid monitoring / total requiring monitoring | Telemetry inventory |
| `recurrence_rate` | Recurring findings / cohort findings per policy | Findings and history |

Never treat "Done" task counts as risk-reduction metrics. Closing a task might only mean writing a report, not proving a control works.

### 14.2. Baseline and D90 Target Dashboard

| Metric | D1 (fictional) | D90 target (reference) |
| --- | ---: | --- |
| In-scope control obligations | 12 | 12, unless scope changes with approval |
| Verified PASS | 4 | At least 10 |
| Confirmed FAIL | 3 | Strive to reduce; remaining FAILs hold risk dispositions |
| UNKNOWN | 5 | 0 in measured cohort, with valid evidence |
| Evidence coverage | 7/12 = 58.33% | 12/12 = 100% |
| Full-scope confirmed pass | 4/12 = 33.33% | At least 10/12 = 83.33% |
| Release binding pilot | Unproven | Verify all artifacts in pilot cohort |

**Never hit targets by manipulating numbers.** If D90 reaches 10 PASS and 2 FAIL, evidence coverage can still hit 100%, while both FAILs appear openly with risk owners and plans. If inventory grows from 12 to 15 obligations, report both original cohort and current full-scope results—never silently freeze the denominator at 12.

### 14.3. Aggregation Query Example (PostgreSQL)

Suppose `control_assessments` stores **one current assessment row per obligation** in `scope_id`, where `assessment_status` accepts only `PASS`, `FAIL`, or `UNKNOWN`. Compute:

```sql
SELECT
    COUNT(*) AS total_obligations,
    COUNT(*) FILTER (WHERE assessment_status = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE assessment_status = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE assessment_status = 'UNKNOWN') AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE assessment_status IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS evidence_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE assessment_status = 'PASS'
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS confirmed_pass_pct
FROM control_assessments
WHERE scope_id = 'ORIONSHOP-PROD-D1';
```

This query works only if the table covers the **entire inventory**, all assessments remain valid, and zero duplicates exist. If missing obligations lack rows, the denominator shrinks; use a **LEFT JOIN from the obligation inventory** to catch unassessed items, or enforce creating UNKNOWN rows for every obligation.

For historical reporting, query snapshots/events as of that date; never reconstruct past periods from updated current rows.

## 15. Step 13 — Establishing Governance Cadence and Escalation Mechanisms

Not every item needs daily executive review. Programs need appropriately tiered meetings with clear decision agendas:

| Cadence | Participants | Key questions | Output |
| --- | --- | --- | --- |
| Daily while P0s exist | Service/SRE/Security | Any active exposures or urgent blockers? | Containment, escalation, and progress decisions |
| Weekly | Program owner, workstream owners | Are items hitting milestones and acceptance criteria? | Updated backlog, dependencies, actions |
| At milestones M1–M4 | Sponsor, risk owner, assurance reviewer | Is data/evidence sufficient to advance phases? | Go/rework/adjust decisions, risk dispositions |
| Operational cadence post-D90 | GRC/Security Assurance, control owners | Any stale evidence, drift, exceptions, new risks? | New baseline and next-period plan |

Illustrative **escalation triggers**:

- Finding shows active exploitation or ongoing data impact.
- Critical control FAILS without adequate containment within organizational timeframes.
- Unable to verify core security control before a critical release/decision.
- Exception expires, compensating-control monitoring fails, or owner cannot decide.
- Scope drifts, major architectural shifts arise, or capacity falls short of targets.
- Remediation causes regressions or uncovers severe new risks.

Never wait for monthly reports to handle urgent incidents. Invoke incident response / change assurance per policy when needed.

## 16. Step 14 — Preparing Evidence Packs and Acceptance Decisions

### 16.1. Minimum Evidence Pack per Milestone

| Milestone | Minimum evidence | Reviewer |
| --- | --- | --- |
| M1 | Inventory/ERM, D1 status, gap/risk registers, stakeholder approvals | Program owner + risk owner |
| M2 | Change/deploy records, test results, IAM/authz/webhook evidence, residual risk | Technical owner + Security Assurance |
| M3 | Audit/restore/release evidence, exception register, coverage report, review findings | Control owners + GRC |
| M4 | Before/after KPIs, verification pack, unresolved risks, dashboards, ownership & cadence | Program owner, risk owner, sponsor |

Retain **versions, timestamps, asset identities, tools/sources, reviewers, and digests/references** as appropriate. Evidence must stand on its own without relying on project members' memories.

### 16.2. Overall Acceptance Criteria

The plan qualifies as **having executed an evidence-backed improvement program** when:

1. Scope is clear and baselines remain preserved for historical comparison.
2. Prioritized backlogs and targets carry owners, dependencies, capacity, and decisions.
3. Every "improved" claim binds to trustworthy tests or live state.
4. KPIs compute from inventory without dropping missing-data items from denominators.
5. Untreated risks and exceptions are disclosed with owners and review triggers.
6. Approvers can trace changes, evidence, and decisions throughout the period.
7. Continuous assurance mechanisms keep operating beyond the roadmap end date.

**Note:** accepting **a plan** differs from accepting **improvement outcomes**. Having an unexecuted roadmap proves only planning adequacy—not passing controls or reduced risk.

## 17. Mid-Term Change Scenario: New Risk at D40

By **D40**, the team has verified the webhook fix and is deploying the evidence catalog. A credible security advisory discloses a critical vulnerability in an `order-api` dependency; production artifacts likely carry the affected version, yet exploit paths and actual exposure remain unclear.

Teams often fall into two traps: ignoring it because it is "not on the 90-day roadmap", or halting all ongoing work into uncoordinated chaos. The right response is **evidence-backed reassessment and decision-making**.

### 17.1. Change-Handling Exercise

1. Locate deployed artifact digests, dependency snapshots/SBOMs, versions, and asset scope.
2. Confirm whether the flaw applies to runtime dependencies and versions, not just the current branch.
3. Analyze exploit paths, exposure, impact, existing controls, and exploitation signals.
4. Open a risk/finding or incident per workflow as appropriate; decide priority and containment.
5. Check capacity, M3/M4 milestones, and dependencies; propose an **authorized roadmap adjustment**.
6. Upon fixing, record artifacts, scans, deployed digests, tests/verification, and residual risk.
7. Log the **rationale for plan changes**; never erase baselines or rewrite history to claim "still on schedule".

### 17.2. Example Roadmap Adjustment Decision

| Before D40 | Post-assessment adjustment | Evidence and decider |
| --- | --- | --- |
| IM-09 advanced evidence automation in D36–D63 | Defer lower-risk reporting features temporarily | Program owner and sponsor confirm trade-off |
| IM-07 artifact binding pilot | Prioritize verifying exact affected artifacts | CI/CD digests, SBOM, deployment inventory |
| No CVE-related work item | Open dedicated work item and risk record | Security triage, risk owner, finding ID |
| Initial D90 targets | Reassess if capacity insufficient; keep reporting targets transparently | Decision record and metric definition version |

Depending on investigation results, an emergency patch may be unnecessary if credible evidence proves the flaw is inapplicable at runtime. Even then, record **why it is inapplicable**, confidence level, and reassessment triggers.

## 18. Anti-Patterns in Improvement Planning

**1. Building roadmaps from ideas instead of evidence.** Long plans ignoring which controls actually fail and why. Start from inventories, gap registers, and risk scenarios.

**2. Treating UNKNOWN as PASS.** Missing data creates a fake green dashboard. Keep UNKNOWN and assign owners to collect evidence.

**3. Chasing closed-ticket counts.** Merged PRs or deployed changes do not equal effective controls. Require verification evidence.

**4. Fixing symptoms only.** A WAF rule blocks temporarily while the authorization bug persists. Separate containment, root fixes, prevention, and residual risk.

**5. Marking everything P0.** Lack of prioritization and capacity modeling scatters team focus. Use risk scenarios, urgency, and dependencies.

**6. Assigning vague owners.** Tasks assigned to "security team" leave nobody accountable. Every item needs an implementation owner and reviewer/decision owner.

**7. Setting due dates disconnected from capacity.** Plans ignore reviews, tests, change windows, and buffers. Perform capacity planning and manage critical paths.

**8. Editing baselines to hide progress gaps.** Dropping controls from denominators inflates pass rates artificially. Version scopes and report both legacy and new cohorts.

**9. Treating policy documents as deployment proof.** Having an MFA or logging policy does not prove production enforcement. Collect runtime evidence.

**10. Accepting risk by silence.** Missing risk owners, expiries, compensating controls, or reviews. Enforce authorized decision workflows.

**11. Testing only staging and concluding production is safe.** Bind exact artifacts/deployed digests and test in target environments.

**12. Ending the project and stopping monitoring.** Drift, new CVEs, and changes erode assurance. Establish review cadences and reassessment triggers.

## 19. Final Submission Exercise: Your 90-Day Improvement Plan

Based on baseline table C-01–C-12, build **a feasible plan**. Outputs can be tables, documents, or simulated dashboards without running real systems.

### 19.1. Mandatory Requirements

1. **Write scope:** specify assets, control types, environments, stakeholders, and exclusions.
2. **Calculate baseline:** provide PASS/FAIL/UNKNOWN/total counts and at least three KPIs with accurate denominators.
3. **Analyze gaps:** for every FAIL/UNKNOWN control, note evidence sources, causes to verify, and risk scenarios.
4. **Prioritize:** list at least **six work items** with prioritization methodology, owners, and escalation triggers.
5. **Roadmap:** divide 90 days into phases and milestones with dependencies and resource capacity.
6. **Verification:** every work item requires at least one acceptance criterion and one expected evidence ref.
7. **Residual risk:** identify at least two items unlikely to be root-fixed within the period and govern them transparently.
8. **KPIs:** report baseline, targets, measurement checkpoints, and rules handling UNKNOWN/FAIL.
9. **Change management:** explain handling the unexpected D40 event without losing plan history.
10. **Handoff:** describe continuous monitoring mechanisms and post-D90 accountability.

### 19.2. Work-Assignment Table Template to Complete

| Item | Gap/risk | Outcome | Priority | Owner | Dependency | Milestone | Acceptance test | Evidence | Residual risk |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `IM-…` | `C-… / RISK-…` | … | … | … | … | … | … | … | … |

Never enter targets like "100% secure". Targets require boundaries and verification methods; insufficient evidence must appear as a **governance state requiring resolution**.

### 19.3. Submission Grading Rubric

| Criterion | Illustrative weight | Characteristics of strong work |
| --- | ---: | --- |
| Auditable scope and baseline | 15% | Accurate inventory, denominators, and disclosed statuses |
| Gap/risk and root-cause analysis | 20% | Separates FAIL/UNKNOWN, well-grounded risk scenarios |
| Prioritization and feasibility | 15% | Clear rationale, owners, capacity, dependencies |
| Roadmap and milestones | 15% | Deliverables, stage gates, and contingencies |
| Verification/evidence/residual risk | 25% | Claims/tests/evidence tied to outcomes; authorized risk acceptance |
| KPIs, reviews, and handoff | 10% | Measures real quality, ready for post-D90 tracking |

Weights are **practice grading criteria only**, not mandatory thresholds from standards or organizations.

## 20. Suggested Answers and Key Decisions

An acceptable approach:

- **Week 1:** confirm 12 obligations, note 3 FAILs and 5 UNKNOWNs; open C-02/C-04/C-07 risks, check for attack signs, apply containment as needed.
- **Post-triage:** verify C-03; do not blindly rewrite webhook if controls already pass, yet add tests/evidence where missing; prioritize fixing C-02/C-04.
- **Engineering phase:** narrow C-07 rights with impact checks; add regression tests and pipeline change controls.
- **Evidence phase:** verify C-06 audit integrity; run C-09 restore drill; enforce C-11 release identities and review C-12 exceptions.
- **Before D90:** lock coverage reports, archived evidence, open risks, control effectiveness, and next-cycle plans without altering D1 figures.
- **Throughout period:** process new findings via risk-based triage, adjust roadmaps via versioned decisions.

If a team reaches D90 at **11 PASS, 1 FAIL, 0 UNKNOWN**, coverage is `12/12=100%` and confirmed pass rate is `11/12=91.67%`. Yet whether the outcome is **accepted** depends on the remaining FAIL's criticality, risk handling, policy rules, and evidence. High numbers never replace authorized decisions.

Conversely, if a team reports **7 PASS, 0 FAIL, 5 UNKNOWN** after skipping hard controls, that is not better than baseline just because zero FAILs appear. **Actual coverage remains 7/12 with 5 UNKNOWN**; seeing no violations does not prove the remaining controls pass.

### 20.1. Self-Check Questions

- What evidence proves a control **operates effectively**, rather than merely having a setting turned on?
- When an UNKNOWN item turns FAIL upon testing, did the program worsen or did visibility improve?
- If a P0 work item stalls due to capacity, who holds authority to adjust targets and risk treatment?
- When D90 targets change, how do you preserve comparability with the D1 baseline?
- Can you close a remediation ticket while keeping a risk/finding open? When?
- Why must audit evidence, test results, release digests, and residual risks be saved alongside decision history?
- What must continue operating from D91 onward so improvements do not erode?

---

**Remember:** Improvement planning in Security Assurance turns **evidence-backed current state and understood risks** into **prioritized, owned, resourced, milestone-driven, verified work with continuous governance**. A plan's value lies not in crossed-off tasks, but in proving where controls genuinely improved, what residual risks remain, and how the organization will keep detecting and fixing new deviations.

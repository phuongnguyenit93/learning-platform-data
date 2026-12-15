# Action Plan in Remediation: From Security Findings to Evidence-Backed Fixes

An audit discovered that a cloud administrator group had overly broad access permissions. The engineering team opened a ticket "reduce IAM permissions" and set its status to *In progress*. Three weeks later, the ticket was closed with the note "configuration adjusted." However, a service account still retained the old permissions, the application depending on those permissions was never tested, and no one confirmed that the original risk was reduced. **Having a ticket and making a change does not mean remediation is complete.**

An **action plan** (remediation action plan) is a structured plan that converts an **identified finding, control gap, or risk** into owned actions with execution order, resources, deadlines, safety conditions, acceptance criteria, and verification evidence. A good action plan specifies **what must change, why, who is accountable, when, what it depends on, how success is proven, and what to do if the plan fails**.

In the **Remediation** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the action plan bridges risk assessment, security controls, testing, auditing, and finding resolution. The goal of an assurance program is not merely increasing ticket closure rates, but **demonstrating that deficiencies affecting security objectives have been remediated or transparently risk-governed** throughout development and operations.

After this lesson, learners can build risk-based remediation action plans, conduct root cause analysis, break down work and define accountability, establish testable completion criteria, manage dependencies and compensating controls, collect retest evidence, report progress, and close findings on solid grounds.

## 1. Role of the Action Plan in the Remediation Lifecycle

A security issue may be detected via penetration testing, configuration review, threat modeling, vulnerability scanning, incident response, auditing, compliance review, vendor assessment, or user reports. These sources express findings differently, yet all must turn an **initial observation** into a **tracked treatment decision**.

~~~mermaid
flowchart TD
    A["Detection source: audit / scan / incident / review"] --> B["Verify finding and impact scope"]
    B --> C["Assess risk, obligations, and priority"]
    C --> D["Root cause analysis"]
    D --> E["Design action plan + accountability + milestones"]
    E --> F["Interim mitigation and controlled changes"]
    F --> G["Execute actions and record evidence"]
    G --> H["Independent retest against criteria"]
    H --> I{"Root cause and risk addressed?"}
    I -->|No| J["Reopen finding / adjust plan"]
    J --> E
    I -->|Yes| K["Owner sign-off, store evidence, close"]
    K --> L["Monitor recurrence and improve controls"]
~~~

### Distinguishing Related Records

| Record | What Role Does It Play? | Do Not Confuse With |
|---|---|---|
| **Finding / issue record** | Records the nonconformity, observed condition, evidence, impact, and scope. | Actions already taken or the detailed plan. |
| **Risk assessment** | Evaluates threat scenarios, impact, likelihood, pre- and post-treatment risk. | The answer to "is it fixed?" if unverified. |
| **Action plan** | Describes **specific steps** to reduce/eliminate the issue, owners, schedule, verification conditions. | A ticket containing only a task title and deadline. |
| **Corrective action** | Addresses the cause of the nonconformity to prevent recurrence within scope. | Fixing immediate symptoms without resolving the root cause. |
| **Containment / mitigation** | Reduces exposure while a thorough fix is not yet in place. | Evidence that the original control is functioning properly. |
| **Compensating control** | Alternative measure reducing risk for an unmet objective. | Automatically approved exception or PASS on the original control test. |
| **Exception / risk acceptance** | Governance decision on residual risk within specific authority and duration. | Certification of compliance with legal or contractual obligations. |
| **Change record / deployment** | Records technical changes, approvals, deployment, outcomes, and rollback. | Independent retesting that the finding is resolved across all targets. |
| **Retest / closure record** | Proves fix criteria are met, attaching approvals and evidence. | A "done" comment from the self-implementer. |

The action plan can reference these records by stable IDs; there is no need to cram all raw data into one ticket. Maintain **traceability** from a finding closure decision back to the original requirement and the latest verification evidence.

## 2. When Is a Finding Ready for an Action Plan?

Weak inputs lead to hard-to-execute plans. Before assigning work, confirm the finding genuinely exists and has clear scope.

### 2.1. Minimum Input Fields of a Finding

| Attribute | Verification Question | Example |
|---|---|---|
| **Finding ID and source** | Who detected it, when, and by what method? | F-IAM-017 from quarterly access review. |
| **Requirement/control ID** | Which expected criterion is not met? | IAM-PRIV-01: privileged roles follow least privilege. |
| **Actual observation** | Which config/behavior violates it, with retrievable evidence? | Wildcard action role on 4 principals. |
| **Asset and owner** | Which account, cluster, service, region, data, and accountable person? | Production cloud account A, payment service. |
| **Timeframe** | Is the finding a point-in-time snapshot or period-based? | Snapshot on day T and prior month grant history. |
| **Risk scenario** | What damage can occur if left unaddressed? | Compromised credential leads to out-of-scope operations. |
| **Impact and priority** | Data sensitivity, exposure, exploitability, and priority level? | High risk because account has production write access. |
| **Confidence level** | Is data sufficient to conclude FAIL or only INCONCLUSIVE? | Scanner flags suspicion, no runtime test yet. |
| **Items needing further check** | Out-of-scope assets, bypass paths, or missing evidence? | Newly created service account not yet reconciled. |

### 2.2. Do Not Turn "Missing Evidence" into "Confirmed Misconfiguration"

Suppose a scanner lacks permission to read one region. The assessment verdict for that region's configuration may be **INCONCLUSIVE**. The initial action plan needs to fix collector permissions and verify state, rather than asserting "logging is disabled" without data.

Conversely, if evidence shows logs are not reaching the SIEM, there is grounds to open pipeline remediation. **Distinguishing technical issues from evidence gaps** helps select the right action and avoid wasting resources.

### 2.3. Preserve Sources and Versions

Link to raw evidence, asset inventories, policies, and timestamped test results. If a scan report is updated or finding severity changes, preserve versions and rationale. Avoid pointing to "latest.csv" because its contents may change before an auditor verifies it.

## 3. From Finding to Measurable Problem Statement

Plans often fail when the problem is stated vaguely: "improve logging," "increase cloud security," "review access permissions." Every action plan should start with a **problem statement** describing **current condition, expected condition, gap, and impact**.

Example:

> "Across 12 in-scope production accounts, 3 accounts fail to forward control-plane audit events to the central log store. This violates control LOG-COV-01 and degrades IAM change investigation capability. Of the 3 accounts, 1 lacks connector permissions and 2 have misconfigured routing rules. The remediation target is for every account in the inventory to deliver synthetic events to the destination and for the pipeline to alert if transport fails."

### 3.1. Writing Success Objectives with SMART

A useful objective is typically:

- **Specific:** states exact controls, assets, and capabilities to achieve.
- **Measurable:** defines clear tests, thresholds, and evidence.
- **Achievable:** grounded in technical/resource capacity, without lowering safety standards just to pass easily.
- **Relevant:** tied to risk and security objectives, not merely cosmetic changes.
- **Time-bound:** has deadlines and checkpoints meeting risk tolerance/applicable obligations.

**Do not write:** "Fix IAM issues as soon as possible."

**Do write:** "Before the milestone approved by the risk owner, remove out-of-scope write permissions from the 4 principals in finding F-IAM-017; re-verify effective permissions and application access across all principals; test that unauthorized operations are denied and legitimate business flows are uninterrupted; retain test runs, policy versions, and reviewer sign-off."

### 3.2. Define Acceptance Criteria Independently of Actions

"Downgrade library version," "enable WAF rule," "open PR," or "merge config" are merely **actions**. Acceptance criteria must describe **observable outcomes**:

- All affected assets have the fix applied.
- Attack paths/faulty conditions are tested and eliminated, or risk is reduced per target.
- Security controls remain operational without unacceptable business errors.
- Evidence includes source, timestamp, scope, and reviewer.
- No unresolved exceptions remain outside approved decisions.

Do not define closure criteria by the ticket moving to "Resolved."

## 4. Root Cause Analysis (RCA)

**Root Cause Analysis (RCA)** shifts effort from fixing symptoms to preventing recurrence. A finding can have multiple causes spanning code, architecture, process, people, permissions, or tooling.

### 4.1. Evidence-Checked 5 Whys Technique

Example: "A production object storage bucket is publicly accessible against policy."

| Question | Preliminary Answer | Evidence to Verify |
|---|---|---|
| Why is the bucket public? | Policy permits anonymous principals to read certain objects. | Effective bucket policy, access-control configuration. |
| Why was that policy applied? | Deployment pipeline used an outdated template. | IaC commit, deployment history, template version. |
| Why is the outdated template still used? | Repository does not enforce organization policy checks. | CI/CD configuration, PR history, policy tests. |
| Why didn't detective controls stop it? | Posture rule scans buckets weekly; alerts do not reach the owner. | Scanner schedule, alert routing, ticket timeline. |
| Why did no owner pick it up? | Inventory lacks mapping between buckets and service owners. | Asset inventory, ownership register. |

A reasonable conclusion is typically **multi-causal**: wrong policy, missing pre-deploy guardrails, slow detection, and ownership gaps. A plan that only alters the bucket policy today fixes the symptom, while similar buckets will appear on the next deploy.

**Warning:** 5 Whys is not proof of causation. Each "why" is a hypothesis needing tests or authoritative sources. Stop once you find actionable causes explaining the path to failure; do not force a linear chain when reality branches.

### 4.2. Common Cause Categories

- **Design:** missing trust boundaries, security requirements, or proper enforcement mechanisms.
- **Configuration:** drift, wrong policy, insecure defaults, manual out-of-band changes outside IaC.
- **Development:** missing validation, reviews, tests, dependency/secret management.
- **Operations:** missing owner, patch schedule, offboarding, change gate, runbooks.
- **Observability:** missing telemetry, wrong alert routing, lack of end-to-end testing.
- **Governance:** ambiguous authority, missing risk thresholds, prolonged exceptions, missing vendor evidence.
- **Dependencies:** product lacks feature support, vendor slow to patch, unclear subprocessor chain.

A mature action plan typically includes **quick containment**, **permanent technical fix**, **systemic preventive action**, and **verification**; four separate tickets are not mandatory, but tracking must remain clear.

## 5. Risk-Based Prioritization, Not Just Severity Labels

Scanner or audit severity is an input, not the whole decision. Consider **business impact, exploitability, exposure, data sensitivity, compensating controls, legal/contractual constraints, and duration of risk existence**.

### 5.1. Illustrative Priority Scale

| Situation | Example | Prioritization Approach |
|---|---|---|
| **Ongoing threat or signs of compromise** | Production credential leaked and being used without authorization. | Trigger incident response/containment immediately per playbook; run consequence and root-cause action plans in parallel. |
| **Severe easily exploitable risk** | Authorization flaw on a public API holding sensitive data. | High priority, reduce exposure immediately, set deadline from risk policy and applicable obligations. |
| **Vulnerability with constrained exploitation conditions** | Flaw in internal service with segmentation and tight permissions. | Assess real exposure, schedule patching, and test attack path. |
| **Process nonconformity** | Delayed access review on a low-privilege account group. | Assign owner, verify scope, assess impact, and set appropriate deadline. |
| **Evidence gap** | Unable to prove logging on a few accounts because collector lacks permissions. | Fix evidence path quickly to determine control state; do not self-report safe. |
| **Time-bound external requirement** | Contract mandates remediation within a specific timeframe. | Track both risk level and obligation simultaneously; escalate if unreachable. |

**There is no universal remediation SLA** for every organization or framework. Plan milestones must derive from approved policies, risk appetite, legal/contractual requirements, operational capacity, and real facts. A hard-to-meet deadline is no excuse to quietly lower severity.

### 5.2. Risk Ranking Formulas Are Decision Aids Only

Organizations may use internal scoring systems combining criticality, exposure, exploitability, likelihood, and impact. However, do not add/subtract vague points and treat the number as objective truth. Record **per-factor rationale** and authorized override mechanisms for cases like active attacks, highly sensitive data, or mandatory obligations.

### 5.3. Separate Three Deadlines

- **Mitigation deadline:** when interim exposure must be reduced.
- **Permanent remediation deadline:** when the root cause must be fixed.
- **Evidence/retest deadline:** when verification evidence must be completed and reviewed.

A change deployed before the deadline but not yet retested does not automatically reach **Verified Closed**.

## 6. Choosing Treatment Options and Authority Boundaries

A finding may be addressed via multiple decisions with varying levels of assurance:

| Option | Example | Required Evidence |
|---|---|---|
| **Remediate / fix** | Patch code flaw, revoke permissions, change configuration. | Source diff/change record, deploy evidence, original control test passes. |
| **Temporary mitigate** | WAF, segmentation, disable endpoint, limit data. | Interim measure test, monitoring, and plan for thorough fix. |
| **Avoid** | Retire feature or decommission risk-generating asset. | Proof access path closed, dependencies off, data deleted/governed. |
| **Transfer/share partial risk** | Support contract, insurance, or vendor assignment. | Responsibility split and real capability; security accountability does not vanish. |
| **Accept under authority** | Continue operating a time-bound internal exception. | Risk assessment, owner, approval, conditions, expiry, and monitoring. |
| **Investigate further** | Scan finding may be false positive or lacks evidence. | Supplemental testing, data, and justified decision. |

**Risk acceptance is not equivalent to successful remediation.** If a finding persists while risk is accepted, close/transition it via governance with a label distinct from **Verified Fixed**. Clearly preserve **whether the original control is satisfied**. Internal risk acceptance does not automatically waive laws, contracts, or external assessment program rules.

## 7. Breaking the Action Plan into Executable Work Packages

A large plan should split into independent **work packages** or action items with clear deliverables and owners. Each action should be small enough to observe progress without fragmenting so much that acceptance becomes disconnected from the security objective.

### 7.1. Minimum Fields for Each Action

| Field | Meaning | Example |
|---|---|---|
| **action_id** | Unique ID linked to finding and parent plan. | ACT-IAM-017-02. |
| **action_type** | Containment, corrective, preventive, detection, verification. | Corrective. |
| **owner** | Person/team accountable for execution, not a "general observer." | Platform IAM Engineer. |
| **accountable** | Person ultimately accountable for outcome and resources. | Identity Security Owner. |
| **scope** | Affected assets, accounts, regions, repos, data, or roles. | 4 production principals. |
| **task / deliverable** | Specific action and expected output. | Narrow wildcard actions per role mapping. |
| **dependencies** | Prerequisite work and rationale. | Effective permissions inventory finalized. |
| **deadline and milestone** | Concrete, verifiable checkpoints. | PR approved, staged deploy, production deploy, retest. |
| **acceptance criteria** | Passing conditions with measurement method. | No out-of-scope privileges remain; business smoke test PASSES. |
| **evidence required** | Files, run IDs, queries, changes, logs, and reviewer links to collect. | Effective policy export + allow/deny tests. |
| **status and blocker** | Rule-governed status, delay reasons, and escalation. | BLOCKED_BY_VENDOR or TESTING. |
| **rollback/contingency** | How to respond if change causes unacceptable failures. | Controlled restore of prior policy while maintaining mitigation. |

### 7.2. Classifying Actions by Purpose

~~~text
Finding F-017
  ├─ ACT-01: reduce risk immediately (containment)
  ├─ ACT-02: fix config/code within affected scope
  ├─ ACT-03: address systemic cause in pipeline/policy
  ├─ ACT-04: improve detection/monitoring for recurrence
  └─ ACT-05: independent retest and closure sign-off
~~~

If one action addresses multiple findings, create a clear **many-to-many** relationship: one PR might fix three bugs, yet each finding requires evidence that its own criteria are met. Do not auto-close all three simply because the PR merged.

### 7.3. Outcome-Based Action Plan Model

**Good deliverable:** "Automated policy gate rejects non-whitelisted public object storage configurations, with passing positive/negative tests for production templates."

**Weak deliverable:** "Did more security testing."

The difference lies in specifying an **observable state** and **verification method**, not employee hours spent.

## 8. Establishing Ownership, RACI, and Approval Authority

Plans must not just read "Assigned to DevOps." Implementers may leave or change teams, yet an **accountable owner** remains responsible for the outcome until the finding is closed or addressed through an appropriate risk decision.

| Activity | Responsible (Executes) | Accountable (Answers for) | Consulted | Informed |
|---|---|---|---|---|
| Verify finding and scope | Security Analyst / Assessor | Control Owner | System Owner | Risk/Compliance |
| Conduct RCA | Engineering / Platform Team | Service Owner | Security, SRE | Audit/Risk |
| Set priority and deadlines | Risk / Security | Business Risk Owner per authority | Legal/Compliance when needed | Engineering |
| Design and deploy fix | Engineering Owner | Service Owner | Security, Data Owner | Operations |
| Approve production change | Change Authority per process | Change/Service Owner | Security, Incident Lead when needed | Stakeholders |
| Independent check / retest | Security Assurance / Qualified Reviewer | Control/Assurance Owner | Engineering | Risk Owner |
| Accept residual risk | Delegate per risk policy | Risk Owner | Security/Legal/Compliance | Audit |
| Close finding | Issue/Assurance Owner per policy | Control Owner / Risk Governance | Reviewer | Reporting stakeholders |

This matrix is illustrative. Real structures vary by organization, yet avoid having one individual **create the issue, fix it, test it, and approve closure** on risks requiring independence.

### 8.1. Owner and Assignee Are Not the Same

- **Assignee:** performs the technical task; may rotate across shifts or teams.
- **Action owner:** accountable for driving the action to acceptance criteria.
- **Finding owner:** ensures all actions and evidence resolve the finding.
- **Risk owner:** holds authority to accept or require reduction of residual risk.
- **Verifier:** checks evidence and retest results, not merely confirming ticket updates.

For cross-team findings, appoint one accountable focal point while splitting actions with distinct owners; avoid "everyone is responsible," which leaves no one empowered to clear blockers.

## 9. Sequencing Dependencies, Milestones, and Critical Path

Many plans stall because steps are ordered incorrectly. For example, an existing IAM role cannot be revoked before dependent applications are updated, nor can post-migration data integrity be checked without a reconciliation source.

~~~mermaid
flowchart LR
    A["A1: Lock current assets and permissions"] --> B["A2: Design least-privilege policy"]
    B --> C["A3: Test staging compatibility"]
    C --> D["A4: Deploy canary"]
    D --> E["A5: Rollout production"]
    E --> F["A6: Retest IAM effectiveness"]
    F --> G["A7: Sign-off and close finding"]
    A --> H["A0: Immediate exposure reduction"]
    H -.-> E
    I["A8: Add preventive policy-as-code"] --> G
~~~

**Dependencies** are relationships that must finish before subsequent actions are safe or feasible, not merely a reference list. The plan should record:

- **Predecessor** and **condition** ("A3 PASSES payment flows" before "A4 deploy").
- Required time/resources, owner, deployment schedule.
- **Blockers:** vendor, change window, test environment, governance freeze, approval, data, or staffing.
- **Critical path:** the chain determining the true deadline.
- **Fallback:** if a predecessor slips, can scope be reduced, mitigation extended, or an alternative option requested under authority?
- **Independent gates:** completed work that is unverified does not automatically unlock high-risk deployment steps.

### 9.1. Avoiding Forever-90%-Done Progress

A "90%" task without deliverables drags on easily. Use verifiable milestones such as "PR merged," "staging tests PASS," "production deployed," "control rechecked," and "closure approved." Track work **not yet meeting acceptance**, not just hours spent.

### 9.2. Tying Plans into Change Management

Changes to firewalls, IAM, database schemas, or routing can cause outages. Action plans should reference change records, planned windows, approvals, pre-deploy tests, rollbacks, and communication plans. A "security fix" that breaks a critical application creates a new risk needing assessment.

## 10. Mitigation, Compensating Controls, and Interim Exceptions

Many issues cannot be fixed in hours: EOL systems, unpatched vendor products, multi-week database migrations, or coordinated identity redesigns. Time-bound, evidence-backed **interim protection** is required.

### 10.1. Plans Must Track Two Parallel Tracks

~~~text
Track 1 — Immediate exposure reduction:
  restrict access sources / disable risky feature / enhance monitoring
  -> test mitigation effectiveness
  -> monitor until thorough resolution

Track 2 — Long-term remediation:
  root cause / alternative design / deployment
  -> security and functional testing
  -> retest original control and sign off
  -> retire temporary mitigation once safe and approved
~~~

### 10.2. What Must an Interim Measure Contain?

| Attribute | Example |
|---|---|
| Risk scenario mitigated | Unfixed API authorization could read out-of-scope records. |
| Measure | Temporarily disable export capability for all non-essential accounts. |
| Execution evidence | Production feature flag state + denied test request. |
| Limitations | Another internal API is untested; must block at the gateway. |
| Monitoring | Alert on anomalous requests or feature flag changes. |
| Owner and expiry | Product Security Owner, reviewed per internal milestone. |
| Retirement conditions | Fix passes retest, rollback ready, risk owner agrees. |

**Mitigation can reduce risk, but does not prove the root cause vanished.** A WAF rule blocking known payloads does not replace fixing unsafe queries in code when the original control requires proper input handling.

### 10.3. Exceptions Must Follow Authority

If a deadline cannot be met and organizational policy permits exceptions, maintain a separate or tightly linked record: risk assessment, scope, owner, compensating conditions, approval, expiry, review, and actions upon expiry. For laws, contracts, or certification schemes with explicit rules, **internal approvals do not alter external obligations**. Store actual control status and risk decisions in separate fields.

## 11. Safe Execution: Design, Test, Deploy, Observe

A remediation action plan must also control **the risk of fixing**. Narrowing IAM permissions can halt payment transactions; rotating keys can break backup decryption; enabling network blocks can isolate incident response channels.

### 11.1. Suggested Deployment Workflow

1. **Design review:** confirm the fix addresses root cause, trust boundaries, compatibility, data, and regression risks.
2. **Implementation:** alter code/IaC/policy under version control with authorized review.
3. **Pre-production testing:** run positive/negative control tests, business logic, migration, latency, and backward compatibility checks.
4. **Change approval:** evaluate deployment risk, change window, rollback, on-call staff, and communication plan.
5. **Staged rollout:** canary/percentage/regional rollout if suitable; maintain telemetry and stop gates.
6. **Production verification:** confirm artifact version, rollout completion, effective configuration, and affected flows.
7. **Independent retest:** verifier checks original criteria across scope, not just green CI.
8. **Handover:** update runbooks, inventory, baselines, alerts, knowledge transfer, and recurrence monitoring schedules.

### 11.2. Rollback Is Not Always Safe

When changing encryption or data schemas, rolling back may lose data or reopen the vulnerability. Design safe recovery before deploying: restorable backups, forward fixes, restricted modes, feature flags, or verified rollbacks. Each option needs **trigger conditions, risks, and a decision maker**.

### 11.3. Stop Mechanisms When a Fix Causes Harm

Post-rollout signals to watch include error rates, failed auth, customer impact, data integrity, SIEM ingestion, and security alerts. When approved thresholds are crossed, authorized staff halt or revert per runbook. A system reporting "no errors" does not prove bypass paths are gone; security retesting is still mandatory.

## 12. Retest and Verification: Proving the Condition Is Fixed

The cornerstone of an action plan is **verification based on acceptance criteria**. Implementers deliver the change and evidence; reviewers verify the original control or risk objective across the appropriate scope.

### 12.1. Four Layers of Inspection

| Layer | Question to Answer | Evidence |
|---|---|---|
| **Deployment evidence** | Which change reached which assets, and when? | Commit, pipeline/run ID, image digest, change ticket, configuration snapshot. |
| **Control implementation** | Is the new config/logic present and active at runtime? | Effective policy, deployment inventory, security tests. |
| **Operating effectiveness** | Does protective behavior actually occur when required? | Allow/deny tests, audit events, scanner retest, synthetic controls, periodic reviews. |
| **Risk outcome** | Is the original attack path closed or residual risk within acceptable bounds? | Threat scenario retest, exposure review, data/asset validation, risk decision. |

A merged PR is **deployment/progress evidence**, not proof of production effectiveness. A clean scan can be helpful but proves nothing if the scanner lacks credentials or misses parts of the population.

### 12.2. Acceptance Criteria Must Measure Both Directions

For a finding "service account has wildcard permissions":

- **Negative/security test:** the service account **cannot** perform ungranted actions.
- **Positive/business test:** the service account **can still** perform actions required by the application.
- **Coverage:** all in-scope service accounts, access paths, and environments are checked.
- **Observability:** permission changes and critical allow/deny events are traceable.
- **Period:** if proving effectiveness over a period, include config history and drift checks, not just point-in-time.

### 12.3. Classifying Outcomes

- **PASS:** credible, properly scoped, timely evidence shows fix criteria are met.
- **FAIL:** testing proves the condition is unmet or defect paths remain per criteria.
- **INCONCLUSIVE:** insufficient evidence or environment/test coverage prevents a conclusion.
- **NOT_APPLICABLE:** criterion truly out of scope with approved rationale.

A finding **must not be closed as VERIFIED FIXED** if retesting is INCONCLUSIVE. Recording "Fix deployed, awaiting evidence" reflects progress, while retaining accountability until completion.

## 13. Structuring the Evidence Chain for an Action Plan

A record may connect:

~~~mermaid
flowchart TD
    F["Finding ID + original evidence"] --> R["Requirement/control ID + risk scenario"]
    R --> RCA["Root cause analysis"]
    RCA --> PL["Action plan version + approvals"]
    PL --> A1["Action A: containment / mitigation"]
    PL --> A2["Action B: permanent fix"]
    PL --> A3["Action C: preventive controls"]
    A1 --> E["Change + test + operational evidence"]
    A2 --> E
    A3 --> E
    E --> RT["Independent retest + verdict"]
    RT --> CL["Closure decision / residual risk / review"]
    CL --> MN["Monitoring / recurrence detection"]
~~~

### 13.1. Minimum Evidence Metadata

| Field | Meaning |
|---|---|
| **evidence_id and type** | Separate raw exports, test outputs, reviewer decisions, and deployment records. |
| **related_finding/action/control** | Trace accurately to the controlled subject. |
| **source and locator** | System, resource IDs, tenant, API/query, or ticket. |
| **collected_at/event_time** | UTC timestamps, applicable period, source lag where needed. |
| **collector and method version** | Who/which tool generated it, parameters, and test conditions. |
| **scope/population** | Which assets, principals, datasets, or API endpoints were tested. |
| **integrity/version** | Hash, object version, appropriate provenance/lineage. |
| **classification/access** | Sensitive data, sharing rights, retention policy. |
| **verdict/limitations** | Outcome, untested portions, API errors, or assumptions. |
| **reviewer/sign-off** | Who evaluated and accepted the result, timestamp, and version. |

Do not attach unnecessary secrets, tokens, or customer data to tickets. Store originals in an access-controlled evidence store, link by ID, and supply redacted copies with lineage.

### 13.2. Fix Evidence vs. Systemic Improvement Evidence

- **Fix evidence:** proves the affected asset has been remediated.
- **Prevention evidence:** proves mechanisms prevent similar configs/conditions from reappearing.
- **Detection evidence:** proves the organization will detect if the control fails again.
- **Governance evidence:** proves decisions, authority, deadlines, and risks are managed.

Having a fix without prevention may allow closing a narrow finding per approved acceptance criteria, while the systemic action remains open if required by the plan. Never hide an incomplete action by lumping it into vague "future tasks."

## 14. Tracking Progress: Clearly Defined States

Do not reuse a single "Done" state across distinct stages.

| Illustrative State | Entry Condition | Exit Condition |
|---|---|---|
| **NEW** | Finding recorded and unclassified. | Scope, risk, and owner verified. |
| **TRIAGED** | Risk and validity confirmed. | Action plan has owner, deadlines, and acceptance criteria. |
| **PLANNED** | Plan approved, dependencies clear. | Action starts execution or enters defined blocker wait. |
| **IN_PROGRESS** | Work is actively underway. | Deployed, blocked, or plan changed with approval. |
| **BLOCKED** | Dependency/vendor/change window blocks progress. | Unblock option established and timeline/risk updated. |
| **MITIGATED** | Interim measure verified. | Permanent fix/exception tracked onward; not auto-closed. |
| **IMPLEMENTED** | Change deployed across scope. | Retest evidence collected; does not mean PASS. |
| **VERIFYING** | Reviewer evaluating evidence/control. | PASS, FAIL, or INCONCLUSIVE with decision. |
| **VERIFIED_CLOSED** | Acceptance criteria and governance conditions met; signed off. | Monitoring; reopen or link new issue if recurrence occurs. |
| **RISK_ACCEPTED** | Valid risk decision, proper scope and expiry. | Reassessment upon expiry/change; not equivalent to fixed. |
| **REOPENED** | Retest FAILS or new evidence invalidates closure. | New plan/version with owner and deadline. |

### 14.1. Do Not Automatically Convert "IMPLEMENTED" to "CLOSED"

A tracking tool may sync a deployment ticket to "implemented." Yet the finding needs an independent **verifier sign-off**. For example, IAM policy deployment completes at 10:00, and the reviewer only tested 3/4 accounts; the proper status is **VERIFYING/INCONCLUSIVE**, not closing everything.

### 14.2. Events Requiring Replanning

- A task on the critical path misses its deadline.
- Initial root cause is refuted or additional causes are discovered.
- Higher risk, new exploit, exposure change, or incident occurs.
- Vendor fails to deliver patch or evidence on schedule.
- Scope expands: new assets, more sensitive data, new regions.
- Mitigation loses effectiveness or causes business impact.
- Retest FAILS or evidence lacks coverage.
- Resources/owner change and committed dates can no longer be met.

**Replanning** must log rationale, impact, schedule version, decision, and approver—not merely edit the due date to hide overdue status.

## 15. Action Plan Reporting and Escalation Governance

Different audiences need different levels of detail:

| Audience | What They Need to Know | Suggested Cadence & Format |
|---|---|---|
| **Engineering / Operations** | Actions, dependencies, test failures, blockers, rollout scope, and rollback. | Work board, daily/weekly per risk. |
| **Security / Assurance** | Control ID, evidence status, retest, residual risk, drift, and overdue items. | Finding register and periodic verification tables. |
| **Business/Risk Owner** | Business impact, deadlines, cost, remaining risk, decisions needing sign-off. | Risk review per thresholds and events. |
| **Legal/Compliance** | External obligations, notifications, contractual/legal milestones, valid exception status. | Reporting per applicable obligation. |
| **Audit / Management** | Severity, trends, blockers, progress, and sign-off evidence. | Executive dashboard with drill-down to evidence. |

### 15.1. Brief Update Template

~~~text
Finding: F-017 / Control: IAM-PRIV-01 / Severity: HIGH
Accountable: Identity Security Owner
Current risk: HIGH, mitigation deployed/tested through [date]
Target: effective least privilege + business flow PASS
Progress: 2/4 actions VERIFIED, 1 IMPLEMENTED, 1 BLOCKED
Milestone: production rollout [date], retest [date]
Blocker: batch application still relies on wildcard permissions
Temporary controls: restrict subnet + alert, evidence [ref]
Decision needed: approve migration schedule, prioritize resources
Next review / escalation: [timestamp, owner]
~~~

Do not report "2/4 = 50% risk reduced" unless a validated risk model justifies the aggregation. Completed action count is a **progress metric**, not an automatic measure of risk reduction percentage.

### 15.2. Escalation Must Have Clear Triggers

A blocker needs triggers: how overdue, which obligations are touched, whether mitigation still protects, who approves replanning or service pause. Never route overdue alerts solely to the person currently blocked without escalating to the risk owner/management per policy.

## 16. Metrics for Measuring Remediation Plan Effectiveness

Metrics should examine **speed, quality, and risk reduction**, not just closed finding counts.

| Metric | Meaning | Interpretation Notes |
|---|---|---|
| **Open findings by risk** | Unresolved findings broken down by risk level and control type. | Requires full population, dedup, and clear scope. |
| **Overdue finding rate** | Ratio of findings past approved deadline over applicable set. | Must include findings awaiting verification and replanned items if obligations remain. |
| **Time to mitigate** | From detection/confirmation to effective mitigation. | Mitigation does not equal thorough fix. |
| **Time to verified remediation** | From contract start to verifier PASS and closure eligibility. | Do not use deployment date as endpoint without retest. |
| **Reopen/recurrence rate** | Rate of closed findings reopened or similar flaws recurring. | Separate new bugs with distinct root causes; requires mapping criteria. |
| **Evidence completeness** | Rate of actions having full evidence per acceptance criteria. | Having files does not prove the right control passed. |
| **Verification failure rate** | Rate of deployed actions failing retest. | May reflect stronger testing rather than weaker engineering. |
| **Root-cause closure** | Rate of findings with root causes addressed and tested. | Distinguish symptom fixes from systemic prevention. |
| **Compensating control health** | Active compensating measures for open findings. | Never use averages to mask a critical missing control. |
| **Risk-weighted backlog** | Findings prioritized by risk tier, critical assets, and exposure. | Weights require approved methodology, not an overall safety percentage. |
| **Age of oldest critical finding** | How long a critical finding has stayed open. | Investigate owner, blockers, and delay reasons. |

### 16.1. Calculation Example

Suppose in a period there are 20 tracked high-risk findings: 6 are VERIFIED_CLOSED, 3 are deployed awaiting retest, 8 are in progress, and 3 are overdue without effective mitigation.

- **Verified closure:** 6/20 = **30%** of the 20 tracked findings.
- **Implemented but unverified:** 3/20 = **15%**; not counted as closed.
- **Overdue unmitigated:** 3/20 = **15%**; priority escalation needed.
- **Remaining in progress:** 8/20 = **40%**.

These percentages are **status indicators**, not proof that overall risk dropped by 30%. To know whether risk fell, inspect each scenario, exposure, compensating protections, and retest results.

### 16.2. Mean Time to Remediate Can Be an Illusion

Calculating Mean Time to Remediate only on closed findings omits difficult, long-lived open findings from the denominator, making metrics look artificially rosy. Also report **open age, overdue count, median/P90 by severity, and unverified counts**. Each period must specify whether cohorts use discovery date or close date, timezone, and how reopened findings are handled.

### 16.3. Avoiding Dashboard Gaming

A team might lower severity or push out due dates to reduce overdue counts. Governance processes should preserve **severity history, original due date, approvals, revised due date, reason, and change audit trail**. A risk-adjusted deadline does not erase prior breaches.

## 17. Sample Action Plan: Remediating Public Object Storage Risk

Illustrative scenario: an invoicing system uses cloud object storage. An audit found two production buckets configured with improper public-read policies, allowing test data to be downloaded via unauthenticated requests. Operations disabled public read on one bucket, but the other belongs to a legacy export pipeline; the IaC template creating new buckets still allows public policies. No alert reached the service owner when configurations changed.

**Hypothetical business impact:** invoices may contain customer data; exposure is unacceptable per policy. The organization must immediately reduce access and fix systemic causes, not just toggle one bucket setting.

### 17.1. Problem Statement and Success Criteria

- **Finding:** F-STORAGE-023 — Unauthorized public access to production invoice data.
- **Security objective:** only authorized principals may read invoices per business permissions.
- **Control:** DATA-ACCESS-05 — invoice storage forbids anonymous access; policy changes are monitored.
- **Scope:** the two discovered buckets plus all invoice-serving buckets per inventory.
- **Root causes:** IaC template lacks policy-as-code gate, inventory/owner mapping incomplete, monitoring fails to alert.
- **Acceptance:** no anonymous reads on any in-scope bucket; authorized applications still access data; pipeline cannot recreate non-compliant public buckets; alerts reach the owner on test events; verifier signs off retest.
- **Constraints:** preserve investigation logs, avoid data loss, test application compatibility after blocking access.

### 17.2. Work Packages

| ID | Priority and Action | Owner | Dependencies | Acceptance and Evidence |
|---|---|---|---|---|
| **A0** | Immediate: restrict anonymous access on both buckets and assess suspected unauthorized access. | Cloud Operations + IR | Approved change permissions per incident/change policy. | Effective policy, anonymous deny test, business allow test, logs and IR record. |
| **A1** | Inventory all invoice buckets, owners, and data classifications. | Asset/Cloud Team | Inventory sources, API permissions. | Population reconciled from cloud API and CMDB; zero unowned buckets. |
| **A2** | Fix IaC module to block public read by default outside governed exceptions. | Platform Engineering | Clear RCA and requirements. | PR, positive/negative policy tests, review, IaC version. |
| **A3** | Test changes in staging, canary, then roll out to all in-scope production buckets. | Service Engineering | A1, A2, and change approval. | Deploy IDs, effective policies, functional tests, rollback readiness. |
| **A4** | Create drift detection and test alert channel to owner. | Security Monitoring | A1 inventory/owners, event source. | Synthetic config-change event, alert, and on-call receipt. |
| **A5** | Retest original control and report residual risk. | Security Assurance | A0–A4 met within scope. | Full-scope anonymous deny/authorized allow checks, alert test, evidence chain, and sign-off. |

### 17.3. Illustrative Milestone Schedule

Below is a **hypothetical** schedule, not a standard SLA:

| Milestone | Completion Condition | If Missed |
|---|---|---|
| **M0 — Containment** | Block unauthorized public access, verify effectiveness upon discovery. | Escalate to IR/risk owner, restrict service, or choose safer measure. |
| **M1 — Scope confirmed** | Inventory and data classification complete, clear owners. | Do not claim full scope fixed; continue review. |
| **M2 — Preventive change** | IaC/guardrail has complete tests and reviews. | Keep mitigations, clear blockers, do not release unsafe module. |
| **M3 — Controlled deployment** | New config deployed to exact assets, business tests pass. | Halt rollout per stop criteria and change record. |
| **M4 — Verification** | Security/detection retested, complete evidence, risk owner reviews residual risk. | FAIL/INCONCLUSIVE and replan; do not close finding. |
| **M5 — Closure** | Reviewer/owner sign-off, monitoring owner takes over, trail stored. | Remain in verifying state, report blockers. |

### 17.4. Distinguishing Two Post-Rollout Cases

**Case A:** both buckets deny anonymous reads and the app works, but the old IaC template is not yet fixed. The narrow finding on **current config** may be re-evaluated against approved acceptance criteria; however, the **systemic root-cause action remains open** and recurrence risk persists. Never declare the entire plan complete.

**Case B:** the IaC template is fixed, yet a bucket created outside IaC was never identified. A green pipeline does not prove the whole population. Reconcile inventory, test effective policy on that bucket, and assign ownership. If coverage evidence is incomplete, the full-scope conclusion is **INCONCLUSIVE or FAIL per specific criteria**, never auto-PASS.

### 17.5. Real-World Milestones and Risk Decisions

If unauthorized access to customer data is discovered, besides the action plan you may need incident response, data breach assessment, and notification obligations under applicable law/contracts. Blocking current access **does not erase** past impacts; the remediation plan must link incidents, audit evidence, Legal/Privacy decisions where needed, and valid notifications.

## 18. Sample Action Plan in YAML

The following example illustrates a record usable in a governance system; **not a standard schema or deployment script**. IDs, dates, statuses, and numbers are purely illustrative.

~~~yaml
action_plan:
  id: "REMEDIATION-PLAN-EXAMPLE-003"
  version: "1.0"
  finding_id: "F-STORAGE-023"
  service: "invoice-storage"
  environment: "production"
  created_at_utc: "2026-11-28T05:00:00Z"
  control_id: "DATA-ACCESS-05"
  objective: "Prevent unauthorized anonymous access to invoices"
  original_assessment: "FAIL"
  accountable_owner: "Invoice Service Owner"
  security_reviewer: "Security Assurance Team"
  risk_owner: "Customer Data Risk Owner"
  plan_status: "IN_PROGRESS"

finding:
  observed_condition: "Two production buckets allowed anonymous read"
  scope:
    source_inventory: "CMDB-CLOUD-INVENTORY-2026-11"
    affected_assets: ["invoice-bucket-a", "invoice-bucket-b"]
    population_check_required: true
  risk:
    category: "unauthorized-data-access"
    inherent_rating: "HIGH"
    residual_rating: "PENDING_REASSESSMENT"
    legal_contract_review_required: true
  root_causes:
    - "IaC template omitted public-access guardrail"
    - "Configuration drift alert not routed to asset owner"
    - "Inventory ownership mapping incomplete"

objectives_and_acceptance:
  - "All invoice buckets in verified scope deny anonymous reads"
  - "Authorized application functionality passes"
  - "IaC guardrail rejects disallowed public policies"
  - "Drift alert reaches accountable owner"
  - "Independent security retest passes for full scope"

interim_protection:
  id: "MIT-001"
  action: "Block public access and monitor access anomalies"
  owner: "Cloud Operations Lead"
  test_status: "PASS_ON_KNOWN_BUCKETS"
  coverage_limitation: "Full inventory reconciliation pending"
  evidence: "restricted/remediation/003/mitigation-test"
  expires_when: "Verified remediation and risk-owner approval"

actions:
  - id: "ACT-001"
    kind: "SCOPE"
    owner: "Cloud Inventory Lead"
    depends_on: []
    status: "IN_PROGRESS"
    deliverable: "Reconciled invoice bucket inventory"
    acceptance_test: "All cloud accounts and regions checked"
    required_evidence: ["inventory-export", "reconciliation-report"]
  - id: "ACT-002"
    kind: "CORRECTIVE"
    owner: "Platform Engineering"
    depends_on: ["ACT-001"]
    status: "PLANNED"
    deliverable: "Non-public storage baseline and IaC tests"
    acceptance_test: "Policy tests reject disallowed public configurations"
    required_evidence: ["reviewed-pr", "policy-test-output"]
  - id: "ACT-003"
    kind: "DEPLOYMENT"
    owner: "Service Engineering"
    depends_on: ["ACT-001", "ACT-002"]
    status: "PLANNED"
    deliverable: "Controlled rollout to verified production scope"
    acceptance_test: "Anonymous deny and authorized allow on each asset"
    required_evidence: ["change-record", "effective-policy-export"]
  - id: "ACT-004"
    kind: "PREVENTIVE_DETECTION"
    owner: "Security Monitoring"
    depends_on: ["ACT-001"]
    status: "PLANNED"
    deliverable: "Public-policy drift alert and owner routing"
    acceptance_test: "Synthetic alert reaches on-call within approved window"
    required_evidence: ["alert-test", "receipt-confirmation"]
  - id: "ACT-005"
    kind: "VERIFICATION"
    owner: "Security Assurance Reviewer"
    depends_on: ["ACT-003", "ACT-004"]
    status: "NOT_STARTED"
    deliverable: "Retest and independent closure decision"
    acceptance_test: "All acceptance criteria supported by evidence"
    required_evidence: ["retest-report", "reviewer-signoff"]

schedule:
  milestones:
    - id: "M0"
      name: "Containment verified"
      status: "COMPLETE_FOR_KNOWN_SCOPE"
    - id: "M1"
      name: "Scope reconciled"
      status: "PENDING"
    - id: "M2"
      name: "Fix deployed"
      status: "PENDING"
    - id: "M3"
      name: "Retest and closure decision"
      status: "PENDING"
  due_dates_source: "APPROVED_RISK_TREATMENT_RECORD"
  replan_requires_approval: true

governance:
  change_management_required: true
  rollback_plan_reference: "restricted/remediation/003/change-runbook"
  notify_on:
    - "missed-milestone"
    - "new-affected-asset"
    - "compensating-control-failure"
    - "security-incident"
  close_only_after_retest: true
  keep_original_finding_history: true

evidence:
  storage: "restricted-remediation-evidence"
  access: "need-to-know"
  artifact_metadata_required: true
  assessment_status: "RETEST_PENDING"
~~~

### 18.1. Reading the Sample States Correctly

- `PASS_ON_KNOWN_BUCKETS` means the interim measure was tested on the **two known buckets**, not that full scope is proven.
- `ACT-003: PLANNED` means no rollout has occurred yet; you cannot mark `original_assessment: PASS`.
- `ACT-005: NOT_STARTED` indicates no independent retest yet; the plan is not closed.
- Due dates come from an approved risk treatment record; the lesson does not invent universal SLA targets.
- `assessment_status: RETEST_PENDING` reflects evidence status rather than unconditional authorization to keep operating.

### 18.2. Linking Plans, Changes, Exceptions, and Retests

An organization may implement this YAML in a GRC/ticketing tool or another form. Minimum relationships to maintain are **finding_id → action_ids → change_ids → evidence_ids → retest_id → closure decision**. If exceptions exist, attach **exception_id, expiry, and decision owner** separately rather than silently editing the finding deadline.

## 19. When an Action Plan Fails: Detecting and Recovering the Plan

A plan that looks flawless on paper can fail due to missing assumptions, shifting dependencies, or technical side effects.

### 19.1. Early Warning Signs

- An action stays BLOCKED for multiple periods without an owner resolving it.
- Repeated replanning by shifting due dates without updating residual risk.
- Mitigation expires with no one retesting it.
- Evidence collected from staging is used to close a production finding.
- Inventory gains out-of-scope assets while actions stay unchanged.
- Change record shows deploy PASS, yet security retest still FAILS.
- The fix implementer is also the one signing closure on a high-risk finding.
- Repeated symptom fixes while root cause remains unproven.
- A vendor reports "in progress" for months with no alternative plan.
- At audit time, evidence/version reports from closure cannot be located.

### 19.2. Recovery Process When a Plan Goes Off Track

1. **Establish facts:** verify actual status, whether controls are effective, scope, and timestamps.
2. **Assess new impact:** update risk rating/priority if exposure, data, or threats changed.
3. **Adjust interim protection:** safe containment/compensating controls with tests and an owner.
4. **Identify new blockers/root causes:** which dependencies are invalid, who must decide.
5. **Versioned replan:** adjust tasks, resources, dependencies, deadlines, acceptance, and approvals.
6. **Update stakeholders:** report SLA/contract breach risks, alternative plans, and review milestones.
7. **Execute and retest:** do not merely update statuses to match deadlines.
8. **Preserve audit trail:** old plan versions, change reasons, approvals, and unresolved findings.

### 19.3. When Should Closure Use a Different Disposition?

If an asset is genuinely **decommissioned** and data/access paths are safely handled, it can be closed as **RISK_REMOVED_BY_DECOMMISSION** or policy equivalent, with evidence of service shutdown, data deletion/migration, secret revocation, and dependency checks. If **risk accepted**, use a distinct governance status with expiry. Do not label either "fixed by patch."

## 20. Common Mistakes When Building Action Plans

| Mistake | Consequence | Fix |
|---|---|---|
| Opening a ticket "fix security issue" without describing criteria. | No one knows when closure is justified. | Problem statement, requirement/control ID, and acceptance criteria. |
| Naming a "point of contact" without an accountable owner. | Tasks get forgotten on team changes or blockers. | RACI, outcome-accountable owner, and escalation authority. |
| Fixing only one scanned asset without reconciling population. | Other assets remain vulnerable and findings recur. | Inventory, scope reconciliation, and full-population testing. |
| Skipping root cause, changing config only temporarily. | Pipeline or process recreates the flaw. | Corrective + preventive actions with separate evidence. |
| Using scanner severity as the sole prioritization decision. | Ignores exploitability, data, exposure, and obligations. | Risk-based prioritization with rationale and approval. |
| Allowing risk acceptance instead of a fix while reporting control PASS. | Dishonest compliance dashboards. | Separate risk decision, control outcome, and exception status. |
| Lacking mitigation when permanent fix is slow. | Uncontrolled risk persists during the wait. | Interim protection with owner, test, expiry, and monitoring. |
| Deploying IAM/firewall fixes without functional tests. | Breaks critical systems or impairs recoverability. | Staging, canary, business tests, rollback, and change gates. |
| Stopping at PR merged or config deployed. | Unknown whether control is effective in production. | Independent security retest and reviewer approval. |
| Reusing old scan results after architecture changes. | Evidence is no longer representative. | Evidence freshness, change triggers, and retesting. |
| Writing "90% done" without milestones. | Progress cannot be verified; blockers stay hidden. | Deliverables with verifiable pass conditions and clear checkpoints. |
| Extending deadlines without logging reason/approval. | Hides overdue items and erodes accountability. | Original due date, change history, risk reassessment. |
| Bundling multiple findings into one change and closing all. | Lacks evidence for each individual control objective. | Many-to-many mapping and per-finding acceptance. |
| Relying on vendor "remediated" notice instead of verifying tenant. | Unknown whether your system/product received the fix. | Vendor evidence + customer-side version/config/function tests. |
| Not checking recurrence after closure. | Same flaw reappears undetected. | Monitoring triggers, regression tests, and control owner review. |

## 21. Acceptance Checklist for a Remediation Action Plan

Before approving a plan as **ready for execution**, the reviewer checks:

1. **Source and finding:** Does it have finding ID, observation source, control/requirement, and credible initial evidence?
2. **Problem statement:** Does it clearly state current state, expected criteria, and impact?
3. **Scope:** Are all relevant assets, accounts, services, regions, data types, and stakeholders reconciled?
4. **RCA:** Has root cause been analyzed with evidence, not just assumptions?
5. **Risk prioritization:** Are exposure, impact, likelihood, obligations, and residual risk captured?
6. **Options:** Were immediate fix, mitigation, feature shutdown, vendor replacement, or risk treatments compared?
7. **Ownership:** Are action owner, accountable owner, approvers, and verifiers properly authorized?
8. **Tasks:** Does each action have scope, deliverable, acceptance criteria, evidence, and deadline?
9. **Dependencies:** Are predecessors, change windows, resources, milestones, and blockers/escalation listed?
10. **Interim protection:** If the fix is delayed, does the temporary measure have tests, owner, expiry, and monitoring?
11. **Change safety:** Are testing, rollback/contingency, monitoring, and communication plans included?
12. **Evidence:** Are raw/source metadata, deployment records, test results, versions, and access-controlled storage defined?
13. **Verification:** Is there an independent retest against original control and business flows, not just ticket confirmation?
14. **Governance:** Are exceptions, risk acceptance, and legal/contract constraints separated and properly approved?
15. **Progress:** Does reporting avoid hiding overdue items, replan history, missing evidence, and risk drift?
16. **Closure:** Are PASS/FAIL/INCONCLUSIVE results per criterion, sign-off, and closure rationale defined?
17. **Prevention:** Are recurrence monitoring, regression tests, ownership, and baseline updates included?

### Self-Assessment Question

A finding detected an API allowing users to read out-of-scope data. The development team merged a PR fixing authorization, unit tests PASSED, and the ticket was closed. However, an older application version still runs on a standby cluster; security tests ran only in staging, and production audit logs are insufficient to confirm all API paths were tested.

**Question:** Is the action plan complete? What should the next actions be?

**Suggested answer:** **There is insufficient evidence to close verified remediation.** Reconcile deployment inventory across primary and standby clusters, deploy the fix across full scope, test authorization with both legitimate and unauthorized requests across critical API routes/paths permitted for testing, verify audit/logging, supplement source evidence, and obtain reviewer sign-off. While the old cluster remains or evidence is missing, keep status as IN_PROGRESS/VERIFYING with the finding open; meanwhile maintain verified mitigation and assess risk to potentially affected users.

**An action plan only creates real remediation value when it converts a security finding into executable work, binds the right owners and timelines, addresses both root cause and immediate risk, and then proves via testing and evidence that the control objective is met. "Deployed" is a milestone; "verified risk resolution" is the basis for responsible closure.**

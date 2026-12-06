# Handling Insufficient Evidence or Stakeholder Disagreement

Operational Readiness Reviews (ORR) typically involve multiple groups: service owners, development, SRE/operations, security, data, platform, support, and business owners. Each group views the service through a distinct lens of responsibility. Development may believe a flow is tested, operations may lack restore evidence, security may not have signed off on production access, while the business owner believes risk is acceptable because the release deadline is near. When evidence is missing or parties disagree, reviews easily degrade into debates driven by intuition, schedule pressure, or job titles.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, the goal is evaluating a service's operational readiness before production—from ownership, SLI/SLOs, and system capacity to alerting, runbooks, and incident response. Deployment and handoff decisions must rest on verifiable evidence, residual risk levels, and risk acceptance authority. When data is incomplete or views diverge, organizations need a transparent process clarifying what is known, what is unknown, what decision is proposed, and who holds decision authority.

This lesson explains how to identify and classify evidence gaps, evaluate evidence provenance and reliability, select alternative evidence, facilitate disagreements, record minority views, establish decision rights, manage residual risk, and reach Go/No-Go/Conditional Go. The aim is keeping ORR grounded in facts even when information is imperfect or stakeholders have not yet reached consensus.

## 1. Principles for Handling Missing Evidence and Disagreement

A high-quality readiness decision distinguishes verified facts, hypotheses, assumptions, expert judgment, and risk acceptance decisions. When these information types blur together, participants may mistake an opinion for fact or treat the absence of observed errors as proof of safety.

### Foundational Principles

- **Transparency:** explicitly state available evidence, missing evidence, limitations, and assumptions.
- **Traceability:** link every major conclusion to source, timestamp, scope, and verifier.
- **Risk proportionality:** demand deeper evidence for risks with high impact, low reversibility, or data/security implications.
- **No inference from absence:** missing evidence does not prove failure, nor can it count as passing.
- **Separate expertise from authority:** experts explain the risk; authorized decision makers decide whether to accept that risk.
- **Record dissent:** never force artificial agreement or scrub differing views from meeting minutes.
- **Conditional decisions:** when policy allows, clearly record scope limits, durations, and guardrails.
- **Follow through to closure:** actions, exceptions, and risk acceptances require owners, deadlines or expiries, and closure evidence.

### Do Not Treat Silence as Consent

A team's non-response or absence from a meeting does not mean approval. Controls falling under security, data, or operations require confirmation from the designated role or a policy-sanctioned alternative workflow.

### Do Not Use Schedule Pressure as Evidence

Reasons such as booked release dates, customer announcements, or sunk effort do not prove technical criteria are met. They serve as inputs for weighing delay costs, yet must be evaluated alongside risk severity and controllability.

## 2. Distinguishing Evidence Gap, Defect, Assumption, and Risk Acceptance

These states must be recorded separately because they lead to different handling paths.

| Concept | Meaning | Example |
|---|---|---|
| Evidence gap | Insufficient evidence to confirm a criterion | Backup jobs exist, yet no restore report exists |
| Defect/failure | Evidence shows the criterion fails | Restore exercise exceeded approved RTO |
| Assumption | Something assumed true without full verification | Vendor quota assumed sufficient for peak traffic |
| Disagreement | Parties interpret evidence or risk levels differently | SRE considers alerts unactionable; service team deems them sufficient |
| Residual risk | Risk remaining after existing controls | A critical dependency lacks a fallback |
| Risk acceptance | Authorized decision accepting residual risk under defined conditions | Permitting limited rollout while completing fallback |

### An Evidence Gap Is Not Automatically a Defect

If a restore test has not run, one cannot conclude restore failed. However, one also cannot conclude recovery is proven. The proper status is unverified or blocked, paired with risk levels and an evidence-collection plan.

### Defects Cannot Be Renamed as Gaps to Bypass Gates

If tests show data corruption or recovery exceeding limits, that is a failed result. Log a defect/finding, impact, mitigation, and treatment decision. Lacking consensus phrasing does not alter technical outcomes.

### Assumptions Require Owners and Deadlines

When a decision temporarily rests on an assumption, record:

- Content of the assumption.
- Reason it must currently be used.
- Evidence needed to verify it.
- Accountable person.
- Verification deadline.
- Risk if the assumption proves false.
- Protective actions in the meantime.

Never allow undated assumptions to stand as confirmed facts.

## 3. Classifying Evidence Gaps by Impact

Not all evidence gaps carry equal severity. Identify the affected criterion, related risk, and consequences of a wrong conclusion.

### Common Gap Types

- **Coverage gap:** a journey, dependency, or failure mode was not tested.
- **Quality gap:** evidence exists yet lacks detail, reproducibility, or trustworthiness.
- **Freshness gap:** evidence is stale, produced before significant changes.
- **Scope gap:** valid evidence applies to a different environment, region, tenant, or version.
- **Provenance gap:** source, creator, or generation method cannot be identified.
- **Access gap:** reviewers cannot access or verify the source.
- **Measurement gap:** missing metrics, baselines, or proper measurement methods.
- **Ownership gap:** nobody is accountable for supplying or verifying it.
- **Independence gap:** conclusions rely solely on self-attestation by the executor when independent review is needed.
- **Decision gap:** findings exist with nobody deciding how to handle them.

### Risk-Based Ranking

| Level | Characteristics | Handling Approach |
|---|---|---|
| Critical | Gap involves data, security, business journeys, or recovery with severe impact; no reliable substitute control | Halt affected gate, collect evidence, or resolve before Go |
| High | Could cause SLO, support, or recovery failures | Owner, short deadline, mitigation, and authorized review |
| Medium | Bounded impact, detectable and manageable within controls | Remediation plan, monitoring, and review conditions |
| Low | Minor omission with little bearing on readiness decision | Address in owned backlog |

Ranking must follow organizational risk policy. Never downgrade a data integrity or security gap simply because no incident has happened yet.

### Considering Detectability

A high-impact risk that is detected immediately with automated mitigation differs from one with equal impact and zero telemetry. Assessments must consider likelihood, impact, detectability, blast radius, and recoverability.

## 4. Assessing Evidence Quality and Relevance

Evidence must substantiate the exact conclusion required. A genuine report targeting the wrong service/version or omitting key conditions remains unsuitable.

### Provenance

Verify:

- System or person generating the evidence.
- Creation timestamp and observation window.
- Service, component, environment, region, and version.
- Collection or testing method.
- Executor and reviewer.
- How data was stored, transformed, or aggregated.
- Links to original sources and access permissions.

### Integrity

Verify:

- Were records altered after creation?
- Is there an audit trail or version history?
- Does the report link to run IDs, commits, artifacts, or change IDs?
- Can signatures, checksums, or system sources be verified where needed?
- Is evidence stored with proper access control and retention?

Complex cryptography is unnecessary for every screenshot. Protection should match risk and audit requirements.

### Completeness and Representativeness

Ask:

- Does evidence cover the exact journey or failure mode?
- Are workload, data volume, and test duration representative?
- Does it include peaks/bursts or degraded dependency conditions?
- Does it measure both technical results and business outcomes?
- Are limitations or unexecuted steps recorded?

### Freshness

Evidence can become invalid after:

- Releases or config changes.
- Schema/database migrations.
- IAM, network, certificate, or secret changes.
- Vendor API, quota, or region changes.
- Traffic, capacity, or topology changes.
- Incidents or drills exposing new failure modes.

No universal expiry fits all evidence. Owners must define freshness windows by change rate, criticality, and policy. Stable configurations may keep older reports valid; volatile production permissions or quotas require verification closer to decision time.

### Independence

For high-risk criteria, consider reviewers independent of test creators or executors. Independence does not strictly require a wholly separate department; avoid conflicts of interest and ensure reviewers possess competence to verify.

## 5. Selecting Alternative Evidence When Ideal Evidence Is Unavailable

Sometimes desired tests cannot run prior to ORR because vendors lack sandboxes, DR environments are unready, or drills carry excessive blast radius. Alternative evidence may be considered if it supports conclusions within explicit limitations.

### Alternative Evidence Examples

| Ideal Evidence | Candidate Alternative Evidence | Limitations to Record |
|---|---|---|
| Full restore exercise | Recent restore test, backup verification, and recovery architecture review | Does not prove current restore duration/behavior |
| Production failover exercise | Staging failover on equivalent topology plus production config review | Environment and capacity differences |
| Vendor failure test | Contract/SLA, status history, synthetic checks, and tabletop exercise | Does not prove real outage behavior |
| Live on-call page exercise | Paging test on test schedule and acknowledgment records | Does not prove live incident handling |
| Full peak load test | Calibrated load-profile test and capacity model | Traffic and environment assumptions |
| Fresh security pen test | Recent assessment, current scans, and change-impact review | Does not replace testing when attack surface shifted |

### Criteria for Accepting Alternative Evidence

- Directly relevant to the criterion.
- Scope and differences explicitly documented.
- Trustworthy and traceable sources.
- Remaining risk quantified or described.
- Reviewed by domain specialists.
- Mitigations active while full evidence is absent.
- Plan and deadline set for missing verification.

### Never Use Marketing Material as Internal Control Evidence

Vendor brochures, reference architectures, or marketing pages provide context, not proof of the organization's account configurations, granted permissions, or tested recovery. Distinguish product capability docs from evidence of how the organization uses the product.

### When Reliable Alternative Evidence Does Not Exist

Record the gap clearly and never infer pass. Depending on risk level, decisions may include:

- Postponing the gate or release.
- Limiting rollout scope.
- Adding guardrails and heightening monitoring.
- Switching architectural approaches.
- Requesting authorized risk acceptance if policy permits.

## 6. Organizing an Evidence Gap Register

Evidence gaps must be tracked as assignable, reviewable records rather than single lines in meeting minutes.

### Fields

- Gap ID.
- Related ORR item/criterion/risk.
- Description of missing or unsuitable evidence.
- Gap type: coverage, quality, freshness, scope, provenance, access, measurement, ownership, or decision.
- Criticality and impact.
- Existing evidence and limitations.
- Evidence required to collect.
- Owner and collaborators.
- Due date.
- Temporary mitigation.
- Status and blockers.
- Reviewer/approver.
- Decision and action links.
- Next review date.

### Reference Statuses

- Open: gap confirmed.
- Investigating: clarifying cause or scope.
- Evidence Requested: requested from source or test.
- Evidence Received: data supplied, awaiting review.
- Accepted Alternative: alternative evidence conditionally accepted.
- Blocked: unable to collect due to dependencies or permissions.
- Risk Accepted: residual risk accepted per authority.
- Resolved: evidence sufficient and reviewer confirmed.
- Closed: record archived and linked to decision.

Do not move from Evidence Received to Resolved simply because a file was uploaded. Reviewers must confirm evidence satisfies the criterion.

### Example Gap Record

~~~yaml
evidence_gap:
  id: "GAP-ORR-REC-004"
  criterion_id: "REC-DB-RESTORE-01"
  risk_id: "R-DATA-RECOVERY-01"
  type: "coverage"
  description: "No restore exercise yet for the current database version"
  existing_evidence:
    - "Backup job success report"
  missing_evidence:
    - "Restore completion record"
    - "Data integrity validation"
    - "Measured recovery duration"
  impact: "high"
  owner: "database-service-owner"
  due_date: "2026-12-10"
  mitigation: "Freeze backup policy changes; heighten backup monitoring and keep recovery specialist on standby"
  status: "open"
  reviewer: "recovery-reviewer"
~~~

IDs and dates above are examples only. Actual records must link to the organization's active work-tracking system and evidence repository.

## 7. Establishing Decision Rights

Disagreements drag on when it is unclear who decides whether a criterion passes, who can accept risk, and who authorizes production rollout.

### Decision Categories

- **Technical finding:** whether evidence meets technical criteria.
- **Operational readiness:** whether operations can monitor, support, and recover.
- **Security/data approval:** whether security, permission, and data controls meet mandatory rules.
- **Business risk acceptance:** whether the organization accepts remaining consequences.
- **Release go/no-go:** whether deployment is authorized under defined scope and conditions.

One person may fill multiple roles depending on organization size, yet authorities must be explicitly documented and never override mandatory policies.

### Reference Responsibility Matrix

| Role | Responsibility in ORR |
|---|---|
| Service owner | Accountable for overall readiness, scope, owners, and actions |
| Technical/domain owner | Confirms design, tests, failure modes, and domain evidence |
| SRE/operations reviewer | Evaluates SLI/SLOs, alerts, runbooks, capacity, and recovery |
| Security/data reviewer | Confirms domain controls and states mandatory conditions |
| Business owner | Explains impact, tolerance, and business priorities |
| Risk owner | Assesses and accepts residual risk within delegated scope |
| ORR chair | Facilitates review; ensures views and evidence are recorded |
| Release authority | Makes go/no-go decision per policy |

### Authority Does Not Substitute for Evidence

An executive may hold authority to accept business risk, yet cannot turn a failed test into a pass. Decision makers can accept residual risk if policy permits; technical results and exceptions must still reflect actual state.

### Hard Gates and Veto Rights

Some organizations establish conditions unwaivable by routine ORR, such as:

- Legal violations or mandatory security obligations.
- Lack of minimum data-protection measures.
- Inability to control privileged access.
- Inability to recover critical data per policy.

Predefine hard gates and stop-release roles. Do not wait until disagreement erupts to argue over authority.

## 8. Distinguishing Factual Disagreements from Risk-Appetite Disagreements

These two disagreement types require different resolution methods.

### Factual Disagreements

Examples:

- Development believes p95 latency meets targets.
- SRE believes the dashboard filters out one region.
- Two teams are using different time ranges or traffic samples.

Resolution approach:

1. State the exact disputed question.
2. Standardize metrics, queries, timeframes, and scope.
3. Inspect data sources and aggregation methods.
4. Re-run queries/tests if needed.
5. Engage an independent reviewer to confirm.
6. Record conclusions alongside evidence references.

Never settle metric accuracy by voting.

### Technical Interpretation Disagreements

For example, one team argues retries boost success rates while another warns retry amplification could overload dependencies.

Resolution approach:

- Record each side's hypotheses and assumed conditions.
- Identify failure modes that distinguish the two hypotheses.
- Run controlled tests or simulations.
- Compare results against SLOs, quotas, and capacity.
- Record residual uncertainty if inconclusive.

### Risk-Appetite Disagreements

For example, the business owner accepts limited rollout with a medium gap, while operations wants to delay due to limited rehearsal time.

This is no longer purely a factual debate. Required steps:

- Confirm agreed facts and boundaries.
- Describe options and consequences.
- Identify who holds risk acceptance authority.
- Record conditions, guardrails, durations, and stop triggers.
- Preserve dissenting views if consensus is absent.

Never pressure technical experts to retract professional assessments simply because an authorized party selects a business option.

## 9. Facilitating Disagreements in ORR

Facilitators must keep discussions anchored on questions, evidence, risk, and decisions. A structured process prevents circular arguments or personal friction.

### Step 1: Frame the Decision Question

Draft neutral questions, such as:

- Does current evidence prove restore meets RTO/RPO?
- Do alerts detect payment degradation before SLO breaches?
- Can canary expand while dependency quotas remain unverified?

Avoid leading questions like "Why hasn't Team X done this properly?"

### Step 2: Separate Facts, Assumptions, and Opinions

Facilitators group points into three buckets:

- Facts: verified items with authoritative sources.
- Assumptions: unverified premises currently relied upon.
- Opinions/interpretations: expert judgments or evaluations.

Record sources and confidence for every fact. Flag unverified items clearly.

### Step 3: Let Each Party State Its Argument

Ask each side to state:

- Proposed conclusion.
- Supporting evidence.
- Underlying assumptions.
- Risks if the conclusion is wrong.
- What evidence would change their mind.

That final point turns disagreements into testable questions.

### Step 4: Choose Resolution Paths

Select one or more paths:

- Re-query data sources.
- Run supplemental tests.
- Invite independent expert review.
- Run tabletops or drills.
- Re-read active contracts/policies.
- Request additional vendor evidence.
- Bound rollout to gather data safely.

### Step 5: Reach a Conclusion or Mark Unresolved

If evidence suffices, record the conclusion and basis. If insufficient, record unresolved status, owner, deadline, and decision path. Never force a binary yes/no when facts do not support it.

### Step 6: Record Decision and Dissent

Record decision maker, reviewers, conditions, and differing views. Dissenting participants may confirm the minutes accurately capture their arguments without agreeing with the final decision.

## 10. Using Risk Framing to Compare Options

When no ideal choice exists, compare options across risk, benefit, detectability, and reversibility.

### Common Options

- Full-scope Go.
- No-go until missing evidence is completed.
- Conditional go via canary/phased rollout.
- Disabling or limiting risky capabilities.
- Using fallbacks or degraded modes.
- Deferring partial functionality.
- Time-bound residual risk acceptance.
- Changing architecture or dependencies.

### Decision Comparison Table

| Option | Benefit | Risk/Cost | Prerequisites |
|---|---|---|---|
| Full Go | Hits schedule and full functionality | Large blast radius if assumptions fail | All gates pass or risks accepted by proper authority |
| No-go | Time to close gaps | Release delay and opportunity cost | Remediation plan and review date |
| Conditional go | Gathers data with bounded blast radius | Needs monitoring and rollback readiness | Canary, guardrails, owner, stop conditions |
| Disable capability | Removes unready flow's risk | Partial feature loss | Feature flag, communications, and tests |
| Alternative evidence | Enables earlier decision | Lower confidence than ideal tests | Rationale, limitations, and residual risk |

### Evaluating Reversibility

Favor approaches that can halt or revert safely when uncertainty is high. Never assume every small rollout is automatically safe: data migrations, external side effects, or broad permission grants can be irreversible even at small canary traffic.

## 11. Designing Controlled Conditional Go

Conditional Go is appropriate only when policy permits, residual risk is bounded, and operations can halt before impact exceeds thresholds.

### Mandatory Components

- Rollout scope: percentage, tenant, region, or capability.
- Specific risk being accepted.
- Available evidence and missing evidence.
- Technical and operational guardrails.
- Metrics/alerts to monitor.
- Accountable monitoring owner.
- Stop/rollback triggers.
- Authority to expand or halt.
- Deadlines for open actions.
- Decision expiry or review timestamp.

### Example Conditions

A service may run a bounded canary when:

- Mandatory functional and security gates pass.
- A supplemental capacity report is missing, yet load tests cover low canary traffic.
- Autoscaling, quotas, and error rates are closely monitored.
- Traffic caps and feature flags are in place.
- Dedicated responders cover the rollout window.
- Expansion halts if p95 latency, error rates, or queue age breach thresholds.
- Missing tests complete before the next review date.

This example is not a universal rule. If gaps involve data integrity, privileged access, or mandatory obligations, Conditional Go may be prohibited.

### Never Turn Conditions into Empty Promises

"Will add post-release" is not a control condition without an owner, deadline, mitigation, and verification method. Conditions must be tracked like verifiable actions.

## 12. Determining When No-Go Is Required

No-go is necessary when risk cannot be controlled within permitted bounds or evidence cannot demonstrate mandatory conditions.

### No-Go Indicators

- Critical business journeys fail.
- Data integrity, backup/restore, or RPO/RTO fails gates.
- Mandatory security controls are missing or unmitigated vulnerabilities exist.
- Missing owner/on-call or escalation for critical services.
- Severe failure modes cannot be detected or responded to.
- Capacity/quotas fall short of expected workloads.
- Critical dependencies lack fallbacks and valid risk acceptance.
- Essential evidence is out-of-scope, stale, or unverifiable.
- Policy hard gates fail.
- Nobody holds authority to accept residual risk.

### No-Go Record

Record:

- Failed gates and supporting evidence.
- Impact and residual risk.
- Blocked release scope.
- Current mitigations.
- Required actions.
- Owners and deadlines.
- Criteria to reopen ORR.
- Decision maker and review date.

No-go is not a team failure; it is a control outcome preventing deployment before safety conditions are proven.

## 13. Recording Dissent and Minority Opinions

In some decisions, parties may fail to reach consensus even after reviewing evidence. Minutes must preserve differing views so future readers understand how risks were surfaced.

### Dissent Record

Record:

- Decision ID.
- Dissenting person/group and role.
- Majority or decision-authority conclusion.
- Minority opinion rationale.
- Related evidence and assumptions.
- Risk highlighted by the dissent.
- Conditions or facts that would alter the stance.
- Decision maker and rationale for chosen option.

### Do Not Treat Dissent as Performance Criticism

Someone raising a risk may be fulfilling their professional duty. Never use dissent logs to blame individuals or discourage surfacing issues.

### Confirming Minutes

Participants can confirm minutes accurately capture their stance. Confirming accuracy of minutes does not mean agreeing with the decision—explicitly keep those concepts separate.

## 14. Managing Risk Acceptance and Acceptors

Risk acceptance is a deliberate decision on residual risk, executed by authority matching impact level and policy.

### Risk Acceptance Contents

- Risk ID and description.
- Unresolved cause or condition.
- Likelihood, impact, and residual risk.
- Existing evidence and evidence gaps.
- Affected service/capability/tenant scope.
- Mitigation and monitoring.
- Risk acceptor.
- Authority basis.
- Acceptance date and expiry/review date.
- Triggers invalidating the decision.
- Actions and owners to reduce risk.

### Who Can Accept?

Depending on governance, this may be the business risk owner, service owner, security authority, or delegated management. Acceptors must understand consequences and hold accountability for that scope.

Test executors do not automatically hold risk acceptance rights, nor can ORR chairs unilaterally waive every policy.

### Unacceptable Risks

Certain legal mandates, security baselines, or data protections cannot be waived by routine business decisions. If policy prohibits acceptance, remediate or halt deployment.

### Expiry and Review

Risk acceptances require expiration dates or review events. At expiry:

- Verify whether actions finished.
- Assess updated residual risk.
- Renew via authorized party if policy permits.
- Revoke or modify the decision if conditions no longer hold.

Never allow temporary exceptions to become permanent simply because nobody tracks expiration dates.

## 15. Managing Actions When Parties Disagree

Not every disagreement resolves in a single meeting. Actions can be opened to gather data or clarify policy.

### Action Types

- Evidence collection: pull reports, queries, logs, or contracts.
- Re-test: re-run tests under standardized conditions.
- Independent review: engage specialists or independent reviewers.
- Design clarification: clarify architecture, ownership, or failure modes.
- Policy clarification: confirm requirements and authority.
- Risk mitigation: add guardrails, fallbacks, or rollout limits.
- Decision escalation: route to risk owners or release authorities.

### Action Record

Each action needs:

- Description of the question to resolve.
- Expected outcome.
- Owner and collaborators.
- Due date.
- Evidence to produce.
- Reviewer.
- Next decision point upon completion.
- Escalation if overdue.

### If Actions Cannot Finish Before Release Date

Re-evaluate:

- Can trustworthy alternative evidence be collected?
- Can scope be reduced or capabilities disabled?
- Can release be delayed without creating larger risk?
- Do temporary mitigations and stop conditions exist?
- Who holds authority to accept remaining risk?

Never auto-close actions or flip them to accepted merely because the release date arrived.

## 16. Communicating and Documenting Decisions

Decision records must be clear enough for non-attendees to understand rationale, scope, and conditions.

### Decision Record Structure

- Decision ID and date.
- Service, release, environment, and scope.
- Related ORR items/gates.
- Decision question.
- Reviewed evidence and sources.
- Evidence gaps, assumptions, and limitations.
- Considered options.
- Risks and residual risk.
- Consensus views and dissent.
- Decision: Go, No-go, Conditional Go, or Deferred.
- Decision authority and risk approver.
- Conditions, guardrails, and stop triggers.
- Action owners, due dates, and expiry/review dates.
- Links to evidence and risk register.

### Decision Statuses

- Draft: being prepared, not yet effective.
- Pending Evidence: awaiting data or tests.
- Pending Approval: awaiting authorized sign-off.
- Go: cleared for deployment within documented scope.
- Conditional Go: cleared for deployment with specific conditions.
- No-go: not cleared for deployment.
- Deferred: undecided, scheduled for re-review.
- Superseded: replaced by a newer decision.

Avoid generic "Approved" statuses that fail to clarify what is permitted, in which environment, and for how long.

### Stakeholder Communication

Notifications must state:

- Decision outcome.
- Scope and effective timestamp.
- Gates passed/failed.
- Accepted risks and conditions.
- Open actions and owners.
- Stop/rollback triggers.
- Next review date.

Never broadcast raw sensitive evidence broadly. Use appropriately access-controlled links.

## 17. Tracking Decisions Post-ORR

Decisions do not end when meetings adjourn. Track conditions, actions, and triggers forcing re-evaluation.

### Tracking Conditional Go

- Verify guardrails remain active.
- Monitor rollout metrics and alerts.
- Confirm responders and escalations.
- Track actions and due dates.
- Halt expansion when triggers fire.
- Review residual risk on schedule.

### When Must Decisions Be Reopened?

- Related incidents or near misses occur.
- Metrics breach thresholds or SLO burn rises.
- Assumptions prove false.
- Vendors or dependencies change.
- Rollout scope exceeds approved conditions.
- Mitigations fail to operate.
- Risk acceptances expire.
- New evidence alters conclusions.

### Closing Actions

Actions close only when:

- Changes are deployed.
- Acceptance criteria are verified.
- Evidence is archived and reviewer-confirmed.
- Residual risk is re-evaluated.
- Risk acceptances are revoked or updated if no longer needed.

## 18. Example: Disagreement Over Order Service Recoverability

Suppose Order Service prepares for production. Development reports database backup jobs succeed daily. Operations demands a restore exercise proving RTO/RPO. The business owner wants to release on schedule because backup reports are green.

### Initial Facts

- Backup job reports show recent runs succeeded.
- No restore exercise has run on the current database engine version.
- Restore runbooks were last updated prior to the most recent upgrade.
- RPO/RTO targets are approved.
- No evidence measures restore duration or data reconciliation.

### Classification

- Backup job success is evidence of backup creation.
- Restore capability is a distinct criterion currently carrying a coverage gap.
- Post-upgrade runbook compatibility is an unverified assumption.
- Risk relates to data loss or slow recovery.

### Positions

- Development: backups ran with no error signals.
- Operations: recovery cannot be confirmed without restoring.
- Business: prefers keeping the release date.

The facilitator records each position, frames the technical question, and refuses to settle restore readiness by vote.

### Options

1. Postpone release to execute the restore exercise.
2. Use a recent restore test if engine, schema, backup path, and conditions match, noting limitations.
3. If policy permits, roll out a limited capability independent of critical data while keeping transaction writes disabled.
4. Accept residual risk only if an authorized party approves with mitigations, expiry, and stop conditions.

### Illustrative Decision

ORR identifies restore as a mandatory gate given data criticality, hence withholding clearance for production writes. The team opens actions for a restore exercise, runbook compatibility review, and data validation. The decision and dissent are archived; once the exercise meets RTO/RPO and reviewers verify evidence, ORR reconvenes.

This demonstrates how explicitly documenting evidence gaps shifts debates from belief to verifiable questions.

## 19. Example Decision Record

The YAML sample below illustrates recording decisions, gaps, and differing stances:

~~~yaml
orr_decision:
  id: "ORR-ORDER-2026-017"
  service: "order-service"
  release: "3.4.0"
  scope: "production-write-path"
  status: "deferred"
  question: "Has restore capability been proven against RTO/RPO?"
  evidence_reviewed:
    - id: "EV-BACKUP-REPORT-2026-11"
      conclusion: "Backup job succeeded"
      limitation: "Does not prove restore"
  evidence_gaps:
    - id: "GAP-RESTORE-04"
      description: "Missing restore exercise on current database version"
      severity: "critical"
      owner: "database-service-owner"
      due_date: "2026-12-10"
  positions:
    - role: "development"
      view: "Backup report shows backup jobs operate"
    - role: "operations"
      view: "Cannot confirm recovery without restoring"
    - role: "business-owner"
      view: "Requests keeping release schedule"
  decision:
    outcome: "no-go-for-production-write"
    authority: "release-go-no-go-authority"
    rationale: "Recovery gate lacks sufficient evidence"
  next_review:
    condition: "Restore exercise and data validation confirmed by reviewer"
    date: "2026-12-11"
~~~

IDs, roles, and dates are illustrative. Real records must link to active work-tracking systems, evidence repositories, and governing policies.

## 20. Required Evidence in Operational Readiness Review

ORR must demonstrate evidence gaps and disagreements were surfaced, processed systematically, and finalized under valid authority.

| Evidence | What to Verify |
|---|---|
| Evidence register | Source, scope, version, timestamp, owner, and reviewer |
| Evidence gap register | Gap type, risk, owner, deadline, and status |
| Alternative evidence assessment | Rationale, limitations, and residual risk |
| Risk assessment | Likelihood, impact, detectability, and recoverability |
| Decision rights/RACI | Who verifies technically, accepts risk, and decides go/no-go |
| Disagreement record | Arguments, evidence, assumptions, and dissent |
| Risk acceptance | Approver, authority, mitigations, expiry, and reviews |
| Go/no-go record | Outcome, scope, rationale, conditions, and stop triggers |
| Action register | Owners, due dates, acceptance criteria, and verification |
| Follow-up record | Reopen conditions and post-rollout review results |

### ORR Questions

- Do critical criteria have suitable, fresh evidence?
- Are gaps distinguished from defects, assumptions, and risk acceptances?
- Does evidence match service, version, environment, and scope?
- Does alternative evidence state clear rationale and limitations?
- Were factual disagreements resolved via source checks/tests?
- Were risk-appetite disagreements routed to proper decision authorities?
- Are minority opinions captured faithfully?
- Are hard gates enforced per policy?
- Does Conditional Go define scope, guardrails, stop triggers, owner, and expiry?
- Do risk acceptances carry proper authority and duration?
- Are open actions tracked post-ORR?
- Can decisions trace back to evidence and accountable individuals?

If evidence sources or risk acceptance authority cannot be established, ORR lacks grounds to issue a valid Go decision.

## 21. Checklist for Handling Missing Evidence or Disagreement

Before concluding ORR:

- [ ] Decision questions and relevant criteria are clearly stated.
- [ ] Available and missing evidence are listed.
- [ ] Gaps are categorized by coverage, quality, freshness, scope, provenance, or ownership.
- [ ] Facts, assumptions, opinions, and decisions are separated.
- [ ] Evidence is checked for provenance, integrity, scope, and freshness.
- [ ] Alternative evidence includes rationale and limitations.
- [ ] Risks are evaluated across impact, likelihood, detectability, and recoverability.
- [ ] Evidence gaps have owners and due dates.
- [ ] Factual disagreements are resolved via appropriate sources/tests/reviewers.
- [ ] Risk-appetite disagreements are routed to proper authorities.
- [ ] Dissent and minority opinions are recorded faithfully.
- [ ] Hard gates and stop-release authority are established.
- [ ] Risk acceptances have authority, mitigations, and expiry.
- [ ] Conditional Go has scope, guardrails, monitoring, and stop triggers.
- [ ] No-go has reopen criteria and concrete actions.
- [ ] Decision records link to evidence, gaps, and risk registers.
- [ ] Follow-up schedules and decision-reopen triggers exist.

## Conclusion

When evidence is incomplete or stakeholders disagree, ORR must clarify questions, separate facts from assumptions, evaluate evidence quality, and document residual risk. Evidence gaps need owners and plans; factual disagreements need verification via sources or tests; risk-appetite disagreements must route to authorized decision makers. Minority views and evidence limitations must remain in the decision record.

Go, No-go, and Conditional Go all require substantiation, scope, decision makers, and tracking conditions. When gaps, risk acceptances, actions, and follow-ups are governed transparently, organizations can make safe deployment and handoff decisions even when information is less than perfect.

# Audit Finding

## Learning objectives

After this lesson, learners can:

- Explain what an audit finding is and its role in internal audit activities.
- Distinguish criteria, actual condition, cause, consequence, and risk within a finding.
- Collect, evaluate, and present sufficiently reliable evidence to support conclusions.
- Determine finding severity based on impact, likelihood, and approved rating methodology.
- Communicate findings with the auditee, verify responses, and develop recommendations or action plans.
- Track remediation, verify effectiveness, and close findings against clear criteria.

## 1. What is an audit finding?

An **audit finding** is the result formed when an auditor compares actual conditions against evaluation criteria and identifies conformity, a deviation, a weakness, or an improvement opportunity that must be communicated to accountable parties. In information security risk governance internal audits, findings may relate to control design, policy implementation, system operation, vendor management, data protection, incident response, or execution of risk treatment plans.

A valuable finding must clearly explain which requirement served as the baseline, what occurred or was omitted, why that condition arose, what consequences or risks may result, and what actions should be considered. Findings must rest on verifiable evidence, be phrased objectively, and be specific enough for the accountable unit to understand the issue.

For example, "access management is poor" is overly vague. A better-supported finding states: "Policy requires data owners to review access rights quarterly. Inspecting records for the customer management system over the past two quarters, the auditor found no review evidence for 18 of 25 privileged accounts. Because no tracking or escalation mechanism exists for overdue reviews, unneeded privileges may persist, increasing the risk of unauthorized access to customer data."

Audit findings are not limited to errors that have already caused an incident. A control design or operational weakness still constitutes a finding if evidence shows requirements were not met and material risk results. Conversely, minor formal discrepancies need not become formal findings if they hold no significance for defined objectives, criteria, or risks.

## 2. Role of findings in internal audit

Internal audit delivers independent evaluations of governance, risk management, and control. Findings are one of the primary ways to translate test results into actionable information. A well-crafted finding helps the organization understand the gap between requirements and practice, identify root causes, assess exposure, and decide how to improve.

In information security risk governance, findings help:

- Identify controls that are inadequately designed or not operating as intended.
- Pinpoint affected assets, processes, and user groups.
- Clarify management accountability and inter-unit dependencies.
- Prioritize resources for high-impact or long-standing issues.
- Improve policies, procedures, configurations, and monitoring capabilities.
- Supply leadership with evidence on control posture and residual risk.
- Track remediation commitments and verify that actions produced substantive change.

Findings must serve operational improvement. If a report merely lists errors without clarifying risk and accountability, units may patch immediate symptoms while leaving root causes intact. If findings are exaggerated or lack evidence, trust in internal audit erodes and resources are diverted from critical matters.

## 3. Distinguishing finding, observation, recommendation, and action plan

These terms are related but not interchangeable.

| Component | Meaning | Example |
|---|---|---|
| Audit finding | Well-founded evaluation result comparing condition against criteria, with related risk or consequence | Several privileged accounts lack approval and timely periodic review evidence |
| Observation | Note or remark warranting consideration; formality varies by audit methodology | Access review guidelines do not specify a backup reviewer when an owner is absent |
| Recommendation | Proposed direction to reduce risk or address root cause | Establish an access review mechanism with backup reviewers and overdue tracking |
| Management action plan | Action commitment developed by management, with accountable owner and due date | System owner deploys automated reporting, assigns backup reviewers, and completes by the agreed date |
| Management response | Auditee's response regarding accuracy, cause, severity, and action | Unit confirms missing records in some cycles, explains cause, and proposes a plan |
| Follow-up result | Outcome of post-report tracking and action verification | Internal audit inspects implementation evidence and confirms partial action effectiveness |

Auditors may issue recommendations, while management owns the responsibility to design and implement solutions. Auditees may propose alternatives to recommendations if those alternatives address root causes and reduce risk to an appropriate level. Internal audit evaluates response adequacy and tracks results while preserving independence.

## 4. Structure of an audit finding

A common structure comprises five elements: criteria, condition, cause, consequence/risk, and recommendation or management action. Some methodologies abbreviate this as 5C: Criteria, Condition, Cause, Consequence, and Corrective action. Terminology varies across organizations, yet content must adequately explain the finding.

### 4.1. Criteria

Criteria are the requirements or standards used to evaluate actual conditions. Sources may include:

- Approved internal policies, rules, and procedures.
- Technical standards, baseline configurations, and operational requirements.
- Applicable legal obligations or industry regulations.
- Contractual terms, SLAs, and customer or vendor commitments.
- Approved control objectives, risk appetite, and risk limits.
- Validly issued leadership decisions or governance mandates.

Criteria must specify the exact version and effective date. Do not cite a procedure issued after the audit period to conclude a unit violated past requirements. If criteria are ambiguous or conflicting, auditors must clarify interpretation and document rationale before concluding.

Example: "Access Management Procedure v3, Section 5.2, requires data owners to review access lists at least quarterly and document exception handling."

### 4.2. Condition

Condition describes what the auditor observed or verified through evidence. Specify scope, timeframe, quantities, or concrete cases when data is available.

Example: "Of 25 privileged accounts sampled in the customer management system, 18 accounts lacked records proving review by the data owner over the past two quarters."

Condition must strictly reflect evidence. Never extrapolate a small sample result to the whole system unless the sampling method supports it. Distinguish "no evidence found" from "activity definitely did not occur." If records may reside in another source, verify before concluding.

### 4.3. Cause

Cause explains why the condition occurred. It may stem from missing procedures, unclear assignments, inadequate control design, lack of system support, incomplete data, insufficient resources, capability gaps, or ineffective monitoring.

Do not stop at "staff failed to comply" without exploring the conditions driving that behavior. Staff may not have been notified, the workflow may lack backups, reports may be inaccurate, or the system may lack reminders. Blaming individuals while ignoring systemic causes leads to remediation that fails to prevent recurrence.

Causes must be verified via interviews, workflows, data, and factual checks. When root cause is not yet fully confirmed, clearly distinguish verified facts from hypotheses requiring investigation.

### 4.4. Consequence or risk

This explains why the condition matters. Consequences may have already occurred or represent potential risks. In information security, consequences may include unauthorized access, data exposure, improper modifications, service disruption, contract breaches, response costs, customer impact, or legal liability.

Distinguish confirmed consequences from potential risks. Never claim data was exposed if the audit only discovered unreviewed privileges. State that unneeded privileges may persist and elevate unauthorized access risk; if evidence of anomalous access exists, state that event separately and link it to appropriate investigation processes.

### 4.5. Recommendation or corrective action

Recommendations outline improvement directions to address causes or reduce risk. They should be specific enough to guide desired outcomes without dictating a single technical solution when management can choose equally effective options.

Example: "Establish centralized tracking for access review cycles, assign backup reviewers for data owners, and escalate overdue cases; also verify revocation of privileges no longer appropriate."

Management must convert the treatment direction into an action plan with owners, due dates, resources, and completion evidence. Auditors must assess whether the plan resolves root causes and reduces risk rather than merely checking a formality box.

## 5. Evidence supporting findings

A credible finding must rest on relevant, sufficient, and traceable evidence from records, systems, observations, interviews, or external confirmations.

### 5.1. Common evidence sources

| Source | Examples | What to check |
|---|---|---|
| Policies and procedures | Access policy, change process, retention rules | Version, approver, scope, and effective date |
| Transaction records | Access requests, approvals, change tickets, review minutes | Completeness, validity, performer, and timestamp |
| System configurations | Roles, permissions, authentication rules, backup configs | Actual state, scope applied, and change history |
| Logs | Login, change, data access, and alert logs | Generating source, integrity, period, and edit/delete rights |
| Management reports | Access reports, incident reports, exception lists | Data source, extraction logic, and completeness |
| Observation | Observing access provisioning or incident handling | Observation conditions, timing, and representativeness |
| Interviews | Discussions with control owners and operators | Consistency with independent evidence and respondent role |
| External confirmations | Vendor or partner confirmations | Confirming source, scope, and independence |

No single evidence type is always sufficient for every conclusion. Owner explanations clarify processes but usually require corroboration with records or system data. A point-in-time configuration screenshot proves the observed state, not that the setting held across the entire period.

### 5.2. Sufficiency and appropriateness

Sufficiency concerns the quantity of evidence needed; appropriateness concerns relevance and reliability. Large volumes of documents do not ensure a strong conclusion if they fail to reflect the right object, period, or criteria.

For example, inspecting many standard employee access requests does not support conclusions about admin access if scope targets privileged accounts. Samples must cover appropriate privilege tiers, systems, and risk scenarios.

### 5.3. Sampling and extrapolation limits

When full-population testing is infeasible, auditors may use risk-based, random, or combined sampling. Audit workpapers must document population, selection method, sample size, period, and extrapolation limits.

When exceptions appear, determine whether they are isolated cases or signs of systemic error. Expand samples, test related groups, or analyze causes. Never use one exception to claim every transaction failed, nor dismiss a critical exception merely because sample percentage is low.

### 5.4. Preserving and protecting evidence

Technical evidence may contain sensitive details such as usernames, system addresses, vulnerabilities, personal data, or security configs. Restrict access, ensure integrity, record source and collection time, and follow retention rules. When citing evidence in reports, include only details necessary to explain the finding.

## 6. Evaluating finding severity

Finding severity helps the organization prioritize remediation and determine reporting levels. Ratings must follow an approved organizational methodology with clear definitions applied consistently.

### 6.1. Factors to consider

- Sensitivity and criticality of affected assets or processes.
- Current or potential scale and scope of impact.
- Likelihood and duration the weakness has existed.
- Detection, prevention, and recovery capability.
- Propagation potential to other systems, units, customers, or vendors.
- Legal, contractual, and mandatory obligations.
- Recurrence, finding history, and remediation delays.
- Degree to which risk appetite or limits are exceeded.

Do not rate findings solely by technical vulnerability scores or instance counts. A single exception may be critical if it involves admin access on a critical system; numerous minor deviations may signal a systemic issue.

### 6.2. Illustrative severity scale

| Level | Reference interpretation | Typical handling to consider |
|---|---|---|
| Critical | Very high risk or consequence to sensitive data, critical services, legal obligations, or operational continuity; key controls failed | Immediate reporting per process, immediate interim mitigation, oversight by authorized senior leadership |
| High | Significant risk, broad impact scope, or prolonged weakness; may exceed appetite | Prioritized remediation plan, management-level owner, and tight due date |
| Medium | Deviation requiring remediation with more bounded scope or impact; other controls mitigate part of the risk | Time-bound action, progress tracking, and verification |
| Low | Minor weakness, limited impact, or adequate compensating controls | Handle via normal plans and periodic tracking |
| Improvement opportunity | No material deviation identified, but practice could improve efficiency or consistency | Unit considers improvement based on benefit and resources |

This scale is illustrative and does not replace the organization's rating methodology. Reports must state the rationale for the chosen rating, especially when severity impacts due dates, approval authority, or escalation.

### 6.3. Distinguishing finding severity from risk rating

Finding severity evaluates the issue recorded in the audit per reporting methodology. Risk rating in the risk register evaluates a risk scenario per risk governance methodology. The two ratings may correlate but need not be identical.

A high finding may relate to a risk already logged as high, or indicate current risk assessments fail to reflect reality and need updating. Do not automatically alter risk register scores based solely on a finding label. Examine evidence, scenarios, controls, and the respective assessment methodology.

## 7. Identifying root causes

Sustainable remediation requires addressing the causes generating deviations. Fixing isolated instances allows issues to recur next period or surface in other systems.

### 7.1. Distinguishing immediate cause from root cause

Immediate cause is the closest factor leading to the observed condition. Root cause is the deeper design, governance, or operational condition allowing the immediate cause to persist.

Example:

- Condition: access of transferred employees was not revoked.
- Immediate cause: access change requests were not sent to the IAM team.
- Root causes may be: HR and identity management workflows are unintegrated; no owner is accountable for reconciliation; overdue metrics are unreported; responsibilities between business units and IT are unclear.

### 7.2. The "Why?" technique

Repeatedly asking "Why did this condition occur?" helps trace from symptoms to systemic conditions. However, avoid mechanical single-chain questioning. Corroborate each answer with evidence and consider multiple coexisting causes.

Example:

1. Why was access not revoked? Because HR change requests never reached the access administration team.
2. Why were requests not routed? Because offboarding only updated HR records without generating IAM tasks.
3. Why were no tasks generated? Because the two systems lack integration and mandatory manual reconciliation.
4. Why was there no reconciliation? Because post-transfer/termination verification accountability was never clearly assigned.

Cause conclusions must rest on corroborated workflows, configs, records, and interviews. If root cause is not fully verified, state the degree of uncertainty.

### 7.3. Examining governance-level causes

Causes may lie in outdated policies, unclear accountability, resource shortages, misaligned metrics, weak oversight, or approval mechanisms creating incentives to bypass controls. Cause analysis must remain objective, avoiding blaming individuals without evidence of behavior and responsibility.

## 8. Developing recommendations and action plans

Recommendations should aim to resolve causes or reduce risk. Management is accountable for choosing and executing actions; internal audit assesses whether responses resolve the issue.

### 8.1. Characteristics of good recommendations

- Directly linked to the finding's cause and consequence.
- Feasible and proportionate to risk level.
- State desired outcomes rather than generic demands.
- Consider potential creation of new risks or operational impacts.
- Verifiable with evidence.
- Avoid dictating a single technical solution when multiple options achieve the same goal.

Example of a weak recommendation: "Strengthen account management."

More specific recommendation: "Establish an automated mechanism generating access revocation requests upon staff transfers or terminations; designate backup contacts where integration is unavailable; track overdue requests and report exceptions monthly to system owners."

### 8.2. Components of an action plan

| Field | Content |
|---|---|
| Finding ID | Link to audit report and risk register if applicable |
| Action | Concrete tasks and expected deliverables |
| Cause addressed | Specify which cause the action resolves |
| Action owner | Manager accountable for completion |
| Supporting units | Teams providing data, engineering, or approvals |
| Resources | Personnel, budget, tools, and time |
| Due date | Start date, interim milestones, and completion date |
| Dependencies | Projects, vendors, changes, or prerequisite decisions |
| Completion evidence | Records, configs, logs, test results, or confirmations |
| Effectiveness criteria | How to verify risk reduction rather than merely procedural completion |
| Status | Not started, in progress, pending validation, overdue, or closed |

### 8.3. Evaluating management responses

Auditors must examine whether the response:

- Accepts or clearly explains disagreements with the finding.
- Identifies causes consistent with evidence.
- Proposes actions addressing causes and risks.
- Assigns an owner with sufficient authority and resources.
- Sets a timeline commensurate with finding severity.
- Defines completion evidence and verification approach.

If the unit disagrees with the finding, reconcile evidence and criteria. Resolve disagreements through professional dialogue and appropriate reporting mechanisms. Never drop a finding solely because the unit disagrees; nor cling to a conclusion when new evidence proves initial assessment inaccurate.

## 9. Communicating and verifying findings with the auditee

Discussing findings is vital for verifying accuracy, understanding causes, and ensuring reports do not overlook operational context.

### 9.1. Early, evidence-based communication

When potentially material issues surface, communicate early with appropriate contacts per audit procedure. Early communication helps units inspect data, supply missing files, and deploy necessary mitigations. For ongoing incidents or critical risks, escalate immediately per process rather than waiting for the closing meeting.

When presenting, state criteria, evidence, sample scope, and impact clearly. Give the unit opportunity to respond, provide supplemental information, and correct data errors. Record agreed points, remaining disagreements, and each party's rationale.

### 9.2. Verifying responses

Unit responses may contribute critical evidence. Auditors must verify the source, timing, and scope of new documents, checking whether they actually resolve the stated condition or explain only part of it.

For example, a unit supplies an email confirming access reviews occurred. Check whether the email lists reviewed privileges, reviewer, results, and remediation actions. A generic note stating "reviewed" may fail to prove the control met criteria.

### 9.3. Handling disagreements

If a unit disagrees on criteria, condition, cause, or severity, pinpoint the exact area of dispute. Hold discussions with process owners, audit management, and relevant specialists. If unresolved, the report must present each party's positions and evidence per rules, then escalate to the appropriate authority for review.

Never turn discussions into negotiations to downgrade ratings without evidence. Severity must reflect methodology and evidence; action deadlines may be adjusted when practical rationale and proper approval exist.

## 10. Process for developing and issuing findings

A reference workflow consists of the following steps:

### Step 1: Define audit criteria and objectives

Clarify audit objectives, scope, period, and evaluation requirements. Confirm criteria apply to the activity and were effective during the tested period.

### Step 2: Collect and verify evidence

Conduct interviews, inspect records, observe, analyze data, or test configurations. Record sources, timestamps, populations, samples, and limitations. Preserve sensitive evidence as required.

### Step 3: Identify conditions and deviations

Compare evidence against criteria. Describe conditions specifically, distinguishing verified facts from assumptions or potential exposures.

### Step 4: Analyze causes and risks

Discuss with stakeholders and inspect workflows and data to determine causes. Assess consequences, propagation potential, and materiality per approved methodology.

### Step 5: Draft the finding

Present criteria, condition, cause, consequence/risk, and remediation direction. Ensure objective, clear language without attributing blame unsupported by evidence.

### Step 6: Discuss and verify responses

Share drafts with the auditee, receive supplemental documents, verify them, and document disagreements. Adjust findings where evidence warrants.

### Step 7: Finalize rating and action plan

Assign severity per organizational methodology. Agree upon or document management responses, action owners, due dates, and verification criteria.

### Step 8: Approve and issue

Authorized personnel within internal audit review evidence quality, logic, severity, wording, and responses before issuing the report.

### Step 9: Track remediation

Log actions, monitor progress, and verify evidence. Close findings when defined criteria are met; escalate if overdue or residual risk is improperly handled.

```mermaid
flowchart TD
    A[Audit criteria and objectives] --> B[Collect evidence]
    B --> C[Compare criteria against practice]
    C --> D[Analyze causes and risks]
    D --> E[Draft audit finding]
    E --> F[Discuss and verify responses]
    F --> G[Finalize rating and action plan]
    G --> H[Approve and issue]
    H --> I[Track and verify remediation]
    I --> J{Meets closure criteria?}
    J -->|Yes| K[Close finding]
    J -->|No| L[Continue tracking or escalate]
    L --> I
```

## 11. Tracking and verifying remediation

A finding should only be closed when there is basis showing actions were executed and remediation goals achieved appropriately. A unit reporting "done" or supplying a single configuration screenshot does not automatically prove risk dropped.

### 11.1. Progress tracking

Tracking must record:

- Action owner and supporting parties.
- Original due date and approved changes.
- Interim milestones, dependencies, and blockers.
- Submitted evidence and missing portions.
- Interim risk while awaiting completion.
- Overdue items and notified management levels.

Critical or high findings require suitably frequent tracking. If timelines prove unrealistic or actions stall, management must explain, assess residual risk, and seek authorized approval. Extending due dates neither erases a finding nor automatically lowers severity.

### 11.2. Verifying effectiveness

Auditors must define what evidence proves actions resolved causes and reduced risk. Depending on the finding, this may involve:

- Inspecting actual configs and rights post-change.
- Sampling new transactions to verify control operation.
- Inspecting logs and alerts over an appropriate period.
- Observing the modified process.
- Reperforming tests or recovery exercises.
- Reconciling pre- and post-remediation data.
- Confirming with asset or process owners.

For example, if a finding involves quarterly access reviews, closure evidence is not merely a new procedure document. Verify access lists were reviewed, inappropriate privileges handled, owners assigned, and next-cycle tracking operated.

### 11.3. Finding closure criteria

Before closing, confirm:

1. Actions were executed across the committed scope.
2. Evidence has clear source, timestamp, and scope.
3. Causes were resolved or risk reduced per approved targets.
4. New or modified controls were tested for effectiveness where needed.
5. Residual risk was evaluated and accepted within authority if still present.
6. Related or dependent actions were resolved or transferred to another tracking record.

If only part of an action is complete, status may be updated partially, but do not close the whole finding while material risk remains. When management accepts residual risk, internal audit documents the decision and reports per governance; acceptance does not equal evidence of control effectiveness.

## 12. Handling overdue findings or unaccepted residual risk

When management fails to act on time or makes risk acceptance decisions potentially exceeding appetite, escalate per workflow. Internal audit must clearly communicate status, residual risk, delay rationale, and impact on organizational objectives.

Escalation triggers include:

- Overdue remediation for critical or high findings.
- Repeated extensions without evidence of risk reduction.
- Unit refusing action without proper analysis and approval.
- Residual risk exceeding approved appetite or limits.
- Signs of new incidents or harm during remediation delays.
- Recurring findings signaling systemic problems.

Internal audit must follow organizational reporting mechanisms and ensure authorized decision-makers receive complete information. Management owns risk acceptance decisions within its authority; internal audit evaluates and reports if risk levels appear misaligned with appetite or limits. Auditors never assume risk management authority on management's behalf.

## 13. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Internal auditor | Collect and evaluate evidence, develop findings, communicate objectively, and track remediation |
| Audit lead / Manager | Review quality, severity, logic, and report appropriateness |
| Chief Audit Executive | Approve reports per authority, protect independence, and escalate material issues |
| Auditee | Verify facts, provide responses, identify causes, and propose actions |
| Action owner | Accountable for execution, supplying evidence, and reporting progress |
| Risk owner | Assess residual risk, coordinate treatment, and submit acceptance per authority |
| Risk management / InfoSec | Support methodology, data, and tracking of risk portfolio issues |
| Executive leadership / Audit Committee | Review material findings, overdue actions, and risks exceeding appetite per governance |

Clear role separation ensures internal audit never designs or operates controls it must later evaluate. Auditees own operations and remediation actions; internal audit owns evaluation quality and report integrity.

## 14. Finding records and audit evidence

A finding record must allow reviewers to follow how conclusions formed and trace supporting evidence.

| Record element | Content to retain |
|---|---|
| Identification | Finding ID, engagement, related unit, and system |
| Criteria | Source, version, clause, and effective date |
| Condition | Event description, scope, period, and test results |
| Methodology | Population, sample, selection method, and executed procedures |
| Evidence | Documents, data, logs, interviews, observations, and source references |
| Cause | Analysis, evidence, and remaining assumptions |
| Consequence / Risk | Occurred impact or potential risk, plus rating rationale |
| Management response | Views, supplemental docs, and disputed points |
| Recommendation / Plan | Actions, accountable person, due date, and completion criteria |
| Approval | Reviewer, approver, and issue date |
| Follow-up | Progress, verification evidence, extension decisions, and closure conditions |

Records must be protected per sensitivity and retention policies. Do not include personal data, credentials, or technical details in reports beyond what is necessary. When using excerpts or screenshots, ensure readers can trace sources without exposing unrelated sensitive information.

## 15. Metrics for monitoring finding quality

Metrics help leadership and audit understand finding quality, action execution, and recurring issues. Use metrics for improvement—never turn them into quotas incentivizing auditors to inflate findings or units to close findings prematurely.

| Metric | Meaning | Interpretation notes |
|---|---|---|
| Rate of findings with complete criteria, condition, cause, and risk | Finding structural quality | Inspect evidence quality, not just field presence |
| Rate of action plans with owners and due dates | Accountability clarity | Assignees must have authority and resources |
| On-time action completion rate | Remediation progress | Break down by severity and delay causes |
| Overdue findings by severity | Risk unaddressed on time | Critical findings need proper escalation |
| Rate of findings closed post-verification | Evidence-based closure rigor | Do not count self-attestation as independent verification |
| Repeat finding count | Signs root causes remain unaddressed | Analyze by process, unit, and control type |
| Average time from issuance to remediation | Finding resolution speed | Examine distribution and severity, not just averages |
| Plan extension rate | Plan realism and execution capacity | Repeated extensions signal misaligned resources or priorities |

Every metric requires definitions, data sources, measurement periods, owners, and exception handling. Rising finding counts do not necessarily indicate declining controls; they may reflect broader audit scope or sharper detection. Combine metrics with severity, trends, causes, and evidence quality.

## 16. Complete example: finding on privileged access management

**Context:** An organization operates a customer data storage platform. Policy requires privileged accounts to have owners, approvals, quarterly reviews, and revocation when no longer needed. Internal audit tested account lists and records over the past two quarters.

**Criteria:** Identity and Access Management Policy v4 requires system owners to approve privileged rights prior to provisioning, review at least quarterly, and retain exception handling evidence.

**Condition:** Of 30 privileged accounts sampled, 9 lacked retrievable approval records and 12 lacked review evidence for at least one cycle. Three accounts belonged to transferred staff who still retained prior rights at testing time.

**Cause:** HR change workflows were not fully integrated with privileged access management. Reporting tools did not aggregate accounts across all environments, and no contact was assigned to track overdue review cycles.

**Consequence / Risk:** Unneeded privileged access may persist, increasing unauthorized data access or modification risk. Missing approval and review records also weaken accountability and early abuse detection. Audit found no evidence data was accessed without authorization; this is potential risk from control weaknesses.

**Severity:** High, under the organization's illustrative rating scale, because the asset stores customer data, privileged access has wide reach, and deviations span multiple accounts. Final rating must be confirmed per approved methodology and test scope.

**Recommendation:** Complete the privileged account inventory across all environments; assign owners and backups; link HR change events to access revocation workflows; establish periodic reviews with exception tracking; ensure access logs are stored independently.

**Management response and plan:** The unit accepted the finding and committed within 30 days to verify and revoke inappropriate access; within 60 days to complete inventories and processes; within 90 days to deploy tracking reports and test reviews. The system owner is accountable, the IAM team supports, and unit leadership approves.

**Closure verification:** Internal audit inspects updated account lists, approval files, revocation evidence, next-cycle review outcomes, and access logs. Having only a new workflow without operating evidence does not qualify for full closure.

This example illustrates how a finding connects criteria, condition, cause, risk, severity, response, and action. Numbers are for learning purposes only; real applications must use organizational data and methodology.

## 17. Common pitfalls

- **Writing findings like generic comments:** lacking specific criteria, scope, and evidence.
- **Confusing missing records with definite non-execution:** failing to check alternative storage before concluding.
- **Over-extrapolating from samples:** concluding for the whole system when sampling does not support extrapolation.
- **Using ineffective criteria:** citing policy versions inapplicable during the period.
- **Failing to separate actual harm from potential risk:** describing incidents as having occurred without evidence.
- **Blaming individuals too early:** ignoring process design, resources, systems, and management accountability.
- **Subjective severity ratings:** failing to apply scales or explain rating rationale.
- **Overly vague or prescriptive recommendations:** failing to address causes or bypassing valid management options.
- **Accepting responses without verification:** substituting explanations for evidence.
- **Closing findings upon procedural steps alone:** failing to verify effectiveness and residual risk.
- **Failing to escalate overdue findings:** leaving risks above appetite unreviewed by authorized leaders.
- **Failing to record disagreements and history:** losing the basis for conclusions and decisions.
- **Including excessive sensitive details in reports:** increasing exposure risk for data or technical specifics.

## 18. Self-check exercise

**Scenario:** During a backup audit for a contract management system, policy requires daily backups, at least one independent copy, and quarterly restore tests. The auditor inspects three months of records and observes daily backup logs exist, yet backup copies reside in the same administrative domain as the primary system. No restore test records exist for the past two quarters. Operations states no data loss has occurred and plans to purchase extra storage next quarter.

Perform the following tasks:

1. Identify criteria to cite and check effective versions.
2. Draft the condition based on available data, distinguishing verified facts from unknowns.
3. Analyze causes needing further verification before concluding.
4. Describe consequences and risks if both primary system and backups are affected together.
5. Propose a finding severity using a defined scale and explain the rationale.
6. Propose recommendations, action plan, owner, and evidence needed to close the finding.

A strong answer notes that daily backups have logs, yet the independent copy requirement is unmet if residing in the same admin domain, and restore test evidence is missing for two quarters. Lack of prior data loss does not prove control effectiveness. Verify configuration, admin privileges, ability to delete or alter copies, reasons for missed tests, and recovery capability. Plans should establish independent copies, schedule restore tests with retained results, and define due dates and owners.

## Conclusion

An audit finding is a well-founded audit result describing the gap between criteria and actual condition, explaining causes, consequences or risks, and improvement directions to consider. Quality findings rest on appropriate evidence, objective phrasing, consistent methodology-based ratings, and discussions with relevant units for verification. Management owns remediation plans; internal audit tracks and verifies effectiveness prior to closure. Managed end-to-end from formation to remediation, findings help organizations resolve root causes, reduce risk, and elevate governance quality.

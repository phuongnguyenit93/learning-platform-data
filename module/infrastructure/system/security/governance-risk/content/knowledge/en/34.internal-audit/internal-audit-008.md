# Audit Follow-up

An internal audit may uncover unreviewed access rights, unrecoverable backups, vendors failing commitments, or expired security exceptions. Audit reports help organizations understand issues and impact, yet governance value is realized only when remediation actions are executed, backed by evidence, and address root causes.

**Audit follow-up** is the process of tracking auditee responses, monitoring progress on agreed actions, verifying evidence, and evaluating whether findings have been appropriately resolved. This activity ensures management commitments and recommendations translate into real operational changes while keeping authorized leadership informed of remaining risks.

In the **SECURITY_GOVERNANCE_RISK** module, audit follow-up supports the information security risk governance lifecycle: uncovering control gaps, pinpointing causes and impacts, assigning owners, deploying responses, tracking residual risk, and retaining evidence for decisions and audits. This lesson focuses on organizing systematic tracking, verifying results, and reporting unresolved issues.

## 1. What is audit follow-up?

Audit follow-up is the post-issuance activity after an audit report is released or audit results are agreed upon. Its goal is to determine which actions the auditee executed, whether they met due dates and scope, whether evidence is reliable, and whether actions reduced risk as intended.

An audit finding typically describes a condition failing criteria, along with cause, consequence, or risk. Management responds with an action plan specifying tasks, owners, and due dates. Audit follow-up monitors execution and inspects outcomes per internal audit's methodology.

For example, an audit discovered that privileged accounts belonging to transferred employees retained production access. Management may commit to reconciling HR rosters, revoking unneeded rights, automating notifications, and conducting periodic reviews. Follow-up must verify:

- Were the accounts cited in the finding addressed?
- Do similar accounts exist outside the audit sample?
- Was the new workflow deployed across the entire scope?
- Is evidence of provisioning, modification, and revocation traceable?
- Does the new control operate stably across one or more cycles?
- Does residual unauthorized access risk fall within acceptable limits?

Audit follow-up does not merely count completed recommendations. It must evaluate whether actions resolved the issue and reduced risk to an appropriate level.

## 2. Why perform audit follow-up?

Without follow-up, reports may stop at merely documenting issues. Important findings can linger across periods, remediation plans can stall, or actions may address only immediate symptoms.

Audit follow-up delivers the following value:

**Ensures accountability.** Management units know who is accountable, what must be finished, by when, and what evidence is required.

**Reduces remaining risk.** Tracking detects when actions miss objectives, new controls fail to operate, or risk remains above appetite.

**Prioritizes resources.** Leadership can spot critical findings, overdue actions, recurring issues, and support needs.

**Assesses remediation quality.** Checking evidence separates paper completion from changes actually operating in practice.

**Uncovers systemic issues.** Multiple findings may share root causes such as missing owners, incomplete asset data, weak change processes, or insufficient operational capacity.

**Provides an audit and governance trail.** Tracking records document responses, decisions, evidence, extensions, and closures.

Follow-up also helps evaluate audit quality itself. If many recommendations are misunderstood, infeasible, or repeatedly revised, internal audit may need to revisit how findings are phrased, consultation depth, and recommendation practicality.

## 3. Distinguishing management and internal audit responsibilities

A core principle is that **management owns remediation; internal audit tracks and independently evaluates**. If internal audit designs, deploys, or operates remediation measures on management's behalf, independence during re-evaluation may be compromised.

| Role | Responsibility in follow-up |
|---|---|
| Management / Auditee | Decide remediation approach, allocate resources, execute actions, and manage risks within accountability |
| Action owner | Coordinate tasks, ensure progress, supply evidence, and report blockers |
| Risk owner | Assess residual risk and propose or decide acceptance within authority |
| Control owner | Design, deploy, and maintain assigned controls |
| Internal audit | Maintain tracking register, request updates, inspect evidence, verify outcomes, and report status |
| Senior leadership / Audit Committee | Oversee critical findings, handle overdue issues, and review risks exceeding authority |
| GRC / Risk / Compliance | Support aggregation, track indicators, and coordinate per the organization's governance model |

Internal audit may discuss target criteria and evidence requirements to clarify expected outcomes. However, management must independently select and remain accountable for the remediation method. Auditors should never become operators of controls they must subsequently evaluate.

If management believes a recommendation need not be implemented, it must explain the rationale and accept accountability for that decision within its authority. Internal audit evaluates whether the accepted risk exceeds levels the organization can tolerate and escalates per the audit charter, policies, and related workflows.

## 4. Elements to track for an audit finding

A finding must be described clearly enough to translate into actions and verify results.

| Element | Content |
|---|---|
| Finding ID | Unique ID linking report, plan, and evidence |
| Criteria | Policy, standard, procedure, obligation, or control objective used for evaluation |
| Actual condition | What occurred or was not performed |
| Cause | Immediate and root reasons leading to the condition |
| Impact / Risk | Consequences or potential impact on assets, operations, and objectives |
| Priority level | Classification per organizational methodology and criteria |
| Recommendation or expectation | Target outcome or proposed treatment direction |
| Management response | Unit's views, approach, and commitments |
| Remediation action | Concrete tasks, deliverables, and completion criteria |
| Action owner | Person accountable for execution |
| Due date | Target completion date and interim milestones |
| Evidence | Documents, data, configs, or test results proving the action |
| Follow-up status | Not started, in progress, pending validation, overdue, closed, or equivalent |

Findings should state both criteria and actual condition. For example, "poor access management" does not yield clear action. Better phrasing: "In a sample of 40 privileged accounts, 6 lacked current approval evidence and 3 belonged to transferred staff; access lists were not reconciled against HR data on the required cycle."

Clearer descriptions help management pinpoint causes and design actions, while giving internal audit concrete grounds to specify verification evidence during follow-up.

## 5. Building a remediation action plan

An action plan represents management's commitment to resolving a finding. Plans should focus on causes and risks rather than describing purely formal activities.

A sound plan requires:

- **Concrete actions:** specify the changes to be made, subjects, and scope.
- **Expected outcomes:** describe the post-remediation state.
- **Causes addressed:** explain which causes each action resolves.
- **Owner:** identify the person ultimately accountable for progress.
- **Resources and dependencies:** specify budget, personnel, technology, or coordinating units.
- **Timeline:** establish completion dates and interim milestones.
- **Completion evidence:** define documents or data to provide.
- **Verification criteria:** specify how internal audit will assess outcomes.

### Distinguishing immediate actions from sustainable actions

Some findings require immediate risk containment before deploying long-term changes.

Example for former employee accounts:

- Immediate action: lock or revoke privileges on identified accounts.
- Medium-term action: review all accounts in the same group and verify current rights.
- Sustainable action: integrate HR workflows with IAM, trigger automated revocation, and monitor exceptions.
- Verification: test sample new HR events to ensure revocation flows operate properly.

Immediate actions cut short-term exposure, but do not replace resolving root causes. Revoking only sampled accounts without fixing workflows invites recurrence.

### Checking plan feasibility

Before accepting a plan, examine:

1. Do actions address stated causes and risks?
2. Does scope cover all affected systems or units?
3. Does the owner possess sufficient authority and resources?
4. Are timelines realistic with interim milestones?
5. Are there vendor or cross-project dependencies?
6. Can evidence be generated and verified?
7. How is risk managed while awaiting completion?

If a plan merely states "retrain staff" when the cause is an access workflow lacking approval gates, the plan fails to address the true cause.

## 6. Prioritizing follow-up

Tracking frequency and escalation intensity should match finding risk. Organizations should use an approved classification methodology with clear criteria.

| Illustrative priority tier | Characteristics | Suggested tracking approach |
|---|---|---|
| Critical | Major potential impact on sensitive data, critical operations, mandatory obligations, or operational continuity | Frequent updates, early escalation, interim mitigations required, priority verification |
| High | Significant risk, weak critical controls, or high recurrence likelihood | Short periodic reviews, interim milestone tracking, and management reporting |
| Medium | Deviation needing remediation with bounded impact and likelihood | Track against agreed milestones and verify evidence |
| Low | Gap with limited impact and adequate management measures | Track periodically or during routine review cycles |

Tier names and thresholds vary across organizations. Never assign levels solely by deviation count; weigh assets, data, likelihood, impact, obligations, existing controls, and residual risk.

Priority also shapes verification rigor. A critical finding may require direct inspection, independent data reconciliation, and effectiveness checks over an operating cycle. A lower finding may be verified via records and appropriate sample testing.

## 7. Audit follow-up process

A practical workflow can follow eight steps.

### Step 1 – Issue and register finding

Once the report is issued or agreed per process, internal audit assigns an ID and records severity, content, accountable unit, and report recipients. The finding enters the centralized tracking register.

### Step 2 – Receive management response

The auditee responds regarding finding accuracy, cause, treatment plan, owner, and due date. Disagreements must be documented with rationale and resolved via discussion or escalation mechanisms.

### Step 3 – Review and align on plan

Internal audit reviews whether the plan addresses the issue and is verifiable. Management remains the decision-maker and accountable party for actions. Unresolved differences must be documented.

### Step 4 – Track progress

Action owners update status, milestones, blockers, and evidence. Internal audit tracks according to priority level and agreed schedules.

### Step 5 – Receive and evaluate evidence

When management reports completion, internal audit inspects evidence, compares against criteria, and determines whether supplemental procedures are required.

### Step 6 – Verify effectiveness

For material findings or controls requiring operational runtime, sample testing, observation, reperformance, or inspecting a post-deployment cycle's data may be needed.

### Step 7 – Close, continue tracking, or escalate

If actions meet criteria, close the finding per procedure. If evidence is insufficient or effectiveness unproven, keep it open with supplemental actions. If overdue, risk rises, or management fails to act, escalate.

### Step 8 – Report and archive records

Update the tracking register, report to leadership, and archive decision history, evidence, verification, extensions, and closures. Records must allow someone else to reconstruct the resolution path.

## 8. Finding statuses and lifecycle

Organizations should define clear statuses within the tracking register or management tool.

| Status | Meaning | Transition condition |
|---|---|---|
| Open / Issued | Finding has been logged and issued | Response or plan received |
| Action agreed | Plan and accountability agreed | Execution begins |
| In progress | Action is being implemented | Management reports completion or updates plan |
| Pending validation | Management reports completion; awaiting audit verification | Evidence accepted or requires supplement |
| Validation in progress | Audit is checking evidence or effectiveness | Criteria met or gaps found |
| Overdue | Past due date without agreed completion | New plan, escalation, or other handling |
| Reopened | Finding reopened due to ineffective action or recurrence | Supplemental action and re-verification |
| Closed | Closure criteria met per process | Archive records and include in outcome reports |
| Risk accepted / Action not taken | Management decides against action or accepts risk within authority | Reviewed, approved, and escalated per policy |

Never treat "In progress" as proof risk has dropped. Likewise, "Pending validation" only indicates management reported completion; conclusions on adequacy require verification.

Different organizations use varying status names. What matters is clearly defining statuses, update permissions, and required evidence for transitions.

## 9. Tracking due dates and handling overdue findings

Due dates must reflect risk level, complexity, resources, and dependencies. Never set dates solely to match reporting calendars if the plan is unfeasible.

### 9.1. Setting tracking milestones

For important findings, include milestones beyond the final completion date:

- Owner and plan confirmation date.
- Immediate containment completion date.
- Design or configuration completion date.
- Testing and acceptance date.
- Production go-live date.
- Evidence submission date.
- Effectiveness check or re-assessment date.

Milestones surface delays before final deadlines arrive.

### 9.2. Handling overdue findings

When a finding goes overdue:

1. Identify delay causes and incomplete work.
2. Assess risk during continued exposure.
3. Verify whether interim controls remain effective.
4. Require management to provide a substantiated revised plan and date.
5. Escalate per severity and workflow.
6. Record decision-maker, rationale, and next review date.

For critical findings, do not wait for scheduled periodic reports if delays significantly elevate risk. Notify authorized levels immediately per the charter and internal processes.

### 9.3. Due date extensions

Extensions must be treated as new management decisions. Records should state reasons, progress achieved, remaining work, delay impact, interim controls, new completion date, and approver.

Repeated extensions signal a need for analysis. Root causes may be budget gaps, vendor dependencies, unrealistic plans, unclear accountability, or misaligned priority. Internal audit should report this trend rather than merely updating due dates.

## 10. Verifying completion evidence

Evidence must prove actions were implemented across the intended scope and achieved desired outcomes. A single "completed" email or isolated screenshot may not suffice.

### 10.1. Types of evidence

| Evidence type | Examples |
|---|---|
| Policies and procedures | Approved versions, effective dates, and change history |
| Technical configurations | IAM settings, MFA policies, backup configs, or network rules |
| System data | Account lists, provisioning/revocation logs, job reports |
| Process records | Tickets, requests, approvals, minutes, and handling history |
| Test results | Restore tests, config checks, permission tests, or reperformance results |
| Training and communications | Content, audience, timing, and confirmation results |
| Vendor evidence | Assurance reports, review minutes, service confirmations, and related clauses |
| Operational metrics | Multi-period tracking reports, error rates, and turnaround times |

### 10.2. Evaluating evidence quality

Examine:

- **Relevance:** does evidence directly prove the action or target outcome?
- **Completeness:** does it cover all relevant systems, users, and periods?
- **Accuracy:** has data been reconciled or reasonableness-checked?
- **Timeliness:** does evidence reflect post-remediation state?
- **Provenance:** can system, creator, date, and generation method be verified?
- **Integrity:** can alterations or missing data be detected?
- **Traceability:** can another reviewer re-verify it?

For example, an MFA config screenshot may prove the feature was enabled on one account at one moment. To verify system-wide remediation, inspect the full in-scope account list, coverage report, exception checks, and evidence for remaining accounts.

### 10.3. Distinguishing implementation evidence from effectiveness evidence

Implementation evidence shows a measure was placed into use. Effectiveness evidence shows the measure operates properly and meets objectives under real conditions.

Example:

- Implementation: access review procedure was issued.
- Operation: managers executed reviews during the period.
- Outcome: inappropriate privileges were detected and revoked within SLAs.
- Effectiveness: checks across subsequent cycles confirm the workflow continues detecting and handling improper access.

For simple actions, implementation evidence may suffice. For critical findings involving periodic controls, operating and effectiveness evidence over an appropriate period is required.

## 11. Finding closure criteria

A finding should only be closed when criteria defined in internal audit's methodology are met. Typical criteria include:

1. Action executed within exact finding scope.
2. Root cause resolved or appropriate management solution applied.
3. New or modified control deployed.
4. Sufficient, reliable evidence provided.
5. Effectiveness verified commensurate with risk level.
6. Residual risk assessed and handled within authority.
7. Exceptions or remaining items clearly documented.
8. Accountable person confirmed and records updated.

Not every finding requires waiting months to close. If the action is revoking a specific improper privilege and reliable system evidence exists, verification can finish immediately. However, if the action deploys a quarterly access review workflow, observe at least one cycle or sufficient evidence to judge operational effectiveness.

### Partial closure

If a finding spans multiple actions or systems, the organization may permit partial closure when policy allows and remaining parts are tracked separately. Avoid closing an entire finding while a critical component remains unresolved.

Actions or sub-findings can be split and linked to the parent ID to clarify accountability and deadlines.

### Reopening findings

Consider reopening a finding when:

- Supplied evidence fails to reflect actual state.
- Actions were only partially deployed.
- New controls fail or do not operate as designed.
- Similar issues recur.
- Remediation scope omitted affected systems or units.
- Residual risk was not assessed or accepted within proper authority.

Reopening is not punitive; it ensures tracking records accurately reflect risk status.

## 12. When management declines recommendations or accepts risk

Sometimes management declines a recommendation due to cost, dependencies, strategy shifts, or believing risk already sits within limits. This is a management decision, but must be documented and reviewed within authority.

Records must state:

- Finding and related risks.
- Reason for non-implementation or choosing an alternative.
- Impact analysis and residual risk.
- Alternative options evaluated.
- Risk acceptor and authority basis.
- Expiration date or re-review conditions.
- Internal audit's opinion if risk appears above limits or insufficiently assessed.

Internal audit does not accept risks on management's behalf. If the CAE believes management accepted a risk level potentially misaligned with organizational appetite or risk capacity, the issue must be discussed and escalated per the audit charter and governance mechanisms.

Distinguish authorized risk acceptance from inaction. Non-response, missing deadlines, or failing to provide evidence never count as valid risk acceptance.

## 13. Risk-based follow-up and verification methods

Not every finding requires identical follow-up frequency or testing depth. Methods should match severity, pace of change, and action nature.

| Situation | Appropriate follow-up method |
|---|---|
| Critical finding, rapidly rising risk | Frequent updates, short-milestone evidence checks, immediate escalation on delays |
| Configuration or access changes | Direct inspection of configs, permission lists, and logs |
| Periodic process changes | Inspect docs, sample records, and evaluate one or more cycles |
| System upgrades | Inspect plans, test results, sign-off, and operational status |
| Training or awareness | Inspect content, audience, completion rates, and comprehension checks where fitting |
| Vendor remediation | Inspect independent reports, contractual evidence, assessment outcomes, and internal responsibilities |
| Policy updates | Inspect approval, publication, effective date, and rollout to relevant audiences |

Methods may include:

- Document and record inspection.
- Multi-source data reconciliation.
- Direct configuration inspection or observation.
- Sampling transactions or accounts.
- Reperforming a control step.
- Interviewing operators and owners.
- Multi-period metric inspection.
- Reviewing other independent audits or assessments when scope matches.

Verbal interviews or confirmations clarify context but should never serve as the sole basis to close critical findings. Verification rigor must match risk and evidence reliability.

## 14. Audit findings tracking register

Organizations must maintain a centralized tracking register or equivalent tool to control statuses, accountability, and history.

| Field | Content |
|---|---|
| Finding ID | Unique finding identifier |
| Audit / Report | Engagement name and code |
| Auditee | Accountable department |
| Finding details | Criteria, condition, cause, and impact |
| Severity | Priority tier per internal methodology |
| Risk ID / Control ID | Links to related risks and controls |
| Agreed action | Description of deliverables and required tasks |
| Action owner | Accountable individual |
| Due date | Approved completion date |
| Interim milestones | Implementation and verification milestones |
| Status | Open, In progress, Pending validation, Overdue, Closed, or equivalent |
| Progress | Status and remaining work |
| Evidence | Reference code or archive location |
| Verification result | Pass, fail, supplemental needed, or limitations |
| Residual risk | Post-action assessment and related decisions |
| Extension / Escalation | Rationale, approver, date, and conditions |
| History | Status changes, updater, and timestamps |

The register needs appropriate access controls since it holds info on weaknesses, critical systems, and open issues. Retain change history to preserve traceability; never overwrite old values without an audit trail.

## 15. Follow-up metrics and reporting

Metrics help leadership grasp issue scale, delay severity, and remediation effectiveness. Useful metrics include:

| Metric | Interpretation |
|---|---|
| On-time action completion rate | Actions completed on time divided by total actions due in the period |
| Overdue finding count | Findings incomplete past due date |
| Open finding age | Time elapsed from issuance to reporting date |
| Open critical finding rate | Unclosed critical findings relative to total critical findings |
| Validation rejection rate | Actions reported done with insufficient evidence relative to submitted validations |
| Recurrence rate | Similar issues reappearing within the period or subsequent periods |
| Extension count | Actions or findings extended, broken down by severity and cause |
| Average validation turnaround | Time from receiving complete evidence to verification result |

Define numerators, denominators, measurement periods, and data sources clearly. For instance, on-time completion rate should exclude actions not yet due from the denominator if aiming to measure commitments due within the period.

### Reporting to leadership

Management reports should focus on:

- Open critical findings.
- Overdue findings and causes.
- Repeatedly delayed actions.
- Units or processes with recurring findings.
- Residual risks exceeding appetite or needing decisions.
- Budget, staffing, or cross-unit support needs.
- Risk acceptance decisions and escalation opinions.

Do not report only overall completion percentages. A 95% rate can mask one unaddressed critical finding. Present aggregate figures alongside material cases and trends.

## 16. Analyzing recurring findings and systemic causes

A recurring finding may indicate prior actions fixed only symptoms, remediation scope was insufficient, or new controls were not sustained.

When issues repeat, examine:

- Were prior root causes identified accurately?
- Did actions actually change processes, responsibilities, or technology?
- Were controls sustained after the project team disbanded?
- Did owners or operators change?
- Are other systems or units similarly affected?
- Did metrics and monitoring detect issues early enough?
- Are resources or management priority lacking?

For example, consecutive audits uncover inappropriate accounts. If each time the unit merely revokes sampled accounts, the issue persists. Root causes may be unintegrated HR-to-IAM data, unclear notification duties, or missing periodic access reviews.

Internal audit can aggregate findings thematically to expose cross-cutting issues across identity management, changes, backups, vendors, or exception governance. Thematic analysis helps leadership fix causes at process or enterprise levels.

## 17. Practical example: following up on a privileged access finding

An internal audit of a financial system identified 12 privileged accounts: 4 lacked current approval evidence, 2 belonged to transferred staff, and 1 service account lacked a recorded owner. The finding was rated High because the accounts could modify critical data and configs.

### 17.1. Management action plan

| Action | Owner | Illustrative timeline | Required evidence |
|---|---|---|---|
| Verify and revoke unneeded privileges | IAM Manager | 5 days | Before/after lists, revocation logs |
| Assign owner to service account | Application Manager | 10 days | Account record and owner confirmation |
| Review all privileged accounts | System Manager | 20 days | Complete list, sign-offs, and deviations |
| Establish unified access approval workflow | IAM Process Owner | 45 days | Procedure, config, and approval records |
| Automate HR change reconciliation against accounts | IAM Manager with HR | 60 days | Integration output, logs, and test results |
| Verify effectiveness across next review cycle | Control Owner | After one operating cycle | Review report, remediation actions, and verification results |

Timelines above are illustrative. In practice, management must set due dates aligned with risk and resources and obtain approval per procedure.

### 17.2. Tracking progress

At Day 5, the IAM Manager supplies revocation lists and system logs. Internal audit reconciles cited accounts against current state and confirms improper privileges were revoked. The immediate action can be verified complete.

At Day 20, the unit reports all privileged accounts were reviewed. Internal audit inspects the full inventory, reconciles against IAM, and samples confirmation records. If unlisted accounts or unapproved privileges appear, the action fails criteria.

At Day 45, the new procedure is issued, yet no real transactions have flowed through it. Internal audit can confirm document approval, but cannot yet conclude operating effectiveness. The finding stays pending effectiveness validation.

After the next review cycle, internal audit inspects sample access requests, HR data, access lists, and handling evidence. If the workflow detects and revokes improper rights on time, evidence supports closing the action per agreed criteria.

### 17.3. Non-compliance / delay case

Suppose HR-IAM integration is delayed and the unit requests a 30-day extension. The owner must state cause, progress, interim controls, and risk assessment during the wait. Internal audit documents, evaluates rationale, and escalates per severity if delay significantly increases risk.

Extensions do not automatically close findings. Completed actions may be verified separately; integration and long-term controls remain open until criteria are met.

## 18. Common pitfalls in audit follow-up

**Closing findings when management reports completion.** Evaluate evidence and goal achievement, especially for critical controls.

**Fixing only sampled cases.** Examine full scope and root causes to prevent recurrence.

**Plans listing activities without outcomes.** "Hold training" omits target audience, content, expected results, and verification method.

**Missing clear owners or due dates.** Findings easily slip or bounce between units.

**Repeated extensions without cause analysis.** Check resources, dependencies, priority, and plan feasibility.

**Using overall completion rates to mask critical findings.** Reports must separate critical and overdue issues.

**Internal audit implementing remediation itself.** This compromises independence upon re-evaluation. Management must own execution.

**Failing to assess residual risk.** An action may finish while leaving residual risk needing treatment or authorized acceptance.

**Failing to reopen findings upon recurrence.** Statuses must reflect remediation effectiveness, not just project progress.

**Failing to keep decision history.** Missing trails on extensions, escalations, evidence, and verification weaken accountability.

## 19. Case study exercise

An internal audit of backup and recovery found:

- Two critical systems were missing from the backup inventory.
- Several backup jobs failed, yet alerts were not routed to accountable staff.
- Most recent restore test results were overdue.
- No management evidence confirmed RTO/RPO targets for a key application.

Management committed to updating inventories, configuring alerts, running restore tests, and confirming recovery targets within 60 days.

### Tasks

1. Rewrite the finding using criteria, condition, cause, and risk structure.
2. Propose immediate and sustainable actions.
3. Assign action owners and interim milestones.
4. Define required evidence to verify each action.
5. Distinguish implementation evidence from effectiveness evidence.
6. Propose tracking steps if the restore test fails.
7. Define finding closure conditions and escalation triggers.

### Analysis guidance

Immediate actions may include verifying the two omitted systems, taking valid backups, checking alerts, and assessing current recoverability. Sustainable actions require updating inventory workflows, integrating asset changes with the backup platform, configuring alert recipients, and scheduling tests.

Evidence includes reconciled asset lists, backup configs and logs, restore test results, RTO/RPO confirmation minutes, failure-handling records, and review schedules. Internal audit must inspect full inventory completeness—not just the two cited systems—and verify controls operate across an appropriate period.

If restore testing fails, do not close the finding merely because a test occurred. Assess cause, impact, interim mitigations, and remediation plans. If risk exceeds limits or impairs critical operations, escalate per governance workflow.

## 20. Knowledge check

**Question 1.** What is the primary goal of audit follow-up?

- A. For internal audit to directly implement all recommendations.
- B. Track and verify management actions to resolve findings and reduce risk.
- C. Close all findings before the next audit cycle.
- D. Merely update completion dates in a tracking sheet.

Answer: **B**. Management owns remediation; internal audit tracks, verifies, and reports.

**Question 2.** A unit emails that MFA has been enabled. Can the finding be closed across the entire system immediately?

Answer: **No**. Verify account scope, actual configuration, exceptions, and operating evidence matching objectives.

**Question 3.** Why must remediation actions address root causes?

Suggested answer: If only isolated instances are fixed without changing root causes, the issue may recur across other accounts, systems, or units.

**Question 4.** When should a closed finding be reopened?

Suggested answer: When evidence was inaccurate, actions were only partially completed, new controls fail, or similar issues recur.

**Question 5.** Who is responsible for executing remediation plans?

Answer: **Management and assigned action owners**. Internal audit preserves independence, tracks, and verifies outcomes.

**Question 6.** Why must overdue findings be escalated according to severity?

Suggested answer: Because delays allow risk to persist or grow. Leadership must know causes, interim measures, resource needs, and required decisions.

**Question 7.** Distinguish implementation evidence from effectiveness evidence.

Suggested answer: Implementation evidence confirms a measure was placed into use; effectiveness evidence demonstrates the measure works properly and achieves objectives in real conditions.

---

Audit follow-up ensures audit findings translate into accountable actions and verifiable outcomes. When every finding has an owner, plan, due date, evidence, verification criteria, and escalation path, the organization can monitor remaining risk, resolve recurring issues, and provide reliable data for leadership, audits, and governance decisions.

# Ensuring Control Performers

A control only creates value when executed by someone with sufficient competence, granted proper authority, given clear instructions, and provided the necessary conditions to complete the work. An access approval process may be well designed yet still fail if approvers do not understand the request, fail to verify business need, or approve out of habit. A log review activity may be scheduled daily yet be ineffective if performers cannot recognize anomalous indicators or lack authority to escalate.

**Ensuring control performers** is the set of activities aimed at confirming that individuals or groups assigned to operate a control possess adequate competence, authority, appropriate independence, resources, and guidance to execute the control as designed, consistently, and verifiably. This activity also encompasses monitoring, quality assessment, maintaining competence through personnel changes, and handling deviations.

In information security governance, ensuring performers bridges control design and practical operation. The organization needs to know who executes, who reviews, who is accountable when a control goes unexecuted, and what evidence proves quality completion.

## Learning Objectives

After this lesson, learners can:

- Explain why performer competence and working conditions directly impact control effectiveness.
- Define requirements for roles, competence, authority, training, and resources for each control.
- Distinguish between performer, reviewer, approver, and control owner.
- Design appropriate segregation of duties mechanisms and conflict-of-interest management.
- Identify evidence to retain to prove performers completed the control.
- Establish monitoring, quality assessment, and handling of incorrect or missed execution.
- Maintain competence and continuity during personnel, role, or technology changes.

## 1. Why Ensure Control Performers?

Controls typically involve people, processes, and technology. Although automated tools can assist, humans typically still must configure, review exceptions, handle alerts, approve, or make escalation decisions. If performers lack sufficient competence or suitable working conditions, controls may exist on paper yet fail to achieve their objectives.

### Reducing operational and judgment errors

Performers need to understand the control purpose, required steps, pass criteria, and how to handle unusual cases. If they merely follow a checklist of actions without understanding the objective, they may mark items complete even when issues remain unresolved.

### Ensuring controls are executed at the right time

Some controls are time-sensitive, such as revoking permissions upon employee termination, handling critical alerts, or reviewing emergency changes. Performers need to know deadlines, request channels, and action authorities so control gaps do not form.

### Protecting independence and objectivity

A person creating a transaction should not be the sole approver of that transaction if the control requires independent approval. Ensuring performers helps detect conflicts of interest, overly broad permissions, and cases where one individual can self-create, self-approve, and self-verify work.

### Producing reliable evidence

Organizations must prove who performed the action, when, on what subject, based on what information, and with what outcome. Evidence must tie to actual actions and be traceable.

### Maintaining controls during organizational changes

Leave, resignation, transfers, vendor changes, or technology changes can eliminate the person who knows how to operate a control. Backup and handover plans keep controls running without depending on a single individual.

## 2. Performers and Related Roles

A control can involve multiple roles. Organizations need to distinguish responsibilities to avoid omissions or overlaps.

| Role | Typical Responsibilities |
|---|---|
| Control owner | Accountable for control objective, design, resources, effectiveness, and improvement |
| Control performer | Executes control steps per defined process, deadlines, and criteria |
| Reviewer | Checks quality, completeness, and validity of execution |
| Approver | Makes decisions within authority based on information and evidence |
| Direct manager | Allocates staffing, assigns tasks, monitors workload, and addresses capability issues |
| Risk owner | Identifies the risk the control must treat and evaluates residual risk |
| Information Security / GRC team | Provides specialist requirements, guidance, monitoring, and aggregates control status |
| Internal audit | Independently evaluates design, operation, and evidence within audit scope |

One person may assume multiple roles in low-risk controls if policy allows. However, avoid letting the same person execute, approve, and verify an activity requiring independence. The control owner retains ultimate accountability for whether the control achieves its objective, even when tasks are delegated to staff or vendors.

### Performer is not synonymous with control owner

The performer carries out concrete operational steps. The control owner holds broader accountability for design, assignment, resources, monitoring, and addressing shortcomings. An employee might perform monthly access reviews, while a department head or control owner is accountable for ensuring the review scope is complete and improper permissions are remediated.

## 3. Defining Requirements for Performers

Requirements must stem from the objective and risk the control must address. Do not rely solely on job titles or years of experience.

### Knowledge

Performers need to understand relevant policies, procedures, systems, data, and criteria. For example, access reviewers must understand business roles, account classifications, special privileges, and access termination workflows.

### Skills

Skills may include using tools, analyzing data, verifying identities, recognizing anomalous signs, recording evidence, handling exceptions, and communicating during escalations.

### Experience

Some controls require experience handling complex situations, such as incident analysis, approving architecture changes, or assessing vendor risks. For newcomers, direct supervision or enhanced review may be needed.

### Authority

Performers need just enough access, approval authority, or escalation authority to complete their tasks. Do not grant broad admin rights merely for convenience. If a performer is only tasked with detecting without authority to report or request remediation, the control will lack effectiveness.

### Independence and integrity

Some activities require performers to have no direct stake in the tested outcome. Conflicts of interest, reporting lines, or situations involving self-review of one's own work must be declared and addressed.

### Capacity and time

Performers need adequate time, tools, and support to complete controls. Assigning too many duties or setting unrealistic deadlines can lead to check-the-box actions, omissions, and delays.

## 4. Competence Matrix for Controls

A competence matrix helps define minimum requirements and assess gaps among performers. It can be structured by control, role, or task group.

### Reference competence levels

| Level | Description |
|---|---|
| 1 — Awareness | Understands basic purpose and terminology; requires guidance when executing |
| 2 — Supervised execution | Performs standard steps per guidance; requires an experienced reviewer |
| 3 — Proficient | Independently executes routine work, identifies exceptions, and retains appropriate evidence |
| 4 — Advanced | Handles complex situations, coaches others, assesses quality, and proposes improvements |

These levels are internal management tools, not professional certifications. Organizations need to describe observable behaviors for consistent evaluation.

### Example competence matrix

| Control | What Performers Must Know | Suggested Minimum Level | Reviewer |
|---|---|---|---|
| Access review | Business roles, special privileges, revocation process | 3 | Data manager or system owner |
| Change approval | Change classification, impact, testing, and rollback plan | 3 | Independent change manager |
| Alert review | Log sources, severity, attack indicators, escalation | 2–3 | SOC lead or delegate |
| Backup testing | Data scope, integrity, recovery procedures | 3 | Service/BCM owner |
| Vendor assessment | Service scope, assurance evidence, clauses, and dependencies | 3 | Vendor risk manager |

Minimum levels must be adjusted for complexity and consequences if the control fails. A single control may require multiple people with different competencies, such as a data collector and a subject-matter evaluator.

### Assessing competence gaps

Compare current capability against role requirements. Gaps can be closed through training, on-the-job coaching, mentoring, appropriate certifications, adding staff, or hiring specialists. If requirements cannot be met immediately, apply additional oversight and limit task scope.

## 5. Training and Confirming Execution Capability

Training must tie to concrete tasks. Completing a course or signing acknowledgment of having read a procedure is insufficient to prove a person can operate a control.

### Pre-assignment training

Performers need to be introduced to the control objective, scope, procedures, tools, deadlines, pass criteria, evidence requirements, and escalation mechanisms. For high-risk tasks, practice on simulated scenarios before granting independent execution authority.

### On-the-job guidance

Experienced personnel can guide newcomers through supervised executions. Define the number of runs or observation criteria needed to confirm the newcomer performs correctly, rather than relying solely on participation.

### Competence testing

Knowledge tests, practical exercises, scenario simulations, job observation, and sample record reviews can be used. Results must show what the person can do, where supervision is needed, and when re-evaluation is due.

### Refresher training

Training must be updated when policies, tools, architecture, threats, or procedures change. For sensitive controls, conduct periodic refreshers and drills when opportunities to execute in daily work are rare.

### Competence records

Records may include role, competence requirements, courses, test results, practical observations, mentor confirmation, assignment date, and restrictions requiring oversight.

## 6. Access Provisioning and Principle of Least Privilege

Performers need enough permissions to do their job, yet should not hold permissions broader than needed.

### Task-based permissions

Access permissions should tie to role, system, data, and duration. For example, log reviewers need read access to relevant data, not necessarily permission to alter configurations or delete logs.

### Approval authority

Approval thresholds must be clearly defined. Performers can propose or verify, yet only authorized individuals can approve risk acceptance, major changes, or exceptions.

### Emergency access

Emergency access must be granted through a separate process with justification, expiration, monitoring, and post-use review. Emergency access should not become permanent.

### Reviewing and revoking permissions

Performer permissions must be reviewed upon duty changes, department transfers, extended leave, or resignation. Unneeded permissions must be revoked promptly. Managers must notify system owners and identity management of personnel changes.

### Conflicts between permissions and duties

If a performer can alter data they are supposed to check, or disable monitoring tools, design permission separation, logging, and independent review. All exceptions require justification and compensating controls.

## 7. Segregation of Duties and Conflict-of-Interest Management

Segregation of duties (SoD) separates sensitive steps among different individuals or roles to reduce the risk of error, fraud, or concealment.

### Duty pairs commonly requiring separation

- Access requester and access approver.
- Change creator and change approver.
- Change deployer and result verifier.
- Backup operator and independent manager of backup copies.
- Control performer and quality reviewer.
- Payment preparer and payment approver.

### When small organizations cannot fully segregate

Compensating controls can be used, such as supervisor approval, post-transaction review, immutable logging, independent alerts, or sample checks by non-participants. Evaluate whether compensating controls are sufficiently timely and independent.

### Managing conflicts of interest

Performers must disclose personal interests or relationships that could affect objectivity. The control owner or manager is accountable for assessing, assigning a replacement, or establishing independent review. Disclosures must be recorded and handled per internal policy.

## 8. Process for Assigning and Authorizing Performers

A process can be implemented in eight steps:

1. Define the objective, risk, and requirements of the control.
2. Break the activity down into tasks and decision points.
3. Define required competence, authority, independence, and resources.
4. Select suitable performers and reviewers.
5. Confirm training, access permissions, and working conditions.
6. Assign duties, deadlines, completion criteria, and evidence requirements.
7. Monitor initial executions and review quality.
8. Reassess upon changes in staff, duties, or controls.

### Assignment flow

Define control requirements → define competence and authority → select performer and reviewer → train and grant appropriate permissions → assign tasks and criteria → execute and retain evidence → review quality → continue monitoring or remediate, retrain, and reassign.

## 9. Execution Instructions and Completion Criteria

Good control instructions must be concrete enough for a suitably competent person to execute consistently.

### Required content

- Control objective and risk to address.
- Roles of performer, reviewer, and approver.
- Applicable subjects and scope.
- Frequency or triggering event.
- Execution steps in sequence.
- Data sources and tools to use.
- Evaluation criteria and pass conditions.
- Handling of exceptions, deviations, and insufficient data.
- Completion deadline and escalation timing.
- Required evidence, storage location, and retention period.

### Avoiding vague instructions

Requiring to "check appropriate access permissions" is not specific enough. Instructions must specify that the performer must compare permissions against business roles, verify privileged accounts, check inactive accounts, record inappropriate permissions, and submit revocation requests to an authorized person within the defined timeframe.

### Completion criteria

Do not rely solely on a "Done" status. Specify conditions to be considered complete, such as all in-scope items checked, exceptions recorded, results reviewed, and evidence stored in the right place.

## 10. Evidence Proving Performers Executed the Control

Evidence must show that the action occurred and results can be verified. Good evidence is not merely a completed checkbox.

### Evidence attributes

- **Attributed:** identifies creator, creating system, and timestamp.
- **Complete:** covers required subjects and control steps.
- **Accurate:** reflects actual activities and results.
- **Traceable:** links to requirements, assets, risks, or execution periods.
- **Protected:** restricts unauthorized modification and maintains change history.
- **Stored properly:** accountable personnel can access it when needed.

### Evidence examples

| Control | Suitable Evidence |
|---|---|
| Access review | In-scope account list, role reconciliation results, exceptions, revocation requests, and review confirmation |
| Change approval | Change request, impact assessment, approval, test results, and deployment logs |
| Alert review | Alert list, triage results, investigation notes, escalation decisions, and incident IDs |
| Backup testing | Backup scope, restore logs, integrity check results, recovery time, and validator |
| Vendor assessment | Questionnaire, assurance docs, findings, treatment decisions, and approvals |

### Signatures and confirmations

Electronic signatures, system confirmations, or workflow approvals can serve as evidence if the performer's identity, timestamp, and content are protected. An email stating "checked" is insufficient if it does not show what subjects were checked, against which criteria, and what was found.

### Protecting evidence

Records may contain personal data, access information, or configuration details. Apply appropriate access permissions, retention periods, and integrity protection mechanisms. Do not store sensitive copies in unapproved locations.

## 11. Monitoring Execution Quality

Control owners need to evaluate both completion and execution quality.

### Full or sample review

For high-risk controls, full review of outcomes or automated checks may be required. For high volumes and lower risk, sample testing per a defined method may be used. Record the sampling method and conclusion limits clearly.

### Live observation

Managers or reviewers can observe performers at work to confirm they understand procedures and handle situations properly. Observation should focus on criteria and evidence, not just speed of execution.

### Consistency checks

Compare results across different performers or periods to detect inconsistent interpretations, abnormal exception rates, or trends of marking completion too quickly.

### Feedback and improvement

When deviations are detected, identify the cause: lack of knowledge, vague instructions, faulty tools, excessive workload, improper permissions, or weak monitoring. Measures must address the true cause rather than simply asking the performer to redo it.

## 12. Handling Cases Where Performers Fail to Meet Requirements

When performers lack competence, lack permissions, or fail to complete controls, organizations must act quickly to avoid creating risk gaps.

### Detecting issues

Signals may include missed deadlines, missing evidence, rising error rates, inconsistent results, unprocessed alerts, or reviewer feedback.

### Assessing impact

Identify affected controls, unexecuted timeframes, related assets and risks, decisions already based on those outcomes, and the possibility of undetected incidents.

### Immediate remediation

Assign a competent replacement, re-execute the control, conduct retroactive review, revoke improper permissions, or apply supplemental monitoring. If incident signs exist, trigger the corresponding response process.

### Addressing root causes

Retrain, update instructions, adjust workload, improve tools, change permissions, or reassign. For intentional violations, route through appropriate HR and disciplinary processes.

### Verifying and closing actions

Reviewers must confirm that corrective measures are effective and controls are operating again. Archive records of causes, impacts, actions, owners, and verification evidence.

## 13. Maintaining Continuity During Personnel Changes

Controls should not depend entirely on the memory or presence of a single individual.

### Backups

For critical tasks, designate trained backups with appropriate permissions. Do not list a backup on paper without confirming they can execute.

### Documenting knowledge

Instructions, contact lists, decision criteria, exception procedures, and evidence access methods must be stored in managed locations. Information must be updated when systems or processes change.

### Task handover

Upon transfer or resignation, hand over work status, open exceptions, review schedules, access permissions, evidence, and pending decisions. The control owner must confirm the handover.

### Revoking and re-provisioning permissions

Permissions of departing personnel must be revoked; backups receive exact permissions for their new roles. Verify old permissions no longer exist post-handover.

### Backup capacity

For critical controls, organizations can cross-train multiple people or maintain backup vendors. Test substitution capability during vacations, crises, or concurrent incidents.

## 14. Measuring Effectiveness of Performer Assurance

Metrics should reflect competence, timeliness, quality, and control sustainability.

| Metric | Meaning | Interpretation Note |
|---|---|---|
| % of performers meeting competence requirements | Fit between capability and duty | Must define practical competence criteria |
| Mandatory training completion rate | Completion of training requirements | Completing a course does not prove practical competence |
| % of controls executed on time | Operational timeliness | Must analyze reasons for delays and risk levels |
| % of records passing review | Quality of execution and evidence | Distinguish minor errors from invalidating flaws |
| Deviations from execution errors | Frequency of operational issues | Classify causes to take appropriate action |
| Deviation resolution time | Speed of restoring control effectiveness | Consider severity and backlog |
| % of critical tasks with competent backups | Continuity capability | Must test backups |
| Count of obsolete access permissions | Effectiveness of performer permission management | Track revocation time |
| % of improvement actions verified | Effectiveness of root cause remediation | Do not count only closed actions |

Do not use training rates or completion rates as the sole metric. Organizations need to combine observation, sample checks, evidence quality, and control outcomes.

## 15. Example: Ensuring Performers in Access Reviews

An enterprise operates a customer management system containing personal data and transaction records. Policy requires periodic access reviews to ensure each person retains only permissions suited to their duties.

### Defining requirements

Performers must understand role structures, standard and special privileges, HR status, service accounts, and revocation workflows. Reviewers need sufficient independence from permission administrators and the ability to evaluate business needs.

### Assignment

The system owner tasks unit managers with confirming permissions for staff in their teams. System administrators provide the list of current accounts and permissions. An independent reviewer checks special privileges, inactive accounts, and exceptions.

### Training and provisioning

Performers are guided on how to reconcile roles, spot excessive permissions, record justifications for retention, and escalate when owners cannot be identified. They are only granted access to data needed to perform the review.

### Execution and evidence retention

Performers reconcile account lists against HR records and business roles. Inappropriate permissions are logged as revocation requests. Records retain the in-scope list, results, exceptions, manager confirmations, and processing status.

### Quality review

The reviewer checks list completeness, a sample of special privileges, confirmation evidence, and revocation requests. If an omitted account group is discovered, the entire related scope must be reassessed and the cause identified.

### Outcome

The control is only considered complete when scope is confirmed, exceptions are recorded, revocation requests are assigned, and evidence is archived. Sending reminder emails to managers or marking a spreadsheet complete is insufficient if improper permissions remain.

## 16. Example: Performers of Security Alert Handling Controls

An information security monitoring team receives anomalous login alerts from the identity system. Shift operators must triage alerts, verify context, record results, and escalate if signs of compromise appear.

Performers must understand severity levels, log sources, anomalous access indicators, user verification workflows, and conditions to trigger response. They need permissions to view logs, open incident records, and contact the right points of contact; permissions to lock accounts or isolate devices must be granted per procedure.

Execution quality is evaluated via intake time, triage accuracy, investigation content, record completeness, and timely escalation. If alerts are missed due to overload or unclear rules, adjust resources, guidance, and triage mechanisms rather than simply telling individuals to work faster.

## 17. Integrating Performer Assurance into the Control Lifecycle

Performer assurance must be considered at every stage:

| Stage | Questions About Performers |
|---|---|
| Design | Who will operate it? Are competence and resources sufficient? |
| Approval | Who has authority and who needs independence? |
| Implementation | Have performers been trained, provisioned, and instructed? |
| Operation | Are duties performed on time with evidence? |
| Monitoring | Who checks quality, deviations, and error trends? |
| Change | Who is retrained when procedures or tools change? |
| Handover | Are there backups, handovers, and permission revocation/re-provisioning? |
| Improvement | How are competence or resource gaps addressed? |

When designing new controls, estimate staffing costs and operational capability. A control demanding high-volume manual reviews without accountable personnel may not be sustainable.

## 18. Records to Maintain

Organizations should maintain records sufficient to demonstrate that performers were appropriately selected and supported, and that control activities were executed.

Records may include:

- Control inventory and owners.
- Task descriptions, performers, reviewers, and approvers.
- Competence requirements and skill matrices.
- Training, testing, and competence confirmation records.
- Permission matrices and permission review results.
- Conflict-of-interest disclosures and handling measures.
- Execution schedules, results, and evidence per period.
- Quality check records and deviations.
- Remediation, retraining, and effectiveness verification plans.
- Backup plans and handover records.

Records need owners, versions, retention periods, and appropriate access permissions. Employee competence and performance data must be protected per HR policies and applicable privacy rules.

## 19. Common Mistakes

**Relying solely on job titles to confirm competence.** A title or seniority does not prove a person can properly execute a specific control.

**Treating training completion as sufficient.** Application capability and situational handling must be tested, especially for critical controls.

**Failing to distinguish performer and reviewer.** Without proper separation, errors or misconduct may go undetected.

**Granting overly broad permissions for convenience.** Performers need exact permissions for the task, time-bound and reviewed.

**Ignoring workload.** Assigning more tasks than capacity leads to omissions, delays, and poor-quality evidence.

**Checking only completion status.** A checkbox or confirmation email does not prove control scope and quality.

**Depending on one individual.** When that person is absent or leaves the organization, the control may stop operating.

**Failing to reassess after changes.** Changes in tools, policies, or procedures can render current competence obsolete.

**Fixing only individual errors while ignoring systemic causes.** Confusing instructions, unsuitable tools, or lack of resources may be the true cause.

**Failing to protect evidence and HR records.** Records lacking access controls can expose sensitive information or be altered.

## 20. Checklist for Assessing Performer Readiness

Before assigning a control, the owner can check:

1. Are the control objective, scope, and completion criteria clear?
2. Are performer, reviewer, and approver roles delineated?
3. Does the performer have suitable knowledge, skills, and experience?
4. Has competence been confirmed via testing or practice?
5. Does the performer have sufficient time, tools, and resources?
6. Are access permissions and authority properly scoped and time-bound?
7. Are there conflicts of interest or duties needing separation?
8. Do instructions clearly state steps, criteria, exceptions, and escalation?
9. Have required evidence and storage location been defined?
10. Is there a suitable independent reviewer?
11. Are there backups and a handover plan?
12. Is there a mechanism to track deviations, retrain, and reassess?

If the answer to any critical requirement is no, resolve the gap or restrict duties before assigning the person to execute independently.

## Self-Check

**Scenario:** A company tasks system operations staff with self-reviewing and approving configuration changes they implemented themselves. Staff attended a change process training course without practical testing. Due to staffing shortages, they simultaneously hold administrative permissions across the entire production environment and save evidence via screenshots in personal folders. During an audit, several changes lacked prior approval, screenshots lacked timestamps, and it could not be determined who validated the results.

Identify:

- What shortcomings relate to competence and competence confirmation?
- What risks arise from one person executing, approving, and self-reviewing?
- How should access permissions and resources be adjusted?
- What evidence must be retained to trace changes?
- How should changes already implemented without approval be handled?
- What mechanisms help keep the control running during staffing shortages?

**Suggested answers:** Training courses do not prove practical ability; hands-on execution and understanding of approval criteria must be tested. Having one person create, approve, and self-review removes independence and raises the chance of error or concealing changes. Separate implementers from approvers/reviewers; if staffing is constrained, apply supervisor approval, independent logging, and post-change checks. Admin rights must be task- and time-limited; special privileges must be monitored. Evidence must include change request, justification, impact assessment, prior approval, test results, deployment logs, implementer, and post-change verification. Unapproved changes must undergo retroactive review, impact assessment, deviation handling, and determination of whether an incident occurred. Organizations must train backups, document procedures, and assign backup coverage to sustain controls.

## Conclusion

Ensuring control performers is an essential condition for controls to operate as designed and produce reliable evidence. Organizations must clearly define roles, competence, authority, independence, resources, and completion criteria; confirm competence through practice; manage permissions and conflicts of interest; monitor quality; and maintain backups and handover records. When deviations are found, assess impact and address both individual and systemic causes. A control is only truly assured when performers can do it right, on time, within the assigned scope, and prove the outcome.

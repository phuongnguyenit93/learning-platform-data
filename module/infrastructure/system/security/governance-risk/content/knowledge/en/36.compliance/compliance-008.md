# Handling non-compliance in information security risk governance

An organization may have information security policies, approval workflows, monitoring tools, and training programs, yet still encounter cases where committed obligations or applicable requirements are not met. For example, access rights are not reviewed on schedule, data is retained longer than permitted, a vendor fails to execute security clauses, or an incident is not notified within the stipulated timeframe. If these cases are recorded merely as routine operational errors, the organization may miss legal and contractual obligations and overlook risks to customers.

**Non-compliance** is the condition in which an organization, unit, individual, system, or activity fails to meet an effective, applicable obligation, requirement, or criterion. In information security risk governance, obligations can originate from laws, regulator rules, contracts, committed standards, internal policies, or approved governance requirements. Handling non-compliance is the process of identifying and verifying the deviation, containing impact, fulfilling notification obligations when needed, finding root causes, remediating, and verifying that compliance has been restored.

Within the **SECURITY_GOVERNANCE_RISK** module, non-compliance handling connects obligation management, risk assessment, control operations, incident handling, vendor management, and auditing. The goals are to restore compliance, limit consequences, prevent recurrence, and establish accountable records. Each case must clearly identify which requirement applies, what evidence shows the deviation, who is accountable, what decisions must be made, and what criteria prove remediation is complete.

## 1. What is non-compliance?

Non-compliance occurs when actual status fails to meet an applicable requirement. That requirement must have an identifiable source, scope, accountable subject, and effective date. Not every recommendation or good practice is a mandatory obligation; before classifying an issue as a violation, verify the exact requirement and its applicability.

Examples:

- An internal rule requires reviewing administrative permissions quarterly, yet a unit skips one review cycle.
- A contract requires notifying the customer when an incident within a defined scope occurs, yet the organization fails to execute the committed process.
- An applicable legal requirement governs data processing or protection, yet actual operations fail to meet a corresponding obligation.
- A standard the organization committed to adopt requires change control, yet certain production changes lack approvals or test evidence per procedure.
- A retention policy stipulates deleting data once purposes and permitted durations expire, yet data persists in systems or out-of-process backups.

A case can constitute non-compliance even before causing loss or an incident. Conversely, an information security incident does not automatically prove a breach of obligation; applicable obligations, control status, and surrounding events must be examined.

## 2. Distinguishing non-compliance from related concepts

Proper classification helps select the appropriate handling process and authorized decision-makers.

| Concept | Meaning | Example |
|---|---|---|
| Non-compliance | Failure to meet an applicable obligation or requirement | Failing to execute notification per contract clause |
| Control deviation | Control is not executed per criteria or procedure | Missing one access review cycle |
| Control deficiency | Control design or operation has flaws increasing the likelihood of missing objectives | Process lacks an access revocation step when staff transfer departments |
| Security incident | Event affecting or potentially affecting confidentiality, integrity, or availability | Account compromised and data accessed without authorization |
| Data breach | Event involving data accessed, disclosed, altered, lost, or processed unlawfully per applicable definition | Personal data mistakenly sent to an unauthorized person |
| Policy exception / waiver | Exception approved under a valid mechanism for internal requirements permitting exceptions | Temporarily using a compensating control process for a legacy system |
| Risk acceptance | Authorized decision to accept residual risk | Leadership accepts residual risk within a defined duration and conditions |

A control deviation may simultaneously create non-compliance if that control is the means to meet an obligation. An incident can lead to non-compliance if the organization fails to fulfill response or notification obligations. An approved internal exception cannot waive a legal or contractual obligation unless permitted by the competent authority.

## 3. Identifying obligation sources and applicability

Before concluding non-compliance, the organization must identify the specific requirement and whether it applies to the activity, legal entity, data, location, customer, or period under review.

### Common obligation sources

- **Laws and regulations:** acts, decrees, circulars, sector rules, decisions, or effective directives of competent authorities.
- **Contracts and agreements:** customer contracts, vendor contracts, data processing agreements, SLAs, and information security clauses.
- **Standards and certifications:** standards or programs the organization voluntarily adopts, registers for certification, or commits to stakeholders.
- **Internal policies:** approved policies, standards, processes, and governance decisions.
- **Customer or partner requirements:** security requirements, vendor assessments, supply chain entry conditions, or service usage requirements.
- **Public commitments:** statements on privacy, security, retention, or data processing that the organization has made and must manage under corresponding obligations.

### Checking applicability

For each obligation, clarify:

- Specific source instrument, clause, or decision.
- Version and effective date.
- Legal entity, unit, product, or service in scope.
- Data types, data subjects, transactions, or activities governed.
- Triggering conditions and execution deadlines.
- Accountable subject and mechanisms to prove fulfillment.
- Whether exceptions or exclusions are explicitly defined.

Do not write "data protection law violation" without identifying the clause, subject, processing activity, and applicability conditions. When doubts exist regarding legal interpretation or contractual obligations, route to legal or appropriate specialists for verification. This lesson describes general governance processes; specific notification deadlines, legal bases, and obligations must be determined from currently effective instruments and actual circumstances.

## 4. Detecting and logging non-compliance

Non-compliance can be detected through multiple channels. The organization needs a unified intake mechanism so issues are not overlooked or handled in isolation without updating obligation records.

### Detection sources

- Monitoring and alerts from systems, security tools, or compliance management platforms.
- Unit self-assessments and periodic inspections.
- Internal audits, independent audits, or customer assessments.
- Complaints, data subject requests, or feedback from partners.
- Information security incidents, forensic investigations, and incident reports.
- Vendor assessments, contract checks, or third-party assurance reports.
- Reviews of records, transaction data, logs, access rights, and exceptions.
- Notices from regulators or competent authorities.
- Changes in laws, standards, contracts, or obligation interpretations.

### Initial information to record

Upon intake, record:

- Detection timestamp and receiver.
- Description of the observed event or condition.
- Potentially unmet obligations or criteria.
- Involved units, systems, data, customers, or vendors.
- Estimated timeframe the deviation may have existed.
- Initial evidence and storage location.
- Known impacts, potential impacts, and unknowns.
- Immediate actions taken and accountable person.

Do not delay containing an ongoing hazard merely to finish filling out a form. Open a preliminary record first, then supplement details as new evidence emerges.

## 5. Verifying and classifying cases

Initial information may be incomplete or inaccurate. Before reaching formal conclusions, the handling team must verify the condition, applicable requirements, and their connection.

### Verification questions

- Which specific requirement may have been violated?
- Was the requirement in force at the time of occurrence?
- Were the object and activity within scope?
- What evidence proves the actual condition?
- Did the deviation occur once or repeatedly, intentionally or due to process error?
- Do similar cases exist in other units or systems?
- Are there related information security incidents, personal data issues, or notification obligations?
- Does a valid, active exception exist?
- Which details remain unverified?

### Result classification

| Status | When used | Handling direction |
|---|---|---|
| Confirmed non-compliance | Evidence confirms failure to meet an applicable obligation | Open formal handling process, assess impact, and act |
| Potential non-compliance | Credible indications exist yet further verification is needed | Preserve evidence, contain risk, and investigate |
| Control deviation without confirmed breach | Control deviation exists yet obligation breach is unconfirmed | Address control flaw and assess potential obligation triggers |
| Not substantiated | Evidence does not support the initial observation | Record reason, retain evidence, and close per authority |
| Approved internal exception | Valid internal exception exists within permitted scope | Track conditions, expiration, and compensating controls |
| Third-party issue | Deviation belongs to a vendor or other processor | Trigger contract clauses, assess impact, and coordinate |

Classification may change as new information arrives. Records must retain status change history, decision-makers, and rationale without deleting preliminary conclusions that triggered actions.

## 6. Assessing severity and impact

Not all non-compliance cases carry the same severity. Handling priority must be based on the obligation, scope, duration, impact, and likelihood of continuation, not merely case counts.

### Assessment factors

- **Nature of obligation:** legal requirement, contract, internal policy, or voluntary commitment.
- **Materiality:** how critical the obligation is to sensitive data, essential services, human rights, or key controls.
- **Scope:** number of affected records, systems, units, customers, or countries.
- **Duration:** how long the deviation existed, whether ongoing, and whether detected late.
- **Impact:** financial loss, disruption, privacy, reputation, legal, contractual, or human safety.
- **Recurrence likelihood:** whether the cause persists, is systemic, or shows signs of intent.
- **Notification obligations:** whether reporting deadlines or conditions exist for regulators, customers, partners, or data subjects.
- **Dependencies:** whether the issue affects multiple BUs, vendors, or shared services.
- **Controllability:** whether the organization can scope and contain the condition promptly.

### Reference severity scale

| Level | Reference description | Governance response |
|---|---|---|
| Critical | Breach of material obligation or high impact, ongoing, wide impact, or immediate risk | Trigger emergency management, escalate to leadership/legal, immediately assess notification obligations and resources |
| High | Important obligation unmet, significant scope, or likely to recur | Prioritize handling, set short deadlines, management oversight, and consider notifications |
| Medium | Deviation with bounded scope and contained impact yet still requiring remediation | Assign owner, specific deadline, and track until verified |
| Low | Minor deviation with no known significant impact and quickly remediable | Fix error, retain evidence, and track recurrence trends |
| Undetermined | Insufficient information to conclude severity | Maintain conservative measures, investigate further, and set reassessment deadline |

This is a reference scale. Organizations must define thresholds, authority, and response timeframes suited to applicable obligations. A small-scope violation can still be critical due to nature, such as unauthorized access to highly sensitive data or failing a mandatory legal obligation.

## 7. Immediate actions: containing the condition and preventing further impact

When ongoing or potentially damaging non-compliance is detected, the organization must take appropriate actions to prevent the condition from persisting. Immediate actions may include:

- Suspending related operations, transactions, data flows, or access rights when necessary and permitted.
- Revoking or restricting inappropriate privileges.
- Isolating affected systems or accounts if an information security incident element is present.
- Protecting data and preventing unauthorized disclosure, alteration, or deletion.
- Blocking continued data processing or vendor use within necessary scope.
- Activating incident response, privacy, legal, or vendor management processes when relevant.
- Notifying risk owners, leadership, and necessary functions.
- Putting temporary compensating measures in place to maintain safe operations during remediation.

Immediate actions must balance impact containment with maintaining essential operations. Decisions to suspend services or revoke broad access must weigh operational consequences, alternatives, and authorized decision-makers. Every action requires timestamp, performer, rationale, and documented outcome.

## 8. Preserving evidence and traceability

Evidence may be required for internal investigations, audits, dispute resolution, mandatory notifications, or engagement with competent authorities. Therefore, the organization must preserve evidence immediately upon credible suspicion.

### Types of evidence

- Effective obligation documents, contract clauses, policies, and versions.
- System, access, change, alert, and administrative activity logs.
- Approval, request, review, exception, and access revocation records.
- Transaction data, processing reports, sharing or data transfer histories.
- Emails, notices, tickets, meeting minutes, and vendor correspondence.
- Configurations, screenshots, scan reports, or test results.
- Incident records, timelines, response actions, and governance decisions.
- Remediation evidence and post-change verification results.

### Preservation principles

- Keep originals or exports whose provenance can be verified.
- Record who collected, timestamp, source system, and extraction method.
- Protect integrity, restrict edit permissions, and log access history.
- Use timestamps and identifiers to link records.
- Record chain of custody when evidence may be used for investigations or legal proceedings.
- Do not arbitrarily delete, overwrite, or modify relevant data.
- Apply appropriate retention periods and access permissions; avoid collecting unnecessary personal data.

When disputes or formal investigations may arise, consult legal on record preservation, legal hold requirements, and data handling. Not every non-compliance case requires forensic procedures, yet decisions not to preserve must be justified.

## 9. Identifying notification and escalation obligations

One of the major risks when handling non-compliance is missing notification deadlines or failing to escalate promptly. The organization must separately determine each obligation type, notification recipient, triggering conditions, and timelines.

### Parties that may need notification

- Regulators or competent authorities.
- Customers, partners, or data controllers under contracts.
- Data subjects or affected individuals if required by applicable obligations.
- Board of directors, audit committee, or executive management.
- Insurers, vendors, or relevant processors under applicable clauses.
- Legal, privacy, compliance, information security, and communications departments.

### How to determine obligations

For each recipient, record:

- Obligation source and specific clause.
- Trigger event and criteria determining when the clock starts.
- Deadline and notification format.
- Minimum required content.
- Person responsible for approving and sending.
- Mechanism for supplemental updates if initial information is incomplete.
- Evidence of sending, receipt, and subsequent correspondence.

Do not apply one generic timeframe to all incidents or all non-compliance types. Deadlines depend on law, industry, contract, data type, the organization's role, and specific circumstances. When unclear, escalate immediately to legal/compliance to verify; do not guess or wait for the investigation to conclude before assessing notification obligations.

### Escalation

Escalation must occur when the issue exceeds unit authority, has material impact, may require notification, involves multiple legal entities/BUs, risks continuing, or needs decisions on halting operations, resources, or risk acceptance. Escalation dossiers should state verified facts, unknowns, options, decision deadlines, and consequences of delay.

## 10. Root cause investigation

Fixing an isolated symptom does not guarantee the issue will not recur. The organization must understand why the obligation was unmet and what factors allowed the deviation to happen or persist.

### Common root cause groups

- **Governance:** no obligation owner, overlapping responsibilities, or unclear oversight mechanisms.
- **Obligation identification:** incomplete, outdated requirements catalog, or unupdated upon legal/contractual changes.
- **Process design:** missing check, approval, notification, or exception handling steps.
- **Technology:** systems lacking support for restrictions, logging, automation, or required checks.
- **Data:** incomplete asset, personal data, vendor, or transaction inventories.
- **People:** lacking training, capacity, time, or segregation of duties.
- **Vendors:** inadequate clauses, monitoring, access rights, or reporting mechanisms.
- **Culture and behavior:** bypassing processes, intentionally circumventing controls, or prioritizing schedule over obligations.
- **Change:** product, architecture, legal entity, or data flow changes failing to trigger compliance assessments.

### Analysis methods

Methods such as 5 Whys, Ishikawa (fishbone) diagrams, fault tree analysis, or timeline analysis may be used. Choose methods suited to severity and complexity. Do not stop at concluding "employee carelessness" if processes were unclear, tools unsupportive, or workload made errors likely.

Analysis must distinguish:

- **Direct cause:** action or condition immediately preceding the deviation.
- **Contributing factors:** elements increasing likelihood or prolonging the deviation.
- **Systemic cause:** flaws in governance, process, technology, or monitoring allowing the issue to happen elsewhere.

## 11. Building remediation and preventive action plans

Remediation plans must address the current condition and root causes while reducing recurrence risk. Three layers of action can be distinguished:

- **Correction:** fix the specific instance, e.g., revoke wrong access or delete data copies no longer permitted to be kept.
- **Corrective action:** eliminate the cause of the occurred non-compliance, e.g., fix department-transfer processes and integrate with IAM.
- **Preventive / improvement action:** address similar risks elsewhere, e.g., deploy automated revocation workflows across all systems and BUs.

A good plan should contain:

- Finding ID and related obligations.
- Description of condition, scope, and root cause.
- Immediate actions taken.
- Correction, corrective, and preventive actions.
- Action owner and approver.
- Resources, dependencies, and deadlines.
- Interim risk while awaiting completion.
- Evidence to provide and verification criteria.
- Reassessment date and closure conditions.

Do not set vague actions such as "raise awareness" or "strengthen controls" without stating who does what, on what scope, within what timeframe, and how outcomes are proved.

## 12. Managing exceptions and risk acceptance

Some internal requirements may allow exceptions per an approved process. However, exceptions must have clear boundaries and must not be used to legitimize violations of legal or contractual obligations.

### Valid exceptions

An internal exception requires:

- Requested requirement for exception and rationale.
- Scope, assets, units, and duration.
- Risk assessment and impact on related obligations.
- Compensating controls and accountable person.
- Properly authorized approver.
- Expiration date, termination conditions, and plan to return to standard state.

### When non-compliance has already occurred

A violation that has already occurred cannot be renamed an "exception" to avoid recording it. The organization must handle the condition, assess obligations, and retain records. Residual risk acceptance decisions can manage remaining risk after controlling impact, yet do not erase the non-compliance event or waive reporting and remediation obligations if applicable.

## 13. Verifying remediation and closure criteria

A record should not be closed simply because actions are marked complete. Verify that measures were deployed, addressed the exact cause, and produced outcomes meeting the obligation.

### Verification contents

- Has the original non-compliant condition been fixed?
- Is the applicable obligation now met within the relevant scope?
- Did corrective actions address the root cause?
- Is it necessary to check similar systems, BUs, or vendors?
- Are new controls properly designed and covering enough scope?
- Have controls operated long enough to demonstrate stability?
- Is evidence complete, accurate, traceable, and approved?
- Have notifications, responses, or stakeholder commitments been completed?
- Has residual risk been reassessed and accepted with proper authority?

### Reference record statuses

| Status | Meaning |
|---|---|
| Open | Recorded, under verification or handling |
| Contained | Immediate condition controlled, follow-up actions remain |
| Under investigation | Verifying scope, root cause, or obligations |
| Action planned | Plan approved and has an assignee |
| In progress | Actions are being deployed |
| Pending verification | Reported complete, awaiting check of evidence and effectiveness |
| Closed | Closure criteria met and approved |
| Reopened | Reopened due to new evidence, recurrence, or ineffective remediation |

Closing a record must state verifier, approver, close date, and rationale. If only the specific instance is fixed while the systemic cause remains unaddressed, the correction may be closed yet the corrective action must remain open.

## 14. Managing vendor and third-party non-compliance

An organization can incur risk when vendors fail to meet security, data processing, incident reporting, or control clauses. Outsourcing does not automatically transfer all of the organization's responsibility.

When an issue is discovered at a vendor, it is necessary to:

- Identify dependent services, data, systems, and BUs.
- Identify contract clauses, data processing addenda, and related obligations.
- Verify the event, scope, timing, and evidence from the vendor.
- Assess potential impact on the organization's data, services, and obligations.
- Engage contract, legal, information security, and service owner focal points.
- Identify inspection rights, remediation demands, notices, and contractual remedies.
- Consider restricting connectivity, suspending access, migrating services, or fallback options.
- Track remediation plans and independently verify when needed.

If multiple BUs share a vendor, establish an enterprise-level coordinating focal point and link individual impacts. Avoid having each BU handle separately without recognizing systemic incidents or breaches.

## 15. Non-compliance handling process

A process can be deployed through the following steps:

### Step 1: Intake and recording

Log timestamp, detection source, description, systems, units, and potentially related obligations. Open a preliminary record when needed and designate a coordinator.

### Step 2: Immediate containment

Prevent the deviation from continuing, limit impact, and preserve evidence. Trigger incident or data protection workflows if corresponding signs exist.

### Step 3: Verify obligations and status

Cross-check instruments, contracts, policies, and criteria against actual evidence. Determine applicability, timeframe, scope, and confirmed/potential/not substantiated status.

### Step 4: Assess severity and escalate

Assess impact, scope, notification obligations, recurrence likelihood, and residual risk. Escalate to legal, compliance, leadership, or appropriate handling bodies per process.

### Step 5: Determine notification obligations

Verify recipients, triggering conditions, deadlines, content, and approvers. Track dispatch and receipt evidence.

### Step 6: Root cause investigation

Analyze governance, people, processes, technology, data, and vendor factors. Check similar scope to determine whether the issue is systemic.

### Step 7: Build and approve action plan

Define correction, corrective action, and preventive/improvement action; assign owner, deadline, resources, and verification criteria.

### Step 8: Execute and monitor

Carry out actions, update statuses, manage dependencies, and escalate when overdue or new risks emerge. Maintain temporary measures until permanent controls operate.

### Step 9: Verify effectiveness

Inspect evidence, re-perform, or sample control activities. Confirm obligations are met and root causes addressed.

### Step 10: Close record and capture lessons learned

Approve closure, update the risk register and obligation register, evaluate residual risk, archive records, and share appropriate lessons.

```mermaid
flowchart TD
    A["Detect signs of non-compliance"] --> B["Intake and log record"]
    B --> C["Immediate containment and evidence preservation"]
    C --> D["Verify obligation, scope, and status"]
    D --> E["Assess severity and notification obligations"]
    E --> F["Escalate and execute notifications when applicable"]
    F --> G["Root cause investigation"]
    G --> H["Build corrective/preventive action plan"]
    H --> I["Deploy and monitor"]
    I --> J["Verify effectiveness and obligation"]
    J --> K{"Meets closure criteria?"}
    K -->|No| H
    K -->|Yes| L["Approve closure, update records"]
```

## 16. Roles and responsibilities

Handling non-compliance typically involves multiple functions. Clearly define who detects, who verifies obligations, who contains impact, who decides, and who confirms remediation.

| Role | Responsibility |
|---|---|
| Obligation owner | Tracks applicable requirements, updates changes, and coordinates proof of compliance |
| Risk owner | Assesses impact on objectives, proposes treatment, and tracks residual risk |
| Control owner | Explains controls, supplies evidence, and deploys remediation |
| Operational unit | Contains condition, provides logs, data, and executes technical actions |
| Legal | Interprets legal/contractual obligations, advises on notices, preservation, and disputes |
| Compliance / GRC | Maintains process, obligation register, classification, tracking, and reports |
| Information security | Assesses incidents, technical controls, impact, and mitigating measures |
| Privacy / Data protection | Assesses personal data impact and related obligations when applicable |
| Procurement / Vendor management | Activates clauses, coordinates remediation demands, and monitors third parties |
| Authorized leadership | Decides resources, halts operations, accepts risks, and handles escalations per authority |
| Internal audit | Independently assesses process and evidence quality; does not own remediation |

In the three-lines model, Line 1 manages operations and remediation; Line 2 guides, monitors, and challenges; Line 3 provides independent assurance. Legal, privacy, and specialist experts participate per the nature of the obligation. Internal audit should not directly decide or operate actions it must subsequently evaluate independently.

## 17. Non-compliance management record

Records must be detailed enough to trace from obligations to evidence, decisions, and remediation outcomes.

| Field | Content |
|---|---|
| Record ID | Unique identifier and link to risk/incident IDs if any |
| Detection date | Detection and intake timestamps, and reporter |
| Detection source | Audit, monitoring, complaint, self-assessment, vendor, or regulator |
| Related obligation | Source, clause, version, validity, and applicable scope |
| Condition | Factual description, duration, scope, and evidence |
| Classification | Confirmed, potential, deviation, not substantiated, or exception |
| Severity | Criticality level, impact, recurrence likelihood, and rationale |
| Immediate actions | Containment measures, performer, and outcome |
| Notification / escalation | Recipients, rationale, deadline, approver, and dispatch evidence |
| Root cause | Direct, contributing, and systemic causes |
| Action plan | Correction, corrective/preventive action, owner, and deadline |
| Verification | Criteria, method, evidence, and verifier |
| Closure decision | Approver, close date, and rationale |
| Residual risk | Residual risk, acceptance decision, and review schedule |

Records should link to the obligation register, risk register, control register, incident register, and vendor dossiers where appropriate. Enforce access control because records may contain personal data, legal privileged information, investigation evidence, or vulnerability details.

## 18. Tracking and reporting metrics

Metrics help leadership know whether non-compliance is detected, handled, and prevented from recurring effectively.

| Metric | Meaning | Notes |
|---|---|---|
| Number of non-compliance cases by severity | Scale and distribution of issues | Analyze by obligation, BU, system, and period |
| Time from detection to containment | Speed of containing impact | Define clear start and end milestones |
| Percentage of cases classified on time | Verification and routing capability | Define internal SLAs by severity |
| Percentage of notification obligations met on time | Capability to meet notification requirements | Denominator must isolate cases actually carrying obligations |
| Number of overdue corrective actions | Remaining remediation backlog | Analyze age, severity, and delay causes |
| Percentage of actions verified effective | Remediation quality | Do not rely solely on self-reported status |
| Recurrence rate | Root cause resolution capability | Distinguish same cause from new events |
| Number of vendor-related cases | Third-party risk exposure | Combine materiality and contractual remedies |
| Percentage of obligations with owners and current evidence | Obligation governance quality | Check completeness and freshness of data |

Each metric needs a definition, formula, data source, owner, frequency, and action threshold. Increasing case counts may reflect declining compliance or improved detection capability; analyze causes before concluding. A high closure rate does not equate to high quality if closure criteria are weak or independent verification is lacking.

## 19. Practical example: non-compliance with access review process

An organization has a policy requiring data owners to review access rights to the CRM system quarterly. During an inspection, GRC discovers one BU failed to perform reviews for two consecutive quarters. Account lists show several employees who transferred departments still retained old access rights.

### Verifying obligations

The team confirms the policy is in force and applies to CRM and the relevant BU. Records lack completion evidence for two cycles. This is non-compliance with an approved internal requirement; concurrently, there are signs of a control deficiency in the role-change and access-revocation workflow.

### Immediate containment

The system owner coordinates with BU management to review sensitive permissions, revoke unneeded rights, and inspect access logs over the relevant period. Evidence and account lists are preserved.

### Impact assessment

The team identifies that CRM data contains customer information, checks account scope, how long improper rights persisted, and whether anomalous access occurred. If signs of unauthorized access or data disclosure exist, trigger incident workflows and assess related obligations separately. Missing a review does not by itself prove a data breach occurred.

### Cause and remediation

Investigation shows the department-transfer workflow did not emit events to IAM; data owners did not receive reminders and lacked overdue escalation mechanisms. Actions include integrating HR data with IAM, automated reminders and escalations, designating delegates when owners are absent, and reviewing similar systems.

### Verification and closure

GRC inspects integration configurations, revocation records, and results of the next two review cycles. The record is closed only when the obligation is met, causes addressed, and evidence passes criteria. If improper permissions remain or scope is unverified, the record remains open or escalated.

## 20. Practical example: vendor failing incident notification clause

A SaaS provider has authority to process customer data. The contract stipulates the vendor must notify the organization within an agreed timeframe upon detecting an in-scope incident. During a review, the organization learns the vendor detected unauthorized access yet notified later than the contractual deadline.

The organization must verify the clause, incident definition, vendor detection time, required notification time, and correspondence evidence. Concurrently, it must assess whether the incident affected the organization's data or services, and whether the organization holds separate notification obligations toward customers or competent authorities. Late notification by the vendor does not automatically define the organization's obligation clock; roles and applicable rules must be analyzed.

Actions may include demanding a root cause, scope, and evidence report; assessing vendor risk; increasing monitoring; checking access permissions; exercising contractual rights; demanding a remediation plan; and considering alternatives if risk is unacceptable. Distinguish the vendor's contractual non-compliance from the organization's independent legal obligations.

## 21. Common mistakes

- **Not identifying specific obligations:** labeling "compliance breach" without pointing to source, clause, scope, and validity.
- **Treating all recommendations as legal obligations:** confusing laws, contracts, voluntary standards, and good practices.
- **Waiting for full investigation before containing the condition:** allowing deviations to persist and impacts to grow.
- **Not assessing notification obligations early:** risking missed deadlines or reduced response capability.
- **Equating non-compliance with a security incident:** the two concepts may intersect yet do not replace each other.
- **Calling an already-occurred violation an exception:** distorting records and obscuring obligations needing treatment.
- **Fixing only the specific instance:** overlooking root causes and recurrence risk elsewhere.
- **Not preserving evidence:** undermining capability to verify, audit, or resolve disputes.
- **Closing records as soon as actions are marked complete:** lacking effectiveness and obligation verification.
- **Letting units self-rate severity without shared criteria:** creating inconsistent results and potentially underestimating impact.
- **Overlooking vendors and dependencies:** the organization may still bear obligations even when activities are executed by third parties.
- **Not linking with the risk register:** findings are not reflected in residual risk and governance decisions.

## 22. Practical application

When receiving a suspected non-compliance case, handlers can use the following sequence:

1. **Record:** save timestamp, detection source, description, and involved objects.
2. **Identify obligation:** locate the exact effective document, clause, policy, or criterion.
3. **Contain condition:** stop ongoing deviations and preserve evidence.
4. **Verify:** determine status, scope, duration, subject, and confidence level.
5. **Assess impact:** examine legal, contractual, data, customer, operational, and reputational angles.
6. **Escalate and notify:** consult legal/compliance, determine recipients and deadlines per applicable obligations.
7. **Find root cause:** analyze governance, process, technology, people, and vendors.
8. **Plan:** define correction, corrective, preventive actions, owner, deadline, and evidence.
9. **Verify:** inspect fulfillment of obligations and post-change control effectiveness.
10. **Close and learn:** approve closure, update records, residual risk, and improve processes.

Effective non-compliance handling requires the organization to identify exact obligations, contain conditions promptly, assess impact, and execute verifiable actions. When responsibilities, evidence, deadlines, and authority are clearly established, the organization can restore compliance, limit consequences, prevent recurrence, and report consistently to leadership, customers, partners, regulators, and auditors.

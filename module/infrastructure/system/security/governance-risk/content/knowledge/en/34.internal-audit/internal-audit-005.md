# Audit Fieldwork

An internal audit plan creates value only when the audit team gathers appropriate evidence to answer audit questions. In information security risk governance, the team may need to verify administrative access provisioning, inspect logs, observe incident response processes, sample access review records, or assess how a vendor fulfills security commitments. Reading policies and interviewing owners alone reveals how controls are described, not whether controls actually operate.

**Audit fieldwork** is the phase in which the audit team executes planned procedures to collect, examine, analyze, and evaluate evidence relevant to audit objectives, scope, and criteria. Fieldwork may take place on-site, directly on systems, via electronic data, through remote interviews, or through records supplied by the auditee.

In SECURITY_GOVERNANCE_RISK, audit fieldwork enables independent evaluation of risk governance, information security control design and operation, policy compliance, and accountability. Fieldwork results establish the foundation for audit findings, conclusions, recommendations, and remediation follow-up.

## 1. Purpose and role of audit fieldwork

Fieldwork translates audit questions into executable procedures and verifiable results. The audit team gathers evidence to determine actual conditions, compare against criteria, and evaluate impact.

Key purposes:

- Verify whether controls are designed appropriately for risks and objectives.
- Test whether controls are deployed across the intended scope and operate consistently.
- Assess compliance with policies, procedures, contracts, and applicable requirements.
- Identify deviations, weaknesses, causes, and potential impacts.
- Test reliability of governance reports, metrics, and records.
- Evaluate effectiveness of risk treatment plans and remediation actions.
- Gather information to form well-founded, traceable conclusions.

Fieldwork is not intended to confirm that every activity is flawless or guarantee that no incident can occur. Internal audit provides reasonable assurance based on scope, methodology, samples, and collected evidence. Limitations such as incomplete data, bypassed controls, sampling error, or post-period changes must be clearly stated.

## 2. Distinguishing fieldwork from other audit phases

An audit engagement typically consists of multiple interconnected phases.

| Phase | Focus | Typical deliverables |
|---|---|---|
| Audit planning | Understand subject, risks, objectives, scope, and criteria | Audit plan, program, and procedures |
| Fieldwork preparation | Coordinate schedule, access rights, data, and contacts | Information request list, work schedule, and sampling plan |
| Fieldwork execution | Interviews, observation, inspection, analysis, and testing | Evidence, test results, and workpapers |
| Finding evaluation | Compare criteria against actual condition, determine cause and impact | Verified and rated findings |
| Reporting | Present scope, methodology, conclusions, and recommendations | Audit report |
| Follow-up | Verify remediation actions and residual risk | Follow-up results and recommendation status |

Fieldwork depends on planning quality. If objectives or criteria are unclear, the team may collect extensive documentation yet still fail to answer the audit questions.

## 3. Principles for executing fieldwork

### Independence and objectivity

Auditors must maintain objectivity and prevent personal interests, management pressure, or auditee relationships from distorting conclusions. Anyone who designed or directly operated a control should not independently evaluate that activity when a conflict of interest exists.

### Risk- and objective-based

Procedures must focus on material risks and audit objectives. Not everything needs testing at equal depth when risk levels and potential impacts differ.

### Sufficient and appropriate evidence

Evidence must be sufficient in quantity and quality to support conclusions. Appropriateness encompasses relevance, reliability, accuracy, completeness, and traceability.

### Professional skepticism

Auditors must verify information rather than assuming explanations are accurate by default. When interviews, policies, logs, and data conflict, verify the cause and expand procedures as needed.

### Respecting scope and authority

Access only data, systems, and records within approved scope. Do not modify configurations, attempt exploits, create accounts, or perform actions that could disrupt services without authorization.

### Confidentiality and data protection

Collected information must be protected according to classification and need-to-know principles. Personal data, trade secrets, credentials, and vulnerability details must be handled carefully.

### Timely documentation

Procedures, data sources, samples, results, exceptions, and key discussions must be documented as performed. Relying on memory to write up notes later risks losing details and traceability.

## 4. Linking objectives, scope, criteria, and procedures

Each fieldwork procedure must clearly tie to an audit question.

### Audit objectives

Objectives describe what the team needs to conclude. Examples:

- Assess whether privileged access is granted, reviewed, and revoked appropriately.
- Determine whether logs for critical systems are collected, protected, and monitored adequately.
- Assess whether the incident response process is triggered and operated as required.
- Verify that vendor risks are assessed and monitored per policy.
- Test whether risk acceptance decisions comply with authority, expiration, and conditions.

### Scope

Scope defines the systems, units, processes, data, locations, vendors, and timeframe under audit. Scope must be specific enough to clarify which data is requested and where conclusions apply.

For instance, an access audit might cover critical production applications, employee accounts, and privileged accounts over a 12-month period. If service accounts or vendor accounts are excluded, that limitation must be stated.

### Audit criteria

Criteria are the basis for evaluating actual conditions. They may include:

- Approved internal policies and procedures.
- Risk appetite, limits, and delegation of authority rules.
- Applicable laws and regulatory requirements.
- Contractual terms, SLAs, and security addenda.
- Frameworks or standards committed to by the organization.
- Approved control designs and governance objectives.

Criteria must specify version, scope, and applicability conditions. Voluntary good practices should not be treated as mandatory obligations without proper basis.

### Objective – risk – control – procedure matrix

| Objective | Risk | Controls to evaluate | Fieldwork procedures |
|---|---|---|---|
| Ensure appropriate access | Inappropriate accounts retain access | Access approval, review, and revocation | Sample accounts, reconcile approvals, inspect logs and tickets |
| Ensure complete logs | Critical events go unrecorded | Log collection, protection, and monitoring | Inspect log source configs, reconcile systems, and run sample queries |
| Timely incident response | Incidents are not triaged or escalated on time | Processes, playbooks, and exercises | Inspect incident records, timelines, and exercise results |
| Vendor management | Third parties fail to meet commitments | Assessments, contracts, and monitoring | Sample vendors, inspect assessments and monitoring evidence |
| Acceptance management | Risks accepted improperly or expired | Approvals, conditions, and re-reviews | Reconcile risk register, approval files, KRIs, and expiration dates |

## 5. Preparing before starting fieldwork

Good preparation reduces operational disruption and avoids repetitive data requests.

### Reviewing background records

The audit team may review records already supplied within scope:

- Org charts and role assignments.
- Relevant policies, standards, and procedures.
- Asset, service, and system inventories.
- Risk register, risk assessments, and treatment plans.
- Control inventories and prior test results.
- Incident, audit, independent assessment reports, and open findings.
- Contracts, vendor reports, and customer requirements.
- KRI reports, dashboards, and governance meeting minutes.

### Confirming contacts and work schedule

Agree on points of contact for the auditee, system owners, operations, information security, legal, compliance, and vendors where applicable. The schedule should allocate time for interviews, observation, data walkthroughs, and fact confirmation.

### Preparing information requests

Requests should clearly state:

- Purpose and link to audit objectives.
- Type of record or data needed.
- Systems, scope, and timeframe.
- Format and extraction method.
- Person responsible for providing it.
- Due date and secure transfer channel.
- Handling of sensitive data or non-shareable information.

Avoid asking for "all relevant documents" without bounds. Overly broad requests waste resources and may flood the team with irrelevant data.

### Checking access and environments

If system access is needed, require approval, dedicated accounts, least privilege, expiration dates, and activity logging. When technical testing is needed, scope and rules of engagement must be agreed upfront.

## 6. Evidence collection methods

No single method suffices for every objective. Teams typically combine multiple methods for corroboration.

### Inquiry (interviews)

Interviews help understand processes, responsibilities, exceptions, and context. Questions should be open-ended, specific, and tied to actual operations.

Examples:

- Who approves administrative access and what record is retained?
- When an employee leaves, what event triggers the access revocation workflow?
- How does operations know when a log source stops sending events?
- When a KRI breaches its threshold, who receives alerts and who decides action?
- Through which channel do vendors report incidents, and who tracks deadlines?

Interview statements generally must be corroborated with records, observation, or technical checks.

### Observation

Auditors watch personnel perform a control or process in real time—such as observing an access approval workflow or an incident response drill. Record the time, participants, steps executed, and observation conditions.

Observation can alter the behavior of those observed. A single observation does not by itself prove consistent control operation across the entire period.

### Document and record inspection

Inspect policies, tickets, logs, reports, contracts, minutes, and configurations. Verify that documents apply to the right period and scope and show no signs of tampering.

### Reperformance

Auditors independently re-execute a control step or calculation to check results—for example, taking an access list and reapplying review criteria to see if inappropriate accounts were missed.

### Technical testing

May include checking configurations, querying logs, verifying MFA settings, reviewing permissions, checking EDR status, or reviewing vulnerability scan results. Authorized credentials and agreed safe methods must be used.

### Data analysis

Data analysis enables testing an entire population or a large subset—for example, finding dormant accounts with active rights, off-hours access grants, shared accounts, or records lacking approval.

Analysis results require verifying input data quality, query logic, data fields, filters, and exception handling.

### Independent confirmation

The team may confirm information with independent parties such as vendors, data owners, or other accountable parties within authority. Control recipients, confirmation channels, and authenticity of responses.

## 7. Walkthroughs and understanding actual processes

A walkthrough traces a specific transaction, event, or case end-to-end to understand how the process and controls operate.

Example for administrative access provisioning:

1. Start from the access request.
2. Identify the requester and business justification.
3. Inspect the owner's approval.
4. Observe how operations creates the account and assigns roles.
5. Verify strong authentication and access expiration.
6. Inspect logs recording the activity.
7. Trace access review and revocation when no longer needed.

Walkthroughs help uncover handoff points, systems, participants, and potential points of deviation. However, one successful walkthrough does not prove controls operated consistently throughout the period. Evaluating operating effectiveness requires designing appropriate tests and selecting samples.

### Walkthrough questions

- Who initiates the activity and who approves it?
- What source provides input data?
- Which system or person executes each control step?
- Are there exceptions or manual workarounds?
- Where are logs and evidence generated?
- Who reviews the results?
- What happens when a control fails?
- Can the activity be reconstructed end-to-end?

## 8. Designing control testing procedures

Procedures must specify objective, population, method, criteria, evidence, and how exceptions are evaluated.

### Design testing

Evaluate whether a control, if operated as described, can address the related risk.

For example, a policy requires quarterly access reviews but fails to define approvers, account scope, or how inappropriate rights are handled. This may represent a design weakness.

### Implementation testing

Verify that the control has been placed into operation across the right scope. For example, is MFA enabled for privileged accounts in production systems, or does only a policy require it?

### Operating effectiveness testing

Assess whether the control operated consistently during the period, by the right person, at the right time, across the right scope, and with exceptions addressed.

For example, sample quarterly access review cycles and inspect approvers, access lists, confirmation results, revocation tickets, and completion times.

### Testing procedures must be reproducible

Another auditor must be able to understand:

- Which population was tested?
- How was the sample selected?
- What are the pass/fail criteria?
- Which evidence was examined?
- How were results and exceptions determined?
- How was the conclusion formed?

## 9. Populations and audit sampling

A population is the complete set of items within the testing scope for the period. Items may be transactions, accounts, reviews, configuration changes, incidents, vendors, or log records.

### Defining the population

A population requires:

- Clear item definition.
- System scope and timeframe.
- Data source and provider.
- Total item count and calculation method.
- Inclusion or exclusion criteria.
- Evidence of completeness and accuracy.

For example, the population for testing quarterly access reviews may be all review cycles for critical applications across four quarters of the year. The population for testing privileged accounts may be all active privileged accounts as of a cutoff date.

### Sampling methods

| Method | Usage | Limitations to note |
|---|---|---|
| Random sampling | Every item has a known chance of selection via a random mechanism | Requires a complete population and reproducible selection |
| Systematic sampling | Select at intervals or predefined rules | May skew if data has a cycle matching the interval |
| Stratified sampling | Divide into groups by risk, account type, or system, then sample | Requires sensible stratification criteria |
| Risk-based selection | Focus on items with high exposure | Does not automatically represent the whole population |
| Judgmental / targeted selection | Select special cases like admin accounts or exceptions | Results primarily reflect the selected cases |
| Full-population testing | Used when population is small or can be analyzed automatically | Requires verifying data quality and test logic |

### Sample size

Sample size depends on objective, risk level, desired confidence, expected deviation rate, population characteristics, and control nature. No single fixed sample size fits every audit.

When using statistical sampling, define the design, confidence level, tolerable deviation, and extrapolation method. When using non-statistical sampling, document selection rationale and avoid drawing statistical conclusions beyond the method.

### Expanding the sample

When deviations are found, assess their nature and cause. The team may expand the sample, test the full population via data analytics, or select additional similar cases to determine scope. Do not automatically conclude the entire population failed from a single exception, nor dismiss an exception solely because the count is small.

## 10. Data validation and source reliability

Data analytics are only reliable when source data is complete and accurate.

### Basic checks

- Reconcile total record counts against source reports or systems.
- Check start/end dates and timeframe.
- Check for duplicate, missing, or invalid records.
- Verify data fields and value meanings.
- Inspect filters, queries, and transformations.
- Reconcile sample records back to source systems.
- Record exporter, timestamp, tool, and query version.
- Identify excluded records and rationale.

### Example

The team receives a CSV file of 2,000 accounts, whereas a management report shows 2,300 accounts. Before sampling, verify whether the file excluded service accounts, locked accounts, or test environments. Without understanding the discrepancy, testing could miss an important account group.

### Queries and scripts

When using SQL, queries, or scripts, save versions and parameters for reproducibility. Auditors must check whether filtering logic excludes cases requiring inspection. Automated results must be checked against manual samples or independent sources.

## 11. Evaluating audit evidence

Evidence must be evaluated for appropriateness, reliability, and sufficiency.

### Relevance

Does the evidence directly support the objective and criteria? A general policy does not prove a specific privilege was approved.

### Reliability

Independent, system-generated, controlled sources are generally more reliable than uncorroborated explanations. However, automated logs can still be misconfigured, miss sources, or be altered if admin rights are uncontrolled.

### Sufficiency

Does evidence cover the full scope, timeframe, and population under review? A single screenshot does not prove state across the entire period.

### Accuracy

Does the information match the source system without export or conversion errors?

### Timeliness

Was the evidence generated during the relevant period or only after the audit began?

### Traceability

Can it be determined who created it, when, from which system, for what scope, and through which processing steps?

### Conflicting evidence

When policy states a control operated yet logs show the control was disabled, verify timing, scope, configuration changes, and rationale. Do not cherry-pick evidence supporting a desired conclusion while ignoring contradictory sources.

## 12. Testing manual, automated, and hybrid controls

### Manual controls

Examples: manager approving access, staff reviewing account lists, response team triaging incidents. Fieldwork must check performer, timing, criteria, evidence, and exception handling.

### Automated controls

Examples: MFA, access blocking rules, SIEM alerts, DLP policies, or automated account revocation. Fieldwork must check configuration, deployment scope, changes, admin rights, logs, and actual outcomes.

### Hybrid (IT-dependent manual) controls

Example: the system generates an automated access report, but a manager must review and approve it. The team must test both report accuracy and the quality of reviewer decisions.

### IT dependencies

Automated controls often depend on change management, admin privileges, configuration, input data, and platform availability. If foundational controls are weak, test results for application controls may be unreliable.

## 13. Fieldwork across information security topics

### Identity and access management

Procedures may include:

- Reconcile account lists against HR and vendor sources.
- Inspect approvals, roles, and least-privilege principles.
- Sample access provisioning, modification, and revocation.
- Inspect privileged accounts, shared accounts, and service accounts.
- Verify MFA, PAM, logs, and alerts.
- Inspect access reviews and finding resolution.

### Change and configuration management

Inspect change requests, risk assessments, approvals, testing, deployment, segregation of duties, and rollback capability. For cloud configurations, determine state at relevant times and change history.

### Vulnerability management

Inspect asset scope, scan sources, completeness, severity triage, remediation SLAs, exceptions, and post-remediation verification. Reconcile existing vulnerabilities against tickets and patching or compensating control evidence.

### Logging and monitoring

Inspect log source inventory, collection configs, time synchronization, log protection, silent-source alerts, alert handling processes, and retention periods.

### Incident response

Sample incidents and inspect triage, detection timing, escalation, containment, notification, recovery, evidence preservation, and post-incident lessons learned. Observe or evaluate exercises within approved scope.

### Backup and recovery

Inspect policies, schedules, failure alerts, segregation of privileges, copy protection, restore tests, and compare results against approved RTO/RPO targets.

### Vendors and cloud services

Inspect pre-contract assessments, contracts, audit rights, subcontractors, data residency, assurance reports, incident notification, inherited controls, and offboarding processes. Identify responsibilities retained by the organization.

### Risk acceptance

Inspect assessment files, evaluated options, appetite alignment, approval authority, expiration, KRIs, re-review conditions, and evidence of compensating controls.

## 14. Identifying and evaluating deviations

A deviation/exception occurs when a procedure or control fails to meet defined criteria. Deviations must be documented specifically and evaluated in context.

### Classifying deviations

- Design deviation: control is insufficiently designed to address risk.
- Implementation deviation: control was not deployed across the proper scope.
- Operating deviation: control was not performed, performed incorrectly, or performed inconsistently.
- Evidence deviation: insufficient records to prove the activity occurred.
- Scope deviation: a group of systems, users, or data was omitted.
- Timeliness deviation: activity was performed, but late relative to requirements.

Lack of evidence may be an audit limitation or a sign the control did not operate. The team must investigate further before concluding on its nature.

### Evaluating deviations

Consider:

- Specific criterion violated.
- Count and rate of deviations in the sample.
- Severity and nature of the instance.
- Likelihood deviations exist across the full population.
- Root cause and contributing factors.
- Whether compensating controls exist and are effective.
- Impact on residual risk and obligations.
- Signs of intent, recurrence, or concealment.

Severity should not be rated solely by deviation rate. A single unauthorized access grant to highly sensitive data may be critical even if it represents a small fraction of the sample.

## 15. Developing audit findings

A good finding clearly explains criteria, condition, cause, and consequence.

### Finding structure

| Component | Question to answer |
|---|---|
| Criteria | Which requirement or standard must be met? |
| Condition | What actually happened? Which evidence supports it? |
| Cause | Why did the deviation arise or control fail? |
| Effect / Risk | What is the actual or potential consequence? |
| Recommendation | What needs to change to address the cause and reduce risk? |
| Management response | Does the unit agree, add context, or hold a different view? |

### Example finding

**Criteria:** The access management procedure requires privileged accounts to be reviewed quarterly and unneeded privileges revoked.

**Condition:** In a sample of 25 privileged accounts, the audit team found 4 accounts lacking review evidence for the period; 2 accounts belonged to transferred staff who still retained prior rights.

**Cause to verify:** The HR change sync process with the IAM system did not cover certain legacy applications; application owners did not receive complete review lists.

**Effect / Risk:** Unneeded privileges may be abused, increasing unauthorized access risk and data exposure.

**Recommendation:** The organization should establish a complete account inventory, assign owners per application, synchronize HR change events, review residual rights, and add periodic completion monitoring.

This example illustrates structure only. Actual conclusions must rest on approved criteria, population, samples, and verified evidence.

### Verifying cause

Do not stop at "staff forgot" or "human error." Look for systemic factors such as unclear accountability, missing source data, missing verification steps in the workflow, lack of tool support, or unalerted metrics.

### Determining impact

Distinguish occurred consequences from potential risks. Without evidence that data was accessed without authorization, do not describe a data breach as an established fact. State the exposure and conditions that could lead to consequences.

## 16. Communicating findings during fieldwork

Early communication helps verify facts and avoid surprises at reporting, without compromising independence.

### Fact confirmation

When deviations are found, discuss with contacts to:

- Verify data, scope, and timing.
- Gather explanations and supplemental evidence.
- Check whether immediate mitigation exists.
- Identify causes and accountable parties.
- Record differing viewpoints.

### Not negotiating criteria

The auditee may supply context or point out inapplicable criteria. The team should evaluate the basis and adjust if initial scope or understanding was mistaken. However, do not alter criteria merely to downgrade finding severity.

### Handling urgent issues

If an active threat, severe violation, or ongoing incident is discovered, notify immediately via the escalation workflow. Do not wait until the final report to inform accountable parties.

## 17. Audit workpapers

Workpapers record work performed and the basis for conclusions. An independent reviewer must be able to follow procedures, data, samples, results, and reasoning.

### Minimum contents

- Engagement ID and procedure ID.
- Related objective, risk, control, and criteria.
- Preparer and reviewer.
- Execution date and data period.
- Population, data source, and completeness verification.
- Sampling method and selection details.
- Evidence inspected and repository links.
- Per-item results and deviations.
- Analysis, conclusions, and limitations.
- Cross-references to findings and report.
- Auditee responses and supplemental evidence.

### Workpaper quality

Workpapers must be accurate, complete, clear, cross-referenced, and reviewed. Avoid vague notes like "tested, no issues." State what was tested, against which criteria, what resulted, and where evidence resides.

### Workpaper security

Audit records may contain sensitive data, vulnerability details, logs, and personnel notes. Restrict access, encrypt where appropriate, log access, and retain per policy. Share only with authorized individuals.

## 18. Closing fieldwork and quality review

Before closing, verify all procedures are completed or document unexecuted portions.

### Completion checks

- Each objective has corresponding procedures and results.
- Population and samples are described.
- Evidence supporting conclusions is stored.
- Deviations are verified and evaluated.
- Scope or data limitations are documented.
- Findings contain criteria, condition, cause, and impact.
- Auditee views are documented.
- Urgent issues were escalated.
- Workpapers were reviewed and review notes cleared.

### Exit meeting

The exit meeting presents preliminary findings, evidence, ratings, causes, and recommendations. Its goal is to confirm facts, record management perspectives, and align on next steps—not to grant the auditee authority over internal audit's independent conclusions.

### Handling supplemental evidence post-fieldwork

If the unit supplies new documents, determine whether they existed during the audit period or were created after the finding. Post-period remediation evidence shows action taken, but does not erase a deviation that existed during the period.

## 19. From fieldwork to reporting and follow-up

Fieldwork feeds the report. Conclusions must reflect evidence strength, scope, and limitations.

### Reporting results

Reports typically state:

- Audit objectives, scope, period, and methodology.
- Overall conclusion and assurance level within scope.
- Findings, severity, and impact.
- Recommendations or agreed actions.
- Management responses, owners, and due dates.
- Limitations, exceptions, or untestable areas.

### Action plans

Each action requires an owner, due date, resources, expected outcome, and completion evidence. Recommendations should address causes rather than merely patching symptoms.

### Follow-up

Internal audit verifies actions are completed and effective. Do not rely solely on confirmation emails. Retesting configurations, selecting fresh samples, inspecting logs, or interviewing operators may be required.

If management accepts residual risk instead of implementing a recommendation, the decision must go to the authorized approval tier per policy and be reported through governance channels. Internal audit does not replace management's responsibility for accepting operational risk.

## 20. Safety when auditing technology systems

Technical fieldwork can impact system availability, integrity, or confidentiality. Coordinate with owners and follow testing rules.

### Execution principles

- Obtain approval and clear testing scope.
- Prefer read-only access and dedicated audit accounts.
- Never use operators' personal accounts.
- Never alter configurations or data unless authorized.
- Never run potentially disruptive tests outside scope.
- Use test environments when appropriate.
- Establish an escalation contact if anomalies occur.
- Log commands, queries, timestamps, and results.
- Protect exported data and delete working copies per policy.

### When security testing is needed

Penetration testing, active scanning, or attack simulation requires approved scope, rules of engagement, maintenance windows, and kill switches. Auditors should not perform technical exploitation solely to test a control without proper competence and authorization.

### Protecting sample data

Use masked or synthetic data whenever possible. If production data is needed for verification, extract the minimum required, restrict access, and store securely.

## 21. Roles and responsibilities in fieldwork

| Role | Typical responsibilities |
|---|---|
| Audit team lead | Manage objectives, scope, resources, procedures, quality, and escalations |
| Auditors | Execute procedures, collect evidence, prepare workpapers, and report deviations |
| Reviewer | Evaluate sufficiency, accuracy, and soundness of evidence/conclusions |
| Chief Audit Executive (CAE) | Ensure independence, resources, and reporting mechanisms |
| Auditee | Supply information, explain processes, confirm facts, and execute accountable actions |
| Control owner | Explain design, provide evidence, and remediate weaknesses |
| CISO / InfoSec | Support technical context understanding and coordinate safe access |
| Legal / Compliance | Advise on obligations, sharing limits, and preservation requirements |
| Vendor management | Coordinate evidence requests from third parties |
| Board / Audit Committee | Oversee material results and management actions per authority |

### Illustrative RACI

RACI stands for Responsible, Accountable, Consulted, and Informed.

| Activity | Audit team lead | Auditor | Auditee | Control owner | CAE |
|---|---|---|---|---|---|
| Define fieldwork procedures | A | R | C | C | I |
| Supply data and records | I | C | A/R | R | I |
| Execute testing | A | R | C | C | I |
| Verify deviations | A | R | C | C | I |
| Review workpapers | A/R | C | I | I | C |
| Report urgent issues | R | R | I | I | A/C per charter |
| Approve audit report | R | C | C | I | A |
| Track recommendations | A/R | R | R | R | I |

RACI must be tailored to the organization's audit model. Auditees have the right to respond and supply evidence, but are not responsible for approving internal audit's independent conclusions.

## 22. Practical example: auditing privileged access reviews

### Context

An organization has a policy requiring quarterly reviews of privileged accounts. The audit objective is to assess whether privileged access is granted within authority, reviewed on schedule, and revoked when no longer needed.

### Defining criteria and population

Criteria include the access management policy, approval workflow, and evidence retention requirements. Population comprises all privileged accounts in in-scope systems as of the cutoff date and all review cycles during the year.

The team reconciles lists from PAM, IAM, and target systems to verify completeness. After explaining discrepancies, the team finalizes the population and records data sources.

### Executing fieldwork

The team:

1. Performs an end-to-end walkthrough of an access request.
2. Samples accounts by system group and risk tier.
3. Inspects requests, justifications, and approvals.
4. Reconciles actual rights against approved rights.
5. Checks MFA, PAM, and activity logs.
6. Samples quarterly reviews and owner sign-offs.
7. Tracks revocation tickets and completion times.
8. Analyzes dormant accounts, shared accounts, and off-hours privileges.

### Illustrative results

In a sample of 30 accounts, the team finds 3 cases lacking approval evidence and 2 cases where unneeded privileges remained unrevoked at test time. The team verifies further with owners and operations, inspecting related logs and tickets.

### Evaluating findings

The team documents criteria, condition, causes to verify, and impact. Causes may involve delayed HR sync, legacy apps unintegrated with IAM, or owners receiving incomplete lists. Conclusions apply strictly to tested scope and samples unless supplemental procedures justify extrapolation.

### Reporting and follow-up

Recommendations include standardizing account sources, assigning owners, automating revocation, adding alerts, and verifying rights post-review. Once management reports completion, internal audit retests configurations and pulls a fresh sample to confirm effectiveness.

## 23. Practical example: auditing incident response

The audit team evaluates the information security incident response process. Criteria include policies, playbooks, severity triage, escalation SLAs, notification, and evidence preservation.

The team selects incidents from the period and compares detection time, ticket creation, triage, escalation, containment, recovery, and closure. Auditors interview the SOC, system owners, and incident manager, and inspect logs, timelines, minutes, and notifications.

One incident may be triaged accurately yet escalated late due to lacking backup on-call coverage. Another may be well-handled technically yet lack timestamped notification evidence. The team must distinguish these deviation types, assess impact, and pinpoint causes.

If an actively exploited vulnerability or evidence at risk of deletion is found, escalate immediately per procedure and coordinate with accountable roles. Fieldwork must never slow down incident response.

## 24. Metrics for monitoring fieldwork quality

Metrics help the CAE evaluate progress and quality:

| Metric | Meaning | Note |
|---|---|---|
| Procedure completion rate | Execution progress versus plan | Does not directly measure quality |
| On-time workpaper review rate | Quality control discipline | Must track unresolved review notes |
| Percentage of procedures with traceable evidence | Supportability of conclusions | Assess quality, not just count |
| Data request turnaround time | Coordination efficiency | Distinguish audit vs. unit delays |
| Rework procedure count | Design and execution quality | Analyze root causes |
| Material deviations detected | Information on identified issues | Never use as standalone bonus/penalty target |
| Fact-verified finding rate | Confidence level of conclusions | Record disputed items |
| Percentage of actions followed up with evidence | Remediation verification rigor | Never rely solely on self-attestation |
| Urgent issues escalated on time | Responsiveness during audits | Define urgency criteria upfront |

Do not set targets to maximize finding counts at all costs. Fieldwork's goal is providing objective, useful evaluation—not generating maximum findings or procedures.

## 25. Common pitfalls

- **Interviews only:** basing conclusions on verbal explanations without verifying records or systems.
- **Reading policies only:** mistaking paper design for operating effectiveness.
- **Failing to define the population:** sampling from incomplete or out-of-scope data.
- **Arbitrary sampling:** unable to explain selection method or reproduce results.
- **Failing to validate source data:** analyzing incomplete or misfiltered exports.
- **Omitting criteria:** findings lack clear foundation.
- **Recording deviations without impact:** readers fail to grasp why the issue matters.
- **Accepting explanations instead of evidence:** failing to investigate contradictory information.
- **Over-extrapolating:** concluding for the whole organization from small or targeted samples.
- **Confusing in-period status with post-period remediation:** distorting point-in-time conclusions.
- **Performing out-of-scope technical actions:** risking system impact or altering evidence.
- **Over-collecting data:** increasing privacy and security exposure.
- **Failing to retain workpapers:** unable to reconstruct procedures and conclusions.
- **Letting auditees dictate conclusions:** compromising independence.
- **Failing to escalate urgent issues:** leaving severe risks exposed while awaiting the report.

## 26. Audit fieldwork checklist

Before concluding fieldwork, the team lead can confirm:

- Objectives, scope, and criteria are clearly defined.
- Every procedure maps to risks and controls.
- Populations have definitions, sources, and completeness checks.
- Sampling methods and sizes are justified.
- Interviews are corroborated by appropriate evidence.
- Evidence has sources, timestamps, scope, and relevant periods.
- Control design, implementation, and operation are evaluated separately.
- Deviations are documented and verified.
- Causes and impacts are analyzed.
- Data and scope limitations are disclosed.
- Urgent issues are escalated.
- Workpapers are complete and reviewed.
- Sensitive data is protected and access-controlled.
- Auditee responses are documented.
- Next actions have owners and due dates.

## 27. Conclusion

Audit fieldwork is the phase in which internal audit gathers and evaluates evidence to determine the actual state of processes, risks, and controls. Effective fieldwork starts from clear objectives, scope, and criteria; employs appropriate methods including inquiry, observation, inspection, reperformance, data analytics, and technical testing; and validates populations, samples, and source reliability.

Results must be documented in traceable workpapers, with deviations analyzed by criteria, condition, cause, and impact, then communicated and converted into reports, recommendations, and follow-up activities. Auditors must maintain independence, confidentiality, professional skepticism, and adherence to approved scope. When fieldwork is executed with discipline, the organization can uncover control weaknesses, strengthen risk governance, and provide reasonable assurance to leadership and oversight bodies.

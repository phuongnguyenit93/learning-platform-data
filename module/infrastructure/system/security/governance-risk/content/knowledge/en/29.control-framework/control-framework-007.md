# Manual and Automated Controls

## Learning Objectives

After completing this lesson, learners can:

- Distinguish manual controls, automated controls, and IT-dependent manual controls.
- Explain how to select a control type based on objective, risk, frequency, and activity standardization.
- Design controls with clear objectives, owners, frequencies, execution criteria, and evidence.
- Identify operational risks of each control type and prerequisites for effective operation.
- Establish methods to test design and operating effectiveness of controls.
- Combine manual and automated controls into a monitorable, auditable defense mechanism.

## 1. What Is a Control?

In information security risk management, a **control** is a measure designed and operated to maintain or modify risk. Controls can prevent events from occurring, detect events or deviations, limit consequences, and support recovery. A good control must link to a specific objective, have an accountable person or system, execute consistently, and generate sufficient evidence for verification.

For example, an organization may require approval before granting access to customer data. The approval requirement is the control objective; the manager confirming business need is the control activity; the form or approval record is the evidence. If the system automatically blocks requests lacking valid approval, that blocking step is part of an automated control.

A control is not synonymous with a policy or a tool. Policies state requirements and direction; procedures describe execution steps; tools assist execution or monitoring; whereas controls are specific mechanisms that achieve objectives and reduce risk. Purchasing an access management system does not prove access was provisioned properly, reviewed, or revoked promptly.

Within a control framework, organizations commonly distinguish manual controls from automated controls. Both types can be combined in the same process. Selection depends on the nature of the decision, transaction volume, repeatability, data quality, risk level, and system maintainability.

## 2. What Is a Manual Control?

A **manual control** is a control in which humans directly perform one or more critical steps to prevent, detect, or handle deviations. Performers typically review information, apply criteria, exercise judgment, or grant approval before an activity proceeds.

Examples:

- A manager reviews and approves a privileged access request.
- An information security analyst inspects an anomalous access report and determines which cases require investigation.
- A data owner reviews the list of users with access each quarter.
- An operations team reconciles backup results against system reports and signs off.
- Legal reviews security clauses in a supplier contract prior to signing.

Manual controls suit activities requiring contextual judgment, criteria hard to express fully as machine rules, moderate case volumes, or business considerations. However, manual controls are susceptible to human error, inconsistency, workload pressure, conflicts of interest, staff turnover, and incomplete evidence retention.

A control does not become automated merely because the performer uses a computer or fills out an electronic form. If a manager reads information and makes an approval decision themselves, the decision-making activity remains manual. Electronic tools can support logging, reminders, or evidence retention without performing the control decision itself.

## 3. What Is an Automated Control?

An **automated control** is a control executed by a technology system according to configured rules, settings, or logic. When a condition is satisfied or violated, the system automatically permits, denies, alerts, logs, or executes predefined actions without requiring human per-case decisions.

Examples:

- A system denies login when a user fails multi-factor authentication.
- An access control mechanism permits only users in approved groups to view a dataset.
- A configuration management platform detects non-compliant server settings and generates an alert.
- A change management system blocks deployment if mandatory approvals are missing.
- A monitoring tool automatically detects multiple failed logins and triggers an alert.
- A backup system runs automatically on schedule and logs success or failure outcomes.

Automated controls are useful for activities with clear rules, high volumes, high frequency, and consistent enforcement needs. They can reduce repetitive manual errors and produce structured logs. However, automated controls can still fail due to misconfiguration, software bugs, inaccurate input data, abused admin privileges, uncontrolled system changes, or broken monitoring mechanisms.

Automation does not guarantee control effectiveness. A flawed rule applied automatically can generate deviations across thousands of transactions. Therefore, organizations must control the design, change, testing, deployment, and monitoring of automated rules.

## 4. IT-Dependent Manual Controls and Hybrid Controls

In practice, many controls sit between the two categories above.

### 4.1. IT-Dependent Manual Controls

These are controls performed by humans that rely on information or reports generated by IT systems. For example, a manager downloads an access report from an IAM tool, reviews unusual privileges, and signs off. The review decision is manual, yet the control's reliability depends on the completeness, accuracy, and timeliness of the report.

For such controls to be effective, verify:

- The report pulls data from the right system and scope.
- Data has not been omitted, altered, or misfiltered unnoticed.
- Extraction timing aligns with the review period.
- Reviewers understand criteria and have sufficient details to spot deviations.
- Review outcomes, exceptions, and actions are retained.

If the report is incomplete, a manager might sign off while still missing invalid access rights. Thus, beyond testing the reviewer, examine the IT general controls and application controls producing the report.

### 4.2. Hybrid Controls

Hybrid controls combine automated steps and manual steps. For instance, a system detects a special access request, validates mandatory fields, and routes the request to a manager for approval. Once approved, the system automatically provisions access within allowed bounds and logs the event. The manager performs the decision; the system executes checks and actions per rules.

A hybrid workflow must clarify:

- Which steps the system executes and which rules apply.
- Which steps require human review or approval.
- Conditions transitioning from automated to manual steps.
- Handling when systems are unavailable or data is invalid.
- Who oversees the end-to-end process and handles exceptions.

Do not label an entire workflow automated if a critical approval step still depends on human decision-making. Accurate classification helps organizations identify the right evidence and testing methods.

## 5. Comparing Manual and Automated Controls

| Criterion | Manual Control | Automated Control |
|---|---|---|
| Execution method | Humans review, decide, or act | System enforces configured rules or logic |
| Flexibility | Handles exceptions and complex context | Best for clear conditions; exceptions require explicit design |
| Consistency | Depends on competence, guidance, and diligence of performers | Consistent if rules, data, and systems are accurate |
| Scalability | Higher volumes typically require more staff or time | Handles high volumes at lower marginal cost post-deployment |
| Speed | Depends on working schedules and review time | Can execute near real-time or on schedule |
| Primary risks | Errors, omissions, delays, missing evidence, or conflicts of interest | Misconfiguration, bugs, bad data, uncontrolled changes, or widespread error propagation |
| Evidence | Minutes, signatures, checklists, emails, or review records | System logs, configurations, execution outputs, alerts, and change trails |
| Cost | Labor costs and process maintenance | Design, integration, licensing, operation, and maintenance costs |
| Business judgment | Handles qualitative assessments and complex exceptions | Only handles conditions explicitly modeled |
| Dependencies | Depends on performers and procedures | Depends on systems, configurations, data, admin rights, and IT general controls |

Neither type is universally superior. A manual control with clear criteria, competent staff, and complete evidence can outperform a misconfigured automated rule. A well-tested and well-monitored automated control can be far more reliable than manually reviewing thousands of transactions daily.

## 6. Classification by Control Purpose

Manual and automated describe how a control is executed. Another classification dimension describes the control's purpose. These two dimensions can be combined.

| Purpose | Meaning | Manual Example | Automated Example |
|---|---|---|---|
| Preventive | Prevent an inappropriate event or action from occurring | Manager approves before access provisioning | System denies requests violating access policy |
| Detective | Identify an event or deviation that occurred | Staff review log reports | System alerts on anomalous logins |
| Corrective | Return state to acceptable levels after deviation | Admin remediates per approved incident ticket | System auto-locks accounts upon configured risk conditions |
| Directive | Guide desired behavior and execution | Training, guidelines, and management sign-offs | Workflow portal displays instructions and enforces mandatory confirmations |
| Compensating | Reduce risk when primary control cannot be fully applied | Additional review by authorized personnel | Enhanced monitoring and automated access restrictions |

A control may serve multiple purposes, but a primary purpose must be defined for design and testing. For example, an automated alert is a detective control; if the alert routes to a handler with a remediation workflow, the full chain can encompass both detection and correction.

## 7. How to Choose the Control Type

Choosing manual, automated, or hybrid controls should reflect risks and operational context. Do not automate simply because technology allows it, nor stay manual merely out of legacy habit.

### 7.1. Standardization of Decisions

If conditions can be clearly expressed as rules with reliable data, automated controls usually fit. For instance, denying login when an account is locked or lacks required authentication factors.

If decisions require examining business purpose, context, sensitivity, or exceptions, manual steps may be necessary. For instance, assessing whether a supplier has valid justification to access sensitive data.

### 7.2. Frequency and Volume

Continuous or high-volume transactions typically suit automated controls for consistent enforcement. Infrequent yet high-impact activities may suit manual approval by an authorized party paired with automated validation of mandatory prerequisites.

### 7.3. Risk Level and Response Speed

Risks requiring near-real-time reaction—such as blocking suspicious logins or halting excessive data downloads—typically require automated controls. Strategic decisions or risk acceptance typically require human authority review, even when systems supply supporting data.

### 7.4. Data Quality and System Reliability

Automated controls depend on input data, configuration, system clocks, and platform availability. If data is unstandardized or frequently wrong, automation can amplify errors. Before automating, define data sources, validation rules, missing-data handling, and quality monitoring.

### 7.5. Lifecycle Cost and Maintainability

Compare total costs of design, integration, testing, licensing, operations, monitoring, updates, and recovery. An automated rule carries higher upfront investment yet fits repetitive, high-volume flows. A simple manual step may be preferable when cases are rare and criteria shift frequently with context.

### 7.6. Capability and Segregation of Duties

Manual controls require performers with suitable skills, time, authority, and freedom from conflicts of interest. Automated controls require capable designers, admins, testers, and monitors. For both types, separate requesters, approvers, deployers, and reviewers where risk requires.

## 8. Designing a Verifiable Control

A control should be described specifically enough for others to understand, execute, and verify. Use this structure:

**When [condition/event], [role or system] performs [activity] per [criteria/frequency], retains [evidence], and handles [exceptions] within [timeframe].**

Manual control example:

"Quarterly, data owners review the list of users holding access to the customer data repository, reconcile against job roles, and confirm which rights to retain or revoke. Unjustified permissions are routed to unit managers for removal within five business days. Review outcomes, exceptions, and revocation evidence are stored in access management records."

Automated control example:

"When a user logs into the records management system from an untrusted device, the system enforces multi-factor authentication. If authentication fails, the system denies the login session and logs the event for monitoring."

A solid control description should specify these attributes:

| Attribute | Content to Define |
|---|---|
| Control objective | Which risk or consequence must be prevented, detected, or limited? |
| Scope | Which assets, systems, data, units, and transactions are covered? |
| Control owner | Who is accountable for design, maintenance, and reporting effectiveness? |
| Performer / executing system | Who or which component directly executes the activity? |
| Frequency or trigger | Does the control run continuously, on schedule, or on demand? |
| Execution criteria | Which conditions count as pass, fail, or exception? |
| Evidence | Which records prove the control ran and show its outcome? |
| Exceptions | How are deviations logged, approved, and handled? |
| Timeframe | When must completion, reporting, or remediation occur? |
| Testing method | Who verifies design and operating effectiveness, and how? |

Avoid generic descriptions like "IT secures the system" or "management reviews periodically." Such phrases reveal nothing about activities, scope, frequency, criteria, or evidence.

## 9. IT General Controls and Application Controls

Automated controls often depend on underlying mechanisms. Thus, evaluating an application control requires examining the supporting IT environment.

### 9.1. IT General Controls (ITGCs)

IT general controls support the reliable operation of systems and applications. Common groups include:

- Logical access and privileged access management.
- Program, configuration, and infrastructure change management.
- Software development, testing, and deployment.
- System operations, backup, monitoring, and incident handling.
- Service account, secret, and key management.
- Supplier and outsourced IT service management.

If unauthorized users can alter automated rules, application controls lose effectiveness. If program changes lack testing and approval, control logic may be broken or bypassed. Consequently, automated control effectiveness usually depends on IT general controls.

### 9.2. Application Controls

Application controls are embedded within applications or data-processing workflows to ensure transactions are valid, complete, accurate, and authorized. Examples:

- Validating required fields and data formats.
- Rejecting transactions exceeding thresholds.
- Verifying existence of customer IDs or account IDs.
- Blocking duplicate transaction submissions per defined rules.
- Recording creator, approver, and modification timestamps.
- Blocking processing when mandatory approvals are absent.

An application control may be automated or include manual steps. Define input data, processing rules, outputs, and configuration modification permissions.

## 10. Evidence and Control Effectiveness Testing

Control effectiveness cannot be concluded from design descriptions or performer assertions alone. Appropriate evidence and testing of both design and operation are required.

### 10.1. Evidence for Manual Controls

Examples:

- Requests and approvals with clear individuals, timestamps, and scope.
- Completed checklists with explained exceptions.
- Access review minutes and revocation action lists.
- Reconciliations, signatures, or traceable electronic sign-offs.
- Evidence of exception handling and completion verification.

Evidence must demonstrate who acted, when, what content was reviewed, which criteria applied, and what resulted. A checkmark on a checklist without the reviewed dataset may not suffice to prove the activity occurred with quality.

### 10.2. Evidence for Automated Controls

Examples:

- Active configuration and rule versions.
- Test results covering allowed, denied, and exception cases.
- Execution logs, alerts, and handling outcomes.
- Configuration change approvals and change control records.
- Evidence of system health monitoring and fallback mechanisms.
- Lists of users authorized to change rules and access review results.

A point-in-time configuration screenshot shows observed state but does not prove continuous operation across an entire period. Combine logs, change history, test results, and monitoring evidence.

### 10.3. Testing Design and Operating Effectiveness

**Design testing** determines whether a control can address risk if executed properly. Examine objective, scope, performer, criteria, frequency, and exception handling.

**Operating effectiveness testing** determines whether the control actually operated accurately, completely, and consistently across the evaluation period. Use inquiry, observation, document inspection, reperformance, log analysis, or transaction sampling depending on control type.

For manual controls, examine representative samples, performer competence, approval trails, and exception handling. For automated controls, examine logic, configurations, data, program changes, admin rights, and execution logs. If rules changed mid-period, identify which version operated during each timeframe.

## 11. Managing Risks of the Controls Themselves

Controls can also fail or create new risks. Organizations must consider the following situations.

### 11.1. Risks of Manual Controls

- Performers miss cases due to heavy workload.
- Unclear criteria lead different performers to make inconsistent decisions.
- Approvers lack independence or hold conflicts of interest.
- Activities run without retaining evidence.
- Reminders or reviews lag when owners are absent.
- Performers rubber-stamp confirmations without inspecting content.

Mitigations include standardizing guidelines, training, segregation of duties, peer checks, workload limits, designating backups, automated reminders, and independent sample reviews.

### 11.2. Risks of Automated Controls

- Misconfigured rules or thresholds permit invalid transactions or block valid operations.
- Bad input data causes the system to make faulty decisions.
- Software or config changes break control effectiveness.
- Privileged accounts are abused to disable controls.
- System unavailability stalls workflows.
- Alert fatigue causes monitors to overlook critical signals.
- A single common bug impacts multiple dependent applications simultaneously.

Mitigations include change management, regression testing, separating dev and deploy rights, config monitoring, privileged account controls, data validation, redundancy, and fallback procedures during outages.

### 11.3. Risks in Hybrid Workflows

A hybrid workflow can fail at handoff points. For example, the system generates an alert with no recipient; an approver signs off yet the system fails to provision access; or the system executes without notifying the owner. Test the entire end-to-end flow from trigger to final outcome, covering queues, notifications, deadlines, and error handling.

## 12. Real-World Example: Data Access Provisioning Control

An organization stores customer data in a centralized data warehouse. The risk is that employees or service accounts access data beyond business need. The organization must control new provisioning, modifications, and revocations.

**Hybrid design:**

1. Employee submits an access request via the access portal, stating purpose, required data, and duration.
2. System automatically validates mandatory fields, authenticates the requester, and routes to the right data owner.
3. Data owner reviews purpose and scope, then approves or rejects.
4. System checks valid approval, provisions access by defined role, and logs the action.
5. Upon expiration, system notifies or automatically revokes access per approved rules.
6. Quarterly, data owners review access reports and exceptions; InfoSec samples reviews and tracks overdue actions.

**Step classification:** field validation, routing, provisioning, and scheduled revocation are automated; judging purpose and access scope is manual; reviewing system-generated reports is an IT-dependent manual control.

**Evidence to retain:** original request, requester identity, approval details, role version, provisioning/revocation logs, review reports, and exception handling outcomes.

**Scenarios to test:** does the approver hold proper authority; can the system provision without approval; does access auto-expire; can an admin self-provision access; is report data complete; do alerts route to handlers?

This example shows automating rule-based steps increases consistency while business decisions still require authorized humans. Overall effectiveness depends on workflow, data, configurations, and oversight.

## 13. Process for Building and Maintaining a Control Framework

Organizations can implement through the following steps:

### Step 1: Identify Objectives and Risks

Define business objectives, assets, risk scenarios, and risk levels to treat. Every control must map to a specific risk or requirement; avoid creating controls merely to inflate catalog counts.

### Step 2: Determine Control Type and Purpose

Choose manual, automated, or hybrid; simultaneously determine whether the purpose is preventive, detective, corrective, directive, or compensating. Document why the choice fits the risk level and operation.

### Step 3: Design Activities and Criteria

Describe trigger conditions, scope, executing role or system, frequency, pass criteria, exceptions, and deadlines. If automated, specify rules, input data, change permissions, and error handling when systems fail.

### Step 4: Assign Responsibilities

Designate control owner, performer, approver, and reviewer. Ensure performers possess appropriate skills, authority, and resources; segregate duties where required.

### Step 5: Pre-Production Testing

Test normal cases, deviations, exceptions, missing data, and system unavailability. For automated controls, test both allow and deny conditions. For manual controls, verify guidelines and templates help performers apply criteria consistently.

### Step 6: Operate and Retain Evidence

Execute on schedule or trigger event. Record results, exceptions, handlers, and timestamps. Protect evidence per information classification and retention rules.

### Step 7: Monitor and Test Effectiveness

Track metrics, errors, exceptions, handling times, and changes. Periodically test design and operating effectiveness, and assess IT general controls supporting automated or IT-dependent manual controls.

### Step 8: Improve When Context Changes

Review upon changes to systems, data, processes, personnel, suppliers, legal obligations, or risk levels. If controls no longer suit, adjust design, add measures, or alter execution; keep version history and needed approvals.

## 14. Metrics for Monitoring Control Effectiveness

Metrics show whether controls run properly and work. Combine activity, quality, and outcome metrics.

| Metric | Suitable Control Type | Interpretation |
|---|---|---|
| On-time access review completion rate | Manual or IT-dependent manual | Reflects progress; also verify review quality and revocation actions |
| Request rejection rate for missing criteria | Automated | Shows rules block invalid requests; check for false blocks too |
| Rate of alerts handled within SLA | Automated detection + manual handling | Reflects ability to convert alerts into action |
| Overdue control exceptions | Both types | Signals unhandled or unrenewed deviations |
| Percentage of rule changes tested and approved | Automated | Reflects change management discipline |
| Sample test pass rate | Both types | Supports assessing operating effectiveness within sample scope |
| Count of disabled or bypassed controls | Primarily automated, may include manual | Analyze rationale, actor, and risk impact |

Metrics require definitions, data sources, frequency, accountable owners, and action thresholds. Do not optimize completion rates by marking controls done without evidence or skipping hard exceptions.

## 15. Common Mistakes

- **Equating tools with controls:** purchasing or installing software without defining objectives, scope, and operational accountability.
- **Automating unclear rules:** turning ambiguous process criteria into machine logic without standardizing decisions.
- **Ignoring input data:** trusting automated systems blindly even when data sources are incomplete or wrong.
- **Lack of change control:** letting admins edit rules without testing and approval.
- **Treating automated reports as complete automated controls:** humans must still review and act on outputs without clear assignment.
- **Missing manual evidence:** obtaining sign-offs without saving reviewed contents, exceptions, and outcomes.
- **No segregation of duties:** letting one person request, self-approve, execute, and self-attest a sensitive activity.
- **No exception design:** workflows stall or bypass controls when encountering non-standard cases.
- **Testing configurations only:** failing to verify whether controls operated across the whole period and scope.
- **Ignoring IT general controls:** assessing an application rule without checking who can alter or disable it.
- **Not reviewing on context change:** legacy controls keep running even after systems, data, or workflows change.

## 16. Self-Check Exercise

**Scenario:** An organization requires all changes to its payment system to be approved before deployment. Staff submit requests in a change management tool; the system validates mandatory fields and routes requests to managers. Managers review impact and approve. Then, an automated deployment tool executes changes if valid approval exists. Deployment logs are sent to operations for end-of-day review.

Answer:

1. Which steps are manual controls, automated controls, and IT-dependent manual controls?
2. What risks arise if approvers do not understand impact or rubber-stamp approvals?
3. How should approval verification rules and deployment tool modification permissions be controlled?
4. What evidence proves changes were approved and deployed properly?
5. How should tool unavailability or undelivered logs be tested?
6. Propose two metrics to monitor control workflow effectiveness.

A strong response identifies manager review and approval as manual; mandatory field checks, routing, approval verification, and rule-based deployment as automated; and operations reviewing tool-generated logs as an IT-dependent manual control. Tool admin permissions must be controlled, approval logic tested, full logs retained, and fallback procedures established when tools or evidence pipelines fail.

## Conclusion

Manual controls rely on humans to review, decide, or execute control activities; automated controls use rules and systems for consistent enforcement; IT-dependent manual controls and hybrid controls bridge the two. Suitable selection must reflect objectives, risk levels, standardization, frequency, data quality, and maintainability. Regardless of execution method, controls still require owners, criteria, evidence, exception handling, and effectiveness testing. When properly designed and monitored, a control framework helps organizations reduce risk and demonstrate governance accountability.

# Maker and Checker

In information security risk governance, a control activity is only reliable when someone executes it according to procedure and there is a mechanism confirming the result meets requirements. If the same person requests, approves, executes, and confirms work themselves, errors or abuse may go undetected. Therefore, organizations must clearly separate the **maker** and the **checker**.

The maker is responsible for carrying out an action within approved authority and procedures. The checker conducts an independent review at an appropriate level to verify that the action, evidence, and outcome meet criteria. This separation is part of segregation of duties (SoD), helping reduce risks of errors, fraud, and privilege abuse while creating evidence for oversight and audit.

Segregation must be based on risk and task scale. Not every operation requires two approvers, but actions with major impact, low reversibility, sensitive data, or special privileges usually require explicit checking. When small organizations lack sufficient staff to fully separate roles, compensating controls and sufficient evidence are needed for authorized review.

## 1. Concepts and Purpose

### Maker

The maker (executor, maker, or operator) is the individual or group assigned to execute a specific task. They must understand requirements, use granted privileges, follow procedures, retain evidence, and report deviations. Makers must not unilaterally expand privilege scope or alter approval criteria during work.

Examples of makers:

- An administrator creating an account per an approved request.
- An engineer deploying configuration changes on a production system.
- An operations staff member running backup jobs and logging results.
- A vulnerability specialist applying patches on servers.
- A procurement officer executing contract signing after conditions have been approved.

### Checker

The checker (checker, reviewer, or approver depending on authority) is the individual assigned to verify that the work was performed per requirements. Checking may occur before the action is permitted, after completion, or at both points.

The checker needs sufficient competence, information, and access to evidence to evaluate. They must check against defined criteria, record outcomes, require corrections when deviations are found, and escalate if risk exceeds authority.

Not every checker is an approver. A technical checker may confirm configurations meet standards; an authorized manager decides whether to accept risk or permit high-impact changes. Organizations must clearly describe this distinction in procedures.

### Segregation of Duties

Segregation of duties is dividing sensitive steps or authorities among different individuals or roles so one person cannot single-handedly complete an entire chain of actions capable of causing undetected errors or abuse.

An activity chain may include:

1. Initiating a request or proposal.
2. Confirming business need and scope.
3. Approving the action or risk.
4. Executing the change.
5. Checking outcomes and evidence.
6. Monitoring, reconciling, and handling exceptions.

Depending on risk level, one individual may cover multiple low-sensitivity steps, while steps creating conflicts of interest must be separated. For instance, an access requester should not approve that same access; an administrator deploying a critical change should not be the sole person confirming the change meets requirements.

### Purpose in Governance and Risk Management

Separating maker and checker helps:

- Reduce the chance an individual creates and conceals errors or unauthorized actions.
- Limit abuse of privileged rights and access to sensitive data.
- Increase control reliability via verification of outcomes by another role.
- Clarify accountability during deviations, incidents, or decisions exceeding authority.
- Create traceable evidence for management, oversight, and audit.
- Help the organization demonstrate that risks are handled per defined policies and authority.

## 2. Distinguishing Execution, Checking, Approval, and Independent Assurance

Roles often collaborate in one activity while serving different goals. Merging them into a single broad concept causes organizations to misread authority or assume a single sign-off replaces every form of checking.

| Role | Key Question | Typical Responsibility | Example |
|---|---|---|---|
| Requester / Initiator | What work needs doing and why? | States need, scope, rationale, and input info | Team lead requests access for a new hire |
| Maker | Was the work performed per request? | Executes operation, logs, and retains evidence | Administrator creates account per approved ticket |
| Checker | Do results meet criteria and is evidence complete? | Independent verification commensurate with risk, logs deviations | Another administrator verifies permission groups and account duration |
| Approver | Should the action be permitted or risk accepted? | Makes decisions within authority | Data owner approves access to sensitive data |
| Risk owner | Who is accountable for the risk and treatment plan? | Assesses residual risk, tracks treatment, and proposes acceptance | System owner is accountable for operational risk |
| Independent assurer | Are governance and controls designed and operating effectively? | Evaluates independently, reports findings and recommendations | Internal audit tests sample access provisioning records |

In some procedures, the approver may also act as checker. However, the organization must explicitly define what they check and whether they possess sufficient expertise and evidence. A single "Approve" button in a system does not by itself prove the approver checked thoroughly.

Checking in operational procedures also differs from independent audit. A checker may belong to the same operations unit, yet must be independent from the specific operation under review at an appropriate level. Internal audit carries broader evaluation scope and accountability, and must maintain independence from the activities it audits.

## 3. Principles of Designing Segregation of Duties

### Risk-Based Segregation

Segregation depth should be commensurate with potential impact, likelihood of error or abuse, data sensitivity, and action reversibility. Updating content on a test page may only require peer review; modifying firewall rules protecting critical systems typically requires pre-approval and post-deployment verification.

### Separating Conflicting Privileges

The organization must identify task pairs enabling an individual to execute and conceal behavior. Common pairs needing scrutiny include:

- Requesting access and approving that exact access.
- Approving payments and executing payments.
- Developing code and pushing code into production.
- Executing changes and self-confirming the change met requirements.
- Managing data and modifying or deleting audit logs recording that activity.
- Managing encryption keys and self-approving key usage or recovery.
- Proposing risk acceptance and self-approving residual risk.

This list is a starting point. Organizations must analyze actual processes and privileges to detect conflicts in their own context.

### Sufficient Independence for Objective Checking

The checker must not directly produce the output being checked or hold interests making objective evaluation difficult. Independence can be structured across individuals, teams, management levels, or different units depending on risk level.

If the checker belongs to the same team as the maker, the organization should ensure they did not participate in that task, can access source evidence, and can require remediation or escalate. For particularly sensitive actions, using a checker from another unit or higher management level should be considered.

### Clear Authority and Minimum Limits

Each role receives only the privileges needed to complete its duties. Makers should not hold rights to self-elevate privileges, delete evidence, or alter check criteria. Checkers need rights to view evidence and reject confirmation when criteria are unmet, without necessarily holding rights to alter systems.

### Criteria- and Evidence-Based Checking

Criteria must be pre-defined, verifiable, and tied to policy or control requirements. Evidence must show who executed, who checked, timestamps, target object, outcome, and how deviations were handled.

### Avoiding Unnecessary Delays

Excessive segregation can stall workflows or turn approvals into rubber-stamping. Design just enough steps, using automation and risk tiering. For repetitive tasks, systems can automatically verify technical rules and route exceptions to authorized persons.

## 4. Forms of Checking

Checking can be designed by timing, scope, and execution method.

### Pre-Execution Checking

A checker or approver reviews the request, risk, scope, and plan before permitting the operation. This form suits critical changes, sensitive access grants, system releases, and exception acceptance.

For example: before granting production database admin privileges, the system owner confirms business need, duration, and scope; an authorized approver reviews risk; the administrator executes only after the request is valid.

### Post-Execution Checking

The checker verifies actual outcomes post-operation, reconciling against the approved request and inspecting evidence. This form suits confirming configurations, access rights, backup results, or applied patches.

### Continuous or Automated Checking

Systems can apply automated rules to check configurations, permissions, logs, or control status. Automation boosts consistency yet requires a rule owner, testing, error monitoring, and exception-handling mechanisms. An automated alert does not count as completed checking if no person or process is accountable for handling raised alerts.

### Sampling or Periodic Checking

When transaction volumes are high and risks are manageable, checkers can sample using risk criteria, perform periodic reconciliations, or review exceptions. Sampling methods, sample sizes, and finding-handling rules must be pre-defined. Sampling does not replace pre-execution controls for actions with severe, hard-to-reverse consequences.

### Specialized Independent Checking

An independent unit may conduct deep evaluations when risks are high, signs of conflict of interest appear, or independent assurance is required. For example, internal audit inspects privileged access provisioning over a period, or an assurance team evaluates change management effectiveness.

## 5. Coordination Workflow Between Maker and Checker

A typical workflow can be implemented through the following steps:

### Step 1: Initiate Request

The requester describes objective, reason, scope, affected objects, urgency, and deadline. The request needs an identifier for traceability and linkage to related assets, services, or risks.

### Step 2: Identify Authority and Duty Conflicts

The system or coordinator determines who holds approval rights, who executes, and who will check. Verify whether the assignee holds a conflicting role within the same transaction. If so, tasks must be reassigned or approved compensating controls applied.

### Step 3: Pre-Assessment and Approval

The authorized person examines validity, risks, control measures, execution window, and rollback plan if needed. Approval must state conditions, scope, and duration. Approvers should not rely solely on vague descriptions, needing enough information to understand impact.

### Step 4: Execution

The maker proceeds strictly within the approved scope, using an individual named account and following procedures. If discrepancies arise, they must halt or request re-approval depending on impact severity. Actions must never be unilaterally expanded just to finish faster.

### Step 5: Record Evidence

The maker logs details on operations, timestamps, systems, results, errors, and any deviations from plan. Evidence must come from trustworthy sources such as system logs, workflow records, test outputs, or post-change configurations.

### Step 6: Check and Confirm

The checker reconciles outcomes against requests, acceptance criteria, and evidence. They clearly record pass, fail, or additional info needed. If failed, the work must be corrected, rolled back, or escalated per procedure.

### Step 7: Close Request and Monitor

Close the request only when approvals, execution evidence, and required check results are complete. Findings, exceptions, and residual risks must have owners, deadlines, and tracking mechanisms.

The workflow can be streamlined for low-risk operations while retaining core control points and traceability.

## 6. Application in Information Security Activities

### Access Management

| Stage | Maker | Checker / Approver |
|---|---|---|
| Propose access | User's manager or business owner | Manager confirms business need and scope |
| Approve sensitive access | System or data owner | Authorized level per policy |
| Create or modify rights | IAM administrator | Another operator or automated control reconciling rights against approved request |
| Periodic review | Application/data owner confirms ongoing need | Manager or control unit reviews completion and exceptions |
| Revoke access | IAM administrator or operations unit | Reconciles termination/transfer lists and confirms rights are revoked |

IAM administrators should not self-request and self-approve their own access. Emergency or privileged accounts require time-bound provisioning, monitoring, and post-event review.

### System Change Management

The change proposer states reason, scope, risk, and test plan. An authorized person approves before deployment. An engineer executes the change per plan; another person or independent check verifies configuration, functionality, security, and post-deployment results.

For emergency changes, the organization may allow an expedited procedure per policy, yet must log reason, authorizer, scope, and post-review within a defined deadline. "Emergency" must not become a routine excuse to bypass controls.

### Vulnerability and Patch Management

Technical teams receive vulnerability lists, assess scope, and apply patches or mitigations. The checker verifies versions, configurations, rescan results, and service functionality. If patching on time is unfeasible, the risk owner approves interim measures and remediation deadlines.

Deployers should not self-close findings based solely on an update command returning success. Evidence is needed proving the vulnerability was genuinely addressed or risk reduced via compensating measures.

### Backup and Recovery

Operations staff monitor backup jobs, resolve errors, and retain logs. Checkers review status, scope, and backup integrity. For critical recovery tests, an independent observer should confirm data and services meet recovery targets.

The maker should not be the sole person confirming backups are restorable. Test results must record data, timestamps, recovery time, discrepancies, and limitations.

### Encryption Key Management

Key administrators generate, rotate, back up, or revoke keys per procedure. Sensitive actions such as key export, key recovery, or changing usage policies require appropriate approval and independent checking. Under dual control, two individuals hold the required components or privileges so neither can complete sensitive actions alone.

### Supplier Management

Business units propose service needs; information security, legal, and procurement evaluate respective aspects. Authorized leadership approves risks and contracts. Operations staff grant access per approved conditions; another party checks access rights, durations, and access logs. Periodic reviews require someone appropriately independent from daily contract management.

### Risk Acceptance and Exceptions

Exception proposers describe rationale, scope, duration, and compensating measures. The risk owner assesses consequences and options. An authorized person decides acceptance or rejection. A separate role monitors conditions, expiration dates, and exception closure.

Proposers must not self-approve risks of operations they directly manage if doing so conflicts with delegation policies.

## 7. Responsibility Matrix and Duty Conflicts

Organizations can use a RACI matrix to clarify roles. RACI comprises:

- **R – Responsible:** person directly performing the work.
- **A – Accountable:** person holding ultimate accountability and decision authority over outcomes.
- **C – Consulted:** person needing consultation prior to decision or execution.
- **I – Informed:** person needing notification of outcomes.

Example for a sensitive access provisioning process:

| Activity | Requesting Manager | Data Owner | IAM Admin | Checker | Information Security |
|---|---|---|---|---|---|
| Define need | R | A | I | I | C |
| Assess sensitivity | C | A/R | I | I | C |
| Approve access | C | A | I | I | C |
| Provision access | I | I | R | I | I |
| Verify provisioned rights | I | C | I | A/R | C |
| Periodic access review | R | A | C | C | I |
| Revoke access | I | A | R | C | I |

The matrix must be tailored to actual structure. Each activity requires one clear Accountable person or role; assigning A to multiple people blurs ultimate accountability. RACI also does not replace defining approval authorities and duty conflicts within systems.

### Reference Segregation of Duties Matrix

| First Duty | Conflicting Duty | Risk if Controlled by the Same Person |
|---|---|---|
| Request access | Approve access | Self-granting access or granting to unsuitable persons |
| Execute change | Verify and close change | Concealing errors or out-of-scope changes |
| Develop code | Approve and deploy to production | Pushing unreviewed code into live environments |
| Record transactions | Reconcile transactions | Creating and concealing fraudulent transactions |
| Manage data | Delete or edit audit logs | Erasing trails of unauthorized activity |
| Propose exception | Approve exception | Self-accepting risk to avoid executing controls |
| Operate backups | Independently confirm recoverability | Overlooking corrupted or unrestorable backups |

Conflict matrices should be maintained against actual roles and permissions in systems. Looking solely at org chart titles can overlook shared accounts or individuals holding multiple accounts with different privileges.

## 8. Compensating Controls When Full Separation Is Unfeasible

In small organizations, an operations team may have only one or two people. One person may have to perform multiple tasks due to staffing constraints. This does not automatically mean controls cannot operate, yet the organization must identify conflicts and design compensating measures.

Measures may include:

- **Pre-approval by management:** authorized person confirms need, scope, and duration before operation.
- **Independent post-review:** manager or external specialist reviews logs, configurations, and evidence within a defined timeframe post-operation.
- **Automated monitoring:** systems record immutable logs, alert on privileged actions, and detect out-of-process changes.
- **Time and scope limits:** granting temporary privileges, least privilege, monitored access sessions, and automatic revocation.
- **Periodic reconciliation:** another party reconciles requests, logs, outcomes, and current privilege lists.
- **Dual control:** requiring two individuals to participate together or jointly supply authentication factors for sensitive actions.
- **Independent sample review:** another unit or independent evaluator inspects high-risk transactions.

Compensating controls require an owner, frequency, criteria, evidence, and deviation handling procedures. A review existing only on a calendar without execution evidence is insufficient to offset missing segregation.

### Example for a Small IT Team

A company has one system administrator directly deploying server changes. The company cannot yet staff a second on-call person. A workflow can be designed as follows:

1. The service manager approves the request, scope, change window, and rollback plan.
2. The administrator executes using an individual account; systems record centralized logs and store before/after configurations.
3. The service manager or designated specialist checks results, logs, and acceptance criteria on the next business day.
4. Unplanned actions generate alerts and are reported immediately to the accountable person.
5. Emergency changes undergo post-review on a shorter deadline with mandatory justification.

This measure does not eliminate every conflict, yet creates independent detection and traceability. As systems or risk levels grow, the company must consider adding staff or independent monitoring services.

## 9. Evidence of Execution and Checking

Evidence must show the entire chain of accountability, not merely a generic checkmark. Records for an important transaction or change should include:

1. Request ID, initiator, purpose, and timestamp.
2. Scope, target object, sensitivity, and related risk assessment.
3. Approver, authority, timestamp, and approval conditions.
4. Maker, account used, timestamp, and actions performed.
5. Source evidence such as system logs, before/after configurations, test outputs, or minutes.
6. Checker, check criteria, outcome, and confirmation timestamp.
7. Deviations, exceptions, corrective actions, accountable person, and deadline.
8. Request closure result and residual risk if applicable.

Evidence must be protected from unauthorized modification, carry retention periods, and have appropriate access controls. Where systems log timestamps, time sources must be synchronized and cross-system correlation preserved. Shared accounts undermine accountability attribution; individual identities and privileged session management should be used.

### Example Change Verification Record Structure

| Field | Example Content |
|---|---|
| Change ID | CHG-2026-015 |
| Objective | Update security configuration for application server |
| Approval | Service owner; approved timestamp and scope |
| Maker | Operations engineer's named account |
| Execution evidence | Command logs, before/after configuration versions, deployment time |
| Check criteria | Service operational, configuration compliant, no critical errors |
| Checker | Another engineer or designated technical manager |
| Result | Pass/fail; findings and corrective actions |
| Change closure | Authorized person confirmation and closure timestamp |

IDs and data in the table are examples only. Actual records must link to the organization's change management system and source evidence.

## 10. Monitoring Effectiveness of Segregation of Duties

Organizations must monitor whether segregation procedures are genuinely followed and whether they catch deviations. Metrics that may be used:

| Metric | Meaning | Usage |
|---|---|---|
| Rate of sensitive transactions with distinct maker and checker | Measures compliance with maker-checker principle | Track by transaction type and risk level |
| Count of unresolved SoD conflicts | Indicates privilege combinations at risk of abuse | Prioritize conflicts involving privileged rights and sensitive data |
| On-time check completion rate | Measures whether checks occur per procedure | Analyze delayed cases and root causes |
| Check deviation detection rate | Shows control's ability to detect issues | Review criteria quality and deviation severity |
| Count of overdue exceptions | Measures lingering risk from missing segregation or bypassed procedures | Report to owners and approval levels |
| Corrective action completion rate | Tracks resolution of post-check findings | Verify closure evidence and fix effectiveness |
| Count of privileged actions lacking individual identity | Detects shared accounts or untraceable logs | Plan replacement and heightened monitoring |

Metrics need definitions, scope, data sources, owners, and reporting frequency. A high check completion rate does not mean the control is effective if checkers merely sign off without inspecting evidence. Conversely, rising findings may indicate checking is catching issues better; severity and remediation trends must be examined.

## 11. Practical Scenario: Granting Administrative Access to a Customer Data System

A technical staff member needs temporary administrative rights on the customer database to troubleshoot a performance issue. The database holds personal information and serves multiple services. If staff self-request, self-approve, and self-provision rights, they could gain broader privileges than needed or access data without adequate oversight.

### Role Assignment

- Technical manager initiates the request, stating incident, required work, and duration.
- Data owner confirms data scope and access purpose.
- System owner or delegate approves temporary administrative privileges.
- IAM administrator provisions rights per approved configuration.
- Independent checker confirms rights, duration, privileged groups, and session logs.
- Risk owner tracks exceptions and residual risk if control conditions are incomplete.

### Execution Steps

1. The request specifies incident ID, reason, account, system, planned actions, and needed duration.
2. The approver confirms least privilege, shortest needed duration, and monitoring requirements.
3. The IAM administrator grants rights to an individual account, enables strong authentication, and configures automatic revocation.
4. The technical staff member works via a logged session; any out-of-scope action requires re-approval.
5. The checker verifies rights were revoked, logs were saved, and data was not accessed outside purpose.
6. If deviations are found, the checker reports to the system owner and information security for handling.

### Evidence and Outcome

Records include requests, approvals, provisioning logs, session logs, revocation timestamp, check results, and findings. Thanks to segregation of duties, the organization can pinpoint who requested, who authorized, who provisioned, who used, and who confirmed outcomes. If an incident occurs, evidence supports investigation and accountability determination.

## 12. Common Mistakes

- **Segregating by job title only:** two people with different titles may still share an account or jointly control an entire workflow.
- **Checkers merely signing off:** failing to inspect evidence, criteria, or actual outcomes adds no control value.
- **Makers self-approving:** enables self-provisioning rights, self-deploying changes, or self-accepting risks.
- **Failing to distinguish checking and auditing:** daily operational reviews do not replace independent evaluation of the overall mechanism's effectiveness.
- **Not pre-defining criteria:** checkers evaluate subjectively, yielding inconsistent and untraceable results.
- **Creating excessive approval steps:** slows workflows, driving users to workarounds or rubber-stamp approvals.
- **Skipping emergency exceptions:** emergency actions lack post-review, deadlines, or accountable persons.
- **Failing to remediate privilege conflicts:** SoD matrices are drafted while actual system permissions go unreviewed.
- **Lacking compensating controls:** the organization knows staffing is tight yet fails to design independent monitoring or reconciliation.
- **Failing to retain evidence:** over time it becomes impossible to prove who executed, who checked, and what resulted.
- **Failing to track findings:** deviations are logged without an accountable person or remediation deadline.

## 13. Conclusion

Separating the maker and checker is a vital mechanism for reducing duty conflicts, curbing privilege abuse, and strengthening information security control reliability. Organizations must clearly define who initiates, who approves, who executes, who checks, and who is accountable for risks; while specifying criteria, authority, evidence, and deviation-handling methods.

Segregation depth must match risk impact and likelihood. When full separation is unfeasible, organizations must deploy compensating controls with owners, deadlines, and evidence. Periodic monitoring ensures segregation of duties operates in practice and supports decisions, oversight, and audits.

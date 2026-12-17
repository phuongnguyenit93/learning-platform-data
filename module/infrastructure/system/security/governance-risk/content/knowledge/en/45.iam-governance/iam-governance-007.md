# Segregation in IAM

## Learning objectives

After completing this lesson, learners will be able to:

- Explain the principle of segregation of duties (SoD) and its role in identity and access management (IAM) governance.
- Identify duty conflicts across business processes, system administration, and security operations.
- Distinguish static SoD, dynamic SoD, preventive controls, and detective controls.
- Build conflict matrices, map roles, and identify incompatible permission combinations.
- Design independent request, approval, provisioning, review, and revocation workflows.
- Manage privileged access, service accounts, and emergency access in alignment with SoD principles.
- Handle exceptions using compensating controls, monitoring, and properly authorized approvals.
- Track SoD effectiveness using verifiable evidence and metrics.

## 1. What is segregation in IAM?

**Segregation of duties (SoD)** is the principle of designing tasks and access rights so that no single individual can execute all critical steps of an activity capable of causing errors, fraud, privilege abuse, or concealment of actions. In IAM, SoD is enforced by separating roles, permissions, and responsibilities across independent individuals or groups.

For instance, an employee may submit a system access request, but that employee should not self-approve the request and self-provision their own access. Another authorized person must evaluate purpose, scope, and appropriateness before the IAM team executes provisioning. Afterward, critical permissions must be reviewed periodically by appropriate owners.

SoD does not apply exclusively to financial processes. In information security governance, conflicts arise when the same person develops source code, approves changes, and deploys to production; administers systems while holding rights to delete logs; manages accounts while self-approving privileged access; or operates a control while self-certifying that the control works effectively.

SoD aims to reduce the likelihood that one person can initiate, execute, and conceal a significant action without independent verification. While it cannot completely eliminate collusion or error risks, it establishes clear checkpoints and accountability.

## 2. Why is SoD important in IAM?

IAM governs identities, authentication, and access to applications, data, infrastructure, and services. If one identity receives excessive privileges or controls multiple steps in a single process, the organization may lose the ability to prevent and detect inappropriate behavior.

SoD helps organizations:

- **Prevent privilege abuse:** restrict one person from creating, approving, and executing sensitive transactions.
- **Reduce fraud and errors:** establish cross-checks among initiator, approver, and executor.
- **Protect integrity:** reduce unauthorized alteration of data, configurations, or transactions lacking independent review.
- **Protect confidentiality:** prevent individuals from accumulating access broader than job duties.
- **Increase accountability:** identify who requested, approved, provisioned, and reviewed.
- **Support audit and compliance:** provide evidence that conflicting access is prevented or monitored.
- **Mitigate insider risk:** control misuse of legitimate privileges for illegitimate purposes.
- **Improve role design quality:** avoid creating roles bundled with incompatible permissions.

A system with MFA, strong passwords, and thorough logs can still carry SoD risk. Those controls verify identity and record actions, yet they do not necessarily stop an individual from holding permissions to execute multiple conflicting steps.

## 3. Foundational concepts

### 3.1. Identity, account, and permission

- **Identity:** represents a person, service, device, or entity managed within the organization.
- **Account:** technical mechanism an identity uses to access a system.
- **Permission:** ability to perform a specific action on a resource, such as read, create, edit, delete, approve, or administer.
- **Role:** collection of permissions grouped by job function or responsibility.
- **Privileged access:** permissions capable of altering configurations, administering systems, accessing sensitive data, or controlling others' activities.

SoD must examine effective permissions assigned to an identity, including access inherited via groups, roles, nested groups, temporary rights, and shared accounts. Inspecting only catalog role names can miss conflicting combinations.

### 3.2. Duty conflicts

A duty conflict occurs when one person or identity can perform two or more actions whose combination introduces unacceptable risk. Conflicts may exist within one application or span multiple systems.

Examples:

- Creating a vendor and approving payments to that exact vendor.
- Creating a user and self-approving administrative rights for that account.
- Developing software, approving the release, and deploying to production.
- Administering systems and holding rights to delete or modify one's own audit logs.
- Creating access control rules and self-confirming the rules comply with policy.

### 3.3. Independence in verification

Verifiers must be sufficiently independent of the activity being checked. If one person executes a transaction and confirms their own transaction, the checkpoint ceases to provide assurance.

Independence does not always require two people from different departments in every situation. What matters is that the approver or reviewer is free from self-interest in the action, holds proper authority, and has sufficient information to evaluate.

## 4. Types of segregation of duties

### 4.1. Segregation by process phase

A process can typically be divided into phases:

1. Request initiation.
2. Need and scope verification.
3. Approval.
4. Execution or provisioning.
5. Outcome verification.
6. Periodic review.
7. Revocation or closure.

Depending on risk level, these phases should be split across independent roles. For example, requesters do not self-approve; provisioners do not unilaterally determine business need; reviewers do not rely solely on confirmation from the recipient.

### 4.2. Segregation by function

Functional segregation splits permissions with distinct purposes, such as:

- User administration and security policy administration.
- Software development and production deployment.
- System operations and independent audit.
- Transaction creation and transaction approval.
- Key management and using keys to perform sensitive operations.

### 4.3. Segregation by authority level

Some actions require multi-level approvals or consensus across multiple roles. For example, altering global admin rights may require both the system owner and authorized information security personnel to approve.

Authority-level segregation must align with impact. Avoid requiring multi-tier approvals for minor operations, as this slows work and breeds rubber-stamp approvals.

### 4.4. Segregation between operations and oversight

Control operators should not be the sole certifiers that the control works. For example, system administrators may configure logging, yet verifying log completeness and tamper-resistance requires an independent oversight role.

## 5. Static SoD and dynamic SoD

### 5.1. Static SoD

Static SoD prevents an identity from simultaneously holding conflicting roles or permissions, regardless of which specific transactions the user executes at a given moment.

For example, one person cannot simultaneously hold "Create Vendor" and "Approve Payment" roles. The IAM system or application must detect the combination before granting access and either reject it or route an exception per procedure.

Static SoD suits enduring conflicts where merely possessing two rights concurrently creates substantial abuse potential.

### 5.2. Dynamic SoD

Dynamic SoD governs combinations of actions performed within the same transaction, session, or time period. One person may hold permissions to execute both duties in separate circumstances, yet cannot execute both within the exact same instance.

For example, one employee creates a refund request while another approves it. In small organizations, a person may be permitted to perform both functions across different transactions, provided the system blocks them from approving a request they created themselves.

Dynamic SoD typically requires enforcement inside business applications because central IAM may not understand per-transaction context.

### 5.3. Comparison

| Criterion | Static SoD | Dynamic SoD |
|---|---|---|
| Control target | Combinations of assigned roles or permissions | Combinations of actions within a transaction/session |
| Check timing | Upon access request or provisioning | Upon action execution |
| Example | Disallow holding both vendor creation and payment approval simultaneously | Disallow a transaction creator from approving their own transaction |
| Enforcement point | IAM, IGA, or role management mechanisms | Business applications, workflows, or transaction systems |
| Limitation | May lack visibility into transaction context | Requires consistent identity data and controls inside each app |

A mature SoD program combines both. Static SoD curbs accumulation of conflicting rights; dynamic SoD governs permission usage in specific contexts.

## 6. Preventive and detective SoD

### 6.1. Preventive controls

Preventive controls stop conflicts from arising or block improper actions before completion. Examples:

- Checking conflict matrices prior to role assignment.
- Workflows requiring approvers independent from requesters.
- Systems rejecting transactions where creator equals approver.
- Granting privileged access only temporarily after approval.
- Blocking admin accounts from editing or deleting security logs.

### 6.2. Detective controls

Detective controls uncover conflicts or improper actions after permissions were granted or transactions occurred. Examples:

- Periodic access reviews.
- Log analysis identifying users who created and approved the same transaction.
- Reports on conflicting role combinations.
- Monitoring emergency privilege usage.
- Independent verification of production changes.

### 6.3. When to combine them?

For very high-impact permissions, prioritize prevention supplemented by detective monitoring. If legacy systems cannot block conflicts preventively, detective controls can serve as temporary compensating measures, provided frequency, reviewers, alert criteria, and finding remediation are defined.

Never treat a detective report as an effective control unless an accountable person reviews and resolves exceptions. Automated reports that go unread do not reduce risk.

## 7. Identifying SoD conflicts in processes

Identifying conflicts requires understanding business workflows and the technical permissions supporting them. Do not start solely from existing role lists, as roles may be poorly designed or fail to mirror real work.

### 7.1. End-to-end process analysis

For each process, document:

- Critical steps and transactions.
- Initiating person or role.
- Reviewer and approver.
- System change implementer.
- Outcome reconciler or reviewer.
- Data, assets, and values at risk.
- Methods to detect and resolve discrepancies.

### 7.2. Identifying sensitive actions

Sensitive actions commonly include creating, editing, deleting, approving, releasing, granting access, altering configurations, managing keys, bulk data access, or disabling controls.

### 7.3. Identifying risky combinations

Assess whether a single individual can:

- Create an entity and self-approve that entity.
- Modify data and self-confirm the output.
- Execute a transaction and alter transaction evidence.
- Grant permissions to themselves or others without oversight.
- Disable controls or alerts prior to executing an action.
- Administer production and alter logs to conceal operations.

### 7.4. Inspecting inherited permissions

Conflicting permissions may stem from direct roles, groups, nested groups, directory inheritance, admin groups, default permissions, or shared accounts. Analyze effective access, not solely directly assigned rights.

### 7.5. Inspecting non-human accounts

Service accounts, automation accounts, API keys, and workload identities can also create conflicts. For instance, a pipeline holding rights to alter code, approve releases, and deploy to production may bypass independent checks even without human intervention at each step. Identify owners, purposes, permissions, authentication secrets, and monitoring mechanisms.

## 8. SoD conflict matrix

An SoD conflict matrix documents permissions or duties that must not be held simultaneously by one identity. The matrix translates governance principles into implementable, testable rules.

### 8.1. Example conflict matrix

| Permission/duty A | Permission/duty B | Combined risk | Reference control |
|---|---|---|---|
| Create vendor | Approve payment | Create fictitious vendor and pay oneself | Independent approval, reconciliation, and transaction alerts |
| Create purchase requisition | Self-approve own requisition | Self-generate demand and authorize spending | Independent approver per threshold |
| Create user account | Approve access for that account | Self-provision or create uncontrolled accounts | Workflow separating requester and approver |
| Administer IAM | Review own permissions | Self-certify privileged rights as appropriate | System owner or independent reviewer |
| Develop source code | Deploy code to production | Push untested code to critical environment | CI/CD with independent approval and release control |
| Administer systems | Delete/modify audit logs | Conceal administrative actions | Ship logs to independent vault, restrict edit rights |
| Create transaction | Approve same transaction | Undetected fraud or error | Dynamic SoD at transaction layer |
| Manage keys | Self-use keys to decrypt sensitive data | Unmonitored data access | Dual approval, HSM, and independent logs |
| Configure controls | Self-test and attest control | Self-evaluating one's own work | Independent testing or peer review |
| Manage backups | Delete backups and approve deletion | Destroy recovery capability | Dual approval, immutable backups, and monitoring |

This matrix is an example. Organizations must define conflicts based on actual processes, impact, real permissions, and detection capabilities. Never copy templates verbatim without checking actual permission names and system mechanics.

### 8.2. Conflict severity levels

Conflicts may be tiered as:

- **Critical:** combinations capable of creating or concealing major impact to finances, sensitive data, critical systems, or security controls.
- **High:** combinations capable of significant impact yet constrained by some independent controls.
- **Medium:** conflict exists, though scope, abuse feasibility, or impact is bounded.
- **Low:** conflict with limited impact and adequate controls.

Severity definitions must be organizationally approved and consistently applied. Severity must not hinge solely on role names; weigh data scope, execution rights, transaction values, concealment ability, and compensating controls.

### 8.3. Multi-permission conflict rules

Some risks emerge only when three or more permissions combine. For instance, someone might not create and approve transactions concurrently, yet holding rights to create transactions, alter beneficiaries, and delete logs still creates aggregate risk. Matrices must support complex multi-way rules where processes demand.

## 9. Designing roles with SoD principles

Roles should align with job functions and responsibilities under least privilege. If one role bundles too many permissions, user-level segregation becomes ineffective.

### 9.1. Job analysis before role creation

Identify duties, data, applications, actions, and authorities for each job group. Separate execution, approval, and oversight duties.

### 9.2. Building functional roles

Group related permissions into clearly bounded roles. Avoid "super-user" roles created merely for provisioning convenience. For privileged access, separate admin roles by platform or task wherever feasible.

### 9.3. Checking role combinations

Before assigning roles, check combinations against the SoD matrix. If one person needs multiple roles, assess conflicts and evaluate splitting duties or using temporary access.

### 9.4. Separating technical and business roles

Technical administrators may manage system configurations yet should not automatically approve business transactions. Business approvers should not hold technical config rights enabling them to bypass controls.

### 9.5. Controlling inherited roles and nested groups

Verify effective permissions after inheritance applies. Two standalone roles may not conflict, yet a nested group or default role can inject permissions making the combination unacceptable.

## 10. SoD across the identity lifecycle

SoD must operate across Joiner-Mover-Leaver (JML), not solely at initial provisioning.

### 10.1. Joiner - new personnel

When creating new identities, base access on defined job roles. Workflows must verify:

- Are requester and approver independent?
- Do default roles contain conflicting permissions?
- Is privileged access granted separately and time-bound?
- Are accounts or permissions copied inappropriately from template users?

### 10.2. Mover - position changes

When personnel transfer units or shift responsibilities, review and revoke old permissions before or concurrently with provisioning new access. Adding new permissions without removing old ones accumulates conflicting combinations.

For instance, an employee moving from development to operations might retain source write rights alongside production deployment rights. Transfer workflows must evaluate old permissions, new permissions, and resulting combined conflicts.

### 10.3. Leaver - departing personnel

When personnel depart, revoke access, disable accounts, revoke tokens and keys, transfer owned service accounts, and handle emergency access. Delayed revocation leaves ownerless identities holding rights to perform conflicting actions.

### 10.4. Periodic review

Owners must review effective access, conflicting combinations, unused privileges, and active exceptions. Frequency must be risk-based; for example, privileged rights and critical systems require more frequent review than low-sensitivity read access.

## 11. SoD in privileged access management

Privileged rights can alter configurations, create accounts, read sensitive data, disable controls, or affect many systems. Thus, SoD for privileged access requires rigorous design.

### 11.1. Separating admin and standard usage

Administrators should use separate accounts for daily tasks versus privileged tasks. Privileged accounts must be controlled, monitored, and used exclusively for approved assignments.

### 11.2. Separating provisioning from approval

IAM or PAM administrators provision access per approved requests; they should not self-approve their own access. Changes to critical admin roles require independent approval and evidence.

### 11.3. Independent monitoring

Privileged activity logs must stream to a system or vault that monitored administrators cannot unilaterally modify or delete. Reviewers need log-read access without evidence-modification rights.

### 11.4. Just-in-Time and temporary access

Just-in-Time (JIT) grants privileged rights only for required durations after approval conditions are met, revoking automatically at expiry. JIT shrinks exposure time yet still requires SoD checks at grant time and session monitoring during use.

### 11.5. Break-glass and emergency access

Break-glass accounts are used when normal access mechanisms fail or emergencies occur. Protect them, restrict credential holders, record justification, trigger immediate alerts, and mandate independent post-event review. Break-glass users must never self-approve or self-close their own session review records.

## 12. SoD for service accounts and automation

Service accounts, API keys, workload identities, and automated pipelines are non-human yet still execute sensitive actions. If one pipeline can modify code, approve releases, and deploy to production, the process may lack independent verification despite no human running each step.

Principles to apply:

- Every service account has an accountable owner and specific purpose.
- Permissions are constrained to necessary tasks.
- Separate identities used for build, test, approval, and deployment.
- Authentication secrets reside in secret vaults with rotation and revocation.
- Pipeline or permission changes require independent approval.
- Automation logs are protected and linked to versions and initiators.
- Unused accounts are disabled and access revoked.
- Workload access is short-lived or session-scoped when platform-supported.

Avoid sharing one service account across multiple applications if doing so obscures ownership and action attribution. When a shared technical identity is unavoidable, bind each action to a specific job, pipeline, or initiator.

## 13. Enforcing SoD in IAM systems and applications

### 13.1. Identity Governance and Administration (IGA)

IGA solutions can manage access requests, approval workflows, certifications, conflict analytics, and exception reports. SoD rules must be configured from matrices approved by business owners and information security.

### 13.2. Role-Based Access Control (RBAC)

RBAC assigns permissions via roles. SoD can be checked at the role level by defining pairs or sets of roles disallowed simultaneously on one identity.

### 13.3. Attribute-Based Access Control (ABAC)

ABAC determines access via attributes like identity, device, location, time, data classification, and context. ABAC supports conditional usage rules yet requires clear rules so uncontrolled exceptions do not emerge. SoD must still be evaluated at the combined responsibility and transaction level.

### 13.4. Privileged Access Management (PAM)

PAM supports privileged account management, temporary elevation, credential vaulting, session controls, and logging. PAM enforces some SoD controls yet cannot identify all business conflicts alone; integrate it with approval workflows and entitlement matrices.

### 13.5. Application-level controls

Business applications must enforce dynamic SoD where conflicts depend on transaction context. Central IAM prevents conflicting role assignments, yet cannot always tell if someone is approving the exact transaction they created.

### 13.6. Effective permission data sources

To detect conflicts, aggregate permissions across:

- Direct accounts and user groups.
- Nested groups and inherited rights.
- Application roles and local permissions.
- Platform and OS admin rights.
- Temporary and emergency permissions.
- Service accounts and workload identities.
- Access granted through vendors or third parties.

Incomplete or lagging permission data causes SoD analyses to miss conflicts. Document sources, sync timestamps, and coverage limits.

## 14. SoD management process

### Step 1: Define scope

Select processes, systems, data, and identity groups subject to SoD. Prioritize high-value transactions, sensitive data, privileged access, or high-impact workflows.

### Step 2: Map processes and duties

Document steps, actions, executors, approvers, monitors, and evidence. Pinpoint where one person could initiate, execute, and conceal an action.

### Step 3: Identify permissions and roles

Collect actual permissions from IAM, apps, infrastructure, groups, and privileged accounts. Map technical permissions to business duties.

### Step 4: Identify conflicts

Build a matrix of incompatible permission pairs or sets. Specify risk scenarios, impacts, severity, and rationale.

### Step 5: Approve matrix

Process owners, system owners, IAM, and information security review. Legal, compliance, or internal control participate when specialized obligations apply.

### Step 6: Design roles and rules

Split roles, scope permissions, define approval workflows, and add pre-provisioning checks. Implement static SoD in IGA/IAM and dynamic SoD in applications as needed.

### Step 7: Analyze existing access

Run analysis over effective permissions to find existing conflicts. Distinguish actual conflicts, potential conflicts, and false findings caused by incomplete permission data.

### Step 8: Remediate conflicts

Revoke unneeded permissions, split duties, alter roles, or apply approved compensating controls. Never leave exceptions ownerless or open-ended.

### Step 9: Monitor and review

Track new requests, role changes, temporary rights, sensitive transactions, and exceptions. Review periodically to spot privilege creep or workflow shifts.

### Step 10: Improve

Analyze recurring conflicts, audit findings, incidents, and technology changes. Update matrices, roles, workflows, and user guidance.

~~~mermaid
flowchart TD
    A[Define scope and processes] --> B[Map duties]
    B --> C[Collect effective permissions]
    C --> D[Identify conflicting combinations]
    D --> E[Approve SoD matrix]
    E --> F[Design roles and rules]
    F --> G[Analyze existing access]
    G --> H{Conflicts found?}
    H -->|Yes| I[Revoke, split access, or exception]
    H -->|No| J[Allow per workflow]
    I --> K[Monitor and review]
    J --> K
    K --> L[Update matrix and improve]
~~~

## 15. SoD-aware access request and approval workflow

A provisioning process must guarantee accountability and clear audit trails across steps.

| Phase | Primary role | SoD control |
|---|---|---|
| Request | User or line manager | Requester states purpose and scope; never self-approves |
| Need confirmation | Data/service owner | Confirms access fits job duties and sensitivity |
| Conflict check | IAM/IGA or policy engine | Detects conflicting combinations prior to provisioning |
| Risk approval | Authorized approver | Approver independent of requester and provisioner |
| Provisioning | IAM/operations team | Provisions strictly approved scope; logs execution |
| Verification | Owner or independent check | Verifies actual permissions and met conditions |
| Review | Access owner | Confirms ongoing need and no new conflicts |
| Revocation | IAM/operations | Revokes on time, retains evidence, handles inherited rights |

Not every request requires every role at a separate tier. Organizations may consolidate steps for low-risk access, yet sensitive actions must preserve proper independence.

## 16. Handling SoD conflicts and exceptions

Not every conflict can be eradicated completely. Small organizations may lack staff to split every duty; legacy systems may lack rule support; specialized roles may require broad incident-handling access. In such cases, manage exceptions under strict control.

### 16.1. Remediation priority order

1. **Remove unneeded access:** revoke excessive or outdated permissions.
2. **Split duties:** reassign part of the work or permissions to an independent person.
3. **Redesign roles:** separate permissions into distinct roles and test combinations.
4. **Time/context constraints:** use JIT, session-based rights, or dynamic SoD.
5. **Apply compensating controls:** independent monitoring, dual approval, reconciliation, or post-event audit.
6. **Conditional risk acceptance:** only when alternatives are infeasible and authorized approvers consent.

### 16.2. Exception components

| Field | Content |
|---|---|
| Exception ID | Unique identifier |
| Identity and roles | Conflicting user or account |
| Conflicting permissions | Permissions/duties creating the conflict |
| Business justification | Why the combination must remain |
| Risk scenario | Possible action and consequence |
| Compensating controls | Detection/prevention methods and evidence |
| Approver | Authority accepting the risk |
| Monitoring owner | Person responsible for overseeing the exception |
| Duration | Start date, expiration date, and review milestones |
| Closure criteria | Access separated/revoked or replacement control deployed |
| Status | Proposed, approved, monitored, overdue, or closed |

### 16.3. Compensating controls must be effective

A compensating control must:

- Directly target the risk created by the conflict.
- Be executed independently from the monitored action.
- Match the frequency and velocity of transactions.
- Rely on complete, trustworthy data sources.
- Have clear anomaly detection criteria.
- Include handling and escalation workflows.
- Produce review and outcome evidence.

For instance, if one employee both creates and processes transactions due to small team size, an independent manager can review all of that employee's transactions at day-end against source documents and approvals. Random quarterly checks when transactions can cause immediate loss would be insufficiently timely.

### 16.4. Avoid indefinite exceptions

Exceptions require expiration dates and re-evaluation when roles, duties, systems, or risk levels shift. If exceptions repeatedly renew, reassess organizational design and automation to eliminate root causes.

## 17. Access review and certification

Access review or access certification allows owners to confirm existing permissions remain needed, appropriate, and free of unacceptable conflicts.

An SoD review should verify:

- Does the user still perform the corresponding job?
- Do roles and permissions fit duty scope?
- Have position or project changes introduced new conflicts?
- Are there dormant or ownerless accounts?
- Are privileged rights still required?
- Do exceptions retain valid reasons, approvals, and compensating controls?
- Does review evidence reflect genuine decisions?

### 17.1. Risk-based reviews

Administrative privileges, high-value transaction approvals, and sensitive data access require more frequent review. Low-sensitivity read rights may use longer cycles if risk permits.

### 17.2. Reviewers must understand permissions

Never send cryptic permission codes asking managers to click "keep" or "revoke." Describe functions, systems, data, risk levels, and potential conflicts so reviewers make informed decisions.

### 17.3. Tracking post-review actions

Revocation decisions must be executed and verified. A "reviewed" status does not mean permissions were removed. Link decisions to tickets, change logs, and effective permission states.

## 18. Transaction monitoring and detecting SoD violations

Some conflicts surface only in live behavior. Organizations can analyze logs and transaction data to detect:

- The same person creating and approving a transaction.
- The provisioner also being the recipient.
- Privileged accounts acting outside approved windows.
- Change implementers self-approving their own changes.
- Administrators editing or deleting logs covering their own actions.
- Service accounts executing actions beyond assigned duties.
- One individual using multiple accounts to evade SoD rules.

### 18.1. Correlating identities across multiple accounts

An individual may hold standard, admin, contractor, or emergency accounts. Analyzing individual accounts in isolation misses cross-account conflicts. Link identities to all their accounts while protecting credentials and personal data.

### 18.2. Monitoring and alerting

Detection rules must specify action, actor, approver, object, timestamp, and severity. Route alerts to an independent team tasked with investigation. Define procedures for false positives, legitimate cases, and suspicious behavior.

### 18.3. Investigation and handling

When an SoD violation is detected:

1. Preserve relevant logs and evidence.
2. Identify the real identity, accounts, permissions, and transactions.
3. Check approvals, exceptions, and business purpose.
4. Assess impact and potential abuse.
5. Revoke or restrict permissions per procedure if necessary.
6. Escalate to risk owners, information security, or internal investigations.
7. Document root cause, remediation actions, and lessons learned.

Never conclude fraud solely because a user holds conflicting permissions. Conflicts represent a risk condition; investigate behavioral evidence before concluding intent or misconduct.

## 19. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Business process owner | Identify duties, sensitive actions, and conflicts within processes |
| System/data owner | Confirm permissions, access scope, and impact levels |
| Role owner | Maintain role definitions, permissions, and assignment rules |
| IAM/IGA | Operate workflows, check conflicts, provision/revoke access, and report |
| Information security | Establish principles, risk criteria, and monitor security controls |
| Line manager | Confirm business need and review employee permissions |
| Approver | Make independent, authorized, justified decisions |
| Operations team | Execute permission changes per approved requests |
| Risk/compliance management | Track exceptions, risk appetite, and applicable obligations |
| Internal audit | Independently evaluate SoD design and effectiveness |

Do not let IAM teams unilaterally decide all business conflicts if they do not own the processes. IAM supplies technical mechanisms and data; business owners define incompatible duties; InfoSec and risk management help evaluate impact.

## 20. Metrics for tracking SoD effectiveness

Metrics help evaluate coverage, remediation speed, and control quality.

| Metric | Meaning | Interpretation notes |
|---|---|---|
| Active conflicting combinations count | Scale of current permission conflicts | Categorize by severity, system, and owner |
| Critical conflicts with remediation rate | Priority risk treatment coverage | Verify controls are deployed and effective |
| Access requests checked for SoD pre-grant | Preventive check coverage | Reconcile request logs with provisioning outcomes |
| Active and overdue exceptions count | Conditionally accepted risks | Track owners, durations, and evidence |
| Conflict resolution turnaround time | Remediation speed | Analyze by severity and root cause |
| On-time privileged access review rate | Oversight effectiveness for sensitive access | Verify actual revocation outcomes |
| Transaction-level SoD violation count | Real actions bypassing rules | Distinguish process bugs, config errors, and suspicious behavior |
| Review decision execution rate | Post-certification completion rate | Reconcile decisions against effective permissions |
| Ownerless account count | Accountability gaps | Prioritize high-privilege accounts |
| SoD rules with owners and review dates | Matrix governance quality | Stale rules create false alerts or blind spots |

Every metric requires a definition, data source, measurement period, owner, and escalation threshold. Rising conflict counts may stem from broader detection coverage; evaluate alongside severity, age, and remediation effectiveness.

## 21. Records and evidence to retain

An SoD program needs evidence proving rules are designed, deployed, operated, and reviewed.

- SoD policy and segregation principles.
- Process diagrams and sensitive duty lists.
- Conflict matrix, severity definitions, and approvers.
- Role/permission catalogs and duty-to-permission mappings.
- Effective permission analysis results and data sources.
- Access request, approval, provisioning, and revocation records.
- Access review outcomes and decision execution evidence.
- Exception records, compensating controls, and risk acceptance decisions.
- Transaction logs, alerts, and investigation results.
- Testing evidence for SoD rules in IAM and applications.
- Change history for matrices, roles, and workflows.
- Metric reports, audit findings, and remediation actions.

Records must contain source, timestamp, actor, and version. Protect logs from tampering, especially when system administrators themselves are monitored subjects.

## 22. Practical example: Segregation of duties in administrative provisioning

An enterprise operates an order management system and a customer database. Technical support engineers need admin rights to troubleshoot incidents; IAM manages accounts; the application owner holds business accountability; information security monitors privileged access.

### 22.1. Initial risk

In the old process, one admin could create a new account, add it to the admin group, alter configs, and delete local logs. No independent approval existed for admin access. An administrator could both execute actions and impair detection of those actions.

### 22.2. SoD design

| Activity | Accountable role | Control point |
|---|---|---|
| Request access | Support engineer or line manager | State incident, system, scope, and duration |
| Confirm need | Application owner | Confirm required access and environment |
| Risk assessment | InfoSec/IAM per workflow | Check conflicts and access conditions |
| Approval | Independent authorized manager | Neither requester nor provisioner |
| Provisioning | IAM/PAM team | Grant JIT access with exact scope and duration |
| Execution | Support engineer | Use separate privileged account; session recorded |
| Monitoring | SOC or independent monitoring team | Receive logs in a central vault outside admin control |
| Post-event review | Application owner and independent reviewer | Confirm changes, verify revocation, handle anomalies |

### 22.3. Additional controls

- Separate administrative accounts, never used for email or routine tasks.
- Session-scoped permissions auto-expiring after approved durations.
- Dual approval for global permission changes or destructive data actions.
- Session logs stored in an independent system.
- Alerts on privilege elevation, log gaps, or emergency account usage.
- Periodic review of permissions and exceptions.

### 22.4. Outcomes to verify

The organization must verify requesters cannot self-approve; IAM cannot self-provision; JIT permissions auto-revoke; logs store independently; and post-event review decisions are executed. A process diagram alone never proves SoD operates; verify real requests and access sessions.

## 23. Common mistakes

- **Separating by title only:** failing to inspect effective permissions across apps and nested groups.
- **Checking only at initial grant:** missing accumulated privileges when staff transfer roles.
- **Confusing static and dynamic SoD:** checking role combinations in IAM while ignoring per-transaction conflicts.
- **Overly generic matrices:** failing to map rules to real technical permissions and workflows.
- **Overly broad matrices:** flagging meaningless conflicts, causing alert fatigue and approval fatigue.
- **Requester self-approval:** losing checkpoint independence.
- **Admins reviewing their own access:** monitored subjects certifying their own controls.
- **Ignoring service accounts:** pipelines or APIs holding conflicting rights without owners.
- **Treating JIT as sufficient:** temporary access still needs approval, scoping, and monitoring.
- **Open-ended exceptions:** accepting conflicts without a retirement plan.
- **Non-independent compensating controls:** transaction executor also serving as reviewer.
- **Skipping revocation verification:** logging decisions while permissions stay active.
- **Equating conflicts with fraud:** confusing a risk condition with proof of misconduct.
- **Unprotected logs:** individuals holding conflicting access able to alter monitoring evidence.

## 24. Self-check exercise

**Scenario:** An organization operates an internal application deployment pipeline. Developers can edit source code and create release requests. Operations staff can deploy to production. Several developers hold pipeline admin rights to troubleshoot errors. The pipeline runs tests, auto-approves based on rules, and deploys. Pipeline logs are currently stored on the same platform configurable by pipeline admins.

Complete the following tasks:

1. Identify potentially conflicting duties and permissions in the workflow.
2. Distinguish static SoD conflicts from conflicts arising only within a single release.
3. Build a conflict matrix and assess risk levels.
4. Propose how to separate development, approval, pipeline administration, and deployment roles.
5. Specify additional controls for service accounts and pipeline logs.
6. Propose handling when an engineer needs emergency admin access to recover the pipeline.
7. State evidence to collect verifying SoD works after changes.

A sound solution must cover both human and pipeline permissions. Developers should not self-approve and deploy their own changes where independent checks are required. Pipeline admins must not be able to unilaterally alter or delete all pipeline activity evidence. Separate pipeline config, release approval, and deployment permissions; enforce independent approvals, protected branches, JIT privileges, and ship logs to a vault outside pipeline admin control. Emergency access requires appropriate approval where feasible, justification logging, alerts, and independent post-event review. Evidence includes permission configs, workflows, approval histories, release logs, access durations, and review outcomes.

## Conclusion

Segregation in IAM is how organizations divide duties and access permissions so no individual can execute all sensitive steps lacking independent oversight. Effective SoD management requires understanding business processes, mapping effective permissions, building conflict matrices, designing proper roles, and enforcing both static and dynamic controls. SoD must cover human identities, privileged accounts, and service accounts, and persist across the JML lifecycle, access reviews, transaction monitoring, and exception management. When every conflict has an owner, treatment, timeframe, and evidence, organizations curb privilege abuse and bolster accountability in access governance.

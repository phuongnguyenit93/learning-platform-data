# Joiner mover leaver

Joiner mover leaver (JML) is the lifecycle governance process for identities and access rights when a person starts working, changes roles, or leaves an organization. This process ensures every identity is created for the right person, provisioned access aligned with current duties, adjusted when responsibilities shift, and revoked promptly when access is no longer needed.

In the **SECURITY_GOVERNANCE_RISK** module, JML is a core IAM governance control. It connects HR data, identity management, business approvals, provisioning systems, IT operations, and risk management. If personnel events fail to translate into accurate IAM actions, the organization risks creating wrong accounts, retaining excessive access, missing departing accounts, or failing to detect segregation of duties conflicts.

JML is more than a sequence of account provisioning and revocation tickets. An effective program must define authoritative data sources, owners, timelines, role-based entitlements, exception handling, outcome verification, and traceable evidence. It must manage employees, contractors, interns, partners, and other user groups while distinguishing human identities from service accounts and workload identities.

## 1. Objectives of JML

JML ensures access rights evolve in lockstep with employment relationships and business responsibilities. Key objectives include:

- Creating unique and verifiable identities for newcomers.
- Provisioning access based on role, duties, and business need.
- Preventing provisioning prior to appropriate approvals.
- Adjusting access when users change teams, functions, or responsibility levels.
- Revoking access and credentials when users leave the organization.
- Reducing orphaned accounts, excessive permissions, and ownerless privileges.
- Enforcing segregation of duties and privileged account controls.
- Retaining evidence of requests, approvals, execution, and verification.
- Supporting investigations, audits, and access risk governance.
- Maintaining timely provisioning experiences while meeting controls.

JML must balance timeliness with accuracy. Slow provisioning disrupts work; premature or overly broad provisioning creates risk. Delayed revocation after relationship termination leaves an unmonitored access path.

## 2. The three JML events

JML comprises three main event categories:

| Event | Meaning | Examples |
|---|---|---|
| Joiner | A person begins a working relationship or is authorized to access the organization | New employee, contractor starting a project |
| Mover | A person changes role, unit, duties, or scope of responsibility | Employee transferring from sales to finance |
| Leaver | A person ends their relationship or no longer requires access | Employee resigning, contractor completing a contract |

Each event can impact multiple systems. A new hire may need an identity account, email, device, business applications, physical access, and training. A transferee may need new permissions provisioned while old ones are revoked. A departing user may require account deactivation, session revocation, data handover, and asset recovery.

Never treat mover events solely as adding permissions. If old permissions are not revoked, users accumulate privileges across positions that exceed current job needs.

## 3. JML within the identity lifecycle

JML is part of identity lifecycle management. The broader lifecycle may include identity creation, verification, activation, authentication, authorization, review, suspension, recovery, archiving, and deletion per policy.

Overview lifecycle:

~~~mermaid
flowchart TD
    A[HR or contract event] --> B[Ingest and verify data]
    B --> C{Event type}
    C -->|Joiner| D[Create identity and initial access]
    C -->|Mover| E[Evaluate old and new access]
    C -->|Leaver| F[Revoke access and handle assets]
    D --> G[Check and confirm]
    E --> G
    F --> H[Verify no remaining access]
    G --> I[Monitor and review periodically]
    H --> J[Retain evidence and close record]
    I --> K[Re-evaluate upon changes]
~~~

Each state requires transition criteria. For example, accounts are activated only after identity verification and required approvals are complete. A leaver record is closed only after in-scope permissions are handled or remaining exceptions have owners and approvals.

## 4. Authoritative data sources and trigger events

The JML process requires a trusted data source to establish who holds a relationship with the organization, which role is active, and when changes take effect.

Common sources:

- Human Resource Information System (HRIS).
- Contractor or partner management systems.
- Contract and procurement management systems.
- Project management systems.
- Hiring, transfer, or termination authorizations.
- Requests from authorized managers.
- Identity and Access Management / Governance systems (IAM/IGA).

The organization must designate an authoritative source for each attribute. HRIS may be the source of truth for employee ID and employment status; contractor management may be the source of truth for contract end dates. Do not rely on scattered emails or chat messages as the sole source for high-impact changes if workflows require approved events.

A trigger event should include the person identifier, event type, effective date, manager, department, new role or end date, and decision reference. Validate completeness before provisioning or revoking access.

## 5. HR data quality

Inaccurate source data can result in wrong provisioning or missed revocations. JML must treat data quality as part of control execution.

Important attributes:

- Unique identifier.
- Full name and identity verification details.
- Relationship type: employee, contractor, intern, or partner.
- Organizational unit, position, and manager.
- Start date and end date.
- Employment status.
- Location or employing legal entity where relevant.
- Approved roles and permission groups.
- Associated vendor or contract for external personnel.

Define how to handle missing data, duplicate IDs, effective date changes, or late-entered events. If source data is unreliable, systems must not automatically provision sensitive access without a verification step.

## 6. Distinguishing identity, account, and access

Key concepts must be kept distinct:

- **Identity:** representation of a unique subject in the organization or system.
- **Account:** technical mechanism for a subject to interact with a system.
- **Credential:** factor used to prove identity, such as a password, key, or certificate.
- **Entitlement:** granted access right or capability to perform actions.
- **Role:** collection of permissions or responsibilities defined by function.
- **Session:** authenticated access state over a period of time.

One person may have one primary identity yet multiple accounts across different systems. Disabling an email account does not imply every application account, token, VPN, or physical access right has been revoked.

JML must map an identity to all in-scope accounts and entitlements rather than tracking only a central login account.

## 7. Joiner: onboarding newcomers

Joiner begins when an individual is hired, signs a contract, or is approved to participate in an activity requiring access.

Typical steps:

1. Receive event from the authoritative data source.
2. Verify identity and relationship type.
3. Confirm start date, manager, and organizational unit.
4. Determine baseline roles and permissions.
5. Check approvals for sensitive access.
6. Create identity and accounts per procedure.
7. Issue devices, credentials, and access means.
8. Activate access on the effective date.
9. Verify outcomes and send confirmation.
10. Retain records and enroll user in review schedules.

Distinguish preparing accounts prior to the start date from activating access rights. An organization may prepare devices and profiles in advance, yet access must only activate when employment, contract, and approval conditions are met.

## 8. Verifying newcomer identities

Before creating an identity capable of accessing assets, the organization must verify the requested person is genuinely a valid subject.

Verification methods depend on relationship type and risk level, potentially including:

- Cross-checking approved hiring records or contracts.
- Confirmation from HR or contractor management units.
- Identity verification per approved procedures.
- Confirming receiving manager and unit.
- Checking contact details via trusted channels.
- Matching against existing records to avoid creating duplicates.

Do not transmit initial credentials over unprotected channels. Use secure credential setup workflows requiring initial secret changes or enrolling authentication factors per policy.

## 9. Initial role-based provisioning

Initial access should derive from role and job need rather than copying another person's permission list merely because they hold a similar title.

A role profile should define:

- Role name and purpose.
- Organizational unit and applicability scope.
- Permitted permission groups.
- Associated systems or data.
- Prerequisites and training.
- Approvers.
- Prohibited or conflicting permissions.
- Review date and role owner.

Common permissions can follow role-based access control (RBAC). Contextual conditions like location, device, or sensitivity can incorporate attribute-based access control (ABAC). Regardless of model, permissions must be justified by business need and have an owner.

## 10. Mover: changing roles or responsibilities

Mover occurs when a person changes unit, title, project, location, responsibility tier, or work scope. Changes may render existing access inappropriate and create new needs.

Questions to answer:

- What is the effective date of the change?
- When does the old role end?
- When does the new role begin?
- Which permissions should be kept, added, replaced, or revoked?
- Are there new segregation of duties conflicts?
- Has the new manager approved?
- How should data or assets be handed over?
- Are there privileged or third-party permissions requiring re-evaluation?

Mover must handle both provisioning new access and revoking old access. Simply adding permissions for the new position creates entitlement accumulation.

## 11. Mover workflow and removing old access

A mover workflow may include:

1. Receive change event from HRIS or approved source.
2. Confirm effective date and new manager.
3. Extract user's current permissions.
4. Compare current permissions against the new role.
5. Determine permissions to retain, add, and revoke.
6. Check segregation of duties and permission conflicts.
7. Gather required approvals.
8. Execute changes according to the effective schedule.
9. Verify new permissions and removal of old permissions.
10. Update records, owners, and review schedules.

A "remove before add" principle can be applied to sensitive access to minimize windows where users simultaneously hold privileges of two roles. However, exact sequencing must avoid disrupting critical duties and requires approval for overlap windows if strictly necessary.

## 12. Leaver: ending relationships

Leaver occurs when an employee resigns, a contractor expires, a partner ends access, or a person is no longer permitted to use organizational assets.

Leaver must be triggered from an authoritative source with a clear effective date. Distinguish among:

- Scheduled resignations.
- Contractor contract terminations.
- Offboarding from a project.
- Immediate terminations or emergency access cutoffs.
- Suspensions or extended leaves per policy.
- End of partner access.

Organizations must determine deactivation timing aligned with HR decisions, legal obligations, and risk level. For urgent cases, access may need immediate revocation through coordinated HR, manager, IAM, and InfoSec workflows.

## 13. Leaver workflow and access revocation

A leaver workflow typically includes:

1. Receive and verify termination event.
2. Determine effective date/time and system scope.
3. Identify accounts, entitlements, devices, and assets.
4. Approve revocation plan by event type.
5. Disable accounts or block authentication at the exact time.
6. Revoke sessions, tokens, keys, certificates, and remote access.
7. Revoke access across apps, cloud, VPN, and third-party systems.
8. Revoke physical access.
9. Transfer data, records, and tasks per policy.
10. Revoke or adjust access of related subcontractors.
11. Verify no active permissions remain in scope.
12. Retain evidence and close the record.

Accounts may need retention in a locked state to meet archival or investigative needs. Retaining an account does not mean preserving sign-in ability. Distinguish retaining records, retaining data, and maintaining active access.

## 14. Revoking sessions and credentials

Disabling an account does not always terminate all active sessions. Systems may maintain access tokens, refresh tokens, API keys, session cookies, or authenticated connections.

During leaver or emergency events, address:

- Disabling accounts in directories and IAM.
- Revoking refresh tokens and sessions.
- Terminating VPN, VDI, and remote access sessions.
- Revoking API keys, personal access tokens, and SSH keys.
- Revoking user-bound certificates or credentials.
- Rotating shared secrets the departing user may know.
- Revoking access in non-SSO applications.
- Verifying integrations and local accounts.

Understand technical limitations of each system. If tokens cannot be revoked instantaneously, identify expiration windows, supplementary blocking measures, and interim risks.

## 15. Handling accounts across multiple systems

An organization may run dozens or hundreds of applications, including legacy systems not integrated with central IAM. Therefore, maintain an account-and-permission map per identity.

System categories to cover:

- Directories and SSO.
- Email, collaboration, and file sharing.
- Business applications.
- Cloud consoles and subscriptions.
- VPN, VDI, and remote support.
- Databases and administrative tools.
- Repositories, CI/CD, and artifact registries.
- Monitoring and security systems.
- Departmental SaaS tools.
- Local accounts and network devices.
- Physical access systems.
- Vendor portals and services.

Identify which systems support automated provisioning, which require tickets, and which need manual confirmation. For unintegrated systems, maintain an owner list, reconciliation cadence, and revocation evidence.

## 16. Role-based access management and least privilege

Least privilege requires each identity to hold only permissions needed to execute approved duties. JML must enforce this across all three events.

Measures include:

- Using an owned role catalog.
- Granting access by task and scope.
- Separating standard rights from administrative rights.
- Limiting temporary access and setting expiration dates.
- Prohibiting copying full permissions from peers.
- Reviewing access after role changes.
- Removing unneeded entitlements.
- Periodically reconciling actual permissions against role definitions.
- Requiring separate approvals for sensitive privileges.

Default role permissions must be reviewed periodically. If a role is defined too broadly, JML automation can propagate inappropriate access at scale.

## 17. Segregation of duties and permission conflicts

Segregation of duties (SoD) prevents one person from holding combined privileges that facilitate errors or fraud without independent verification.

Examples:

- Vendor creator cannot simultaneously self-approve payments.
- Developer cannot self-approve and deploy production changes in all cases.
- Access requester cannot self-approve privileged access.
- Log administrator must not unilaterally delete evidence of their own actions.

In JML, SoD checks must occur during initial provisioning and when mover events alter permission combinations. Conflict matrices can detect incompatible privileges.

If an SoD exception is permitted, record the reason, compensating controls, independent approver, duration, and monitoring method. Do not assume holding two roles is always wrong; evaluate against rules and business context.

## 18. Privileged accounts and administrative access

Privileged accounts can modify configurations, data, permissions, or system operations. Therefore, JML for privileged access requires tighter controls.

Requirements should include:

- Separate approvals per system and task.
- Administrative accounts separated from daily-use accounts.
- MFA and appropriate access controls.
- Management via PAM where capable.
- Just-in-time provisioning and time limits.
- Logging sessions and administrative activities.
- Access review upon mover events.
- Immediate revocation upon leaver events or duty changes.
- Controls over emergency and break-glass accounts.
- Verifying remaining access after each event.

Do not leave administrative rights standing indefinitely merely because a user might need them later. Permissions must tie to specific tasks, approvers, and timeframes.

## 19. External personnel and non-employee identities

Contractors, consultants, interns, partner staff, and vendors may need access to organizational assets. JML must cover these relationships even when their records reside outside HRIS.

Define:

- Internal sponsor unit.
- Vendor or employing legal entity.
- Access purpose and scope.
- Contract start and end dates.
- Permitted systems and data.
- Training and security agreement requirements.
- Renewal and recertification processes.
- Person accountable for revocation at contract end.

Contractor accounts should have expiration dates and automated pre-expiration alerts. Extensions must rely on confirmed continued need rather than auto-extending simply because accounts are active.

## 20. Non-human accounts and workload identities

Service accounts, service principals, bots, API clients, workload identities, and integration accounts are not tied directly to an employee yet still hold access rights.

These identities require dedicated governance:

- Accountable business and technical owners.
- Clear usage purpose and permission scope.
- Appropriate credentials or authentication mechanisms.
- No substituting shared human accounts.
- Review dates and expiration conditions.
- Owner transfer procedures.
- Revocation when applications or integrations are retired.
- Secret and certificate rotation.
- Activity monitoring and anomaly detection.

When an employee leaves, service accounts they own must transition to a new owner or be revoked if unneeded. Do not automatically delete service accounts simply because the owner departed if they support active systems; assess impact and reassign ownership first.

## 21. Physical access and assets

JML does not involve only digital accounts. Personnel may be issued access badges, keys, devices, hardware tokens, and storage media.

Coordinate across:

- Access badges and zone permissions.
- Keys, door codes, and visitor access.
- Laptops, phones, and specialized devices.
- Hardware MFA tokens and smart cards.
- Storage media and paper documents.
- Loaner assets or vendor equipment.
- Server room or restricted area permissions.

On mover events, physical access must update by location and duties. On leaver events, assets must be recovered or exceptions logged; lost devices must trigger appropriate data protection procedures.

## 22. JML process automation

IAM/IGA platforms can automate identity creation, group assignment, provisioning, revocation, and notifications. Automation reduces manual tasks but depends on data quality, role design, and workflow controls.

An automated flow typically comprises:

1. Ingesting events from HRIS or trusted sources.
2. Validating schema, identifiers, and effective dates.
3. Creating or updating the identity record.
4. Computing entitlements via roles and attributes.
5. Checking SoD and policies.
6. Requesting approvals when access exceeds automated scope.
7. Sending provisioning/deprovisioning commands.
8. Collecting responses from target systems.
9. Reconciling expected state against actual state.
10. Logging and generating tickets upon failure.

Do not treat an API HTTP success response as proof that access was provisioned or revoked accurately. Verify target system state or obtain equivalent confirmation.

## 23. Integration error handling and manual processing

Not every system supports automated provisioning. Integrations can fail, data can arrive late, or applications can become unresponsive.

Establish:

- Event queues and safe retry mechanisms.
- Duplicate event detection.
- Idempotency to avoid creating multiple accounts.
- Alerts when provisioning/deprovisioning fails.
- Inventory of systems requiring manual action.
- Accountable owners and resolution SLAs.
- Periodic reconciliation between HR sources and target systems.
- Escalation procedures when outcomes cannot be verified.

For leavers, revocation failures must be prioritized and escalated by risk level. Never allow tickets to auto-close simply because a command was dispatched without target-system confirmation.

## 24. Processing timelines and SLAs

JML requires timelines for each step to ensure access changes occur on time. SLAs should be based on risk level, event type, and system capability.

Milestones to define:

- Time from source event generation to IAM ingestion.
- Verification and approval turnaround time.
- Identity creation turnaround time.
- Provisioning time relative to effective date.
- Mover access update completion time.
- Leaver deactivation time.
- Session and credential revocation time.
- Verification and record closure time.

Example timeline categories:

| Event | Control target | Notes |
|---|---|---|
| Standard Joiner | Complete before or at approved start time | Do not activate early before conditions are met |
| Mover | Update access per effective date | Synchronize adding new and revoking old access |
| Scheduled Leaver | Revoke at defined termination time | Must cover non-SSO systems |
| Urgent Leaver | Revoke immediately per approved playbook | Coordinate HR, manager, IAM, and InfoSec |
| Expiring contractor | Revoke on contract end date | Include alerts and renewal checks |

Specific timelines must be organizationally approved. Distinguish target processing times from event effective timestamps.

## 25. Handling emergency events

Some cases require revoking access ahead of normal schedules, such as suspected account compromise, immediate termination, or vendor breach of access terms.

Emergency procedures must:

- Identify who is authorized to trigger.
- Verify identity and related scope.
- Block authentication or isolate accounts per playbook.
- Revoke at-risk sessions and credentials.
- Assess linked accounts and shared privileges.
- Preserve logs and evidence.
- Coordinate with incident response when intrusion is suspected.
- Notify system owners.
- Check physical access and assets.
- Perform post-event review and retain decisions.

In emergencies, action may precede full administrative formalities. However, justification, approvers or authorization mechanisms, and post-event reviews must be thoroughly recorded.

## 26. JML exception management

Exceptions may arise when users need out-of-role access, HR events lag, target systems lack automated revocation, or transitional access is requested.

An exception requires:

- Relevant user and identity.
- Specific system and permissions.
- Business justification.
- Risk and impact.
- Compensating controls.
- Manager and approver.
- Start date and expiration date.
- Monitoring method and evidence.
- Revocation or re-review conditions.

Do not use exceptions routinely as a substitute for standard workflows. If an exception type repeats, revisit the role model, integrations, or source processes.

## 27. Access reviews and orphaned account detection

JML is an event-driven control, yet periodic reviews are necessary to catch missed events.

An orphaned account is an account no longer tied to a valid owner or confirmed business need. Indicators include:

- No matching employee ID or active contract.
- Manager does not confirm ownership.
- Account belongs to a departed individual.
- Account has not signed in for a long time yet still holds permissions.
- Account whose owner has departed.
- Local accounts missing from the IAM inventory.

Reviews should cross-check HRIS, contractor lists, directories, applications, and privileged accounts. Do not delete accounts based solely on inactivity; verify account type, owner, and operational impact before taking action.

## 28. Evidence and audit trail

JML must produce evidence proving events were handled accurately, for the right person, and at the right time.

Records should include:

- Source event and reference ID.
- Identity and relationship type.
- Effective date/time and time zone.
- Old and new roles on mover events.
- Requested, approved, and actual permissions.
- Approvers and authority.
- Provisioning/deprovisioning timestamps.
- Target system execution results.
- Session and credential revocation evidence.
- Handed-over or recovered assets.
- Exceptions, reasons, and durations.
- Verifier and closure timestamp.

Audit trails must be protected against unauthorized alteration. Personnel executing provisioning/revocation should not be able to unilaterally erase traces of their actions without independent controls.

## 29. Measuring JML effectiveness

Metrics reveal slow workflows, inaccurate data, and lingering accounts.

| Metric | Meaning |
|---|---|
| Joiner provisioning on-time rate | Percentage of access provisioned by effective date |
| Mover completion time | Time to complete access adjustments |
| Leaver deprovisioning time | Time from effective event to revocation |
| Orphan account count | Number of accounts lacking valid owners |
| Failed provisioning rate | Percentage of failed provisioning attempts |
| Failed deprovisioning rate | Percentage of failed revocation attempts |
| Stale entitlement count | Number of permissions lacking confirmed need |
| Privileged access review coverage | Percentage of privileged access reviewed |
| Contractor account expiry compliance | Percentage of contractor accounts processed by expiration date |
| SoD conflict count | Number of unresolved permission conflicts |
| Manual process backlog | Number of JML requests awaiting manual handling |
| Evidence completeness | Percentage of records with complete approvals, outcomes, and verification |

Each metric requires a definition, formula, data source, owner, frequency, and action threshold. Avoid reporting only averages; inspect severe outliers and breakdowns by system, user type, or privilege level.

## 30. Roles and responsibilities

JML requires coordination among HR, business managers, IAM, system owners, and information security.

| Role | Responsibilities |
|---|---|
| HR/HRIS owner | Maintain authoritative personnel events and data |
| Contractor/vendor manager | Manage relationships and effective dates of external personnel |
| Line manager | Confirm business need, roles, and job permissions |
| Identity governance/IAM | Manage identity lifecycle, workflows, and provisioning |
| Application owner | Define roles, permissions, and verify within systems |
| System/IT operations | Execute or support account changes |
| Security team | Define requirements, oversee sensitive access, and handle incidents |
| Physical security | Manage badges, zones, and physical assets |
| Data owner | Define data access and handle handovers |
| Risk/compliance | Track exceptions, obligations, and residual risks |
| Internal audit | Independently evaluate process design and effectiveness |

Clearly assign ultimate accountability for events, approval of access, execution, and verification. A RACI matrix can clarify roles across HR, IAM, and application owners.

## 31. Role governance and permission catalogs

JML automates well when the organization maintains a governed role catalog. If roles are ambiguous or contain excessive permissions, automated workflows amplify errors.

A role record should contain:

~~~yaml
role_id: ROLE-FIN-ANALYST
role_name: Financial Analyst
business_owner: finance_manager
systems:
  - finance_reporting
entitlements:
  - report_read
  - budget_view
approval:
  manager: required
  data_owner: required
sod_conflicts:
  - payment_release
review_frequency: quarterly
expiry_policy: employment_or_role_end
~~~

This is an illustrative example, not a mandatory schema. Organizations must standardize allowed values, identifiers, owners, and role-change procedures.

Role catalogs must be reviewed when business processes, applications, or control requirements change. Unused permissions should be retired following impact assessment.

## 32. End-to-end JML process

An end-to-end process can be implemented as follows:

1. Generate event from authoritative data source.
2. Validate authenticity and effective date.
3. Identify identity, relationship type, and manager.
4. Determine relevant roles, systems, and permissions.
5. Check policies, least privilege, and SoD.
6. Gather approvals by access tier.
7. Execute provisioning, modification, or deprovisioning.
8. Verify actual state in target systems.
9. Handle errors, exceptions, and manual cases.
10. Retain audit trails and evidence.
11. Close event and update inventories.
12. Enroll user in review schedules or verify full revocation.

~~~mermaid
flowchart TD
    A[HR or contract source emits event] --> B[Validate data and effective date]
    B --> C[Classify Joiner, Mover, Leaver]
    C --> D[Identify identity, role, and systems]
    D --> E[Check least privilege and SoD]
    E --> F[Approve per authority]
    F --> G[Provision, modify, or revoke]
    G --> H[Reconcile target system state]
    H --> I{Matches request?}
    I -->|No| J[Create exception or handle error and escalation]
    J --> G
    I -->|Yes| K[Retain evidence and close event]
    K --> L[Periodic review]
~~~

The process needs dedicated handling for emergency events, unintegrated systems, and privileged accounts.

## 33. Practical example: New hire joining finance

A new employee is hired as a financial analyst. They need email, collaboration tools, the reporting system, and read access to budget data.

**Source event:** HRIS records employee ID, start date, unit, position, and manager.

**Verification:** HR confirms hiring record and effective date. IAM verifies the identity does not already exist to avoid duplicates.

**Role:** The line manager selects the pre-defined role. The data owner approves budget data read access if required by policy.

**Controls:** The system checks SoD to ensure the role does not simultaneously hold transaction creation and payment approval rights.

**Provisioning:** Accounts are prepared beforehand but activated only on the start date. MFA is enrolled per procedure.

**Verification:** IAM receives provisioning status from applications. The application owner checks actual access and the record is saved.

If a special permission falls outside the standard role, it requires a separate request, approval, duration, and review schedule.

## 34. Practical example: Employee transferring from sales to finance

An employee transfers from sales to finance. Previously they accessed the CRM, customer data, and campaign tools; the new role requires financial reporting systems.

**Event intake:** HRIS records the new role and effective date. IAM extracts current entitlements.

**Assessment:** The new manager confirms required permissions; the old manager confirms sales access is no longer needed. Data owners evaluate customer data and financial data access.

**SoD check:** The system detects an existing permission that could conflict with new duties. That permission is queued for revocation prior to granting sensitive new access.

**Execution:** IAM revokes campaign permissions and unneeded access, then provisions reporting access per approval.

**Verification:** Application owners inspect both new and old permissions. Records capture effective date, approvers, and outcomes.

This example demonstrates that movers must address the entire entitlement set, not merely add permission groups for the new position.

## 35. Practical example: Contractor ending a contract

An infrastructure support contractor concludes their contract on a specified date. They hold an SSO account, VPN access, cloud console permissions, and an SSH key used during support.

**Trigger:** Contract management emits an end event; the internal sponsor confirms the effective date.

**Scope:** IAM compiles the contractor's accounts, permission groups, tokens, SSH keys, sessions, and connections.

**Revocation:** At the effective time, the account is disabled; remote sessions are terminated; keys and tokens are revoked; cloud permissions are audited.

**Handover:** Documentation, tickets, and open tasks are transferred to a successor. Service accounts managed by the contractor are reassigned to new owners or re-evaluated rather than deleted automatically.

**Verification:** Cloud and system owners confirm no contractor permissions remain; records store evidence and any exceptions.

If the contractor fails to return credentials or shows signs of anomalous access, trigger appropriate incident procedures.

## 36. Common mistakes

- Handling only email accounts while overlooking non-SSO apps and systems.
- Using email or chat messages as the sole source for personnel events.
- Provisioning before the effective date without approval.
- Copying another person's permissions instead of using managed roles.
- Adding permissions on mover events without revoking old access.
- Skipping SoD checks during role changes.
- Disabling accounts while leaving tokens or sessions active.
- Neglecting contractor accounts and expiration dates.
- Deleting service accounts when an owner leaves without transferring ownership.
- Lacking mechanisms to handle unintegrated systems.
- Closing tickets upon command dispatch without verifying target state.
- Failing to revoke physical access or devices.
- Accepting exceptions without expiration dates.
- Skipping periodic reconciliations to find orphaned accounts.
- Failing to retain evidence of approvers and execution timestamps.

## 37. JML self-review checklist

| Question | Required evidence or action |
|---|---|
| Are event sources identified and trusted? | HRIS, contract systems, and source owners |
| Are identities unique and verified? | Identity records and matching results |
| Are effective dates clear? | Event timestamps and approved decisions |
| Are joiners provisioned via standard roles? | Role catalog and entitlement mappings |
| Do sensitive permissions have appropriate approvals? | Approval records and authority |
| Do movers evaluate both old and new access? | Entitlement comparisons and revocation records |
| Is SoD checked? | Conflict matrices and check results |
| Do leavers revoke all accounts and sessions? | Deprovisioning logs, token/session revocation |
| Are non-SSO system permissions addressed? | Application inventory and owner confirmation |
| Do contractor accounts have expiration dates? | Contract end dates and expiry controls |
| Do service accounts have clear owners and purposes? | Non-human identity register |
| Are physical access and assets recovered? | Badge, device, and asset return records |
| Are provisioning/deprovisioning failures handled? | Queues, tickets, and escalation evidence |
| Do exceptions have owners and expiration dates? | Risk acceptances and review dates |
| Are orphaned accounts and excessive privileges reviewed? | Reconciliations and access reviews |
| Do records contain complete evidence? | Request, approval, execution, verification, and timestamps |

## 38. Learning outcomes self-check

Upon completing this lesson, learners should be able to:

1. Explain the role of JML in IAM governance.
2. Distinguish joiner, mover, and leaver along with trigger events.
3. Identify authoritative data sources and HR data quality requirements.
4. Distinguish identity, account, credential, entitlement, role, and session.
5. Design initial role-based provisioning workflows following least privilege.
6. Evaluate old permissions, new permissions, and SoD conflicts during mover events.
7. Establish access, session, and credential revocation workflows for leaver events.
8. Manage external personnel, privileged accounts, and non-human identities.
9. Configure automation, error handling, SLAs, and JML evidence.
10. Detect orphaned accounts, excessive permissions, and overdue exceptions.
11. Assign responsibilities and use metrics to assess process effectiveness.

JML is the lifecycle control ensuring access always ties to a valid identity and current business need. When personnel events are verified, provisioning and revocation are controlled, target systems are reconciled, and full evidence is retained, organizations reduce orphaned accounts, excessive privileges, and post-relationship access exposure.

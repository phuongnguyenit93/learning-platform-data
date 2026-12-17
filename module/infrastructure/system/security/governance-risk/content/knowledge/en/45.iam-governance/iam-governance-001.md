# Identity governance

Digital identities are the foundation for determining who or what component is accessing an organization's systems, data, and services. Each employee, contractor, customer, administrator, application, server, or workload may have one or more identities and credentials. If an organization does not uniformly manage the creation, provisioning, modification, review, and revocation of these identities, access rights can persist longer than needed, exceed job duties, or lack an accountable owner.

Identity governance is the governance activity that ensures identities and access rights are granted to the right person, for the right purpose, with the right scope, for the right duration, and can be verified with evidence. This activity connects policies, business roles, HR processes, identity management systems, resource owners, information security, and audit. The goal is to reduce the risk of unauthorized access, privilege abuse, segregation of duties conflicts, and unnecessary lingering accounts, while enabling legitimate users to access services in a timely manner.

This lesson presents the scope and principles of identity governance; the responsibility model; the identity lifecycle; authentication and authorization management; access reviews; privileged accounts and non-human identities; segregation of duties; exceptions; and governance evidence and metrics. The content focuses on how an organization establishes governance and oversight mechanisms, rather than diving into the configuration of a specific IAM product.

## 1. What is identity governance?

Identity governance is the set of policies, roles, processes, criteria, and oversight mechanisms used to manage identities and access rights throughout their entire lifecycle. It answers the following questions:

- Who or what component does this identity represent?
- Who verifies the identity and approves account creation?
- Which resources does the person or service need to access to perform their duties?
- Who has the authority to grant, modify, and revoke access?
- When and by whom are access rights reviewed again?
- How are excessive permissions, unused accounts, or anomalous behaviors detected?
- What evidence demonstrates that access decisions and review activities have been performed?

Identity governance has a broader scope than operating an Identity and Access Management (IAM) system. IAM typically encompasses the technologies and processes for authentication, authorization, account management, and access sessions. Identity governance defines why, who is authorized to decide, what criteria apply, and how the organization proves those decisions are appropriate.

A sound governance program must cover both human identities and non-human identities. Employee accounts, contractor accounts, administrator accounts, service accounts, cloud workloads, API keys, and machine certificates can all create access paths that require management.

## 2. Governance objectives and scope

### 2.1. Objectives

**Right identity:** Every account must be tied to an identifiable individual, organization, or technical component with an accountable owner.

**Right access:** Access rights must be tied to approved duties, processing purposes, and business needs.

**Right time:** Access is granted when needed, modified when roles change, and revoked promptly when the relationship or need ends.

**Right level:** Users receive only the minimum permissions necessary. Sensitive and privileged permissions must have additional controls.

**Accountability:** Access grants, modifications, reviews, and exception decisions must have an approver and supporting evidence.

**Detectability:** The organization must monitor for orphaned accounts, anomalous permissions, risky sign-ins, and signs of abuse.

**Recoverability and response:** The organization has procedures to lock accounts, revoke credentials, handle compromised accounts, and provide controlled emergency access.

### 2.2. Identity scope

| Identity type | Examples | Governance concerns |
|---|---|---|
| Employees | Full-time employees, temporary staff | Employment relationship, position, department, duty changes, and termination |
| Contractors and partners | Consultants, vendor technicians | Internal sponsor, contract, duration, and access scope |
| Customers and external users | Portal users, enterprise customers | Registration, verification, terms consent, account recovery, and anti-takeover |
| Privileged accounts | OS, database, and cloud tenant administrators | Separate approval, session control, recording/logging, and frequent review |
| Service accounts | Application accounts calling APIs, batch job accounts | Technical owner, purpose, least privilege, secrets, and rotation |
| Workload identities | Pods, functions, VMs, cloud workloads | Per-workload identity, environment binding, short-lived permissions, and avoiding static secrets |
| Device identities | Workstations, network devices, IoT devices | Enrollment, certificates, compliance posture, and revocation when lost or decommissioned |

An organization must clearly define the systems and identity groups within scope, including legacy systems or applications deployed independently by business units. An identity must not be excluded from the program merely because it resides outside the central IAM platform.

## 3. Principles of identity and access governance

1. **Accountable identity:** Every personal account must be linked to a verified individual; technical accounts must have an accountable owner.
2. **Least privilege:** Grant only the permissions needed for specific duties, data, and duration.
3. **Default deny:** Without granted permission, access is denied; granting access must be justified and approved.
4. **Segregation of duties:** Do not allow a single individual to perform all sensitive steps without appropriate independent checks.
5. **Separation of standard and privileged accounts:** Administrative activities require separate identities and workflows, limiting the use of admin accounts for day-to-day work.
6. **Time-bound access:** Temporary or project-based access must have an expiration date or revocation condition.
7. **Risk-based review:** Accounts and permissions with high impact must be reviewed more frequently.
8. **Traceable evidence:** Every decision must indicate the requester, approver, resource, permissions, timestamp, and reason.
9. **Separation of administrative duties:** Requesters, approvers, provisioners, and reviewers should be assigned appropriately according to sensitivity.
10. **Credential protection:** Passwords, keys, tokens, certificates, and authentication factors must be protected according to risk level.

Principles must be translated into verifiable policies and criteria. For example, "access must be appropriate" is too generic; a more useful criterion is "access to payroll data is granted only via approved roles, confirmed by the data owner, and reviewed on a defined schedule."

## 4. Governance model and responsibilities

Identity governance requires cross-functional participation. No single technical team can independently determine all business permissions, risk appetite, and compliance obligations.

| Role | Key responsibilities |
|---|---|
| Executive leadership / governance body | Approve policies, risk appetite, principles, and resources |
| Business owner | Define duties, roles, and access needs supporting operations |
| Data or application owner | Define permitted access on resources, approve sensitive access, and conduct periodic reviews |
| Line manager | Confirm working relationship, position, duties, and personnel changes |
| Human Resources (HR) | Provide hiring, transfer, termination, and employment status change events |
| IAM / IT team | Operate identity platforms, provision/revoke accounts, and implement technical policies |
| Information security | Define security requirements, privileged controls, monitoring, and risk advisory |
| Legal / privacy / compliance | Identify obligations, data protection requirements, and evidence retention |
| Internal audit | Independently evaluate the design and effectiveness of IAM controls |

### 4.1. Identity owners and entitlement owners

The identity owner is responsible for the validity and status of the identity. For employees, HR records are typically the authoritative source confirming the employment relationship. For service accounts, the owner must be an individual or team accountable for the application using that account.

The entitlement or resource owner is responsible for determining which permissions are allowed and the conditions for granting them. For example, the head of finance may confirm an employee needs to view payment reports; the finance system owner determines the corresponding technical role and data boundaries.

Both responsibilities may sit within the same unit, but they should be recorded separately. A people manager does not necessarily understand the full risks of database administration privileges; likewise, a system administrator should not unilaterally decide business need.

### 4.2. Three lines model

In the three lines model:

- The first line consists of business and operational units, responsible for using permissions according to procedures and managing operational risk.
- The second line consists of risk management, information security, and compliance functions, establishing guidelines, monitoring, and providing challenge.
- The third line is internal audit, independently assessing adequacy and effectiveness.

This model helps distinguish those who execute controls from those who oversee them and those who provide independent assurance. Organizational size may affect staffing arrangements, but it should not eliminate the need for independent oversight.

## 5. Identity lifecycle

The identity lifecycle is commonly described using three event groups: Joiner, Mover, and Leaver (JML).

### 5.1. Joiner – creating identities and initial provisioning

When an employee or contractor starts working, the organization must:

1. Receive a valid event from an authoritative source such as HR or contract management.
2. Verify the identity and relationship with the organization.
3. Create a unique identifier and link it to the source record.
4. Determine department, position, manager, location, and start date.
5. Map the position to approved roles or access packages.
6. Require additional approval for sensitive permissions.
7. Provision the account and credentials through a secure process.
8. Record evidence and notify the user of usage responsibilities.

Access should not be granted solely based on verbal requests or unverified information. Pre-start-date access or permissions outside standard packages require separate justification and approval.

### 5.2. Mover – changing position or duties

When an employee transfers teams, changes roles, is assigned a new project, or completes a temporary assignment, existing access must be re-evaluated.

- Identify new permissions required for the new duties.
- Identify old permissions that are no longer needed.
- Check for segregation of duties conflicts and combined permissions.
- Revoke or adjust permissions that are no longer appropriate.
- Update the manager and approval owners.
- Record the effective timestamp and evidence.

A common mistake is adding permissions for the new role without removing permissions from the old role. Over time, users accumulate privileges and may access data outside their current job scope.

### 5.3. Leaver – revoking identities and access

When an employment relationship or contract ends, the organization must:

- Receive termination or contract-end notification from an authoritative source.
- Determine the effective timestamp and urgency level.
- Lock or disable accounts at the designated time.
- Revoke sessions, tokens, keys, certificates, VPN, and remote access.
- Revoke permissions across applications, cloud platforms, devices, and vendors.
- Transfer ownership of data, mailboxes, tasks, and assets per procedure.
- Recover devices, access badges, and authentication tokens.
- Verify any associated secondary or shared accounts.
- Retain completion evidence and handle exceptions if any.

Disabling an account in the central identity directory does not necessarily revoke all access in standalone systems. An inventory of in-scope systems and a confirmation mechanism from application owners are required.

### 5.4. JML lifecycle diagram

~~~mermaid
flowchart TD
    A["Event from HR / contract"] --> B{"Event type"}
    B -->|Joiner| C["Verify and create identity"]
    C --> D["Map role, request access"]
    D --> E["Approve and provision access"]
    B -->|Mover| F["Assess new duties"]
    F --> G["Add required access"]
    G --> H["Review and remove old access"]
    B -->|Leaver| I["Lock identity"]
    I --> J["Revoke sessions, tokens, access, and assets"]
    E --> K["Monitor and review periodically"]
    H --> K
    J --> L["Verify and retain evidence"]
    K --> M["Update on subsequent changes"]
~~~

### 5.5. Emergency accounts and out-of-hours changes

Certain situations require immediate access to restore services or resolve incidents. Emergency procedures must specify authorized personnel, permission scope, duration, justification, monitoring, and post-event review. Emergency access must be revoked immediately once the need ends; it must never become permanent simply because revocation was forgotten.

## 6. Authentication and identity assurance

Authentication is the process of verifying whether a subject is truly the identity they claim to be. Authentication governance must consider the trustworthiness of initial enrollment, authentication methods, account recovery, and session management.

### 6.1. Initial identity verification

Before granting an identity access to critical resources, the organization must verify that person or component. The verification rigor should correspond to the impact if the identity were impersonated.

For employees, the verification source may be HR records and the hiring process. For contractors, the identity must be linked to a contract and an internal sponsor. For customers, verification methods may vary based on service risk. For workloads, the identity must be bound to the environment and application owner.

### 6.2. Multi-factor and strong authentication

Multi-factor authentication (MFA) combines at least two factors from different categories, such as:

- Something the user knows: a password or PIN.
- Something the user has: a security key, device, or token.
- Biometric characteristics: a biological trait verified by the system.

MFA can reduce risk when passwords are compromised, but effectiveness depends on the method, phishing resistance, recovery processes, and device management. For privileged accounts and sensitive remote access, phishing-resistant authentication methods should be prioritized where appropriate.

### 6.3. Single Sign-On and identity federation

Single Sign-On (SSO) allows users to authenticate at a single identity provider and then access multiple applications via federation mechanisms. SSO reduces credential sprawl and supports centralized governance, but it also makes the identity provider a critical component. Administrative accounts, federation configurations, signing keys, sessions, and recovery procedures must be protected.

When federating identities with partners or vendors, the organization must determine which party verifies users, which attributes are trusted, which permissions are mapped, and how access is revoked when the relationship ends.

### 6.4. Account recovery and credential lifecycle

Password resets, MFA device replacements, key recovery, or certificate re-issuance processes can be exploited to take over accounts. Requests must be verified, support staff privileges restricted, actions logged, and alerts generated upon sensitive changes.

Credentials must be issued, stored, rotated, or revoked according to risk level. Do not transmit passwords or secret keys over unprotected channels; do not store secrets in source code, shared documents, or general task-tracking systems.

## 7. Authorization and access control models

Authorization determines which actions an identity is permitted to perform on which resources under what conditions. Access governance must align with business objectives, data classification, and owner accountability.

### 7.1. RBAC – Role-Based Access Control

Role-Based Access Control (RBAC) assigns permissions to roles; users are assigned to roles based on their job functions. For example:

- The "Sales Representative" role can view orders within an assigned territory.
- The "Accounts Payable Accountant" role can create and reconcile transactions.
- The "HR Manager" role can view certain employee records within their scope of responsibility.

RBAC is easy to manage when the organization has a relatively stable role structure. However, if too many roles are created or roles are granted too broadly, the model can become complex and permissions may still exceed actual need.

### 7.2. ABAC – Attribute-Based Access Control

Attribute-Based Access Control (ABAC) determines access based on attributes of the subject, resource, action, and context. For example, a user in the finance department may only view reports for their own unit during business hours and from a compliant device.

ABAC is useful when permissions depend on dynamic context, but it requires governing attribute quality, data sources, policies, and testing methods. An inaccurate or stale attribute can lead to incorrect access decisions.

### 7.3. Relationship-based and policy-based access

Some systems use relationships between users and objects, such as document owner, project member, or shared recipient. Whether using RBAC, ABAC, or a relationship model, the organization still needs to determine:

- Who owns the access policy?
- Who validates the attributes or relationships?
- How are cases handled when attributes change or data sources are unavailable?
- How are effective permissions checked and excessive privileges detected?
- How are access decisions and policy changes recorded?

### 7.4. Authorization principles

- Grant access via standardized groups or roles whenever possible.
- Avoid assigning direct individual permissions unless necessary.
- Separate read, modify, delete, export, approve, and administer permissions when required by risk level.
- Restrict access by data scope, organizational unit, environment, and time.
- Use temporary permissions for short-term needs.
- Check effective access after combining roles, groups, direct permissions, and inherited permissions.
- Ensure policy changes undergo testing and approval.

## 8. Privileged account and access management

Privileged accounts have the ability to alter configurations, access sensitive data, manage identities, or impact multiple systems. Misuse or compromise can cause severe consequences.

### 8.1. Privileged account controls

- Maintain an inventory of privileged accounts and permissions across systems.
- Identify users, owners, purposes, and associated systems.
- Separate administrative accounts from daily working accounts.
- Require separate approval and strong MFA.
- Grant access only when needed and for a limited duration.
- Use a Privileged Access Management (PAM) solution where appropriate to control provisioning, sessions, secrets, and activity logging.
- Monitor sensitive actions and alert on anomalies.
- Review more frequently than standard accounts.
- Establish procedures for revocation, credential rotation, and emergency handling.

### 8.2. Just-in-Time and Just-Enough-Access

Just-in-Time (JIT) grants privileged access for a short period upon a valid request. Just-Enough-Access (JEA) limits permissions to only what is sufficient for a specific task. Both approaches reduce the exposure window and blast radius of elevated privileges.

A JIT request must state the requester, system, task, duration, approver, and reason. Once the duration expires, permissions must be revoked automatically or through a controlled process. Logs must allow tracing actions performed during the session.

### 8.3. Shared accounts

Shared accounts weaken accountability because multiple people use the same identity. If they cannot be eliminated immediately, there must be mechanisms to check out secrets per individual, record who used them, enforce time limits, monitor sessions, and rotate secrets after relevant events. Shared accounts must not be treated as permanent exceptions.

## 9. Non-human identity governance

Applications, services, servers, containers, workloads, devices, and pipelines can access data or invoke APIs without direct interactive human users. These identities are often overlooked because they do not go through HR processes.

A non-human identity must have:

- A clear identifier and intended purpose.
- An accountable technical owner and business unit.
- Permitted systems, environments, resources, and permission scope.
- Secure mechanisms for issuing and storing secrets or certificates.
- Expiration, rotation, or revocation conditions.
- Usage logs and anomaly detection mechanisms.
- Handover procedures when the owner changes or the application is decommissioned.

Prioritize short-lived workload identities and identity federation mechanisms when supported by the platform, rather than embedding long-lived keys in source code or configuration files. Do not share a single service account across multiple unrelated applications, as it becomes difficult to determine impact scope and safely revoke access.

For API keys and tokens, define who creates them, where they are stored, who can read them, what permissions the key holds, their expiration, rotation method, and incident handling when exposure is suspected. When a service terminates, revoke credentials and inspect related configuration copies.

## 10. Segregation of duties and conflicting access

Segregation of Duties (SoD) reduces the risk of a single individual creating, approving, and executing a sensitive transaction without independent verification. For example:

- The person creating a vendor is not simultaneously the person approving payments to that vendor.
- A person requesting access does not self-approve their own privileged access.
- A developer making a change does not self-approve and release sensitive changes where independent review is required.
- A system administrator does not have permissions to modify or delete all log evidence without additional controls.

### 10.1. Defining a conflict matrix

The organization must identify permission combinations that may create conflicts across business processes. An SoD matrix may describe:

| Permission A | Permission B | Conflict risk | Mitigation |
|---|---|---|---|
| Create vendor | Approve payment | Create fictitious entities and pay oneself | Separate executor and approver |
| Develop code | Approve production release | Introduce untested changes into live environment | Mandate independent approval and controlled pipeline |
| Provision access | Self-approve access requests | Self-escalation of privileges | Require resource owner or manager approval |
| Administer data | Delete access logs | Conceal actions | Separate duties, store immutable logs, or ship logs to an independent system |

### 10.2. Handling unavoidable conflicts

In small organizations, certain duties may have to be performed by the same person. In such cases, compensating controls are required, such as higher-level approval, independent post-transaction review, value limits, alerts, and evidence retention. Compensating controls must have an accountable owner and be tested for effectiveness.

Do not simply record "SoD accepted" without describing the conflict, justification, scope, compensating controls, expiration date, and approver.

## 11. Access review and certification

Access review or access certification is the process by which owners and managers confirm that current permissions remain necessary, properly scoped, and aligned with job duties.

### 11.1. Review scope

Reviews may include:

- Active identities and dormant accounts.
- Permissions across applications, databases, data repositories, and cloud platforms.
- Groups, roles, direct permissions, and inherited permissions.
- Privileged accounts and emergency accounts.
- Service accounts, workload identities, and API keys.
- Access of contractors, partners, and third parties.
- SoD conflicts and active exceptions.

### 11.2. Risk-based frequency

Not all permissions need to be reviewed on the same cycle. Frequency should be based on data sensitivity, privilege level, potential impact, exposure, and internal or regulatory requirements.

For example, administrators of critical platforms may need more frequent reviews than standard internal document access. Time-bound contractor access should be reviewed whenever the contract or scope of work changes, in addition to periodic cycles.

### 11.3. Review process

1. Define systems, identities, permissions, and review period.
2. Extract effective permission data from authoritative sources.
3. Enrich with information on users, managers, resource owners, and job duties.
4. Assign reviewers with sufficient knowledge and authority.
5. Require confirmation for each entitlement: keep, modify, revoke, or investigate.
6. Track non-responsive items and escalate when overdue.
7. Execute approved permission changes.
8. Verify actual changes in target systems.
9. Retain evidence, rationale, and decision-makers.
10. Analyze trends in excessive permissions, conflicting access, and recurring exceptions.

Reviewers need sufficient context to make decisions. A list of account names and technical group names is rarely enough; descriptions of what permissions allow, which data is affected, and why the user needs them are necessary.

### 11.4. Evidence quality

Review evidence must show:

- Which system the permission list was extracted from and at what timestamp.
- Whether the review scope covers all required systems and identities.
- Who performed the review, along with their role and authority.
- The decision for each permission and its rationale.
- Whether revocation or modification actions were executed.
- Whether any items were overdue, unacknowledged, or required escalation.
- Under which policy the evidence is protected and retained.

A manager clicking "approve all" without reviewing individual permissions does not demonstrate review quality. Sampling or independent checks can be used to assess process reliability.

## 12. Exception management and temporary access

Some tasks require permissions outside standard packages, such as incident support, special projects, data migrations, or vendor maintenance. Exceptions must be managed as risk decisions.

An exception request must record:

- Identity and requesting unit.
- Resource, permissions, and data scope.
- Purpose and reason why standard access cannot be used.
- Start and expiration timestamps.
- Approver and resource owner.
- Monitoring or compensating controls.
- Revocation conditions and completion verifier.
- Review date and usage evidence.

Temporary access should have a short default duration and expire automatically if supported by the platform. Renewals must be re-evaluated rather than extended merely by updating a date.

For emergency (break-glass) accounts, the organization must control credential storage, who can activate them, how justifications are recorded, usage alerting, post-event review, and secret rotation. Emergency accounts must be tested periodically to ensure they work when needed and are not abused in routine operations.

## 13. Monitoring, detection, and identity incident response

Identity governance must combine lifecycle governance with activity monitoring. Notable events include:

- Repeated failed logins or logins from anomalous contexts.
- Changes to MFA, recovery methods, or authentication devices.
- Account creation, addition to privileged groups, or access policy changes.
- Use of administrative privileges outside normal hours or intended purposes.
- Dormant accounts suddenly resuming activity.
- Service accounts accessing new resources or anomalous data volumes.
- Out-of-process creation of keys, tokens, or certificates.
- Accounts of terminated personnel continuing to generate access activity.

When identity compromise is suspected, the organization needs a procedure to:

1. Verify the signal and identify related accounts, systems, and permissions.
2. Prevent further access by locking accounts, revoking sessions/tokens, or isolating credentials.
3. Preserve logs and evidence for investigation.
4. Identify affected resources, data, and transactions.
5. Rotate or revoke relevant secrets, certificates, and keys.
6. Restore legitimate access after verifying identity and device posture.
7. Notify risk owners and required functions.
8. Review root causes, excessive permissions, and governance process gaps.

Locking an account is not always sufficient. Active tokens, API keys, federated sessions, or permissions in third-party systems may remain valid. Response plans must cover actual credential types and integrations.

## 14. Integrating identity governance with other processes

Identity governance depends on data and processes from multiple domains:

| Related process | Integration point |
|---|---|
| Human Resources (HR) | Hiring, transfer, termination, long-term leave, and manager change events |
| Vendor management | Contracts, sponsors, service duration, subcontractors, and relationship termination |
| Asset management | System owners, data classification, criticality, and access boundaries |
| Change management | Permission evaluation when deploying new applications, APIs, platforms, or integrations |
| Risk management | Recording excessive permissions, SoD conflicts, orphaned accounts, and residual risks |
| Incident management | Identity locking, session revocation, evidence preservation, and investigation |
| Personal data management | Limiting personnel accessing personal data and proving authorized access |
| Audit and compliance | Evidence of provisioning, review, approval, exceptions, and revocation |

For example, when deploying a new HR system, the project must determine who can view employee records, who can edit payroll data, who approves changes, and how permissions are revoked when staff transfer units. These decisions must link to data classification and personal data protection requirements.

## 15. IAM governance records and evidence

An identity governance program must maintain traceable records:

- Identity management and access control policies.
- Inventory of systems, resource owners, and identity sources.
- Inventory of human accounts, privileged accounts, and non-human identities.
- Matrices of roles, permissions, groups, and SoD rules.
- Access requests, approvals, and fulfillment evidence.
- JML records and completion times for provisioning/revocation.
- Access review results, decisions, and remediation actions.
- List of exceptions, durations, compensating controls, and approvals.
- Authentication logs, permission changes, and privileged activities.
- Audit results for orphaned accounts, unused permissions, and conflicting access.
- Identity incident records and credential revocation evidence.

Each record needs an owner, data source, timestamp, version, and retention rule. Access to governance records must also be restricted, as privileged account inventories, permission maps, and authentication logs can expose the organization's security architecture.

## 16. Effectiveness tracking metrics

Metrics should reflect governance quality and outcomes, not merely the volume of accounts created.

| Metric | Interpretation |
|---|---|
| Standard provisioning time | Time from a valid request to granted and verified access |
| Revocation time after termination | Duration from effective timestamp until access is revoked across in-scope systems |
| Account ownership coverage rate | Extent to which accountable owners are identified for accounts |
| Privileged account review rate | Coverage of high-privilege review controls |
| On-time access review completion rate | Adherence to schedule and owner execution capability |
| Number of excessive permissions detected | Indicator of provisioning and role-change quality |
| Number of orphaned accounts | Accounts lacking an owner or valid relationship link |
| Number of overdue exceptions | Temporary access or exceptions not yet revoked or reviewed |
| Unresolved SoD conflict rate | Risk level from incompatible permission combinations |
| Number of identity-related incidents | Trends in account takeover, abuse, or process errors |
| Non-human identity managed-secret rate | Coverage of key, token, and certificate controls |

When calculating metrics, unify the denominator, system scope, and measurement period. For example, an on-time revocation rate must define "on time" per policy and include applications outside the central identity system if they are within scope.

## 17. Practical example: Employee transferring from sales to finance

An employee transfers from the sales department to the finance department. In their previous role, they had permissions to view leads, update sales opportunities, and export sales reports. The new role requires viewing invoices, reconciling transactions, and accessing payment reports. Some old permissions are no longer needed; some new permissions involve sensitive financial data.

### 17.1. Identifying the change

The transfer event is recorded in the HR system with an effective date and a new manager. The new manager confirms duties; the CRM system owner and finance system owner determine appropriate permissions.

### 17.2. Evaluating old and new permissions

| Permission | Action | Reason |
|---|---|---|
| View leads | Revoke or restrict | No longer part of new duties |
| Update sales opportunities | Revoke | No longer responsible in the sales process |
| Export sales reports | Evaluate and revoke if unneeded | Avoid retaining out-of-scope data access |
| View invoices | Grant after approval | Supports finance duties |
| Reconcile transactions | Grant by role | Required for new duties |
| Approve payments | Do not grant automatically | Requires SoD evaluation and separate authority |

### 17.3. Checking segregation of duties

If the employee can both create a payment transaction and approve that same transaction, a conflict may arise. The process owner must determine which permissions are granted and whether compensating controls are required.

### 17.4. Evidence and verification

Records must retain the transfer event, duty verifier, access request, resource owner approvals, old permission revocation results, and new permission verification results. After the change, the IAM team checks effective permissions in both the CRM and the finance system.

This example illustrates that the Mover process must address both adding and removing access. If only new permissions are granted, the employee retains accumulated privileges from the old role, creating unnecessary risk.

## 18. Common mistakes

- **Managing only employee accounts:** Overlooking contractors, customers, service accounts, workloads, and devices.
- **Granting access on generic requests:** Lacking purpose, resources, duration, or owner approval.
- **Only adding permissions on role change:** Failing to revoke old permissions, leading to privilege creep.
- **Using shared accounts:** Making accountability and action investigation difficult.
- **Leaving privileged access standing:** Increasing exposure windows and abuse potential.
- **Not reviewing effective permissions:** Checking only role groups while ignoring direct, inherited, and standalone system permissions.
- **Rubber-stamp reviews:** Approvers confirming in bulk without understanding what permissions allow.
- **Not managing exceptions:** Temporary permissions persisting indefinitely or lacking compensating controls.
- **Lacking HR and vendor integration:** Termination or contract-end events failing to trigger complete revocation.
- **Revoking only the central account:** Leaving tokens, API keys, federated sessions, and third-party access active.
- **No owner for service accounts:** Leaving no one accountable when an application changes owners or is decommissioned.
- **Insufficient evidence retention:** Inability to determine who approved, which permissions changed, and when changes took effect.

## 19. Self-check

When designing or reviewing an identity governance program, ask yourself:

1. Does the scope cover human identities, non-human identities, contractors, and third parties?
2. Does every identity have an authoritative verification source and an accountable owner?
3. Are account creation, modification, and revocation tied to valid source events?
4. Is access granted based on specific duties, data scope, and duration?
5. Do privileged accounts have enhanced approval, monitoring, and review?
6. Do non-human identities have owners, least privilege, and secret management mechanisms?
7. Have SoD conflicts been identified with remediation measures in place?
8. Do access reviews provide sufficiently clear data for reviewers to make decisions?
9. Do exceptions have expiration dates, compensating controls, and properly authorized approvers?
10. Is evidence traceable from request to approval, fulfillment, and verification?

**Applied exercise:** A contractor is hired to support cloud platform operations for three months. The contractor needs access to the production environment to troubleshoot incidents, view logs, and perform certain administrative tasks. Design an identity and access provisioning process for the contractor covering: identity verification, sponsor, permission scope, MFA, JIT/JEA, session monitoring, duration, access review, and revocation upon contract end. Identify approving roles, potential SoD conflicts, and required evidence. Explain how to handle a scenario where the contractor needs emergency access outside the approved scope.

Identity governance is effective when every identity and access right has a purpose, owner, duration, and evidence. When the identity lifecycle is connected to business operations, HR, vendors, information security, and audit, an organization can reduce excessive permissions, detect abuse early, and demonstrate that access is managed in proportion to risk.

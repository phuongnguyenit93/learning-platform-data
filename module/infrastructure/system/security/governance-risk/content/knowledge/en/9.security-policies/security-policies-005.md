# Access Control Policy

Access control defines who or what component is permitted to use information assets, perform which actions, and under what conditions. A successfully logged-in account does not mean that account is permitted to view all data or change every configuration. The organization must verify identity, determine permissions aligned with job duties, limit usage scope, and retain evidence for traceability.

An **Access Control Policy** establishes general principles, requirements, and responsibilities for managing access rights to systems, applications, networks, data, devices, and services. The policy helps protect the confidentiality, integrity, and availability of information; limits unauthorized, improper, or excessive access; and supports risk governance, compliance, and auditing.

In the **SECURITY_GOVERNANCE_RISK** module, this policy serves as an example of how risk appetite and asset protection requirements are translated into actionable rules. The policy must connect with asset owners, approvers, operational units, monitoring functions, and evidence proving that access rights were granted, used, reviewed, and revoked according to rules.

## 1. Purpose and Scope of the Policy

The purpose of the access control policy is to ensure granted access is justified, assigned to the right person, for the right asset, within the right scope, and for the required duration. The policy also defines how to authenticate, manage privileged access, review access periodically, handle emergency access, and revoke rights when the need ends.

The policy applies to:

- Employees, managers, interns, collaborators, and other individuals granted access by the organization.
- Contractors, vendors, partners, and external users with access to organizational assets or services.
- Human accounts, privileged accounts, service accounts, machine identities, APIs, devices, and other non-human identities.
- On-premises systems, cloud services, applications, databases, networks, endpoints, development environments, and production environments.
- Data at rest, in transit, or in processing, including copies, exports, and portable storage media.

Scope must also cover physical access when entry to server rooms, storage areas, or restricted locations can affect information security. System- or industry-specific requirements may be defined in supplementary standards and procedures, provided they meet the minimum protection level of this policy.

The policy applies to all environments managed by the organization or contractually protected by it. For third-party-operated services, the organization must clearly define vendor responsibilities, audit rights, support access approval methods, and obtainable evidence.

## 2. Access Control Principles

Designing and operating access control must rely on consistent principles.

### Verifiable Identity and Individual Accountability

Every user must be tied to a unique, verifiable identity. Do not share personal accounts among multiple people because sharing undermines accountability and investigation. When a system strictly requires a shared or technical account not directly tied to one person, additional controls must be applied—such as storing passwords in a secure vault, granting approved checkout access, logging who checks out access, and monitoring sessions.

Machine, application, and service identities must also be managed as assets. Non-human accounts must have an owner, purpose, permission scope, protected credentials, and review deadline. Do not embed service account credentials openly in source code or shared documents.

### Least Privilege and Business Need

Users are granted only the permissions needed to perform approved duties. Unused permissions, permissions broader than needed, or permissions lingering after duties end must be revoked. Access rights should be restricted by asset, function, data, environment, and time whenever possible.

### Default Deny

Access must be denied unless explicitly granted. New resources, new roles, or new connections must not automatically open access merely because they connect to the internal network. Every permission requires justification and must pass through an appropriate approval mechanism.

### Separation of Duties

Sensitive tasks must be divided among appropriate roles to reduce the risk of error, fraud, or privilege abuse. For example, a person requesting a payroll bank-account change should not be the sole person approving and executing that change. A system administrator should not self-approve all of their own privileged permissions.

### Bounded and Time-Limited Permissions

Permissions must be tied to a role or purpose, with start and end dates where appropriate. Temporary access, contractor access, and incident-response access must automatically expire or be revoked at the approved deadline. Renewals must be re-evaluated based on current need.

### Risk-Appropriate Authentication

Authentication strength must be proportionate to asset sensitivity and the impact of account compromise. Privileged accounts, remote access, and access to sensitive data require strong authentication measures. Multi-factor authentication (MFA) should be applied for high-risk cases and per applicable internal or legal requirements.

### Monitorable and Traceable

Key access activities must be logged sufficiently to identify identity, timestamp, resource, action, and outcome. Logs must be protected from unauthorized modification or deletion and accessible only to authorized roles.

## 3. Distinguishing Identification, Authentication, and Authorization

These three concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| Identification | Who does the subject claim to be? | An employee enters a username or a system sends a service identifier |
| Authentication | How is the subject verified to be the claimed identity? | Password combined with a second factor, security key, or digital certificate |
| Authorization | What is the authenticated subject permitted to do? | An employee views records in their assigned team but cannot edit payroll |

A complete access control mechanism combines all three steps. Successful authentication only verifies identity; the system must still check permissions before allowing reads, edits, downloads, approvals, or other actions.

Authorization decisions may consider multiple attributes, such as job role, unit, data type, device, location, time, risk state, and access purpose. Context-based decisions require clear, testable rules and monitoring to avoid inconsistent access grants.

## 4. Roles and Responsibilities

Access control requires participation from multiple roles. Each organization can adapt job titles, but responsibilities must be clearly defined.

| Role | Key Responsibilities |
|---|---|
| Governance body or senior leadership | Approve policy, risk appetite, and exceptions exceeding executive authority |
| Data or asset owners | Classify assets, define appropriate access, approve access per authority, and review access rights |
| Direct managers | Confirm business need, duty changes, and access termination for managed personnel |
| HR or vendor management | Provide timely hiring, transfer, departure, and contract-end notifications |
| Identity and Access Management (IAM) team | Operate provisioning, modification, and revocation processes; maintain identities and approval records |
| System administrators | Implement approved permissions, protect administrative accounts, and retain operational evidence |
| Information security team | Develop standards, advise, monitor, assess risk, and track exceptions |
| Users | Protect credentials, use permissions for intended purposes, and report anomalies |
| Internal audit | Independently evaluate the design and operational effectiveness of access controls |

Access approvers must hold authority over the relevant data or system. Direct managers may confirm business need, but access to sensitive data or administrative rights must be approved by the asset owner or authorized delegate. Provisioners must act on documented approvals and not unilaterally expand scope.

In small organizations, one individual may hold multiple roles. When full separation is not feasible, compensating controls such as dual approval, centralized logging, independent post-review, or periodic review by someone not directly provisioning access are required.

## 5. Access Lifecycle Management

Access rights must be managed throughout an identity's lifecycle, from initial need until the need ends. A common workflow is described in three stages: joiner, role change (mover), and departure (leaver).

### Initial Provisioning

An access request must record at minimum:

- User identity or service identity.
- System, data, or asset to access.
- Requested role, permission group, or actions.
- Business purpose and justification for access.
- Duration, if temporary or third-party access.
- Manager confirming need and asset owner approving.

Before provisioning, verify identity and employment or contract status. Grant access using standard roles when possible; additional permissions require specific justification. For sensitive assets, require extra approval or confirmation of completed training, confidentiality commitments, and access conditions.

### Access Changes Upon Job Changes

When personnel transfer units, change roles, shift duties, or finish a project, existing access must be evaluated. Do not simply add new permissions onto existing ones, as this easily causes privilege creep. The mover process must identify which permissions stay, which change, and which must be revoked.

### Revocation When Need Ends

When personnel leave, contracts end, or access need ceases, rights must be revoked promptly per risk level and legal requirements. Revocation may include disabling accounts, terminating active sessions, and revoking certificates, tokens, API keys, VPN access, physical badges, and vendor-managed access.

For high-risk terminations, deactivation timing must be coordinated among HR, managers, IAM, and information security to minimize improper access windows. Evidence confirming that critical systems received the notice and revoked access is required.

```mermaid
flowchart TD
    A[Access need arises] --> B[Verify identity and purpose]
    B --> C[Manager confirms business need]
    C --> D[Asset owner approves]
    D --> E[Provision access per scope and duration]
    E --> F[Monitor and review periodically]
    F --> G{Access still needed?}
    G -->|Yes| H{Role or scope changed?}
    H -->|Yes| I[Re-evaluate and adjust permissions]
    I --> F
    H -->|No| F
    G -->|No| J[Revoke access and confirm]
    J --> K[Retain evidence]
```

## 6. Authorization Models and Permission Design

The organization must choose authorization models suited to its systems, data, and operations. Models can be combined.

### Role-Based Access Control (RBAC)

Role-Based Access Control assigns permissions to job roles, then assigns users to appropriate roles. For example, an "accounting clerk" role can view vouchers and draft payment requests; a "payment approver" role has authority to approve payments within assigned limits.

RBAC enables consistent management when the organization has many users and similar functions. However, roles must be designed and reviewed to prevent becoming overly broad, overlapping, or accumulating excess permissions. Role owners, membership criteria, and change processes are required.

### Attribute-Based Access Control (ABAC)

Attribute-Based Access Control determines access based on attributes of the subject, resource, action, and context. For example, an employee may view customer records only within their assigned region, during working hours, and from a compliant device.

ABAC is useful when permissions depend on multiple dynamic factors. However, rules must be understandable, testable, and have accountable owners. Overly complex rules or inaccurate attribute data can cause mis-provisioning or block legitimate access.

### Access Control Lists and Resource-Level Permissions

An Access Control List (ACL) attaches a list of subjects and permissions to each resource. This suits certain file systems, network devices, or data objects. As resource counts grow, centralized management and reviews are needed to prevent stale or untraceable permissions.

### General Design Principles

When designing permissions:

- Use standard roles and permission groups with owners.
- Avoid ad-hoc direct user grants when management via groups or roles is possible.
- Restrict read, edit, delete, export, share, approve, and admin rights according to need.
- Separate permissions across development, testing, and production.
- Check for duty conflicts and permission combinations that create risk.
- Test both allow and deny cases before deploying major changes.
- Document rationale and approvals for exception permissions.

## 7. Authentication and Credential Protection

Authentication is the identity verification layer before the system applies authorization decisions. The policy must define requirements for passwords, MFA, authenticators, certificates, and other credentials.

### Multi-Factor Authentication

MFA uses two or more factors from distinct categories—such as something you know, something you have, or biometric traits. MFA reduces the risk of account takeover from compromised passwords alone. For administrative access, remote access, and sensitive data, the organization should require strong, phishing-resistant MFA methods where feasible.

Not all MFA methods provide the same level of protection. SMS one-time passcodes can be vulnerable to SIM-swapping or phishing; authenticator apps, hardware security keys, or certificate-based authentication may be more suitable depending on context. The organization must specify accepted methods in its authentication standard.

### Password and Secret Management

Credentials must be protected from disclosure, sharing, and insecure storage. Users must not record passwords in public documents, send them over unapproved channels, or reuse corporate passwords on personal services. Systems must store and verify credentials securely, rate-limit login attempts, and detect anomalous behavior.

API keys, tokens, certificates, and application secrets must also be managed, rotated, or revoked based on risk and lifetime. When secret exposure is suspected, promptly disable or rotate the secret, determine usage scope, and investigate related activity.

### Remote Access and Devices

Remote access requires strong authentication, encrypted transport channels, and device posture checks proportionate to asset sensitivity. The organization may require devices to be managed, patched, running endpoint protection, and compliant with secure configurations. Non-compliant devices may be restricted or denied access to sensitive resources.

Access decisions may evaluate identity, device posture, location, time, and risk signals. This applies continuous context-based verification; connecting from the internal network alone is not sufficient proof of trust.

## 8. Managing Privileged Access and Service Accounts

Privileged permissions enable high-impact actions such as system administration, configuration changes, account creation, sensitive data access, or disabling controls. Use of these permissions must be tightly controlled.

Requirements for privileged accounts:

- Have a unique individual identity and assigned owner.
- Separate administrative accounts from accounts used for everyday tasks where appropriate.
- Grant only necessary permissions, within proper scope and time limits.
- Use MFA and privileged access management mechanisms suited to risk.
- Log activity and record sessions or critical commands where systems support it.
- Review permissions more frequently than standard accounts when risk is high.
- Revoke permissions when duties end or signs of compromise appear.

Emergency access (break-glass access) may be needed during incidents when normal procedures are unavailable. Emergency accounts must be protected, with controlled credential retrieval, user logging, time limits, and immediate post-use audit. Every use must have documented justification and evidence.

Service accounts and machine identities must be managed similarly to human accounts regarding ownership, purpose, least privilege, and review. Do not use personal administrative accounts as service identities. Service account secrets should be stored in a controlled secrets vault with rotation and access monitoring.

## 9. Vendor and Third-Party Access

Vendor access can pose risks to organizational data and systems, especially when vendors need remote support or administrative privileges. Before granting access, the organization must define need, scope, duration, internal sponsor, and contractual security obligations.

Minimum requirements include:

- Vendors must identify each accessing individual; avoid untraceable shared accounts.
- Access applies only to systems and timeframes serving the contract or support request.
- Asset owners or authorized delegates approve access.
- Remote access uses secure channels, MFA, and compliant devices.
- Sensitive activities are monitored and logged.
- Access is revoked upon task completion, contract end, or when no longer needed.
- Contracts specify responsibilities, incident notification, data protection, and appropriate audit rights.

For vendors with broad access or handling sensitive data, conduct a risk assessment before connecting, define compensating controls, and monitor compliance throughout the engagement. The organization retains responsibility for managing risks to its in-scope assets and data.

## 10. Access Reviews and Access Activity Monitoring

Permissions appropriate at provisioning time may become inappropriate as duties, systems, or risks change. Asset owners must review access periodically based on sensitivity and risk. Privileged access, sensitive data access, and third-party access typically require more frequent reviews.

A review must verify:

- Is the identity still active and tied to the right subject?
- Does the user still have a business need?
- Do permissions exceed duties or conflict with other duties?
- Are privileged, temporary, and vendor permissions still required?
- Are there unused accounts, shared accounts, or ownerless accounts?
- Have changes and exceptions been approved, logged, and time-bounded?

Review outcomes must record the reviewer, scope, timestamp, keep/adjust/revoke decisions, and completion evidence. Non-response must not default to approving continued access for high-risk assets; the process needs reminders, escalation, and handling of unconfirmed rights.

### Logging and Monitoring

Systems must record relevant events, including successful and failed logins, permission changes, privileged account usage, sensitive data access, authentication configuration changes, and anomalous activity. Logs need reliable timestamps, subject identifiers, event sources, and action details sufficient for investigation.

Logs must be protected from unauthorized modification or deletion, access-restricted, and retained per legal, contractual, investigative, and organizational retention requirements. Do not set one blanket retention period without considering data types and applicable obligations.

Alerts require an assigned receiver or team, priority levels, response deadlines, and escalation paths. Indicators such as anomalous logins, bulk access, off-hours privileged usage, repeated failures, or out-of-process permission changes must be investigated according to risk level.

## 11. Exceptions and Emergency Access

Some operational situations cannot fully meet standard requirements. Exceptions must go through a formal process and never become an uncontrolled channel for routine access grants.

An exception request must state:

1. System, data, identity, and permissions requested as an exception.
2. Business need and reason the policy cannot be met.
3. Risk scenario and potential impacts.
4. Compensating controls to reduce likelihood or impact.
5. Risk owner, requester, and approver.
6. Expiration date, revocation conditions, and re-evaluation date.

Approvers must hold authority corresponding to the risk level. High-risk or above-appetite exceptions must be escalated to the appropriate governance level. Information security may advise and monitor, but does not automatically accept risk on behalf of the risk owner.

Emergency access is permitted when necessary to protect people, sustain essential services, or handle incidents when standard workflows cannot wait. Usage must be scope-limited and record performer, reason, timestamp, actions, and duration. Afterward, access must be revoked or returned to normal controls; activities must undergo post-audit and retain evidence.

## 12. Handling Access Violations and Incidents

When unauthorized access, misuse, credential sharing, or signs of account takeover are detected, users and operations must report per the incident response procedure. Depending on the situation, actions may include locking accounts, revoking sessions and tokens, rotating credentials, isolating devices, preserving logs, investigating scope, and notifying stakeholders per obligations.

Locking or revoking access must weigh impacts on essential operations. For critical systems, authorized personnel and the response team must coordinate to contain the incident while maintaining appropriate service levels. Evidence must be preserved per investigation procedures and legal requirements.

Policy violations may lead to retraining, access revocation, HR disciplinary measures, contractual remedies, or legal action depending on severity and applicable rules. Enforcement must be consistent, evidence-based, and documented. If the cause stems from process or system design, the organization must fix that root cause rather than only penalizing individuals.

## 13. Evidence and Records to Maintain

To demonstrate policy implementation, the organization must maintain traceable evidence tied to identity, asset, timestamp, approver, and action. Records may include:

- Inventory of identities, accounts, roles, permission groups, and owners.
- Access requests, approvals, changes, and revocations.
- Identity verification evidence and authentication configurations.
- Lists of privileged accounts, service accounts, and vendor access.
- Periodic access review results and remediation records for inappropriate rights.
- Logs of access, permission changes, privileged usage, and alerts.
- Exception records, approvals, durations, and compensating controls.
- Incident reports, investigations, access revocations, and post-incident lessons.
- Independent inspection results, audit findings, and remediation evidence.

A complete record must answer: who requested access, who approved it, what permissions were granted, who provisioned it, when, on which asset, and when access was reviewed or revoked. Isolated screenshots or emails may form part of the evidence, but must be linked to system records and source verification.

## 14. Measuring Access Control Effectiveness

Metrics help leadership track coverage, operational effectiveness, and residual risk. Every metric needs a definition, formula, data source, scope, frequency, owner, and action threshold.

| Metric | Meaning | Interpretation |
|---|---|---|
| Percentage of critical assets with assigned owners | Coverage of approval accountability | Low rate indicates assets lack clear access decision-makers |
| Percentage of access requests with valid approval | Compliance with provisioning workflow | Must check both approval quality and authority |
| Time to revoke access after need ends | Speed of removing stale permissions | Analyze by risk level and system type |
| Percentage of privileged accounts reviewed on schedule | Oversight of sensitive permissions | Must inspect review scope and evidence |
| Number of ownerless or unused accounts | Indicator of unmanaged lingering access | Must classify, verify, and revoke or assign owners |
| Percentage of overdue temporary permissions | Effectiveness of time-bound management | Must auto-revoke or escalate exceptions |
| Percentage of sensitive accounts using required MFA | Strong authentication coverage | Must verify correct account population and accepted methods |
| Number of incidents involving abuse or account takeover | Access risk trend | Must analyze severity, root cause, and detection time |

Metrics should not be used merely to rank units. For example, a rising count of detected inactive accounts may reflect better review activity. Examine trends, causes, coverage, and remediation outcomes for an accurate assessment.

## 15. Example: Applying the Access Control Policy to a Payroll System

Suppose an enterprise operates a payroll system storing employee records, salaries, bank accounts, and payment history. Primary roles include employees, HR specialists, payroll accountants, approvers, and system administrators.

### Defining Permissions by Duty

Employees can only view their own information. HR specialists can view and update HR details within their duty scope, but cannot self-approve payroll bank-account changes. Accountants can prepare payroll runs and verify needed data, while approvers hold authority to authorize payment instructions within limits. Administrators manage technical configurations but must not alter payroll data for business purposes.

### Provisioning and Modifying Access

When a new employee joins, the manager requests standard role access; the system owner approves special permissions; IAM provisions access and retains records. When an employee transfers from HR to accounting, old HR permissions are evaluated and revoked prior to or upon granting new permissions to avoid privilege creep. When an employee leaves, accounts and active sessions are disabled per the termination procedure.

### Monitoring and Review

Changes to payroll bank accounts require independent verification or approval. Bulk data exports, permission changes, and privileged account usage are logged. The system owner reviews access on a cycle matching sensitivity; vendor support accounts are enabled only for active requests and are monitored.

### Handling Anomalies

If an accounting account logs in anomalously and modifies multiple bank-account details, the response team locks the account, revokes sessions, preserves logs, verifies changes, and coordinates with payments to block fraudulent transactions. Following investigation, the organization assesses root causes, inspects similar accounts, adjusts permissions, and updates verification workflows.

This example shows that an access control policy must translate into concrete roles, authorization rules, approvals, monitoring, and evidence. Only when those steps are executed and verified can the organization prove access rights are managed in alignment with risk.

## 16. Exceptions, Review, and Policy Updates

The policy must be approved by the proper authority, communicated to applicable audiences, and reviewed periodically or upon material changes. Events requiring updates may include changes in business model, system architecture, data types, legal requirements, vendors, authentication methods, or major access incidents.

The policy owner must coordinate with information security, risk management, IAM, HR, legal, and asset owners to identify needed revisions. Each version needs an author, reviewer, approver, effective date, change history, and communication plan.

Rollout plans must specify how to handle systems that cannot comply immediately, remediation deadlines, compensating controls, and accountable owners. Exceptions must be tracked until revoked or converted into formally approved control requirements.

## 17. Common Misconceptions

- **"Successful login means you can access resources."** Authentication only verifies identity; the system must still check permissions for each resource and action.
- **"Employees in the same department can share accounts."** Individual accounts enable traceability and accountability. Shared accounts should exist only with technical justification and additional controls.
- **"Granting access once is enough."** Duties and risks change; access must be reviewed, adjusted, and revoked when no longer needed.
- **"Direct managers can approve all access."** Sensitive permissions must be approved by asset owners or authorized delegates per authority rules.
- **"MFA makes accounts impossible to compromise."** MFA reduces certain threats but still requires device, session, token, recovery-flow protection, and behavioral monitoring.
- **"Service accounts don't need owners because they aren't human."** Non-human identities still need purpose, least privilege, secure credentials, and an accountable owner.
- **"Vendors are responsible, so we don't need to track their access."** The organization must control scope, duration, approval, monitoring, and revocation of third-party access.
- **"Having logs means we are monitoring."** Logs have value only when protected, analyzed, alerted on, and acted upon.

## 18. How to Implement an Access Control Policy

An implementation program can follow this sequence:

1. **Inventory assets and identities:** identify systems, data, users, service accounts, and owners.
2. **Classify and assess risk:** determine sensitivity, impact, and access requirements for each asset.
3. **Build the authorization model:** define roles, permission groups, attributes, separation-of-duties rules, and privileged access.
4. **Establish lifecycle workflows:** standardize provisioning, modification, review, revocation, and emergency access.
5. **Deploy authentication and monitoring:** apply risk-based MFA, protect secrets, log events, and alert on anomalies.
6. **Manage third parties and exceptions:** define approvals, durations, compensating controls, and contractual duties.
7. **Assign and train:** designate owners, approvers, operators, and instruct users.
8. **Collect evidence and measure:** track coverage, overdue access, review outcomes, and incidents.
9. **Independently assess and improve:** sample checks, verify effectiveness, resolve findings, and update the policy.

An access control policy is effective when rules are consistently applied across systems and workflows. Access must have justification, accountable owners, appropriate boundaries, and evidence. Reviewing, monitoring, and revoking access helps the organization keep permissions aligned with actual needs as people, systems, and risks evolve. This forms the basis for protecting information assets and demonstrating governance accountability.

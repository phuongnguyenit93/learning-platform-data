# Access request

A new employee needs access to HR, accounting, or customer management systems. An engineer needs production environment access to troubleshoot an issue. A vendor needs temporary remote access for maintenance. Each case represents a legitimate need, yet if access is granted to the wrong person, scoped too broadly, lacks approval, or is not revoked when no longer needed, the organization faces unauthorized access, fraud, data leakage, and compliance violations.

An **access request** is a traceable request to provision, modify, extend, temporarily grant, or revoke access rights for an identity, account, application, system, data set, or resource. The access request process defines who needs access, what access is needed, for what purpose, for how long, who has authority to approve, how provisioning is executed, and how results are verified.

Within SECURITY_GOVERNANCE_RISK, access requests are a vital Identity and Access Management (IAM) governance control. The process must ensure access aligns with job duties, risk, organizational appetite, and obligations, while generating evidence for accountability, reviews, and audits.

## 1. What is an access request?

An access request is the controlled starting point for an entitlement change. Requests may be initiated by the person needing access, a manager, a system owner, HR, or an authorized delegate. The requester does not inherently hold the authority to approve or self-provision access.

An access request must answer:

- Which identity needs access?
- Which resource, application, data, or environment is requested?
- Which role, permission group, or operations are required?
- What are the business purpose and associated duties?
- From when and until when is the access needed?
- Is this access sensitive, privileged, or conflicting under segregation of duties?
- Who owns the resource and who has approval authority?
- What security conditions must be met before provisioning?
- Who performs provisioning and who verifies the outcome?
- When must the access be reviewed or revoked?

Access requests are part of the access lifecycle. They must connect with HR management, vendor management, asset management, change management, risk management, and incident response processes.

### An access request is not access itself

A request merely documents a need and seeks a decision. Actual access is created only after approval conditions are met and provisioning actions are executed. A request marked "Approved" does not prove access was provisioned accurately; similarly, a "Completed" ticket status does not prove system configuration is accurate without verification.

### Access requests differ from authentication

- **Identity:** the identity of a person or entity requiring access.
- **Authentication:** verifying identity, such as password, MFA, or certificate.
- **Authorization:** deciding which actions an identity may perform on a resource.
- **Entitlement:** the permission or set of permissions assigned to an identity.
- **Access request:** the process of requesting and approving an entitlement change.

Successful authentication does not mean a user is allowed to access every resource. Permissions must be determined and controlled separately.

## 2. Access request governance objectives

A sound process must balance operational agility with protecting assets and data.

- **Right person:** verify the requester's identity and relationship to the organization.
- **Right access:** grant only permissions necessary for assigned duties.
- **Right purpose:** requests must tie to valid business needs.
- **Right authority:** decisions are approved by the resource owner or authorized delegate.
- **Right duration:** temporary access must have an expiration date and be revoked.
- **Right conditions:** apply MFA, trusted devices, PAM, or appropriate security conditions.
- **Traceability:** retain records of request, approval, provisioning, changes, and revocation.
- **Reviewability:** reconcile granted access against current roles and needs.
- **Revocability:** remove unneeded permissions promptly.

Access requests also support segregation of duties, prevent fraud, and reduce the risk of accounts holding permissions beyond their responsibilities.

## 3. Types of access requests

Organizations should classify requests to apply appropriate workflows and approval levels.

| Request type | Purpose | Examples |
|---|---|---|
| New access | Grant initial access for an identity | New hire needs an ERP account |
| Access change | Add, modify, or remove partial permissions | Employee transfers to another business unit |
| Privilege elevation | Grant sensitive or administrative permissions | Engineer needs server admin privileges |
| Temporary access | Grant access for a limited period | Support specialist needing two-day access |
| Emergency access | Enable urgent incident handling under special controls | Break-glass account to restore service |
| Third-party access | Grant access to a vendor or partner | Maintenance technician for a platform |
| Data access | Allow viewing, exporting, editing, or sharing data | Analyst needing classified data |
| Non-human access | Grant access to an application, service, or workload | Service account calling an API |
| Access removal | Remove permissions no longer needed | Employee termination or contract end |

Do not use the same form and approval tier for reading routine internal documents and administering a production database.

## 4. Identities and subjects requesting access

Before provisioning access, the organization must identify the identity and subject type. Access subjects are not limited to employees.

### Human identities

- Full-time employees.
- Temporary staff or interns.
- Managers and executives.
- Consultants.
- Contractor or vendor personnel.
- Partners granted limited access.

### Non-human identities

- Service accounts.
- Workloads or applications.
- Virtual machines, containers, or cloud workloads.
- Automated jobs and deployment pipelines.
- API clients or integration identities.
- Devices or systems requiring mutual authentication.

Non-human identities require an owner, purpose, permission scope, authentication mechanism, secret storage location, duration or lifecycle conditions, and revocation procedure. Service accounts should not be tied solely to a single individual without a responsibility handover mechanism.

### Identity verification

Verification rigor should match the sensitivity of the access. For standard access, HR records and onboarding workflows may suffice. For privileged access or highly sensitive data, additional verification, multi-level approval, or strong authentication may be needed prior to activation.

Organizations must avoid creating duplicate accounts, uncontrolled shared accounts, or granting access to unconfirmed identities.

## 5. Minimum content of an access request

Forms or workflows should gather enough information for approvers to evaluate need and risk.

| Field | Content |
|---|---|
| Request ID | Unique request identifier |
| Request type | New, change, elevation, temporary, emergency, or removal |
| Requester | Person creating the request |
| Beneficiary/identity | Actual identity requiring access |
| Manager | Line manager or person confirming duties |
| Resource | Application, system, data, or environment |
| Role/entitlement | Requested role, permission group, or operations |
| Business justification | Duties and reason access is needed |
| Scope | Data, function, organizational unit, or environment scope |
| Start date | Effective timestamp for access |
| End date | Expiration timestamp if time-bound |
| Risk classification | Sensitivity or risk level of the access |
| Approver(s) | Authorized approvers |
| Conditions | MFA, device, PAM, network, or other requirements |
| Fulfillment owner | Person or team executing provisioning |
| Verification | Person and method for verifying results |
| Evidence | Links to tickets, decisions, logs, and artifacts |

### Business justification must be specific

Descriptions like "need access to work" or "per management request" are insufficient for assessment. A good justification specifies the task, required data or function, duration, and expected outcome.

Example:

"Grant read-only access to monthly reconciliation reports for the finance specialist in the payments team to reconcile transactions from the 1st to the 10th; no data modification or administrative privileges required."

Specific descriptions help select the right role and reduce over-provisioning for convenience.

## 6. Access design principles

Access requests must be grounded in the organization's established access governance principles.

### Least privilege

Grant only the smallest set of permissions required to complete duties. If a user only needs to read reports, do not grant edit or delete rights. If administration of one server is required, do not automatically grant environment-wide admin privileges.

### Need to know

Data access is restricted by job need and the information scope required. Senior titles do not automatically confer rights to view all data.

### Separation of duties

Do not allow one individual to control all steps that could create opportunities for fraud or concealing wrongdoing. For instance, a transaction creator should not simultaneously approve and reconcile that transaction where risk dictates role separation.

### Default deny

Without explicitly granted permissions, access is denied. Users must not automatically inherit privileges merely by authenticating successfully.

### Time-bound access

Temporary access requires an expiration date, automated revocation mechanism, or expiration verification task. Temporary access should not be granted indefinitely.

### Accountability

Activities must tie to an identifiable identity. Shared accounts diminish accountability and must be restricted and specially controlled if they cannot yet be eliminated.

## 7. Authorization models

Authorization models help standardize permission assignments and reduce manual handling.

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to identities. For example, a "Reconciliation Specialist" role may include reading reports and exporting reconciliation data within an allowed scope.

Advantages:

- Easy to standardize by job function.
- Supports onboarding and role changes.
- Simplifies role-based access reviews.
- Reduces individual ad-hoc access decisions.

Risks:

- Roles can accumulate excessive permissions.
- Roles may not reflect actual duties.
- Users may retain old roles after transferring positions.
- Overly granular roles increase administrative overhead.

### Attribute-Based Access Control (ABAC)

ABAC determines access based on attributes of the user, resource, action, and context. For instance, finance staff can read reports for their unit during working hours from a device meeting security requirements.

Attributes may include:

- Department, job title, contract type, and employment status.
- Data classification level.
- Resource owner.
- Location, device, network, and time.
- Session risk level or authentication conditions.

ABAC is flexible but depends on attribute quality, policies, and data sources. Stale attributes can lead to erroneous decisions.

### ACL and direct permissions

Access Control Lists (ACLs) attach permissions directly to users or groups on a resource. This helps in certain systems but becomes difficult to manage as resources and identities grow. Direct permissions, inherited permissions, and group-based permissions must be reviewed.

### Combining models

An organization may use RBAC as a foundation, ABAC for contextual conditions, and ACLs for specific cases. Regardless of model, requests still require purpose, owners, approvals, and reviewability.

## 8. Access request approval workflow

Approvals must be based on authority and risk level, rather than merely a manager clicking approve.

### Potential participants

- Line manager confirms duties and business need.
- Application or data owner confirms permission scope.
- Risk owner evaluates residual risk if necessary.
- Information security reviews privileged access or security conditions.
- Legal/compliance reviews obligations or sharing restrictions.
- IAM team executes provisioning according to approved decisions.

### Approval principles

- Approvers must hold authority over the requested resource or permission.
- Requesters must not self-approve their own requests.
- Provisioners must not substitute their judgment for the owner's decision.
- Sensitive access requires appropriate approval tiers and potentially multiple parties.
- Approvals must reflect the exact role, scope, and duration.
- Post-approval changes must undergo re-evaluation or re-approval.

### Risk-based approval

| Access tier | Examples | Reference approval workflow |
|---|---|---|
| Standard | Reading non-sensitive internal documents | Manager or permission group owner |
| Sensitive | Accessing customer or financial data | Manager and data/application owner |
| Privileged | Administering systems, databases, cloud | System owner, authorized manager, and information security review |
| Conflicting duties | Creating and approving transactions | Process owner, internal control, or authorized executive |
| Emergency | Break-glass access for incident response | Authorized emergency mechanism with mandatory post-event review |

The table above is a reference model. Organizations must define approval matrices, thresholds, and alternates in internal policies.

## 9. Separation of duties and conflict checks

An access request may be valid for a task yet conflict with existing permissions.

### Conflict examples

- Creating a vendor and approving payments to that vendor.
- Creating a transaction and approving that transaction.
- Developing software and self-approving production deployment.
- Administering data and deleting activity logs.
- Managing permissions and self-approving one's own administrative privileges.

### Conflict checking

Before provisioning, the system or reviewer must cross-check the new access against:

- Existing roles and entitlements.
- Business process SoD matrices.
- Sensitive or administrative permission groups.
- Indirect access via groups, roles, or inheritance.
- Access across linked systems.

### Handling conflicts

Prioritize eliminating conflicts by rejecting or adjusting permissions. If a legitimate business reason exists and exceptions are permitted, conduct a risk assessment, define compensating monitoring controls, assign an approver, set an expiration, and establish review mechanisms. Exceptions must not become permanent privileges.

## 10. Provisioning process

After approval, access is granted precisely per the decision. This technical and operational step requires controls.

### Execution steps

1. Verify the request has received all required approvals.
2. Verify identity and account status.
3. Reconcile resource, role, scope, and duration.
4. Check for permission conflicts and security conditions.
5. Provision access via approved workflows or tools.
6. Record the implementer, timestamp, and target system.
7. Verify actual access matches the request.
8. Notify the user and owner of the outcome.
9. Retain evidence and schedule reviews/expiration.

### Automated provisioning

Automation reduces errors and turnaround time when:

- Roles and permissions are standardized.
- Identity sources are trustworthy.
- Approval rules are clear.
- SoD and security condition checks exist.
- Workflows log thoroughly.
- Reconciliation occurs between requests and actual permissions.

Do not automatically provision sensitive access based solely on an unverified attribute or a self-declared request.

### Post-provisioning verification

The implementer or control system must verify:

- Access is provisioned to the right account.
- Permissions match the approved role and scope.
- No extra permissions outside the request were added.
- Expiration dates are set where required.
- MFA/PAM and access conditions are enforced.
- Evidence is retained and linked to the request ID.

## 11. Access changes when users transfer roles

When employees change departments, functions, or receive new assignments, existing permissions must be re-evaluated. Simply adding new permissions without removing old ones causes privilege creep.

### Mover process

- Receive change event from HR or the owner.
- Identify effective date and new duties.
- Compare existing permissions against the new role.
- Remove permissions no longer needed.
- Request and approve additional permissions.
- Check SoD conflicts.
- Verify permissions after the change.
- Update records and review schedules.

### Do not assume role changes only add access

If a user moves from finance to procurement, adding procurement permissions while retaining old payment approval rights may create a conflict. The mover process must evaluate granting and revoking concurrently.

## 12. Temporary access and Just-in-Time access

Temporary access is time-bound access. Just-in-Time (JIT) access grants privileges only when needed and for the shortest necessary duration, rather than maintaining standing privileges.

### When to use

- Session-based technical support.
- System maintenance.
- Incident investigation.
- Time-bound change deployment.
- Data access for a specific task.

### Control conditions

- Identified requester and specific justification.
- Defined resource, operations, and scope.
- Approval prior to activation, except for emergency mechanisms.
- Defined duration and automatic expiration.
- MFA or enhanced authentication applied.
- PAM or session recording used where appropriate.
- Activity monitored while access is active.
- Revoked immediately when the task completes.
- Evidence retained and exceptions reviewed.

### JIT vs. standing privileges

Standing privileges may be required for certain operational duties, but sensitive privileges should have their lifespan minimized where possible. JIT reduces the exposure window, though it requires fast provisioning workflows, trusted identity sources, and fallback mechanisms if the provisioning system fails.

## 13. Privileged access governance

Privileged access can alter configurations, data, identities, or operations for many users. A single mistake or malicious act can have major impact.

### Privileged access examples

- Domain administrator or cloud organization administrator.
- Database administration.
- System and virtualization platform administration.
- IAM, PAM, and encryption key administration.
- Permissions to alter security policies or firewalls.
- Permissions to deploy code to production.
- Large-scale access to sensitive data.

### Requirements for privileged access requests

- Specify concrete tasks and target systems.
- Demonstrate why standard permissions are insufficient.
- Limit operations and scope.
- Obtain approval per the privileged access matrix.
- Use separate administrative accounts where appropriate.
- Apply MFA and PAM.
- Enforce time limits or JIT.
- Log and monitor sessions.
- Require post-activity or independent review.

### Separate administrative accounts

Users may hold both a standard working account and an administrative account. Administrative accounts are used strictly for tasks requiring privileges, not for email or routine web browsing. This reduces credential exposure risk and limits blast radius.

## 14. Emergency access and break-glass

Break-glass access is an emergency mechanism to maintain or restore services when normal processes cannot respond in time. It is a controlled exception, not a shortcut for daily operations.

### Usage conditions

- Defined incident or emergency situation.
- Authorized user per established procedure.
- Minimal privilege scope needed to respond.
- Short duration and revocation mechanism.
- Recording of justification, timestamp, and user.
- Monitoring or independent notification where feasible.
- Mandatory post-event review after completion.

### Protecting break-glass accounts

- Store credentials in a specially controlled vault mechanism.
- Restrict personnel permitted to retrieve credentials.
- Test usability on a schedule without exposing secrets.
- Log all access and modifications.
- Rotate secrets after use where appropriate.
- Review usage and verify actions taken.

### Post-event review

After use, document the event, actions taken, resources accessed, changes made, why standard workflows were not used, and outcomes. If misuse is detected, escalate through relevant incident or disciplinary processes.

## 15. Vendor and third-party access

Vendors often need access for support, maintenance, or integration. Their permissions must be tied to a contract, service, accountable owner, and duration.

### Required details

- Legal entity and vendor.
- Individual identity or workload requiring access.
- Related contract, ticket, or service request.
- Permitted systems, data, and environments.
- Purpose, operations, and timeframe.
- Internal sponsor.
- Approvers and system owner.
- Access method, MFA, VPN, PAM, and logging.
- Expiration date or termination event.

### Principles

- Use individual identities per person; restrict shared accounts.
- Grant access per task and timeframe.
- Do not allow vendors to self-approve their own access.
- Log access sessions and sensitive operations.
- Review access when vendor personnel change.
- Revoke access when contracts or tasks conclude.
- Verify accounts, tokens, and access keys are revoked.

### Example

A vendor engineer needs access to an application server for two hours to troubleshoot an error. The request must reference the incident ticket, specific server, internal sponsor, expected actions, and timeframe. After approval, access is granted via PAM, the session is recorded, and permissions expire automatically. The system owner verifies the outcome after the session.

## 16. Service accounts and non-human identities

Service accounts typically run automated jobs or enable application-to-application communication. They can persist for a long time, receive little attention, and hold broad permissions.

### Requirements in an access request

- Workload or application name and owner.
- Technical purpose and business flow.
- Systems, APIs, and data to be accessed.
- Permitted actions.
- Environment and network scope.
- Authentication mechanism such as certificates, workload identity, or secrets.
- Secret storage location and rotation process.
- Duration, expiration conditions, and accountable owner.
- Logs, alerts, and exposure response procedures.

### Governance principles

- Do not use personal accounts as service execution identities.
- Do not share secrets in source code or unprotected documents.
- Avoid broad administrative privileges when only a single API call is needed.
- Use workload identities or short-lived mechanisms when supported by the platform.
- Monitor permissions and anomalous activities.
- Review ownerless accounts or decommissioned applications.
- Revoke credentials upon architectural changes or service retirement.

### Inactive accounts

Inactive service accounts may still retain privileges. Verify owners and dependencies before disabling, as accidental deletion can disrupt systems. If no owner can be identified, escalate for assessment and handling per procedure.

## 17. Rejections, returns, and requests for clarification

Not every request should be approved. The workflow needs clear rejection or return states.

### Rejection reasons

- No valid business purpose.
- Unverified requester or identity.
- Permissions exceed job need.
- Unresolved SoD conflict.
- Approver lacks authority.
- Security conditions unmet.
- Prohibited by legal obligations or contracts.
- Residual risk exceeds appetite or acceptance authority.
- Resource lacks an owner or classification.

### Returning for clarification

If information is missing, requests may be returned with specific instructions: missing duties, data scope, duration, sponsor, or approvals. Requests should not linger in a pending state without an owner and SLA.

### Recording decisions

Rejections require a reason and decision-maker. Requesters may resubmit when needs or conditions change; new requests must be assessed against current information.

## 18. Modifying, extending, and revoking access

An access request does not end when access is granted. Organizations must manage access throughout its lifecycle.

### Extensions

Temporary access may only be extended if the need persists and authorized approvers re-approve. Record the reason, new duration, and evaluate whether to transition to a standard role.

### Adjustments

When changing scope or permission levels, create a modification request or update an active workflow. Do not alter entitlements directly without a decision and audit trail.

### Revocation

Revocation may be triggered by:

- Employee resignation or contract termination.
- Role or organizational unit transfer.
- Completion of a temporary assignment.
- Vendor staff change or service termination.
- Access no longer needed.
- Policy violation or security incident.
- Resource owner request.

### Verifying revocation

Confirm permissions are removed across all relevant layers: applications, groups, systems, APIs, VPNs, privileged accounts, tokens, and inherited permissions. Disabling an account in one system does not guarantee permissions in other systems are revoked.

## 19. Alignment with Joiner–Mover–Leaver

Joiner–Mover–Leaver (JML) is the lifecycle management model driven by personnel events.

| Event | IAM action | Risks to control |
|---|---|---|
| Joiner – joining the organization | Create identity, accounts, and assign role per duties | Provisioning wrong person, early activation, or over-provisioning |
| Mover – changing roles | Review old access, revoke, and grant new access | Privilege creep and SoD conflicts |
| Leaver – leaving the organization | Disable identity, revoke access and credentials | Lingering accounts after relationship ends |

### Event sources

HR systems, contract management, or vendor workflows can generate JML events. Verify data sources, effective timestamps, and handling of urgent changes.

### Urgent leaver revocation

For high-risk terminations, the organization may need to revoke access at an exact designated time in coordination with security, HR, and legal. Execution must ensure proper authority and evidence retention.

## 20. Context-based access control

Some access must be decided based on conditions at access time, rather than static roles alone.

### Applicable conditions

- Device trust posture.
- Access location or network.
- Time and working hours.
- Resource sensitivity.
- MFA or step-up authentication status.
- Session risk posture.
- Requested data type and action.
- Employment or contract status.

### Conditional access

Conditional access can require MFA, restrict devices, block risky locations, or prompt re-authentication before sensitive operations. Conditions must be transparent, tested, and have appropriate exception handling.

### Dynamic policies do not replace access governance

Context-based policies reduce session risk, but they do not replace determining whether a user holds a valid entitlement. Users without authorized entitlements must still be denied even from trusted devices and locations.

## 21. End-to-end access request workflow

A reference workflow can be implemented in twelve steps.

### Step 1: Request initiation

The requester or JML workflow initiates a request specifying identity, resource, permissions, purpose, and duration.

### Step 2: Identity and status verification

Cross-check HR, contract, or identity systems; verify the beneficiary and sponsor if a third party.

### Step 3: Access scope definition

Select specific roles or entitlements; constrain data, environment, operations, and duration.

### Step 4: Risk assessment

Evaluate sensitivity, privileges, SoD, obligations, and existing permissions.

### Step 5: Approval routing determination

Select approvers based on resource owner, risk level, and authority matrix.

### Step 6: Approval or rejection

Authorized personnel review need, risk, conditions, and duration; record the decision.

### Step 7: Pre-provisioning condition checks

Verify MFA, device posture, PAM, training, security agreements, or other applicable conditions.

### Step 8: Provisioning

IAM or technical owners execute provisioning strictly per the approved decision.

### Step 9: Outcome verification

Reconcile actual system permissions against the request; verify scope and duration.

### Step 10: Notification and evidence retention

Notify stakeholders of the outcome; retain approvals, logs, and link to request ID.

### Step 11: Review and expiration

Include access in access review cycles; automatically revoke temporary access upon expiration.

### Step 12: Adjustment or revocation

When duties change or end, execute mover/leaver workflows and verify permissions are removed.

### Process flow

~~~text
Initiate access request
          |
          v
Verify identity and purpose
          |
          v
Define entitlement and scope
          |
          v
Assess risk / SoD / duration
          |
          v
Approve with proper authority
          |
          v
Check security conditions
          |
          v
Provision and verify
          |
          v
Retain evidence, review, expire
          |
          v
Adjust or revoke
~~~

## 22. Evidence and traceability

An access request control is auditable only when records demonstrate the full chain of decisions and actions.

### Required evidence

- Request content and request ID.
- Requester and beneficiary identities.
- Business purpose and scope.
- Requested role or permissions.
- Conflict and risk check results.
- Approval, rejection, or conditions.
- Provisioner identity and timestamp.
- Logs or reports of actual permissions.
- Verification results.
- Expiration date and revocation evidence.
- Exceptions, extensions, and related decisions.

### Integrity and retention

Evidence must capture source, timestamp, and actor. Permissions to edit or delete records must be restricted. Retention periods are defined by policy, obligations, and audit needs; do not default to keeping all data indefinitely.

### Do not rely solely on screenshots

Screenshots can supplement illustration but rarely suffice to prove source, history, or complete scope. Retain traceable tickets, system logs, entitlement exports, and approval records.

## 23. Access review and certification

Access review evaluates already-granted permissions to determine whether they remain appropriate. It acts as a detective control complementing access requests.

### Objectives

- Verify access remains aligned with duties.
- Detect excessive or unused permissions.
- Identify ownerless accounts.
- Detect SoD conflicts.
- Check overdue temporary access.
- Verify vendor and service account access.

### Reviewer roles

Managers confirm employee need; application or data owners confirm resource permissions; IAM provides data; information security or internal control supports sensitive privileges.

### Reviews must drive action

If a reviewer marks access as "no longer needed," a revocation task must be created, SLAs tracked, and actual permission removal verified. Simply logging a decision without executing revocation fails to complete the control.

## 24. Exceptions and risk acceptance

Some needs may not fit standard roles cleanly. Exceptions must be evaluated under control.

### Exception record

- Request or permissions deviating from standards.
- Justification and business need.
- Scope and duration.
- Resulting risks and conflicts.
- Compensating controls.
- Risk owner.
- Authorized approver.
- Review date and termination conditions.

### Principles

- Prioritize redesigning access over granting exceptions.
- Do not accept exceptions beyond authority limits.
- Do not use risk acceptance to waive legal or contractual obligations.
- Enforce time limits and periodic reviews.
- Revoke exceptions when the need ends.
- Monitor exception volume and trends.

### Compensating controls

These may include session monitoring, independent review, transaction limits, dual control, anomaly alerts, or separating privileges at another step. Controls must genuinely reduce risk and produce operational evidence.

## 25. Access request effectiveness metrics

Metrics should reflect speed, quality, control coverage, and risk.

| Metric | Meaning | Notes |
|---|---|---|
| Average turnaround time | Workflow efficiency | Break down by permission type and risk level |
| First-time-right request rate | Form and guidance quality | Do not encourage rubber-stamp approvals |
| Valid approval compliance rate | Process adherence | Check approver authority and timing |
| Provisioning accuracy rate | Provisioning quality | Reconcile against actual entitlements |
| On-time temporary access revocation rate | Expiration management effectiveness | Include inherited permissions |
| Standing privileged access count | Privileged exposure level | Analyze need and JIT feasibility |
| Unresolved SoD conflict count | Segregation of duties risk | Track aging backlog |
| Rejection rate | Request or control quality | Analyze root causes; do not optimize purely to lower rate |
| Ownerless account rate | Identity governance quality | Prioritize investigation and remediation |
| Leaver revocation turnaround time | Timely access reduction | Measure against effective dates and obligations |
| Access review completion rate | Review coverage | Track post-review revocation actions |
| Out-of-workflow permission changes | Uncontrolled change level | Reconcile system logs against tickets |

### Leading and lagging indicators

Leading indicators include requests lacking expiration dates, accounts with expiring contracts lacking offboarding plans, or unreviewed privileged access. Lagging indicators include unauthorized access, realized permission conflicts, or audit findings caused by improper provisioning.

Do not optimize solely for turnaround speed. A fast workflow that grants erroneous access or bypasses approvals increases risk.

## 26. Roles and responsibilities

| Role | Typical responsibilities |
|---|---|
| Requester | Create request and provide justification, scope, and duration |
| Beneficiary | Use permissions appropriately and protect credentials |
| Line manager | Confirm personnel duties and business need |
| Resource/data owner | Decide access permissions to in-scope resources or data |
| IAM team | Operate workflows, provisioning, reconciliation, and retain evidence |
| CISO/Information Security | Define security requirements, review sensitive access, and monitor |
| Risk owner | Assess and accept residual risk within authority |
| HR/vendor manager | Provide personnel events, contracts, and relationship status |
| Application/system owner | Maintain roles, entitlements, and technical permissions |
| Internal audit | Independently evaluate control design and effectiveness |

### Illustrative RACI

RACI stands for Responsible (executes), Accountable (ultimately answerable), Consulted (provides input), and Informed (kept updated).

| Activity | Requester/Manager | Resource owner | IAM team | InfoSec/Risk | HR/Vendor manager |
|---|---|---|---|---|---|
| Create request | R | I | C | I | C |
| Confirm business need | A/R | C | I | I | C |
| Approve resource access | C | A/R | I | C | I |
| Review risk/SoD | C | C | R | A/C | I |
| Provision access | I | C | A/R | C | I |
| Post-provisioning verification | C | A/C | R | C | I |
| Revoke upon leaver | I | C | R | C | A/R |
| Periodic review | R | A/R | C | C | C |

The matrix must be tailored to organizational structure and delegation of authority. Sensitive privileges may require multiple independent approvers.

## 27. Practical example: ERP access provisioning

### Context

A new hire joins the finance department and needs to use the ERP to view accounts payable/receivable reports. The system has distinct roles for reading reports, creating transactions, approving payments, and administration.

### Initiation

The manager submits a request for the employee specifying duties, required reports, data organizational unit, and start date. The request selects the read-only debt/receivables report role, without requesting transaction creation or payment approval rights.

### Assessment

The ERP owner confirms the role has the right scope. IAM checks the user's existing permissions and SoD conflicts. The manager confirms business need; the data owner approves access scope.

### Provisioning and verification

IAM assigns the approved role, verifies the account, and confirms the user can view only data belonging to the authorized unit. The ticket records the provisioner, timestamp, and actual permissions.

### Review

When the employee transfers to another department, a mover event triggers a review. The old receivables-reading access is revoked if no longer needed; new permissions are requested based on new duties.

This example demonstrates that access requests must pinpoint the right role and data scope while checking existing permissions to avoid privilege accumulation.

## 28. Practical example: Emergency administrative access

### Context

An incident disrupts the authentication service. The operations team needs administrative privileges to restore service while standard administrative accounts are unusable.

### Activation

The shift lead confirms the situation meets break-glass criteria, creates an emergency record, and obtains approval via the authorized mechanism. The request specifies the system, operational scope, and expected duration.

### Usage

Authorized personnel retrieve credentials from a secure vault, authenticate strongly where possible, and perform actions within a monitored session. Activities are logged and alerted to accountable parties.

### Post-event review

Once service is restored, access is revoked or the account is re-locked, and secrets are rotated per procedure. The team reviews logs, verifies changes, and records justifications and lessons learned. If access was used outside scope, escalate to incident or investigation procedures.

## 29. Integrating access requests with governance systems

IAM workflows must ingest from and send data to related systems to keep information current.

### HRIS and contract management

Ingest joiner, mover, leaver events, and vendor statuses. Validate data sources and effective dates to avoid premature provisioning or delayed revocation.

### ITSM and change management

Link access requests with service or change tickets. Deployment access requires scope, duration, and post-change verification.

### CMDB and inventory

Identify owners, criticality, and environments of resources. Ownerless resources must be remediated before granting sensitive access.

### GRC and risk register

Link requests with risks, SoD, exceptions, acceptances, and remediation actions. Access exceeding risk appetite must be escalated.

### SIEM, PAM, and monitoring tools

Transmit logs for requests, approvals, provisioning, privileged sessions, and revocation. Alert on out-of-workflow changes or anomalous activities.

### Vendor management

Link third-party access with contracts, sponsors, services, and end dates. When contracts or personnel change, workflows must trigger access reviews.

## 30. Common mistakes

- **Generic requests:** failing to specify duties, resources, or scope.
- **Self-approval by requesters:** eliminating independent control.
- **Managers approving everything:** approvers lacking knowledge of permissions or resource ownership.
- **Broad provisioning for convenience:** violating least privilege.
- **Checking only newly requested permissions:** ignoring conflicts with existing entitlements.
- **Only adding access on mover events:** creating privilege creep.
- **Time-bound access without expiration:** permissions persisting after tasks end.
- **Skipping provisioning verification:** closing tickets while actual permissions are wrong.
- **Using shared accounts:** preventing attribution to individuals.
- **Ownerless service accounts:** privileges existing without accountability.
- **Neglecting vendor access:** accounts remaining active after contracts end.
- **No post-event review for break-glass:** emergency exceptions becoming blind spots.
- **Review-only access certification:** failing to execute revocations for inappropriate access.
- **Automation based on stale data:** provisioning based on outdated attributes.
- **No evidence retention:** inability to explain who requested, approved, and provisioned.
- **Measuring only speed:** encouraging rapid approvals at the expense of quality and risk.

## 31. Access request checklist

Before approving or provisioning access, verify:

- Identity and beneficiary are verified.
- Business purpose and duties are specifically described.
- Resources and data scope are defined.
- Role or entitlement satisfies least privilege.
- Existing permissions have been checked.
- SoD conflicts have been evaluated.
- Approver holds proper authority.
- Privileged access follows separate approval flows and conditions.
- Temporary access includes an expiration date.
- MFA, PAM, and security conditions are applied as needed.
- Provisioner is identified.
- Actual permissions are verified post-provisioning.
- Evidence and logs are retained and linked to the request ID.
- Access is enrolled in review schedules.
- Processes exist to modify and revoke when the need ends.

## 32. Conclusion

Access requests are the governance mechanism for managing permission change requests by identity, duty, resource, risk, and authority. An effective process verifies the beneficiary, clarifies purpose and scope, selects least privilege, checks conflicts, secures authorized approvals, executes controlled provisioning, and verifies outcomes.

Access must be managed across the entire lifecycle: initial provisioning, role-change adjustments, temporary or emergency grants, reviews, and revocation when no longer needed. Privileged access, service accounts, and third-party access require enhanced controls, time limits, and traceability. When access requests are integrated with JML, risk management, vendor management, and monitoring systems, organizations reduce excessive privileges, curb unauthorized access, and produce reliable IAM governance evidence.

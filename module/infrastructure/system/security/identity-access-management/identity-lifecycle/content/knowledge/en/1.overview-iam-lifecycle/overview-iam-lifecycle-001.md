# What Is IAM?

## 1. Context: Why Do We Need Identity and Access Management?

Imagine an enterprise that uses an HR system, email, source code repositories, a customer relationship management (CRM) tool, an accounting system, and cloud infrastructure. A new employee needs access to the right applications to do their job; when transferring departments, old permissions need to be adjusted; when leaving the company, access must be revoked in a timely manner. At the same time, automated applications and services also need identities to call APIs, read data, or deploy software.

If every system independently creates accounts, decides permissions, and handles offboarding on its own, the enterprise can easily run into the following problems:

- **Under-provisioning or delayed provisioning:** new hires cannot start working because they do not yet have accounts.
- **Over-provisioning:** employees accumulate permissions across multiple positions, exceeding their current needs.
- **Orphan accounts:** a user has left the organization, but their account in a secondary application remains active.
- **Poor traceability:** it is unclear who approved a permission, when it was granted, or who used it.
- **Risks with machine identities:** application tokens or keys persist even after the related system or manager has changed.

**Identity and Access Management (IAM)** is the set of policies, processes, and technologies that help an organization consistently answer: **Who or what is requesting access? How is that identity verified? What can it do to which resources, under what conditions, and for how long? Who is accountable, and can that decision be audited?**

Within the scope of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, IAM is examined across the entire **identity lifecycle**: verification, identity/account creation, access provisioning, role changes, access reviews, and revocation. The focus is on reducing residual access through the **Joiner–Mover–Leaver (JML)** model, combining IdP, SSO, SCIM, RBAC/ABAC, service account management, and auditing.

## 2. What Is IAM and What Entities Does It Manage?

**IAM (Identity and Access Management)** is how an organization controls the lifecycle of **digital identities** and governs access decisions to applications, data, APIs, devices, and infrastructure. IAM is both a technical system and an operational process; buying a centralized login product alone is not enough to have a complete IAM program.

Typical identity types:

| Identity Type | Examples | Management Focus |
| --- | --- | --- |
| **Workforce (internal personnel)** | Employees, interns, administrators | Tied to HR data source, organizational unit, manager, employment status, and JML |
| **Partners / third parties** | Contractors, vendors | Internal sponsor, purpose, expiration date, and scope of accessible resources |
| **Customers (customer identity)** | Application end users | Registration, authentication, data usage consent, privacy protection, and self-service |
| **Machine / workload identities** | Service accounts, workloads, CI/CD, API-calling apps | Owner, least privilege, credential lifecycle, rotation/revocation, and traceability |

Related but distinct concepts:

- **Identity:** a record representing a person or a workload, with an identifier and attributes such as department, job title, contract type, or owning application.
- **Account:** a login object or technical object created in a specific system. **One identity can be linked to multiple accounts**: IdP, CRM, Git, and database accounts.
- **Principal:** the entity that the system is authenticating and evaluating permissions for in a specific request, such as a user, service account, or workload.
- **Resource:** a protected object such as a document, API, database table, repository, or deployment environment.
- **Entitlement:** a granular permission such as `invoice:read`, membership in the `finance-readers` group, or an application administrator role.
- **Role:** a collection of permissions tied to job responsibilities, such as `SupportAgent`, `FinanceViewer`, or `CloudOperator`.

**Distinguishing three core activities:**

| Activity | Question | Example |
| --- | --- | --- |
| **Identification** | Who does the subject claim to be? | Entering a username or presenting a workload identifier |
| **Authentication (AuthN)** | Is there sufficient evidence for the claimed identity? | Authenticating with a passkey, password combined with MFA, or workload certificate |
| **Authorization (AuthZ)** | What actions is the authenticated identity allowed to perform? | A support agent can read customer records but cannot export the entire dataset |

Beyond these three activities, IAM is also responsible for **provisioning/deprovisioning** (granting and revoking accounts/permissions), **governance** (request, approval, and review workflows), and **auditing** (recording, reconciling, and investigating). A user logging in successfully **does not mean** that user is permitted to access every resource.

## 3. Common Components in an IAM Architecture

| Component | Primary Role | Key Takeaway |
| --- | --- | --- |
| **Authoritative source** | Provides events about people or workloads: joining, moving, leaving, manager changes | For employees this is typically HRIS; employment status should not be inferred from recent logins |
| **Directory** | Stores accounts, groups, attributes, and organizational relationships | It is an identity data store; it does not automatically replace the full IAM process |
| **Identity Provider (IdP)** | Authenticates users and issues assertions/tokens under identity federation protocols | For example, using OpenID Connect or SAML in login flows |
| **Single Sign-On (SSO)** | Allows using one authentication session to access multiple connected applications | Reduces login prompts; SSO itself does not guarantee the target account was created or revoked |
| **Multi-Factor Authentication (MFA)** | Requires additional authentication factors; increases resistance to account takeover | Depending on risk context, prioritize phishing-resistant methods for sensitive accounts |
| **Provisioning / SCIM** | Creates, updates, disables accounts and syncs groups/attributes to applications | SCIM is an API standard for identity management; actual capabilities depend on each app |
| **Authorization: RBAC/ABAC** | Determines what a principal is permitted to do with a resource | Access decisions must be enforced at enforcement points such as apps/APIs |
| **IGA (Identity Governance and Administration)** | Governs access requests, approvals, access recertification, and separation of duties policies | Asks “who should have this access and who approved it?” |
| **PAM (Privileged Access Management)** | Controls privileged accounts/permissions, admin sessions, secrets, and time-bound access | A specialized control layer for high-impact privileges |
| **Audit / SIEM** | Collects authentication events, permission changes, sensitive actions, errors, and anomalies | Events must be correlated with identity, actor, and resource for investigation |

Protocol terms that are easily confused:

- **SAML 2.0** and **OpenID Connect (OIDC)** are commonly used for **federated login/SSO**. OIDC builds on OAuth 2.0 to provide identity authentication information.
- **OAuth 2.0** is primarily an **access delegation/authorization** framework for applications/clients accessing protected resources; an OAuth access token should not be treated as proof of user identity without the proper context/protocol.
- **SCIM 2.0** is used for **account and attribute lifecycle management** over an API, such as creating a user, changing a department, or setting `active=false`. SCIM is not a login protocol.
- **RBAC/ABAC** are ways of modeling and evaluating **authorization decisions**, not account synchronization protocols.

Example: An employee logs into the CRM via **SSO through the IdP**, while their CRM account may have been **pre-created via SCIM**. When the employee changes positions, the IAM workflow can update groups via SCIM and **RBAC/ABAC** policies determine which CRM features can be used. Four components solve four related but distinct jobs.

## 4. How Does IAM Operate from the Identity Source to Applications?

In real-world systems, account creation and account usage are two different flows that must share consistent policies.

```mermaid
flowchart TD
    HR["Authoritative source: HRIS / workload owner"] -->|"JML events, attributes"| GOV["IAM / IGA: policies, requests, approvals"]
    GOV -->|"Provision, update, disable"| IDP["Directory / IdP"]
    GOV -->|"SCIM or connector"| APP["SaaS apps / internal systems"]
    IDP -->|"SSO login: OIDC / SAML"| APP
    APP -->|"Permission check: RBAC / ABAC"| DATA["APIs, data, resources"]
    GOV --> AUDIT["Audit logs and evidence"]
    IDP --> AUDIT
    APP --> AUDIT
```

A typical flow:

1. **The identity source emits an event:** HRIS records that an employee has passed verification and reached their effective start date; for workloads, a service management system signals creation or change.
2. **IAM computes required access:** based on role, job group, attributes, and mandatory approvals; avoid using groups where “everyone has admin rights.”
3. **Provisioning to target systems:** IdP, directory, and connectors like SCIM create/update accounts, groups, and permissions; sync errors must be handled.
4. **The user or workload authenticates:** users via IdP/SSO and MFA when required; workloads via appropriate mechanisms such as federated identity or short-lived credentials.
5. **The application enforces authorization:** checks permissions for **each action/resource** rather than only checking that the user is logged in.
6. **Logging, monitoring, and review:** stores permission change history, approvals, access events, and reconciliation results to detect drift.

In practice, some systems do not support SCIM or fine-grained in-app access control. In those cases, custom connectors, admin APIs, or human-executed workflows with result reconciliation are needed. One must never assume that configuring SSO means the entire identity lifecycle is automated.

## 5. Identity Lifecycle: Joiner–Mover–Leaver

The **Joiner–Mover–Leaver (JML)** model describes the major transitions of workforce identities. It is the backbone of **identity lifecycle management**.

| Stage | Trigger Event | IAM Activities | Required Evidence / Outcomes |
| --- | --- | --- | --- |
| **Joiner** | Verified employee or contractor with start date and manager | Create unique identity; assign baseline accounts; grant role-based and approved access; configure MFA | List of granted accounts/permissions, requester and approver, effective timestamp |
| **Mover** | Change of team, title, project, manager, or contract type | **Revoke no-longer-needed permissions**, evaluate conflicts, grant new permissions based on need and duration | Before/after diff; reason for keeping or revoking access; execution result in target apps |
| **Leaver** | Resignation, contract expiration, termination | Block login paths, disable accounts in target systems, revoke sessions/tokens/keys where supported; revoke privileged access, hand over ownership | Timestamp of event receipt and revocation completion; list of systems with errors; ticket closure confirmation |

### 5.1. Joiner: Verify and Grant the Right Initial Access

A secure Joiner process typically follows this order:

1. Validate the identity creation source and key attributes: employee/partner ID, contract type, start date, department, manager. Avoid using email as the sole identifier key because email can change or be reused.
2. Create the identity object and link application accounts to **a stable internal identifier**.
3. Grant minimal **baseline access** for the role. Sensitive or out-of-role permissions require a request, an approver, and an expiration time.
4. Set up authentication methods, MFA, and secure self-recovery mechanisms.
5. Verify provisioning results in target systems; log errors for remediation rather than merely marking “command sent.”

**Example:** A new engineer gets an IdP account, email, and read access to technical documentation. Production deployment access requires a separate approval and may be granted for a short duration. Simply “being an engineer” is not sufficient to receive the highest privileges by default.

### 5.2. Mover: Permissions Must Change with Actual Job Duties

Mover is the main source of **privilege accumulation** if a system only adds new permissions while forgetting to remove old ones.

Suppose employee **An** transfers from Customer Support to Finance:

- **Before the change:** An had permission to view and update customer support tickets.
- **After the change:** An needs to view payment reports, but no longer needs permission to edit support tickets.
- **Right handling:** IAM compares the old entitlement set and the target entitlement set, revokes ticket-editing permissions, grants report-viewing permissions after approval, and checks for separation of duties conflicts if financial permissions are sensitive.
- **Wrong handling:** Keeping support permissions intact and adding all Finance team permissions, leaving An able to access data outside their responsibilities.

If a handover period is needed, the exception to retain old permissions must have a **reason, owner, expiration time, and automatic revocation mechanism**. When a role changes, old permissions must be re-evaluated even if the IdP account remains the same.

### 5.3. Leaver: Verified Revocation, Not Just Disabling One Account

Stopping a user from logging in at the IdP is an important step, but it is not sufficient in every architecture. Some applications maintain local accounts, active sessions, API keys, or independent tokens.

A Leaver process needs to address the following layers:

1. **Block future access:** disable the identity in the IdP/directory at the effective time; apply emergency policies for high-risk cases.
2. **Revoke at target applications:** send deprovision or disable commands via SCIM/connector/API; verify the target system applied the change.
3. **Eliminate existing access:** revoke sessions and refresh tokens if supported by the platform; handle SSH keys, personal access tokens, individually issued credentials, and dependent integrations.
4. **Handle ownership:** transfer ownership of repositories, scheduled jobs, cloud resources, workflows, and service accounts managed by the departing user.
5. **Preserve evidence:** record when the event was received, when each system completed revocation, any errors/pending items, and the accountable person.

**Disabling an account** must not be conflated with **deleting data**. An organization may need to retain records, logs, and documents under retention policies while completely blocking access for the departed identity.

```mermaid
flowchart LR
    J["Joiner: Create identity, grant baseline access"] --> M["Mover: Compare permissions and adjust"]
    M --> L["Leaver: Lock, revoke, verify"]
    J --> R["Periodic review / detect excess permissions"]
    M --> R
    R --> M
    L --> V["Target system reconciliation and audit"]
```

## 6. How Does IAM Decide Access with RBAC and ABAC?

### RBAC – Role-Based Access Control

**RBAC** assigns permissions to **roles**, and then assigns users or workloads to roles. Instead of granting `invoice:read` to each employee individually, the system assigns that permission to the `FinanceViewer` role and grants the role to eligible users.

| Example Role | Illustrative Permissions | Not Permitted |
| --- | --- | --- |
| `SupportAgent` | Read and update assigned tickets | View payroll |
| `FinanceViewer` | Read financial reports within assigned scope | Approve payments |
| `FinanceApprover` | Approve transactions within assigned limits | Create and self-approve the same transaction if violating SoD |

RBAC is easy to explain and review, but it can lead to **role explosion** if a separate role is created for every combination of department, region, project, and status.

### ABAC – Attribute-Based Access Control

**ABAC** evaluates policies based on **attributes of the subject, resource, action, and context**: department, document owner, data sensitivity, environment, time, device posture, or authentication level.

Illustrative rule example, **not the syntax of a specific policy engine**:

```text
ALLOW invoice.read WHEN
    subject.department == "Finance"
    AND subject.employmentStatus == "active"
    AND resource.classification IN ["internal", "finance"]
    AND subject.region == resource.region
    AND session.mfaSatisfied == true
OTHERWISE DENY
```

ABAC is more flexible when resources have contextual constraints; in return, decision quality depends on the **reliability and freshness of attributes** and the ability to test policies. Many systems combine RBAC to grant baseline permissions and ABAC to constrain access at request time.

**Foundational rule:** successful authentication is not authorization; applications/APIs must check permissions on every sensitive action. Policies should enforce **deny by default** when no matching allow rule exists.

## 7. SCIM, SSO, and Lifecycle State Synchronization

Consider an employee leaving the company. Three distinct operations may occur:

1. **The IdP locks the identity** to block the next authentication attempt.
2. **SCIM/connector sets the application account to inactive** to block independent application accounts.
3. **The application terminates currently valid sessions/tokens** according to system capabilities and policy.

A SCIM 2.0 request to disable a user might look like this (path and ID are illustrative only):

```http
PATCH /scim/v2/Users/2819c223-7f76-453a-919d-413861904646 HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <redacted>

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

`active: false` indicates the user account is disabled under the SCIM model. However, target applications vary in sync latency, behavior toward existing sessions, and level of support for group updates. Therefore, **sending a successful request is not enough**: target state must be read back, errors must be monitored, and reconciliation must be in place.

A good synchronization design requires:

- **Clear source of truth:** define which system is authoritative for employment status, department, and manager; avoid circular sync loops that cause overwrites.
- **Stable identifiers:** use an internal ID mapped to the application ID, handling email/name changes without creating duplicate identities.
- **Safe repeated execution (idempotency):** reprocessing the same event must not create extra accounts or grant unintended permissions.
- **Retries and error queues:** network failures, API rate limits, or revoked connector permissions must generate actionable signals and controlled retries.
- **Reconciliation:** periodically compare expected accounts/permissions with actual state; detect orphan accounts and drift.
- **Risk-prioritized synchronization:** Leaver events or privileged access revocations need appropriate processing time targets and alerts.

## 8. Managing Service Accounts and Workload Identities

IAM also applies to **non-human identities**. Examples include CI/CD pipelines reading artifacts, services calling databases, or applications needing access to object storage.

For service accounts, the question “which employee owns this account?” is often hard to answer if the organization does not establish rules at creation time. Shared accounts, non-expiring credentials, and overly broad permissions create residual access even after the associated employees have left.

Design rules:

- Each workload/service account must have a clear **purpose, owner, associated system, and review schedule**; avoid sharing a single account across multiple applications.
- Grant only the necessary scope of permissions to specific resources; isolate by environment (development, staging, production).
- Prefer **workload identity/federation and short-lived credentials** over long-lived static keys when supported by the infrastructure; store secrets in a proper secret management system.
- Establish mechanisms to **rotate, expire, and revoke**, along with an ownership transfer process when teams or maintainers change.
- Log the activity of each workload; avoid shared credentials that make it impossible to distinguish which application performed an action.

Workload identities have a lifecycle similar to JML: **created upon deployment**, **adjusted when system scope changes**, and **revoked upon decommissioning**. Machine lifecycles do not necessarily tie to HRIS; the authoritative source can be a service registry, deployment platform, or application owner.

## 9. Access Governance, Auditing, and Security Principles

IAM is effective when **access decisions are governed**, **actions are actually enforced**, and **outcomes are provable**.

### Core Controls

- **Least privilege:** grant only the permissions needed for the current task, favoring narrow and time-bound access.
- **Separation of duties (SoD):** prevent conflicting permission combinations, such as the same person both creating and self-approving a critical expenditure.
- **Just-in-time (JIT) access:** sensitive permissions can be granted when there is an actual need and automatically expire after the approved period.
- **Access review / recertification:** managers, resource owners, or application owners periodically confirm who still needs access; review outcomes must result in actual changes.
- **Privileged access control:** strong authentication, controlled access, logging, and session review for privileged access where appropriate.
- **Break-glass access:** controlled emergency accounts/mechanisms with an owner, alerts, testing, and post-use audit.
- **Continuous monitoring:** alert on anomalous admin grants, suspicious logins, ownerless accounts, or prolonged deprovisioning failures.

### What Should Be Logged?

To investigate a permission change, logs must minimally capture **who performed the action**, **the affected identity**, **the resource/entitlement**, **the action**, **timestamp**, **outcome**, **request/approval source**, and a **correlation ID** if available. Example:

```json
{
  "eventType": "entitlement.revoked",
  "time": "2026-11-23T07:00:00Z",
  "actor": "iam-automation",
  "subjectId": "person-1042",
  "targetSystem": "crm",
  "entitlement": "support.ticket.update",
  "reason": "department-transfer",
  "requestId": "jml-event-873",
  "result": "success"
}
```

This is an illustrative log; the actual schema depends on the platform. Logs must be protected against unauthorized modification, have an appropriate retention period, and **never store passwords, access tokens, or secrets in plaintext**.

### How to Measure Operational Maturity

The following metrics can be tracked, segmented by system sensitivity:

| Metric | Interpretation |
| --- | --- |
| **Joiner completion time** | From when a valid event takes effect until baseline accounts/permissions are ready |
| **Leaver revocation time** | From the departure event until each target system confirms access is blocked |
| **Provisioning/deprovisioning success rate** | Number of changes confirmed by target systems divided by total changes required |
| **Orphan accounts / residual access count** | Accounts without a valid identity/owner, or permissions exceeding the target entitlement set |
| **Access review completion rate** | Permissions decided upon by accountable owners where revocation requests have been executed |
| **Overdue privileged exceptions count** | Emergency/out-of-role permissions not revoked by their deadline |

There is no single time threshold that fits every organization. Service targets (SLA/SLO) should be established based on risk, identity type, and the requirements of each system.

## 10. Common Mistakes

| Misconception or Flawed Implementation | Why It Is Dangerous | Remediation |
| --- | --- | --- |
| “Having SSO means we have complete IAM” | SSO centralizes authentication but does not guarantee account creation/revocation or per-app access governance | Add provisioning, authorization, review, and audit |
| “Locking the IdP revokes all access” | Old sessions, local accounts, tokens, or API keys may remain valid | Disable targets, revoke credentials, and verify state |
| “Mover only needs adding new permissions” | Permissions accumulate across roles, increasing the risk of out-of-scope access | Compare old and new entitlement sets; revoke no-longer-valid access |
| “One email always equals one identity” | Emails can change or be reused, causing account mismatches | Use stable identifiers mapped to target system IDs |
| “SCIM returned success so the app is secure” | Actual state, groups, and sessions may not have updated as expected | Verify results, retry, reconcile, and track exceptions |
| “Service accounts do not need owners” | Credentials can exist forever and are hard to revoke when apps are retired | Mandate ownership, expiry/rotation, and decommission workflows |
| “Access reviews just mean exporting a report” | Flagged inappropriate permissions still persist in target systems | Tie review decisions to revocation requests and execution evidence |

## 11. End-to-End Example: One Identity Through Three Stages

Suppose **Minh** is hired as an application engineer, later transfers to the operations team, and eventually ends their contract.

**Upon joining (Joiner):**

- HRIS confirms start date and employee ID; IAM creates an identity linked to the IdP.
- The system provisions email, documentation repository, and repository read access per the engineering group; production access is not granted automatically.
- When production inspection is needed, Minh submits a request and receives time-limited log-read access after approval.

**Upon changing teams (Mover):**

- HRIS updates the department; IAM computes the target entitlement set for the operations team.
- Repository permissions from the previous team are reviewed and revoked if no longer needed.
- New operations permissions are approved; special privileges remain time-bound, logged, and subject to SoD checks.
- Permission synchronization to applications is verified against actual state rather than relying solely on commands sent.

**Upon leaving the organization (Leaver):**

- At the effective time, the IdP blocks login; connectors disable application accounts.
- Sessions, tokens, and keys owned by Minh are reviewed and revoked according to each system's capabilities.
- If Minh previously owned a service account used for a pipeline, the manager must transfer ownership, evaluate credential rotation, or disable the service account if no longer needed.
- Reconciliation reports show which systems completed revocation and which require error handling.

This example shows that IAM's goal does not stop at “Can Minh log in?”, but also includes **why Minh has access, whether it is still appropriate, who approved it, when it expires, and which system actually revoked it**.

## 12. Self-Check for an IAM Process

When evaluating an application or a new integration into an identity management system, verify in sequence:

1. **Identity source:** Which authoritative source is the identity/account linked to? Who is the owner?
2. **Joiner:** Who approves initial permissions? Are there any default permissions exceeding actual needs?
3. **Login:** Does the application use IdP/SSO or separate accounts? Where are MFA and session policies handled?
4. **Authorization:** Does the application enforce RBAC, ABAC, or another model? Are permissions checked at the API?
5. **Role changes:** How does the system update and **revoke** old permissions? Do exceptions have expiration dates?
6. **Offboarding:** How are IdP lockouts, app deprovisioning, session/token invalidation, and service account handling verified?
7. **Operations:** Are there retries, reconciliation, error alerts, residual access reports, and audit logs?

### Key Takeaways

**IAM manages who/what can access which resources, under what conditions, and at which stage of the lifecycle.** IdP and SSO handle most of the authentication experience; SCIM/connectors support account synchronization; RBAC/ABAC make authorization decisions; IGA, PAM, and auditing ensure those decisions are governed and verifiable. With Joiner–Mover–Leaver, the critical evaluation standard is **granting the right access when needed, adjusting access upon role changes, and revoking with verification when access is no longer valid**.

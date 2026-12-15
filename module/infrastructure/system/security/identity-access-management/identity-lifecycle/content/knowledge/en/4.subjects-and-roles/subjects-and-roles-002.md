# User in IAM: User Identity, Accounts, and Access Permissions

> **Chapter: Subjects and Roles.** In Identity and Access Management (IAM), a **User** is a user object that a system recognizes and manages for authentication, authorization, activity tracking, and access lifecycle handling. This lesson focuses on the User model in an identity lifecycle management system following **Joiner–Mover–Leaver (JML)**; how a User relates to IdP, SSO, SCIM, RBAC/ABAC, and accounts in target applications.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **User** in IAM and distinguish between a real person, an identity, an account, an access subject, and a role.
2. Identify the essential attributes and states of a User object; use stable identifiers when linking across multiple systems.
3. Describe the User journey in **Joiner–Mover–Leaver**, from verification and account creation to permission changes and access termination.
4. Distinguish authentication via IdP/SSO from User provisioning via SCIM and authorization inside an application.
5. Apply RBAC/ABAC and the principle of least privilege to limit residual access, while keeping User changes auditable.

## 1. What Is a User?

In the context of identity management, a **User** is typically a representation of a person using the system: an employee, contractor, partner, customer, or administrator. Depending on the product, the term User may refer to an **identity record** in an IdP, an **application account**, or a type of **principal** recognized by an access mechanism.

Because this terminology varies across products, when designing IAM you must clearly ask: **Which system does the User belong to, who does it represent, who is the authoritative data source, and what operations can that User perform?**

For example, employee Mai may exist simultaneously in the following forms:

- An employee profile in HR containing employee ID, department, start date, and contract end date.
- A User identity in the **Identity Provider (IdP)** with login credentials and attributes used for authentication.
- A User in the CRM linked to the IdP identity, but with specific permissions on customers and tickets.
- An account in the source code management tool with permissions by project and development team.

These are not necessarily four different people or four different business identities. They can be **different records/accounts representing the same person**. IAM's job is to link those representations accurately, maintain accurate state, and prevent old permissions from persisting beyond their intended purpose.

### How Does User Differ from Related Concepts?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Person / human** | A real-world human being; may not yet have any system account. | Mai has been hired but has not yet been provisioned an account. |
| **Identity** | A set of identifiers and attributes representing an entity within a trust boundary. | Employee identity with HR code and department. |
| **User** | A user object managed or granted access by a system. | Mai's User in the IdP or CRM. |
| **Account** | A login or usage record in a specific system. | Mai's CRM, email, or Git account. |
| **Principal / subject** | The entity recognized by the security system during access checks. | Subject extracted from a verified token. |
| **Credential** | Evidence used to authenticate a subject. | Passkey, password, key, or certificate. |
| **Role** | A group of permissions tied to a duty or responsibility. | SupportAgent, BillingViewer. |
| **Permission / entitlement** | The ability to perform an operation or an assigned right. | Read ticket, manage group, view invoice. |
| **Session / token** | Time-bound authentication or authorization state/evidence. | SSO login session, API access token. |

**A User is not synonymous with a Role.** A User is an object that can be assigned roles; a role is a way of organizing permissions. Nor should a User be conflated with credentials: changing a password does not create a new person; deleting a CRM account does not mean the employee profile in HR must be deleted.

## 2. Modeling Users and Attributes

A User model for IAM typically requires the following attribute groups:

| Attribute Group | Example | Purpose |
| --- | --- | --- |
| **Internal identifier** | userId, subjectId | Stable reference to a record within a system. |
| **Source linkage** | employeeId, externalId, issuer + subject | Link the right person across HR, IdP, and applications; support reconciliation. |
| **Display name / label** | displayName, preferredName | Display to users and administrators; may change over time. |
| **Contact details** | email, phone | Send notifications or support business workflows; not automatically an immutable identifier key. |
| **Organizational info** | department, jobTitle, manager, contractType | Compute permissions aligned with roles and policies. |
| **Lifecycle state** | pending, active, suspended, terminated | Determine whether access should be created, maintained, or revoked. |
| **Control metadata** | owner, approvedRoles, accessEndAt | Indicate who is accountable, which roles are approved, and until when they are valid. |
| **Operational evidence** | createdAt, updatedAt, lastReconciledAt | Support traceability, auditing, and detecting synchronization failures. |

This is a **conceptual model**, not a mandatory schema for every IdP. In practice, attributes may be split across the HR system, IdP, entitlement governance service, and applications; some fields may not exist or may have different names.

### Distinguishing Stable Identifiers from Mutable Attributes

Key principle: **do not link identities using only name or email**.

For example, Mai changes her surname after marriage, transfers departments, or the company changes its email domain. If systems link Users by email, this change can create duplicate accounts, break necessary access, link the wrong person, or leave old accounts behind. Use a stable identifier key issued by an authoritative source, combined with an account mapping table across systems.

In multi-tenant environments, the same identifier string may appear in different tenants. Systems must consider **namespace/tenant and issuer** alongside the identifier rather than assuming a username is globally unique.

### Example Business-Layer User Model

The JSON example below **only illustrates an internal model**, not a standard SCIM or OIDC payload:

~~~json
{
  "identityId": "id-73a1",
  "source": {
    "system": "HR",
    "personId": "EMP-1025"
  },
  "displayName": "Mai Nguyen",
  "primaryEmail": "mai.nguyen@example.org",
  "employmentStatus": "ACTIVE",
  "department": "CUSTOMER_SUPPORT",
  "access": {
    "desiredRoles": ["SupportAgent"],
    "validUntil": null
  },
  "accounts": [
    {
      "system": "CORPORATE_IDP",
      "localUserId": "usr-0193",
      "state": "ENABLED"
    },
    {
      "system": "CRM",
      "localUserId": "crm-884",
      "state": "ENABLED"
    }
  ]
}
~~~

In this example, **identityId** identifies the internal identity, **source.personId** is the key from HR, and **localUserId** is the ID in each target system. Grouping accounts under identityId helps IAM know which accounts must be updated when a User changes roles or leaves.

## 3. Users and Roles in an Access Request

A typical application must handle two independent concerns:

1. **Authentication:** Proving that the request comes from a valid User or principal. The IdP can provide authentication information via SSO/OIDC/SAML.
2. **Authorization:** Deciding **which action on which resource under which conditions** that User may perform. This mechanism usually resides in the application, API gateway, and/or policy service.

One way to model the decision:

**Allow access = Valid User + granted action + resource within scope + policy conditions satisfied.**

### RBAC: Role-Based Access

**Role-Based Access Control (RBAC)** assigns roles to Users, and roles contain the permissions required for the job:

| User / Task Type | Illustrative Role | Granted Actions | Constraints |
| --- | --- | --- | --- |
| Customer support staff | SupportAgent | Read and update tickets | Tickets belonging to assigned tenant/team |
| Support team lead | SupportLead | Assign tickets, view team reports | Within the managed team scope |
| Accounting staff | InvoiceReader | View invoices | Granted business unit, period, and dataset |
| Auditor | AccessAuditor | Read grant/revocation history | Not automatically allowed to modify IAM policies |

In practice, a User may hold multiple roles. What matters is that the combined permission set still satisfies **least privilege**, **Separation of Duties (SoD)**, and data boundaries.

### ABAC: Attribute- and Context-Based Access

**Attribute-Based Access Control (ABAC)** also evaluates attributes of the User, resource, and environment, such as department, tenantId, contract status, authentication level, or data classification.

The following illustrative rule is not a specific product's policy language:

~~~text
ALLOW "ticket.update" IF
    user.active = true
    AND user.roles contains "SupportAgent"
    AND user.tenantId = ticket.tenantId
    AND user.teamId = ticket.assignedTeamId
    AND session.assuranceLevel >= requiredAssurance
ELSE DENY
~~~

RBAC answers "What kind of functionality is the User granted?", while ABAC helps answer "**On which object, when, and under what conditions** may the User use that functionality?". The two models can be combined.

> **Implementation warning:** A valid token or role-based permission is not enough to access a specific tenant's data. Applications must enforce server-side authorization checks for each sensitive action to prevent horizontal object access bugs such as viewing or modifying another User's data.

## 4. User Lifecycle under Joiner–Mover–Leaver

IAM manages a User as an object **with states and state-transition events**, tied to employment relationships, contracts, access permissions, and the status of linked accounts.

~~~mermaid
flowchart TD
    S["Authoritative source<br/>HR / partner management"] --> E{"User event"}
    E --> J["Joiner<br/>Verify, link identity, create account"]
    E --> M["Mover<br/>Recompute access on role/scope change"]
    E --> L["Leaver<br/>Revoke when access need ends"]
    J --> D["Desired permission set<br/>Role + Attribute + Approval"]
    M --> D
    L --> O["No permissions remaining per policy"]
    D --> P["IdP / SCIM / connector / application"]
    O --> P
    P --> R["Reconcile actual accounts, groups,<br/>permissions, sessions, and credentials"]
    R --> A["Audit, alert on drift, handle errors"]
~~~

### Joiner: When a Person Becomes a System User

Suppose Mai has been hired into the customer support department:

1. **Verify and approve identity:** HR or an authorized source confirms the profile, start date, employee ID, and department.
2. **Identity matching:** IAM checks whether Mai already has a profile from a prior contract to avoid creating two Users for the same person.
3. **Create User in IdP:** Issue identifier, configure authentication method and MFA per policy.
4. **Compute initial access:** Assign baseline roles needed and record sensitive permissions that require separate approval.
5. **Provisioning:** Create the User in CRM or other applications via SCIM/API/connector if available.
6. **Reconciliation:** Verify that the actual account and permissions are ready at the right time, for the right person, and within the right scope.

### Mover: When the User Is the Same Person but Permissions Must Change

Mai transfers from customer support to accounting. **The identity and HR source ID remain linked to the same person**, but the permission set must be recomputed:

- Revoke SupportAgent and support groups/permissions that are no longer valid.
- Retain general permissions allowed to continue.
- Grant InvoiceReader after the required approval workflow.
- Update department, manager, tenant/scope, and attributes affecting ABAC.
- Check credentials, tokens, sessions, and local permissions that still retain old access.

This is where **privilege accumulation** easily occurs: the system only adds the accounting role without removing the support role. **Desired permissions** must be compared against **actual permissions** to ensure the role transfer is complete.

### Leaver: When the User Should No Longer Have Access

When Mai leaves the company or her contract expires:

1. Receive the event and effective time from the authoritative source.
2. Disable or revoke authentication capability per workflow; handle active sessions/tokens when supported by the system.
3. Remove assigned roles, groups, and permissions in the IdP and target systems.
4. Disable related accounts, local credentials, API keys, or direct access channels.
5. Verify at actual applications; handle synchronization errors and store evidence.
6. Retain audit data or business records per policy; do not delete audit trails simply because the User left the organization.

**Disabling a User in the IdP does not automatically terminate all access.** An already issued token that has not expired, a local account, or an API key may still be accepted by the target application. The User lifecycle is only well managed when these access paths are identified and handled according to technical capability, with timelines and verified status.

### User Status Is Not Uniform Across Systems

An organization may use states such as **PENDING, ACTIVE, SUSPENDED, TERMINATED** in internal workflows. However:

- HR status **ACTIVE** does not prove a CRM account has been created.
- IdP account status **DISABLED** does not prove all application access sessions have expired.
- The **active** field in a SCIM record reflects the account's status according to how the target application implements it; do not equate it with completely deleting the User or revoking all sessions/tokens.
- Physically **deleting** a User from a system can differ from **disabling** or **deprovisioning** access; the choice also depends on retention, recovery, and audit requirements.

## 5. User Between IdP, SSO, and SCIM

To clearly understand a User's path, separate **sign-in**, **account provisioning**, and **permission enforcement**.

| Component | What It Handles for the User | What Should Not Be Assumed |
| --- | --- | --- |
| **Identity Provider (IdP)** | Stores or links identity, authenticates the User, issues login evidence. | That all business permissions of the User live in the IdP. |
| **SSO (Single Sign-On)** | Allows the User to access multiple connected applications after an appropriate authentication flow. | That every application automatically creates accounts or revokes permissions when User status changes. |
| **OIDC / SAML** | Exchanges authentication/identity information between trusting parties per protocol. | That an ID token or assertion automatically grants permission to read all data. |
| **SCIM** | Standard API for managing users and groups in target applications: create, read, update, disable as supported. | That it performs SSO or forces all existing sessions to expire. |
| **RBAC / ABAC** | Evaluates what permissions the User has on specific resources and conditions. | That merely having the User logged in allows every API to execute. |
| **Audit / IGA** | Tracks requests, approvals, grants, changes, and access reviews. | That a "command sent" record means the target system has completed the change. |

### User Resource in SCIM

**SCIM (System for Cross-domain Identity Management)** provides a User and Group resource model along with an API mechanism for provisioning. The simple example below illustrates several common attributes of a **SCIM User**:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User"
  ],
  "id": "d5a8f0d1",
  "externalId": "EMP-1025",
  "userName": "mai.nguyen@example.org",
  "displayName": "Mai Nguyen",
  "active": true,
  "emails": [
    {
      "value": "mai.nguyen@example.org",
      "primary": true
    }
  ]
}
~~~

Several points to distinguish:

- **id** is the resource identifier managed by the SCIM service provider, typically used in operations on the target resource.
- **externalId** is the value supplied by the provisioning party to link to an external source; mappings must be managed consistently.
- **userName** is used to identify the User in the service provider's context, not automatically an employee ID or immutable ID across all systems.
- **active** indicates the activation status of the User at the service provider; how it affects login, account state, and sessions must be verified with the target product.
- **groups**, **roles**, or other attributes may have different management mechanisms depending on the capabilities and schema extensions of each service provider; do not assume every application supports the same permission model.

SCIM helps propagate changes to applications, but the IAM workflow must still verify accurate User mapping, target permissions, and actual outcomes.

### Example Access Flow of a User

~~~mermaid
sequenceDiagram
    actor User as Mai
    participant HR as HR / Identity Source
    participant IAM as IAM / Provisioning
    participant IdP as IdP
    participant CRM as CRM
    HR->>IAM: Joiner / status change event
    IAM->>IdP: Create or update User identity
    IAM->>CRM: SCIM/API create or update account
    CRM-->>IAM: Provisioning status
    User->>CRM: Open application
    CRM->>IdP: Redirect / delegate authentication
    IdP-->>CRM: Valid authentication information
    CRM->>CRM: Check role, tenant, resource
    CRM-->>User: Allow or deny
~~~

*Simplified diagram: real flows also include protocol steps, signature verification and token validation, cookies/sessions, consent, or architecture-dependent authorization. Do not use this diagram in place of the OIDC/SAML/SCIM specifications.*

## 6. Types of Users and Boundaries with Machine Identities

Not all Users share the same management method:

| Entity | Characteristics | Governance Points |
| --- | --- | --- |
| **Employee user** | Employee whose lifecycle originates from HR. | Employee ID, effective date, Mover and Leaver. |
| **Contractor / partner user** | Contractor/partner typically with an end date and sponsoring unit. | Sponsoring owner, expiration date, renewal check. |
| **Customer user** | Consumer of the enterprise's products/services. | Registration, verification, consent, self-recovery, and account lock. |
| **Privileged administrator user** | User with operational rights or rights to alter sensitive configurations. | Appropriate MFA, PAM/JIT, session auditing, SoD. |
| **Emergency / break-glass user** | Account used under emergency procedures. | Special protection, restricted eligible users, logging, and post-incident review. |
| **Service account / workload identity** | Machine identity running jobs, APIs, or workloads. | Technical owner, least privilege, short-lived credentials, service-based lifecycle. |

**A service account may be represented by a product as a "User" object**, but its intended use must be distinguished. Service accounts should not depend on an employee's interactive login, should not share long-lived passwords, and must not skip revocation merely because there is no direct HR event. They must be linked to an owner and the application/workload lifecycle.

For administrative accounts, one person may have a standard account and a separate privileged account per policy. Both accounts must be linked to the same accountable person, while restricting where, when, and for which tasks the privileged account may be used.

## 7. Specific Risks in User Management

### 7.1. Mislinking People or Creating Duplicate Accounts

Two people with the same name, reused email addresses, or domain changes can cause incorrect matching. Countermeasures include using stable identifier keys, checking source and tenant, detecting conflicts, and having a workflow before merging two accounts.

### 7.2. User Changed Roles but Old Permissions Remain

HR has updated, yet an application has not removed old roles, nested groups remain, or local permissions persist. Recompute the desired permission set, inspect inherited permissions, remediate discrepancies, and retain revocation evidence.

### 7.3. User Disabled but Active Sessions or Credentials Remain

Sessions, unexpired tokens, API keys, or local accounts do not automatically disappear when the IdP changes state. Design must account for token lifetimes, terminate sessions where supported, lock credentials, and verify results at the target system.

### 7.4. Orphaned Accounts and Accounts Without an Owner

A User no longer has a valid relationship yet the account remains active; or a privileged account has no known owner. Periodically reconcile Users with HR/partner sources and inventory out-of-band accounts, assigning an owner for every exception.

### 7.5. Missing Tenant or Object Boundaries in APIs

A User may hold a valid role in tenant A yet try to access an object identifier belonging to tenant B. If the API only checks the role and ignores ownership/tenant, access is unintentionally expanded. Every sensitive operation must check resource attributes, scope, and policy.

### 7.6. Improper Account Reactivation

A person who left and is rehired may carry a new source identifier or return to an old identifier depending on organizational procedures. Do not automatically link two profiles based solely on email; nor should all prior permissions be restored without approval. Rehire requires an identity-linking verification step and **re-granting permissions according to the current role**.

## 8. User Auditing and Governance

Every significant User event should have sufficient evidence to answer:

- **Who** is the subject and what are the linked identifiers in each system?
- **Who or which system** requested the change, and based on which event?
- **Who approved** it, which permissions were granted/revoked, and what are the scope and duration?
- **When** did the event take effect, when was the request sent, and when did the target actually apply it?
- **In which systems** did the change succeed, fail, or remain pending reconciliation?
- **Do remaining permissions** match current job duties and policy?

Conceptual audit log table example:

| Timestamp | User | Event | Desired Change | Outcome to Verify |
| --- | --- | --- | --- | --- |
| 08:00 | EMP-1025 | JOINER | Grant SupportAgent to Mai. | IdP + CRM created correct User and role. |
| 09:15 | EMP-1025 | MOVER | Remove SupportAgent, grant InvoiceReader. | Old CRM access gone; new finance access properly scoped. |
| 17:00 | EMP-1025 | LEAVER | Terminate access and related sessions. | All accounts/credentials/sessions in scope processed or flagged with errors. |

**Auditing must protect personal data and secrets.** Logs need sufficient reference IDs for traceability, but must not contain passwords, private keys, intact access tokens, or unnecessary sensitive data. User profile retention policies may differ from login permission retention policies.

Useful operational metrics include:

1. Time from a Joiner event until required accounts are provisioned and verified.
2. Time from a Mover event until old permissions lose effect across relevant systems.
3. Time from a Leaver event until all in-scope access paths are revoked.
4. Number of orphaned accounts, duplicate Users, unowned permissions, and overdue exceptions.
5. Discrepancy rate between **desired state** and **observed state** of each target account.

## 9. Integrated Example: One User, Multiple Accounts

Suppose an organization has HR, an IdP, a CRM, a source code management tool, and a finance application. Employee **Mai** transfers from the support team to the finance team.

**Before transfer:** HR lists Mai in the support team; IdP has the corresponding User attached to the SupportAgent group; CRM has an active account; the finance application has not yet granted access.

**At transfer time:** HR emits a Mover event; the IAM workflow updates department, evaluates approval for the InvoiceReader role, removes SupportAgent, and updates target groups and accounts via connectors.

**Risk:** CRM syncs successfully, yet an old session remains valid, or the finance application connector fails. IAM must not mark the entire workflow as successful merely because HR and IdP updates completed.

**Success criteria:** Desired permissions are approved; old permissions can no longer be used outside approved exceptions; application accounts are in the correct state; sessions/credentials are handled per policy and technical capability; discrepancies trigger alerts with an assignee; logs provide full traceability.

## 10. Self-Check Questions

**Question 1.** Why shouldn't email be treated as an immutable identifier for a User?

*Hint:* Email can change or be reused. Link using a stable identifier from a trusted source and also reconcile namespace/issuer/tenant where appropriate.

**Question 2.** A user logs in successfully via SSO. Does this prove they may view all data in the CRM?

*Hint:* No. Authentication only proves the subject under a trusted mechanism. The CRM must still check permissions, tenant, resource, action, and enforcement conditions.

**Question 3.** When an employee transfers departments, why shouldn't you simply add the new role to the User?

*Hint:* Doing so causes privilege accumulation. Recompute desired permissions, remove old permissions that are no longer valid, grant new permissions upon approval, and reconcile at the target.

**Question 4.** A SCIM User has active=false. Can you conclude that all tokens and sessions in the target application have been immediately invalidated?

*Hint:* Not by default. Verify how the application implements SCIM, manages sessions/tokens, local accounts, and other credentials.

**Question 5.** Is an account running scheduled jobs called a User?

*Hint:* Some products represent a service account as a User object. However, IAM must recognize it as a machine identity, assign an owner, apply least privilege, and manage its lifecycle according to the service rather than solely through HR events.

## Key Takeaways

- A **User** is a user object in a system; it must be distinguished from a person, business identity, per-application account, principal, and role.
- One person can have multiple Users/accounts across different systems. **Stable identifiers and accurate mapping** help IAM avoid duplicates or erroneous revocations.
- **IdP/SSO** addresses most federated authentication challenges; **SCIM/connectors** help create, update, and disable accounts; **RBAC/ABAC** controls permissions on resources.
- **Joiner** grants just enough access; **Mover** updates and revokes old access; **Leaver** terminates access through action and verification across target systems.
- Effective User management requires **an authoritative source, least privilege, actual-state reconciliation, auditing, and exception management**, especially when a User changes roles or leaves the organization.

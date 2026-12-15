# What is Identity and Access Management

## Lesson Objectives

In the **IAM Foundations** chapter, this lesson helps you form a holistic view of identity and access management. After studying this lesson, you will be able to:

- Explain what problems IAM solves in a system with users, applications, and services.
- Distinguish between identity, account, credential, authentication, and authorization.
- Describe how an access request is identified, checked, and enforced.
- Recognize the roles of MFA, sessions, RBAC, ABAC, SSO, OAuth, OIDC, and identity federation in the IAM landscape.
- Apply least privilege mindset, access lifecycle management, and auditing to a real-world scenario.

## 1. What is IAM and why does a system need IAM?

**Identity and Access Management (IAM)** is a set of policies, processes, and technical components used to manage identities and access permissions to resources. IAM helps a system answer related but distinct questions:

1. Which subject or service is requesting access?
2. What evidence does the system have to trust that identity?
3. What actions can the subject perform on which resources, and under what conditions?
4. When do permissions begin, change, and end?
5. Who did what, when, and on what basis was an allow or deny decision made?

A resource can be an employee record, an invoice, an API, a database, an encryption key, or an administrative function. An accessing subject can be a human or software. Therefore, IAM is not just a login screen or a place to store passwords.

An access decision can be represented with a conceptual model:

```text
Access decision = evaluate(subject, action, resource, context, policy)
```

For example: "An accountant may view invoices belonging to their own company while their account remains active." The subject is the accountant; the action is view; the resource is a specific invoice; the context includes account status and company; and the policy defines the conditions for permission.

### The problem with having only a login feature

An application might verify a password correctly yet still allow a user to view someone else's data by changing the invoice ID in the URL. An employee might have left the company yet still have an active access session. A service might share an administrative key with many other services, making incident investigation unable to determine which party performed an action.

These cases show that login only solves part of the problem. IAM must tie identity evidence to access policies, account lifecycle, sessions, credentials, and audit trails.

## 2. Concepts to distinguish

| Concept | Meaning | Example in an enterprise system |
| --- | --- | --- |
| Identity | Representation of an entity along with its relevant attributes within a trust scope | An employee with internal ID `employee-482` belonging to the accounting department |
| Principal | The identity the system uses as the acting party when making security decisions | A signed-in user or a reporting service |
| Account | A record that allows an identity to interact with a specific system | An account on the HR portal and an account on the invoicing system |
| Identifier | A value used to reference an identity or account within a scope | An internal user ID; an issuer and `sub` pair in OIDC |
| Attribute | Information describing an identity, resource, or context | Department, company ID, resource type, device state |
| Credential | A secret, key, or evidence used during authentication | A password, a device private key, a workload certificate |
| Permission | The ability to perform a defined action on a specific resource type or instance | `invoice:read`, `invoice:approve` |
| Role | A collection of permissions organized around a responsibility | Accountant, approver, administrator |
| Session | State or mechanism that maintains access context after authentication | A browser login session |
| Policy | Rules that govern access decisions or permission management | Only approve invoices belonging to assigned companies |

One person can have multiple accounts, such as a regular work account and an administrative account. Conversely, a shared account used by multiple people reduces accountability. For critical operations, it is necessary to know the specific person who performed the action rather than only knowing "the admin account".

Email is often used as a login username, but it can change or be reassigned to someone else. Systems should have a stable internal identifier with a clear scope for linking data and logging. In identity linking, two accounts should not be automatically merged simply because they share the same email string without proper verification and linking rules.

## 3. Identification, authentication, and authorization are three different tasks

### 3.1. Identification: the subject claims who they are

A user enters a username or an application sends an identifier. This is merely a claim. Knowing an account name, email address, or employee ID does not prove that the sender is the owner of that identity.

### 3.2. Authentication: verifying evidence

Authentication checks evidence according to a mechanism accepted by the system. For example, the system checks a password or requires a device to prove possession of a private key.

**Multi-Factor Authentication — MFA** combines factors from different categories, typically something you know, something you have, and biometric characteristics. Entering two passwords still belongs to only one factor category. MFA increases the confidence of the authentication process, but it does not automatically grant additional permissions to an account, nor does it eliminate all forms of attack.

For systems accepting self-registered accounts, authentication must also be distinguished from real-world identity verification. A successful login may only prove control over a registered account; the degree of linkage to a real person or organization depends on prior enrollment and verification processes.

### 3.3. Authorization: deciding what is allowed

After receiving an authenticated identity, the system still must check the specific action. An employee may view an invoice but not approve it, or may approve invoices belonging to one company while being denied access to another company.

```text
Authentication: Is there sufficient evidence that this is account employee-482?
Authorization:  Is that account permitted to approve invoice INV-2026-104?
```

There are public resources that allow anonymous access. In that case, the policy actively permits certain actions without requiring authentication; not every request must require login. However, protected resources must have an appropriate permission-checking mechanism.

### 3.4. Auditing and accountability

Beyond authentication and authorization, the system needs to record relevant events for traceability: which account was created, who granted permissions, which session performed an operation, and whether the decision was allow or deny.

Logs support investigation and usage review; logs themselves do not prevent an unauthorized operation. Prevention belongs to the policy enforcement mechanism at the time an access request is processed.

## 4. Components in an IAM system

IAM can be implemented with many products and components. Common responsibilities include:

| Component or responsibility | Primary work |
| --- | --- |
| Identity source | Provides authoritative data on employees, customers, partners, or workloads |
| Identity store, directory | Stores accounts, attributes, groups, and identity links |
| Authentication service or Identity Provider — IdP | Performs authentication and provides results via protocols accepted by relying parties |
| Lifecycle management | Creates, updates, and disables accounts and adjusts permissions according to real-world changes |
| Policy and permission management | Defines roles, access conditions, grant workflows, and access reviews |
| Access decision and enforcement mechanism | Evaluates policies and allows or blocks requests at the point of resource access |
| Session and credential management | Maintains, expires, rotates, and revokes access artifacts |
| Auditing | Records and queries identity, permission, and access events |

One product may fulfill multiple responsibilities. An organization may also combine multiple products. The existence of an IdP does not mean applications are exempt from checking permissions on business data.

It is necessary to distinguish **where policies are managed** from **where policies are enforced**. An administrator may grant roles in a centralized IAM portal, but the invoice API must still check whether the current request is allowed to read or approve a specific invoice. Evaluation may rely on local data or a centralized decision service, depending on the architecture.

## 5. How does an access request flow through IAM?

Consider employee Lan opening the enterprise invoicing application:

```mermaid
sequenceDiagram
    actor Lan as Employee Lan
    participant App as Invoicing App
    participant IdP as Identity Service
    participant API as Invoice API
    participant Policy as Policy and Permission Data
    participant Audit as Audit Log
    Lan->>App: Open application
    App->>IdP: Initiate authentication flow
    IdP->>Lan: Request evidence, possibly including MFA
    Lan->>IdP: Complete authentication
    IdP-->>App: Authentication result per protocol
    App-->>Lan: Establish application session
    Lan->>API: Request to view an invoice
    API->>API: Validate accepted session or token
    API->>Policy: Evaluate subject, action, invoice, and context
    Policy-->>API: Allow or deny
    API->>Audit: Record event per audit policy
    API-->>Lan: Permitted data or denial response
```

The diagram shows conceptual responsibilities; a real implementation may merge or separate them. If using OIDC for a web application, redirects, response validation, code exchange, and session establishment must follow the appropriate protocol flow; this diagram is not a complete protocol integration guide.

Several points to note:

- **Application sessions and IdP sessions are different scopes.** Logging out of one application does not automatically terminate all sessions across other systems.
- **Access evidence must be verified according to the chosen mechanism.** For JWT tokens, decoding the payload is not enough; the receiver must verify the signature along with conditions such as issuer, audience, and expiration appropriate for the token type.
- **Authorization must occur on the trusted side.** Hiding a button in the UI only improves user experience; the API must still protect that action.
- **Identity does not replace resource-level permissions.** The API must check the specific invoice, owning company, business state, and relevant conditions.
- **Permissions can change while a session still exists.** Caching behavior, token lifetimes, and revocation mechanisms affect when permission changes take effect.

## 6. End-to-end example: authorization in an invoicing application

Suppose an enterprise operates an application for multiple subsidiary companies. Lan is an accountant for company A; Minh is an approver for the same company. A reporting service runs automatically to aggregate figures.

### 6.1. Translating business needs into permissions

| Subject | Valid business need | Scope to restrict |
| --- | --- | --- |
| Lan | View and create invoices | Company A |
| Minh | View and approve invoices | Company A; follow approval rules |
| Reporting service | Read data for reporting | Designated data sources; do not modify or approve invoices |
| IAM operator | Manage accounts and permission assignments per duty | No default business permission to approve invoices |

Here, system administration permissions and business approval permissions must be designed clearly. All capabilities should not be lumped into one role just because it is named "admin".

### 6.2. Policies must consider both the action and the resource

The pseudocode below illustrates checking permission to read an invoice. This is a mental model, not configuration code for an IAM product:

```text
function canReadInvoice(subject, invoice):
    if subject.accountStatus != "ACTIVE":
        return DENY

    if "invoice:read" not in subject.permissions:
        return DENY

    if invoice.companyId not in subject.allowedCompanyIds:
        return DENY

    return ALLOW
```

Account status, permissions, and company scope must come from a source trusted by the system. They must not be accepted merely because the browser sent them. The invoice must also be looked up from a server-side data source; a caller-supplied `companyId` value does not prove resource ownership.

If Lan changes the invoice ID in the URL path to an invoice belonging to company B, the company scope condition must cause the request to be denied. Checking only the "accountant" role would miss this data boundary.

### 6.3. Business logic may impose additional conditions

For the approve action, the system may require that the invoice be in pending-approval status, the approver have an appropriate limit, and the creator not also be the approver. This is an example of **separation of duties**.

When needed, a sensitive operation may require additional authentication or recent re-authentication. This increases confidence in who is performing the action, but authorization and business conditions must still be evaluated.

## 7. Where do RBAC and ABAC fit in IAM?

**Role-Based Access Control (RBAC)** organizes permissions into roles, then assigns roles to subjects. For example, the `ACCOUNTANT` role includes permissions to create and view invoices. RBAC helps manage permissions by job responsibility rather than granting individual permissions to each person.

**Attribute-Based Access Control (ABAC)** evaluates permissions based on attributes of the subject, resource, action, and environment. For example, a user may only view invoices when the invoice's company is within their assigned scope and their account is active.

| Perspective | RBAC | ABAC |
| --- | --- | --- |
| Central question | Which roles does the subject have? | Which attributes and conditions satisfy the policy? |
| Example | Accountant role has permission to read invoices | Only read invoices within assigned companies |
| Common benefits | Easy to organize by duty | Expresses contextual and resource-based conditions |
| What requires management | Overly broad roles, role explosion, or misassigned roles | Attribute quality, trusted sources, and policy complexity |

These two approaches can work together. In the invoice example, the role determines the group of actions, while the company attribute restricts the resource. A role name by itself does not convey the full access scope; the system must determine the effective policy for each request.

## 8. SSO, identity federation, OAuth, and OIDC

These terms often appear together but address different parts of the problem.

| Concept | Role in IAM | Key point to remember |
| --- | --- | --- |
| SSO — Single Sign-On | Allows users to access multiple applications based on a single authentication or existing authentication context, per policy | Each application still needs to check its own permissions; re-authentication can be required when needed |
| Identity federation | Allows one system to accept identity information from another system based on a trust relationship and protocol | Must define trusted parties, accepted attributes, and how accounts are linked |
| OAuth 2.0 | Authorization framework for applications to obtain access to protected resources using access tokens | OAuth 2.0 itself does not define a complete user login mechanism |
| OpenID Connect — OIDC | Identity layer built on OAuth 2.0, providing information about authentication and the user | ID tokens serve the client application receiving authentication results; access tokens are used for API access by design |

SSO is the capability or experience of signing in across multiple applications; federation is how trust relationships are organized between identity domains. They can go together, but they are not synonymous.

In OIDC, an ID token should not be arbitrarily treated as an access token to call APIs. The receiver must use the right kind of evidence for the right purpose and intended audience. Similarly, a scope in an access token may limit a group of actions, but the API may still need to check permissions on individual business resources.

For example, an application holding a scope to read invoices is not automatically allowed to read every invoice of every company. Company scope and the relationship between the subject and the invoice remain part of the policy that must be enforced.

## 9. IAM manages the entire access lifecycle

IAM begins before the first login and continues after a user leaves the organization. For personnel, the lifecycle is commonly described by three change categories: **Joiner, Mover, Leaver**.

### 9.1. Joiner — onboarding

When Lan joins the company, trusted HR data can trigger workflows to create an account, enroll authentication methods, and grant permissions according to position. Sensitive permissions require corresponding approval workflows. Account recovery workflows must also be designed, because attackers may try to bypass authentication through a weaker recovery path.

**Provisioning** is creating or updating accounts and access configurations on target systems. This can be manual or automated, but actual outcomes must be tracked; a successful account creation request in the source system does not prove every target application has been updated.

### 9.2. Mover — changing position or responsibilities

When Lan transfers from accounting to customer support, IAM must revoke accounting permissions that are no longer needed and grant new permissions according to the new duties. If permissions are only added across every transfer, accounts accumulate access capabilities beyond need.

Beyond title changes, transferring between subsidiary companies, project contract expirations, or manager changes can also alter permission scope.

### 9.3. Leaver — leaving the organization or end of need

When a user leaves the job, access must be disabled within the required timeframe, relevant access artifacts must be revoked, and target application accounts must be handled. Temporary permissions must also end when the need expires, even if the user still works at the organization.

Do not assume disabling an account in one place will immediately invalidate all tokens, sessions, API keys, and local accounts. You need to know how each component checks status, how long tokens can still be accepted, and how revocation propagates to target systems.

Revoking access does not necessarily mean immediately deleting all account records. Some data must be retained per retention policies for business linkage and auditing, while login capability is blocked.

## 10. Workload identities and privileged access

### 10.1. Software also needs identity

A workload can be a backend service, scheduled job, containerized application, or a step in a deployment pipeline. They call APIs and access data without a human directly logging in on each run.

A workload identity should be tied to a specific responsibility and have a managing owner. The reporting service only needs read access to designated data sources; it does not need to use an engineer's personal account or a shared administrative key.

When architecture permits, short-lived credentials and automated issuance mechanisms help limit the need to store long-lived secrets. Regardless of the mechanism used, secret storage, rotation, revocation, and usage trails still must be controlled. Short-lived credentials reduce the window of abuse; they do not replace appropriate permission policies.

### 10.2. Privileges must be managed separately

**Privileged Access Management (PAM)** focuses on high-impact permissions and access sessions, such as identity administration, database administration, or operating critical infrastructure.

Measures may include separate administrative accounts, strong authentication, approvals, time-bound permissions, scope restrictions, and recording administrative activity. The goal is to allow sensitive tasks only within the required scope and duration.

If emergency access mechanisms are needed, the organization must clearly define who may use them, when, how the access artifacts are protected, and how they are reviewed after use. A special account existing outside all oversight creates a gap in IAM management.

## 11. Foundational principles

### Least privilege

Grant the exact actions, resources, and duration required for the task. Least privilege does not mean giving an account as few permissions as possible regardless of the job; the goal is enough to perform the work without unnecessary excess capabilities.

For example, the reporting service may read the data it needs to aggregate but may not update invoices. Employees may process data for their assigned company, without default access to all subsidiary companies.

### Default deny

For protected resources, allow access only when a valid allow policy exists. If no matching permission is found or required attributes are missing, the request must not be automatically treated as valid. The design must also specify how to handle cases where the policy evaluation component is unavailable, rather than accidentally bypassing checks.

### Per-request permission checks

One successful login does not permit every action for the entire session. The system must check permissions for the current request, even when the caller accesses an API directly, alters the URL, or replays an old request.

### Separation of duties and limiting administrative privileges

One person should not perform every step of a sensitive process when business rules require cross-checks. The permission to grant permissions is itself high-impact: someone who cannot directly approve invoices but can grant themselves approval rights can still bypass control objectives if the design lacks constraints.

### Access reviews and exception management

Accounts, roles, direct permissions, temporary permissions, and workload identities must be reviewed according to impact level and organizational policy. Every exception should have a justification, an accountable owner, and a review or expiration date.

### Traceability without leaking secrets

Useful access events typically link the subject, action, resource, timestamp, outcome, and request correlation ID. Granting or revoking permissions must record who performed the action and which target was modified. Do not write passwords, secret keys, or full bearer tokens to logs; logs must also have access controls and integrity protection.

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Having login means IAM is complete | There are also authorization, identity lifecycle, sessions, credentials, and auditing |
| With MFA enabled, the user is trusted for all operations | MFA increases confidence during authentication; permissions for each action still must be checked |
| Hiding a button in the UI blocks the operation | The resource handler must enforce permissions, even when the API is called directly |
| A user with the accountant role can read all invoices | Must also consider company scope, specific resources, and relevant conditions |
| Logging out or locking an account always invalidates all access immediately | Effectiveness depends on sessions, tokens, caches, target accounts, and revocation mechanisms |
| OAuth and OIDC are the same mechanism | OAuth addresses authorization; OIDC adds an identity layer for login |
| One shared admin key makes services simpler to operate | Sharing widens blast radius and obscures accountability; each workload needs appropriate permission scope |
| Having an IAM product means the application does not need to care about permissions | The application must still enforce business constraints and resource-level permissions |

IAM also does not replace encryption, network protection, vulnerability management, or data integrity controls. It provides identity and access management mechanisms to work alongside those controls in protecting the system.

## 13. Scenario self-check

**Scenario:** A company has an HR portal and an invoicing app sharing a login service. Employee Huy belongs to company A, has the accountant role, and has MFA enabled. A reporting service uses an API key with administrative privileges. When Huy leaves the company, operations only changes his password at the login service.

Answer these yourself before reading the analysis hints:

1. What does Huy logging in via MFA prove? Does it allow reading company B's invoices?
2. What must the invoice API check if Huy changes the invoice ID in the URL?
3. Does sharing a login service suffice to prove the two applications share the same permissions or the same session?
4. What is wrong with the reporting service's permissions?
5. Why is only changing the password insufficient to conclude all of Huy's access has ended?

### Analysis hints

1. MFA provides additional evidence for the authentication process under the deployed mechanism. It does not grant permission to read another company's data. The API still needs to check permissions and resource scope.
2. The API must determine the subject from valid evidence, check read permission, and verify the actual invoice against assigned company scope. Do not trust company IDs or roles submitted by the browser.
3. SSO may help reuse an authentication context, but each application still has its own permission policies and session mechanisms. Identity linking and session termination behavior must be clearly defined.
4. A service that only runs reports has permissions broader than its duty. It needs a workload identity with read permissions and appropriate data scope, along with lifecycle management for its credentials.
5. A new password may block one future authentication method, but existing sessions, access tokens, refresh tokens, other keys, or local accounts may still require separate handling. The offboarding process must verify revocation across all relevant systems.

## 14. Question framework when examining a new system

When reviewing IAM for an application, start from concrete questions:

- Which users and workloads are accessing the system? What is the authoritative source and owner for each identity?
- What evidence does the system use to authenticate, and how are enrollment, recovery, and credential changes controlled?
- By what actions, resources, and conditions are permissions described? Which component actually enforces decisions?
- How are onboarding, duty changes, and end of access need reflected across target systems?
- How are privileged and temporary permissions approved, scoped, and terminated?
- Can we trace who granted permissions, who used permissions, and when revocation takes effect?

Answering these questions shifts the perspective from "the system has a login" to a complete design for identity, permissions, and accountability. That is the foundation for diving deeper into authentication, MFA, sessions, RBAC, ABAC, SSO, OAuth/OIDC, identity federation, and privileged access management.

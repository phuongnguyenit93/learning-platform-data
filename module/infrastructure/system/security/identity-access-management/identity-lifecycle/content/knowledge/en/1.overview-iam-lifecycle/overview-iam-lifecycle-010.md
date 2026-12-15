# Core Terminology

## 1. How to Read and Use the IAM Lifecycle Glossary

In Identity and Access Management (IAM) systems, the words **identity**, **account**, **principal**, **credential**, **role**, **permission**, **token**, and **entitlement** are easily used interchangeably. Without distinguishing them, a workflow might mark a departing employee's access revoked merely because their IdP account was locked, while an application still retains a valid API key.

Example: Employee **Minh** has an HR identity, an IdP account, a CRM account, and a Git account. Minh has ticket-read access via a group and production log-view access approved for one hour. When Minh transfers departments, **the identity is still Minh**, while **the target entitlement set changes**; when Minh leaves, the organization must block access paths across accounts, sessions, and still-valid credentials.

This lesson—**“Core Terminology”**—belongs to the **IAM Lifecycle Overview** chapter in the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. It helps interpret concepts used in identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, access provisioning, role changes, reviews, and revocation. Terms covering **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** are placed in practical relation to the goal of **reducing residual access**.

### Usage Conventions

- **English terms** are paired with explanations because many products, APIs, and technical docs use the original terminology.
- **Examples and pseudocode** illustrate principles only, not ready-to-run configuration for a specific vendor.
- The same term can have a narrower meaning within a specific protocol or platform. During implementation, read the exact scope of product docs instead of assuming identical behavior across systems.
- A **recorded state in an IAM system** does not always equal **actual effective access** in target systems.

## 2. High-Level Map of Terminology Groups

| Group | Representative Terms | Question This Group Answers |
| --- | --- | --- |
| **Managed entities** | Identity, subject, principal, account, service account | Who or which workload can access? |
| **Trusted identity** | Identity proofing, authoritative source, HRIS, system of record | Based on what do we know identity and attributes are accurate? |
| **Authentication** | AuthN, authenticator, credential, MFA, passkey, session | How does the subject prove who it is? |
| **Federated login and tokens** | IdP, SSO, federation, OIDC, SAML, OAuth, token, claim | Which system authenticates and how is the result conveyed? |
| **Access decisions** | AuthZ, role, permission, entitlement, scope, RBAC, ABAC, PEP/PDP | Which actions can the subject perform on which resources? |
| **Lifecycle** | Joiner, Mover, Leaver, provisioning, deprovisioning, SCIM | How do permissions and accounts change with work changes? |
| **Governance and privilege** | IGA, PAM, least privilege, SoD, JIT, access review | Who approves, controls, and re-verifies permissions? |
| **Machine identities** | Workload identity, non-human identity, API key, secret rotation | Are services and automations governed as subjects? |
| **Operations and risk** | Reconciliation, drift, residual access, audit, idempotency | Was it enforced rightly, are errors detected, and can it be proven? |

### Conceptual Relationship Diagram

```mermaid
flowchart TD
    S["Authoritative source<br/>HRIS / contracts / service catalog"] --> I["Identity<br/>Governed identity"]
    I --> A["Account<br/>In IdP / SaaS / cloud"]
    A --> C["Credential / authenticator"]
    C --> N["Authentication<br/>IdP / SSO / workload auth"]
    N --> P["Principal / session / token"]
    I --> L["Lifecycle event<br/>Joiner / Mover / Leaver"]
    L --> G["Policy / approval<br/>RBAC / ABAC / IGA / PAM"]
    G --> E["Target entitlement"]
    E --> V["Provision / revoke<br/>SCIM / API / connector"]
    V --> T["Actual state at target"]
    P --> Z["Authorization at API / resource"]
    T --> Z
    Z --> R["Resource / action"]
    T --> D["Reconciliation / audit"]
    D -->|"Drift, alerts"| V
```

The diagram is a logical model. In an actual architecture, a principal does not always exist as a separate stored object, and an application may enforce policies directly without a standalone policy service.

## 3. Identity, Subject, Principal, and Account

### 3.1. Identity

An **identity** is the digital representation of a **person, partner, device, application, or workload** that an organization needs to recognize and govern. An identity typically has a stable ID, lifecycle status, attributes, and links to accounts.

For example, `person-1042` is an employee's identity; `service-invoice-worker` is the governed identity of an invoice-processing service.

One identity can link to multiple accounts across multiple tenants/applications. Changing an email does not necessarily create a new identity. Conversely, an account that cannot map to a valid identity or owner requires investigation.

### 3.2. Subject

A **subject** is the entity considered by a policy model or security system. In an access request, the subject may be a user, process, or workload. This term commonly appears in access control models.

In OIDC, the `sub` claim is the subject identifier issued by the issuer within its scope. Do not assume a `sub` string alone is globally unique; also inspect `iss` and the type of subject identifier the system issues.

### 3.3. Principal – System-Used Security Identity

A **principal** is the representation of a subject within a **security context** or authorization system. For example, an API identifies a request as belonging to principal `user:1042`; cloud platforms use service principals for automated applications.

Not every principal corresponds to an employee. A principal can represent a workload, a service account, or a privileged account.

### 3.4. Account – Record in a System

An **account** is a record in an IdP, directory, SaaS app, internal system, or cloud. It may hold a system ID, enable/disable state, groups, roles, related credentials, and history.

Example:

| Identity | Account | Scope |
| --- | --- | --- |
| `person-1042` | `idp-user-482` | Organization IdP |
| `person-1042` | `crm-user-114` | Production CRM |
| `person-1042` | `git-user-731` | Source code management platform |
| `service-invoice-worker` | `cloud-service-principal-82` | Production cloud |

**Rule:** an account ID should be interpreted within its specific **system and tenant**. Never use username/email as an immutable identifier if the platform allows changes or reuse.

### Four Easily Confused Concepts

| Term | Focuses On | Mistake to Avoid |
| --- | --- | --- |
| Identity | Subject recognized and governed by the organization | Using email as a global human ID |
| Subject | Entity evaluated within a security model | Assuming a subject is always an employee |
| Principal | Subject within a system's security context | Confusing a service principal with a human sitting at a keyboard |
| Account | Technical record in a specific system | Locking the IdP account and inferring every other account is locked |

## 4. Identity Proofing, Authoritative Source, and Identity Attributes

**Identity proofing** is checking evidence to establish, at an appropriate confidence level, which real-world entity a digital identity relates to. This is typically a step **before or during identity registration**. It differs from checking credentials on each login.

An **authoritative source** is a system or process recognized by the organization as having authority to decide a specific type of data or event.

A **system of record (SoR)** is the system storing official business records in an information domain. An SoR is often the authoritative source for certain attributes, yet does not necessarily determine every IAM state.

An **identity attribute** is data describing an identity for workflows and policies: department, personnel type, effective date, workload owner, region, assurance level, etc.

**Attribute provenance** describes which source an attribute came from, who changed it, when it took effect, and which version is in use.

| Attribute / Event | Potentially Authoritative Source | Should Not Be Inferred From |
| --- | --- | --- |
| Employee start/departure date | HRIS | Current `active` flag in CRM |
| Contractor expiration date | Contract system / sponsor | Whether contractor can still log in |
| Workload owner | Service catalog / authorized ops team | Who last created an API key |
| Enrolled MFA methods | IdP / authentication system | HR record |
| Current CRM account status | CRM | An unverified sent SCIM request |
| Approved business permissions | IGA / policy / resource owner | Client self-asserted claims |

**Key point:** there can be multiple authoritative sources **per attribute**. HRIS is a strong source for employment relationships, yet it is not the source of truth for active SaaS sessions or revoked tokens.

### Stable ID

A stable `identityId` links a person or workload across email, name, or department changes. When multiple tenants exist, unique keys must include the appropriate source/tenant scope.

Mapping example:

```json
{
  "identityId": "person-1042",
  "authoritativeSource": "hris",
  "sourceSubjectId": "HR-00482",
  "targetAccounts": [
    {"system": "idp", "tenant": "company", "accountId": "idp-user-482"},
    {"system": "crm", "tenant": "production", "accountId": "crm-user-114"}
  ]
}
```

This is an illustrative schema, not a mandatory storage standard.

## 5. Authentication, Credentials, Authenticators, and MFA

### Authentication (AuthN)

**Authentication** is the process of verifying evidence that a requesting subject actually possesses valid authentication means for the claimed identity/principal. Question: **“Has the subject proven who it is?”**

### Credential

A **credential** is data or proof used in authentication or access delegation, depending on the mechanism: password, key pair, certificate, API key, or a token with access capability.

An **authenticator** is the medium/factor used to generate or present authentication proof: security key, FIDO2 device, authenticator app, or key-holding device. The terms credential and authenticator are sometimes used closely by products; check the specific implementation.

### Authentication Factors

| Factor | Example | Notes |
| --- | --- | --- |
| **Something you know** | Password, PIN | Two passwords do not constitute two different factor types |
| **Something you have** | Security key, registered device | Must protect enrollment, recovery, and lost-device flows |
| **Something you are** | Fingerprint/face used appropriately by system | Biometric template protection and comparison location matter greatly |

**MFA (Multi-Factor Authentication)** uses multiple independent factors to authenticate. **Phishing-resistant authentication** uses mechanisms difficult to trick into forwarding proof to a fake site, such as FIDO2/WebAuthn/passkeys when properly implemented.

**Step-up authentication** requires additional or stronger authentication before high-risk operations.

**Account recovery** is the process of regaining use of an account; weak recovery can create an attacker bypass even when primary login uses strong MFA.

### Quick Comparison

| Term | Meaning | Does Not Mean |
| --- | --- | --- |
| AuthN | Confirm evidence of the subject | Allowed to view all data |
| MFA | Multiple authentication factors | Every method is equally phishing-resistant |
| Step-up | Raise assurance for a specific action | Automatically grants extra business permissions |
| Credential rotation | Replace key/secret/certificate | Revokes principal's roles or permissions |
| Account disabled | Blocks account functionality per design | All independent tokens/sessions expire immediately |

## 6. Sessions, Tokens, and Login State

A **session** is persistent state allowing an app to recognize subsequent requests after authentication, such as a cookie-based web session. Sessions can exist independently of status changes in an HR system.

A **token** is a bearer/carrier of authentication or authorization info under a protocol. Not all tokens share the same purpose or format.

**Session expiration** is when a session expires by policy. **Session revocation** is making a session no longer accepted before expiry or when needed, if supported by the platform.

**Token revocation** is the mechanism for revoking validity or preventing token reuse. Implementation differs across reference (opaque) tokens, self-contained tokens, and related services.

### Three Easily Confused Token Types

| Token | Primary Purpose | Where Used? | Common Mistake |
| --- | --- | --- | --- |
| **ID token (OIDC)** | Convey user auth outcome info to OIDC client | OIDC relying party / client | Using ID token instead of access token to call APIs |
| **Access token (OAuth)** | Allow client to access resource server within granted scope | Appropriate API / resource server | Assuming a valid token grants access to every object |
| **Refresh token (OAuth)** | Allow client to request new access tokens per policy | Authorization server / token endpoint | Storing insecurely or failing to handle revocation |

A cryptographically valid token may **not be meant for the receiving API**. Inspect issuer (`iss`), audience (`aud`), expiry, and relevant conditions per token type/protocol. Never use unverified claims as grounds to grant access.

### Basic Claims

| Claim / Concept | Meaning | Note |
| --- | --- | --- |
| `iss` – issuer | Who issued the token | Verify expected trusted source |
| `sub` – subject | Described subject | Evaluate alongside issuer and mapping mechanism |
| `aud` – audience | Intended recipient of token | APIs must reject tokens issued for other audiences |
| `exp` – expiration | Expiration timestamp | Natural expiry is not early revocation |
| `iat` – issued at | Issuance timestamp | Aids context checks; does not replace AuthZ |
| `scope` – scope | Client authorization scope in OAuth | Does not replace record-ownership/tenant checks |

In systems accepting self-contained tokens that **only verify signature and expiration**, locking the IdP account may not immediately invalidate access tokens. Design TTL, session revocation, token introspection, or status checks at the resource server based on risk.

## 7. IdP, Directory, SSO, and Federation

An **Identity Provider (IdP)** is a component that authenticates and supplies identity information to trusting parties. Common enterprise examples are centralized account and login management platforms.

A **directory** stores accounts, groups, and attributes for lookup or authentication; it may be part of an identity platform or a separate system.

**SSO (Single Sign-On)** is a federated login experience enabling users to access multiple applications via IdP authentication results under appropriate conditions.

**Federation** is a trust relationship between domains/systems to exchange identity or authentication information. An organization may trust a partner's IdP for restricted access.

**Relying party / Service Provider (SP)** is an application that trusts the IdP's authentication result. In OIDC it is typically called a relying party/client; in SAML it is typically called a service provider.

### Federated Authentication Flow Diagram

```mermaid
sequenceDiagram
    participant User as User
    participant App as App
    participant IdP as IdP
    participant API as Resource API
    User->>App: Access app
    App->>IdP: Request federated login
    IdP->>User: Perform authentication
    User->>IdP: Provide valid proof
    IdP-->>App: Auth result / info
    App->>App: Validate, link account, create session
    User->>App: Request to read resource
    App->>API: Send request per app mechanism
    API->>API: Authenticate caller, check resource permissions
    API-->>App: PERMIT or DENY
```

**SSO does not automatically provision or deprovision every target account.** An app can use SSO login while still keeping local accounts and independent roles; on Leaver, those must be handled.

### JIT Account Provisioning

**Just-in-Time account provisioning** is a mechanism where an app creates an account when a user logs in via federation for the first time per policy. It differs from **JIT privileged access**, which grants short-lived privileges. Account creation on login does not prove the app will automatically disable the account when the identity source expires.

## 8. SAML, OpenID Connect, OAuth, and SCIM

These standards often appear together yet solve different problem layers:

| Technology | Core Function | Example Use | Not a... |
| --- | --- | --- | --- |
| **SAML 2.0** | Exchange assertions for federated login | Employees logging into SaaS via IdP | SaaS account lifecycle management protocol |
| **OpenID Connect (OIDC)** | Identity/authentication layer built on OAuth 2.0 | App login receiving ID token from IdP | Automatic guarantee of API business permissions |
| **OAuth 2.0** | Authorization framework for clients accessing protected resources | Client obtaining access token for APIs | Complete user login protocol on its own |
| **SCIM 2.0** | Model and API for managing accounts/users/groups | Create, update, deactivate SaaS accounts | Browser-based user authentication protocol |
| **WebAuthn/FIDO2** | Cryptographic key authentication protocol/mechanism | Passkeys or security keys | RBAC authorization model |
| **LDAP** | Directory service access protocol | Look up accounts/groups in a directory | Complete governance workflow |
| **Kerberos** | Ticket-based authentication protocol in suitable environments | Authenticating accounts in internal systems | JML permission management mechanism |

### In OIDC: Issuer, Subject, Client

Applications must check values appropriate to the flow and token type. The `iss + sub` pair identifies a subject within the issuer's scope; avoid merging identities merely because two accounts share an email.

### In SCIM: `id` and `externalId`

| SCIM Attribute | Common Meaning |
| --- | --- |
| `id` | Resource ID assigned by the SCIM service provider, scoped to that service |
| `externalId` | Identifier for linking back to an external provisioning/data source |
| `userName` | Username per service provider requirements; do not assume immutable |
| `active` | Flag indicating user active status per schema and vendor behavior |
| `Groups` / membership | Group resources and membership relationships when supported |

Example setting a user inactive via SCIM:

```http
PATCH /scim/v2/Users/bb7d1e42-e29f-46c0-8af9-5b2f8a0d38f7 HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
```

The operation above aims to change the SCIM account state; it **does not automatically guarantee** existing sessions, tokens, or other local access rights expire immediately. That is why app behavior must be tested and state read back.

## 9. Authorization, Permission, Role, Entitlement, and Scope

**Authorization (AuthZ)** is deciding whether a **subject** may perform an **action** on a **resource** in the current **context**.

A common expression:

```text
authorize(subject, action, resource, context) -> PERMIT | DENY
```

A **permission** is the right to perform an action, such as `invoice.read` or `repository.write`.

An **entitlement** is an access right or privilege **granted** to an identity/account in a system. An entitlement can be a role, group membership, ACL entry, or assigned permission.

A **role** is a defined collection of permissions or responsibilities, e.g., `FinanceViewer`.

A **group** is a collection of members; a group can be used to assign permissions, yet **is not synonymous with a role by default**.

**Scope** in OAuth indicates client delegation scope. Scope `invoices.read` **does not automatically prove** the subject can read every invoice; the API must still check tenant, owner, or data policy.

A **resource** is a protected target: invoice, record, API, file, bucket, repository.

An **action** is an operation: read, write, delete, approve, export, administer.

A **policy** is a set of rules allowing or denying based on subject, action, resource, and context.

### Comparing Through an Example

User `person-1042`:

- has account `crm-user-114`;
- belongs to group `Finance-Team`;
- is assigned role `FinanceViewer`;
- the role includes permission `invoice.read`;
- the client token has scope `invoices.read`;
- requests to read an invoice from a **different** tenant.

The API must still return **DENY** if policy requires matching tenants. Having a role or scope **is not** unrestricted approval.

## 10. RBAC, ABAC, ACL, and ReBAC

### RBAC – Role-Based Access Control

**RBAC** controls access by **role**. Users are assigned roles, and roles bind to permissions matching job responsibilities.

| Illustrative Role | Main Permissions | Not Included by Default |
| --- | --- | --- |
| `SupportAgent` | View/update assigned tickets | Export all customer data |
| `FinanceViewer` | Read permitted reports | Approve payments |
| `FinanceApprover` | Approve within policy limits | Create and self-approve SoD-conflicting transactions |
| `CloudOperator` | Operate assigned resources | Org-wide admin |

**Role explosion** is having too many roles for minor variations, making policies hard to govern, review, and revoke.

### ABAC – Attribute-Based Access Control

**ABAC** decides based on attributes of the **subject, resource, action, and environment**.

Example:

```text
PERMIT invoice.read IF
    subject.lifecycleStatus == "active"
    AND subject.department == "Finance"
    AND subject.tenantId == invoice.tenantId
    AND subject.region == invoice.region
    AND context.mfaSatisfied == true
ELSE DENY
```

This is pseudocode. ABAC requires **trustworthy and fresh attribute sources**. If department changes while policy still uses stale session claims, decisions may no longer be valid.

### ACL – Access Control List

An **ACL** is a list of principals/groups permitted or denied access on a resource. For example, a document lets only the owner and three collaborators read it.

### ReBAC – Relationship-Based Access Control

**ReBAC** evaluates relationships between subjects and objects, such as `owner`, `memberOfTeam`, `editorOfProject`. For instance, a project owner may assign members without automatically getting admin rights over another tenant.

Models can be combined. Whichever model is used, the system must **enforce actual permissions at the backend/API**, not merely hide UI elements.

## 11. PDP, PEP, PIP, PAP, and Enforcement Points

In policy architecture, four terms divide responsibilities:

| Acronym | Full Name | Duty |
| --- | --- | --- |
| **PDP** | Policy Decision Point | Evaluates policies and returns allow/deny decisions |
| **PEP** | Policy Enforcement Point | Intercepts requests and enforces decisions before accessing resources |
| **PIP** | Policy Information Point | Supplies trustworthy attributes/state to the PDP |
| **PAP** | Policy Administration Point | Administers and updates policies |

```mermaid
flowchart LR
    U["User / workload"] --> E["PEP: API handler"]
    E -->|"Subject, action, resource, context"| D["PDP: Policy engine"]
    P["PAP: Governed policies"] --> D
    I["PIP: Identity / attribute / resource"] --> D
    D -->|"PERMIT / DENY"| E
    E -->|"Only when PERMIT"| R["Resource"]
    E --> L["Audit"]
```

**PEP and PDP can run inside the same application**; the diagram does not require four microservices.

**Deny by default**: deny when no valid allow basis exists. **Fail closed**: when authorization cannot be evaluated and risk forbids proceeding, deny instead of granting access by default; design business-appropriate handling for policy-system unavailability.

**Object-level authorization**: verify permissions on the **specific record/resource**, not just feature access. If an API lets users swap `invoiceId` to read another tenant's invoice, that is a **BOLA/IDOR** flaw.

## 12. Joiner, Mover, Leaver, and Lifecycle States

### Joiner

Event when a subject starts a valid relationship. Steps typically include verification, creating identity, creating or linking accounts, baseline access, AuthN setup, and confirming target state.

### Mover – Changing Role or Conditions

The subject stays under governance while department, project, job, contract, owner, or scope changes. IAM must **recompute target permissions**, revoke invalid old permissions, and grant justified new permissions.

### Leaver – Ending Relationship or Purpose

The subject leaves the organization, a contract expires, a partner account loses eligibility, or a workload is decommissioned. IAM must **block access paths and verify permissions were revoked** in target systems.

| Stage | Identity Changes | Account / Permission Changes |
| --- | --- | --- |
| **Joiner** | Create identity or verify link to prior identity | Provision accounts, grant birthright and approved access |
| **Mover** | Update attributes, owner, status/relationship | Grant new permissions, revoke old ones, check SoD |
| **Leaver** | Transition to terminated status | Deactivate accounts, revoke relevant entitlements/credentials/sessions |
| **Suspend** | Pause without ending relationship | Restrict/lock per policy; verify restoration when approved |
| **Rehire** | Verify new relationship and handling of old identity | Never auto-restore all past privileges |

### Birthright Access and Exceptional Access

**Birthright access**: permissions granted automatically by valid status and job role, without requiring separate requests in every case.

**Exceptional access**: permissions outside the baseline, requiring justification, resource owner, expiration, and additional approvals per policy.

### Account Enabled, Disabled, Deleted

- **Enabled:** account allows permitted operations within policy and implementation scope.
- **Disabled/deactivated:** account is disabled per system mechanism; check independent sessions, tokens, and credentials as well.
- **Deleted:** account record is removed per policy; deletion does not necessarily mean all data, audit logs, assets, or credentials across every service were handled.

Never equate these three account states with HR statuses `active` / `terminated`.

## 13. Provisioning, Deprovisioning, and Lifecycle Operations

**Provisioning** is creating or configuring accounts, resources, and permissions according to desired state.

**Deprovisioning** is removing or disabling access no longer valid, which can cover accounts, groups, roles, policies, tokens, secrets, or related credentials.

**Reprovisioning** is controlled re-granting or updating after a change, incident, or rehire; it does not mean automatically re-granting all prior permissions.

**Revocation** is withdrawing validity from a permission, session, or credential via the appropriate mechanism.

**Access request** is a request to grant or modify access stating purpose, resource, duration, and owner.

**Approval** is an authorization decision from an accountable person or policy. Approval **differs from** permissions actually enforced in the target system.

**Access review / recertification** is periodic or event-driven review confirming whether permissions are still needed or must be revoked.

**Access expiration** is when access expires by policy; at expiration, revocation must be executed and verified, not just recorded as an expiry date in a ticket.

**Effective access** is the **actual** usable capability after aggregating direct roles, nested groups, ACLs, inherited permissions, and other policies per architecture.

### Example Permission Change on Mover

```text
Actual entitlements before Mover:
  {crm.ticket.read, crm.ticket.update, docs.read}

Desired entitlements after Mover:
  {finance.report.read, docs.read}

To revoke:
  {crm.ticket.read, crm.ticket.update}

To grant:
  {finance.report.read}

To verify:
  Old CRM permissions truly gone across all grant paths.
```

Removing one group may not be enough: the app may still hold directly assigned permissions. That is why **effective access** and **reconciliation** matter.

## 14. IGA, PAM, Least Privilege, SoD, and JIT

**IGA (Identity Governance and Administration)** focuses on governing requests, approvals, recertification, access policies, separation of duties, and evidence of why someone has access.

**PAM (Privileged Access Management)** controls privileged access such as cloud, IdP, database, or production administration, often with scope limits, monitoring, and special session/credential controls.

**Least privilege**: granting only permissions required to complete the job, within the right scope and duration.

**SoD (Separation of Duties)**: preventing one subject from holding conflicting permissions that could both execute and self-approve sensitive transactions.

**JIT (Just-in-Time privileged access)**: granting or activating privileges for a short duration upon valid need and conditions.

**JEA (Just-Enough Administration)**: restricting administrative capabilities to needed operations rather than full admin.

**Break-glass / emergency access**: emergency access mechanisms for when normal systems are unavailable or urgent intervention is required, with monitoring and post-use audit.

| Term | Focus | Example |
| --- | --- | --- |
| IGA | Why was access granted and is it still valid? | Manager confirms keeping or revoking access in an access review |
| PAM | Who holds privileges and how are they used? | Production admin session under special controls |
| Least privilege | Smallest necessary scope of permissions | `logs.read` instead of `cloud.admin` |
| SoD | Control conflicting duties | Cannot both create and self-approve a payment |
| JIT | Reduce duration of holding privilege | Grant 60-minute access to resolve an incident |
| Break-glass | Emergency recovery capability | Specially protected account used during IdP outage |

**Note:** JIT does not guarantee safety if verification, approval, or policy is wrong. An overly broad JIT grant remains a significant risk.

## 15. Service Accounts, Workload Identities, and Non-Human Identities

**Non-human identity (NHI)** is the identity of a non-human actor: service, container, bot, pipeline, application, device, or automated job.

A **service account** is a technical account used to run or represent an application/process. Across platforms, service accounts may use passwords, keys, or environment-specific authentication.

A **workload identity** is an identity bound to a running workload, often verifiable via the runtime platform or trust with a token-issuing system.

A **service principal** is an application/service identity representation in a security system, common on cloud platforms.

An **API key** is a key string used to identify or authenticate a client in specific integrations. API keys generally lack the full security guarantees of modern federation without additional controls.

A **secret** is sensitive data proving access or encrypting data, such as client secrets, passwords, and keys. **Rotation** is controlled replacement of a secret/credential; **revocation** stops an old credential from being accepted.

**Workload federation** allows a workload to use proof issued by a trusted environment to obtain appropriate access, typically reducing the need for long-lived static secrets.

### JML for Workloads

| Stage | Example | Governance Duty |
| --- | --- | --- |
| Joiner | `invoice-worker` service deployed | Register owner, purpose, identity, least privilege |
| Mover | Service moves team or to production | Re-evaluate owner, trust, policy, and credentials |
| Leaver | Pipeline retired | Revoke accounts, roles, tokens/keys, trusts, and verify |
| Review | Service account unused for months | Check owner, reason for existence, scope, and expiry |

**Do not assume a departing employee's service account must be deleted immediately if the workload still operates legitimately.** Transfer ownership, review permissions and credentials, then safely revoke access paths tied to that human user.

## 16. Residual Access, Privilege Creep, and Orphan Accounts

**Residual access** is an access path that persists after valid grounds expire, such as a SaaS account or PAT remaining active after Leaver.

**Privilege creep / privilege accumulation** is the buildup of permissions over time, typically from Mover events adding new permissions without revoking old ones.

**Overprovisioning** is granting more permissions than actual job needs and policy warrant.

An **orphan account** is an account that cannot map to a valid identity/owner or whose subject is no longer properly governed.

**Standing privilege** is permanently maintained privilege, in contrast to time-bound access activated on demand.

**Privilege escalation** occurs when a subject gains higher permissions than allowed via a flaw, misconfiguration, or improper provisioning mechanism.

**Access drift** is the divergence between policy-desired entitlements and actual entitlements in target systems.

### Easily Confused Pair: Residual Access vs. Residual Risk

| Term | Meaning | Example |
| --- | --- | --- |
| **Residual access** | An unjustified permission/path that still works | Leaver can still use a PAT |
| **Residual risk** | Remaining risk after controls are applied | Access tokens can stay valid at most until TTL expires in current design |
| **Access drift** | Actual permissions diverging from target permissions | CRM has an admin role not in policy |
| **Privilege creep** | Permissions accumulated across changes | Employee keeps roles from three departments |
| **Orphan account** | Account lacking clear governance linkage | Ownerless service account |

What matters is not just naming the risk, but pinpointing **which account/resource, at what time, and who is accountable for remediation**.

## 17. Desired State, Actual State, and Reconciliation

**Desired state** is the set of identities, accounts, and entitlements **permitted** per identity sources, policies, approvals, and effective timestamps.

**Actual state** is the accounts, permissions, credentials, or access paths **actually existing** in the IdP, SaaS, cloud, and applications.

**Reconciliation** compares desired against actual to detect **drift**, identify root causes, and remediate or record controlled exceptions.

Leaver example:

| Component | Desired | Actual | Conclusion |
| --- | --- | --- | --- |
| IdP account | Disabled | Disabled | Compliant |
| CRM account | Inactive | Active | Drifted, needs revoke |
| Cloud admin role | None | Removed | Compliant |
| Git PAT | Revoked | Still valid | Drifted, needs action |
| Service ownership | Handed over | No new owner yet | Operational risk |

**Readback** is reading results directly from the target system or an appropriate trusted source after execution. An HTTP success response from a connector does not always prove final effective access changed.

A **connector** is an integration component between IAM and a target app for provisioning, updating, revoking, or reading state. It needs protected credentials, least privilege, and error handling.

**Retry** is re-attempting a transiently failed operation; it requires idempotency and sensible limits.

**Idempotency** is the property of processing the same request multiple times without causing unintended side effects beyond the expected result.

**Event ordering/versioning** prevents late older events from overwriting newer state—such as an old Mover re-granting access after a newer Leaver.

**Eventual consistency** describes distributed systems that may converge on the right state only after some delay, rather than updating atomically everywhere at once. This **does not permit** ignoring revocation SLAs for sensitive systems; the drift window must be measured and managed.

### Pseudocode Example

```text
processLifecycleEvent(event):
    verifyAuthoritativeSource(event)
    identity = resolveByStableId(event.subjectId)

    if eventIsStaleOrDuplicate(event, identity):
        audit("ignored-stale-or-duplicate", event)
        return

    desired = calculateAccess(
        identity = identity,
        effectiveAttributes = event.attributes,
        approvedPolicies = currentPolicies,
        validExceptions = currentApprovals
    )

    for target in mappedTargetSystems(identity):
        actual = readEffectiveAccess(target, identity)
        delta = diff(actual, desired.forTarget(target))
        result = applyIdempotently(target, delta)

        if result.failedOrUnverified:
            queueRetryAndEscalate(target, delta)

        audit(event, target, delta, result)

    reconcile(identity, desired)
```

This pseudocode illustrates **processing logic**, not full handling of race conditions, transactions, or durable storage in production systems.

## 18. Access Review, Audit, Compliance, and Metrics

**Access review** is a process asking authorized reviewers whether permissions are still needed. **Recertification** generally refers to periodic re-confirmation of those permissions.

An **audit trail** is a chain of logs/evidence enabling traceability from source event to decision, operation, and execution outcome.

A **correlation ID** links records belonging to the same workflow across HRIS, IAM, IdP, connectors, and applications.

**Control owner** is the person/unit responsible for operating a control; **risk owner** is responsible for risk governance decisions. They may be different roles.

**SLA/SLO** expresses service-level commitments/objectives, such as the maximum allowed time to confirm revocation after Leaver. Thresholds must be defined by the organization based on risk.

**KPI/KRI** are performance indicators and risk indicators. Some metrics need classification by purpose and may serve both roles.

### Important IAM Lifecycle Metrics

| Metric | Question Answered | How to Avoid Mis-Measuring |
| --- | --- | --- |
| **Joiner readiness** | Do new hires have adequate baseline access on time? | Measure permissions at target, not just sent requests |
| **Mover residual entitlements** | Do old role permissions remain after transfer date? | Compute effective access, not just IdP groups |
| **Leaver deprovisioning latency** | How long until access paths are actually blocked? | Measure enforced/verified timestamp instead of ticket closed |
| **Orphan account count** | How many accounts lack a valid subject/owner? | Include guests and service accounts |
| **Access review remediation** | Were revocation decisions actually executed? | Record revoke/readback outcomes |
| **Expired privileged exceptions** | How many expired out-of-role privileges remain? | Reconcile actual permissions past expiry |
| **Credential ownership coverage** | Do API keys and workloads have clear owners? | Do not skip legacy secrets |
| **Provisioning failure age** | How long do sync errors persist? | Separate grant failures from high-risk revoke failures |

### Illustrative Audit Record

```json
{
  "eventType": "entitlement.revoked",
  "sourceEventId": "hr-mover-209",
  "identityId": "person-1042",
  "targetSystem": "crm",
  "targetAccountId": "crm-user-114",
  "entitlement": "ticket.update",
  "reason": "department-transfer",
  "actor": "iam-automation",
  "policyVersion": "v4",
  "result": "verified",
  "enforcedAt": "2026-11-23T08:20:00Z",
  "verifiedAt": "2026-11-23T08:20:12Z",
  "correlationId": "iam-workflow-881"
}
```

Do not write passwords, API keys, access tokens, or secrets in plaintext into logs. Minimize sensitive data, protect integrity, and enforce appropriate retention policies.

## 19. Commonly Misused Term Pairs

| Easily Confused | Correct Distinction |
| --- | --- |
| **Identity vs account** | Identity is the governed subject; account is a record in a specific system |
| **Authentication vs authorization** | AuthN proves the subject; AuthZ decides what the subject may do |
| **Identity proofing vs authentication** | Proofing establishes identity from evidence; AuthN verifies proof on access |
| **IdP vs HRIS** | IdP centralizes auth/accounts; HRIS may govern employment relationships |
| **SSO vs SCIM** | SSO enables federated login; SCIM manages accounts/groups |
| **OIDC vs OAuth 2.0** | OIDC adds user identity authentication; OAuth is an access delegation framework |
| **ID token vs access token** | ID token is for OIDC clients; access token is for resource servers |
| **Role vs permission** | Roles bundle permissions; permissions express allowed actions |
| **Group vs role** | Groups collect members; roles describe permissions/responsibilities |
| **Scope vs business authorization** | Scope limits client delegation; APIs still check user/resource/tenant |
| **RBAC vs ABAC** | RBAC relies on roles; ABAC relies on attributes and context |
| **PAM vs IGA** | PAM focuses on privilege; IGA governs entitlements, approvals, and certification |
| **JIT account vs JIT privilege** | One creates accounts on login; the other grants short-lived privileges |
| **Disable account vs revoke all access** | Locking an account does not always stop independent sessions/tokens/credentials |
| **Approve vs provision** | Being approved does not mean access exists at the target |
| **Provision vs verify** | A sent command succeeding does not guarantee effective access is right |
| **Leaver vs delete data** | Blocking access at termination differs from data retention/deletion policy |
| **Rotate secret vs revoke role** | Changing a credential does not necessarily alter a principal's permissions |
| **Desired vs actual state** | What policy wants differs from what actually exists |
| **Access review vs remediation** | Revocation decisions must become actions and target-side verification |
| **Residual access vs residual risk** | A remaining permission differs from remaining risk after controls |

## 20. End-to-End Example Connecting the Terms

### Scenario: Employee Transfers Teams and Then Leaves the Organization

Employee **Linh** has identity `person-1042` from HRIS, IdP account `idp-user-482`, CRM account `crm-user-114`, and Git account `git-user-731`. Linh logs into the CRM via OIDC SSO. CRM account provisioning is handled by a SCIM connector; the CRM uses RBAC for features and ABAC to restrict data by tenant.

**Joiner:**

1. HRIS confirms start date and job information.
2. IAM creates/links identity, creates IdP account, requires appropriate MFA method.
3. SCIM provisions CRM account; RBAC policy grants `SupportAgent`.
4. CRM app enforces object-level authorization.
5. IAM reads back actual account and permissions to confirm readiness.

**Mover:**

1. HRIS transfers Linh from Support to Finance.
2. Policy computes target access: revoke `ticket.update`, grant `report.read` upon approval.
3. IAM updates groups, accounts, and ABAC attributes in relevant systems.
4. Reconciliation confirms CRM retains no ticket access via direct/indirect roles.
5. If handover access remains, the exception must have an owner and explicit expiration.

**Leaver:**

1. HRIS emits termination event with effective timestamp.
2. IdP blocks new logins; target apps are deprovisioned via SCIM/API.
3. IAM handles related sessions, PATs, API keys, and privileges per each platform's capability.
4. If CRM reports an error, the workflow marks incomplete, retries, and alerts.
5. Close Leaver only after reconciliation and revocation evidence for access paths that must be blocked.

```mermaid
flowchart LR
    H["HRIS: JML event"] --> I["IAM: identity & desired access"]
    I --> A["IdP: AuthN / MFA / SSO"]
    I --> S["SCIM/API: account & role"]
    S --> R["CRM / Git / Cloud"]
    A --> R
    R --> Z["AuthZ: resource & action"]
    R --> V["Readback / reconciliation"]
    V --> U["Audit & alerts"]
    V -->|"Drift"| S
```

### What If Linh Returns to Work?

**Rehire** must be verified as a new relationship, recomputing access for the current role and deciding how to link old identity/accounts per policy. Never automatically re-enable all admin roles from the previous employment period.

## 21. Quick Alphabetical Reference

This table helps recall terms when reading technical documentation:

| Term | One-Sentence Definition |
| --- | --- |
| **ABAC** | Authorization based on subject, resource, action, and environment attributes |
| **Access review** | Review to keep, reduce, or revoke permissions no longer needed |
| **Account** | Subject record inside a system |
| **ACL** | List of principal/group access permissions on a resource |
| **Actual state** | Real state observed from target systems |
| **API key** | Key used in client authentication or identification per integration |
| **Approval** | Authoritative decision on an access request |
| **Audit trail** | Traceable evidence of decisions and actions |
| **Authentication (AuthN)** | Verifying a subject's proof of identity |
| **Authoritative source** | Source with authority over data/events within its scope |
| **Authorization (AuthZ)** | Deciding whether to permit or deny an action on a resource |
| **Birthright access** | Baseline permissions granted based on valid relationship and role |
| **Credential** | Proof or secret used for authentication/access |
| **Deprovisioning** | Revoking/disabling no-longer-valid accounts and access |
| **Desired state** | Expected account/permission state per policy |
| **Entitlement** | Access right assigned to a subject/account |
| **Federation** | Trust relationship across identity domains |
| **IGA** | Governance of access requests, approvals, and certification |
| **IdP** | System providing authentication/identity info to trusting parties |
| **JIT privileged access** | Short-lived privilege granted only when validly needed |
| **Joiner** | Event when a subject joins and needs initial identity/access |
| **Leaver** | Event ending a relationship and requiring access revocation |
| **Least privilege** | Restricting permissions to actual operational needs |
| **MFA** | Authentication using multiple factors |
| **Mover** | Event changing role/scope and requiring permission recomputation |
| **NHI** | Non-human identity, such as an application or workload |
| **OIDC** | Identity authentication protocol built on OAuth 2.0 |
| **PAM** | Privileged access management |
| **PDP/PEP** | Policy decision point and policy enforcement point |
| **Principal** | Subject within a system's security context |
| **Provisioning** | Granting/creating accounts and permissions per target state |
| **RBAC** | Role-based access control |
| **Reconciliation** | Comparing actual permissions against target permissions |
| **Residual access** | Permissions persisting after the grant basis ended |
| **Role** | Modeled collection of permissions or responsibilities |
| **SCIM** | API and resource standard for cross-system account/group management |
| **Service account** | Technical account representing a task/service |
| **Session** | Persistent login state within an application |
| **SoD** | Separation of duties to prevent conflicting permission sets |
| **SSO** | Federated login across multiple applications |
| **Token** | Protocol carrier of authorization or authentication information |
| **Workload identity** | Governed identity of a running workload |

## 22. Self-Test on Using Terminology Correctly

**Question 1:** An employee has three SaaS accounts but only one HRIS record. How many identities and accounts exist in this simple governance model?

*Hint:* distinguish the identity record from target-system records.

**Question 2:** A user passes MFA yet accesses another tenant's invoice. Is this an AuthN or AuthZ issue?

*Hint:* authentication succeeded, yet permission on the specific resource was not proven.

**Question 3:** SCIM disabled the CRM account, yet a previous access token is still accepted by the API. Which terms describe the risk and needed controls?

*Hint:* residual access; token/session lifecycle; readback and actual-state verification.

**Question 4:** A user changes teams, receives the new role, and keeps the old role. Which terms describe the accumulation of permissions?

*Hint:* privilege creep; Mover; desired vs. actual access; reconciliation.

**Question 5:** A service principal was created by a departed engineer and nobody owns it. What must be identified before maintaining its access?

*Hint:* non-human identity, owner, purpose, workload source of truth, and review/decommission workflow.

**Question 6:** A data owner selects “revoke” in an access review, yet no task is sent to the app. Which step is missing?

*Hint:* remediation, deprovision/revoke, and verification.

**Question 7:** An app receives an OIDC ID token and uses it as a bearer token for an API. Why is this suspect?

*Hint:* distinguish ID token from access token, and validate audience, issuer, and intended use.

**Question 8:** Permission `logs.read` is granted for one hour and then expires. What governance pattern is this?

*Hint:* time-bound/JIT access, least privilege, and expiry verification.

### Key Takeaways

IAM terms form a logical chain: **authoritative sources establish identities; identities link to accounts; credentials and IdP/SSO handle authentication; roles, entitlements, RBAC/ABAC, and policies govern authorization; Joiner–Mover–Leaver drives changes in entitlement sets over time; SCIM/connectors execute provisioning and deprovisioning; reconciliation and auditing prove the final state.**

Mastering these relationships avoids confusing **“user logged in”**, **“access approved”**, **“revoke command sent”**, and **“access path truly terminated”**—the core distinction for managing the IAM lifecycle and reducing residual access.

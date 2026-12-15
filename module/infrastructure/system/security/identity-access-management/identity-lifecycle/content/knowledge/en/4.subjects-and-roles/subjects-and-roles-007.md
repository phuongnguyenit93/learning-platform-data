# Application in IAM: Applications as Resources, Identity Clients, and Access Subjects

In Identity and Access Management (IAM), **Application** is a concept that must be read in context. An application can be **a resource that users want to access**, **a relying party integrating sign-in with an identity provider**, or **a non-human subject calling APIs and accessing resources on its own**. These three perspectives are related yet distinct; confusing them easily leads to misprovisioning permissions, leaving orphaned accounts behind, or failing to revoke credentials.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, we examine Application within the **Subjects and Roles** chapter to connect employee identities, RBAC/ABAC roles, IdP, SSO, SCIM, and service identities with **Joiner–Mover–Leaver (JML)** events. The objective of this lesson is to identify which role an application plays in an access request, who or what is permitted to perform an action, and how to control corresponding permissions throughout the lifecycle.

After this lesson, you will be able to: distinguish applications, users, and service accounts; recognize applications in SSO/OIDC/OAuth 2.0/SCIM flows; model application permissions; design grant, change, and revocation workflows; and assess risks from lingering applications or credentials after personnel changes.

## 1. Three Ways to Understand Application in an IAM System

| Perspective | What Role Does Application Play? | Question IAM Must Answer | Example |
| --- | --- | --- | --- |
| **Target/resource application** | Where protected data and functions reside | Who can sign in? What can they view, edit, or approve? | CRM, HR system, project management portal |
| **Relying party / client** | System redirecting users to IdP or obtaining tokens for authentication/authorization flows | Which apps are registered, which redirect URIs are valid, and which scopes can be requested? | Web app using OpenID Connect to sign in |
| **Application as machine subject** (*workload/application identity*) | Process or service independently requesting access to another resource | How does the app authenticate, which APIs can it call, and for how long? | Data sync service calling reporting warehouse API |

For example, an order management app is simultaneously a **target** where employees sign in to process orders, an **OIDC client** using the IdP to authenticate employees, and potentially a **machine subject** when a background job sends shipping updates to another API. A single broad permission set should not be used for all three needs.

To analyze an access request, identify at minimum:

- **Subject:** the user, service, workload, or application making the request.
- **Resource:** the data, API, function, or target application.
- **Action:** read, update, delete, approve, export data, execute task.
- **Context:** identity state, role, project, device, time, or risk level.
- **Decision / enforcement:** which policy allows or denies, and which component actually blocks requests.

An **application registration**, a **user account in an application**, and an **API permission** are different objects. Creating an app registration in the IdP does not automatically mean every employee has an account or business permissions in that application.

## 2. How Do Application, User, Group, Role, and Service Account Differ?

| Object | Meaning | Primary Lifecycle | Pitfall to Avoid |
| --- | --- | --- | --- |
| **User** | Human identity, typically tied to an employee or partner | Join, change role, leave organization | Granting permanent permissions beyond job need |
| **Group** | Collection of subjects for assigning permissions or applying policies | Members added/removed by attribute or workflow | Nested groups making effective permissions hard to trace |
| **Role** | Set of permissions or responsibilities defined by a system | Defined, assigned, reviewed, revoked | Equating roles across applications despite differing meanings |
| **Application** | Software or integrated entity; can be client, target, or subject | Register, configure, operate, modify, decommission | Treating an application as always a user or always a resource |
| **Service account / workload identity** | Non-human identity used by automated processes | Create, grant permissions, rotate credentials, retire | Missing owner; keeping long-lived keys and permissions |

**Application and service account are not synonymous.** An application may run using a platform-issued workload identity, an IdP service principal, or a managed technical account. Conversely, one application may use separate identities for development, testing, and production environments. Terms such as *service principal*, *managed identity*, or *app role* depend on the specific product; cross-check against the model of the platform in use.

A **role** is usually scoped to an application: `order.viewer` in an order system does not automatically have meaning in a data analytics tool. Only map roles across applications through a policy with a clear owner, documentation, and testing.

## 3. Applications in Authentication and Authorization Flows

### 3.1. SSO Login: Application as Identity Consumer

In an **SSO** model, an application typically trusts an **Identity Provider (IdP)** to authenticate users. A common model is **OpenID Connect (OIDC)** on top of OAuth 2.0; some systems use **SAML**. The application registers integration details such as client ID, valid redirect URIs, logout configuration, and how to validate credentials.

```mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant IdP as Identity Provider
    U->>App: Open application
    App->>IdP: Redirect for authentication
    IdP->>U: Authenticate / MFA per policy
    U->>IdP: Complete authentication
    IdP-->>App: Authentication result via standard flow
    App->>App: Validate result, session, and app permissions
    App-->>U: Allow valid features or deny
```

With OIDC, the application validates the ID token and related claims per standard, or completes the authorization code flow before establishing a session. **An ID token proves the authentication outcome for the intended client; it is not automatically an access token for calling APIs.** An application must verify issuer, audience, expiration, and security attributes corresponding to the chosen flow. SSO makes sign-in convenient, yet **does not replace resource authorization**.

For instance, an employee signs in via SSO to the CRM successfully yet has not been assigned the `sales.viewer` role. The application must still deny the customer list view or guide them on how to request access. Allowing access merely because an SSO session exists confuses **authentication** with **authorization**.

### 3.2. Calling APIs: Application as OAuth Client and Possible Subject

When calling APIs, distinguish two common scenarios:

1. **Delegated access (on behalf of a user):** the application calls an API in the context of an authenticated and consenting/authorized user. Effective permissions must consider both granted scopes and the user's own permissions; the app cannot manufacture rights exceeding API policy.
2. **Application-only / machine-to-machine:** the application or workload calls an API without representing an interactive user session. The evaluated subject is the application identity; its permissions must be granted separately and scoped to the task.

For example, a reporting UI can call an API to view reports the user is allowed to read. Meanwhile, a scheduled data processor may use **client credentials** or a workload identity to read approved data. If an API only checks that a "token is valid" while ignoring audience, scope, roles, and resource policies, the application risks over-privileged access.

A **public client** such as a browser app cannot keep a client secret safely as a long-term secret in client-side code. For such apps, choose appropriate flows and protections (such as Authorization Code with PKCE for modern OIDC/OAuth). A backend **confidential client** can use an appropriate client authentication mechanism; secret keys must be stored securely with a lifecycle and rotation procedure.

### 3.3. SCIM: Provisioning Accounts into Target Applications

**SCIM (System for Cross-domain Identity Management)** supports exchanging and managing identity/group objects between provisioning systems and compatible applications. Target applications may receive requests to create users, update attributes, assign group memberships, or disable accounts depending on implemented features.

Do not confuse **SCIM provisioning** with **SSO login**:

| Activity | Typical Mechanism | What It Proves |
| --- | --- | --- |
| User authenticates to sign in | OIDC/SAML via IdP | User completed authentication per configuration |
| Account or group synced | SCIM or vendor API | Target system received the identity/permission change request per supported features |
| API receives business call | OAuth access token and API-side authorization check | Whether the specific request has sufficient rights in resource context |
| Reconcile actual state | State-read API, tests, or technical evidence | Whether target account/permissions/sessions match expectations |

Receiving a successful response from SCIM **does not mean** all open sessions have expired. For Leaver, also check remaining tokens, application sessions, and local accounts.

## 4. Application Authorization with RBAC and ABAC

### 4.1. RBAC: Application Role-Based Permissions

**Role-Based Access Control (RBAC)** assigns permissions via roles. An order management app might define:

| Role | Illustrative Permissions | Scope |
| --- | --- | --- |
| `order.viewer` | View permitted orders | Order data |
| `order.editor` | View and update certain order fields | Order data |
| `order.approver` | Approve adjustments per policy | Approval workflow |
| `app.admin` | Administer assigned configuration | App config, with privilege controls |

These names and permissions are illustrative only. In real systems, roles must be designed around business needs, enforce **Separation of Duties (SoD)** on conflicting rights, restrict admin roles, and undergo periodic reviews.

Someone assigned `order.editor` in IAM might still be able to edit **every order** in the app if object-level scope checks are missing. Therefore, RBAC must pair with resource-specific checks.

### 4.2. ABAC: Attribute- and Context-Based Conditions

**Attribute-Based Access Control (ABAC)** also considers attributes of the subject, resource, action, and environment. For example, a user with `order.viewer` may only read orders belonging to their assigned department or branch, with an active account.

Simulated rule, not the syntax of a specific IAM platform:

```text
ALLOW when:
    subject.active == true
    AND subject.hasRole("order.viewer")
    AND action == "read"
    AND resource.type == "order"
    AND resource.branchId IN subject.allowedBranchIds

DENY in all other cases
```

For application identities, attributes can include environment (`production`), workload type, owner, API scope, and grant expiration. Critical attributes must come from trusted sources and be consumed by the **policy enforcement point**. A `branchId` field self-submitted by a client cannot be treated as sufficient proof for granting access.

### 4.3. Application Roles Do Not Replace Employee Roles

An employee in the "accounting" group in HRIS should not necessarily receive every role named "accountant" across all applications. IAM must maintain mappings from **business roles** to **application-specific roles** with explicit owners and conditions. When a user transfers departments, mappings must be recomputed to prevent privilege accumulation across multiple jobs.

Directly assigned user permissions, nested groups, and temporary exceptions must also be in scope for reconciliation. Updating roles from only one central group can leave manually granted permissions inside the application UI intact unintentionally.

## 5. Application Lifecycle and User Permission Lifecycle

The application lifecycle must coordinate with human JML. An Application can be **registered, integrated, authorized, operated, transferred in ownership, and decommissioned**. Simultaneously, each user or service identity associated with it has its own lifecycle.

```mermaid
flowchart TD
    A[Register application and owner] --> B[Configure SSO / SCIM / API]
    B --> C[Define roles, scopes, permissions, and policies]
    C --> D[Operate and provision via JML]
    D --> E[Review access, tokens, secrets, sessions, and audit]
    E --> F{Application still needed?}
    F -- Yes --> D
    F -- No --> G[Revoke integrations, identities, permissions, and secrets]
    G --> H[Archive data per policy and close record]
```

### 5.1. Joiner: New Users Need the Right Apps and Right Roles

When a new employee joins:

1. HRIS or authoritative source confirms identity, unit, start date, and valid status.
2. IAM determines the application list required by job role; avoid granting all apps to all employees by default.
3. IdP prepares the account and baseline groups; SCIM/API connectors can create target accounts.
4. At the eligible time, the user signs in and uses the proper roles/entitlements; MFA status is checked when required.
5. Reconcile both **having an account** and **having the right operational capabilities**. An account without roles prevents work; conversely, an account with excessive rights is a defect.

**Example:** a customer support employee receives the CRM app with roles to view/edit profiles within an assigned scope, but lacks permission to export the entire customer database. Adding bulk export rights requires business justification and separate approval.

### 5.2. Mover: Updating Application Permissions When Roles Change

When a user switches projects or departments, IAM must compare **expected permissions** for the new role with **actual permissions** in each application:

- Remove rights from applications no longer serving the job, including manually or directly granted rights.
- Adjust groups, entitlements, or specific roles in applications still used.
- Grant access to new applications after verifying conditions and appropriate approvals.
- If transitional access is needed for handover, record scope, owner, approver, and expiration time.
- Check SoD, e.g., preventing one person from both creating and approving the same sensitive transaction type when prohibited by policy.

The challenge is that many applications **do not support atomic permission-change transactions**. IAM must sequence changes appropriately for risk, record failed steps, and perform reconciliation. Do not declare Mover complete simply because the new application was provisioned; permissions from the old role must be explicitly handled.

### 5.3. Leaver: Revoking Accounts, Sessions, and App Permissions

A Leaver case does not end at locking the IdP account. The checklist typically includes:

1. **SSO-enabled apps:** block new logins; determine capabilities to invalidate active sessions and tokens.
2. **SCIM/API-enabled apps:** disable or remove rights on the target account; verify the state took effect.
3. **Apps with local accounts:** disable accounts and inspect non-IdP login channels.
4. **Administrative apps:** revoke privileged permissions, approval rights, and admin sessions.
5. **Integrations owned by the departing user:** review secrets, API keys, webhooks, deployment rights, and related machine identities; transfer ownership or revoke as needed.
6. **Business data:** transfer resources and apply retention policies; do not keep a departed user's access active merely to preserve data.

Applications may cache authorization decisions or use unexpired self-contained access tokens. If the target does not support instant token revocation, manage residual risk with token lifetimes, status checks, or appropriate supplementary controls. **A successful API response does not replace evidence that actual access no longer works.**

## 6. Application-to-Application: Machine Identities and App Permissions

When an automated service calls another service, the IAM question shifts from "which employee is logged in?" to "**which workload** is requesting access and how is it trusted?". For instance, an order-sync service needs to send data to a reporting system hourly. Granting a shared admin account or embedding a permanent API key in source code creates hard-to-govern lifecycles.

Design can follow this model:

```mermaid
sequenceDiagram
    participant Job as Sync Service
    participant IdP as Authorization Server / IdP
    participant API as Reporting API
    Job->>IdP: Authenticate workload and request token for API
    IdP-->>Job: Access token scoped to audience / permissions / lifetime
    Job->>API: Call API with access token
    API->>API: Verify token and resource permissions
    API-->>Job: Return permitted result
```

Depending on infrastructure, use managed identities, workload identity federation, certificates, or supported client authentication mechanisms. Whenever possible, prefer **short-lived credentials without storing static secrets**. Regardless of technology, ensure:

| Governance Attribute | How to Apply |
| --- | --- |
| Dedicated identity | Each workload and sensitive environment has its own identity; avoid sharing with humans or between production and test. |
| Owner | Accountable team for service changes, incidents, or decommissioning. |
| Least privilege | Call only required APIs/operations; verify audience, scope/roles, and specific resources. |
| Lifetime and rotation | Tokens/secrets/certificates have expiration and rotation/revocation processes; never log secrets. |
| Monitoring | Track calling identities, anomalies, token issuance errors, and unused accounts. |
| End of lifecycle | Remove permissions, invalidate credentials, and tear down integrations when the workload retires or changes owner. |

### Difference Between User Delegation and Application Permissions

If an API processes a request **on behalf of an employee**, the application must not switch to a broadly privileged machine identity and skip checking the user's permissions. That easily creates a *confused deputy* bug: a high-privilege component executes a request on behalf of a subject who was not permitted to make it.

For **application-only** flows, there is no end user for policy conditions; policies must rely on app identity, granted permissions, and resource scope. For **delegated** flows, policies must additionally constrain by the user and delegation context. Both types must be modeled and tested separately.

## 7. Managing Application Permissions and Secure Configuration

### 7.1. Registering, Integrating, and Authorizing with Accountability

Before connecting an application to the IdP, record **application name, environment, owner, purpose, processed data, authentication method, requested scopes/roles, related service accounts, credential storage location, and review schedule**. For third-party apps, review delegated permissions and data the app can access.

An application requesting data read rights unnecessary for current features must be re-evaluated. Admin permissions or broad API scopes require appropriate approval; do not treat an employee clicking "accept" on a consent screen as sufficient for high-risk requests.

### 7.2. Backend and Resource-Level Authorization Controls

An application may hide a "Delete" button in the UI when a user lacks an admin role, yet the delete API must still verify permissions independently. The UI acts only as **experience support**; real control must sit at the request-handling point.

Pseudocode example:

```text
deleteOrder(subject, orderId):
    token = verifyAccessToken(subject.requestToken)
    require(token.audience == "orders-api")
    require(token.isActiveWithinPolicy)

    order = loadOrder(orderId)
    require(can(subject, "order.delete", order))

    delete(order)
    recordAudit(subject.id, "order.delete", order.id)
```

This illustrates the principle, not an authentication library or production-ready code. Real implementations must check issuer, signature, expiration, identity extraction from tokens, and IdP/API-specific rules. In particular, **never trust a `subject.id` self-sent by the client** unless bound to a verified token.

### 7.3. Reviewing and Revoking Residual Application Permissions

Actual permissions can diverge from expected permissions due to multiple sources: IdP groups, in-app roles, manually assigned entitlements, API consent settings, active tokens, JIT privileges, or service account keys. IAM must therefore reconcile both **grant paths** and **access enforcement paths**.

Inventory unowned accounts, long-unused accounts, expiring secrets, standing admin rights, conflicting roles, and retired apps with active integrations. These items need a workflow with evidence and deadlines; automated detection without an accountable owner does not close risk.

## 8. Practice Scenario: An Order App Across Three JML Stages

Suppose an organization uses **OrderHub**, a web app for order processing. Users authenticate via the IdP with OIDC; OrderHub accounts and groups sync from IAM via SCIM. A separate service **OrderSync** uses a workload identity to send reports to an analytics API.

| Time | Event | Expected State | Risk to Check |
| --- | --- | --- | --- |
| Monday, sales rep joins | Joiner | Verified identity; signs in to OrderHub and reads/edits only assigned orders | Pre-created account having access before start date; mistakenly assigned `app.admin` |
| Wednesday, rep moves to audit | Mover | Edit permission removed; report-view permission granted per new policy | Old edit right lingering via manual role; SoD unchecked |
| Friday, employee leaves | Leaver | IdP blocks login; OrderHub disables account and revokes revocable rights/sessions | Unexpired tokens, local accounts, or sessions still accessing |
| Day OrderSync is replaced | Application lifecycle | Disable old integration; remove API rights; revoke old identity/credentials | Long-lived secrets, app-only tokens still issued, unclear owner |

One successful SSO login does not prove a user can view all orders; one SCIM `200 OK` does not prove no active session remains; and disabling a user does not automatically address OrderSync's identity. The problem requires **linking subject, resource, permission, and effective time**.

Useful test questions:

1. Can an employee without `order.editor` call the edit-order API directly even though the UI hid the edit button?
2. After Mover, are manually granted roles in OrderHub reconciled and removed?
3. After Leaver, how long can old tokens or sessions continue working, and is there a way to block them early?
4. When OrderSync is retired, who revokes its permissions, keys, and app registration?
5. Can an app-only client access resources outside its approved scope?

## 9. Checklist When Designing Application in IAM

Before putting an application into production or reviewing an active one, answer completely:

- Is the application a **target**, **identity-integrating client**, **machine subject**, or multiple roles simultaneously? Are those permission types separated?
- Who owns the application and technical identities? Which environments, permissions, and durations apply to each identity?
- Are users granted access via groups, roles, SCIM, or direct assignment? Is there a map of grant sources and RBAC/ABAC policies?
- Is SSO login separated from per-function and per-object authorization decisions?
- Are tokens validated for proper issuer, audience, expiration, and permissions? Are sessions and API endpoints protected?
- Do Joiners receive baseline access on time, Movers lose old permissions, and Leavers get blocked across remaining login paths and accounts?
- Do apps and service accounts no longer needed have credentials, API consents, roles, and integrations revoked?
- Is there an audit trail, actual-permission reconciliation, sync-error alerts, and an accountable owner for handling exceptions?

**Self-check:** An application has a client ID in the IdP, uses SSO for employees, and holds `orders.read` when calling another API. If an employee leaves, is deleting the application's client ID the right solution? **No.** An employee departure requires handling **that employee's** permissions and sessions across relevant systems; the application identity continues under its own lifecycle if the service stays active. Conversely, when the application itself is retired, revoke the application's permissions and credentials without arbitrarily disabling the identities of employees who still work there.

## Conclusion

In IAM, an **Application can simultaneously be an access target, an authentication relying party, and a non-human subject**. Identifying the application's role accurately helps separate authentication from authorization, design OAuth/OIDC/SSO/SCIM and RBAC/ABAC flows properly, and manage permissions under Joiner–Mover–Leaver. Every permission must have an owner, purpose, scope, effective window, and revocation/verification mechanism; this reduces residual access permissions while enabling users and services to perform legitimate work.

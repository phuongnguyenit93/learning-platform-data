# Authentication and Authorization

## 1. The Problem: Does Successful Login Mean Permission to Access Data?

An employee named **Ha** logs in successfully to an invoice management application using an enterprise account. Ha has passed multi-factor authentication (MFA), and the application displays the home page. However, when Ha requests to view an invoice from another branch, the system must determine whether Ha is permitted to read **that specific invoice**.

These two questions are different:

- **Authentication (AuthN):** Can the subject sending the request prove the identity it claims?
- **Authorization (AuthZ):** Is the authenticated subject permitted to perform a specific action on a specific resource under the current conditions?

**Successful login only tells the system who is making the request; it is not a license to access every resource.** A valid identity can be denied access to records outside its job scope. An account that once held access can also lose permission after its owner changes roles or leaves the organization.

In the **`SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`** module on identity lifecycle management, distinguishing AuthN and AuthZ determines the quality of the entire **Joiner–Mover–Leaver (JML)** model: newcomers get accounts created and right permissions granted; role-changers must have permissions altered; departing users need active authentication paths and lingering access blocked. IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing play distinct roles in that chain.

## 2. Identification, Proofing, Authentication, Authorization, and Auditing

Related concepts often appear together yet cannot be used interchangeably.

| Activity | Question | Real-World Example | Outcome |
| --- | --- | --- | --- |
| **Identification** | Who does the subject claim to be? | Submitting a username or workload identifier | A declared or identified identity/principal |
| **Identity proofing** | Is there trustworthy evidence linking a person/entity to a digital identity? | Hiring workflow verifying records; registering an app owner | Digital identity established at an appropriate confidence level |
| **Authentication (AuthN)** | How does the current request prove the subject is that identity? | Passkey, MFA, workload certificate | Authentication result and session/subject info |
| **Authorization (AuthZ)** | What action may the subject perform on which resource, under what conditions? | Only the assigned support agent can read matching support tickets | Allow or deny decision |
| **Accounting/Auditing** | Who requested, what was decided, and what did the system do? | Access logs, permission grant/revoke events, and approvers | Evidence for monitoring, investigation, and reviews |

Example processing sequence:

1. HR confirms employee **Minh** is hired and creates governed identity `person-1042`.
2. The IdP creates an account and lets Minh enroll authentication methods.
3. Minh logs in and proves identity via the IdP; the app receives a trustworthy authentication result.
4. Minh requests `GET /invoices/INV-209`.
5. The app verifies Minh is active, holds a permitted role, and the invoice falls within access scope.
6. The system allows or denies the request, while logging appropriately.

**Key distinction:** step 3 does not replace step 5. By itself, a valid token or session is insufficient to affirm a user can read every invoice.

## 3. Entities Participating in an Access Decision

An AuthZ decision involves at least the following components:

- **Subject/principal:** the requesting user, service account, or workload. Principal is how the security system represents the subject in a processed request.
- **Resource:** the protected API, record, file, repository, queue, or infrastructure.
- **Action:** read, create, update, delete, export data, approve, deploy, or administer.
- **Context/environment:** timestamp, tenant, region, authentication method, device posture, or operation sensitivity.
- **Policy:** the set of rules deciding whether the action is allowed or denied.
- **Entitlement:** the role, group membership, scope, or app permission bound to the principal.

Example request:

```text
subject:
  identityId: person-1042
  lifecycleStatus: active
  department: Finance
  roles: [FinanceReader]
  region: south

action: invoice.read

resource:
  invoiceId: INV-209
  tenantId: org-01
  region: north
  classification: internal

context:
  authenticationSatisfied: true
  mfaSatisfied: true
```

The user is authenticated and holds the `FinanceReader` role, yet policy also requires `subject.region == resource.region`. Therefore, the decision may be **DENY** due to region mismatch.

### Account, Credential, Session, and Token Also Differ

| Object | Function | Confusion to Avoid |
| --- | --- | --- |
| **Identity** | Governed record about a person/workload | Do not equate with username or email |
| **Account** | Subject record in IdP, app, or cloud | One identity can have many accounts |
| **Credential** | Means of proving identity: passkey, password, key, certificate | Credentials can be rotated/revoked while identity remains |
| **Session** | Established login state | Sessions can stay active after user is locked elsewhere |
| **Token** | Carrier of info or delegation per protocol and usage context | Not every token is for APIs; not every token carries app permissions |
| **Role/entitlement** | Granted permission or permission group | Having access in app A does not mean automatic equivalent access in B |

## 4. Authentication: How Is Identity Proven?

AuthN verifies **the evidence a subject provides** for a declared identity. Mechanisms may differ for human users and workloads.

### 4.1. Common Authentication Factors

| Factor Type | Examples | Risks to Consider |
| --- | --- | --- |
| **Something you know** | Password, PIN | Exposure, reuse, phishing, password guessing |
| **Something you have** | FIDO2 security key, registered device, smart card | Lost device, weak recovery workflows |
| **Something you are** | Fingerprint or face used to unlock an authenticator device | Must check how device protects biometric data and fallback methods |

**MFA** uses multiple independent factors per policy. Using a password plus a valid possession factor is generally stronger than password-only. However, not all MFA forms resist phishing equally: **passkey/WebAuthn/FIDO2** can provide phishing resistance based on domain binding and cryptographic challenges when properly implemented.

**Note:** “password + two secret questions” does not automatically qualify as MFA, as both can fall under “something you know.”

### 4.2. Authentication Assurance and Step-Up Authentication

An application may permit reading low-sensitivity documents after standard authentication yet require **step-up authentication** before changing payment details, exporting large datasets, or exercising admin privileges.

Example:

- `document.read` request: valid session and read permission.
- `payment.approve` request: valid session, approval permission, no SoD conflict, and an authentication level commensurate with risk.
- `admin.rotateKeys` request: policy may require recent strong authentication, an approval workflow, and detailed logging.

Step-up increases assurance that the request comes from the right subject. **Step-up does not grant extra permissions by itself**; if an employee lacks approval permission, re-authenticating successfully does not make the request valid.

### 4.3. Authentication Lifecycle

AuthN must be managed both before and after login:

1. **Initial enrollment:** protect linking accounts to authenticators, security keys, or devices.
2. **Login:** verify proof, defend against password guessing and session spoofing.
3. **Session maintenance:** configure appropriate lifetimes, protected cookies, refresh mechanisms, and re-authentication requirements.
4. **Account recovery:** verify identity carefully; do not create a bypass weaker than primary login.
5. **Revocation:** block login and handle sessions, refresh tokens, and credentials per platform capability.
6. **Auditing:** record suspicious events, authenticator changes, anomalous logins, and recovery flows.

A secure authentication flow must also address session hijacking, phishing, token reuse, and logins from compromised environments. Strong authentication methods do not guarantee the application automatically enforces proper authorization.

## 5. How Do IdP and SSO Support Authentication?

An **Identity Provider (IdP)** is a system that authenticates identities and supplies authentication info under trust relationships. **Single Sign-On (SSO)** enables users to access multiple connected apps via one centralized authentication process when session conditions permit.

Illustrative federated login flow:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant App as Application
    participant IdP as Identity Provider
    participant API as Resource API
    U->>App: Access application
    App->>IdP: Redirect login (OIDC/SAML)
    IdP->>U: Require authentication per policy
    U->>IdP: Present authentication proof
    IdP-->>App: Trustworthy authentication result
    App->>App: Validate result, link account, create session
    U->>App: Request to view invoice
    App->>API: Forward request via trusted mechanism
    API->>API: Authenticate caller and evaluate invoice permissions
    API-->>App: Allow / deny
    App-->>U: Result
```

Key distinctions:

- **SAML 2.0** and **OpenID Connect (OIDC)** are commonly used for federated login; their specific protocols and messages differ.
- **OIDC** is an identity layer built on **OAuth 2.0**, providing user authentication and an **ID token** to login consumers.
- **OAuth 2.0** primarily provides an **access delegation** mechanism for clients accessing protected resources; an OAuth access token by itself is not default proof of user login for every application.
- **SCIM 2.0** is typically used for **creating, updating, disabling accounts, and syncing groups/attributes**, not as a login protocol.

### Roles of ID Tokens and Access Tokens

| Token Type | Primary Goal | Typical Recipient | Usage Rules |
| --- | --- | --- | --- |
| **ID token (OIDC)** | Convey user authentication outcome/info to OIDC client | Appropriate client / relying party | Validate issuer, audience, expiry, and relevant fields per protocol; **do not use as an access token to call APIs** |
| **Access token (OAuth)** | Allow client to access resource server within granted scope | Resource server / API | Resource server validates token and evaluates resource-specific policy |
| **Refresh token** | Allow client to obtain new access tokens when permitted | Authorization server / token endpoint | Protect tightly, limit usage, and revoke per policy |

Having a cryptographically valid token **does not mean** the token is valid **for this API**. The resource server must validate applicable details such as issuer, audience, expiration, scope, and token type, along with permission status or other required conditions. Exact validation depends on token format and integration contract (JWT or opaque token, local verification or introspection).

**Pitfall to avoid:** using an ID token issued for a web app as a bearer access token for an API, accepting tokens with the wrong `aud`, or trusting unverified claims.

## 6. Authorization: What Are Access Decisions Based On?

AuthZ handles a concrete request of the form:

> **Is subject S allowed to perform action A on resource R in context C?**

The outcome is usually **PERMIT / DENY**, or conditional depending on the policy engine. For policies where no matching allow rule is found, secure designs generally enforce **deny by default**.

An illustrative rule:

```text
PERMIT invoice.read IF
    principal.authenticated == true
    AND principal.lifecycleStatus == "active"
    AND principal.tenantId == invoice.tenantId
    AND principal.hasEntitlement("invoice.read")
    AND principal.region == invoice.region
ELSE DENY
```

Here, logging in satisfies only **one condition**. The decision also depends on entitlement, tenant, region, and identity lifecycle status.

### Authorization Is Not UI Menu Hiding

Hiding a “Delete invoice” button from the user screen improves UX, yet **does not protect the API** if a user can still call the delete endpoint directly via HTTP. Permission checks must execute where requests actually access resources, such as the backend or API gateway and business services.

### Authorization Must Be Fine-Grained Enough

A policy saying “user has Support role” may only unlock the ticket feature. The system must still verify whether the **specific ticket** belongs to the assigned customer, tenant, team, or scope.

This is **object-level authorization**: never allow users to change an object ID in the URL and access data they do not own.

## 7. Common Authorization Models

### 7.1. RBAC – Role-Based Access Control

**RBAC** binds permissions to roles, then binds roles to accounts/subjects by job responsibilities.

| Illustrative Role | Permissions That May Be Granted | Not Granted by Default |
| --- | --- | --- |
| `SupportAgent` | Read scoped tickets, update assigned tickets | Read payroll or approve payments |
| `FinanceViewer` | Read financial reports of assigned unit | Modify payee info |
| `FinanceApprover` | Approve transactions within limits | Create and self-approve transactions if violating SoD |
| `CloudOperator` | Read infra status, operate assigned systems | Org-wide admin rights |

**Pros:** easy to explain, grant, and review by responsibility. **Limits:** creating too many roles for every department, project, and region variant can cause **role explosion**. Pure RBAC also struggles to express dynamic conditions like “view only invoices belonging to the user's tenant.”

### 7.2. ABAC – Attribute-Based Access Control

**ABAC** evaluates attributes of **subject, resource, action, and environment**.

Example:

```text
PERMIT invoice.read IF
    subject.department == "Finance"
    AND subject.lifecycleStatus == "active"
    AND subject.region == resource.region
    AND resource.classification IN ["internal", "finance"]
    AND environment.authenticationAssurance >= "required"
ELSE DENY
```

ABAC is useful for tenant scope, data sensitivity, region, or session context. Drawbacks are that policies can be harder to audit; wrong or slow-syncing attributes can produce wrong decisions. Attribute sources must be authoritative and have reliable update mechanisms.

### 7.3. ACLs and Object Relationships

In an **Access Control List (ACL)**, a resource may store a list of principals or groups allowed access. For example, a document permits its owner and three collaborators.

Some systems use **Relationship-Based Access Control (ReBAC)**, relying on relationships such as `owner`, `editor`, `memberOfTeam`, `parentFolder`. For instance, only the confirmed document owner has permission to transfer ownership.

RBAC, ABAC, ACL, and ReBAC can be combined. What matters is that **resource permissions are evaluated accurately**, even when roles or relationships change.

### 7.4. Scoping, Time Bounds, and Conflict Controls

- **Least privilege:** grant the minimum permissions needed for current duties.
- **Separation of Duties (SoD):** avoid permission combinations that can execute and self-approve critical operations.
- **Time-bound access:** out-of-role or privileged grants carry expiration timestamps.
- **Just-in-time access (JIT):** grant sensitive permissions on approved need; revoke upon expiration.
- **Tenant isolation:** ensure one organization/customer's permissions never apply to another's.
- **Deny by default:** without a valid allow rule, do not execute the operation.

## 8. Policy Decision Point and Policy Enforcement Point

As systems grow, making access decisions and enforcing them can split into logical components:

| Component | Role | Example |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Intercepts requests, queries or applies decisions, and blocks unauthorized ops | API handler, middleware, gateway, or data access layer |
| **PDP – Policy Decision Point** | Evaluates policies and returns allow/deny outcomes | In-app policy engine or dedicated policy service |
| **PIP – Policy Information Point** | Supplies trustworthy attributes for decisions | Identity registry, role source, tenant info, sensitivity labels |
| **PAP – Policy Administration Point** | Where policies are created, edited, and governed | Policy management tool or controlled policy repository |

Logical diagram:

```mermaid
flowchart LR
    C["Client / user"] --> E["PEP: Backend/API"]
    E -->|"S, A, R, C"| D["PDP: Evaluate policy"]
    P["PAP: Governed policies"] --> D
    I["PIP: Identity, roles, attributes, resource"] --> D
    D -->|"PERMIT / DENY"| E
    E -->|"Only when PERMIT"| R["Data / service"]
    E --> L["Audit decision and outcome"]
```

Three points to note:

1. **The PEP must enforce the decision**, not merely log it or return hints to the frontend.
2. **The PDP must have full context**, including identity, action, tenant, resource attributes, and relevant state.
3. **The PIP must be trustworthy and updated on time**; client-asserted attributes can be tampered with and must never serve as standalone grounds to allow.

Small systems can implement PEP/PDP/PIP inside one application. The model's goal is separating responsibilities, not mandating four separate services.

## 9. OAuth Scope, Role, and Permission Are Not the Same Thing

Suppose an app receives an access token containing scope `invoices.read`. That scope typically expresses **the delegation scope the authorization server granted the client** to call a certain API. It does not automatically prove the user behind the client may read **all** invoices.

The API may additionally require:

- token still valid and intended for the right API;
- client holding the appropriate scope;
- user or service principal holding the needed business permission;
- invoice belonging to the right tenant and scope;
- identity not blocked by policy;
- approval status and additional conditions still valid.

Example:

```text
Client access token: scope = "invoices.read"
Principal: person-1042, role = FinanceViewer, tenant = org-A
Requested invoice: INV-209, tenant = org-B

Result: DENY due to tenant mismatch.
```

**OAuth authorization** handles whether the client can reach the resource server under protocol rules. **Business authorization** is still evaluated by the API/app policy for the specific user, action, and object.

Do not equate `scope` fields with every business role or treat unverified token fields directly as permissions.

## 10. Intersection of Authentication, Authorization, and the JML Lifecycle

The identity lifecycle affects both AuthN and AuthZ, through two separate mechanisms:

| Event | AuthN-Related Changes | AuthZ-Related Changes | What Must Be Verified |
| --- | --- | --- | --- |
| **Joiner** | Create IdP account, enroll authenticator/MFA, login policy | Grant baseline roles/entitlements, approve supplemental access | New hire can log in on time and access only the right scope |
| **Mover** | Account and session may remain; raise auth requirements if access is sensitive | Revoke old roles, grant new roles, update ABAC attributes | No remaining permissions from prior department; new permissions justified |
| **Suspended** | Temporarily block login, review sessions and credentials | Suspend or deny permissions per status | No out-of-policy access paths during suspension |
| **Leaver** | Disable IdP, revoke sessions/refresh tokens, related keys/credentials if supported | Deprovision apps, revoke groups and permissions, block APIs | Each target system confirmed no unauthorized access paths remain |
| **Rehire** | Re-verify, enroll appropriate authentication methods | Compute permissions for current role, re-approve privileges | High privileges from prior tenure are not auto-restored |

### Joiner: AuthN and AuthZ Configured Together

HRIS records the employee's start. The system creates the identity, provisions accounts at the IdP and apps, and provides approved authentication methods. RBAC/ABAC determine permissions based on duties and trusted attribute sources.

**Common error:** users can log in but lack needed permissions; or to “fix it fast,” the account gets an overly broad admin role.

### Mover: User Can Still Log In, Yet Old Permissions Must Disappear

An employee transfers from Support to Finance. The IdP account remains valid. However, ticket-editing permissions must be revoked, the department attribute updated, and new finance permissions approved.

**Common error:** the system adds new roles without removing old ones. Strong MFA does not compensate for over-provisioned business permissions.

### Leaver: Blocking Both Authentication and Access Paths

A departed employee may still hold app accounts, previously created sessions, personal access tokens, or API keys. The organization must address:

- Locking or disabling login at the IdP.
- Deprovisioning accounts and entitlements at applications via SCIM/API/connectors.
- Revoking refresh tokens/sessions and individually issued credentials within platform capabilities.
- Shortening access token lifetimes, checking revocation status, or applying blocking controls.
- Reconciling actual state, handling errors, and recording completion timestamps and evidence.

**Do not deduce** that disabling a user at the IdP automatically invalidates all prior tokens and sessions immediately. Tokens with their own lifetimes can remain accepted until expiration unless the resource server enforces appropriate revocation checks.

## 11. How Do SSO, SCIM, and App Authorization Coordinate?

A SaaS system may support:

- **SSO:** the app trusts the IdP for authentication.
- **SCIM:** the IAM platform creates/updates/disables accounts and certain groups/attributes.
- **Internal RBAC/ABAC:** the app decides access for specific resources.

Example Joiner sequence:

```mermaid
flowchart TD
    H["HRIS confirms employee"] --> I["IAM computes identity and baseline access"]
    I --> S["SCIM/connector creates SaaS account"]
    I --> D["IdP: creates account, MFA policy"]
    U["User"] --> D
    D -->|"SSO OIDC / SAML"| A["SaaS App"]
    S --> A
    A --> Z["AuthZ: role/ABAC and resource"]
    Z -->|"PERMIT"| R["API / data"]
    Z -->|"DENY"| X["Deny / log audit"]
```

Three independent checks:

1. Does user **login** via the IdP succeed?
2. Is the application account **created and synced** to the right state?
3. Are account/subject permissions **checked at the resource** per policy?

Some apps support **JIT account provisioning** on first SSO login. That does not mean every app has a complete deprovisioning workflow. Check account creation/locking mechanisms and actual session behavior for every system.

## 12. Authentication and Authorization for Service Accounts and Workloads

Not all principals are human. CI/CD pipelines, backend apps, containers, and service accounts may need to authenticate to call APIs.

### AuthN Mechanisms for Workloads

| Mechanism | Common Scenario | Risk / Control |
| --- | --- | --- |
| **Workload identity/federation** | Workload receives proof from runtime platform and exchanges it for access | Tightly control issuer, audience, trust conditions, and environment |
| **mTLS / client certificates** | Two services authenticate over TLS | Manage issuance, lifetime, and revocation of certificates |
| **OAuth 2.0 client credentials** | Client calls an API on its own behalf | Protect client authentication; scope tokens strictly to resource/scope |
| **API key/secret** | Legacy integrations or systems supporting static keys only | Prone to long lifetimes; require owner, rotation, scoped rights, and revocation |

**Prefer short-lived credentials and verifiable workload identities** when supported. An API key hardcoded in source code or shared across multiple apps undermines traceability and revocation.

### AuthZ for Workloads

Suppose service `invoice-worker` calls an invoice-processing API. It may need:

- Read permission on queue `invoice-events`;
- Write permission to output store `invoice-processing`;
- **No permission** to read payroll records or administer the entire cloud.

A properly authenticated service principal must still obey **least privilege**, tenant/environment isolation, scopes, and resource policies. Machine identities must not inherit broad rights just because the app is operated by IT.

### Machine Identities Still Follow Joiner–Mover–Leaver

- **Joiner:** workload is registered, assigned an owner, and receives needed accounts and permissions.
- **Mover:** change of owning team, environment, or purpose; recompute permissions and review credentials.
- **Leaver:** service retired; revoke associated accounts, roles, trust relationships, certificates, tokens, or keys.

When a workload maintainer leaves, inspect and transfer ownership; do not blindly delete a service account still serving business operations, nor leave human-owned credentials unreviewed.

## 13. Designing an Endpoint with AuthN and AuthZ in the Right Places

Consider the endpoint:

```http
GET /api/invoices/INV-209 HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
```

A backend must process these logical steps:

1. **Authenticate request:** token/session valid per the API's trust mechanism, matching issuer/audience, unexpired, and meeting protection conditions.
2. **Identify principal:** extract trustworthy identifier; never treat self-asserted `userId` or `role` from query/body as proof.
3. **Locate resource:** load target invoice and attributes such as owner, tenant, region, status; or query data with appropriate permission filters.
4. **Evaluate policy:** verify lifecycle status, roles/permissions, scopes, tenant bounds, and invoice conditions.
5. **Enforce:** return data only on an allow decision, applying necessary data/field projections.
6. **Log:** record subject, action, resource, decision, and correlation ID; avoid logging tokens or unnecessary sensitive data.

Pseudocode:

```text
readInvoice(request, invoiceId):
    principal = authenticateRequest(request)   # AuthN
    if principal is absent:
        return 401

    invoice = loadInvoiceForPolicy(invoiceId)
    if invoice is absent:
        return 404

    decision = authorize(
        subject = principal,
        action = "invoice.read",
        resource = invoice,
        context = request.securityContext
    )                                          # AuthZ

    auditAccess(principal, "invoice.read", invoiceId, decision)

    if decision != PERMIT:
        return 403

    return 200, projectPermittedFields(invoice)
```

This is **illustrative pseudocode**, not production code. Depending on requirements to avoid leaking resource existence, an API may deliberately return `404` for out-of-scope resources instead of `403`, while still enforcing authorization in the backend.

### 401 and 403 Differ

| HTTP Code | Common Meaning | Example |
| --- | --- | --- |
| **401 Unauthorized** | Request lacks valid authentication credentials for the target resource per HTTP semantics; auth may be needed | Missing bearer token or invalid token |
| **403 Forbidden** | System understands request yet refuses execution, even when principal is known | Authenticated employee lacks permission to read the invoice |
| **404 Not Found** | Resource not found, or app chooses not to reveal existence of unauthorized resource | Nonexistent invoice ID or cross-tenant by design |

The HTTP name `401 Unauthorized` is easily confused with IAM “authorization,” yet 401 relates to **authentication credentials** needed for the resource. Never use HTTP status codes as a substitute for authorization checks.

## 14. Vulnerabilities That Occur When Mixing Up AuthN and AuthZ

| Flaw | Why It Happens | Needed Control |
| --- | --- | --- |
| **Checking login only** | Backend returns all data to any authenticated user | Check permissions on every action and resource |
| **IDOR/BOLA** | Changing ID in URL reads/edits someone else's object | Object-level authorization, tenant scoping |
| **Hiding buttons on frontend** | API lacks corresponding permission check | Backend/API enforcement |
| **Trusting client-asserted claims or roles** | User can tamper with requests | Obtain principal and permissions from trusted sources; verify tokens |
| **Confusing ID token with access token** | Accepting a token not meant for the API | Check token type/use, issuer, audience, and OAuth/OIDC contracts |
| **Checking scope only** | Scopes do not express all business constraints | Add roles, resource ownership, tenant, attributes, and policies |
| **Using overly broad roles** | Admin role bundles too many functions | Least privilege, separation of duties, time-bound access |
| **Stale permissions in token/session** | Role/attribute changed while session cache remains | Design TTLs, refresh, or status checks on sensitive ops |
| **Deprovisioning only at IdP** | Local accounts, sessions, PATs persist | Target revocation via SCIM/API and session/credential handling |
| **Forgetting service accounts** | Owner leaves while static keys still work | Workload identity, owner, rotation, decommission |

### IDOR/BOLA: Concrete Example

User A has permission to read their own invoice `INV-100`. If the API checks only `authenticated == true` and then reads by path ID, A can change the URL to `/invoices/INV-101` to read B's invoice.

**Correct approach:** read permission must be evaluated for **`(principal A, action invoice.read, resource INV-101)`**. If the invoice belongs to another tenant, another owner, or falls outside policy scope, the outcome must be deny. Never trust client-supplied IDs as proof of ownership.

### Permission Caching and Revocation Status

A system may cache roles/attributes in tokens or memory to reduce latency. This creates a window where **access is revoked in business terms yet requests still use stale data**.

Choose a risk-appropriate strategy, such as:

- appropriately short access token lifetimes;
- revocable refresh tokens/sessions;
- PDP or API checking fresh status for sensitive operations;
- policy/attribute caches with expiry or invalidation mechanisms;
- target account deprovisioning, outcome verification, and latency monitoring.

Never assume every JWT automatically invalidates the instant a role changes. Actual controls depend on the resource server and available revocation/refresh mechanisms.

## 15. How Do AuthN and AuthZ Auditing Differ?

Both AuthN and AuthZ require logs, yet for **different events and investigative goals**.

| AuthN Logs | AuthZ Logs |
| --- | --- |
| Successful/failed logins, authentication source | Who requested which action on which resource |
| MFA/step-up method and outcome | PERMIT/DENY decision and matching rule/policy |
| Authenticator changes, account recovery | Role/entitlement grants/revocations, policy changes |
| Session or credential creation/expiry/revocation where supported | Required tenant conditions, permission state, and attribute sources |
| Signs of identity takeover, session anomalies | Out-of-scope access, special privileges, repeated denials |

Example authorization decision event:

```json
{
  "eventType": "authorization.decision",
  "timestamp": "2026-11-23T07:20:00Z",
  "subjectId": "person-1042",
  "accountId": "idp-user-482",
  "action": "invoice.read",
  "resourceId": "INV-209",
  "resourceTenant": "org-B",
  "decision": "DENY",
  "reasonCode": "TENANT_MISMATCH",
  "policyVersion": "iam-policy-2026-11",
  "correlationId": "req-18f4"
}
```

This is an illustrative schema. Depending on the organization, some fields may be personal or sensitive data, so logs must be access-controlled, retention-limited, and integrity-protected. **Never log passwords, access tokens, refresh tokens, or secret keys in plaintext**.

### What Must Be Proven in a JML Audit

When someone changes teams or leaves, audits must help answer:

- Who confirmed the event from the authoritative source?
- Which permissions were approved, granted, changed, or revoked?
- Which target systems executed and verified the outcome?
- Which sessions/credentials or permissions required separate handling?
- Did any system fail, retry, or leave an open exception?

A “ticket closed” status does not replace evidence that target application permissions actually changed.

## 16. Testing AuthN and AuthZ: Not Just Happy Paths

A system can support valid logins while still containing severe authorization bugs. Test suites should separate two groups:

### Authentication Tests

- Missing or expired credentials → request denied per policy.
- Token with wrong issuer, audience, or issued for another app → rejected.
- Expired or revoked session → cannot continue being used where supported.
- Suspended account → cannot establish new out-of-policy sessions.
- Authenticator change or account recovery → requires valid proof and generates logs.
- Sensitive operations requiring step-up → cannot execute with an insufficient-assurance session.

### Authorization Tests

| Scenario | Expectation |
| --- | --- |
| Unauthenticated user calls protected endpoint | Rejected before processing resource |
| `FinanceViewer` reads invoice in assigned tenant | Allowed if all other conditions hold |
| `FinanceViewer` reads invoice from another tenant | Denied |
| `FinanceViewer` self-approves payment without permission | Denied |
| User swaps `invoiceId` in URL to another user's object | Denied despite being authenticated |
| Employee just moved teams still holds old role | System must not grant out-of-policy access; IAM must reconcile/revoke |
| Leaver account still has lingering session/token | Must meet revocation design and access-blocking time targets |
| Workload `invoice-worker` calls API outside granted scope/rights | Denied |
| Critical attribute missing or untrusted | Do not allow based on assumptions favoring the subject |
| Two concurrent grant/revoke operations | Final state must match valid policy version and state |

These cases must be tested **at the backend/API and enforcement points**, not only through the UI. For object-level authorization, include cross-tenant, cross-owner, wrong-action, and lifecycle-state-change tests.

## 17. Metrics for Tracking Authentication and Authorization Quality

Metrics help evaluate whether AuthN/AuthZ effectively support the IAM lifecycle:

| Metric | Meaning |
| --- | --- |
| **MFA/passkey coverage** | Percentage of required in-scope accounts meeting policy authentication methods |
| **High-risk authentication events** | Anomalous situations needing review, beyond raw failed login counts |
| **Unauthorized access attempts** | Anomalous AuthZ denials or cross-tenant/object access attempts |
| **Privileged role count and exception age** | Number of active privileged roles and exceptions, and their duration |
| **Mover residual entitlements** | Old permissions persisting after a role change |
| **Leaver revocation latency** | Time from effective event until applications confirm access blocked |
| **Orphan/service account coverage** | Accounts lacking valid identity/owner and ungoverned workloads |
| **Access review remediation completion** | Percentage of revocation decisions successfully enforced by target systems |
| **Authorization test coverage** | Coverage of critical actions, resources, and privilege-escalation scenarios |

No single SLA threshold applies to every organization. Authentication, revocation, and review targets must reflect system sensitivity, identity type, business needs, and technical capability.

## 18. End-to-End Joiner–Mover–Leaver Example

An employee **Nam** joins Customer Support, transfers to Finance, and then leaves the company.

| Stage | Authentication | Authorization | Verification to Complete |
| --- | --- | --- | --- |
| **Joiner** | Create IdP account, enroll MFA, activate on start date | Grant Support-team ticket access; grant no finance rights | Nam can log in and view only scoped tickets |
| **Mover** | Nam keeps IdP account; may raise auth bar for sensitive ops | Revoke old ticket permissions; grant `finance.report.read` upon approval | Cannot view old tickets; reads only assigned reports |
| **Temporary access** | Require step-up if needed | Grant short-lived access to view one sensitive report | Access expires and target system confirms revocation |
| **Leaver** | Block login, handle sessions/tokens and credentials appropriately | Deprovision SaaS, revoke roles and privileges, handle local accounts | No residual access; sync errors resolved |
| **Post-Leaver** | Prevent out-of-policy login or session reuse | Reconcile active accounts/entitlements | Complete logs and evidence for audit |

Important example: When Nam transfers to Finance, an AuthN system can continue authenticating Nam completely legitimately. It is **AuthZ and the Mover workflow** that ensure Nam can no longer use permissions the new job no longer needs.

## 19. Self-Check Questions

1. **If a user logs in successfully with MFA, are they automatically permitted to read every record?** Why or why not?
2. How do **OIDC ID tokens and OAuth access tokens** differ in intended use?
3. Is **scope `invoices.read`** sufficient to prove a user may read another tenant's invoice?
4. An endpoint only hides the “Delete” button on the frontend while the backend omits permission checks. Is this an AuthN or AuthZ issue?
5. With **RBAC**, moving a user from `SupportAgent` to `FinanceViewer` requires what operation besides granting the new role?
6. With **ABAC**, what consequence can occur if department changes while a token still carries the old claim?
7. What does **SCIM** do for the account lifecycle? Why does SCIM not replace OIDC/SAML?
8. On **Leaver**, is locking the IdP enough to block all sessions, tokens, and local accounts?
9. Should a **service account** authenticated with a valid certificate be allowed to read every cloud bucket?
10. Which audit records help prove an application actually revoked access after a Mover event?

### Key Takeaways

**Authentication verifies the requesting subject; authorization decides what the subject may do with a specific resource.** Across the **Joiner–Mover–Leaver** lifecycle, IdP/SSO and authentication mechanisms establish identity and sessions; SCIM/connectors manage accounts; RBAC/ABAC and application policies determine and enforce permissions. When roles change or someone leaves, **both authentication paths and access permissions** must be updated, target-system state read back, and audit evidence retained to reduce residual access.

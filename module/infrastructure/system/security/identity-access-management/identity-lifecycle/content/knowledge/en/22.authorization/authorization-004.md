# Subject in Authorization: Identifying the Right Subject Before Granting Access

A **subject** in **Authorization** is the entity seeking to perform an **action** on a **resource** within a specific **context**. A subject may be an authenticated human user, application, process, workload, service account, or a validly represented principal. An authorization system must determine **the exact subject, its current state, and its trusted attributes** before answering: *is this subject allowed to perform that action on this resource right now?*

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, identifying the subject directly ties into the **Joiner–Mover–Leaver (JML)** identity lifecycle: from identity verification, account creation, and initial provisioning upon joining, to permission updates upon role transfer, and revocation upon departure. **IdP, SSO, SCIM, RBAC/ABAC, service accounts, and auditing** can all supply data to identify or evaluate a subject, though each component serves a distinct role.

**Key point:** A subject is not merely a `userId` string in a request. It is a **security identity established within a trust boundary**, tied to attribute sources, employment relationships, and authorization conditions that can change over time. Taking a client-supplied identifier and treating it as a trusted subject can grant permissions to the wrong party or open avenues for impersonation, cross-tenant access, and residual privileges.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define **subject** in authorization decisions and distinguish it from **identity, account, principal, actor, role, and resource**.
2. Identify valid subjects across scenarios involving **humans, workloads, service accounts, unauthenticated guests, federated contractors**, and delegated actions.
3. Describe how a subject appears in the **request context** and how **PEP/PDP/PIP** consume this data.
4. Recognize stable identifiers such as **`(iss, sub)` in OIDC** and caveats when mapping SAML/SCIM/directories.
5. Use **subject roles and attributes** to construct **RBAC/ABAC** checks, combining account status, engagement state, and resource relationships.
6. Analyze **delegation, impersonation, multi-tenancy, stale token claims, and sessions** without confusing the actor with the represented subject.
7. Design controls across **Joiner, Mover, and Leaver** to reduce residual access across multiple applications.
8. Test, log, and explain allow/deny decisions without exposing sensitive data or authentication secrets.

## 2. What Is a Subject in an Authorization Decision?

Consider a request:

> Employee Mai wants to **read** revenue report **R-2026-15** at 09:00 from the reporting application.

A decision can be modeled as:

~~~text
AuthorizationRequest = {
  subject:  Mai / authenticated identity,
  action:   "report.read",
  resource: report R-2026-15,
  context:  tenant, time, session, auth assurance, device...
}
Decision = PERMIT or DENY (possibly with obligations/conditions)
~~~

The **subject** is the party requesting access; the **resource** is the protected target; the **action** indicates the intended operation. Policies may also examine environment, data status, resource ownership, or duty limits.

An **unauthorized** subject may still have logged in successfully. For example, Mai passed SSO correctly yet does not belong to a department permitted to read financial reports. Authentication only establishes part of **who is asking**; it does not automatically grant `report.read`.

### 2.1. Is a Subject Always Human?

**No.** In access control models, a subject can be any **process or entity** performing activity. In enterprise IAM, typical forms include:

- An **employee** accessing an application after signing in.
- A **contractor/partner** accessing under an active engagement and sponsor.
- A **backend service** calling an API with a workload identity.
- An **automation job** running on a schedule with minimal scope.
- An **administrator** acting via an approved privileged session.
- An **intermediary service** delegated to act on a user's behalf.

Subjects must be modeled according to entity type; never assume every token represents an employee or every account has an email address.

## 3. Distinguishing Subject, Identity, Account, Principal, Actor, and Role

These terms are closely related but not identical.

| Term | Meaning in IAM | Example |
|---|---|---|
| **Identity** | Record/concept identifying an individual or workload in an identity management system | `personId=P-2048` or `workloadId=W-17` |
| **Account** | Account in a specific system used to access or hold permissions | `crmUserId=CRM-810`, LDAP account |
| **Principal** | Security identifier or entity recognized by an authentication system; exact meaning varies by platform | `Principal` in Java Security, Kerberos principal |
| **Subject** | Entity whose permissions are being evaluated by an authorization request | User P-2048 wants to read an invoice |
| **Actor** | Entity actually executing the operation, which may differ from the represented subject in delegation | Service processing a request on Mai's behalf |
| **Role** | Group of responsibilities/permissions or policy label assigned to a subject | `finance_analyst` |
| **Resource** | Object being protected | Report, ticket, data table, project |
| **Entitlement / grant** | Grounded permission granted via role/group/direct grant | `invoice.read@region=south` |

### 3.1. Identity Is Not Account

One person may have one **stable identity** yet multiple accounts across the IdP, CRM, Git, and VPN. A service may have a workload identity and multiple credentials or application accounts. IAM must **accurately map identity ↔ account in each system** to grant and revoke access.

Example:

~~~text
Identity:
  personId: P-2048

Accounts:
  IdP:   IDP-908
  CRM:   CRM-1102
  Git:   git-mai
  VPN:   VPN-0047

Canonical authorization subject:
  tenant: company-vn
  type: HUMAN
  id: P-2048
~~~

Never infer that `CRM-1102` and `git-mai` belong to the same person solely from display names. There must be an **authoritatively verified mapping**.

### 3.2. Principal and Subject Can Overlap in Representation, Yet Are Not Strict Synonyms

In one framework, a `Principal` object may represent an authenticated user's name; in another system, `Subject` holds a collection of principals and credentials; in a policy model, subject is an entity within an authorization request. Therefore, when reading code or API docs, understand the **semantics of the specific platform** rather than translating terms mechanically.

In this lesson, **subject** is the general authorization concept: **who or what entity is being evaluated for access permissions**.

### 3.3. Role Is Not Subject

`finance_analyst` is a role, not Mai's unique identifier. Two people with the same role may differ in **tenant, data region, project, approval limit, or contract status**. Authorizing solely on role while ignoring resource/context can over-grant permissions.

## 4. Subject Types in Enterprise Systems

| Subject Type | Usable Identifier Source | Specific Conditions to Check |
|---|---|---|
| **Human employee** | HR → IAM → IdP/account | Active engagement, current role, data scope |
| **Contractor** | VMS/contract → sponsor → IAM | Contract expiry, project, sponsor, engagement-scoped rights |
| **External federated user** | Partner IdP via SAML/OIDC + internal link | Correct issuer/tenant, mapping, partner access policy |
| **Service/workload** | Service catalog, workload identity, client registration | Technical owner, audience/scope, environment, secret/key |
| **Privileged human session** | User subject + PAM/JIT session | Privileged approval, time-bound, operation purpose |
| **Anonymous/guest** | No authenticated user identity, or controlled guest marker | Public resources or designed guest scope only |
| **Delegated subject** | Original user or workload + authorized actor | Delegation grant, time limit, actor chain, and audit |
| **Shared/legacy account** | Local account without individual attribution | Traceability risk; needs owner, controls, and replacement plan |

**Unauthenticated subjects** must not impersonate internal accounts by default. If an application has public pages, it may explicitly represent `anonymous` and allow only policy-approved public actions.

## 5. Constructing the Subject from Trusted Information

A logical representation:

~~~json
{
  "subject": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "tenantId": "company-vn",
    "identityProvider": "https://idp.example.test",
    "providerSubject": "user-8fd2",
    "accountStatus": "ACTIVE",
    "engagementIds": ["ENG-713"],
    "roles": ["finance_analyst"],
    "attributesVersion": 27
  },
  "action": "invoice.read",
  "resource": {
    "id": "INV-2039",
    "tenantId": "company-vn",
    "projectId": "PRJ-31",
    "region": "south"
  },
  "context": {
    "requestedAt": "2026-12-01T09:00:00+07:00",
    "authenticationAssurance": "POLICY_ACCEPTED"
  }
}
~~~

This is an **illustrative schema**, not a universal standard or real personal data. Fields like `roles`, `accountStatus`, and `engagementIds` must come from **authoritative sources** or verified mechanisms, never arbitrarily from API request bodies.

### 5.1. Sources for Each Data Type

| Subject Data | Common Trusted Source | What to Avoid |
|---|---|---|
| Internal person ID | Verified IAM/HR correlation | Linking identities solely by email/name |
| Employment/engagement status | HR/VMS or contract system | Trusting stale claims after Leaver |
| Session identity | IdP/AS or trusted session service | Accepting self-claimed `userId` from browser |
| Groups/roles | IAM/IGA/app per governance | Trusting client-sent `X-Role` headers |
| Tenant attribute | Trusted tenant resolver, policy, and account mapping | Relying purely on `tenantId` query params |
| Workload owner | Official service catalog / inventory | Treating key creator as permanent owner |
| Authentication level | Verified IdP/OIDC/SAML outcome | Trusting self-sent `mfa=true` strings |
| Device posture | Trusted device posture service | Trusting unverified headers |

**Principle:** Attributes inside a signed token **may be trusted as to their issuer**, yet still require validating **issuer, audience, timestamps, token type, subject mapping, policy, and freshness** before serving as an authorization basis.

## 6. Stable Subject Identifiers and Cross-System Mapping

Unstable identifiers are a common cause of misassigned permissions or failed revocation on Mover/Leaver.

### 6.1. OIDC: `(iss, sub)`

In an **OIDC ID token**, `sub` is the subject identifier issued by the OpenID Provider. To avoid collisions across issuers, applications typically identify a subject by the **pair `(issuer, subject)`**, not `sub` alone.

~~~text
Issuer A: https://idp-a.example.test
sub:      4129

Issuer B: https://idp-b.example.test
sub:      4129

=> The two subjects must not automatically be treated as the same person.
~~~

Some providers support **pairwise subject identifiers**, where the same person can have different `sub` values across clients/sectors by privacy design. If an organization needs to link a person across apps, it must use an **authoritative mapping process**, not infer links from email.

**Note:** For **OAuth access tokens**, the meaning of `sub` and claims depends on the profile/token type; in **Client Credentials**, `sub` may represent the client/workload. Never assume `sub` in every access token is an employee ID.

### 6.2. SAML: NameID and Federated Identifiers

A SAML assertion can contain a **NameID** and other attributes. NameID formats have distinct semantics (e.g., persistent, transient, email). Applications must know **which IdP issued it, which NameID format is used, and which mapping is approved**.

- Email NameIDs can change, be reassigned, or be unsuitable as immutable keys.
- Transient NameIDs should not serve as long-term account keys.
- Persistent identifiers can be useful for stable mapping within a trusted contract scope.
- When changing IdPs or federating partners, verify account linking rather than matching solely on display name.

### 6.3. SCIM: `id` and `externalId`

In SCIM, **`id`** is typically the resource identifier managed by the **service provider**; **`externalId`** is supplied by the provisioning client to aid correlation within the client's scope. Neither is automatically a universal global ID across all apps.

**Example:** IAM maps `personId=P-2048` to `scimUserId=7ab3` in CRM with `externalId=P-2048`. When revoking access, IAM must target the exact CRM resource rather than deleting another user with a matching name.

### 6.4. Directory: DN, SID, GUID, and Migration Limits

In LDAP/Active Directory, a **Distinguished Name (DN)** can change if an object is moved or renamed. Identifiers like `objectGUID` or `objectSid` serve different roles, with specific caveats around domain/forest migrations and identifier scope. Never assume a single attribute is **immutable across every system migration**.

In practice, IAM often needs its own **canonical identity ID**, plus mappings to directory objects, IdP subjects, and target accounts, with audited change logs.

## 7. Subject in the Authentication → Authorization Flow

A request is trustworthy only when the application establishes the subject through an **appropriate authentication path**, then places the subject into an **authorization context** that clients cannot arbitrarily alter.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client / Browser
    participant I as IdP / SSO
    participant P as PEP / API
    participant D as PDP / Policy engine
    participant S as IAM / PIP data
    participant R as Resource

    U->>C: Access feature
    C->>I: Authentication via approved protocol
    I-->>C: Authenticated result / token
    C->>P: Request + session or access token
    P->>P: Validate token/session and map subject
    P->>S: Fetch status, roles, attributes if needed
    S-->>P: Identity and current data
    P->>D: Subject + action + resource + context
    D-->>P: PERMIT / DENY and conditions
    P->>R: Execute only if PERMIT
    R-->>P: Action result
    P-->>C: Response
~~~

**PEP (Policy Enforcement Point)** is where allow/deny decisions are enforced. **PDP (Policy Decision Point)** is where policies are evaluated; **PIP (Policy Information Point)** supplies attributes for evaluation. These components may coexist in one service or run separately.

### 7.1. Validating Tokens and Mapping the Subject

If an API uses access tokens, steps typically include:

1. Verify the **token type** is appropriate for calling the API.
2. Validate the signature or introspection/status per architecture.
3. Check **issuer, audience, expiration, and required constraints**.
4. Identify `sub` or client identifier per token profile.
5. Map to the **canonical subject** within the right tenant.
6. Check subject/engagement status per policy, especially for sensitive permissions.
7. Evaluate authorization against the **specific resource**, not just broad scopes.

**An ID token is not an API access token.** ID tokens let a client/RP verify a login event under OIDC; sending an ID token to an API just because it has `sub` and a valid signature confuses protocol boundaries.

### 7.2. Never Take the Subject Directly from Request Bodies

Dangerous example:

~~~http
POST /api/invoices/INV-2039/approve
Authorization: Bearer VALID_TOKEN_FOR_USER_B

{
  "subjectId": "USER_A",
  "approved": true
}
~~~

If the backend uses `subjectId=USER_A` from the JSON to decide permissions for the request, user B can impersonate user A. The API must take the **acting subject** from the **verified security context**, while `subjectId` in the body—if genuinely needed by business logic—must be treated as **target data** and checked for permission to affect that target.

## 8. Subject in RBAC: Role Assignment and Role Activation

**Role-Based Access Control (RBAC)** assigns users/subjects to governed **roles**, then assigns permissions to roles. In many models, a session can activate a subset of eligible roles.

~~~text
Subject: P-2048
  Roles assigned:
    finance_analyst
    expense_submitter

Role: finance_analyst
  Permissions:
    invoice.read
    report.read

Role: expense_submitter
  Permissions:
    expense.create

Request:
  subject=P-2048, action=invoice.read
  => PERMIT only if role is permitted, currently valid,
     and all other conditions pass.
~~~

### 8.1. Roles Must Be Tied to the Right Subject and Status

A subject may belong to role `finance_analyst`, yet:

- The contract has expired.
- The subject is suspended or Leaver is effective.
- Required MFA level for privileged actions has not been satisfied.
- The request targets a resource in another tenant.
- A **Separation of Duties (SoD)** conflict exists with an approval role.
- Access is limited to project A, not all Finance data.

Therefore, **role membership is not the final answer for every request**.

### 8.2. Roles and Groups Synchronized from the IdP

A directory or IdP group **may** be used to derive roles, provided there is an owner-governed mapping, grant rules, and lifecycle. Never assume a group named `Admins` from an external partner automatically maps to an internal admin role.

Group changes via **SCIM/API** must be verified at the application. If an old group lingers in cache or tokens, a Mover may retain unintended permissions.

## 9. Subject in ABAC: Attributes, Resources, and Context

**Attribute-Based Access Control (ABAC)** evaluates subject attributes alongside resource, action, and environment/context attributes. It helps when two people hold the same role but different scopes.

Example policy:

> Allow an active Finance employee to read an invoice only if they belong to the matching tenant, are assigned to the project containing the invoice, and the request satisfies the authentication assurance level.

Illustrative model:

~~~text
Permit subject S to read invoice R if and only if:
  S.accountStatus == ACTIVE
  AND S.engagementStatus == ACTIVE
  AND S.tenantId == R.tenantId
  AND "finance_analyst" in S.roles
  AND R.projectId in S.authorizedProjectIds
  AND Context.authenticationAssurance satisfies policy
  AND Action == "invoice.read"
~~~

### 9.1. Commonly Evaluated Attributes

| Attribute Group | Examples | Notes |
|---|---|---|
| **Subject** | `subject.kind`, `department`, `projectIds`, `employmentStatus` | Must have a clear source and sufficient freshness |
| **Resource** | `ownerId`, `tenantId`, `classification`, `projectId` | Read from backend/trusted data, never client self-assertions |
| **Action** | `read`, `update`, `approve`, `export` | Actions carry different sensitivity levels |
| **Environment** | Time, device posture, network, session risk | Needs reliable data and missing-data handling |
| **Relationship** | Subject is owner, reviewer, or project member of resource | Can combine relationships with RBAC/ABAC |

**Distinguish** HR-confirmed `workLocation` from geolocation inferred from request IP. If a policy requires "assigned to the HCM office," do not overwrite that attribute using an IP address behind a VPN or proxy.

### 9.2. Java Example of Subject-Based Authorization Checks

The code below illustrates the **business decision** part of an API. It assumes an upstream authentication layer validated the token and built `SubjectContext`; do not use this in place of an evaluated authentication library or policy engine.

~~~java
import java.util.Set;

record SubjectContext(
    String id,
    String tenantId,
    boolean accountActive,
    boolean engagementActive,
    Set<String> roles,
    Set<String> authorizedProjectIds,
    boolean assuranceSatisfied
) {}

record Invoice(
    String id,
    String tenantId,
    String projectId
) {}

final class InvoiceAuthorization {
    static boolean canRead(SubjectContext subject, Invoice invoice) {
        if (subject == null || invoice == null) return false;
        if (!subject.accountActive() || !subject.engagementActive()) {
            return false;
        }
        if (!subject.assuranceSatisfied()) return false;
        if (!subject.tenantId().equals(invoice.tenantId())) return false;
        if (!subject.roles().contains("finance_analyst")) return false;
        return subject.authorizedProjectIds().contains(invoice.projectId());
    }
}
~~~

**Example limitations:** Production systems must validate nulls/immutability, role/attribute sources, effective timestamps, subject types, caching, SoD, and granular permissions. `authorizedProjectIds` must come from an authoritative source; if the client can populate that list, the policy is defeated.

## 10. PEP, PDP, PIP, PAP, and Responsibilities for the Subject

An authorization system can be separated into these points:

| Component | Role | Relation to Subject |
|---|---|---|
| **PEP – Policy Enforcement Point** | Intercepts requests and enforces decisions | Passes verified subject and rejects when unauthorized |
| **PDP – Policy Decision Point** | Evaluates policy for a request | Compares subject roles/attributes with resource/action/context |
| **PIP – Policy Information Point** | Supplies attributes for policy evaluation | Supplies trusted JML state, projects, roles |
| **PAP – Policy Administration Point** | Manages, approves, and versions policies | Defines who gets which rights by rule |
| **IAM / IGA** | Manages identities and entitlements across lifecycle | Updates subject state, grants, and source-of-truth |
| **Audit / reconciliation** | Traces outcomes and reconciles effective access | Detects subjects granted access outside policy |

~~~mermaid
flowchart TD
    U["Request from user / workload"] --> PEP["PEP: validate session / token<br/>and build subject"]
    PEP --> PDP["PDP: evaluate policy"]
    PAP["PAP: approved policy"] --> PDP
    PIP["PIP: JML status,<br/>roles, resource attributes"] --> PDP
    PDP --> DEC{"Decision?"}
    DEC -->|PERMIT| A["PEP executes within limits"]
    DEC -->|DENY / INDETERMINATE| N["PEP denies or handles<br/>per safe policy"]
    A --> AUD["Audit / reconciliation"]
    N --> AUD
~~~

When a policy cannot be evaluated due to missing critical subject status, **do not default to PERMIT**. Systems may distinguish `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE` depending on the policy engine; combining behavior must be pre-defined. Exceptions for low-risk apps must be separately approved, never becoming global "fail-open."

## 11. Tenant Scope and Subjects in Multi-Tenant Systems

In a **multi-tenant application**, the same email or username can appear across multiple tenants. A subject usually needs a verified **tenant context**, and a user can have **different memberships/roles per tenant**.

Example:

~~~text
Canonical person: P-2048

Tenant A:
  subject membership: active
  roles: ["viewer"]
  allowed projects: ["A-01"]

Tenant B:
  subject membership: suspended
  roles: ["editor"]  (stale data)

Request:
  tenantId=B, action=document.update, resource tenant=B

Decision: DENY
  because membership in B is suspended,
  even though the same person is active in tenant A.
~~~

Key rules:

1. Determine the **requested tenant** from the route/resource and a trusted security context.
2. Check whether the **subject has a valid membership in that tenant**, not just global existence.
3. Match the **resource's tenant and the subject context**; never trust a body-supplied tenant ID.
4. Roles/permissions must carry **tenant or project scope** when required by policy.
5. Do not use email or short numeric IDs as cross-tenant authorization keys.
6. Log canonical subject, tenant, action, resource reference, and decision per data protection rules.

If an API only validates token validity and skips tenant checks, it easily falls prey to **Broken Object Level Authorization (BOLA)** or cross-tenant access.

## 12. Subject and Object-Level Security: BOLA/IDOR

**Insecure Direct Object Reference (IDOR)** and **Broken Object Level Authorization (BOLA)** occur when an application accesses an object by ID without verifying **the subject has permission on that object**.

Example:

~~~http
GET /api/invoices/INV-2039
Authorization: Bearer ACCESS_TOKEN_FOR_MAI
~~~

The backend might check `reports.read` and return the invoice, yet if the invoice belongs to a project Mai does not handle, the decision is still wrong. Verify:

- Subject is properly identified and engagement is still active.
- Resource belongs to the right tenant and sponsored project.
- Action `invoice.read` is valid under role and policy.
- Whether classification, site, owner, or workflow restrictions apply.
- That caches or lookups do not leak permissions across subjects.

**Never treat hiding UI buttons as authorization.** APIs, background jobs, and data access paths must enforce controls at the proper boundaries.

## 13. Delegation and Acting on Behalf: Subject Differs from Actor

In some architectures, the **actor** executing a request is not the represented subject or data owner. For example, an order-processing service calls a payment API **on behalf of** a user; a support agent operates on a customer account; a sync system is delegated to update tickets.

Distinguish:

| Concept | Example | What Must Be Controlled |
|---|---|---|
| **End-user / represented subject** | Customer C-301 | Who holds permissions / is being represented |
| **Acting actor** | Service payment-worker | Who actually calls the API and owns the credential |
| **Delegation grant** | C-301 authorizes payment-worker to process orders | Scope, consent/basis, expiry, and revocation |
| **Effective authorization context** | Actor + subject + scope + resource | Are they allowed to perform this action on that person's behalf? |

### 13.1. Do Not Infer Delegation Merely Because a Request Contains `onBehalfOf`

Dangerous mistake:

~~~json
{
  "onBehalfOf": "executive-user",
  "action": "payment.approve",
  "resourceId": "PAY-991"
}
~~~

If the backend accepts this payload from any client and treats `onBehalfOf` as the primary subject, attackers can impersonate others. The system must **verify the actor, valid delegation grant, scope, timing, and resource** via trusted mechanisms; a business-reference field in a request is not delegation proof.

### 13.2. Delegation and Impersonation Require Separate Auditing

- **Valid delegation:** Explicit grant decision, scope, expiration, and revocability.
- **Admin impersonation/support mode:** Approval workflow, justification, action limits, alerts, and auditing.
- **Token exchange/on-behalf-of:** Use only when the protocol, AS, and policy implement it properly; never invent an "impersonation" token by editing claims.
- **Service-to-service:** Authenticate the actor's workload and enforce actor rights rather than implicitly attaching a human identity to every job.

Logs should capture both the **actual actor and the represented subject**, along with the delegation basis, so actions do not look as if the end user performed them directly.

## 14. Subject, Authentication Assurance, and Sessions

A subject may be established by a valid authentication event, yet the **assurance level and recency of authentication** may be insufficient for a sensitive action.

Examples:

- An employee views an internal general dashboard from a normal SSO session.
- The same subject wants to change an admin account's credentials.
- Policy requires **step-up authentication**, a managed device, or JIT/PAM approval before the operation.

**MFA/step-up does not automatically grant roles.** After successful step-up, the subject still needs a valid entitlement; someone outside the admin group does not become an admin merely by using a passkey.

### 14.1. When Tokens Carry Stale Subject Claims

A JWT access token can embed `sub`, roles/scopes, and `exp`. After a Mover event, previously issued claims **do not update automatically**. If the Resource Server checks only signature and token expiration, old permissions can continue functioning until expiration.

Architecture-dependent controls include:

- Bounding **token lifetime** according to risk.
- Introspection or current-state checks where appropriate.
- Policy/version checks for sensitive permissions.
- Invalidating session/authorization caches on Mover/Leaver.
- Revoking refresh tokens, access tokens, or grants via supported capabilities.
- **Readback of effective permissions at the API**, not only checking IdP status.

**From an authorization perspective, the subject must be evaluated against the current state required for the action**, never assuming "unexpired token = all issuance-time rights remain valid" when policy requires early revocation.

## 15. Subject in Joiner: Identification, Account Creation, and Initial Access

In **Joiner**, the organization must bind the newcomer to a stable subject before granting permissions.

~~~text
HR / VMS Source
    ↓  identity proofing and engagement confirmation
IAM / IGA
    ↓  canonical identity ID and effective timestamp
IdP / Directory
    ↓  account + authenticator + groups
SCIM / API provisioning
    ↓  target app account and accurate mapping
Authorization policy
    ↓  subject + role/attributes + resource
Application / API
    → PERMIT or DENY based on effective access
~~~

### Conditions to Verify

1. The newcomer has been **verified to the policy-required level**.
2. `personId`/subject ID is stable and does not collide with former staff or existing accounts.
3. The engagement has a clear **approval source and effective date**.
4. Target accounts are mapped to the exact identity, not merely matching emails.
5. Initial roles follow **least privilege**, matching department/project/tenant.
6. Authenticators and MFA are properly enrolled.
7. The application/RS has **read back** status and entitlements; never confuse "SCIM command succeeded" with "permissions are right."

**Example:** An account is created before the start date, yet `engagementEffectiveAt` has not arrived. Completing authenticator enrollment during onboarding **does not mean** the user is permitted to access work data prior to the approved time.

## 16. Subject in Mover: Keeping Identity, Changing Authorization Basis

**Mover** is the event where a user changes departments, projects, locations, or duties. Typically the subject ID stays the same, while **roles, groups, scopes, ABAC conditions, and effective permissions** must be recomputed.

Suppose Linh moves from project A to B:

~~~text
Canonical subject: P-301        (unchanged)
Before Mover:
  engagement: active
  project: A
  roles: [analyst]
  permissions: document.read@A, report.export@A

Desired after Mover:
  engagement: active
  project: B
  roles: [analyst]
  permissions: document.read@B

Must add:       document.read@B
Must revoke:    document.read@A, report.export@A
Keep intact:    identity and valid org-wide permissions
~~~

### 16.1. Common Mistake: Only Adding New Permissions

If IAM only adds group B, the subject can continue viewing data in A. Compute:

~~~text
DesiredAccess   = permissions still allowed after Mover
EffectiveAccess = permissions the app currently accepts

ToGrant  = DesiredAccess - EffectiveAccess
ToRevoke = EffectiveAccess - DesiredAccess
~~~

This conceptual formula does not solve every **multi-source grant** case. If the subject holds another valid engagement with A, do not blindly strip that permission; track **grant provenance** and re-verify effective access.

### 16.2. Subject Attributes May Sync Slowly

HR/VMS has updated the assignment, yet:

- The IdP still emits the old group.
- SCIM has not updated permissions in the application.
- The session still holds pre-Mover claims.
- A directory replica does not yet see the new group.
- The API still caches old project memberships.

Therefore, Mover is not finished just because the HR record changed. **Reconcile source-of-truth → policy → target account → API authorization.**

## 17. Subject in Leaver: No Basis Means No Access

**Leaver** marks the termination of employment, contract, or engagement per policy. A subject may:

- Have **no valid engagements left**, requiring blocking work access.
- End **only one engagement** while retaining another valid one, requiring scoped revocation.
- Leave an owner role for a service account, requiring ownership handover and separate credential handling.

### 17.1. Disabling an Account Is Insufficient to Verify Completion

When HR reports a Leaver:

1. IAM identifies the exact **canonical subject** and related accounts.
2. IdP/directory disables or restricts accounts per policy.
3. SCIM/API or fallback mechanisms revoke roles, groups, and direct grants at apps.
4. Sessions, refresh/access tokens, PATs, API keys, and independent access paths are evaluated/revoked as required.
5. The PEP/RS must reject requests from a **no longer eligible** subject, even if old tokens have not expired when policy requires blocking.
6. Effective permissions at mandatory targets are **read back** and preserved as evidence.
7. Unverified targets have an owner, error/pending status, SLA deadline, and compensating controls.

**Never conclude Leaver is complete just from seeing `active=false` in the IdP.** A legacy app with local accounts or an API using self-contained tokens may still accept access.

### 17.2. Subjects with Multiple Engagements

For example, a contractor finishes project A yet holds contract B until month-end:

~~~text
Subject: contractor-P-91
Engagement A: ENDED
Engagement B: ACTIVE

Desired entitlements:
  Keep:   repo.read@B
  Remove: repo.admin@A, ticket.manage@A

IdP account:
  May remain ACTIVE to serve B per policy.
~~~

**Do not equate "Leaver of one engagement" with "deleting the individual's identity system-wide."** Verify A's permissions are invalidated, B's permissions remain grounded, and no tokens/roles bleed between the two projects.

### 17.3. Rejoiner and Account Reuse

When someone returns, IAM must verify they are the **exact former subject** or link the identity via an approved workflow, recheck authenticators, and refresh JML attributes. **Never auto-restore old roles, groups, and sessions** merely because an account was re-enabled.

## 18. Workload and Service Account Subjects

For machine-to-machine systems, the **workload** is its own subject, not the administrator who created the credential.

| Component | Example | Role |
|---|---|---|
| **Workload subject** | `W-REPORT-SYNC` | Entity calling the API |
| **Service/client account** | `client_id=report-sync` | Client identity recognized by the AS |
| **Service owner** | Data Platform team | Accountable for purpose and lifecycle |
| **Credential** | Private key, certificate, managed identity | Proves control of the workload/client |
| **Entitlement** | `invoice.read@production` | Permission needed for the job |
| **Target resource** | Invoice API | Where authorization is enforced |

### 18.1. Client Credentials Have No Interactive User

In **OAuth 2.0 Client Credentials**, a client obtains an access token after authenticating with permitted credentials. This is a **machine-to-machine grant**; the API must not infer a logged-in employee from this token.

If `sub` in the access token represents the client/workload per profile, the system must treat it as a **SERVICE subject**, apply client-specific permissions, and never use human-only rules (such as HR employee status) in place of workload governance.

### 18.2. Never Put Human Passwords into Jobs

A nightly job must not use a DevOps engineer's password. If that engineer goes through Mover/Leaver, the job may break or continue running with a departed person's credentials.

Use workload identities/service accounts that have:

- Clear technical ownership and associated application.
- Minimal scopes/audiences, environments, and permissions.
- Short-lived credentials or managed identities where supported.
- Secret manager, rotation, monitoring, and revocability.
- Verification of effective access and dependencies before making production-breaking changes.

### 18.3. Ownerless Service Accounts

A machine account may still be legitimate even after its owner departs. Never delete it solely because `ownerId` is empty; **check the workload and dependencies**, appoint a new accountable owner, review permissions, and handle old credentials per risk. If the workload is retired or no longer justified, deprovision and read back per policy.

## 19. Security Risks When Subjects Are Identified Incorrectly

| Risk | Description | Appropriate Control |
|---|---|---|
| **Subject spoofing** | Client supplies another person's `userId` | Derive subject from verified security context |
| **BOLA/IDOR** | Valid token reads unauthorized resource | API authorization by resource, tenant, action |
| **Cross-tenant access** | Role in tenant A used in tenant B | Tenant scope on both subject and resource |
| **Token substitution** | ID token or another API's token accepted | Validate token type, issuer, audience, signature/expiry |
| **Account mislinking** | Matching people by colliding email/name | Canonical ID, authoritative mapping, identity checks |
| **Stale attributes** | Old groups/roles after Mover/Leaver | TTL/cache invalidation, readback, current-state checks |
| **Privilege accumulation** | Only adding roles without removing old ones | Recompute desired access, track grant provenance |
| **Impersonation abuse** | Admin/support acts as subject unapproved | Delegation grant, scope, time-bound, log actor |
| **Confused deputy** | Broadly privileged service abused to act for low-privilege client | Bind actor/subject/resource/scope; check both sides |
| **Overprivileged service account** | Workload uses system-wide admin rights | Least privilege, owner, credential lifecycle |
| **Fail-open authorization** | Allowing access when attributes cannot be retrieved | Deny by default or approved degraded mode |
| **Inaccurate audit attribution** | Logs record only represented subject, omitting actor | Log actor, effective subject, and authorization basis |
| **Group/role name collision** | Trusting external group matching internal role name | Map per issuer/tenant and policy |
| **Missing Leaver propagation** | IdP disabled while app/session stays active | Multi-system deprovisioning, revocation, and verification |

### 19.1. What Is Confused Deputy?

A service with broad privileges such as `billing.admin` can be tricked by a low-privilege client into executing unauthorized actions on its behalf. If the service checks only **its own permissions** without checking **delegated permissions and resources bound to the original subject**, it becomes a **confused deputy**.

Secure design verifies **whether the actor is allowed to perform this type of operation, whether the original subject has access to the resource, and whether the delegation is valid**. A valid service access token alone cannot bypass end-user policy in an act-on-behalf protocol.

### 19.2. Never Fix Errors by Expanding System-Wide Privileges

If a subject is denied access due to a missing role or broken mapping, do not resolve it by assigning `admin` or disabling tenant checks. Determine **whether the fault lies in authentication, identity mapping, provisioning, or authorization**, and fix the right layer.

## 20. Practice Scenario 1: Employee Transfers Departments

**Context:** Phuong works in customer support and can view tickets in project A. Effective December 1, Phuong transfers to financial analysis in project B. HR updated the role, yet the ticketing app still retains `support_agent@A`. Phuong logs in via SSO successfully with the same subject ID.

### What Remains Valid?

- Phuong's subject **is still the same identity**, barring special migration processes.
- SSO authentication may be completely valid.
- MFA level may still pass, yet does not prove project permissions.

### What Must Change?

1. IAM receives the Mover event from an authoritative source.
2. Recompute roles and subject attributes for project B.
3. Grant B permissions once justified; revoke A grants no longer valid.
4. SCIM/API syncs to apps, checking direct grants outside groups.
5. Sessions, tokens, and caches holding A rights are evaluated per policy.
6. Read back actual permissions at the API: `ticket.read@A` must be denied if no valid grant remains; `invoice.read@B` allowed only when all conditions pass.
7. Save the Mover record and reconciliation evidence.

**Common mistake:** Seeing an unchanged `sub` and assuming roles are unchanged too. **Subject IDs are stable for traceability**, whereas entitlements must update across the lifecycle.

## 21. Practice Scenario 2: Federated Contractor and Two Tenants

**Context:** An external consultant logs in via a partner's OIDC IdP. The same email `consultant@example.test` appears in two customer tenants. The application uses email as a global user key and accepts `tenantId` from the request body.

### Risks

- Emails can collide, change, or be recycled.
- `sub` may only be unique per issuer; another partner could reuse the same `sub` string.
- `tenantId` in the request body can be tampered with to access another tenant's data.
- Ending the engagement in tenant A while keeping tenant B active is mishandled.

### How to Design It

1. Verify issuer and ID token/access token per protocol.
2. Map `(iss, sub)` or an approved federation identifier to the canonical subject.
3. Manage **membership/engagement per tenant** with dedicated sponsor, rights, and expiration.
4. Read resource tenant from backend data and compare against verified membership.
5. When engagement A ends, revoke A roles/grants; retain B only while grounded.
6. Read back effective permissions and log issuer/subject/tenant per protection requirements.

**Lesson:** **Subjects must be bound to issuer and tenant scope**, not merely a UI-convenient email address.

## 22. Practice Scenario 3: Backend Delegated to Act on Behalf of Users

**Context:** A web app allows employees to place orders. The backend calls the shipping-approval API using a service account with scope `shipment.manage`. The client sends parameter `requestedBy=user-123`.

**Risk:** If the API trusts only the service account and treats `requestedBy` as the requester, any user could ask the service to process someone else's shipment.

**Design Checks Required:**

- The backend actor is authenticated with workload credentials and authorized to call the API.
- The end-user subject is authenticated via a trusted flow; the request is not self-spoofed.
- On-behalf-of delegation or context propagation is supported and protected by the AS/API.
- Resource `shipmentId` belongs to the right tenant and authorized user/project.
- The action is checked against both end-user role and actor scope where business rules require.
- Logs capture **both the actor service and the end-user subject** so attribution is never lost.
- When the user becomes a Leaver or the grant expires, actions on their behalf must be blocked per policy.

## 23. Auditing Decisions by Subject

A useful audit record distinguishes **identifying information**, **decision rationale**, and **sensitive data that must not be stored**.

~~~json
{
  "decisionId": "AUTHZ-2026-1189",
  "requestTime": "2026-12-01T09:11:21+07:00",
  "subject": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "tenantId": "company-vn",
    "identityProvider": "https://idp.example.test"
  },
  "actor": {
    "kind": "HUMAN",
    "canonicalId": "P-2048"
  },
  "action": "invoice.read",
  "resourceRef": "INV-2039",
  "policyVersion": "invoice-access-v6",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_MISMATCH",
  "evidence": {
    "subjectAttributesVersion": 27,
    "engagementStatus": "ACTIVE",
    "tokenValidation": "PASS"
  },
  "correlationId": "REQ-9021"
}
~~~

This is an educational example, not a production log. Real systems must balance traceability against **privacy and data retention limits**.

### 23.1. What Should Be Logged?

| Group | Useful Examples | Avoid |
|---|---|---|
| Subject | Canonical ID, kind, tenant per log access controls | Unnecessary government ID details |
| Actor/delegation | Who acted, who was represented, grant reference | Impersonating the user to hide the actor |
| Authentication context | Issuer, verification method, accepted assurance level | Raw tokens, passwords, OTPs |
| Resource/action | Reference ID, action, tenant or classification where appropriate | Copying full sensitive payloads |
| Policy | Policy ID/version, reason code, PERMIT/DENY | Exposing full defensive logic in public UIs |
| Lifecycle | Effective timestamp, engagement status, version | Entire HR dossier |
| Readback | Target, actual permission status, timestamp | Secrets and unrelated data |

### 23.2. Subject-Focused Authorization Quality Metrics

- **Unknown/unmapped subjects:** Requests or accounts failing to map to a trusted subject.
- **Inactive subject access attempts:** Requests from Leaver subjects or expired engagements.
- **Cross-tenant denies:** Denials due to tenant scope, analyzed for both bugs and attack indicators.
- **Stale subject attributes:** Attributes/groups/roles out of date or diverging from source-of-truth.
- **Residual access after Mover/Leaver:** Effective permissions remaining counter to desired state.
- **Delegation audit completeness:** Share of on-behalf-of actions recording actor, subject, and delegation basis.
- **Service subject ownership coverage:** Workloads with reviewed owners, purposes, and permissions.
- **Authorization decision latency:** Cost of fetching attributes and enforcing policy, plus fault tolerance.
- **Policy evaluation errors:** Requests missing critical data yielding `INDETERMINATE` and how they are handled.
- **Readback coverage:** Share of JML changes verified across mandatory applications.

Metrics must serve **accurate access and investigation capabilities**, never encouraging relaxing policies just to boost PERMIT rates.

## 24. Self-Check Exercises

**Q1:** A user sends body `{"userId":"admin"}` while their token belongs to a regular employee. Which value must the API use to determine the subject?

**Hint:** Use the subject from the **verified, authenticated security context**, never blindly trust body `userId`. If the body represents a target user, check permission to operate on that target.

**Q2:** Are `sub="123"` from issuer A and `sub="123"` from issuer B the same subject by default?

**Hint:** No. In OIDC, evaluate `(iss, sub)` and an authoritative account-mapping process.

**Q3:** A service account calls an API via Client Credentials. Can you conclude an employee logged in from `sub` in the access token?

**Hint:** No. `sub` in machine-to-machine tokens carries profile-specific semantics and may denote the client/workload; use the exact subject type.

**Q4:** A user holds role `finance_analyst`. Can they view every invoice?

**Hint:** Not automatically. Check resource tenant, project, engagement, and ABAC/SoD conditions.

**Q5:** After Mover, `personId` stays the same, yet the old group remains in the JWT. Can the old permission still be considered valid?

**Hint:** Not if policy revoked it. Address token lifecycle, caches, and effective permissions at the RS.

**Q6:** A contractor finishes project A but still has project B. Must the entire identity be deleted?

**Hint:** Evaluate engagements and project-scoped grants. Revoke A; keep B if still valid and the account satisfies policy.

**Q7:** A backend calls an API on behalf of a user. Audit logs record only the end user's `subjectId`. What is missing?

**Hint:** Record both the **acting actor**, the delegation method/grant, and the scope—not merely the represented subject.

**Q8:** The policy engine cannot fetch `employmentStatus`. To "keep the service running," the app defaults to allowing all actions. Is that appropriate?

**Hint:** No. Missing critical security data must be handled under a safe policy; never fail-open by default.

**Q9:** Should an `Admins` group from a partner IdP map directly to internal application admin?

**Hint:** Not automatically. Require approved mapping, trusted sources, and grants scoped by tenant/app/engagement.

**Q10:** A user completes strong MFA but does not belong to the resource's project. What is the authorization outcome?

**Hint:** DENY unless another valid grant applies. MFA raises session confidence; it does not create business permissions.

## 25. Checklist for Designing and Testing Subjects in Authorization

- [ ] **Definitions:** Has the system clearly distinguished subject, identity, account, principal, actor, and role?
- [ ] **Subject types:** Are humans, contractors, federated users, workloads, anonymous guests, and delegations differentiated?
- [ ] **Authentication source:** Is the subject derived from verified tokens/sessions rather than self-claimed client parameters?
- [ ] **Identifiers:** Are canonical IDs and trusted mappings used; does OIDC evaluate `(iss, sub)` rather than merging by email?
- [ ] **Tenant:** Are subject membership and resource tenant checked in the backend to prevent cross-tenant access?
- [ ] **Account lifecycle:** Are current account/engagement status, validity, and suspension/Leaver states checked?
- [ ] **Roles/attributes:** Do RBAC rights and ABAC attributes have authoritative sources, versions, and freshness?
- [ ] **Resource/action:** Do policies check specific resources and actions rather than merely "logged in" or holding a scope?
- [ ] **PEP/PDP:** Do enforcement points honor policy decisions; does missing critical data avoid permissive fallbacks?
- [ ] **OIDC/SAML/SCIM:** Are tokens/assertions and account mappings validated; is provisioning kept distinct from authorization?
- [ ] **Direct grants:** Are nested groups, ACLs, local roles, tokens, and out-of-band grants accounted for?
- [ ] **Delegation:** Are actor, represented subject, grant/scope, TTL, and dual-party logging enforced?
- [ ] **MFA/step-up:** Does assurance meet policy without replacing entitlement checks?
- [ ] **Joiner:** Are identity proofing, account activation, and initial roles accurate for the person and effective time?
- [ ] **Mover:** Are additions/revocations calculated, stale claims/sessions/caches handled, and apps reconciled?
- [ ] **Leaver:** Are accounts, sessions/tokens, and engagement entitlements blocked and effective permissions verified?
- [ ] **Service accounts:** Do workloads have identities, owners, credentials, and least privilege separate from humans?
- [ ] **Audit:** Are subject, actor (when delegated), tenant, action, resource, policy, and outcome logged without exposing secrets?
- [ ] **Readback:** Is there evidence targets actually applied JML decisions rather than merely logging outbound commands?
- [ ] **Exceptions:** Do unresolved subjects, orphan accounts, or indeterminate policies have assigned owners and deadlines?

**Key Takeaways:** **A subject is the entity evaluated for permissions in an Authorization request**, not an arbitrary user ID string supplied by a client app. Correctly establishing a subject requires **stable identifiers, trusted identity–account mappings, current state and attributes, tenant boundaries, and separating humans, workloads, and delegated actors**. Even after authentication via **IdP/SSO**, systems must enforce **RBAC/ABAC at the resource**, sync changes via **SCIM/API**, protect sessions/tokens, and reconcile across **Joiner–Mover–Leaver** to grant exact permissions and eliminate residual access.
